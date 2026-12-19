export type LanguageCode = 'hi-IN' | 'en-IN';
export type RiskLevel = 'low' | 'moderate' | 'high' | 'critical';
export type CheckInStatus = 'in_progress' | 'complete' | 'abandoned' | 'missed';
export type AlertStatus = 'sent' | 'failed' | 'acknowledged';
export type AlertKind = 'symptom' | 'red_flag' | 'missed_checkin' | 'combination';
export type ContactRole = 'family' | 'volunteer';

export interface Medicine {
  med_id?: string;
  name: string;
  dose: string;
  time: string;
  purpose: string;
}

export interface EmergencyContact {
  name: string;
  relation: string;
  email: string;
  phone: string;
  priority: number;
  role: ContactRole;
}

export interface ConsentRecord {
  given: boolean;
  given_by: string;
  given_at: string;
  scope: string;
}

export interface LatestCheckInSummary {
  ts: string;
  status: CheckInStatus;
  risk_level: RiskLevel;
  reasons: string[];
}

export interface ElderProfile {
  elder_id: string;
  owner_user_id: string;
  name: string;
  age: number;
  language: LanguageCode;
  city: string;
  lat: number | null;
  lon: number | null;
  timezone: string;
  conditions: string[];
  medicines: Medicine[];
  allergies: string[];
  contacts: EmergencyContact[];
  consent: ConsentRecord;
  token_expires_at: string | null;
  has_active_elder_link?: boolean;
  checkin_times: string[];
  festive_mode: boolean;
  created_at: string;
  updated_at: string;
  latest_checkin?: LatestCheckInSummary | null;
  unacknowledged_alert_count?: number;
  recent_alerts?: AlertRecord[];
}

export interface ElderLinkResponse {
  elder_id: string;
  url: string;
  relative_path: string;
  expires_at: string;
  notice: string;
}

export interface ConversationTurn {
  role: 'elder' | 'agent';
  text: string;
  ts: string;
}

export interface WeatherContext {
  city: string;
  available: boolean;
  temp_c: number | null;
  condition: string | null;
  aqi: number | null;
  aqi_category: string | null;
  observed_at: string | null;
  source: string;
  error?: string | null;
}

export interface TrendStats {
  adherence_streak: number;
  symptom_count_last_7d: number;
  symptom_count_prev_7d: number;
  symptom_delta_7d: number;
  new_symptoms_14d: string[];
  response_delay_last_3d_avg: number | null;
  response_delay_prev_4d_avg: number | null;
  response_delay_trend: 'increasing' | 'stable' | 'decreasing' | 'insufficient_data';
  mood_low_share_7d: number;
  mood_trend: 'declining' | 'stable' | 'improving' | 'insufficient_data';
  missed_checkins_7d: number;
  consecutive_missed_checkins: number;
  computed_at: string;
}

export interface RetrievedMemoryTrace {
  ts: string;
  summary: string;
  tags: string[];
  risk_level: RiskLevel;
  similarity: number;
  reason: string;
}

export interface DecisionTrace {
  profile_facts?: {
    name?: string;
    age?: number;
    city?: string;
    conditions?: string[];
    medicines?: Medicine[];
  };
  extracted_facts?: {
    symptoms?: Array<{ name: string; severity: string; new: boolean }>;
    medicines?: Array<{ name: string; status: string }>;
    mood?: string;
    room_warm?: boolean | null;
    dropped_unknown_medicines?: string[];
  };
  memory_ids?: string[];
  memories_retrieved?: RetrievedMemoryTrace[];
  trend?: TrendStats;
  weather?: WeatherContext;
  safety_evaluation?: {
    model_risk?: RiskLevel;
    red_flag_risk?: RiskLevel;
    combination_risk?: RiskLevel;
    final_risk?: RiskLevel;
    rule_flags?: string[];
    suppressed_mentions?: string[];
    llm_attempts?: number;
    used_fallback?: boolean;
    llm_error?: string | null;
  };
  trigger_excerpts?: ConversationTurn[];
  notification_attempt?: {
    channel: string;
    attempts: number;
    publication_status: string;
    accepted_by_sns: boolean;
    delivery_note: string;
  };
  missed_checkin_context?: {
    local_date: string;
    consecutive_misses: number;
    end_of_day_no_checkin: boolean;
    stage: string;
  };
}

export interface CheckInRecord {
  elder_id: string;
  ts: string;
  session_id: string;
  status: CheckInStatus;
  turns: ConversationTurn[];
  extracted: Record<string, unknown>;
  model_risk: RiskLevel;
  risk_level: RiskLevel;
  rule_flags: string[];
  reasons: string[];
  response_delay_sec: number | null;
  alert_id: string | null;
  trace: DecisionTrace;
}

export interface AlertRecipient {
  name: string;
  channel: 'email' | 'sms' | 'dashboard';
  address: string;
  role: ContactRole;
}

export interface AlertRecord {
  elder_id: string;
  ts: string;
  alert_id: string;
  risk_level: RiskLevel;
  kind: AlertKind;
  recipients: AlertRecipient[];
  message: string;
  reasons: string[];
  trace: DecisionTrace;
  status: AlertStatus;
  publication_status: string;
  sns_message_id: string | null;
  acknowledged_by: string | null;
  acknowledged_at: string | null;
}

export interface MemoryItem {
  elder_id: string;
  ts: string;
  summary: string;
  tags: string[];
  risk_level: RiskLevel;
}

export interface ElderSessionBootstrap {
  elder_id: string;
  name: string;
  language: LanguageCode;
  city: string;
  medicines: Array<{ name: string; time: string; purpose: string }>;
  primary_contact_name: string;
  festive_mode: boolean;
}

export interface CheckInTurnResponse {
  elder_id: string;
  session_id: string;
  checkin_ts: string;
  turn_number: number;
  max_turns: number;
  reply_text: string;
  audio_url: string | null;
  tts_provider: string;
  done: boolean;
  risk_level: RiskLevel;
  model_risk: RiskLevel;
  rule_flags: string[];
  reasons: string[];
  call_emergency_112: boolean;
  family_notified: boolean;
  alert_id: string | null;
  alert_status: AlertStatus | null;
  trace: DecisionTrace;
}

export interface AuthUser {
  user_id: string;
  email: string;
  name: string;
  isMock: boolean;
}

export interface ApiEnvelope<T> {
  ok: boolean;
  data: T;
  correlation_id?: string;
  error?: {
    code: string;
    message: string;
    details?: unknown;
  };
}
