"use client";

import type { Bbox } from "@/lib/bbox";
import { bboxAreaKm2, formatBbox, withinSpanGuard } from "@/lib/bbox";
import { FORMAT_OPTIONS, GRID_PRESETS, MAX_SPAN_DEG } from "@/lib/constants";

export type SidebarValue = {
  formats: string[];
  flatSlabs: boolean;
  flatten: boolean;
  grid: number;
};

type Props = {
  bbox: Bbox | null;
  value: SidebarValue;
  onChange: (v: SidebarValue) => void;
  onConvert: () => void;
};

export function Sidebar({ bbox, value, onChange, onConvert }: Props) {
  const withinGuard = bbox ? withinSpanGuard(bbox) : false;
  const canConvert = bbox !== null && withinGuard && value.formats.length > 0;

  const toggleFormat = (f: string) => {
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
          <div className="space-y-1 text-sm">
            <p className="font-medium">{bboxAreaKm2(bbox).toFixed(2)} ㎢</p>
            <p className="break-all text-xs text-ink/60">{formatBbox(bbox)}</p>
            {withinGuard ? null : (
              <p role="alert" className="text-xs font-medium text-accent">
                한 변이 최대 {MAX_SPAN_DEG}°(≈20km) 범위를 초과했습니다. 영역을 줄여 주세요.
              </p>
            )}
          </div>
        ) : (
          <p className="text-sm text-ink/60">지도에서 영역을 그리세요.</p>
        )}
      </section>

      {/* ② 포맷 */}
      <section>
        <h2 className="mb-2 text-sm font-semibold text-ink">② 포맷</h2>
        <div className="flex flex-wrap gap-2">
          {FORMAT_OPTIONS.map((opt) => {
            const active = value.formats.includes(opt.value);
            return (
              <button
                key={opt.value}
                type="button"
                onClick={() => toggleFormat(opt.value)}
                aria-pressed={active}
                className={
                  "rounded-full border px-3 py-1 text-xs transition " +
                  (active
                    ? "border-accent bg-accent text-white"
                    : "border-line bg-white text-ink hover:border-accent")
                }
              >
                {opt.label}
              </button>
            );
          })}
        </div>
      </section>

      {/* ③ 옵션 */}
      <section>
        <h2 className="mb-2 text-sm font-semibold text-ink">③ 옵션</h2>
        <div className="space-y-3 text-sm">
          <label className="flex items-center justify-between">
            <span>평평 슬래브</span>
            <input
              type="checkbox"
              checked={value.flatSlabs}
              onChange={(e) => onChange({ ...value, flatSlabs: e.target.checked })}
            />
          </label>
          <label className="flex items-center justify-between">
            <span>대지 평탄화</span>
            <input
              type="checkbox"
              checked={value.flatten}
              onChange={(e) => onChange({ ...value, flatten: e.target.checked })}
            />
          </label>
          <label className="flex items-center justify-between gap-2">
            <span>품질</span>
            <select
              className="rounded border border-line bg-white px-2 py-1"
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
        className="mt-auto rounded-md bg-accent px-4 py-3 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-40"
      >
        변환하기
      </button>
    </aside>
  );
}
