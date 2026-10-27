import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { AuthProvider } from "@/lib/auth";
import { ConvertHeader } from "./ConvertHeader";

// ConvertHeader는 AuthNavSlot(useAuth 소비)을 포함하는 client 컴포넌트라
// AuthProvider 아래에서 렌더해야 한다(Provider 밖이면 throw).
describe("ConvertHeader", () => {
  it("로고·홈은 / 로, 변환은 /convert 로 링크", () => {
    render(<AuthProvider><ConvertHeader /></AuthProvider>);
    expect(screen.getByRole("link", { name: "dothe 홈" })).toHaveAttribute("href", "/");
    expect(screen.getByRole("link", { name: "홈" })).toHaveAttribute("href", "/");
    expect(screen.getByRole("link", { name: "변환" })).toHaveAttribute("href", "/convert");
  });

  it("현재 페이지(변환)에 aria-current='page'", () => {
    render(<AuthProvider><ConvertHeader /></AuthProvider>);
    expect(screen.getByRole("link", { name: "변환" })).toHaveAttribute("aria-current", "page");
  });
});
