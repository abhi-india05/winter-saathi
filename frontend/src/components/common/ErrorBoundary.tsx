import React from 'react';

interface State {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends React.Component<{ children: React.ReactNode }, State> {
  state: State = { hasError: false, message: '' };

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error.message || 'Unexpected application error' };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex min-h-screen items-center justify-center bg-winter-cream p-6">
          <div className="max-w-md rounded-2xl border border-red-200 bg-white p-6 shadow-sm">
            <h1 className="text-xl font-bold text-winter-navy">Something went wrong</h1>
            <p className="mt-2 text-sm text-winter-slate">{this.state.message}</p>
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="mt-4 rounded-xl bg-winter-navy px-4 py-2 text-sm font-semibold text-white hover:bg-winter-slate"
            >
              Reload Winter Saathi
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
