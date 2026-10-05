import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { GET } from "./route";

function req(q: string) {
  return new Request(`http://localhost/api/geocode?q=${encodeURIComponent(q)}`);
}
function vworld(items: unknown[], status = "OK") {
  return new Response(JSON.stringify({ response: { status, result: { items } } }), {
    status: 200,
    headers: { "content-type": "application/json" },
  });
}

describe("GET /api/geocode 프록시", () => {
  beforeEach(() => {
    process.env.VWORLD_KEY = "test-key";
    vi.stubGlobal("fetch", vi.fn());
  });
  afterEach(() => vi.unstubAllGlobals());

  it("district+address 병렬 호출·병합·정규화", async () => {
    (fetch as any)
      .mockResolvedValueOnce(vworld([{ title: "역삼동", point: { x: "127.03", y: "37.50" } }])) // district
      .mockResolvedValueOnce(vworld([{ address: { road: "테헤란로 1" }, point: { x: "127.04", y: "37.51" } }])); // address
    const res = await GET(req("역삼"));
    expect(res.status).toBe(200);
    const body = await res.json();
    expect(body.results).toEqual([
      { name: "역삼동", lat: 37.5, lon: 127.03, kind: "district" },
      { name: "테헤란로 1", lat: 37.51, lon: 127.04, kind: "address" },
    ]);
  });

  it("두 VWorld URL에 올바른 파라미터(type·category·key)", async () => {
    (fetch as any).mockResolvedValue(vworld([]));
    await GET(req("강남구"));
    const urls = (fetch as any).mock.calls.map((c: any[]) => String(c[0]));
    const district = urls.find((u: string) => u.includes("type=district"));
    const address = urls.find((u: string) => u.includes("type=address"));
    expect(district).toContain("category=L4");
    expect(district).toContain("query=%EA%B0%95%EB%82%A8%EA%B5%AC");
    expect(district).toContain("key=test-key");
    expect(address).toContain("category=road");
  });

  it("좌표 근접 중복은 하나로", async () => {
    (fetch as any)
      .mockResolvedValueOnce(vworld([{ title: "역삼동", point: { x: "127.03000", y: "37.50000" } }]))
      .mockResolvedValueOnce(vworld([{ address: { road: "역삼동길" }, point: { x: "127.03000", y: "37.50000" } }]));
    const body = await (await GET(req("역삼"))).json();
    expect(body.results.length).toBe(1);
  });

  it("빈 q → 200 빈 결과(VWorld 호출 안 함)", async () => {
    const body = await (await GET(req(""))).json();
    expect(body.results).toEqual([]);
    expect((fetch as any).mock.calls.length).toBe(0);
  });

  it("한쪽(address) 실패해도 다른 쪽(district) 결과 반환", async () => {
    (fetch as any)
      .mockResolvedValueOnce(vworld([{ title: "역삼동", point: { x: "127.03", y: "37.5" } }]))
      .mockRejectedValueOnce(new Error("network"));
    const body = await (await GET(req("역삼"))).json();
    expect(body.results.map((r: any) => r.name)).toEqual(["역삼동"]);
  });

  it("둘 다 실패 → 502", async () => {
    (fetch as any).mockRejectedValue(new Error("network"));
    const res = await GET(req("역삼"));
    expect(res.status).toBe(502);
  });

  it("VWORLD_KEY 미설정 → 500(설정명 누출 없이 fail-closed)", async () => {
    delete process.env.VWORLD_KEY;
    const res = await GET(req("역삼"));
    expect(res.status).toBe(500);
    const body = await res.json();
    expect(JSON.stringify(body)).not.toContain("VWORLD_KEY");
    expect((fetch as any).mock.calls.length).toBe(0);
  });

  it("상류가 멈추면 TIMEOUT_MS 후 abort → 502(타이머 누수 없음)", async () => {
    vi.useFakeTimers();
    try {
      // 두 질의 모두 영원히 헤더 안 옴 → 타임아웃이 abort → reject → allSettled 전부 실패 → 502
      (fetch as any).mockImplementation(
        (_url: string, init: RequestInit) =>
          new Promise((_resolve, reject) => {
            init.signal?.addEventListener("abort", () => reject(new Error("aborted")));
          }),
      );
      const p = GET(req("역삼"));
      await vi.advanceTimersByTimeAsync(8_000 + 1); // TIMEOUT_MS
      const res = await p;
      expect(res.status).toBe(502);
    } finally {
      vi.useRealTimers();
    }
  });
});
