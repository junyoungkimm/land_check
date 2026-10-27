import { beforeEach, expect, test } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AuthProvider, useAuth } from "@/lib/auth";
import { AccountMenu } from "@/components/auth/AccountMenu";

function Harness() {
  const { signInMock, user } = useAuth();
  return (
    <>
      <button onClick={() => signInMock({ name: "홍길동" })}>mock-in</button>
      {user && <AccountMenu />}
    </>
  );
}

beforeEach(() => localStorage.clear());

test("로그인 시 이니셜 트리거 → 메뉴 열기 → 로그아웃이 user를 비움", async () => {
  render(<AuthProvider><Harness /></AuthProvider>);
  await userEvent.click(screen.getByText("mock-in"));

  const trigger = screen.getByLabelText("계정 메뉴");
  expect(trigger).toHaveTextContent("홍"); // 이름 첫 글자

  await userEvent.click(trigger);
  const logout = await screen.findByText("로그아웃");
  await userEvent.click(logout);

  // user=null → Harness가 AccountMenu 언마운트
  await waitFor(() => expect(screen.queryByLabelText("계정 메뉴")).not.toBeInTheDocument());
});

test("메뉴 항목 '내 변환'은 /account 앵커로 렌더 (base-ui render prop 회귀 가드)", async () => {
  render(<AuthProvider><Harness /></AuthProvider>);
  await userEvent.click(screen.getByText("mock-in"));
  await userEvent.click(screen.getByLabelText("계정 메뉴"));
  const item = await screen.findByRole("menuitem", { name: "내 변환" });
  expect(item).toHaveAttribute("href", "/account");
});
