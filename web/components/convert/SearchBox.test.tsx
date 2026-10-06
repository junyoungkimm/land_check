import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { SearchBox } from "./SearchBox";

function jsonRes(obj: unknown, status = 200) {
  return new Response(JSON.stringify(obj), { status, headers: { "content-type": "application/json" } });
}

describe("SearchBox", () => {
  beforeEach(() => vi.stubGlobal("fetch", vi.fn()));
  afterEach(() => vi.unstubAllGlobals());

  it("2자 이상 입력 → 디바운스 후 결과 드롭다운, 클릭 시 onSelect", async () => {
    (fetch as any).mockResolvedValue(
      jsonRes({ results: [{ name: "역삼동", lat: 37.5, lon: 127.03, kind: "district" }] }),
    );
    const onSelect = vi.fn();
    render(<SearchBox onSelect={onSelect} />);

    await userEvent.type(screen.getByRole("searchbox"), "역삼");
    const option = await screen.findByText("역삼동");
    await userEvent.click(option);

    expect(onSelect).toHaveBeenCalledWith({ name: "역삼동", lat: 37.5, lon: 127.03, kind: "district" });
    const url = String((fetch as any).mock.calls.at(-1)[0]);
    expect(url).toContain("/api/geocode?q=");
  });

  it("1자에서는 호출하지 않음", async () => {
    render(<SearchBox onSelect={vi.fn()} />);
    await userEvent.type(screen.getByRole("searchbox"), "역");
    await new Promise((r) => setTimeout(r, 400));
    expect((fetch as any).mock.calls.length).toBe(0);
  });

  it("빈 결과 → '검색 결과 없음'", async () => {
    (fetch as any).mockResolvedValue(jsonRes({ results: [] }));
    render(<SearchBox onSelect={vi.fn()} />);
    await userEvent.type(screen.getByRole("searchbox"), "없는동네");
    expect(await screen.findByText(/검색 결과 없음/)).toBeInTheDocument();
  });

  it("프록시 실패(500) → '검색 실패'", async () => {
    (fetch as any).mockResolvedValue(jsonRes({ detail: "x" }, 500));
    render(<SearchBox onSelect={vi.fn()} />);
    await userEvent.type(screen.getByRole("searchbox"), "역삼");
    expect(await screen.findByText(/검색 실패/)).toBeInTheDocument();
  });

  it("결과 선택 후 재검색·재오픈 안 함(드롭다운 닫힌 채 유지)", async () => {
    (fetch as any).mockResolvedValue(
      jsonRes({ results: [{ name: "역삼동", lat: 37.5, lon: 127.03, kind: "district" }] }),
    );
    render(<SearchBox onSelect={vi.fn()} />);
    await userEvent.type(screen.getByRole("searchbox"), "역삼");
    await userEvent.click(await screen.findByText("역삼동"));
    const callsAfterSelect = (fetch as any).mock.calls.length;
    // 디바운스(300ms)를 지나도 재검색이 발생하지 않고 드롭다운이 다시 열리지 않아야 함
    await new Promise((r) => setTimeout(r, 450));
    expect((fetch as any).mock.calls.length).toBe(callsAfterSelect);
    expect(screen.queryByRole("list")).toBeNull(); // 드롭다운 <ul> 없음
  });

  it("Esc 키로 드롭다운 닫힘", async () => {
    (fetch as any).mockResolvedValue(
      jsonRes({ results: [{ name: "역삼동", lat: 37.5, lon: 127.03, kind: "district" }] }),
    );
    render(<SearchBox onSelect={vi.fn()} />);
    const box = screen.getByRole("searchbox");
    await userEvent.type(box, "역삼");
    await screen.findByText("역삼동"); // 드롭다운 열림
    await userEvent.type(box, "{Escape}");
    expect(screen.queryByRole("list")).toBeNull(); // 닫힘
  });

  it("바깥 클릭으로 드롭다운 닫힘", async () => {
    (fetch as any).mockResolvedValue(
      jsonRes({ results: [{ name: "역삼동", lat: 37.5, lon: 127.03, kind: "district" }] }),
    );
    render(
      <div>
        <SearchBox onSelect={vi.fn()} />
        <button data-testid="outside">바깥</button>
      </div>,
    );
    await userEvent.type(screen.getByRole("searchbox"), "역삼");
    await screen.findByText("역삼동"); // 드롭다운 열림
    await userEvent.click(screen.getByTestId("outside"));
    expect(screen.queryByRole("list")).toBeNull(); // 닫힘
  });

  it("바깥 클릭이 결과 선택을 막지 않음(컨테이너 내부 클릭)", async () => {
    (fetch as any).mockResolvedValue(
      jsonRes({ results: [{ name: "역삼동", lat: 37.5, lon: 127.03, kind: "district" }] }),
    );
    const onSelect = vi.fn();
    render(<SearchBox onSelect={onSelect} />);
    await userEvent.type(screen.getByRole("searchbox"), "역삼");
    await userEvent.click(await screen.findByText("역삼동"));
    expect(onSelect).toHaveBeenCalledTimes(1); // 바깥클릭 리스너가 내부 클릭을 삼키지 않음
  });
});
