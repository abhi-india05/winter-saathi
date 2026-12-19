import React from 'react';

interface EmptyStateProps {
  title: string;
  description: string;
  action?: React.ReactNode;
}

export const EmptyState: React.FC<EmptyStateProps> = ({ title, description, action }) => (
  <div className="rounded-2xl border border-dashed border-slate-300 bg-white/80 p-8 text-center">
    <h3 className="text-base font-semibold text-winter-navy">{title}</h3>
    <p className="mx-auto mt-1.5 max-w-md text-sm text-winter-slate">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);
