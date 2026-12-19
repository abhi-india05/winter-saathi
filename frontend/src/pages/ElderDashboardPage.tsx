import React, { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Settings,
  CloudSnow,
  Pill,
  AlertOctagon,
  Plane,
  CheckCircle2,
  Brain,
  HelpCircle,
  Calendar,
} from 'lucide-react';
import { FamilyLayout } from '../components/layout/FamilyLayout';
import { RiskBadge } from '../components/common/RiskBadge';
import { SkeletonCard } from '../components/common/SkeletonCard';
import { EmptyState } from '../components/common/EmptyState';
import { TrendChips } from '../components/dashboard/TrendChips';
import { WellbeingTrendChart } from '../components/charts/WellbeingTrendChart';
import { WhyThisAlertDrawer } from '../components/alerts/WhyThisAlertDrawer';
import { useElderProfile, useUpdateElder } from '../features/elders/useElders';
import { useElderCheckIns } from '../features/checkins/useCheckIns';
import { useElderTrends } from '../features/trends/useTrends';
import { useAcknowledgeAlert, useElderAlerts } from '../features/alerts/useAlerts';
import { useElderMemories } from '../features/memory/useMemories';
import { useToast } from '../contexts/ToastContext';
import type { AlertRecord } from '../types';
import { formatDateTime } from '../utils/formatters';

export const ElderDashboardPage: React.FC = () => {
  const { id: elderId } = useParams<{ id: string }>();
  const { notify } = useToast();
  const [selectedAlert, setSelectedAlert] = useState<AlertRecord | null>(null);

  const profileQ = useElderProfile(elderId);
  const checkinsQ = useElderCheckIns(elderId, 14);
  const trendsQ = useElderTrends(elderId);
  const alertsQ = useElderAlerts(elderId);
  const memoriesQ = useElderMemories(elderId);
  const ackMutation = useAcknowledgeAlert(elderId);
  const updateElderMutation = useUpdateElder(elderId || '');

  const elder = profileQ.data;
  const checkins = checkinsQ.data || [];
  const alerts = alertsQ.data || [];
  const memories = memoriesQ.data || [];
  const trends = trendsQ.data?.trends;
  const weather = trendsQ.data?.weather;

  const latestCheckIn = checkins[0] || null;
  const currentRisk = latestCheckIn?.risk_level || 'low';

  const handleAcknowledge = async (alertId: string) => {
    try {
      const updated = await ackMutation.mutateAsync(alertId);
      setSelectedAlert(updated);
      notify('Alert acknowledged.', 'success');
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Failed to acknowledge alert.', 'error');
    }
  };

  const handleToggleFestiveMode = async () => {
    if (!elder) return;
    try {
      const next = !elder.festive_mode;
      await updateElderMutation.mutateAsync({ festive_mode: next });
      notify(
        next
          ? 'Festive Travel Mode enabled (3 daily check-ins scheduled).'
          : 'Festive Travel Mode disabled.',
        'success'
      );
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Could not update travel mode.', 'error');
    }
  };

  if (profileQ.isLoading) {
    return (
      <FamilyLayout>
        <div className="space-y-4">
          <SkeletonCard lines={3} />
          <SkeletonCard lines={5} />
        </div>
      </FamilyLayout>
    );
  }

  if (profileQ.error || !elder) {
    return (
      <FamilyLayout>
        <EmptyState
          title="Elder profile could not be loaded"
          description={(profileQ.error as Error)?.message || 'The requested profile was not found.'}
          action={
            <Link
              to="/family"
              className="rounded-xl bg-winter-navy px-4 py-2 text-sm font-semibold text-white"
            >
              Back to Family Home
            </Link>
          }
        />
      </FamilyLayout>
    );
  }

  return (
    <FamilyLayout>
      {/* Top Breadcrumb & Actions */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link
            to="/family"
            className="inline-flex items-center gap-1 text-xs font-semibold text-winter-teal hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            All Elders
          </Link>
          <div className="mt-1 flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-bold text-winter-navy">{elder.name}</h1>
            <RiskBadge level={currentRisk} />
            {elder.festive_mode && (
              <span className="inline-flex items-center gap-1 rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-800">
                <Plane className="h-3.5 w-3.5" />
                Festive Travel Mode Active
              </span>
            )}
          </div>
          <p className="mt-1 text-xs text-winter-slate">
            Age {elder.age} · {elder.city} ({elder.timezone}) · Conditions:{' '}
            {elder.conditions.join(', ') || 'None listed'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            disabled={updateElderMutation.isPending}
            onClick={handleToggleFestiveMode}
            className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-semibold transition ${
              elder.festive_mode
                ? 'border-indigo-300 bg-indigo-600 text-white hover:bg-indigo-700'
                : 'border-slate-300 bg-white text-winter-navy hover:bg-slate-50'
            }`}
          >
            <Plane className="h-4 w-4" />
            {elder.festive_mode ? 'Disable Festive Mode' : 'Enable Festive Travel Mode'}
          </button>
          <Link
            to={`/family/elder/${elder.elder_id}/profile`}
            className="inline-flex items-center gap-1.5 rounded-xl bg-winter-navy px-4 py-2 text-xs font-semibold text-white hover:bg-winter-slate"
          >
            <Settings className="h-4 w-4" />
            Edit Profile & Link
          </Link>
        </div>
      </div>

      {/* Weather + Status Summary Grid */}
      <div className="mt-6 grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
          <h2 className="text-sm font-bold uppercase tracking-wide text-winter-slate">
            Current Wellbeing Status
          </h2>
          {latestCheckIn ? (
            <div className="mt-3 space-y-2 text-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-winter-navy">
                  Last Check-In: {formatDateTime(latestCheckIn.ts, elder.timezone)}
                </span>
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold uppercase text-winter-slate">
                  {latestCheckIn.status}
                </span>
              </div>
              {latestCheckIn.reasons.length > 0 ? (
                <ul className="list-disc space-y-1 pl-5 text-xs text-winter-slate">
                  {latestCheckIn.reasons.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-emerald-800">
                  No concerning symptoms or safety rules triggered in the most recent check-in.
                </p>
              )}
            </div>
          ) : (
            <p className="mt-3 text-sm text-winter-slate">No check-ins recorded yet.</p>
          )}
        </div>

        <div className="rounded-2xl border border-sky-200 bg-gradient-to-br from-sky-50 to-white p-5 shadow-sm">
          <h2 className="flex items-center gap-2 text-sm font-bold uppercase tracking-wide text-winter-navy">
            <CloudSnow className="h-4 w-4 text-winter-sky" />
            Winter Weather & AQI
          </h2>
          {weather?.available ? (
            <div className="mt-3">
              <p className="text-2xl font-bold text-winter-navy">
                {weather.temp_c}°C{' '}
                <span className="text-sm font-medium text-winter-slate">{weather.city}</span>
              </p>
              <p className="mt-1 text-xs text-winter-slate">{weather.condition}</p>
              <p className="mt-2 text-xs font-semibold text-winter-navy">
                AQI: {weather.aqi ?? 'N/A'}{' '}
                {weather.aqi_category ? `(${weather.aqi_category})` : ''}
              </p>
              <p className="mt-1 text-[11px] text-slate-500">
                Outdoor temp is paired with indoor room-warmth answers during check-ins.
              </p>
            </div>
          ) : (
            <p className="mt-3 text-xs text-winter-slate">
              {weather?.error || 'Live weather unavailable right now.'}
            </p>
          )}
        </div>
      </div>

      {/* Deterministic Trend Chips */}
      {trends && (
        <section className="mt-6">
          <h2 className="mb-3 text-sm font-bold uppercase tracking-wide text-winter-slate">
            Computed Wellbeing Trends
          </h2>
          <TrendChips trends={trends} />
        </section>
      )}

      {/* Alerts Feed + Chart */}
      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Alerts */}
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-base font-bold text-winter-navy">
              <AlertOctagon className="h-5 w-5 text-red-700" />
              Wellbeing Alerts ({alerts.length})
            </h2>
          </div>

          {alerts.length === 0 ? (
            <p className="mt-4 text-sm text-winter-slate">No alerts triggered for this elder.</p>
          ) : (
            <ul className="mt-4 space-y-3">
              {alerts.map((alert) => (
                <li
                  key={alert.alert_id}
                  className="rounded-xl border border-slate-200 bg-winter-cream/50 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <RiskBadge level={alert.risk_level} size="sm" />
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-bold uppercase ${
                          alert.status === 'failed'
                            ? 'bg-red-100 text-red-900'
                            : alert.status === 'acknowledged'
                              ? 'bg-emerald-100 text-emerald-900'
                              : 'bg-sky-100 text-sky-900'
                        }`}
                      >
                        {alert.status}
                      </span>
                    </div>
                    <span className="text-xs text-slate-500">
                      {formatDateTime(alert.ts, elder.timezone)}
                    </span>
                  </div>
                  <p className="mt-2 text-sm font-medium text-winter-navy">
                    {alert.reasons[0] || alert.message}
                  </p>
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setSelectedAlert(alert)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-winter-navy px-3 py-1.5 text-xs font-semibold text-white hover:bg-winter-slate"
                    >
                      <HelpCircle className="h-3.5 w-3.5" />
                      Why this alert?
                    </button>
                    {alert.status !== 'acknowledged' && (
                      <button
                        type="button"
                        disabled={ackMutation.isPending}
                        onClick={() => void handleAcknowledge(alert.alert_id)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-winter-navy hover:bg-slate-50"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Acknowledge
                      </button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* Chart + Medicines */}
        <div className="space-y-6">
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-3 text-base font-bold text-winter-navy">
              14-Day Risk & Symptom Trajectory
            </h2>
            <WellbeingTrendChart checkins={checkins} timezone={elder.timezone} />
          </section>

          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="flex items-center gap-2 text-base font-bold text-winter-navy">
              <Pill className="h-4 w-4 text-winter-teal" />
              Scheduled Medicines
            </h2>
            <ul className="mt-3 divide-y divide-slate-100 text-sm">
              {elder.medicines.map((med, i) => (
                <li key={med.med_id || i} className="flex items-center justify-between py-2">
                  <div>
                    <span className="font-semibold text-winter-navy">{med.name}</span>
                    <span className="ml-2 text-xs text-winter-slate">
                      {med.dose} · {med.purpose}
                    </span>
                  </div>
                  <span className="rounded-lg bg-winter-mist px-2.5 py-1 text-xs font-semibold text-winter-navy">
                    {med.time}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        </div>
      </div>

      {/* 14-Day Check-In Timeline & Retrieved Memories */}
      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-3">
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
          <h2 className="flex items-center gap-2 text-base font-bold text-winter-navy">
            <Calendar className="h-4 w-4 text-winter-teal" />
            14-Day Check-In Timeline
          </h2>
          {checkins.length === 0 ? (
            <p className="mt-4 text-sm text-winter-slate">
              No check-ins recorded in the last 14 days.
            </p>
          ) : (
            <ul className="mt-4 divide-y divide-slate-100">
              {checkins.map((c) => {
                const extracted = c.extracted as {
                  symptoms?: Array<{ name: string; severity: string }>;
                  medicines?: Array<{ name: string; status: string }>;
                  mood?: string;
                  room_warm?: boolean | null;
                };
                return (
                  <li key={`${c.session_id}-${c.ts}`} className="py-3.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-semibold text-winter-navy">
                          {formatDateTime(c.ts, elder.timezone)}
                        </span>
                        <RiskBadge level={c.risk_level} size="sm" />
                        <span className="text-xs uppercase text-slate-500">{c.status}</span>
                      </div>
                      {c.response_delay_sec !== null && (
                        <span className="text-xs text-slate-500">
                          Reply delay: {c.response_delay_sec}s
                        </span>
                      )}
                    </div>
                    <div className="mt-1.5 flex flex-wrap gap-2 text-xs text-winter-slate">
                      {extracted.mood && (
                        <span className="rounded bg-slate-100 px-2 py-0.5">
                          Mood: {extracted.mood}
                        </span>
                      )}
                      {extracted.room_warm !== undefined && extracted.room_warm !== null && (
                        <span className="rounded bg-slate-100 px-2 py-0.5">
                          Room: {extracted.room_warm ? 'Warm' : 'Cold'}
                        </span>
                      )}
                      {(extracted.medicines || []).map((m, i) => (
                        <span
                          key={i}
                          className={`rounded px-2 py-0.5 font-medium ${
                            m.status === 'missed'
                              ? 'bg-amber-100 text-amber-900'
                              : 'bg-emerald-100 text-emerald-900'
                          }`}
                        >
                          {m.name}: {m.status}
                        </span>
                      ))}
                      {(extracted.symptoms || []).map((s, i) => (
                        <span
                          key={i}
                          className="rounded bg-red-50 px-2 py-0.5 text-red-900 font-medium"
                        >
                          {s.name} ({s.severity})
                        </span>
                      ))}
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="flex items-center gap-2 text-base font-bold text-winter-navy">
            <Brain className="h-4 w-4 text-winter-teal" />
            Check-In Memories (RAG)
          </h2>
          {memories.length === 0 ? (
            <p className="mt-4 text-xs text-winter-slate">
              Memories are created after each completed check-in.
            </p>
          ) : (
            <ul className="mt-4 space-y-3">
              {memories.slice(0, 8).map((m) => (
                <li key={m.ts} className="rounded-xl bg-winter-cream p-3 text-xs">
                  <div className="flex items-center justify-between text-[11px] text-slate-500">
                    <span>{formatDateTime(m.ts, elder.timezone)}</span>
                    <RiskBadge level={m.risk_level} size="sm" />
                  </div>
                  <p className="mt-1.5 text-winter-navy">{m.summary}</p>
                  <div className="mt-2 flex flex-wrap gap-1">
                    {m.tags.map((tag) => (
                      <span
                        key={tag}
                        className="rounded-full bg-white px-2 py-0.5 text-[10px] font-semibold text-winter-slate border border-slate-200"
                      >
                        #{tag}
                      </span>
                    ))}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      {/* Explainable "Why this alert?" Drawer */}
      <WhyThisAlertDrawer
        alert={selectedAlert}
        timezone={elder.timezone}
        onClose={() => setSelectedAlert(null)}
        onAcknowledge={(aid) => void handleAcknowledge(aid)}
        isAcknowledging={ackMutation.isPending}
      />
    </FamilyLayout>
  );
};
