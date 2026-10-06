import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { OutputShowcase } from "./OutputShowcase";

describe("OutputShowcase", () => {
  it("3D 모델과 2D 평면도 이미지를 alt 텍스트와 함께 노출한다", () => {
    render(<OutputShowcase />);
    expect(screen.getAllByRole("img").length).toBeGreaterThanOrEqual(2);
    expect(screen.getByAltText(/3D/)).toBeInTheDocument();
    expect(screen.getByAltText(/평면도/)).toBeInTheDocument();
  });

  it("각 이미지가 showcase 산출물 경로를 가리킨다", () => {
    render(<OutputShowcase />);
    const srcs = screen.getAllByRole("img").map((i) => i.getAttribute("src") ?? "");
    expect(srcs.some((s) => s.includes("model-3d"))).toBe(true);
    expect(srcs.some((s) => s.includes("site-plan"))).toBe(true);
  });

  it("데이터 출처(VWorld)를 표기한다", () => {
    render(<OutputShowcase />);
    expect(screen.getByText(/VWorld/)).toBeInTheDocument();
  });

  it("빈 플레이스홀더 문구가 더 이상 없다", () => {
    render(<OutputShowcase />);
    expect(screen.queryByText(/렌더 미리보기/)).not.toBeInTheDocument();
  });
});
