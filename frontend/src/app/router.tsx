import React, { Suspense, lazy } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { ProtectedRoute } from '../features/auth/ProtectedRoute';

const HomePage = lazy(() => import('../pages/HomePage').then((m) => ({ default: m.HomePage })));
const LoginPage = lazy(() => import('../pages/LoginPage').then((m) => ({ default: m.LoginPage })));
const FamilyHomePage = lazy(() =>
  import('../pages/FamilyHomePage').then((m) => ({ default: m.FamilyHomePage }))
);
const ElderDashboardPage = lazy(() =>
  import('../pages/ElderDashboardPage').then((m) => ({ default: m.ElderDashboardPage }))
);
const ElderProfilePage = lazy(() =>
  import('../pages/ElderProfilePage').then((m) => ({ default: m.ElderProfilePage }))
);
const ElderCheckInPage = lazy(() =>
  import('../pages/ElderCheckInPage').then((m) => ({ default: m.ElderCheckInPage }))
);
const UnauthorizedPage = lazy(() =>
  import('../pages/UnauthorizedPage').then((m) => ({ default: m.UnauthorizedPage }))
);
const NotFoundPage = lazy(() =>
  import('../pages/NotFoundPage').then((m) => ({ default: m.NotFoundPage }))
);

const RouteLoader: React.FC = () => (
  <div className="flex min-h-screen items-center justify-center bg-winter-cream p-6">
    <p className="text-lg font-semibold text-winter-navy">Winter Saathi...</p>
  </div>
);

export const AppRouter: React.FC = () => (
  <BrowserRouter>
    <Suspense fallback={<RouteLoader />}>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/login" element={<LoginPage initialMode="login" />} />
        <Route path="/signup" element={<LoginPage initialMode="signup" />} />
        <Route
          path="/family"
          element={
            <ProtectedRoute>
              <FamilyHomePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/family/elder/:id"
          element={
            <ProtectedRoute>
              <ElderDashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/family/elder/:id/profile"
          element={
            <ProtectedRoute>
              <ElderProfilePage />
            </ProtectedRoute>
          }
        />
        {/* Elder check-in route uses separate elder access token auth, never family session */}
        <Route path="/elder/:id" element={<ElderCheckInPage />} />
        <Route path="/unauthorized" element={<UnauthorizedPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Suspense>
  </BrowserRouter>
);
