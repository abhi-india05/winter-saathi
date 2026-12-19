import React from 'react';
import { RISK_STYLES } from '../../constants/config';
import type { RiskLevel } from '../../types';

export const RiskBadge: React.FC<{ level: RiskLevel; size?: 'sm' | 'md' }> = ({
  level,
  size = 'md',
}) => {
  const cfg = RISK_STYLES[level] || RISK_STYLES.low;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border font-semibold ${cfg.badge} ${
        size === 'sm' ? 'px-2.5 py-0.5 text-xs' : 'px-3 py-1 text-xs uppercase tracking-wide'
      }`}
    >
      <span className={`h-2 w-2 rounded-full ${cfg.dot}`} aria-hidden="true" />
      {cfg.label}
    </span>
  );
};
