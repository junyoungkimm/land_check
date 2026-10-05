import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { upstreamFetch, upstreamUrl } from "./upstream";

describe("upstream 헬퍼", () => {
  beforeEach(() => {
    process.env.S1_BASE_URL = "http://backend:8000/";
    vi.stubGlobal("fetch", vi.fn());
  });
  afterEach(() => vi.unstubAllGlobals());

  it("upstreamUrl은 trailing slash 제거하고 경로 결합", () => {
    expect(upstreamUrl("/jobs")).toBe("http://backend:8000/jobs");
  });

  it("upstreamUrl은 미설정이면 throw", () => {
    delete process.env.S1_BASE_URL;
    expect(() => upstreamUrl("/jobs")).toThrow();
  });

  it("성공 시 Response 반환 + timeout signal 부착", async () => {
    (fetch as any).mockResolvedValue(new Response("ok", { status: 200 }));
    const res = await upstreamFetch("/jobs");
    expect(res?.status).toBe(200);
    const [url, init] = (fetch as any).mock.calls[0];
    expect(url).toBe("http://backend:8000/jobs");
    expect(init.signal).toBeInstanceOf(AbortSignal);
  });

  it("네트워크 실패는 null(호출측이 502 매핑)", async () => {
    (fetch as any).mockRejectedValue(new Error("down"));
    expect(await upstreamFetch("/jobs")).toBeNull();
  });

  it("미설정 env도 null(throw 삼켜 502로)", async () => {
    delete process.env.S1_BASE_URL;
    expect(await upstreamFetch("/jobs")).toBeNull();
  });
});
