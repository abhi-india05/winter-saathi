import React from 'react';
import { Link } from 'react-router-dom';

export const NotFoundPage: React.FC = () => (
  <div className="flex min-h-screen items-center justify-center bg-winter-cream p-6">
    <div className="max-w-md rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-sm">
      <h1 className="text-3xl font-bold text-winter-navy">404</h1>
      <p className="mt-2 text-sm text-winter-slate">We could not find that Winter Saathi page.</p>
      <Link
        to="/family"
        className="mt-5 inline-block rounded-xl bg-winter-navy px-5 py-2.5 text-sm font-semibold text-white"
      >
        Return to Family Home
      </Link>
    </div>
  </div>
);
