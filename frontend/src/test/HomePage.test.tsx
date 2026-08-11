import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as apiClient from "../api/client";
import { HomePage } from "../pages/HomePage";
import type { AnalysisResult } from "../types/analysis";

vi.mock("../api/client", () => ({
  createAnalysis: vi.fn(),
}));

function renderHomePage() {
  const queryClient = new QueryClient();
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("HomePage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("검수 시작 시 필수값이 비어 있으면 검증 오류를 보여준다", async () => {
    const user = userEvent.setup();
    renderHomePage();

    await user.click(screen.getByRole("button", { name: "검수 시작" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("문제 원문을 입력하세요.");
    expect(apiClient.createAnalysis).not.toHaveBeenCalled();
  });

  it("예시 문항 불러오기를 누르면 입력값이 채워진다", async () => {
    const user = userEvent.setup();
    renderHomePage();

    await user.click(screen.getByRole("button", { name: "예시 문항 불러오기" }));

    expect(screen.getByLabelText("제공된 정답")).toHaveValue("0");
  });

  it("제출 중에는 버튼이 로딩 상태를 보여준다", async () => {
    let resolvePromise: (value: AnalysisResult) => void = () => {};
    vi.mocked(apiClient.createAnalysis).mockReturnValue(
      new Promise<AnalysisResult>((resolve) => {
        resolvePromise = resolve;
      }),
    );

    const user = userEvent.setup();
    renderHomePage();

    await user.click(screen.getByRole("button", { name: "예시 문항 불러오기" }));
    await user.click(screen.getByRole("button", { name: "검수 시작" }));

    expect(await screen.findByRole("button", { name: "검수 중..." })).toBeDisabled();

    resolvePromise({
      analysis_id: "test-id",
      status: "failed",
      condition_usage: [],
      verification_results: [],
      failures: [],
    });
  });
});
