import React from 'react';
import { Link } from 'react-router-dom';
import {
  UserPlus,
  Bell,
  Clock,
  MapPin,
  Plane,
  ChevronRight,
  Settings,
  AlertTriangle,
} from 'lucide-react';
import { FamilyLayout } from '../components/layout/FamilyLayout';
import { RiskBadge } from '../components/common/RiskBadge';
import { SkeletonCard } from '../components/common/SkeletonCard';
import { EmptyState } from '../components/common/EmptyState';
import { useEldersList } from '../features/elders/useElders';
import { formatDateTime } from '../utils/formatters';

export const FamilyHomePage: React.FC = () => {
  const { data: elders, isLoading, error, refetch } = useEldersList();

  return (
    <FamilyLayout>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-winter-navy">Your Elders</h1>
          <p className="mt-1 text-sm text-winter-slate">
            Daily winter wellbeing check-in status, risk signals, and recent alerts.
          </p>
        </div>
        <Link
          to="/family/elder/new/profile"
          className="inline-flex items-center gap-2 rounded-xl bg-winter-navy px-4 py-2.5 text-sm font-semibold text-white hover:bg-winter-slate"
        >
          <UserPlus className="h-4 w-4" />
          Add Elder
        </Link>
      </div>

      {isLoading && (
        <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-2">
          <SkeletonCard lines={4} />
          <SkeletonCard lines={4} />
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="mt-6 rounded-2xl border border-red-200 bg-red-50 p-5 text-sm text-red-900"
        >
          <p className="font-semibold">Could not load elders: {(error as Error).message}</p>
          <button
            type="button"
            onClick={() => void refetch()}
            className="mt-3 rounded-lg bg-red-700 px-3 py-1.5 text-xs font-semibold text-white"
          >
            Try Again
          </button>
        </div>
      )}

      {!isLoading && !error && elders && elders.length === 0 && (
        <div className="mt-6">
          <EmptyState
            title="No elders registered yet"
            description="Create a profile with medicines, conditions, emergency contacts, and consent to start daily voice check-ins."
            action={
              <Link
                to="/family/elder/new/profile"
                className="inline-flex items-center gap-2 rounded-xl bg-winter-teal px-4 py-2.5 text-sm font-semibold text-white"
              >
                <UserPlus className="h-4 w-4" />
                Onboard First Elder
              </Link>
            }
          />
        </div>
      )}

      {!isLoading && elders && elders.length > 0 && (
        <div className="mt-6 grid grid-cols-1 gap-5 md:grid-cols-2">
          {elders.map((elder) => {
            const latest = elder.latest_checkin;
            const risk = latest?.risk_level || 'low';
            const unacked = elder.unacknowledged_alert_count || 0;

            return (
              <div
                key={elder.elder_id}
                className="flex flex-col justify-between rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm transition hover:border-winter-teal/50 hover:shadow-md"
              >
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <h2 className="text-xl font-bold text-winter-navy">{elder.name}</h2>
                        <span className="text-sm text-winter-slate">Age {elder.age}</span>
                      </div>
                      <p className="mt-1 flex items-center gap-1.5 text-xs text-winter-slate">
                        <MapPin className="h-3.5 w-3.5 text-winter-teal" />
                        {elder.city} · {elder.language === 'hi-IN' ? 'Hindi' : 'English'}
                      </p>
                    </div>
                    <RiskBadge level={risk} />
                  </div>

                  <div className="mt-4 flex flex-wrap gap-2">
                    {elder.festive_mode && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-800 border border-indigo-200">
                        <Plane className="h-3.5 w-3.5" />
                        Festive Travel Mode
                      </span>
                    )}
                    {unacked > 0 && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-red-50 px-2.5 py-1 text-xs font-semibold text-red-800 border border-red-200">
                        <Bell className="h-3.5 w-3.5" />
                        {unacked} active alert{unacked > 1 ? 's' : ''}
                      </span>
                    )}
                  </div>

                  <div className="mt-4 rounded-xl bg-winter-cream/80 p-3.5 text-xs text-winter-slate">
                    <div className="flex items-center justify-between">
                      <span className="flex items-center gap-1.5 font-semibold text-winter-navy">
                        <Clock className="h-3.5 w-3.5 text-winter-teal" />
                        Last check-in: {formatDateTime(latest?.ts, elder.timezone)}
                      </span>
                      <span className="uppercase font-semibold">{latest?.status || 'pending'}</span>
                    </div>
                    {latest?.reasons && latest.reasons.length > 0 && (
                      <p className="mt-1.5 flex items-start gap-1.5 text-amber-900">
                        <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                        <span>{latest.reasons[0]}</span>
                      </p>
                    )}
                  </div>
                </div>

                <div className="mt-5 flex items-center justify-between gap-3 border-t border-slate-100 pt-4">
                  <Link
                    to={`/family/elder/${elder.elder_id}/profile`}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-winter-slate hover:text-winter-navy"
                  >
                    <Settings className="h-4 w-4" />
                    Profile & Elder Link
                  </Link>
                  <Link
                    to={`/family/elder/${elder.elder_id}`}
                    className="inline-flex items-center gap-1 rounded-xl bg-winter-navy px-3.5 py-2 text-xs font-semibold text-white hover:bg-winter-slate"
                  >
                    Open Dashboard
                    <ChevronRight className="h-4 w-4" />
                  </Link>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </FamilyLayout>
  );
};
