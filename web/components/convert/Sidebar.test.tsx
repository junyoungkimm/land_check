import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Sidebar, type SidebarValue } from "./Sidebar";
import type { Bbox } from "@/lib/bbox";

const gyerim: Bbox = [126.912, 35.158, 126.922, 35.168];
const tooBig: Bbox = [126.9, 35.1, 127.3, 35.5]; // 0.4° > 0.2° 가드

function value(partial: Partial<SidebarValue> = {}): SidebarValue {
  return { formats: ["obj"], flatSlabs: false, flatten: false, grid: 200, ...partial };
}

describe("변환 사이드바", () => {
  it("영역 미선택 시 안내문·CTA 비활성", () => {
    render(
      <Sidebar bbox={null} value={value()} onChange={() => {}} onConvert={() => {}} onClear={() => {}} />,
    );
    expect(screen.getByText(/기본 영역이 제안됩니다/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /변환하기/ })).toBeDisabled();
  });

  it("정상 bbox면 면적·좌표 표시 + CTA 활성", () => {
    render(
      <Sidebar bbox={gyerim} value={value()} onChange={() => {}} onConvert={() => {}} onClear={() => {}} />,
    );
    expect(screen.getByText(/㎢/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /변환하기/ })).toBeEnabled();
  });

  it("범위 초과 bbox면 경고 + CTA 비활성(서버 400 전에 차단)", () => {
    render(
      <Sidebar bbox={tooBig} value={value()} onChange={() => {}} onConvert={() => {}} onClear={() => {}} />,
    );
    expect(screen.getByText(/범위를 초과/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /변환하기/ })).toBeDisabled();
  });

  it("포맷 0개면 CTA 비활성", () => {
    render(
      <Sidebar
        bbox={gyerim}
        value={value({ formats: [] })}
        onChange={() => {}}
        onConvert={() => {}}
        onClear={() => {}}
      />,
    );
    expect(screen.getByRole("button", { name: /변환하기/ })).toBeDisabled();
  });

  it("포맷 칩 클릭 시 onChange로 토글된 집합 전달", async () => {
    const onChange = vi.fn();
    render(
      <Sidebar
        bbox={gyerim}
        value={value({ formats: ["obj"] })}
        onChange={onChange}
        onConvert={() => {}}
        onClear={() => {}}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "FBX" }));
    expect(onChange).toHaveBeenCalledWith(expect.objectContaining({ formats: ["obj", "fbx"] }));
  });

  it("CTA 클릭 시 onConvert 호출", async () => {
    const onConvert = vi.fn();
    render(
      <Sidebar bbox={gyerim} value={value()} onChange={() => {}} onConvert={onConvert} onClear={() => {}} />,
    );
    await userEvent.click(screen.getByRole("button", { name: /변환하기/ }));
    expect(onConvert).toHaveBeenCalledOnce();
  });
});

describe("Sidebar 영역 지우기", () => {
  it("bbox 있으면 '영역 지우기' 버튼 노출·클릭 시 onClear", async () => {
    const onClear = vi.fn();
    render(
      <Sidebar bbox={gyerim} value={value()} onChange={vi.fn()} onConvert={vi.fn()} onClear={onClear} />,
    );
    await userEvent.click(screen.getByRole("button", { name: /영역 지우기/ }));
    expect(onClear).toHaveBeenCalledTimes(1);
  });

  it("bbox 없으면 '영역 지우기' 버튼 없음", () => {
    render(
      <Sidebar bbox={null} value={value()} onChange={vi.fn()} onConvert={vi.fn()} onClear={vi.fn()} />,
    );
    expect(screen.queryByRole("button", { name: /영역 지우기/ })).toBeNull();
  });
});
