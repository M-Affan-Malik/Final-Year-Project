import { createContext, useContext, useState, useCallback } from 'react';
import { api, clearAuthSession, getAuthToken, setAuthSession } from '../lib/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const raw = localStorage.getItem('ai_interviewer_auth');
      const parsed = raw ? JSON.parse(raw) : null;
      return parsed?.user || null;
    } catch {
      return null;
    }
  });

  const login = useCallback(async (email, password) => {
    const session = await api.login({ email, password });
    setAuthSession(session);
    setUser(session.user);
    return session.user;
  }, []);

  const register = useCallback(async (full_name, email, company, password) => {
    const session = await api.register({ full_name, email, company, password });
    setAuthSession(session);
    setUser(session.user);
    return session.user;
  }, []);

  const logout = useCallback(() => {
    clearAuthSession();
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, token: getAuthToken(), login, register, logout, isAuthenticated: !!user }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
