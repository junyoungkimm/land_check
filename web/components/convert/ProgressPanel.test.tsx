import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ProgressPanel } from "./ProgressPanel";
import type { JobState } from "@/lib/useJob";

describe("진행 패널", () => {
  it("polling: 진행 문구 표시, 다운로드 없음", () => {
    const st: JobState = { phase: "polling", jobId: "j1", status: "running" };
    render(<ProgressPanel state={st} onDownload={() => {}} onReset={() => {}} />);
    expect(screen.getByText(/변환 중/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /다운로드/ })).toBeNull();
  });

  it("done: 다운로드 버튼 노출·클릭 시 onDownload", async () => {
    const onDownload = vi.fn();
    const st: JobState = { phase: "done", jobId: "j1", status: "done" };
    render(<ProgressPanel state={st} onDownload={onDownload} onReset={() => {}} />);
    await userEvent.click(screen.getByRole("button", { name: /다운로드/ }));
    expect(onDownload).toHaveBeenCalledOnce();
  });

  it("done + empty: 빈 영역 안내 표시", () => {
    const st: JobState = { phase: "done", jobId: "j1", status: "done", empty: true };
    render(<ProgressPanel state={st} onDownload={() => {}} onReset={() => {}} />);
    expect(screen.getByText(/데이터가 없습니다/)).toBeInTheDocument();
  });

  it("done + 데이터 있음: 빈 영역 안내 없음", () => {
    const st: JobState = { phase: "done", jobId: "j1", status: "done", empty: false };
    render(<ProgressPanel state={st} onDownload={() => {}} onReset={() => {}} />);
    expect(screen.queryByText(/데이터가 없습니다/)).toBeNull();
    expect(screen.getByRole("button", { name: /다운로드/ })).toBeInTheDocument();
  });

  it("done + sparse(비어있지 않음): 과소 안내 표시 + 다운로드 유지(비차단)", () => {
    const st: JobState = { phase: "done", jobId: "j1", status: "done", empty: false, sparse: true };
    render(<ProgressPanel state={st} onDownload={() => {}} onReset={() => {}} />);
    expect(screen.getByText(/더 넓게/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /다운로드/ })).toBeInTheDocument();
  });

  it("done + empty: 과소 안내 없음(empty 안내만, 이중 방지)", () => {
    const st: JobState = { phase: "done", jobId: "j1", status: "done", empty: true, sparse: false };
    render(<ProgressPanel state={st} onDownload={() => {}} onReset={() => {}} />);
    expect(screen.queryByText(/더 넓게/)).toBeNull();
    expect(screen.getByText(/데이터가 없습니다/)).toBeInTheDocument();
  });

  it("error: 에러 메시지 + 재시도 버튼", async () => {
    const onReset = vi.fn();
    const st: JobState = { phase: "error", error: "소스 fetch 실패" };
    render(<ProgressPanel state={st} onDownload={() => {}} onReset={onReset} />);
    expect(screen.getByText(/소스 fetch 실패/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /다시/ }));
    expect(onReset).toHaveBeenCalledOnce();
  });
});
