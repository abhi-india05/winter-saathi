import { APP_CONFIG } from '../../constants/config';
import type {
  AlertRecord,
  ApiEnvelope,
  CheckInRecord,
  CheckInTurnResponse,
  ElderLinkResponse,
  ElderProfile,
  ElderSessionBootstrap,
  LanguageCode,
  MemoryItem,
  TrendStats,
  WeatherContext,
} from '../../types';
import { clearFamilySession, loadFamilySession } from '../storage/sessionStorage';

export class ApiClientError extends Error {
  status: number;
  code: string;
  details?: unknown;

  constructor(message: string, status: number, code: string, details?: unknown) {
    super(message);
    this.name = 'ApiClientError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

let onUnauthorizedCallback: (() => void) | null = null;

export function registerUnauthorizedHandler(cb: (() => void) | null): void {
  onUnauthorizedCallback = cb;
}

async function request<T>(
  path: string,
  options: RequestInit & { authMode: 'family' | 'elder' | 'none'; elderToken?: string }
): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  };

  if (options.authMode === 'family') {
    const session = loadFamilySession();
    if (!session) {
      onUnauthorizedCallback?.();
      throw new ApiClientError(
        'Your session has expired. Please sign in again.',
        401,
        'SESSION_EXPIRED'
      );
    }
    headers.Authorization = `Bearer ${session.accessToken}`;
  } else if (options.authMode === 'elder') {
    if (!options.elderToken) {
      throw new ApiClientError('Missing elder access token.', 401, 'MISSING_ELDER_TOKEN');
    }
    headers['X-Elder-Token'] = options.elderToken;
  }

  let response: Response;
  try {
    response = await fetch(`${APP_CONFIG.apiUrl}${path}`, {
      ...options,
      headers,
    });
  } catch {
    throw new ApiClientError(
      'Unable to reach Winter Saathi servers. Check your internet connection and try again.',
      0,
      'NETWORK_ERROR'
    );
  }

  let envelope: ApiEnvelope<T>;
  try {
    envelope = (await response.json()) as ApiEnvelope<T>;
  } catch {
    throw new ApiClientError(
      'Received an unexpected server response.',
      response.status,
      'INVALID_RESPONSE'
    );
  }

  if (!response.ok || !envelope.ok) {
    if (response.status === 401 && options.authMode === 'family') {
      clearFamilySession();
      onUnauthorizedCallback?.();
    }
    throw new ApiClientError(
      envelope.error?.message || `Request failed (${response.status})`,
      response.status,
      envelope.error?.code || 'API_ERROR',
      envelope.error?.details
    );
  }

  return envelope.data;
}

export const apiClient = {
  // Family endpoints (Cognito JWT / Dev Mock JWT)
  listElders: () =>
    request<{ elders: ElderProfile[] }>('/elders', { method: 'GET', authMode: 'family' }),

  getElder: (elderId: string) =>
    request<ElderProfile>(`/elders/${encodeURIComponent(elderId)}`, {
      method: 'GET',
      authMode: 'family',
    }),

  createElder: (payload: Record<string, unknown>) =>
    request<ElderProfile>('/elders', {
      method: 'POST',
      authMode: 'family',
      body: JSON.stringify(payload),
    }),

  updateElder: (elderId: string, payload: Record<string, unknown>) =>
    request<ElderProfile>(`/elders/${encodeURIComponent(elderId)}`, {
      method: 'PUT',
      authMode: 'family',
      body: JSON.stringify(payload),
    }),

  generateElderLink: (elderId: string) =>
    request<ElderLinkResponse>(`/elders/${encodeURIComponent(elderId)}/elder-link`, {
      method: 'POST',
      authMode: 'family',
    }),

  revokeElderLink: (elderId: string) =>
    request<{ elder_id: string; revoked: boolean }>(
      `/elders/${encodeURIComponent(elderId)}/elder-link/revoke`,
      {
        method: 'POST',
        authMode: 'family',
      }
    ),

  getCheckIns: (elderId: string, days = 14) =>
    request<{ elder_id: string; days: number; checkins: CheckInRecord[] }>(
      `/elders/${encodeURIComponent(elderId)}/checkins?days=${days}`,
      { method: 'GET', authMode: 'family' }
    ),

  getTrends: (elderId: string) =>
    request<{ elder_id: string; trends: TrendStats; weather: WeatherContext }>(
      `/elders/${encodeURIComponent(elderId)}/trends`,
      { method: 'GET', authMode: 'family' }
    ),

  getAlerts: (elderId: string) =>
    request<{ elder_id: string; alerts: AlertRecord[] }>(
      `/elders/${encodeURIComponent(elderId)}/alerts`,
      { method: 'GET', authMode: 'family' }
    ),

  getMemories: (elderId: string) =>
    request<{ elder_id: string; memories: MemoryItem[] }>(
      `/elders/${encodeURIComponent(elderId)}/memories`,
      { method: 'GET', authMode: 'family' }
    ),

  acknowledgeAlert: (alertId: string) =>
    request<AlertRecord>(`/alerts/${encodeURIComponent(alertId)}/ack`, {
      method: 'POST',
      authMode: 'family',
    }),

  // Elder endpoints (Scoped X-Elder-Token)
  bootstrapElderSession: (elderId: string, elderToken: string) =>
    request<ElderSessionBootstrap>(`/elder/session?elder_id=${encodeURIComponent(elderId)}`, {
      method: 'GET',
      authMode: 'elder',
      elderToken,
    }),

  sendCheckInTurn: (
    payload: {
      elder_id: string;
      session_id?: string | null;
      text?: string;
      response_delay_sec?: number;
      language_override?: LanguageCode;
      is_opening?: boolean;
    },
    elderToken: string
  ) =>
    request<CheckInTurnResponse>('/checkins/turn', {
      method: 'POST',
      authMode: 'elder',
      elderToken,
      body: JSON.stringify(payload),
    }),

  abandonCheckIn: (
    payload: { elder_id: string; session_id?: string | null; reason?: string },
    elderToken: string
  ) =>
    request<{ elder_id: string; session_id: string; status: string }>('/checkins/abandon', {
      method: 'POST',
      authMode: 'elder',
      elderToken,
      body: JSON.stringify(payload),
    }),
};
