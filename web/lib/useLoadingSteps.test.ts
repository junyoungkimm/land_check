import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import { act, renderHook } from "@testing-library/react";
import { useLoadingSteps } from "./useLoadingSteps";

describe("useLoadingSteps", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("시작 시 1단계·비율 0", () => {
    const { result } = renderHook(() => useLoadingSteps(true, 20000));
    expect(result.current.stepIndex).toBe(0);
    expect(result.current.ratio).toBe(0);
  });

  it("6초 경과 → 2단계(지형·건물 생성 중)", () => {
    const { result } = renderHook(() => useLoadingSteps(true, 20000));
    act(() => vi.advanceTimersByTime(6100));
    expect(result.current.stepIndex).toBe(1);
    expect(result.current.label).toBe("지형·건물 생성 중");
  });

  it("17초 경과 → 3단계(마무리 중)", () => {
    const { result } = renderHook(() => useLoadingSteps(true, 20000));
    act(() => vi.advanceTimersByTime(17100));
    expect(result.current.stepIndex).toBe(2);
    expect(result.current.label).toBe("마무리 중");
  });

  it("오래 지나도 비율은 0.95 이하(완료 거짓표시 금지)", () => {
    const { result } = renderHook(() => useLoadingSteps(true, 20000));
    act(() => vi.advanceTimersByTime(60000));
    expect(result.current.ratio).toBeLessThanOrEqual(0.95);
    expect(result.current.ratio).toBeGreaterThan(0.9);
  });

  it("inactive면 타이머 안 돎·비율 0", () => {
    const { result } = renderHook(() => useLoadingSteps(false, 20000));
    act(() => vi.advanceTimersByTime(10000));
    expect(result.current.ratio).toBe(0);
    expect(result.current.stepIndex).toBe(0);
  });
});
