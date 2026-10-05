import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { GET } from "./route";

const ctx = (id: string) => ({ params: Promise.resolve({ id }) });

describe("GET /api/jobs/[id] 상태 프록시", () => {
  beforeEach(() => {
    process.env.S1_BASE_URL = "http://backend:8000";
    vi.stubGlobal("fetch", vi.fn());
  });
  afterEach(() => vi.unstubAllGlobals());

  it("상태를 그대로 전파하고 올바른 URL 호출", async () => {
    (fetch as any).mockResolvedValue(
      new Response(JSON.stringify({ job_id: "abc", status: "running" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      }),
    );
    const res = await GET(new Request("http://localhost/api/jobs/abc"), ctx("abc"));
    expect(res.status).toBe(200);
    expect((await res.json()).status).toBe("running");
    expect((fetch as any).mock.calls[0][0]).toBe("http://backend:8000/jobs/abc");
  });

  it("404를 전파", async () => {
    (fetch as any).mockResolvedValue(
      new Response(JSON.stringify({ detail: "job not found" }), {
        status: 404,
        headers: { "content-type": "application/json" },
      }),
    );
    const res = await GET(new Request("http://localhost/api/jobs/x"), ctx("x"));
    expect(res.status).toBe(404);
  });

  it("백엔드 네트워크 실패는 502", async () => {
    (fetch as any).mockRejectedValue(new Error("down"));
    const res = await GET(new Request("http://localhost/api/jobs/x"), ctx("x"));
    expect(res.status).toBe(502);
  });
});
