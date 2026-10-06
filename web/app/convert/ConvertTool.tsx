"use client";

import { useRef, useState, type ReactNode } from "react";
import type { Bbox } from "@/lib/bbox";
import type { GeocodeResult } from "@/lib/geocode";
import { useJob } from "@/lib/useJob";
import { Sidebar, type SidebarValue } from "@/components/convert/Sidebar";
import { SearchBox } from "@/components/convert/SearchBox";
import { ProgressPanel } from "@/components/convert/ProgressPanel";
import { ConvertHeader } from "@/components/convert/ConvertHeader";
import type { MapController } from "@/components/convert/MapCanvas";

type Props = {
  // 지도 렌더러 주입(테스트에서 가짜 맵 대체). onReady로 명령형 컨트롤러를 받는다.
  renderMap: (
    onBboxChange: (b: Bbox | null) => void,
    onReady: (c: MapController) => void,
  ) => ReactNode;
  pollMs?: number;
};

const DEFAULTS: SidebarValue = { formats: ["obj"], flatSlabs: false, flatten: false, grid: 200 };

export function ConvertTool({ renderMap, pollMs = 1500 }: Props) {
  const [bbox, setBbox] = useState<Bbox | null>(null);
  const [value, setValue] = useState<SidebarValue>(DEFAULTS);
  const { state, start, reset } = useJob(pollMs);
  const controllerRef = useRef<MapController | null>(null);

  const idle = state.phase === "idle";

  const onSelect = (r: GeocodeResult) => {
    const c = controllerRef.current;
    if (!c) return;
    c.dropPin(r.lat, r.lon);
    c.suggestArea(r.lat, r.lon); // 제안 사각형 + fitBounds 프레이밍 + onBboxChange(bbox)
  };

  const onClear = () => controllerRef.current?.clearSelection();

  const onConvert = () => {
    if (!bbox) return;
    start(bbox, {
      formats: value.formats,
      flat_slabs: value.flatSlabs,
      flatten: value.flatten,
      grid: value.grid,
    });
  };

  const onDownload = () => {
    if (!state.jobId) return;
    const a = document.createElement("a");
    a.href = `/api/jobs/${state.jobId}/result`;
    a.rel = "noopener";
    document.body.appendChild(a);
    a.click();
    a.remove();
  };

  return (
    <div className="flex h-screen flex-col">
      <ConvertHeader />
      {/* min-h-0: flex 자식 기본 min-height:auto가 축소를 막아 지도 높이 계산이 깨지는 것 방지
          (지도 컨테이너가 '뷰포트−헤더' 높이를 정확히 받도록). */}
      <div className="grid min-h-0 flex-1 grid-cols-1 md:grid-cols-[2fr_1fr]">
        <div className="relative h-full min-h-[50vh]">
          {/* react-hooks/refs: onReady는 콜백 ref(ref={el => ref.current = el})와 동치인 명령형
              핸드오프다 — 렌더 출력을 읽지 않고 쓰기만 하며, 실제 MapCanvas는 map.on("load")
              핸들러(렌더 이후)에서만 호출한다. 린트는 "ref=" 속성만 면제해 커스텀 onReady 인자를
              오탐 처리한다. */}
          {/* eslint-disable-next-line react-hooks/refs */}
          {renderMap(setBbox, (c) => {
            controllerRef.current = c;
          })}
          <SearchBox onSelect={onSelect} />
          {/* 빈 상태 온보딩: 영역을 어떻게 지정하는지 안내(영역이 생기면 사라짐). pointer-events-none로
              힌트 위에서도 지도를 클릭해 그릴 수 있게 한다. */}
          {!bbox && (
            <div className="pointer-events-none absolute inset-x-0 bottom-8 flex justify-center px-4">
              <p className="rounded-full bg-ink/85 px-4 py-2 text-center text-xs font-medium text-white shadow-lg">
                지역을 검색하거나, 지도에서 두 지점을 클릭해 영역을 지정하세요.
              </p>
            </div>
          )}
        </div>
        {idle ? (
          <Sidebar bbox={bbox} value={value} onChange={setValue} onConvert={onConvert} onClear={onClear} />
        ) : (
          <ProgressPanel state={state} onDownload={onDownload} onReset={reset} />
        )}
      </div>
    </div>
  );
}
