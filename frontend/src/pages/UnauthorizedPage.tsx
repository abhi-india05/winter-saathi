import React from 'react';
import { Link } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';

export const UnauthorizedPage: React.FC = () => (
  <div className="flex min-h-screen items-center justify-center bg-winter-cream p-6">
    <div className="max-w-md rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-sm">
      <ShieldAlert className="mx-auto h-12 w-12 text-amber-600" />
      <h1 className="mt-4 text-2xl font-bold text-winter-navy">Access Restricted</h1>
      <p className="mt-2 text-sm text-winter-slate">
        You do not have permission to view this page. Sign in with an authorized family account.
      </p>
      <Link
        to="/login"
        className="mt-5 inline-block rounded-xl bg-winter-navy px-5 py-2.5 text-sm font-semibold text-white"
      >
        Go to Sign In
      </Link>
    </div>
  </div>
);
