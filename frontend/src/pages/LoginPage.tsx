import React, { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  Snowflake,
  Lock,
  Mail,
  User,
  ShieldCheck,
  AlertCircle,
  ArrowLeft,
  Languages,
  KeyRound,
} from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { useLocale } from '../contexts/LocaleContext';
import {
  loginFormSchema,
  signupFormSchema,
  type LoginFormValues,
  type SignupFormValues,
} from '../schemas/elderProfileSchema';

interface LoginPageProps {
  initialMode?: 'login' | 'signup';
}

export const LoginPage: React.FC<LoginPageProps> = ({ initialMode = 'login' }) => {
  const { login, signup, confirmSignup } = useAuth();
  const { language, setLanguage, t } = useLocale();
  const navigate = useNavigate();
  const location = useLocation();

  const [mode, setMode] = useState<'login' | 'signup'>(initialMode);
  const [serverError, setServerError] = useState<string | null>(null);
  const [pendingConfirm, setPendingConfirm] = useState<{
    email: string;
    password: string;
  } | null>(null);
  const [confirmationCode, setConfirmationCode] = useState('');
  const [confirming, setConfirming] = useState(false);

  useEffect(() => {
    setMode(initialMode);
    setServerError(null);
    setPendingConfirm(null);
  }, [initialMode]);

  const from = (location.state as { from?: string } | null)?.from || '/family';

  const loginForm = useForm<LoginFormValues>({
    resolver: zodResolver(loginFormSchema),
    defaultValues: { email: '', password: '' },
  });

  const signupForm = useForm<SignupFormValues>({
    resolver: zodResolver(signupFormSchema),
    defaultValues: { name: '', email: '', password: '', confirmPassword: '' },
  });

  const switchMode = (nextMode: 'login' | 'signup') => {
    setMode(nextMode);
    setServerError(null);
    setPendingConfirm(null);
    navigate(nextMode === 'signup' ? '/signup' : '/login', {
      replace: true,
      state: location.state,
    });
  };

  const onLoginSubmit = async (values: LoginFormValues) => {
    setServerError(null);
    try {
      await login(values.email, values.password);
      navigate(from, { replace: true });
    } catch (err) {
      setServerError(err instanceof Error ? err.message : 'Unable to sign in.');
    }
  };

  const onSignupSubmit = async (values: SignupFormValues) => {
    setServerError(null);
    try {
      const result = await signup(values.name, values.email, values.password);
      if (result.needsConfirmation) {
        setPendingConfirm({ email: values.email, password: values.password });
      } else {
        navigate(from, { replace: true });
      }
    } catch (err) {
      setServerError(err instanceof Error ? err.message : 'Unable to create account.');
    }
  };

  const onConfirmSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pendingConfirm) return;
    setServerError(null);
    setConfirming(true);
    try {
      await confirmSignup(pendingConfirm.email, confirmationCode, pendingConfirm.password);
      navigate(from, { replace: true });
    } catch (err) {
      setServerError(err instanceof Error ? err.message : 'Invalid verification code.');
    } finally {
      setConfirming(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-winter-cream px-4 py-10">
      <div className="mb-5 flex w-full max-w-md items-center justify-between">
        <Link
          to="/"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-winter-slate transition hover:text-winter-navy"
        >
          <ArrowLeft className="h-4 w-4" />
          {t.nav.home}
        </Link>
        <button
          type="button"
          onClick={() => setLanguage(language === 'en-IN' ? 'hi-IN' : 'en-IN')}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-winter-slate hover:bg-slate-50"
          aria-label="Toggle UI language"
        >
          <Languages className="h-3.5 w-3.5" />
          {language === 'en-IN' ? 'हिन्दी' : 'English'}
        </button>
      </div>

      <div className="w-full max-w-md rounded-3xl border border-slate-200/90 bg-white p-8 shadow-xl shadow-slate-200/50">
        <div className="flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-winter-navy text-teal-200">
            <Snowflake className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-winter-navy">
              {pendingConfirm
                ? 'Verify Your Email'
                : mode === 'login'
                  ? t.login.title
                  : t.signup.title}
            </h1>
            <p className="text-xs font-medium text-winter-teal">{t.appName}</p>
          </div>
        </div>

        {!pendingConfirm && (
          <div
            className="mt-5 grid grid-cols-2 rounded-xl bg-winter-mist p-1"
            role="tablist"
            aria-label="Authentication mode"
          >
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'login'}
              onClick={() => switchMode('login')}
              className={`rounded-lg py-2 text-xs font-semibold transition ${
                mode === 'login'
                  ? 'bg-white text-winter-navy shadow-sm'
                  : 'text-winter-slate hover:text-winter-navy'
              }`}
            >
              {t.nav.login}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'signup'}
              onClick={() => switchMode('signup')}
              className={`rounded-lg py-2 text-xs font-semibold transition ${
                mode === 'signup'
                  ? 'bg-white text-winter-navy shadow-sm'
                  : 'text-winter-slate hover:text-winter-navy'
              }`}
            >
              {t.nav.signup}
            </button>
          </div>
        )}

        <p className="mt-4 text-sm leading-relaxed text-winter-slate">
          {pendingConfirm
            ? `Enter the verification code sent to ${pendingConfirm.email}.`
            : mode === 'login'
              ? t.login.subtitle
              : t.signup.subtitle}
        </p>

        {serverError && (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-900"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{serverError}</span>
          </div>
        )}

        {pendingConfirm ? (
          <form onSubmit={onConfirmSubmit} className="mt-6 space-y-4">
            <div>
              <label
                htmlFor="confirmation-code"
                className="block text-sm font-semibold text-winter-navy"
              >
                Verification Code
              </label>
              <div className="relative mt-1.5">
                <KeyRound className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
                <input
                  id="confirmation-code"
                  type="text"
                  value={confirmationCode}
                  onChange={(e) => setConfirmationCode(e.target.value)}
                  required
                  className="w-full rounded-xl border border-slate-300 py-2.5 pl-10 pr-3 text-sm text-winter-navy focus:border-winter-teal focus:outline-none focus:ring-2 focus:ring-teal-200"
                  placeholder="Enter 6-digit code"
                />
              </div>
            </div>
            <button
              type="submit"
              disabled={confirming}
              className="w-full rounded-xl bg-winter-navy py-3 text-sm font-semibold text-white transition hover:bg-winter-slate disabled:opacity-60"
            >
              {confirming ? 'Verifying...' : 'Verify & Sign In'}
            </button>
          </form>
        ) : mode === 'login' ? (
          <form
            onSubmit={loginForm.handleSubmit(onLoginSubmit)}
            className="mt-6 space-y-4"
            noValidate
          >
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
                  {...loginForm.register('email')}
                  className="w-full rounded-xl border border-slate-300 py-2.5 pl-10 pr-3 text-sm text-winter-navy focus:border-winter-teal focus:outline-none focus:ring-2 focus:ring-teal-200"
                  placeholder="you@example.com"
                />
              </div>
              {loginForm.formState.errors.email && (
                <p className="mt-1 text-xs font-medium text-red-700">
                  {loginForm.formState.errors.email.message}
                </p>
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
                  {...loginForm.register('password')}
                  className="w-full rounded-xl border border-slate-300 py-2.5 pl-10 pr-3 text-sm text-winter-navy focus:border-winter-teal focus:outline-none focus:ring-2 focus:ring-teal-200"
                  placeholder="Enter password"
                />
              </div>
              {loginForm.formState.errors.password && (
                <p className="mt-1 text-xs font-medium text-red-700">
                  {loginForm.formState.errors.password.message}
                </p>
              )}
            </div>

            <button
              type="submit"
              disabled={loginForm.formState.isSubmitting}
              className="w-full rounded-xl bg-winter-navy py-3 text-sm font-semibold text-white transition hover:bg-winter-slate disabled:opacity-60"
            >
              {loginForm.formState.isSubmitting ? 'Signing in...' : t.login.submit}
            </button>

            <p className="text-center text-xs text-winter-slate">
              <button
                type="button"
                onClick={() => switchMode('signup')}
                className="font-semibold text-winter-teal hover:underline"
              >
                {t.login.switchToSignup}
              </button>
            </p>
          </form>
        ) : (
          <form
            onSubmit={signupForm.handleSubmit(onSignupSubmit)}
            className="mt-6 space-y-4"
            noValidate
          >
            <div>
              <label htmlFor="signup-name" className="block text-sm font-semibold text-winter-navy">
                {t.signup.name}
              </label>
              <div className="relative mt-1.5">
                <User className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
                <input
                  id="signup-name"
                  type="text"
                  autoComplete="name"
                  {...signupForm.register('name')}
                  className="w-full rounded-xl border border-slate-300 py-2.5 pl-10 pr-3 text-sm text-winter-navy focus:border-winter-teal focus:outline-none focus:ring-2 focus:ring-teal-200"
                  placeholder="e.g. Priya Verma"
                />
              </div>
              {signupForm.formState.errors.name && (
                <p className="mt-1 text-xs font-medium text-red-700">
                  {signupForm.formState.errors.name.message}
                </p>
              )}
            </div>

            <div>
              <label
                htmlFor="signup-email"
                className="block text-sm font-semibold text-winter-navy"
              >
                {t.signup.email}
              </label>
              <div className="relative mt-1.5">
                <Mail className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
                <input
                  id="signup-email"
                  type="email"
                  autoComplete="email"
                  {...signupForm.register('email')}
                  className="w-full rounded-xl border border-slate-300 py-2.5 pl-10 pr-3 text-sm text-winter-navy focus:border-winter-teal focus:outline-none focus:ring-2 focus:ring-teal-200"
                  placeholder="you@example.com"
                />
              </div>
              {signupForm.formState.errors.email && (
                <p className="mt-1 text-xs font-medium text-red-700">
                  {signupForm.formState.errors.email.message}
                </p>
              )}
            </div>

            <div>
              <label
                htmlFor="signup-password"
                className="block text-sm font-semibold text-winter-navy"
              >
                {t.signup.password}
              </label>
              <div className="relative mt-1.5">
                <Lock className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
                <input
                  id="signup-password"
                  type="password"
                  autoComplete="new-password"
                  {...signupForm.register('password')}
                  className="w-full rounded-xl border border-slate-300 py-2.5 pl-10 pr-3 text-sm text-winter-navy focus:border-winter-teal focus:outline-none focus:ring-2 focus:ring-teal-200"
                  placeholder="At least 6 characters"
                />
              </div>
              {signupForm.formState.errors.password && (
                <p className="mt-1 text-xs font-medium text-red-700">
                  {signupForm.formState.errors.password.message}
                </p>
              )}
            </div>

            <div>
              <label
                htmlFor="signup-confirm-password"
                className="block text-sm font-semibold text-winter-navy"
              >
                {t.signup.confirmPassword}
              </label>
              <div className="relative mt-1.5">
                <Lock className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
                <input
                  id="signup-confirm-password"
                  type="password"
                  autoComplete="new-password"
                  {...signupForm.register('confirmPassword')}
                  className="w-full rounded-xl border border-slate-300 py-2.5 pl-10 pr-3 text-sm text-winter-navy focus:border-winter-teal focus:outline-none focus:ring-2 focus:ring-teal-200"
                  placeholder="Re-enter password"
                />
              </div>
              {signupForm.formState.errors.confirmPassword && (
                <p className="mt-1 text-xs font-medium text-red-700">
                  {signupForm.formState.errors.confirmPassword.message}
                </p>
              )}
            </div>

            <button
              type="submit"
              disabled={signupForm.formState.isSubmitting}
              className="w-full rounded-xl bg-winter-teal py-3 text-sm font-semibold text-white transition hover:bg-winter-navy disabled:opacity-60"
            >
              {signupForm.formState.isSubmitting ? 'Creating account...' : t.signup.submit}
            </button>

            <p className="text-center text-xs text-winter-slate">
              <button
                type="button"
                onClick={() => switchMode('login')}
                className="font-semibold text-winter-teal hover:underline"
              >
                {t.signup.switchToLogin}
              </button>
            </p>
          </form>
        )}

        <div className="mt-6 flex items-start gap-2 rounded-xl bg-winter-mist/70 p-3 text-[11px] text-winter-slate">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-winter-teal" />
          <p>{t.disclaimer}</p>
        </div>
      </div>
    </div>
  );
};
