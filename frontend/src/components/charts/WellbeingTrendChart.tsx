import React from 'react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { CheckInRecord } from '../../types';
import { formatShortDate } from '../../utils/formatters';

const RISK_SCORE: Record<string, number> = { low: 1, moderate: 2, high: 3, critical: 4 };

export const WellbeingTrendChart: React.FC<{ checkins: CheckInRecord[]; timezone: string }> = ({
  checkins,
  timezone,
}) => {
  const data = [...checkins]
    .reverse()
    .slice(-14)
    .map((c) => {
      const syms = Array.isArray((c.extracted as { symptoms?: unknown[] })?.symptoms)
        ? (c.extracted as { symptoms: unknown[] }).symptoms.length
        : 0;
      return {
        date: formatShortDate(c.ts, timezone),
        symptoms: syms,
        riskScore: RISK_SCORE[c.risk_level] || 1,
        delaySec: c.response_delay_sec ?? 0,
      };
    });

  if (data.length === 0) {
    return (
      <div className="flex h-52 items-center justify-center rounded-xl bg-winter-mist/50 text-sm text-winter-slate">
        No check-in history yet to chart.
      </div>
    );
  }

  return (
    <div className="h-56 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
          <defs>
            <linearGradient id="wsRiskGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#1D6F7A" stopOpacity={0.35} />
              <stop offset="95%" stopColor="#1D6F7A" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
          <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#475569' }} />
          <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#475569' }} />
          <Tooltip
            contentStyle={{
              borderRadius: '12px',
              border: '1px solid #CBD5E1',
              fontSize: '12px',
            }}
          />
          <Area
            type="monotone"
            dataKey="riskScore"
            name="Risk Score (1-4)"
            stroke="#1D6F7A"
            strokeWidth={2}
            fill="url(#wsRiskGrad)"
          />
          <Area
            type="monotone"
            dataKey="symptoms"
            name="Symptoms Reported"
            stroke="#C97A16"
            strokeWidth={2}
            fill="none"
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
};
