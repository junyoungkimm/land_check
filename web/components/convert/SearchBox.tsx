"use client";

import { useEffect, useRef, useState } from "react";
import { Search } from "lucide-react";
import type { GeocodeResult } from "@/lib/geocode";
import { cn } from "@/lib/utils";

type Props = { onSelect: (r: GeocodeResult) => void };

type Status = "idle" | "loading" | "done" | "error";
const DEBOUNCE_MS = 300;
const MIN_CHARS = 2;
const FOCUS_RING = "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/50";

export function SearchBox({ onSelect }: Props) {
  const [q, setQ] = useState("");
  const [results, setResults] = useState<GeocodeResult[]>([]);
  const [status, setStatus] = useState<Status>("idle");
  const [open, setOpen] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const skipNextFetchRef = useRef(false);
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    // choose()가 setQ(r.name)로 q를 바꿀 때는 재검색/재오픈 금지(결과 선택 후 드롭다운 유지 닫힘).
    if (skipNextFetchRef.current) {
      skipNextFetchRef.current = false;
      return;
    }
    const query = q.trim();
    // 길이 가드는 타이머 콜백 안에서 — 이펙트 본문 동기 setState 금지(react-hooks/set-state-in-effect).
    const timer = setTimeout(async () => {
      if (query.length < MIN_CHARS) {
        setStatus("idle");
        setResults([]);
        setOpen(false);
        return;
      }
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;
      setStatus("loading");
      setOpen(true);
      try {
        const res = await fetch(`/api/geocode?q=${encodeURIComponent(query)}`, { signal: controller.signal });
        if (!res.ok) throw new Error(String(res.status));
        const body = (await res.json()) as { results: GeocodeResult[] };
        setResults(body.results ?? []);
        setStatus("done");
      } catch (e) {
        if ((e as Error).name === "AbortError") return; // 뒤이은 요청이 이김
        setResults([]);
        setStatus("error");
      }
    }, DEBOUNCE_MS);
    return () => {
      clearTimeout(timer);
      abortRef.current?.abort(); // 키 입력/언마운트 시 진행 중 요청 취소(누수·경쟁 방지)
    };
  }, [q]);

  // 드롭다운이 열려 있는 동안만 바깥 클릭을 감지해 닫는다. mousedown은 결과 버튼의 onClick(choose)보다
  // 먼저 발생하지만, 컨테이너 내부(결과 포함) 클릭은 contains로 걸러내므로 선택을 막지 않는다.
  useEffect(() => {
    if (!open) return;
    const onDocMouseDown = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocMouseDown);
    return () => document.removeEventListener("mousedown", onDocMouseDown);
  }, [open]);

  const choose = (r: GeocodeResult) => {
    skipNextFetchRef.current = true; // 다음 q 변경(아래 setQ)은 재검색하지 않음
    onSelect(r);
    setQ(r.name);
    setOpen(false);
    setStatus("idle");
  };

  return (
    <div ref={containerRef} className="absolute left-3 top-3 z-10 w-72 max-w-[calc(100%-1.5rem)]">
      <div className="relative">
        <Search
          className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-ink/40"
          aria-hidden
        />
        <input
          type="search"
          role="searchbox"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Escape") setOpen(false);
          }}
          placeholder="지역·주소 검색 → 기본 영역 제안"
          className={cn(
            "w-full rounded-md border border-line bg-white py-2 pl-9 pr-3 text-sm shadow-sm text-ink",
            FOCUS_RING,
          )}
        />
      </div>
      {open && (
        <ul className="mt-1 max-h-64 overflow-y-auto rounded-md border border-line bg-white text-sm shadow-lg">
          {status === "loading" && <li className="px-3 py-2 text-ink/60">검색 중…</li>}
          {status === "error" && <li role="alert" className="px-3 py-2 text-accent">검색 실패 — 잠시 후 다시 시도하세요.</li>}
          {status === "done" && results.length === 0 && <li className="px-3 py-2 text-ink/60">검색 결과 없음</li>}
          {status === "done" &&
            results.map((r, i) => (
              <li key={`${r.kind}-${r.lat}-${r.lon}-${i}`}>
                <button
                  type="button"
                  onClick={() => choose(r)}
                  className={cn("flex w-full items-baseline gap-2 px-3 py-2 text-left hover:bg-paper", FOCUS_RING)}
                >
                  <span className="text-ink">{r.name}</span>
                  <span className="ml-auto text-xs text-ink/50">{r.kind === "district" ? "구·동" : "주소"}</span>
                </button>
              </li>
            ))}
        </ul>
      )}
    </div>
  );
}
