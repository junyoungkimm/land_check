import { expect, test } from "vitest";
import { render, screen } from "@testing-library/react";
import { AuthProvider } from "@/lib/auth";
import { Nav } from "@/components/landing/Nav";

test("기본(flag off): 변환 시작 유지, 로그인 UI 없음(현 데모 패리티)", () => {
  render(<AuthProvider><Nav /></AuthProvider>);
  expect(screen.getByRole("link", { name: "변환 시작" })).toHaveAttribute("href", "/convert");
  expect(screen.queryByText("로그인")).not.toBeInTheDocument();
});
