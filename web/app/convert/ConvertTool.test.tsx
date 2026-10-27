import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AuthProvider } from "@/lib/auth";
import { ConvertTool } from "./ConvertTool";
import type { Bbox } from "@/lib/bbox";
import type { MapController } from "@/components/convert/MapCanvas";

function jsonRes(obj: unknown, status = 200) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: { "content-type": "application/json" },
  });
}

const gyerim: Bbox = [126.912, 35.158, 126.922, 35.168];

// 가짜 지도: 버튼 클릭으로 bbox를 프로그램 주입(실제 WebGL 지도 대체).
function FakeMap({ onBboxChange }: { onBboxChange: (b: Bbox | null) => void }) {
  return (
    <button data-testid="fake-draw" onClick={() => onBboxChange(gyerim)}>
      draw
    </button>
  );
}

describe("ConvertTool 상태 머신", () => {
  beforeEach(() => vi.stubGlobal("fetch", vi.fn()));
  afterEach(() => vi.unstubAllGlobals());

  it("빈 상태 → 영역 선택 → 변환 → 완료 다운로드", async () => {
    (fetch as unknown as ReturnType<typeof vi.fn>)
      .mockResolvedValueOnce(jsonRes({ job_id: "j1", status: "queued" }, 202)) // POST
      .mockResolvedValueOnce(jsonRes({ job_id: "j1", status: "done" })); // poll 1

    render(
      <AuthProvider>
        <ConvertTool renderMap={(onBbox) => <FakeMap onBboxChange={onBbox} />} pollMs={5} />
      </AuthProvider>,
    );

    // ⓞ 빈 상태
    expect(screen.getByText(/기본 영역이 제안됩니다/)).toBeInTheDocument();

    // ① 영역 선택
    await userEvent.click(screen.getByTestId("fake-draw"));
    const convertBtn = screen.getByRole("button", { name: /변환하기/ });
    expect(convertBtn).toBeEnabled();

    // ② 변환
    await userEvent.click(convertBtn);

    // ③ 완료
    await waitFor(() =>
      expect(screen.getByRole("button", { name: /다운로드/ })).toBeInTheDocument(),
    );
  });

  it("변환 요청에 auto_terrain=true 가 담긴다(지형 자동선택·평평/지형 미노출)", async () => {
    const fetchMock = (fetch as unknown as ReturnType<typeof vi.fn>)
      .mockResolvedValueOnce(jsonRes({ job_id: "j1", status: "queued" }, 202))
      .mockResolvedValueOnce(jsonRes({ job_id: "j1", status: "done" }));

    render(
      <AuthProvider>
        <ConvertTool renderMap={(onBbox) => <FakeMap onBboxChange={onBbox} />} pollMs={5} />
      </AuthProvider>,
    );
    await userEvent.click(screen.getByTestId("fake-draw"));
    await userEvent.click(screen.getByRole("button", { name: /변환하기/ }));

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toContain("/api/jobs");
    const body = JSON.parse(init.body as string);
    expect(body.options.auto_terrain).toBe(true);
    expect(body.options.flat_slabs).toBeUndefined();
    expect(body.options.flatten).toBeUndefined();
  });

  it("검색 결과 선택 → dropPin·suggestArea 호출(순서)", async () => {
    (fetch as unknown as ReturnType<typeof vi.fn>).mockResolvedValue(
      jsonRes({ results: [{ name: "역삼동", lat: 37.5, lon: 127.03, kind: "district" }] }),
    );
    const calls: string[] = [];
    const controller: MapController = {
      dropPin: () => calls.push("dropPin"),
      suggestArea: () => calls.push("suggestArea"), // 내부에서 fitBounds로 프레이밍
      clearSelection: () => calls.push("clear"),
    };
    render(
      <AuthProvider>
        <ConvertTool
          renderMap={(onBbox, onReady) => {
            onReady?.(controller);
            return <FakeMap onBboxChange={onBbox} />;
          }}
          pollMs={5}
        />
      </AuthProvider>,
    );
    await userEvent.type(screen.getByRole("searchbox"), "역삼");
    await userEvent.click(await screen.findByText("역삼동"));
    expect(calls).toEqual(["dropPin", "suggestArea"]);
  });

  it("헤더에 홈(/) 복귀 링크가 있다", () => {
    render(
      <AuthProvider>
        <ConvertTool renderMap={(onBbox) => <FakeMap onBboxChange={onBbox} />} pollMs={5} />
      </AuthProvider>,
    );
    expect(screen.getByRole("link", { name: "dothe 홈" })).toHaveAttribute("href", "/");
  });

  it("빈 상태 안내 힌트는 영역이 없을 때만 표시", async () => {
    render(
      <AuthProvider>
        <ConvertTool renderMap={(onBbox) => <FakeMap onBboxChange={onBbox} />} pollMs={5} />
      </AuthProvider>,
    );
    expect(screen.getByText(/두 지점을 클릭해 영역을 지정/)).toBeInTheDocument();
    await userEvent.click(screen.getByTestId("fake-draw")); // bbox 세팅 → 힌트 사라짐
    expect(screen.queryByText(/두 지점을 클릭해 영역을 지정/)).toBeNull();
  });

  it("영역 지우기 → clearSelection 호출", async () => {
    const calls: string[] = [];
    const controller: MapController = {
      dropPin: () => {},
      suggestArea: () => {},
      clearSelection: () => calls.push("clear"),
    };
    render(
      <AuthProvider>
        <ConvertTool
          renderMap={(onBbox, onReady) => {
            onReady?.(controller);
            return <FakeMap onBboxChange={onBbox} />;
          }}
          pollMs={5}
        />
      </AuthProvider>,
    );
    await userEvent.click(screen.getByTestId("fake-draw")); // bbox 세팅 → 지우기 버튼 노출
    await userEvent.click(screen.getByRole("button", { name: /영역 지우기/ }));
    expect(calls).toEqual(["clear"]);
  });
});
