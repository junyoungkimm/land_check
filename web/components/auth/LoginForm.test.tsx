import type { ReactNode } from "react";
import { beforeEach, expect, test, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AuthProvider } from "@/lib/auth";
import { LoginForm } from "@/components/auth/LoginForm";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

beforeEach(() => {
  push.mockClear();
  localStorage.clear();
});

const wrap = (ui: ReactNode) => render(<AuthProvider>{ui}</AuthProvider>);

test("소셜·이메일/비번·회원가입 링크·신뢰문구 렌더", () => {
  wrap(<LoginForm />);
  expect(screen.getByText("카카오로 계속하기")).toBeInTheDocument();
  expect(screen.getByLabelText("이메일")).toBeInTheDocument();
  expect(screen.getByLabelText("비밀번호")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "로그인" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "회원가입" })).toHaveAttribute("href", "/signup");
  expect(screen.getByText(/안전하게 보관/)).toBeInTheDocument();
});

test("로그인 제출 → mock 로그인 후 /account 이동", async () => {
  wrap(<LoginForm />);
  // required 필드라 채워야 네이티브 검증 통과 후 submit
  await userEvent.type(screen.getByLabelText("이메일"), "a@b.com");
  await userEvent.type(screen.getByLabelText("비밀번호"), "pw123456");
  await userEvent.click(screen.getByRole("button", { name: "로그인" }));
  expect(push).toHaveBeenCalledWith("/account");
});

test("빈 폼 제출은 required에 막혀 이동 안 함", async () => {
  wrap(<LoginForm />);
  await userEvent.click(screen.getByRole("button", { name: "로그인" }));
  expect(push).not.toHaveBeenCalled();
});

test("소셜 버튼 클릭도 로그인 처리 → /account", async () => {
  wrap(<LoginForm />);
  await userEvent.click(screen.getByText("카카오로 계속하기"));
  expect(push).toHaveBeenCalledWith("/account");
});
