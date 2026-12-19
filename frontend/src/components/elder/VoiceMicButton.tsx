import React from 'react';
import { Mic, MicOff, Loader2, Volume2 } from 'lucide-react';

export type ElderScreenState = 'idle' | 'listening' | 'thinking' | 'speaking' | 'complete';

interface VoiceMicButtonProps {
  state: ElderScreenState;
  disabled?: boolean;
  label: string;
  onPress: () => void;
}

export const VoiceMicButton: React.FC<VoiceMicButtonProps> = ({
  state,
  disabled,
  label,
  onPress,
}) => {
  const isListening = state === 'listening';
  const isThinking = state === 'thinking';
  const isSpeaking = state === 'speaking';

  const circleClasses = isListening
    ? 'bg-red-600 text-white ring-8 ring-red-200 animate-pulse'
    : isThinking
      ? 'bg-winter-sky text-white'
      : isSpeaking
        ? 'bg-winter-teal text-white ring-8 ring-teal-200'
        : 'bg-winter-navy text-white hover:bg-winter-slate ring-8 ring-slate-200';

  return (
    <div className="flex flex-col items-center gap-4">
      <button
        type="button"
        disabled={disabled || isThinking}
        onClick={onPress}
        aria-label={label}
        data-testid="elder-mic-button"
        className={`flex h-32 w-32 min-h-[112px] min-w-[112px] items-center justify-center rounded-full shadow-xl transition focus:outline-none focus:ring-4 focus:ring-amber-400 disabled:opacity-60 ${circleClasses}`}
      >
        {isThinking ? (
          <Loader2 className="h-14 w-14 animate-spin" />
        ) : isSpeaking ? (
          <Volume2 className="h-14 w-14" />
        ) : isListening ? (
          <MicOff className="h-14 w-14" />
        ) : (
          <Mic className="h-14 w-14" />
        )}
      </button>
      <p className="text-center text-[24px] font-bold leading-snug text-winter-navy">{label}</p>
    </div>
  );
};
