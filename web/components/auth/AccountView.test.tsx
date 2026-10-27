import { expect, test } from "vitest";
import { render, screen } from "@testing-library/react";
import { AccountView, SAMPLE_JOBS } from "@/components/auth/AccountView";

test("로그아웃 상태 → 로그인 유도", () => {
  render(<AccountView user={null} jobs={[]} />);
  expect(screen.getByText("로그인이 필요해요.")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "로그인하러 가기" })).toHaveAttribute("href", "/login");
});

test("로그인 상태 + 목록 → 프로필 + 변환 행", () => {
  render(<AccountView user={{ name: "홍길동", email: "a@b.com" }} jobs={SAMPLE_JOBS} />);
  expect(screen.getByText("홍길동")).toBeInTheDocument();
  expect(screen.getByText("a@b.com")).toBeInTheDocument();
  expect(screen.getByText(/계림동/)).toBeInTheDocument();
});

test("로그인 상태 + 빈 목록 → 온보딩 문구", () => {
  render(<AccountView user={{ name: "홍길동", email: "a@b.com" }} jobs={[]} />);
  expect(screen.getByText(/아직 변환 내역이 없어요/)).toBeInTheDocument();
});
