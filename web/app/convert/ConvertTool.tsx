"use client";

import { useState, type ReactNode } from "react";
import type { Bbox } from "@/lib/bbox";
import { useJob } from "@/lib/useJob";
import { Sidebar, type SidebarValue } from "@/components/convert/Sidebar";
import { ProgressPanel } from "@/components/convert/ProgressPanel";

type Props = {
  // 지도 렌더러 주입(테스트에서 가짜 맵 대체 가능).
  renderMap: (onBboxChange: (b: Bbox | null) => void) => ReactNode;
  pollMs?: number;
};

const DEFAULTS: SidebarValue = { formats: ["obj"], flatSlabs: false, flatten: false, grid: 200 };

export function ConvertTool({ renderMap, pollMs = 1500 }: Props) {
  const [bbox, setBbox] = useState<Bbox | null>(null);
  const [value, setValue] = useState<SidebarValue>(DEFAULTS);
  const { state, start, reset } = useJob(pollMs);

  const idle = state.phase === "idle";

  const onConvert = () => {
    if (!bbox) return;
    start(bbox, {
      // UI camelCase → S1 계약 snake_case 매핑.
      formats: value.formats,
      flat_slabs: value.flatSlabs,
      flatten: value.flatten,
      grid: value.grid,
    });
  };

  const onClear = () => setBbox(null);

  const onDownload = () => {
    if (!state.jobId) return;
    // 결과 엔드포인트는 Content-Disposition: attachment(zip) — 페이지 내비게이션이 아니라
    // 파일 다운로드다. 라우터 push 대신 앵커 클릭으로 브라우저 다운로드를 트리거한다
    // (파일명은 서버 Content-Disposition이 결정).
    const a = document.createElement("a");
    a.href = `/api/jobs/${state.jobId}/result`;
    a.rel = "noopener";
    document.body.appendChild(a);
    a.click();
    a.remove();
  };

  return (
    <div className="grid h-screen grid-cols-1 md:grid-cols-[2fr_1fr]">
      <div className="relative h-full min-h-[50vh]">{renderMap(setBbox)}</div>
      {idle ? (
        <Sidebar bbox={bbox} value={value} onChange={setValue} onConvert={onConvert} onClear={onClear} />
      ) : (
        <ProgressPanel state={state} onDownload={onDownload} onReset={reset} />
      )}
    </div>
  );
}
