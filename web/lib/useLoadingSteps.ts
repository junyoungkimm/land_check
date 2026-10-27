"use client";

import { useEffect, useState } from "react";

export type LoadingStep = { label: string; untilMs: number };

export const LOADING_STEPS: LoadingStep[] = [
  { label: "데이터 수집 중", untilMs: 6000 },
  { label: "지형·건물 생성 중", untilMs: 17000 },
  { label: "마무리 중", untilMs: Infinity },
];

const TICK_MS = 100;
const MAX_RATIO = 0.95; // 실제 done 전엔 100% 금지(정직성)

export type LoadingProgress = { stepIndex: number; label: string; ratio: number };

// active: 변환 진행 중일 때만 타이머/연출 동작. estimateMs: 체감 추정(기본 20초).
export function useLoadingSteps(active: boolean, estimateMs = 20000): LoadingProgress {
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    if (!active) {
      setElapsed(0);
      return;
    }
    const h = setInterval(() => setElapsed((e) => e + TICK_MS), TICK_MS);
    return () => clearInterval(h);
  }, [active]);

  if (!active) return { stepIndex: 0, label: LOADING_STEPS[0].label, ratio: 0 };

  const stepIndex = LOADING_STEPS.findIndex((s) => elapsed < s.untilMs);
  const t = Math.min(1, elapsed / estimateMs);
  const ratio = Math.min(MAX_RATIO, Math.pow(t, 1.5)); // slow-to-fast
  return { stepIndex, label: LOADING_STEPS[stepIndex].label, ratio };
}
