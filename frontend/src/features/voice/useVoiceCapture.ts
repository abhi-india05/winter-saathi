import { useCallback, useRef, useState } from 'react';
import type { LanguageCode } from '../../types';
import {
  isTranscribeConfigured,
  startAwsTranscribeSession,
  type ActiveVoiceSession,
} from '../../services/aws/transcribeStreaming';
import { isWebSpeechSupported, startWebSpeechSession } from '../../services/aws/webSpeechFallback';

export type VoiceEngineMode = 'transcribe' | 'webspeech';

export function useVoiceCapture() {
  const defaultEngine: VoiceEngineMode = isTranscribeConfigured() ? 'transcribe' : 'webspeech';
  const [engine, setEngine] = useState<VoiceEngineMode>(defaultEngine);
  const [partialText, setPartialText] = useState('');
  const [micPermissionDenied, setMicPermissionDenied] = useState(false);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [fellBackToWebSpeech, setFellBackToWebSpeech] = useState(false);
  const activeSessionRef = useRef<ActiveVoiceSession | null>(null);

  const stopListening = useCallback(() => {
    activeSessionRef.current?.stop();
    activeSessionRef.current = null;
  }, []);

  const startListening = useCallback(
    async (
      language: LanguageCode,
      onFinalTranscript: (text: string) => void,
      onCaptureFailed?: () => void
    ) => {
      stopListening();
      setPartialText('');
      setVoiceError(null);
      setMicPermissionDenied(false);

      const startFallback = () => {
        if (!isWebSpeechSupported()) {
          setVoiceError(
            'Voice recognition is unavailable in this browser. Please use the Type Instead box below.'
          );
          onCaptureFailed?.();
          return;
        }
        activeSessionRef.current = startWebSpeechSession(language, {
          onPartial: (txt) => setPartialText(txt),
          onFinal: (txt) => {
            setPartialText('');
            activeSessionRef.current = null;
            onFinalTranscript(txt);
          },
          onError: (err, denied) => {
            activeSessionRef.current = null;
            if (denied) {
              setMicPermissionDenied(true);
            } else {
              setVoiceError(err.message);
            }
            onCaptureFailed?.();
          },
        });
      };

      if (engine === 'transcribe' && isTranscribeConfigured()) {
        try {
          activeSessionRef.current = await startAwsTranscribeSession(language, {
            onPartial: (txt) => setPartialText(txt),
            onFinal: (txt) => {
              setPartialText('');
              activeSessionRef.current = null;
              onFinalTranscript(txt);
            },
            onError: (_err, denied) => {
              activeSessionRef.current = null;
              if (denied) {
                setMicPermissionDenied(true);
                onCaptureFailed?.();
                return;
              }
              // Explicit automatic fallback to Web Speech API per Technical Requirements §11
              setFellBackToWebSpeech(true);
              setEngine('webspeech');
              startFallback();
            },
          });
          return;
        } catch (err) {
          const denied =
            err instanceof Error &&
            (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError');
          if (denied) {
            setMicPermissionDenied(true);
            onCaptureFailed?.();
            return;
          }
          setFellBackToWebSpeech(true);
          setEngine('webspeech');
          startFallback();
          return;
        }
      }

      startFallback();
    },
    [engine, stopListening]
  );

  return {
    engine,
    setEngine,
    isTranscribeAvailable: isTranscribeConfigured(),
    isWebSpeechAvailable: isWebSpeechSupported(),
    partialText,
    micPermissionDenied,
    voiceError,
    fellBackToWebSpeech,
    startListening,
    stopListening,
    clearVoiceError: () => setVoiceError(null),
  };
}
