import { beforeEach, expect, test } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { AuthProvider } from "@/lib/auth";
import AccountPage from "@/app/account/page";

beforeEach(() => localStorage.clear());

test("로그아웃이면 로그인 유도", async () => {
  render(<AuthProvider><AccountPage /></AuthProvider>);
  await waitFor(() => expect(screen.getByText("로그인이 필요해요.")).toBeInTheDocument());
});

test("로그인(복원)이면 프로필 + 목록", async () => {
  localStorage.setItem("dothe.mockUser", JSON.stringify({ name: "홍길동", email: "a@b.com" }));
  render(<AuthProvider><AccountPage /></AuthProvider>);
  await waitFor(() => expect(screen.getByText("홍길동")).toBeInTheDocument());
  expect(screen.getByText(/계림동/)).toBeInTheDocument();
});
