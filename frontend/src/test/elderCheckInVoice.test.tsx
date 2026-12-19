import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { ElderCheckInPage } from '../pages/ElderCheckInPage';
import { apiClient, ApiClientError } from '../services/api/apiClient';

describe('Elder Voice Check-In Flow, Fallback, and Error States', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('shows expired/invalid link message when backend rejects elder token', async () => {
    vi.spyOn(apiClient, 'bootstrapElderSession').mockRejectedValueOnce(
      new ApiClientError('Invalid token', 401, 'UNAUTHORIZED')
    );

    render(
      <MemoryRouter initialEntries={['/elder/eld_1?token=badtoken']}>
        <Routes>
          <Route path="/elder/:id" element={<ElderCheckInPage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByText(/लिंक समाप्त या अमान्य/i)).toBeInTheDocument();
  });

  it('completes a critical check-in via type-instead fallback and renders Call 112 button', async () => {
    vi.spyOn(apiClient, 'bootstrapElderSession').mockResolvedValueOnce({
      elder_id: 'eld_1',
      name: 'Kamala Devi',
      language: 'hi-IN',
      city: 'Delhi',
      medicines: [{ name: 'amlodipine', time: '08:00', purpose: 'blood pressure' }],
      primary_contact_name: 'Rohan',
      festive_mode: false,
    });

    vi.spyOn(apiClient, 'sendCheckInTurn').mockResolvedValueOnce({
      elder_id: 'eld_1',
      session_id: 'ses_1',
      checkin_ts: '2026-12-18T04:00:00Z',
      turn_number: 1,
      max_turns: 6,
      reply_text:
        'Yeh zaroori hai. Kripya baith jaiye aur 112 par call kijiye. Maine Rohan ko bata diya hai.',
      audio_url: null,
      tts_provider: 'browser_fallback',
      done: true,
      risk_level: 'critical',
      model_risk: 'critical',
      rule_flags: ['red_flag_chest_pain_or_heaviness'],
      reasons: ['Reported active chest pain or chest heaviness'],
      call_emergency_112: true,
      family_notified: true,
      alert_id: 'alt_1',
      alert_status: 'sent',
      trace: {},
    });

    render(
      <MemoryRouter initialEntries={['/elder/eld_1?token=validtok']}>
        <Routes>
          <Route path="/elder/:id" element={<ElderCheckInPage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByTestId('elder-mic-button')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /लिखकर जवाब दें/i }));

    const input = screen.getByLabelText(/Type your check-in reply/i);
    fireEvent.change(input, { target: { value: 'Seena bhaari lag raha hai' } });
    fireEvent.click(screen.getByRole('button', { name: /भेजें/i }));

    const callBtn = await screen.findByRole('link', { name: /112/i });
    expect(callBtn).toHaveAttribute('href', 'tel:112');
  });
});
