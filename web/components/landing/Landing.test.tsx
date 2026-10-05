import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { Hero } from "./Hero";
import { HowItWorks } from "./HowItWorks";
import { ClosingCTA } from "./ClosingCTA";

describe("랜딩 섹션", () => {
  it("Hero에 변환 툴로 가는 CTA 링크(/convert)", () => {
    render(<Hero />);
    const cta = screen.getByRole("link", { name: /시작하기|변환/ });
    expect(cta).toHaveAttribute("href", "/convert");
  });

  it("HowItWorks는 3단계를 노출", () => {
    render(<HowItWorks />);
    expect(screen.getByText(/01/)).toBeInTheDocument();
    expect(screen.getByText(/02/)).toBeInTheDocument();
    expect(screen.getByText(/03/)).toBeInTheDocument();
  });

  it("ClosingCTA도 /convert로 연결", () => {
    render(<ClosingCTA />);
    expect(screen.getByRole("link", { name: /시작|변환/ })).toHaveAttribute("href", "/convert");
  });
});
