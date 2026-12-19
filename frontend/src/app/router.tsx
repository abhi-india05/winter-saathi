import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ProtectedRoute } from '../features/auth/ProtectedRoute';
import { LoginPage } from '../pages/LoginPage';
import { FamilyHomePage } from '../pages/FamilyHomePage';
import { ElderDashboardPage } from '../pages/ElderDashboardPage';
import { ElderProfilePage } from '../pages/ElderProfilePage';
import { ElderCheckInPage } from '../pages/ElderCheckInPage';
import { UnauthorizedPage } from '../pages/UnauthorizedPage';
import { NotFoundPage } from '../pages/NotFoundPage';

export const AppRouter: React.FC = () => (
  <BrowserRouter>
    <Routes>
      <Route path="/" element={<Navigate to="/family" replace />} />
      <Route path="/login" element={<LoginPage />} />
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
  </BrowserRouter>
);
