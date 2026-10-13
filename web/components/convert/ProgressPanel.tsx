"use client";

import type { JobState } from "@/lib/useJob";

type Props = {
  state: JobState;
  onDownload: () => void;
  onReset: () => void;
};

export function ProgressPanel({ state, onDownload, onReset }: Props) {
  const inProgress = state.phase === "submitting" || state.phase === "polling";

  return (
    <aside className="flex h-full w-full flex-col gap-4 border-l border-line bg-paper p-6">
      {inProgress && (
        <div className="space-y-2" role="status" aria-live="polite">
          <h2 className="text-sm font-semibold">변환 중…</h2>
          <p className="text-sm text-ink/70">
            {state.status === "running"
              ? "소스를 수집하고 모델을 만드는 중입니다."
              : "작업을 준비하는 중입니다."}{" "}
            잠시만 기다려 주세요.
          </p>
          <div className="h-1 w-full overflow-hidden rounded bg-line">
            <div className="h-full w-1/3 animate-pulse rounded bg-accent" />
          </div>
        </div>
      )}

      {state.phase === "done" && (
        <div className="space-y-3">
          <h2 className="text-sm font-semibold">변환 완료</h2>
          {state.empty && (
            <p
              role="alert"
              className="rounded-md border border-accent/40 bg-accent/5 px-3 py-2 text-sm text-ink/80"
            >
              선택한 영역에 건물·도로·지적 데이터가 없습니다. 거의 빈 파일이에요 —
              도심 지역을 선택해 보세요.
            </p>
          )}
          {state.sparse && !state.empty && (
            <p
              role="status"
              className="rounded-md border border-line bg-paper px-3 py-2 text-sm text-ink/70"
            >
              이 영역엔 건물이 적어 모델이 다소 휑할 수 있어요. 더 넓게 선택하면
              완전한 블록을 받을 수 있습니다. (결과는 그대로 받을 수 있어요)
            </p>
          )}
          <button
            type="button"
            onClick={onDownload}
            className="w-full rounded-md bg-accent px-4 py-3 text-sm font-semibold text-white transition hover:bg-accent/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/50"
          >
            결과 다운로드 (zip)
          </button>
          <button
            type="button"
            onClick={onReset}
            className="w-full rounded-md border border-line px-4 py-2 text-sm transition hover:border-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/50"
          >
            새 영역 변환
          </button>
        </div>
      )}

      {state.phase === "error" && (
        <div className="space-y-3" role="alert">
          <h2 className="text-sm font-semibold text-accent">변환 실패</h2>
          <p className="text-sm text-ink/70">{state.error ?? "알 수 없는 오류가 발생했습니다."}</p>
          <button
            type="button"
            onClick={onReset}
            className="w-full rounded-md border border-accent px-4 py-2 text-sm text-accent transition hover:bg-accent/5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/50"
          >
            다시 시도
          </button>
        </div>
      )}
    </aside>
  );
}
