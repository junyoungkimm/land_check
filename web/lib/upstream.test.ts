import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { upstreamFetch, upstreamUrl, UPSTREAM_TIMEOUT_MS } from "./upstream";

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

  it("헤더 수신 후에는 타임아웃이 바디 스트림을 끊지 않는다(큰 zip 다운로드 보호)", async () => {
    vi.useFakeTimers();
    let captured: AbortSignal | undefined;
    (fetch as any).mockImplementation((_url: string, init: RequestInit) => {
      captured = init.signal ?? undefined;
      return Promise.resolve(new Response("zip-body", { status: 200 })); // 헤더 즉시 도착
    });
    const res = await upstreamFetch("/jobs/x/result");
    expect(res?.status).toBe(200);
    // 타임아웃을 한참 지나도(바디 스트리밍 중) signal은 abort되지 않아야 함.
    await vi.advanceTimersByTimeAsync(60_000);
    expect(captured?.aborted).toBe(false);
    vi.useRealTimers();
  });

  it("연결 단계 타임아웃: 응답 전 상한 초과 시 abort→null", async () => {
    vi.useFakeTimers();
    (fetch as any).mockImplementation(
      (_url: string, init: RequestInit) =>
        new Promise((_resolve, reject) => {
          init.signal?.addEventListener("abort", () => reject(new Error("aborted")));
        }), // 영원히 헤더 안 옴 → 타임아웃이 abort
    );
    const p = upstreamFetch("/jobs");
    await vi.advanceTimersByTimeAsync(UPSTREAM_TIMEOUT_MS + 1);
    expect(await p).toBeNull();
    vi.useRealTimers();
  });
});
