import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as apiClient from "../api/client";
import { HomePage } from "../pages/HomePage";
import type { AnalysisResult, PipelineEvent } from "../types/analysis";

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return { ...actual, streamAnalysis: vi.fn() };
});

function renderHomePage() {
  return render(
    <MemoryRouter>
      <HomePage />
    </MemoryRouter>,
  );
}

const FAKE_RESULT: AnalysisResult = {
  analysis_id: "test-id",
  status: "completed",
  condition_usage: [],
  verification_results: [],
  failures: [],
};

describe("HomePage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("검수 시작 시 필수값이 비어 있으면 검증 오류를 보여준다", async () => {
    const user = userEvent.setup();
    renderHomePage();

    await user.click(screen.getByRole("button", { name: "검수 시작" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("문제 원문을 입력하세요.");
    expect(apiClient.streamAnalysis).not.toHaveBeenCalled();
  });

  it("예시 문항 불러오기를 누르면 입력값이 채워진다", async () => {
    const user = userEvent.setup();
    renderHomePage();

    await user.click(screen.getByRole("button", { name: "예시 문항 불러오기" }));

    expect(screen.getByLabelText("제공된 정답")).toHaveValue("0");
  });

  it("해설을 비워도 제출할 수 있다 (해설은 선택 입력)", async () => {
    vi.mocked(apiClient.streamAnalysis).mockResolvedValue(FAKE_RESULT);

    const user = userEvent.setup();
    renderHomePage();

    await user.type(screen.getByLabelText(/문제 원문/), "문제");
    await user.type(screen.getByLabelText("제공된 정답"), "5");
    await user.click(screen.getByRole("button", { name: "검수 시작" }));

    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(apiClient.streamAnalysis).toHaveBeenCalledWith(
      expect.objectContaining({ solution_text: undefined }),
      expect.any(Function),
      expect.anything(),
    );
  });

  it("진행 상황 모달이 실제 이벤트에 따라 단계 상태를 보여준다", async () => {
    vi.mocked(apiClient.streamAnalysis).mockImplementation(
      (_payload, onEvent: (event: PipelineEvent) => void) => {
        onEvent({ type: "stage_start", stage: "problem_ir", label: "문제 구조화" });
        return new Promise<AnalysisResult>(() => {});
      },
    );

    const user = userEvent.setup();
    renderHomePage();

    await user.click(screen.getByRole("button", { name: "예시 문항 불러오기" }));
    await user.click(screen.getByRole("button", { name: "검수 시작" }));

    expect(await screen.findByRole("dialog", { name: "검수 진행 상황" })).toBeInTheDocument();
    expect(screen.getByLabelText("진행 중")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "검수 중..." })).toBeDisabled();
  });

  it("모달을 닫으면 진행 중인 요청을 중단한다", async () => {
    let abortSignal: AbortSignal | undefined;
    vi.mocked(apiClient.streamAnalysis).mockImplementation((_payload, _onEvent, signal) => {
      abortSignal = signal;
      return new Promise<AnalysisResult>(() => {});
    });

    const user = userEvent.setup();
    renderHomePage();

    await user.click(screen.getByRole("button", { name: "예시 문항 불러오기" }));
    await user.click(screen.getByRole("button", { name: "검수 시작" }));
    await screen.findByRole("dialog", { name: "검수 진행 상황" });

    await user.click(screen.getByRole("button", { name: "닫기" }));

    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(abortSignal?.aborted).toBe(true);
  });
});
