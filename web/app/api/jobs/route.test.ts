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

  it("잘못된 JSON 바디는 프록시 자체가 400(업스트림 호출 없음)", async () => {
    const bad = new Request("http://localhost/api/jobs", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: "{not json",
    });
    const res = await POST(bad);
    expect(res.status).toBe(400);
    expect((await res.json()).detail).toBe("invalid JSON body");
    expect((fetch as any).mock.calls.length).toBe(0); // 파싱 실패 → 백엔드 안 침
  });

  it("업스트림 content-type을 그대로 전파(비-json 포함)", async () => {
    (fetch as any).mockResolvedValue(
      new Response("plain error text", {
        status: 500,
        headers: { "content-type": "text/plain; charset=utf-8" },
      }),
    );
    const res = await POST(makeReq({ bbox: [1, 2, 3, 4], options: { formats: ["obj"] } }));
    expect(res.status).toBe(500);
    expect(res.headers.get("content-type")).toBe("text/plain; charset=utf-8");
    expect(await res.text()).toBe("plain error text");
  });

  it("S1_BASE_URL 미설정이면 502(설정명·스택 누출 없이 fail-closed)", async () => {
    delete process.env.S1_BASE_URL;
    const res = await POST(makeReq({ bbox: [1, 2, 3, 4], options: { formats: ["obj"] } }));
    expect(res.status).toBe(502);
    const body = await res.json();
    expect(body.detail).toBe("backend unreachable"); // 일반 메시지만
    expect(JSON.stringify(body)).not.toContain("S1_BASE_URL");
  });
});
