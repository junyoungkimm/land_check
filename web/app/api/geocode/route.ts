import { NextResponse } from "next/server";
import { parseVworldSearch, type GeocodeResult } from "@/lib/geocode";

export const dynamic = "force-dynamic"; // 검색 프록시는 캐시 금지

const VWORLD_SEARCH = "https://api.vworld.kr/req/search";
const UPSTREAM_PAGE_SIZE = 8; // VWorld 질의당 요청 건수
const MAX_RESULTS = 8; // 병합·중복제거 후 최종 반환 상한
const TIMEOUT_MS = 8_000;

function buildUrl(q: string, key: string, type: "district" | "address"): string {
  const category = type === "district" ? "L4" : "road";
  const p = new URLSearchParams({
    service: "search",
    request: "search",
    version: "2.0",
    crs: "EPSG:4326",
    format: "json",
    size: String(UPSTREAM_PAGE_SIZE),
    type,
    category,
    query: q,
    key,
  });
  return `${VWORLD_SEARCH}?${p.toString()}`;
}

// 단일 VWorld 질의 → 정규화 결과. 네트워크/파싱/ERROR 실패는 throw(호출측 allSettled가 흡수).
async function queryVworld(q: string, key: string, kind: "district" | "address"): Promise<GeocodeResult[]> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  try {
    const res = await fetch(buildUrl(q, key, kind), { signal: controller.signal });
    const json = await res.json();
    return parseVworldSearch(json, kind);
  } finally {
    clearTimeout(timer);
  }
}

// 좌표를 5자리로 반올림한 키로 근접 중복 제거(district·address가 같은 지점을 가리킬 때).
function dedupe(results: GeocodeResult[]): GeocodeResult[] {
  const seen = new Set<string>();
  const out: GeocodeResult[] = [];
  for (const r of results) {
    const k = `${r.lat.toFixed(5)},${r.lon.toFixed(5)}`;
    if (seen.has(k)) continue;
    seen.add(k);
    out.push(r);
  }
  return out;
}

export async function GET(req: Request) {
  const q = (new URL(req.url).searchParams.get("q") ?? "").trim();
  if (!q) return NextResponse.json({ results: [] });

  const key = process.env.VWORLD_KEY;
  if (!key) {
    console.error("[geocode] search key not configured");
    return NextResponse.json({ detail: "search backend not configured" }, { status: 500 });
  }

  const settled = await Promise.allSettled([
    queryVworld(q, key, "district"),
    queryVworld(q, key, "address"),
  ]);

  const ok = settled.filter((s): s is PromiseFulfilledResult<GeocodeResult[]> => s.status === "fulfilled");
  if (ok.length === 0) {
    settled.forEach((s) => s.status === "rejected" && console.error("[geocode] upstream failed:", s.reason));
    return NextResponse.json({ detail: "search upstream unreachable" }, { status: 502 });
  }

  const merged = dedupe(ok.flatMap((s) => s.value)).slice(0, MAX_RESULTS);
  return NextResponse.json({ results: merged });
}
