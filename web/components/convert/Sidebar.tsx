"use client";

import type { Bbox } from "@/lib/bbox";
import { bboxAreaKm2, formatBbox, withinSpanGuard } from "@/lib/bbox";
import { FORMAT_OPTIONS, GRID_PRESETS, MAX_SPAN_DEG, type FormatKey } from "@/lib/constants";
import { cn } from "@/lib/utils";

export type SidebarValue = {
  formats: FormatKey[]; // FormatKey 유니온 유지 — 오타·미허용 포맷을 컴파일타임에 차단(S1 payload 경계)
  flatSlabs: boolean;
  flatten: boolean;
  grid: number;
};

type Props = {
  bbox: Bbox | null;
  value: SidebarValue;
  onChange: (v: SidebarValue) => void;
  onConvert: () => void;
  onClear: () => void;
};

// 디자인 노트(스펙 §5 대비 의도적 편차): 브랜드 테라코타가 모든 상호작용 요소의 색을 지정하므로
// shadcn 프리미티브의 기본 variant(muted/near-black)를 전면 덮어써야 한다. base-ui Toggle의
// data-[state]/aria-pressed 변형 색을 매번 재정의하는 것은 깨지기 쉽고 jsdom에서 시각검증이 불가해,
// 토큰으로 스타일한 접근성 갖춘 네이티브 요소(aria-pressed 버튼·label 래핑 checkbox·native select)를
// 쓴다. 포커스 링은 ui/ 프리미티브와 동일하게 명시한다.
const FOCUS_RING = "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/50";

export function Sidebar({ bbox, value, onChange, onConvert, onClear }: Props) {
  const withinGuard = bbox ? withinSpanGuard(bbox) : false;
  const hasBbox = bbox !== null;
  const noFormats = value.formats.length === 0;
  const canConvert = hasBbox && withinGuard && !noFormats;

  const toggleFormat = (f: FormatKey) => {
    const next = value.formats.includes(f)
      ? value.formats.filter((x) => x !== f)
      : [...value.formats, f];
    onChange({ ...value, formats: next });
  };

  return (
    <aside className="flex h-full w-full flex-col gap-6 overflow-y-auto border-l border-line bg-paper p-6">
      {/* ① 영역 */}
      <section>
        <h2 className="mb-2 text-sm font-semibold text-ink">① 영역</h2>
        {bbox ? (
          <>
            <div className="space-y-1 text-sm">
              <p className="font-medium">{bboxAreaKm2(bbox).toFixed(2)} ㎢</p>
              <p className="break-all text-xs text-ink/70">{formatBbox(bbox)}</p>
              {withinGuard ? null : (
                <p role="alert" className="text-xs font-medium text-accent">
                  한 변이 최대 {MAX_SPAN_DEG}°(≈20km) 범위를 초과했습니다. 영역을 줄여 주세요.
                </p>
              )}
            </div>
            <button
              type="button"
              onClick={onClear}
              className={cn(
                "mt-2 rounded-md border border-line px-3 py-1 text-xs text-ink/80 transition hover:border-accent hover:text-accent",
                FOCUS_RING,
              )}
            >
              영역 지우기
            </button>
          </>
        ) : (
          <p className="text-sm leading-relaxed text-ink/70">
            위 검색창에서 지역을 찾으면 기본 영역이 제안됩니다. 또는 지도에서 두 지점을 클릭해 직접
            영역을 그릴 수 있어요.
          </p>
        )}
      </section>

      {/* ② 포맷 */}
      <section>
        <h2 id="fmt-heading" className="mb-2 text-sm font-semibold text-ink">
          ② 포맷
        </h2>
        <div role="group" aria-labelledby="fmt-heading" className="flex flex-wrap gap-2">
          {FORMAT_OPTIONS.map((opt) => {
            const active = value.formats.includes(opt.value);
            return (
              <button
                key={opt.value}
                type="button"
                onClick={() => toggleFormat(opt.value)}
                aria-pressed={active}
                className={cn(
                  "rounded-full border px-3 py-1 text-xs transition",
                  FOCUS_RING,
                  active
                    ? "border-accent bg-accent text-white"
                    : "border-line bg-white text-ink hover:border-accent",
                )}
              >
                {opt.label}
              </button>
            );
          })}
        </div>
        {hasBbox && withinGuard && noFormats && (
          <p className="mt-2 text-xs text-ink/70">포맷을 하나 이상 선택하세요.</p>
        )}
      </section>

      {/* ③ 옵션 */}
      <section>
        <h2 className="mb-2 text-sm font-semibold text-ink">③ 옵션</h2>
        <div className="space-y-3 text-sm">
          <label className="flex items-center justify-between">
            <span>평평 슬래브</span>
            <input
              type="checkbox"
              className={cn("size-4 accent-[var(--accent)]", FOCUS_RING)}
              checked={value.flatSlabs}
              onChange={(e) => onChange({ ...value, flatSlabs: e.target.checked })}
            />
          </label>
          <label className="flex items-center justify-between">
            <span>대지 평탄화</span>
            <input
              type="checkbox"
              className={cn("size-4 accent-[var(--accent)]", FOCUS_RING)}
              checked={value.flatten}
              onChange={(e) => onChange({ ...value, flatten: e.target.checked })}
            />
          </label>
          <label className="flex items-center justify-between gap-2">
            <span>품질</span>
            <select
              className={cn("rounded border border-line bg-white px-2 py-1", FOCUS_RING)}
              value={value.grid}
              onChange={(e) => onChange({ ...value, grid: Number(e.target.value) })}
            >
              {GRID_PRESETS.map((p) => (
                <option key={p.value} value={p.value}>
                  {p.label}
                </option>
              ))}
            </select>
          </label>
        </div>
      </section>

      <button
        type="button"
        disabled={!canConvert}
        onClick={onConvert}
        className={cn(
          "mt-auto rounded-md bg-accent px-4 py-3 text-sm font-semibold text-white transition",
          "hover:bg-accent/90 disabled:cursor-not-allowed disabled:opacity-40",
          FOCUS_RING,
        )}
      >
        변환하기
      </button>
    </aside>
  );
}
