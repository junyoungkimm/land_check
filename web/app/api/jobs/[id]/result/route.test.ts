import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { GET } from "./route";

const ctx = (id: string) => ({ params: Promise.resolve({ id }) });

describe("GET /api/jobs/[id]/result zip 프록시", () => {
  beforeEach(() => {
    process.env.S1_BASE_URL = "http://backend:8000";
    vi.stubGlobal("fetch", vi.fn());
  });
  afterEach(() => vi.unstubAllGlobals());

  it("zip 바이트와 다운로드 헤더 전파", async () => {
    const bytes = new Uint8Array([0x50, 0x4b, 0x03, 0x04]); // PK..
    (fetch as any).mockResolvedValue(
      new Response(bytes, {
        status: 200,
        headers: { "content-type": "application/zip" },
      }),
    );
    const res = await GET(new Request("http://localhost/api/jobs/abc/result"), ctx("abc"));
    expect(res.status).toBe(200);
    expect(res.headers.get("content-type")).toBe("application/zip");
    expect(res.headers.get("content-disposition")).toContain("terrain.zip");
    const buf = new Uint8Array(await res.arrayBuffer());
    expect(buf[0]).toBe(0x50);
  });

  it("아직 done 아니면 409 전파", async () => {
    (fetch as any).mockResolvedValue(
      new Response(JSON.stringify({ detail: "running" }), {
        status: 409,
        headers: { "content-type": "application/json" },
      }),
    );
    const res = await GET(new Request("http://localhost/api/jobs/x/result"), ctx("x"));
    expect(res.status).toBe(409);
  });

  it("존재하지 않는 잡은 404 전파(done과 구분되는 계약 케이스)", async () => {
    (fetch as any).mockResolvedValue(
      new Response(JSON.stringify({ detail: "job not found" }), {
        status: 404,
        headers: { "content-type": "application/json" },
      }),
    );
    const res = await GET(new Request("http://localhost/api/jobs/nope/result"), ctx("nope"));
    expect(res.status).toBe(404);
    expect((await res.json()).detail).toContain("job not found");
  });
});
