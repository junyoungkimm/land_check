import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { ConvertHeader } from "./ConvertHeader";

describe("ConvertHeader", () => {
  it("로고·홈은 / 로, 변환은 /convert 로 링크", () => {
    render(<ConvertHeader />);
    expect(screen.getByRole("link", { name: "land_check" })).toHaveAttribute("href", "/");
    expect(screen.getByRole("link", { name: "홈" })).toHaveAttribute("href", "/");
    expect(screen.getByRole("link", { name: "변환" })).toHaveAttribute("href", "/convert");
  });

  it("현재 페이지(변환)에 aria-current='page'", () => {
    render(<ConvertHeader />);
    expect(screen.getByRole("link", { name: "변환" })).toHaveAttribute("aria-current", "page");
  });
});
