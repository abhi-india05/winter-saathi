import React, { createContext, useContext, useState } from 'react';
import type { LanguageCode } from '../types';
import { getLocaleBundle, type LocaleBundle } from '../utils/i18n';

interface LocaleContextValue {
  language: LanguageCode;
  setLanguage: (lang: LanguageCode) => void;
  t: LocaleBundle;
}

const LocaleContext = createContext<LocaleContextValue | null>(null);

export const LocaleProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [language, setLanguage] = useState<LanguageCode>('en-IN');
  return (
    <LocaleContext.Provider value={{ language, setLanguage, t: getLocaleBundle(language) }}>
      {children}
    </LocaleContext.Provider>
  );
};

export function useLocale(): LocaleContextValue {
  const ctx = useContext(LocaleContext);
  if (!ctx) throw new Error('useLocale must be used inside LocaleProvider');
  return ctx;
}
