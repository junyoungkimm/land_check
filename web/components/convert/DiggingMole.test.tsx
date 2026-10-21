import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { DiggingMole } from "./DiggingMole";

describe("DiggingMole", () => {
  it("3개 단계 라벨을 모두 렌더", () => {
    render(<DiggingMole />);
    expect(screen.getByText("데이터 수집 중")).toBeInTheDocument();
    expect(screen.getByText("지형·건물 생성 중")).toBeInTheDocument();
    expect(screen.getByText("마무리 중")).toBeInTheDocument();
  });

  it("예상 시간 안내를 렌더", () => {
    render(<DiggingMole />);
    expect(screen.getByText(/예상 약 20초/)).toBeInTheDocument();
  });

  it("현재 단계에 aria-current", () => {
    render(<DiggingMole />);
    expect(screen.getByText("데이터 수집 중").closest("li")).toHaveAttribute("aria-current", "step");
  });
});
