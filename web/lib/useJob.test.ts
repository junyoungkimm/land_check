import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { renderHook, act } from "@testing-library/react";
import { useJob } from "./useJob";

// 주의: 이 테스트는 vi.useFakeTimers()로 폴링 클록을 결정론적으로 구동한다.
// @testing-library의 waitFor는 가짜 타이머(React 19 + RTL 16)와 함께 쓰면
// 내부 act 비동기 래퍼가 가짜 setTimeout에 막혀 교착(deadlock)한다 —
// 콜백이 즉시 통과해도 resolve가 전달되지 않는다. advanceTimersByTimeAsync가
// 이미 마이크로태스크까지 flush하므로, 그 직후 상태는 동기적으로 종단값이다.
// 따라서 waitFor 대신 직접 단언한다(의도 동일, 교착 없음).

function jsonRes(obj: unknown, status = 200) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: { "content-type": "application/json" },
  });
}

describe("useJob 폴링 훅", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.stubGlobal("fetch", vi.fn());
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("제출→running→done 전이", async () => {
    (fetch as any)
      .mockResolvedValueOnce(jsonRes({ job_id: "j1", status: "queued" }, 202)) // POST
      .mockResolvedValueOnce(jsonRes({ job_id: "j1", status: "running" })) // poll 1
      .mockResolvedValueOnce(jsonRes({ job_id: "j1", status: "done" })); // poll 2

    const { result } = renderHook(() => useJob(1000));
    await act(async () => {
      await result.current.start([1, 2, 3, 4], { formats: ["obj"] });
    });
    expect(result.current.state.phase).toBe("polling");
    expect(result.current.state.jobId).toBe("j1");

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000); // poll 1 → running
    });
    expect(result.current.state.status).toBe("running");

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000); // poll 2 → done
    });
    expect(result.current.state.phase).toBe("done");
  });

  it("done 응답의 empty 플래그를 상태에 반영(빈 영역 가드 근거)", async () => {
    (fetch as any)
      .mockResolvedValueOnce(jsonRes({ job_id: "je", status: "queued" }, 202)) // POST
      .mockResolvedValueOnce(jsonRes({ job_id: "je", status: "done", empty: true })); // poll

    const { result } = renderHook(() => useJob(1000));
    await act(async () => {
      await result.current.start([1, 2, 3, 4], { formats: ["obj"] });
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000); // poll → done(empty)
    });
    expect(result.current.state.phase).toBe("done");
    expect(result.current.state.empty).toBe(true);
  });

  it("done 응답의 sparse 플래그를 상태에 반영(과소 선택 안내 근거)", async () => {
    (fetch as any)
      .mockResolvedValueOnce(jsonRes({ job_id: "js", status: "queued" }, 202)) // POST
      .mockResolvedValueOnce(jsonRes({ job_id: "js", status: "done", empty: false, sparse: true })); // poll

    const { result } = renderHook(() => useJob(1000));
    await act(async () => {
      await result.current.start([1, 2, 3, 4], { formats: ["obj"] });
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000); // poll → done(sparse)
    });
    expect(result.current.state.phase).toBe("done");
    expect(result.current.state.sparse).toBe(true);
  });

  it("failed 상태를 에러로 표면화", async () => {
    (fetch as any)
      .mockResolvedValueOnce(jsonRes({ job_id: "j2", status: "queued" }, 202))
      .mockResolvedValueOnce(jsonRes({ job_id: "j2", status: "failed", error: "DEM 밖" }));

    const { result } = renderHook(() => useJob(1000));
    await act(async () => {
      await result.current.start([1, 2, 3, 4], { formats: ["obj"] });
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000);
    });
    expect(result.current.state.phase).toBe("error");
    expect(result.current.state.error).toContain("DEM 밖");
  });

  it("제출 400은 즉시 error", async () => {
    (fetch as any).mockResolvedValueOnce(jsonRes({ detail: "bbox too large" }, 400));
    const { result } = renderHook(() => useJob(1000));
    await act(async () => {
      await result.current.start([0, 0, 99, 99], { formats: ["obj"] });
    });
    expect(result.current.state.phase).toBe("error");
    expect(result.current.state.error).toContain("bbox too large");
  });

  it("reset으로 idle 복귀", async () => {
    (fetch as any).mockResolvedValueOnce(jsonRes({ detail: "x" }, 400));
    const { result } = renderHook(() => useJob(1000));
    await act(async () => {
      await result.current.start([0, 0, 1, 1], { formats: ["obj"] });
    });
    act(() => result.current.reset());
    expect(result.current.state.phase).toBe("idle");
  });

  it("언마운트 시 폴링 중단 — 떠난 뒤 fetch 스팸·setState 누수 없음", async () => {
    (fetch as any)
      .mockResolvedValueOnce(jsonRes({ job_id: "u1", status: "queued" }, 202)) // POST
      .mockResolvedValue(jsonRes({ job_id: "u1", status: "running" })); // 폴링은 계속 running(비종단)

    const { result, unmount } = renderHook(() => useJob(1000));
    await act(async () => {
      await result.current.start([1, 2, 3, 4], { formats: ["obj"] });
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000); // poll 1 → running(타이머 재arming)
    });
    const callsBefore = (fetch as any).mock.calls.length;

    unmount(); // cleanup: stopped=true + clear()
    await vi.advanceTimersByTimeAsync(5000); // 5 인터벌 더 — 아무 fetch도 안 나가야 함

    expect((fetch as any).mock.calls.length).toBe(callsBefore);
  });

  it("in-flight POST 중 reset → idle 고정(스턱 polling 아님)", async () => {
    let resolvePost!: (r: Response) => void;
    (fetch as any).mockReturnValueOnce(
      new Promise<Response>((r) => {
        resolvePost = r;
      }),
    );

    const { result } = renderHook(() => useJob(1000));
    let startPromise: Promise<void>;
    act(() => {
      startPromise = result.current.start([1, 2, 3, 4], { formats: ["obj"] });
    });
    // POST 응답 전에 reset
    act(() => result.current.reset());
    // 이제 늦게 POST가 성공 응답 → start가 재개하지만 stopped 가드로 상태 복원 안 함
    await act(async () => {
      resolvePost(jsonRes({ job_id: "late", status: "queued" }, 202));
      await startPromise;
    });
    expect(result.current.state.phase).toBe("idle");
  });
});
