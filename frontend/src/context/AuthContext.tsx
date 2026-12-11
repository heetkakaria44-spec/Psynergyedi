import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import {
  getAccessToken,
  registerUnauthorizedHandler,
  setAccessToken,
} from '../services/apiClient';
import { authService } from '../services/authService';
import type { LoginPayload, RegisterPayload, User, UserUpdatePayload } from '../types';

interface AuthContextValue {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  sessionExpired: boolean;
  clearSessionExpired: () => void;
  login: (payload: LoginPayload) => Promise<User>;
  register: (payload: RegisterPayload) => Promise<User>;
  logout: () => void;
  refreshUser: () => Promise<User | null>;
  updateProfile: (payload: UserUpdatePayload) => Promise<User>;
  deleteAccount: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [sessionExpired, setSessionExpired] = useState<boolean>(false);

  const handleUnauthorized = useCallback(() => {
    setAccessToken(null);
    setUser(null);
    setSessionExpired(true);
  }, []);

  useEffect(() => {
    registerUnauthorizedHandler(handleUnauthorized);
  }, [handleUnauthorized]);

  const refreshUser = useCallback(async (): Promise<User | null> => {
    if (!getAccessToken()) {
      setUser(null);
      return null;
    }
    setIsLoading(true);
    try {
      const me = await authService.getMe();
      setUser(me);
      return me;
    } catch {
      setUser(null);
      return null;
    } finally {
      setIsLoading(false);
    }
  }, []);

  const login = useCallback(async (payload: LoginPayload): Promise<User> => {
    setIsLoading(true);
    setSessionExpired(false);
    try {
      const res = await authService.login(payload);
      setAccessToken(res.access_token);
      try {
        const me = await authService.getMe();
        setUser(me);
        return me;
      } catch {
        setUser(res.user);
        return res.user;
      }
    } finally {
      setIsLoading(false);
    }
  }, []);

  const register = useCallback(async (payload: RegisterPayload): Promise<User> => {
    setIsLoading(true);
    setSessionExpired(false);
    try {
      const res = await authService.register(payload);
      setAccessToken(res.access_token);
      try {
        const me = await authService.getMe();
        setUser(me);
        return me;
      } catch {
        setUser(res.user);
        return res.user;
      }
    } finally {
      setIsLoading(false);
    }
  }, []);

  const logout = useCallback(() => {
    setAccessToken(null);
    setUser(null);
    setSessionExpired(false);
  }, []);

  const updateProfile = useCallback(async (payload: UserUpdatePayload): Promise<User> => {
    const updated = await authService.updateMe(payload);
    setUser(updated);
    return updated;
  }, []);

  const deleteAccount = useCallback(async (): Promise<void> => {
    await authService.deleteMe();
    setAccessToken(null);
    setUser(null);
  }, []);

  const clearSessionExpired = useCallback(() => {
    setSessionExpired(false);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user && getAccessToken()),
        isLoading,
        sessionExpired,
        clearSessionExpired,
        login,
        register,
        logout,
        refreshUser,
        updateProfile,
        deleteAccount,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside an AuthProvider');
  }
  return ctx;
}
