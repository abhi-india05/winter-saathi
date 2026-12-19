import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { AuthProvider } from '../contexts/AuthContext';
import { LocaleProvider } from '../contexts/LocaleContext';
import { ToastProvider } from '../contexts/ToastContext';
import { ElderDashboardPage } from '../pages/ElderDashboardPage';
import { apiClient } from '../services/api/apiClient';

describe('Elder Dashboard and Why This Alert Drawer', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders elder status, trends, alerts, and opens Why This Alert drawer with evidence', async () => {
    vi.spyOn(apiClient, 'getElder').mockResolvedValue({
      elder_id: 'eld_1',
      owner_user_id: 'c3f1-demo',
      name: 'Kamala Devi',
      age: 74,
      language: 'hi-IN',
      city: 'Delhi',
      lat: 28.61,
      lon: 77.2,
      timezone: 'Asia/Kolkata',
      conditions: ['hypertension', 'mild COPD'],
      medicines: [
        {
          med_id: 'm1',
          name: 'amlodipine',
          dose: '5 mg',
          time: '08:00',
          purpose: 'blood pressure',
        },
      ],
      allergies: ['penicillin'],
      contacts: [
        {
          name: 'Rohan',
          relation: 'son',
          email: 'rohan@example.com',
          phone: '',
          priority: 1,
          role: 'family',
        },
      ],
      consent: {
        given: true,
        given_by: 'Kamala Devi',
        given_at: '2026-12-10T04:00:00Z',
        scope: 'daily',
      },
      token_expires_at: null,
      checkin_times: ['09:00'],
      festive_mode: false,
      created_at: '2026-12-10T04:00:00Z',
      updated_at: '2026-12-18T04:00:00Z',
    });

    vi.spyOn(apiClient, 'getCheckIns').mockResolvedValue({
      elder_id: 'eld_1',
      days: 14,
      checkins: [],
    });

    vi.spyOn(apiClient, 'getTrends').mockResolvedValue({
      elder_id: 'eld_1',
      trends: {
        adherence_streak: 2,
        symptom_count_last_7d: 4,
        symptom_count_prev_7d: 1,
        symptom_delta_7d: 3,
        new_symptoms_14d: ['chest heaviness'],
        response_delay_last_3d_avg: 7.2,
        response_delay_prev_4d_avg: 3.5,
        response_delay_trend: 'increasing',
        mood_low_share_7d: 0.5,
        mood_trend: 'declining',
        missed_checkins_7d: 0,
        consecutive_missed_checkins: 0,
        computed_at: '2026-12-18T04:00:00Z',
      },
      weather: {
        city: 'Delhi',
        available: true,
        temp_c: 4.0,
        condition: 'Cold Wave & Dense Fog',
        aqi: 285,
        aqi_category: 'Very Unhealthy',
        observed_at: '2026-12-18T04:00:00Z',
        source: 'mock',
      },
    });

    vi.spyOn(apiClient, 'getAlerts').mockResolvedValue({
      elder_id: 'eld_1',
      alerts: [
        {
          elder_id: 'eld_1',
          ts: '2026-12-18T04:10:00Z',
          alert_id: 'alt_critical_1',
          risk_level: 'critical',
          kind: 'red_flag',
          recipients: [
            { name: 'Rohan', channel: 'email', address: 'rohan@example.com', role: 'family' },
          ],
          message: 'Critical alert',
          reasons: ['Reported active chest pain or chest heaviness'],
          trace: {
            safety_evaluation: {
              model_risk: 'critical',
              final_risk: 'critical',
              rule_flags: ['red_flag_chest_pain_or_heaviness'],
            },
            memories_retrieved: [
              {
                ts: '2026-12-16T03:42:10Z',
                summary: 'Reported dizziness after missing morning BP tablet.',
                tags: ['dizziness'],
                risk_level: 'moderate',
                similarity: 0.89,
                reason: 'semantic_top_k',
              },
            ],
            weather: {
              city: 'Delhi',
              available: true,
              temp_c: 4.0,
              condition: 'Cold Wave',
              aqi: 285,
              aqi_category: 'Very Unhealthy',
              observed_at: '2026-12-18T04:00:00Z',
              source: 'mock',
            },
          },
          status: 'sent',
          publication_status: 'published_mock',
          sns_message_id: 'mock-1',
          acknowledged_by: null,
          acknowledged_at: null,
        },
      ],
    });

    vi.spyOn(apiClient, 'getMemories').mockResolvedValue({ elder_id: 'eld_1', memories: [] });

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <LocaleProvider>
          <ToastProvider>
            <AuthProvider>
              <MemoryRouter initialEntries={['/family/elder/eld_1']}>
                <Routes>
                  <Route path="/family/elder/:id" element={<ElderDashboardPage />} />
                </Routes>
              </MemoryRouter>
            </AuthProvider>
          </ToastProvider>
        </LocaleProvider>
      </QueryClientProvider>
    );

    expect(await screen.findByText('Kamala Devi')).toBeInTheDocument();
    expect(await screen.findByText(/4°C/)).toBeInTheDocument();

    fireEvent.click(await screen.findByRole('button', { name: /Why this alert/i }));
    expect(await screen.findByText(/Why This Alert Fired/i)).toBeInTheDocument();
    expect(
      screen.getByText(/Reported dizziness after missing morning BP tablet/i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Emergency Red Flag: Active chest pain or heaviness/i)
    ).toBeInTheDocument();
  });
});
