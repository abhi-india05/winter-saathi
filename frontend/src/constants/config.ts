export const APP_CONFIG = {
  apiUrl: (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000').replace(/\/$/, ''),
  userPoolId: import.meta.env.VITE_USER_POOL_ID || '',
  userPoolClientId: import.meta.env.VITE_USER_POOL_CLIENT_ID || '',
  identityPoolId: import.meta.env.VITE_IDENTITY_POOL_ID || '',
  awsRegion: import.meta.env.VITE_AWS_REGION || 'ap-south-1',
  appMode: (import.meta.env.VITE_APP_MODE || 'mock').toLowerCase() as 'aws' | 'mock',
};

export const RISK_STYLES = {
  low: {
    label: 'Normal',
    badge: 'bg-emerald-100 text-emerald-900 border-emerald-300',
    dot: 'bg-emerald-600',
    chart: '#1E7A56',
  },
  moderate: {
    label: 'Moderate',
    badge: 'bg-amber-100 text-amber-900 border-amber-300',
    dot: 'bg-amber-600',
    chart: '#C97A16',
  },
  high: {
    label: 'High Risk',
    badge: 'bg-orange-100 text-orange-900 border-orange-300',
    dot: 'bg-orange-600',
    chart: '#EA580C',
  },
  critical: {
    label: 'Critical',
    badge: 'bg-red-100 text-red-900 border-red-300',
    dot: 'bg-red-700',
    chart: '#B91C1C',
  },
} as const;

export const RULE_FLAG_LABELS: Record<string, string> = {
  red_flag_chest_pain_or_heaviness: 'Emergency Red Flag: Active chest pain or heaviness',
  red_flag_severe_breathlessness: 'Emergency Red Flag: Severe breathlessness',
  red_flag_fainting: 'Emergency Red Flag: Fainting / loss of consciousness',
  red_flag_fall_with_injury: 'Emergency Red Flag: Fall with injury',
  red_flag_acute_confusion: 'Emergency Red Flag: Sudden confusion / disorientation',
  red_flag_severe_vomiting: 'Emergency Red Flag: Severe or persistent vomiting',
  red_flag_structured_critical_symptom: 'Critical symptom confirmed in structured extraction',
  combo_missed_bp_med_plus_dizziness:
    'Combination Rule: Missed blood-pressure medicine + dizziness',
  combo_cold_wave_unheated_room_with_symptom:
    'Combination Rule: Cold wave (<5°C) + unheated room + active symptom',
  missed_checkin_stage_1_reminder: 'Missed Check-In: 1st missed window reminder',
  missed_checkin_stage_2_moderate: 'Missed Check-In: 2 consecutive missed windows',
  missed_checkin_stage_3_high: 'Missed Check-In: 3 missed windows or end-of-day non-response',
};
