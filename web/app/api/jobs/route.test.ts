import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { POST } from "./route";

function makeReq(body: unknown) {
  return new Request("http://localhost/api/jobs", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
}

describe("POST /api/jobs 프록시", () => {
  beforeEach(() => {
    process.env.S1_BASE_URL = "http://backend:8000";
    vi.stubGlobal("fetch", vi.fn());
  });
  afterEach(() => vi.unstubAllGlobals());

  it("S1 /jobs 로 bbox·options 중계하고 job_id 전파", async () => {
    (fetch as any).mockResolvedValue(
      new Response(JSON.stringify({ job_id: "abc", status: "queued" }), {
        status: 202,
        headers: { "content-type": "application/json" },
      }),
    );
    const res = await POST(makeReq({ bbox: [1, 2, 3, 4], options: { formats: ["obj"] } }));
    expect(res.status).toBe(202);
    expect(await res.json()).toEqual({ job_id: "abc", status: "queued" });

    const [url, init] = (fetch as any).mock.calls[0];
    expect(url).toBe("http://backend:8000/jobs");
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body)).toEqual({ bbox: [1, 2, 3, 4], options: { formats: ["obj"] } });
  });

  it("S1 400(검증 실패)을 그대로 전파", async () => {
    (fetch as any).mockResolvedValue(
      new Response(JSON.stringify({ detail: "bbox too large" }), {
        status: 400,
        headers: { "content-type": "application/json" },
      }),
    );
    const res = await POST(makeReq({ bbox: [0, 0, 99, 99], options: { formats: ["obj"] } }));
    expect(res.status).toBe(400);
    expect((await res.json()).detail).toContain("bbox too large");
  });

  it("백엔드 네트워크 실패는 502로 매핑", async () => {
    (fetch as any).mockRejectedValue(new Error("ECONNREFUSED"));
    const res = await POST(makeReq({ bbox: [1, 2, 3, 4], options: { formats: ["obj"] } }));
    expect(res.status).toBe(502);
  });
});
