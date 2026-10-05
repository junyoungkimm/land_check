export type GeocodeResult = { name: string; lat: number; lon: number; kind: "district" | "address" };

type Point = { x?: unknown; y?: unknown };
type Item = { title?: unknown; address?: { road?: unknown; parcel?: unknown }; point?: Point };

// VWorld 검색 응답 1종(district 또는 address)을 정규화 배열로. status별 분기:
//   OK → items 매핑, NOT_FOUND/빈 → [], ERROR → throw(route가 allSettled로 흡수).
// 좌표(point.x=경도, y=위도)는 문자열이라 Number()로 변환, 유효하지 않으면 해당 item 스킵.
export function parseVworldSearch(json: unknown, kind: "district" | "address"): GeocodeResult[] {
  const res = (json as { response?: { status?: string; result?: { items?: unknown }; error?: { text?: unknown } } })?.response;
  if (!res) return [];
  if (res.status === "ERROR") throw new Error(`VWorld ERROR: ${String(res.error?.text ?? "unknown")}`);
  if (res.status !== "OK") return []; // NOT_FOUND 등
  const items = Array.isArray(res.result?.items) ? (res.result!.items as Item[]) : [];
  const out: GeocodeResult[] = [];
  for (const it of items) {
    const lon = Number(it?.point?.x);
    const lat = Number(it?.point?.y);
    if (!Number.isFinite(lon) || !Number.isFinite(lat)) continue;
    const name =
      kind === "district"
        ? String(it?.title ?? "")
        : String(it?.address?.road ?? it?.address?.parcel ?? "");
    if (!name) continue;
    out.push({ name, lat, lon, kind });
  }
  return out;
}
