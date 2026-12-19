import React from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Snowflake, Home, UserPlus, LogOut, ShieldAlert, Languages } from 'lucide-react';
import { useAuth } from '../../contexts/AuthContext';
import { useLocale } from '../../contexts/LocaleContext';
import { APP_CONFIG } from '../../constants/config';

export const FamilyLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, logout } = useAuth();
  const { language, setLanguage, t } = useLocale();
  const location = useLocation();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <div className="min-h-screen bg-winter-cream text-winter-navy">
      <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-center gap-6">
            <Link to="/family" className="flex items-center gap-2.5">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-winter-navy text-teal-200">
                <Snowflake className="h-5 w-5" />
              </span>
              <div>
                <span className="block text-base font-bold leading-tight text-winter-navy">
                  Winter Saathi
                </span>
                <span className="block text-xs text-winter-slate">Family Care Portal</span>
              </div>
            </Link>

            <nav className="hidden items-center gap-1 md:flex" aria-label="Primary">
              <Link
                to="/family"
                className={`flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition ${
                  location.pathname === '/family'
                    ? 'bg-winter-mist text-winter-navy'
                    : 'text-winter-slate hover:bg-slate-100'
                }`}
              >
                <Home className="h-4 w-4" />
                {t.nav.familyHome}
              </Link>
              <Link
                to="/family/elder/new/profile"
                className={`flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition ${
                  location.pathname === '/family/elder/new/profile'
                    ? 'bg-winter-mist text-winter-navy'
                    : 'text-winter-slate hover:bg-slate-100'
                }`}
              >
                <UserPlus className="h-4 w-4" />
                {t.nav.addElder}
              </Link>
            </nav>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            {APP_CONFIG.appMode === 'mock' && (
              <span className="hidden rounded-full bg-amber-100 px-2.5 py-1 text-xs font-semibold text-amber-900 sm:inline-block">
                Local Dev Mode
              </span>
            )}
            <button
              type="button"
              onClick={() => setLanguage(language === 'en-IN' ? 'hi-IN' : 'en-IN')}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-winter-slate hover:bg-slate-50"
              aria-label="Toggle UI language"
            >
              <Languages className="h-3.5 w-3.5" />
              {language === 'en-IN' ? 'हिन्दी' : 'English'}
            </button>
            {user && (
              <span className="hidden text-xs font-medium text-winter-slate lg:inline">
                {user.email}
              </span>
            )}
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-winter-navy hover:bg-slate-100"
            >
              <LogOut className="h-3.5 w-3.5" />
              {t.nav.logout}
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">{children}</main>

      <footer className="mt-10 border-t border-slate-200/80 bg-white/70 py-5">
        <div className="mx-auto flex max-w-7xl flex-col gap-2 px-4 text-xs text-winter-slate sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <p className="flex items-center gap-1.5">
            <ShieldAlert className="h-4 w-4 shrink-0 text-winter-teal" />
            {t.disclaimer}
          </p>
          <p className="font-medium text-slate-500">{t.syntheticNotice}</p>
        </div>
      </footer>
    </div>
  );
};
