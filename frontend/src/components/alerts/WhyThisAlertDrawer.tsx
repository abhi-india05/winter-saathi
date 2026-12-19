import React from 'react';
import {
  X,
  ShieldAlert,
  Pill,
  Brain,
  CloudSnow,
  TrendingUp,
  BellRing,
  CheckCircle2,
  MessageSquareQuote,
} from 'lucide-react';
import type { AlertRecord } from '../../types';
import { RiskBadge } from '../common/RiskBadge';
import { formatDateTime, humanizeRuleFlag } from '../../utils/formatters';

interface WhyThisAlertDrawerProps {
  alert: AlertRecord | null;
  timezone: string;
  onClose: () => void;
  onAcknowledge?: (alertId: string) => void;
  isAcknowledging?: boolean;
}

export const WhyThisAlertDrawer: React.FC<WhyThisAlertDrawerProps> = ({
  alert,
  timezone,
  onClose,
  onAcknowledge,
  isAcknowledging,
}) => {
  if (!alert) return null;

  const trace = alert.trace || {};
  const safety = trace.safety_evaluation || {};
  const extracted = trace.extracted_facts || {};
  const weather = trace.weather;
  const memories = trace.memories_retrieved || [];
  const trend = trace.trend;
  const excerpts = trace.trigger_excerpts || [];
  const notification = trace.notification_attempt;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-winter-navy/40 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="why-alert-title"
    >
      <div className="flex h-full w-full max-w-xl flex-col bg-white shadow-2xl">
        {/* Header */}
        <div className="flex items-start justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <div className="flex items-center gap-2.5">
              <h2 id="why-alert-title" className="text-lg font-bold text-winter-navy">
                Why This Alert Fired
              </h2>
              <RiskBadge level={alert.risk_level} size="sm" />
            </div>
            <p className="mt-1 text-xs text-winter-slate">
              {formatDateTime(alert.ts, timezone)} · Kind:{' '}
              <span className="font-semibold">{alert.kind}</span>
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close Why This Alert drawer"
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-winter-navy"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Scrollable Evidence Body */}
        <div className="flex-1 space-y-5 overflow-y-auto px-6 py-5 text-sm">
          {/* 1. Primary Reasons */}
          <section className="rounded-xl border border-red-200/70 bg-red-50/50 p-4">
            <h3 className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-red-900">
              <ShieldAlert className="h-4 w-4" />
              Key Reasons
            </h3>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-winter-navy">
              {alert.reasons.map((r, i) => (
                <li key={i}>{r}</li>
              ))}
            </ul>
          </section>

          {/* 2. Risk Decision & Deterministic Rules */}
          <section className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <h3 className="text-xs font-bold uppercase tracking-wide text-winter-slate">
              Model vs. Deterministic Safety Layer
            </h3>
            <div className="mt-2.5 grid grid-cols-2 gap-3">
              <div className="rounded-lg bg-white p-2.5 border border-slate-200">
                <span className="block text-xs text-slate-500">Initial Model Assessment</span>
                <span className="mt-1 inline-block font-semibold uppercase text-winter-navy">
                  {safety.model_risk || 'low'}
                </span>
              </div>
              <div className="rounded-lg bg-white p-2.5 border border-slate-200">
                <span className="block text-xs text-slate-500">Final Safety Risk</span>
                <span className="mt-1 inline-block font-bold uppercase text-red-700">
                  {safety.final_risk || alert.risk_level}
                </span>
              </div>
            </div>
            {(safety.rule_flags || []).length > 0 && (
              <div className="mt-3">
                <span className="text-xs font-semibold text-winter-slate">
                  Deterministic Rules Triggered:
                </span>
                <ul className="mt-1.5 space-y-1">
                  {safety.rule_flags!.map((flag) => (
                    <li
                      key={flag}
                      className="rounded-lg bg-amber-50 px-2.5 py-1.5 text-xs font-medium text-amber-950 border border-amber-200"
                    >
                      {humanizeRuleFlag(flag)}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </section>

          {/* 3. Symptoms & Medications */}
          <section className="rounded-xl border border-slate-200 p-4">
            <h3 className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-winter-slate">
              <Pill className="h-4 w-4 text-winter-teal" />
              Detected Symptoms & Medicines
            </h3>
            <div className="mt-2.5 space-y-2 text-xs">
              <div>
                <span className="font-semibold text-winter-navy">Symptoms: </span>
                {(extracted.symptoms || []).length > 0
                  ? extracted.symptoms!.map((s) => `${s.name} (${s.severity})`).join(', ')
                  : 'None structured'}
              </div>
              <div>
                <span className="font-semibold text-winter-navy">Medicines checked: </span>
                {(extracted.medicines || []).length > 0
                  ? extracted.medicines!.map((m) => `${m.name}: ${m.status}`).join(' · ')
                  : 'Not explicitly updated'}
              </div>
              <div>
                <span className="font-semibold text-winter-navy">Room Warmth: </span>
                {extracted.room_warm === true
                  ? 'Warm / Heated'
                  : extracted.room_warm === false
                    ? 'Cold / Unheated'
                    : 'Not reported'}
              </div>
            </div>
          </section>

          {/* 4. Triggering Transcript Excerpts */}
          {excerpts.length > 0 && (
            <section className="rounded-xl border border-slate-200 p-4">
              <h3 className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-winter-slate">
                <MessageSquareQuote className="h-4 w-4 text-winter-sky" />
                Conversation Excerpt
              </h3>
              <div className="mt-2.5 space-y-2">
                {excerpts.map((turn, idx) => (
                  <div
                    key={idx}
                    className={`rounded-lg px-3 py-2 text-xs ${
                      turn.role === 'elder'
                        ? 'bg-winter-mist text-winter-navy font-medium'
                        : 'bg-slate-50 text-winter-slate'
                    }`}
                  >
                    <span className="mr-1.5 font-bold uppercase">{turn.role}:</span>
                    {turn.text}
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* 5. Retrieved Memories (RAG) */}
          <section className="rounded-xl border border-slate-200 p-4">
            <h3 className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-winter-slate">
              <Brain className="h-4 w-4 text-winter-teal" />
              Retrieved Historical Memories
            </h3>
            {memories.length === 0 ? (
              <p className="mt-2 text-xs text-slate-500">
                No prior memories were matched for this alert.
              </p>
            ) : (
              <ul className="mt-2 space-y-2">
                {memories.map((m, idx) => (
                  <li key={idx} className="rounded-lg bg-winter-cream p-2.5 text-xs">
                    <div className="flex items-center justify-between text-[11px] text-slate-500">
                      <span>{formatDateTime(m.ts, timezone)}</span>
                      <span>Similarity: {Math.round(m.similarity * 100)}%</span>
                    </div>
                    <p className="mt-1 text-winter-navy">{m.summary}</p>
                  </li>
                ))}
              </ul>
            )}
          </section>

          {/* 6. Weather & Trends */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <section className="rounded-xl border border-slate-200 p-3.5">
              <h3 className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-winter-slate">
                <CloudSnow className="h-4 w-4 text-winter-sky" />
                Weather & AQI
              </h3>
              {weather?.available ? (
                <div className="mt-2 text-xs text-winter-navy space-y-1">
                  <p className="font-semibold">
                    {weather.city}: {weather.temp_c}°C ({weather.condition})
                  </p>
                  <p>
                    AQI: {weather.aqi ?? 'N/A'}{' '}
                    {weather.aqi_category ? `(${weather.aqi_category})` : ''}
                  </p>
                </div>
              ) : (
                <p className="mt-2 text-xs text-slate-500">
                  {weather?.error || 'Weather context unavailable at check-in time.'}
                </p>
              )}
            </section>

            <section className="rounded-xl border border-slate-200 p-3.5">
              <h3 className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-winter-slate">
                <TrendingUp className="h-4 w-4 text-winter-teal" />
                Relevant Trends
              </h3>
              {trend ? (
                <div className="mt-2 text-xs text-winter-navy space-y-1">
                  <p>Adherence streak: {trend.adherence_streak}d</p>
                  <p>
                    Symptoms: {trend.symptom_count_last_7d} (7d) vs {trend.symptom_count_prev_7d}{' '}
                    (prior)
                  </p>
                  <p>Mood trend: {trend.mood_trend}</p>
                </div>
              ) : (
                <p className="mt-2 text-xs text-slate-500">Trend snapshot not attached.</p>
              )}
            </section>
          </div>

          {/* 7. Notification Delivery Audit */}
          <section className="rounded-xl border border-slate-200 p-4">
            <h3 className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-winter-slate">
              <BellRing className="h-4 w-4 text-winter-amber" />
              Notification Actions Attempted
            </h3>
            <div className="mt-2 space-y-1 text-xs text-winter-navy">
              <p>
                <span className="font-semibold">Status:</span>{' '}
                <span className="uppercase font-bold">{alert.status}</span> (
                {alert.publication_status})
              </p>
              <p>
                <span className="font-semibold">Recipients:</span>{' '}
                {alert.recipients.map((r) => `${r.name} (${r.role} · ${r.address})`).join(', ') ||
                  'Dashboard only'}
              </p>
              {notification?.delivery_note && (
                <p className="text-slate-600">{notification.delivery_note}</p>
              )}
              {alert.acknowledged_by && (
                <p className="text-emerald-800 font-medium">
                  Acknowledged by {alert.acknowledged_by} at{' '}
                  {formatDateTime(alert.acknowledged_at, timezone)}
                </p>
              )}
            </div>
          </section>
        </div>

        {/* Footer Actions */}
        <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50 px-6 py-4">
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-winter-navy hover:bg-slate-100"
          >
            Close
          </button>
          {alert.status !== 'acknowledged' && onAcknowledge ? (
            <button
              type="button"
              disabled={isAcknowledging}
              onClick={() => onAcknowledge(alert.alert_id)}
              className="inline-flex items-center gap-2 rounded-xl bg-winter-navy px-4 py-2 text-sm font-semibold text-white hover:bg-winter-slate disabled:opacity-60"
            >
              <CheckCircle2 className="h-4 w-4" />
              {isAcknowledging ? 'Acknowledging...' : 'Acknowledge Alert'}
            </button>
          ) : (
            <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-emerald-700">
              <CheckCircle2 className="h-4 w-4" />
              Acknowledged
            </span>
          )}
        </div>
      </div>
    </div>
  );
};
