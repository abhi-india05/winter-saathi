import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { AuthProvider } from '../contexts/AuthContext';
import { LocaleProvider } from '../contexts/LocaleContext';
import { ProtectedRoute } from '../features/auth/ProtectedRoute';
import { LoginPage } from '../pages/LoginPage';
import * as authService from '../services/auth/authService';
import { clearFamilySession } from '../services/storage/sessionStorage';

describe('Authentication and Route Protection', () => {
  beforeEach(() => {
    clearFamilySession();
    vi.restoreAllMocks();
  });

  it('redirects unauthenticated users from /family to /login', async () => {
    render(
      <LocaleProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={['/family']}>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route
                path="/family"
                element={
                  <ProtectedRoute>
                    <div>Secret Family Dashboard</div>
                  </ProtectedRoute>
                }
              />
            </Routes>
          </MemoryRouter>
        </AuthProvider>
      </LocaleProvider>
    );

    expect(await screen.findByText(/Family Sign In/i)).toBeInTheDocument();
    expect(screen.queryByText('Secret Family Dashboard')).not.toBeInTheDocument();
  });

  it('signs in successfully and shows error message on failed login', async () => {
    vi.spyOn(authService, 'signInFamily').mockRejectedValueOnce(new Error('Invalid credentials'));

    render(
      <LocaleProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={['/login']}>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/family" element={<div>Family Home Loaded</div>} />
            </Routes>
          </MemoryRouter>
        </AuthProvider>
      </LocaleProvider>
    );

    fireEvent.change(screen.getByLabelText(/Email Address/i), {
      target: { value: 'demo@example.com' },
    });
    fireEvent.change(screen.getByLabelText(/Password/i), {
      target: { value: 'WrongPass!1' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Sign In/i }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid credentials');

    vi.spyOn(authService, 'signInFamily').mockResolvedValueOnce({
      accessToken: 'mock.jwt.token',
      expiresAtMs: Date.now() + 60_000,
      user: { user_id: 'c3f1-demo', email: 'demo@example.com', name: 'Rohan', isMock: true },
    });

    fireEvent.click(screen.getByRole('button', { name: /Sign In/i }));
    await waitFor(() => expect(screen.getByText('Family Home Loaded')).toBeInTheDocument());
  });
});
