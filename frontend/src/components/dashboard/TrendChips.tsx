import React from 'react';
import { Pill, Activity, Clock, Heart, CalendarX, Sparkles } from 'lucide-react';
import type { TrendStats } from '../../types';

export const TrendChips: React.FC<{ trends: TrendStats }> = ({ trends }) => {
  const chips = [
    {
      icon: Pill,
      label: 'Adherence Streak',
      value: `${trends.adherence_streak} day${trends.adherence_streak === 1 ? '' : 's'}`,
      tone:
        trends.adherence_streak >= 3
          ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
          : 'bg-amber-50 border-amber-200 text-amber-900',
    },
    {
      icon: Activity,
      label: 'Symptoms (7d vs prior 7d)',
      value: `${trends.symptom_count_last_7d} vs ${trends.symptom_count_prev_7d}`,
      tone:
        trends.symptom_delta_7d > 0
          ? 'bg-amber-50 border-amber-200 text-amber-900'
          : 'bg-sky-50 border-sky-200 text-winter-navy',
    },
    {
      icon: Clock,
      label: 'Reply Speed Trend',
      value:
        trends.response_delay_last_3d_avg !== null
          ? `${trends.response_delay_last_3d_avg}s (${trends.response_delay_trend})`
          : 'Building baseline',
      tone:
        trends.response_delay_trend === 'increasing'
          ? 'bg-amber-50 border-amber-200 text-amber-900'
          : 'bg-slate-50 border-slate-200 text-winter-navy',
    },
    {
      icon: Heart,
      label: 'Low Mood (7d)',
      value: `${Math.round(trends.mood_low_share_7d * 100)}% (${trends.mood_trend})`,
      tone:
        trends.mood_trend === 'declining'
          ? 'bg-amber-50 border-amber-200 text-amber-900'
          : 'bg-slate-50 border-slate-200 text-winter-navy',
    },
    {
      icon: CalendarX,
      label: 'Missed Check-Ins (7d)',
      value: `${trends.missed_checkins_7d} missed`,
      tone:
        trends.consecutive_missed_checkins > 0
          ? 'bg-red-50 border-red-200 text-red-900'
          : 'bg-slate-50 border-slate-200 text-winter-navy',
    },
  ];

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {chips.map((c) => {
          const Icon = c.icon;
          return (
            <div key={c.label} className={`rounded-xl border p-3.5 ${c.tone}`}>
              <div className="flex items-center gap-2 text-xs font-medium opacity-80">
                <Icon className="h-4 w-4 shrink-0" />
                <span>{c.label}</span>
              </div>
              <p className="mt-1.5 text-sm font-bold">{c.value}</p>
            </div>
          );
        })}
      </div>
      {trends.new_symptoms_14d.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 rounded-xl border border-amber-200 bg-amber-50/70 px-3.5 py-2 text-xs text-amber-950">
          <Sparkles className="h-4 w-4 text-amber-700" />
          <span className="font-semibold">New symptom(s) not seen in prior 14 days:</span>
          {trends.new_symptoms_14d.map((s) => (
            <span
              key={s}
              className="rounded-full bg-amber-200/70 px-2.5 py-0.5 font-semibold capitalize"
            >
              {s}
            </span>
          ))}
        </div>
      )}
    </div>
  );
};
