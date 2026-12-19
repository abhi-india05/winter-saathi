import type { LanguageCode } from '../../types';

let sharedAudioEl: HTMLAudioElement | null = null;
let audioUnlocked = false;

/**
 * Unlocks browser audio playback on the elder's first microphone tap
 * (required by iOS Safari / mobile Chrome autoplay policies).
 */
export function unlockBrowserAudio(): void {
  if (audioUnlocked || typeof window === 'undefined') return;
  try {
    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (AudioCtx) {
      const ctx = new AudioCtx();
      const buffer = ctx.createBuffer(1, 1, 22050);
      const source = ctx.createBufferSource();
      source.buffer = buffer;
      source.connect(ctx.destination);
      source.start(0);
      void ctx.close();
    }
    if (!sharedAudioEl) {
      sharedAudioEl = new Audio();
    }
    audioUnlocked = true;
  } catch {
    // Non-fatal; playback will still attempt browser speech synthesis fallback
  }
}

export function stopAllPlayback(): void {
  if (sharedAudioEl) {
    sharedAudioEl.pause();
    sharedAudioEl.currentTime = 0;
  }
  if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
    window.speechSynthesis.cancel();
  }
}

export function speakWithBrowserTTS(text: string, language: LanguageCode): Promise<void> {
  return new Promise((resolve) => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) {
      resolve();
      return;
    }
    try {
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = language;
      utterance.rate = 0.92;
      utterance.onend = () => resolve();
      utterance.onerror = () => resolve();
      window.speechSynthesis.speak(utterance);
    } catch {
      resolve();
    }
  });
}

export async function playReplyAudio(
  audioUrl: string | null,
  replyText: string,
  language: LanguageCode
): Promise<'polly' | 'browser_tts'> {
  stopAllPlayback();
  if (audioUrl) {
    try {
      if (!sharedAudioEl) {
        sharedAudioEl = new Audio();
      }
      sharedAudioEl.src = audioUrl;
      await new Promise<void>((resolve, reject) => {
        if (!sharedAudioEl) return resolve();
        sharedAudioEl.onended = () => resolve();
        sharedAudioEl.onerror = () => reject(new Error('Polly audio playback failed'));
        const playPromise = sharedAudioEl.play();
        if (playPromise) {
          playPromise.catch(reject);
        }
      });
      return 'polly';
    } catch {
      // Automatic fallback to browser speech synthesis when Polly URL fails
    }
  }
  await speakWithBrowserTTS(replyText, language);
  return 'browser_tts';
}
