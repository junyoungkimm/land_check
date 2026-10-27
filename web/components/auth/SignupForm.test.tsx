import type { ReactNode } from "react";
import { beforeEach, expect, test, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AuthProvider } from "@/lib/auth";
import { SignupForm } from "@/components/auth/SignupForm";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

beforeEach(() => {
  push.mockClear();
  localStorage.clear();
});

const wrap = (ui: ReactNode) => render(<AuthProvider>{ui}</AuthProvider>);

test("이름·이메일·비번·소셜·로그인 링크 렌더", () => {
  wrap(<SignupForm />);
  expect(screen.getByLabelText("이름")).toBeInTheDocument();
  expect(screen.getByLabelText("이메일")).toBeInTheDocument();
  expect(screen.getByLabelText("비밀번호")).toBeInTheDocument();
  expect(screen.getByText("카카오로 계속하기")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "가입하기" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "로그인" })).toHaveAttribute("href", "/login");
});

test("가입 제출 → mock 로그인 후 /account 이동", async () => {
  wrap(<SignupForm />);
  await userEvent.click(screen.getByRole("button", { name: "가입하기" }));
  expect(push).toHaveBeenCalledWith("/account");
});
