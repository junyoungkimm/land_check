import { beforeEach, expect, test } from "vitest";
import { render, screen } from "@testing-library/react";
import { AuthProvider } from "@/lib/auth";
import { AuthNavSlot } from "@/components/auth/AuthNavSlot";

beforeEach(() => localStorage.clear());

test("authEnabled=false → 아무것도 렌더 안 함", () => {
  const { container } = render(<AuthProvider><AuthNavSlot authEnabled={false} /></AuthProvider>);
  expect(container).toBeEmptyDOMElement();
});

test("authEnabled + 로그아웃 → 로그인 링크", async () => {
  render(<AuthProvider><AuthNavSlot authEnabled /></AuthProvider>);
  const link = await screen.findByRole("link", { name: "로그인" });
  expect(link).toHaveAttribute("href", "/login");
});

test("authEnabled + 로그인(복원) → 내 변환 + 계정메뉴", async () => {
  localStorage.setItem("dothe.mockUser", JSON.stringify({ name: "홍길동", email: "a@b.com" }));
  render(<AuthProvider><AuthNavSlot authEnabled /></AuthProvider>);
  expect(await screen.findByRole("link", { name: "내 변환" })).toHaveAttribute("href", "/account");
  expect(screen.getByLabelText("계정 메뉴")).toBeInTheDocument();
});
