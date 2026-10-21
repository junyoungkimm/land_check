"use client";

import Image from "next/image";
import { useLoadingSteps, LOADING_STEPS } from "@/lib/useLoadingSteps";

// 변환 중 오른쪽 패널 로더. 두더지 땅파기 애니(투명 WebP) + 시간기반 단계/진행바.
// 단계/비율은 useLoadingSteps(연출) — 실제 완료는 ProgressPanel done 분기가 담당.
export function DiggingMole() {
  const { stepIndex, ratio } = useLoadingSteps(true);

  return (
    <div className="flex flex-col items-center gap-4">
      {/* 두더지 땅파기 애니(투명 WebP). unoptimized: Next 옵티마이저가 애니 WebP를 재인코딩해 멈추는 것 방지. */}
      <div className="relative aspect-video w-full max-w-[300px]">
        <Image src="/mole-dig.webp" alt="" fill sizes="300px" unoptimized priority className="object-contain" />
      </div>

      <ol className="w-full space-y-1.5">
        {LOADING_STEPS.map((step, i) => {
          const state = i < stepIndex ? "done" : i === stepIndex ? "current" : "todo";
          return (
            <li
              key={step.label}
              aria-current={state === "current" ? "step" : undefined}
              className={
                "flex items-center gap-2 text-sm " +
                (state === "current"
                  ? "font-semibold text-ink"
                  : state === "done"
                    ? "text-ink/50"
                    : "text-ink/40")
              }
            >
              <span
                className={
                  "inline-block size-1.5 rounded-full " +
                  (state === "todo" ? "bg-line" : "bg-accent")
                }
              />
              {step.label}
            </li>
          );
        })}
      </ol>

      <div className="h-1.5 w-full overflow-hidden rounded-full bg-line" aria-hidden>
        <div
          className="h-full rounded-full bg-accent transition-[width] duration-200 ease-out"
          style={{ width: `${Math.round(ratio * 100)}%` }}
        />
      </div>

      <p className="text-xs text-ink/50">예상 약 20초 · 두더지가 열심히 파는 중이에요</p>
    </div>
  );
}
