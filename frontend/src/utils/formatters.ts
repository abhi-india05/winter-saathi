import { RULE_FLAG_LABELS } from '../constants/config';

export function formatDateTime(iso: string | null | undefined, tz?: string): string {
  if (!iso) return 'Not yet';
  try {
    return new Intl.DateTimeFormat('en-IN', {
      dateStyle: 'medium',
      timeStyle: 'short',
      timeZone: tz || 'Asia/Kolkata',
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

export function formatShortDate(iso: string, tz?: string): string {
  try {
    return new Intl.DateTimeFormat('en-IN', {
      day: '2-digit',
      month: 'short',
      timeZone: tz || 'Asia/Kolkata',
    }).format(new Date(iso));
  } catch {
    return iso.slice(0, 10);
  }
}

export function humanizeRuleFlag(code: string): string {
  return RULE_FLAG_LABELS[code] || code.replace(/_/g, ' ');
}

export function splitCsvTags(text: string): string[] {
  return text
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean);
}
