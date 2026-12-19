import React from 'react';

export const SkeletonCard: React.FC<{ lines?: number }> = ({ lines = 3 }) => (
  <div className="animate-pulse rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
    <div className="h-5 w-1/3 rounded bg-slate-200" />
    <div className="mt-4 space-y-2.5">
      {Array.from({ length: lines }).map((_, idx) => (
        <div key={idx} className="h-3.5 w-full rounded bg-slate-100" />
      ))}
    </div>
  </div>
);
