import type { LanguageCode } from '../../types';
import type { ActiveVoiceSession, TranscriptionCallbacks } from './transcribeStreaming';

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  maxAlternatives: number;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
}

interface SpeechRecognitionEventLike {
  results: ArrayLike<{
    isFinal: boolean;
    0: { transcript: string };
  }>;
}

type SpeechRecognitionCtor = new () => SpeechRecognitionLike;

function getSpeechRecognitionCtor(): SpeechRecognitionCtor | null {
  const win = window as unknown as {
    SpeechRecognition?: SpeechRecognitionCtor;
    webkitSpeechRecognition?: SpeechRecognitionCtor;
  };
  return win.SpeechRecognition || win.webkitSpeechRecognition || null;
}

export function isWebSpeechSupported(): boolean {
  return typeof window !== 'undefined' && getSpeechRecognitionCtor() !== null;
}

export function startWebSpeechSession(
  language: LanguageCode,
  callbacks: TranscriptionCallbacks
): ActiveVoiceSession {
  const Ctor = getSpeechRecognitionCtor();
  if (!Ctor) {
    const err = new Error('Browser Web Speech API is not supported on this device.');
    callbacks.onError(err, false);
    return { stop: () => undefined };
  }

  const recognition = new Ctor();
  recognition.lang = language;
  recognition.interimResults = true;
  recognition.continuous = false;
  recognition.maxAlternatives = 1;

  let finalized = false;

  recognition.onresult = (event) => {
    let interim = '';
    let finalText = '';
    for (let i = 0; i < event.results.length; i++) {
      const res = event.results[i];
      const text = res[0]?.transcript || '';
      if (res.isFinal) {
        finalText += text;
      } else {
        interim += text;
      }
    }
    if (interim.trim()) {
      callbacks.onPartial(interim.trim());
    }
    if (finalText.trim() && !finalized) {
      finalized = true;
      callbacks.onFinal(finalText.trim());
    }
  };

  recognition.onerror = (event) => {
    if (finalized) return;
    const denied = event.error === 'not-allowed' || event.error === 'service-not-allowed';
    callbacks.onError(new Error(`Speech recognition error: ${event.error}`), denied);
  };

  recognition.start();

  return {
    stop: () => {
      try {
        recognition.stop();
      } catch {
        // Ignore if already stopped
      }
    },
  };
}
