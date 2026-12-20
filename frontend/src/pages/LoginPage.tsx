import React, { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { useLocation, useNavigate } from 'react-router-dom';
import { Snowflake, Lock, Mail, ShieldCheck, AlertCircle } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { useLocale } from '../contexts/LocaleContext';
import { APP_CONFIG } from '../constants/config';
import { loginFormSchema, type LoginFormValues } from '../schemas/elderProfileSchema';

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const { t } = useLocale();
  const navigate = useNavigate();
  const location = useLocation();
  const [serverError, setServerError] = useState<string | null>(null);

  const from = (location.state as { from?: string } | null)?.from || '/family';

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginFormSchema),
    defaultValues: { email: '', password: '' },
  });

  const onSubmit = async (values: LoginFormValues) => {
    setServerError(null);
    try {
      await login(values.email, values.password);
      navigate(from, { replace: true });
    } catch (err) {
      setServerError(err instanceof Error ? err.message : 'Unable to sign in.');
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-winter-cream px-4 py-10">
      <div className="w-full max-w-md rounded-3xl border border-slate-200/90 bg-white p-8 shadow-xl shadow-slate-200/50">
        <div className="flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-winter-navy text-teal-200">
            <Snowflake className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-winter-navy">{t.login.title}</h1>
            <p className="text-xs font-medium text-winter-teal">{t.appName}</p>
          </div>
        </div>

        <p className="mt-4 text-sm leading-relaxed text-winter-slate">{t.login.subtitle}</p>

        {import.meta.env.DEV && APP_CONFIG.appMode === 'mock' && (
          <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
            <p className="font-semibold">{t.login.mockBanner}</p>
            <button
              type="button"
              onClick={() => {
                setValue('email', 'demo@example.com', { shouldValidate: true });
                setValue('password', 'WinterSaathiDemo!2026', { shouldValidate: true });
              }}
              className="mt-2 rounded-lg bg-amber-200/80 px-2.5 py-1 font-semibold text-amber-950 hover:bg-amber-300/80"
            >
              {t.login.useDemoCreds} (demo@example.com)
            </button>
          </div>
        )}

        {serverError && (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-900"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{serverError}</span>
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4" noValidate>
          <div>
            <label htmlFor="email" className="block text-sm font-semibold text-winter-navy">
              {t.login.email}
            </label>
            <div className="relative mt-1.5">
              <Mail className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
              <input
                id="email"
                type="email"
                autoComplete="email"
                {...register('email')}
                className="w-full rounded-xl border border-slate-300 py-2.5 pl-10 pr-3 text-sm text-winter-navy focus:border-winter-teal focus:outline-none focus:ring-2 focus:ring-teal-200"
                placeholder="rohan@example.com"
              />
            </div>
            {errors.email && (
              <p className="mt-1 text-xs font-medium text-red-700">{errors.email.message}</p>
            )}
          </div>

          <div>
            <label htmlFor="password" className="block text-sm font-semibold text-winter-navy">
              {t.login.password}
            </label>
            <div className="relative mt-1.5">
              <Lock className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                {...register('password')}
                className="w-full rounded-xl border border-slate-300 py-2.5 pl-10 pr-3 text-sm text-winter-navy focus:border-winter-teal focus:outline-none focus:ring-2 focus:ring-teal-200"
                placeholder="Enter password"
              />
            </div>
            {errors.password && (
              <p className="mt-1 text-xs font-medium text-red-700">{errors.password.message}</p>
            )}
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded-xl bg-winter-navy py-3 text-sm font-semibold text-white transition hover:bg-winter-slate disabled:opacity-60"
          >
            {isSubmitting ? 'Signing in...' : t.login.submit}
          </button>
        </form>

        <div className="mt-6 flex items-start gap-2 rounded-xl bg-winter-mist/70 p-3 text-[11px] text-winter-slate">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-winter-teal" />
          <p>{t.disclaimer}</p>
        </div>
      </div>
    </div>
  );
};
