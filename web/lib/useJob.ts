"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { Bbox } from "./bbox";

export type JobPhase = "idle" | "submitting" | "polling" | "done" | "error";

export type JobState = {
  phase: JobPhase;
  jobId?: string;
  status?: string; // queued | running | done | failed
  error?: string;
  empty?: boolean; // done일 때만 — 건물·도로·지적 전무(빈 영역 안내 근거)
  sparse?: boolean; // done일 때만 — 건물 소수(과소 선택) 비차단 안내 근거
};

export type JobOptions = {
  formats: string[];
  grid?: number;
  auto_terrain?: boolean; // 지형 처리 자동(도심=평평·산=지형). 서비스가 Options로 전달.
};

const INITIAL: JobState = { phase: "idle" };

export function useJob(pollMs = 1500) {
  const [state, setState] = useState<JobState>(INITIAL);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const stopped = useRef(false);

  const clear = () => {
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
  };

  const reset = useCallback(() => {
    stopped.current = true;
    clear();
    setState(INITIAL);
  }, []);

  const poll = useCallback(
    (jobId: string) => {
      const tick = async () => {
        if (stopped.current) return;
        try {
          const res = await fetch(`/api/jobs/${jobId}`);
          const data = await res.json().catch(() => ({}));
          if (stopped.current) return;
          if (!res.ok) {
            setState({ phase: "error", jobId, error: data.detail ?? `HTTP ${res.status}` });
            return;
          }
          if (data.status === "done") {
            setState({ phase: "done", jobId, status: "done",
              empty: data.empty === true, sparse: data.sparse === true });
            return;
          }
          if (data.status === "failed") {
            setState({ phase: "error", jobId, status: "failed", error: data.error ?? "변환 실패" });
            return;
          }
          setState({ phase: "polling", jobId, status: data.status });
          timer.current = setTimeout(tick, pollMs); // queued/running → 재폴링
        } catch {
          if (stopped.current) return;
          setState({ phase: "error", jobId, error: "네트워크 오류" });
        }
      };
      timer.current = setTimeout(tick, pollMs);
    },
    [pollMs],
  );

  const start = useCallback(
    async (bbox: Bbox, options: JobOptions) => {
      stopped.current = false;
      clear();
      setState({ phase: "submitting" });
      try {
        const res = await fetch("/api/jobs", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ bbox, options }),
        });
        const data = await res.json().catch(() => ({}));
        if (stopped.current) return; // POST 대기 중 reset/unmount → 상태 복원 금지
        if (!res.ok) {
          setState({ phase: "error", error: data.detail ?? `HTTP ${res.status}` });
          return;
        }
        setState({ phase: "polling", jobId: data.job_id, status: data.status });
        poll(data.job_id);
      } catch {
        if (stopped.current) return; // poll의 tick 가드와 대칭
        setState({ phase: "error", error: "백엔드에 연결할 수 없습니다" });
      }
    },
    [poll],
  );

  // 언마운트 시 폴링 중단 — 떠난 뒤에도 tick이 fetch·setState·재arming하는 누수 방지.
  useEffect(() => {
    return () => {
      stopped.current = true;
      clear();
    };
  }, []);

  return { state, start, reset };
}
