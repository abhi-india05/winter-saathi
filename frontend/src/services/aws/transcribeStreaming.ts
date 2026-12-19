import {
  StartStreamTranscriptionCommand,
  TranscribeStreamingClient,
  type AudioStream,
} from '@aws-sdk/client-transcribe-streaming';
import { fromCognitoIdentityPool } from '@aws-sdk/credential-provider-cognito-identity';
import { APP_CONFIG } from '../../constants/config';
import type { LanguageCode } from '../../types';

export interface TranscriptionCallbacks {
  onPartial: (text: string) => void;
  onFinal: (text: string) => void;
  onError: (err: Error, isPermissionDenied?: boolean) => void;
}

export interface ActiveVoiceSession {
  stop: () => void;
}

class AsyncPCMQueue {
  private queue: Uint8Array[] = [];
  private resolvers: Array<(value: IteratorResult<AudioStream>) => void> = [];
  private closed = false;

  push(chunk: Uint8Array): void {
    if (this.closed) return;
    if (this.resolvers.length > 0) {
      const resolve = this.resolvers.shift()!;
      resolve({ value: { AudioEvent: { AudioChunk: chunk } }, done: false });
    } else {
      this.queue.push(chunk);
    }
  }

  close(): void {
    this.closed = true;
    while (this.resolvers.length > 0) {
      const resolve = this.resolvers.shift()!;
      resolve({ value: undefined as unknown as AudioStream, done: true });
    }
  }

  [Symbol.asyncIterator](): AsyncIterator<AudioStream> {
    return {
      next: () => {
        if (this.queue.length > 0) {
          const chunk = this.queue.shift()!;
          return Promise.resolve({
            value: { AudioEvent: { AudioChunk: chunk } },
            done: false,
          });
        }
        if (this.closed) {
          return Promise.resolve({ value: undefined as unknown as AudioStream, done: true });
        }
        return new Promise((resolve) => {
          this.resolvers.push(resolve);
        });
      },
    };
  }
}

export function isTranscribeConfigured(): boolean {
  return APP_CONFIG.appMode === 'aws' && Boolean(APP_CONFIG.identityPoolId);
}

export async function startAwsTranscribeSession(
  language: LanguageCode,
  callbacks: TranscriptionCallbacks
): Promise<ActiveVoiceSession> {
  if (!isTranscribeConfigured()) {
    throw new Error('AWS Transcribe Identity Pool is not configured.');
  }
  if (!navigator.mediaDevices?.getUserMedia) {
    throw new Error('Browser microphone capture is not supported.');
  }

  let mediaStream: MediaStream;
  try {
    mediaStream = await navigator.mediaDevices.getUserMedia({
      audio: {
        channelCount: 1,
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
    });
  } catch (err) {
    const error = err instanceof Error ? err : new Error('Microphone access denied');
    const denied = error.name === 'NotAllowedError' || error.name === 'PermissionDeniedError';
    callbacks.onError(error, denied);
    throw error;
  }

  const audioCtx = new AudioContext();
  await audioCtx.audioWorklet.addModule('/audio-processor.js');
  const source = audioCtx.createMediaStreamSource(mediaStream);
  const workletNode = new AudioWorkletNode(audioCtx, 'pcm-16k-processor', {
    processorOptions: { targetSampleRate: 16000 },
  });

  const pcmQueue = new AsyncPCMQueue();
  workletNode.port.onmessage = (event: MessageEvent<ArrayBuffer>) => {
    pcmQueue.push(new Uint8Array(event.data));
  };

  source.connect(workletNode);
  workletNode.connect(audioCtx.destination);

  let stopped = false;
  const cleanup = () => {
    if (stopped) return;
    stopped = true;
    pcmQueue.close();
    try {
      workletNode.disconnect();
      source.disconnect();
      mediaStream.getTracks().forEach((t) => t.stop());
      void audioCtx.close();
    } catch {
      // Ignore cleanup errors after track termination
    }
  };

  const client = new TranscribeStreamingClient({
    region: APP_CONFIG.awsRegion,
    credentials: fromCognitoIdentityPool({
      identityPoolId: APP_CONFIG.identityPoolId,
      clientConfig: { region: APP_CONFIG.awsRegion },
    }),
  });

  const command = new StartStreamTranscriptionCommand({
    LanguageCode: language,
    MediaEncoding: 'pcm',
    MediaSampleRateHertz: 16000,
    AudioStream: pcmQueue,
  });

  void (async () => {
    try {
      const response = await client.send(command);
      if (!response.TranscriptResultStream) {
        throw new Error('Transcribe did not return a transcript stream.');
      }
      for await (const event of response.TranscriptResultStream) {
        if (stopped) break;
        const results = event.TranscriptEvent?.Transcript?.Results || [];
        for (const result of results) {
          const transcript = result.Alternatives?.[0]?.Transcript?.trim();
          if (!transcript) continue;
          if (result.IsPartial) {
            callbacks.onPartial(transcript);
          } else {
            callbacks.onFinal(transcript);
            cleanup();
            return;
          }
        }
      }
    } catch (err) {
      if (!stopped) {
        cleanup();
        callbacks.onError(err instanceof Error ? err : new Error('Transcribe streaming failed'));
      }
    }
  })();

  return { stop: cleanup };
}
