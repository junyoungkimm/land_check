"use client";

import { cn } from "@/lib/utils";

export type Provider = "kakao" | "naver" | "google";

const PROVIDERS: { id: Provider; label: string; cls: string }[] = [
  { id: "kakao", label: "카카오로 계속하기", cls: "bg-[#FEE500] text-[#191600] hover:brightness-95" },
  { id: "naver", label: "네이버로 계속하기", cls: "bg-[#03C75A] text-white hover:brightness-95" },
  { id: "google", label: "Google로 계속하기", cls: "bg-white text-ink border border-line hover:bg-paper" },
];

export function SocialButtons({ onProvider }: { onProvider: (p: Provider) => void }) {
  return (
    <div className="flex flex-col gap-2">
      {PROVIDERS.map((p) => (
        <button
          key={p.id}
          type="button"
          onClick={() => onProvider(p.id)}
          className={cn(
            "rounded-lg px-4 py-2.5 text-sm font-semibold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/50",
            p.cls,
          )}
        >
          {p.label}
        </button>
      ))}
    </div>
  );
}
