import type { ReactNode } from "react";
import { beforeEach, expect, test } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import { AuthProvider, useAuth } from "@/lib/auth";

const wrapper = ({ children }: { children: ReactNode }) => <AuthProvider>{children}</AuthProvider>;

beforeEach(() => localStorage.clear());

test("초기엔 로그아웃(null), 마운트 후 ready=true", async () => {
  const { result } = renderHook(() => useAuth(), { wrapper });
  expect(result.current.user).toBeNull();
  await waitFor(() => expect(result.current.ready).toBe(true));
});

test("signInMock() → 기본 더미 user", () => {
  const { result } = renderHook(() => useAuth(), { wrapper });
  act(() => result.current.signInMock());
  expect(result.current.user).toEqual({ name: "dothe 사용자", email: "user@example.com" });
});

test("signInMock({email}) → 이메일 오버라이드", () => {
  const { result } = renderHook(() => useAuth(), { wrapper });
  act(() => result.current.signInMock({ email: "a@b.com" }));
  expect(result.current.user?.email).toBe("a@b.com");
});

test("signOut() → null", () => {
  const { result } = renderHook(() => useAuth(), { wrapper });
  act(() => result.current.signInMock());
  act(() => result.current.signOut());
  expect(result.current.user).toBeNull();
});

test("localStorage에서 복원", async () => {
  localStorage.setItem("dothe.mockUser", JSON.stringify({ name: "X", email: "x@y.com" }));
  const { result } = renderHook(() => useAuth(), { wrapper });
  await waitFor(() => expect(result.current.user?.email).toBe("x@y.com"));
});

test("signInMock은 localStorage에 쓰고, signOut은 지운다 (영속 왕복)", () => {
  const { result } = renderHook(() => useAuth(), { wrapper });
  act(() => result.current.signInMock({ email: "a@b.com" }));
  expect(JSON.parse(localStorage.getItem("dothe.mockUser")!).email).toBe("a@b.com");
  act(() => result.current.signOut());
  expect(localStorage.getItem("dothe.mockUser")).toBeNull();
});

test("Provider 밖 useAuth는 throw", () => {
  expect(() => renderHook(() => useAuth())).toThrow();
});
