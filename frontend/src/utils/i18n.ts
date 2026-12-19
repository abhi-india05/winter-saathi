import enIN from '../locales/en-IN.json';
import hiIN from '../locales/hi-IN.json';
import type { LanguageCode } from '../types';

export type LocaleBundle = typeof enIN;

export function getLocaleBundle(lang: LanguageCode): LocaleBundle {
  return lang === 'hi-IN' ? hiIN : enIN;
}
