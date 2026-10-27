import { expect, test, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { SocialButtons } from "@/components/auth/SocialButtons";

test("3개 소셜 버튼 렌더 + 클릭 시 onProvider(id) 호출", async () => {
  const onProvider = vi.fn();
  render(<SocialButtons onProvider={onProvider} />);
  expect(screen.getByText("카카오로 계속하기")).toBeInTheDocument();
  expect(screen.getByText("네이버로 계속하기")).toBeInTheDocument();
  expect(screen.getByText("Google로 계속하기")).toBeInTheDocument();
  await userEvent.click(screen.getByText("네이버로 계속하기"));
  expect(onProvider).toHaveBeenCalledWith("naver");
});
