import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { AuthProvider } from '../contexts/AuthContext';
import { LocaleProvider } from '../contexts/LocaleContext';
import { ToastProvider } from '../contexts/ToastContext';
import { ElderProfilePage } from '../pages/ElderProfilePage';

describe('Elder Profile Form Validation', () => {
  it('blocks submission when required elder fields and consent are missing', async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    vi.spyOn(window, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ ok: true, data: {} }), { status: 200 })
    );

    render(
      <QueryClientProvider client={qc}>
        <LocaleProvider>
          <ToastProvider>
            <AuthProvider>
              <MemoryRouter initialEntries={['/family/elder/new/profile']}>
                <Routes>
                  <Route path="/family/elder/:id/profile" element={<ElderProfilePage />} />
                </Routes>
              </MemoryRouter>
            </AuthProvider>
          </ToastProvider>
        </LocaleProvider>
      </QueryClientProvider>
    );

    fireEvent.click(screen.getByRole('button', { name: /Create Elder Profile/i }));
    expect(await screen.findByText(/Full name is required/i)).toBeInTheDocument();
  });
});
