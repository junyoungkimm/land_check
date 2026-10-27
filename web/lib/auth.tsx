"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

export type User = { name: string; email: string } | null;

type AuthContextValue = {
  user: User;
  ready: boolean; // localStorage 복원 완료 여부(hydration 가드)
  signInMock: (u?: { name?: string; email?: string }) => void;
  signOut: () => void;
};

const STORAGE_KEY = "dothe.mockUser";
const DEFAULT_USER = { name: "dothe 사용자", email: "user@example.com" };

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User>(null);
  const [ready, setReady] = useState(false);

  // 서버/클라 1차 렌더는 null로 일치시키고, 마운트 후 localStorage 복원(불일치/깜빡임 방지).
  useEffect(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      // eslint-disable-next-line react-hooks/set-state-in-effect -- localStorage 하이드레이션(외부 시스템→상태 동기화)은 이 패턴이 정석
      if (raw) setUser(JSON.parse(raw) as User);
    } catch {
      // 손상된 값 무시
    }
    setReady(true);
  }, []);

  const signInMock = (u?: { name?: string; email?: string }) => {
    const next = { ...DEFAULT_USER, ...u };
    setUser(next);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // 저장 실패 무시(세션엔 반영됨)
    }
  };

  const signOut = () => {
    setUser(null);
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch {
      // 무시
    }
  };

  return (
    <AuthContext.Provider value={{ user, ready, signInMock, signOut }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within <AuthProvider>");
  return ctx;
}
