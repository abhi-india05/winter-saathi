import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import type { AuthUser } from '../types';
import { registerUnauthorizedHandler } from '../services/api/apiClient';
import { confirmFamilySignUp, signInFamily, signUpFamily } from '../services/auth/authService';
import { clearFamilySession, loadFamilySession } from '../services/storage/sessionStorage';

interface AuthContextValue {
  user: AuthUser | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  signup: (
    name: string,
    email: string,
    password: string
  ) => Promise<{ needsConfirmation: boolean }>;
  confirmSignup: (email: string, code: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const logout = useCallback(() => {
    clearFamilySession();
    setUser(null);
  }, []);

  useEffect(() => {
    const existing = loadFamilySession();
    if (existing) {
      setUser(existing.user);
    }
    setIsLoading(false);
  }, []);

  useEffect(() => {
    registerUnauthorizedHandler(() => {
      setUser(null);
    });
    return () => registerUnauthorizedHandler(null);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const session = await signInFamily(email, password);
    setUser(session.user);
  }, []);

  const signup = useCallback(async (name: string, email: string, password: string) => {
    const result = await signUpFamily(name, email, password);
    if (result.session) {
      setUser(result.session.user);
    }
    return { needsConfirmation: result.needsConfirmation };
  }, []);

  const confirmSignup = useCallback(async (email: string, code: string, password: string) => {
    const session = await confirmFamilySignUp(email, code, password);
    setUser(session.user);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user),
        isLoading,
        login,
        signup,
        confirmSignup,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
