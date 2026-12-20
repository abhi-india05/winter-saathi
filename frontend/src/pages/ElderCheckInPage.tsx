import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useParams, useSearchParams } from 'react-router-dom';
import {
  PhoneCall,
  Send,
  WifiOff,
  AlertTriangle,
  CheckCircle2,
  Languages,
  Keyboard,
  RefreshCw,
} from 'lucide-react';
import { apiClient, ApiClientError } from '../services/api/apiClient';
import { playReplyAudio, stopAllPlayback, unlockBrowserAudio } from '../services/aws/audioPlayer';
import { useVoiceCapture } from '../features/voice/useVoiceCapture';
import { useOnlineStatus } from '../hooks/useOnlineStatus';
import { VoiceMicButton, type ElderScreenState } from '../components/elder/VoiceMicButton';
import type { CheckInTurnResponse, ElderSessionBootstrap, LanguageCode } from '../types';
import { getLocaleBundle } from '../utils/i18n';

const SILENCE_TIMEOUT_MS = 10_000;

export const ElderCheckInPage: React.FC = () => {
  const { id: elderId } = useParams<{ id: string }>();
  const [searchParams] = useSearchParams();
  const urlToken = searchParams.get('token') || '';
  const tokenRef = useRef<string>(urlToken);
  if (urlToken) {
    tokenRef.current = urlToken;
  }
  const isOnline = useOnlineStatus();

  const [bootstrap, setBootstrap] = useState<ElderSessionBootstrap | null>(null);
  const [bootstrapError, setBootstrapError] = useState<string | null>(null);
  const [loadingBootstrap, setLoadingBootstrap] = useState(true);

  const [language, setLanguage] = useState<LanguageCode>('hi-IN');
  const [screenState, setScreenState] = useState<ElderScreenState>('idle');
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [agentText, setAgentText] = useState('');
  const [lastTurn, setLastTurn] = useState<CheckInTurnResponse | null>(null);
  const [turnError, setTurnError] = useState<string | null>(null);
  const [showTypeBox, setShowTypeBox] = useState(false);
  const [typedInput, setTypedInput] = useState('');

  const promptShownAtRef = useRef<number | null>(null);
  const silenceTimerRef = useRef<number | null>(null);
  const silenceRetriesRef = useRef(0);

  const voice = useVoiceCapture();
  const t = getLocaleBundle(language);

  const clearSilenceTimer = useCallback(() => {
    if (silenceTimerRef.current !== null) {
      window.clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = null;
    }
  }, []);

  const loadBootstrap = useCallback(async () => {
    const activeToken = tokenRef.current;
    if (!elderId || !activeToken) {
      setBootstrapError('INVALID_TOKEN');
      setLoadingBootstrap(false);
      return;
    }
    setLoadingBootstrap(true);
    setBootstrapError(null);
    try {
      const info = await apiClient.bootstrapElderSession(elderId, activeToken);
      setBootstrap(info);
      setLanguage(info.language);
      // Remove the sensitive elder token from the visible URL once validated in memory.
      if (typeof window !== 'undefined' && window.location.search.includes('token=')) {
        window.history.replaceState(null, '', `/elder/${encodeURIComponent(elderId)}`);
      }
    } catch (err) {
      if (
        err instanceof ApiClientError &&
        (err.status === 401 || err.status === 403 || err.status === 404)
      ) {
        setBootstrapError('INVALID_TOKEN');
      } else {
        setBootstrapError(err instanceof Error ? err.message : 'Unable to connect.');
      }
    } finally {
      setLoadingBootstrap(false);
    }
  }, [elderId]);

  const { stopListening } = voice;

  useEffect(() => {
    void loadBootstrap();
    return () => {
      clearSilenceTimer();
      stopListening();
      stopAllPlayback();
    };
  }, [loadBootstrap, clearSilenceTimer, stopListening]);

  const speakAndReturnToIdle = useCallback(
    async (text: string, audioUrl: string | null, done: boolean, lang: LanguageCode) => {
      setAgentText(text);
      setScreenState('speaking');
      await playReplyAudio(audioUrl, text, lang);
      if (done) {
        setScreenState('complete');
      } else {
        promptShownAtRef.current = Date.now();
        setScreenState('idle');
      }
    },
    []
  );

  const submitTranscript = useCallback(
    async (transcriptText: string) => {
      const activeToken = tokenRef.current;
      if (!elderId || !activeToken || !transcriptText.trim()) return;
      clearSilenceTimer();
      silenceRetriesRef.current = 0;
      setTurnError(null);
      setScreenState('thinking');

      const delaySec =
        promptShownAtRef.current !== null
          ? Number(((Date.now() - promptShownAtRef.current) / 1000).toFixed(2))
          : undefined;

      try {
        const resp = await apiClient.sendCheckInTurn(
          {
            elder_id: elderId,
            session_id: sessionId,
            text: transcriptText.trim(),
            response_delay_sec: delaySec,
            language_override: language,
          },
          activeToken
        );
        setSessionId(resp.session_id);
        setLastTurn(resp);
        await speakAndReturnToIdle(resp.reply_text, resp.audio_url, resp.done, language);
      } catch (err) {
        setTurnError(err instanceof Error ? err.message : 'Could not send response.');
        setScreenState('idle');
      }
    },
    [clearSilenceTimer, elderId, language, sessionId, speakAndReturnToIdle]
  );

  const handleMicPress = async () => {
    unlockBrowserAudio();
    setTurnError(null);
    voice.clearVoiceError();

    if (screenState === 'listening') {
      clearSilenceTimer();
      voice.stopListening();
      setScreenState('idle');
      return;
    }

    if (screenState === 'speaking') {
      stopAllPlayback();
      setScreenState('idle');
      return;
    }

    // Opening turn: first tap fetches personalized greeting from backend
    const activeToken = tokenRef.current;
    if (!sessionId && elderId && activeToken) {
      setScreenState('thinking');
      try {
        const opening = await apiClient.sendCheckInTurn(
          { elder_id: elderId, is_opening: true, language_override: language },
          activeToken
        );
        setSessionId(opening.session_id);
        setLastTurn(opening);
        await speakAndReturnToIdle(opening.reply_text, opening.audio_url, false, language);
        return;
      } catch (err) {
        setTurnError(err instanceof Error ? err.message : 'Unable to start check-in.');
        setScreenState('idle');
        return;
      }
    }

    // Start live voice streaming (Transcribe Streaming -> automatic Web Speech fallback)
    setScreenState('listening');
    clearSilenceTimer();
    silenceTimerRef.current = window.setTimeout(async () => {
      voice.stopListening();
      if (silenceRetriesRef.current === 0 && agentText) {
        silenceRetriesRef.current = 1;
        await speakAndReturnToIdle(agentText, null, false, language);
      } else if (elderId && tokenRef.current) {
        try {
          await apiClient.abandonCheckIn(
            { elder_id: elderId, session_id: sessionId, reason: 'elder_silent_10s' },
            tokenRef.current
          );
        } catch {
          // Best-effort abandon reporting
        }
        setScreenState('idle');
        setTurnError(
          language === 'hi-IN'
            ? 'Koi aawaz nahi sunai di. Kripya phir se button dabayein ya neeche likhein.'
            : 'No voice detected. Tap the microphone again or type your reply below.'
        );
      }
    }, SILENCE_TIMEOUT_MS);

    await voice.startListening(
      language,
      (finalText) => {
        clearSilenceTimer();
        void submitTranscript(finalText);
      },
      () => {
        clearSilenceTimer();
        setScreenState('idle');
        setShowTypeBox(true);
      }
    );
  };

  const handleTypedSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!typedInput.trim()) return;
    const text = typedInput;
    setTypedInput('');
    void submitTranscript(text);
  };

  const handleReset = () => {
    stopAllPlayback();
    voice.stopListening();
    clearSilenceTimer();
    setSessionId(null);
    setLastTurn(null);
    setAgentText('');
    setTurnError(null);
    setScreenState('idle');
  };

  if (loadingBootstrap) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-winter-cream p-6">
        <p className="text-[24px] font-bold text-winter-navy">Winter Saathi...</p>
      </div>
    );
  }

  if (bootstrapError === 'INVALID_TOKEN') {
    return (
      <div className="flex min-h-screen items-center justify-center bg-winter-cream p-6">
        <div className="max-w-md rounded-3xl border-2 border-amber-300 bg-white p-8 text-center shadow-lg">
          <AlertTriangle className="mx-auto h-14 w-14 text-amber-600" />
          <p className="mt-4 text-[24px] font-bold leading-snug text-winter-navy">
            {t.elder.invalidLink}
          </p>
        </div>
      </div>
    );
  }

  if (bootstrapError) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-winter-cream p-6">
        <div className="max-w-md rounded-3xl border-2 border-slate-300 bg-white p-8 text-center shadow-lg">
          <WifiOff className="mx-auto h-14 w-14 text-winter-slate" />
          <p className="mt-4 text-[22px] font-bold text-winter-navy">{bootstrapError}</p>
          <button
            type="button"
            onClick={() => void loadBootstrap()}
            className="mt-6 inline-flex items-center gap-2 rounded-2xl bg-winter-navy px-6 py-4 text-[22px] font-bold text-white"
          >
            <RefreshCw className="h-6 w-6" />
            {t.elder.retry}
          </button>
        </div>
      </div>
    );
  }

  const micLabel =
    screenState === 'listening'
      ? t.elder.listening
      : screenState === 'thinking'
        ? t.elder.thinking
        : screenState === 'speaking'
          ? t.elder.speaking
          : sessionId
            ? t.elder.tapToSpeak
            : t.elder.tapToStart;

  return (
    <div className="flex min-h-screen flex-col justify-between bg-winter-cream px-5 py-6 text-winter-navy">
      {/* Minimal Distraction-Free Header */}
      <header className="mx-auto flex w-full max-w-xl items-center justify-between gap-2">
        <div>
          <p className="text-lg font-bold text-winter-teal">Winter Saathi</p>
          {bootstrap && (
            <h1 className="text-[24px] font-extrabold leading-tight text-winter-navy">
              {language === 'hi-IN'
                ? `नमस्ते ${bootstrap.name.split(' ')[0]} जी`
                : `Hello ${bootstrap.name.split(' ')[0]} ji`}
            </h1>
          )}
        </div>
        <button
          type="button"
          onClick={() => setLanguage(language === 'hi-IN' ? 'en-IN' : 'hi-IN')}
          className="inline-flex min-h-[48px] items-center gap-2 rounded-2xl border-2 border-winter-navy/20 bg-white px-4 py-2 text-base font-bold text-winter-navy"
        >
          <Languages className="h-5 w-5" />
          {language === 'hi-IN' ? 'English' : 'हिन्दी'}
        </button>
      </header>

      {/* Main Voice-First Stage */}
      <main className="mx-auto my-6 flex w-full max-w-xl flex-1 flex-col items-center justify-center gap-6">
        {!isOnline && (
          <div
            role="alert"
            className="w-full rounded-2xl border-2 border-red-300 bg-red-50 p-4 text-center text-[22px] font-semibold text-red-900"
          >
            <WifiOff className="mx-auto mb-2 h-8 w-8" />
            {t.elder.offlineNotice}
          </div>
        )}

        {/* Complete / Critical State */}
        {screenState === 'complete' && lastTurn ? (
          <div
            className={`w-full rounded-3xl border-2 p-7 text-center shadow-lg ${
              lastTurn.call_emergency_112
                ? 'border-red-500 bg-red-50'
                : 'border-emerald-300 bg-white'
            }`}
          >
            {lastTurn.call_emergency_112 ? (
              <>
                <AlertTriangle className="mx-auto h-16 w-16 text-red-700" />
                <h2 className="mt-4 text-[26px] font-extrabold leading-snug text-red-900">
                  {t.elder.criticalTitle}
                </h2>
                <p className="mt-3 text-[22px] leading-relaxed text-winter-navy">{agentText}</p>
                <a
                  href="tel:112"
                  className="mt-6 flex min-h-[72px] w-full items-center justify-center gap-3 rounded-2xl bg-red-700 px-6 py-4 text-[26px] font-extrabold text-white shadow-lg hover:bg-red-800"
                >
                  <PhoneCall className="h-8 w-8" />
                  {t.elder.call112}
                </a>
                <p className="mt-4 text-[20px] font-semibold text-winter-navy">
                  {lastTurn.family_notified ? t.elder.familyInformed : t.elder.familyAlertFailed}
                </p>
              </>
            ) : (
              <>
                <CheckCircle2 className="mx-auto h-16 w-16 text-emerald-600" />
                <h2 className="mt-4 text-[26px] font-extrabold text-winter-navy">
                  {t.elder.completeTitle}
                </h2>
                <p className="mt-3 text-[22px] leading-relaxed text-winter-slate">{agentText}</p>
                <button
                  type="button"
                  onClick={handleReset}
                  className="mt-6 min-h-[56px] rounded-2xl bg-winter-navy px-6 py-3 text-[20px] font-bold text-white"
                >
                  {t.elder.startAgain}
                </button>
              </>
            )}
          </div>
        ) : (
          <>
            {/* Large Readable Agent Reply Card (>=22px) */}
            {agentText && (
              <div
                aria-live="polite"
                className="w-full rounded-3xl border-2 border-winter-teal/30 bg-white p-6 shadow-md"
              >
                <p className="text-[24px] font-semibold leading-relaxed text-winter-navy">
                  {agentText}
                </p>
              </div>
            )}

            {/* Live Partial Transcript Display */}
            {voice.partialText && (
              <div className="w-full rounded-2xl border border-sky-200 bg-sky-50 p-4 text-[22px] font-medium text-winter-navy">
                “{voice.partialText}”
              </div>
            )}

            {/* Giant Accessible Mic Button (>= 112px) */}
            <VoiceMicButton
              state={screenState}
              disabled={!isOnline}
              label={micLabel}
              onPress={() => void handleMicPress()}
            />

            {/* Mic Permission Denied / Fallback Notices */}
            {voice.micPermissionDenied && (
              <div
                role="alert"
                className="w-full rounded-2xl border-2 border-amber-300 bg-amber-50 p-4 text-[20px] font-medium text-amber-950"
              >
                {t.elder.micDeniedHelp}
              </div>
            )}

            {voice.fellBackToWebSpeech && (
              <p className="rounded-xl bg-sky-100 px-3 py-1.5 text-sm font-semibold text-winter-navy">
                Switched automatically to browser voice recognition fallback.
              </p>
            )}

            {(voice.voiceError || turnError) && (
              <div
                role="alert"
                className="w-full rounded-2xl border border-red-300 bg-red-50 p-4 text-[18px] font-medium text-red-900"
              >
                {turnError || voice.voiceError}
              </div>
            )}

            {/* Explicit Type-Instead & Fallback Toggle Controls */}
            <div className="w-full space-y-3 pt-2">
              <div className="flex flex-wrap items-center justify-center gap-3">
                <button
                  type="button"
                  onClick={() => setShowTypeBox((v) => !v)}
                  className="inline-flex min-h-[48px] items-center gap-2 rounded-2xl border border-slate-300 bg-white px-4 py-2 text-base font-semibold text-winter-navy"
                >
                  <Keyboard className="h-5 w-5" />
                  {t.elder.typeInstead}
                </button>
                <button
                  type="button"
                  onClick={() =>
                    voice.setEngine(voice.engine === 'transcribe' ? 'webspeech' : 'transcribe')
                  }
                  className="inline-flex min-h-[48px] items-center gap-2 rounded-2xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-winter-slate"
                >
                  {t.elder.fallbackToggle}:{' '}
                  {voice.engine === 'transcribe' ? 'AWS Transcribe' : 'Web Speech API'}
                </button>
              </div>

              {(showTypeBox || voice.micPermissionDenied) && (
                <form onSubmit={handleTypedSubmit} className="flex gap-2">
                  <input
                    type="text"
                    value={typedInput}
                    onChange={(e) => setTypedInput(e.target.value)}
                    placeholder={
                      language === 'hi-IN'
                        ? 'Yahan likhein (e.g. Nahi, aaj bhool gayi)'
                        : 'Type your reply here...'
                    }
                    aria-label="Type your check-in reply"
                    className="min-h-[56px] flex-1 rounded-2xl border-2 border-slate-300 bg-white px-4 text-[20px] text-winter-navy focus:border-winter-teal focus:outline-none"
                  />
                  <button
                    type="submit"
                    disabled={screenState === 'thinking' || !typedInput.trim()}
                    className="inline-flex min-h-[56px] items-center gap-2 rounded-2xl bg-winter-teal px-5 text-[20px] font-bold text-white disabled:opacity-50"
                  >
                    <Send className="h-5 w-5" />
                    {t.elder.sendReply}
                  </button>
                </form>
              )}
            </div>
          </>
        )}
      </main>

      <footer className="mx-auto w-full max-w-xl text-center text-xs text-winter-slate">
        {t.disclaimer}
      </footer>
    </div>
  );
};
