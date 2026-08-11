import type {
  AnalysisRequest,
  AnalysisResult,
  ApiErrorBody,
  PipelineEvent,
} from "../types/analysis";

const API_BASE_URL: string = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  code: string;
  retryable: boolean;

  constructor(code: string, message: string, retryable: boolean) {
    super(message);
    this.code = code;
    this.retryable = retryable;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });

  if (!response.ok) {
    let body: ApiErrorBody | null = null;
    try {
      body = (await response.json()) as ApiErrorBody;
    } catch {
      // 응답 본문이 JSON이 아닐 수 있다.
    }
    if (body?.error) {
      throw new ApiError(body.error.code, body.error.message, body.error.retryable);
    }
    throw new ApiError("HTTP_ERROR", `요청이 실패했습니다 (${response.status})`, false);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export function getHealth(): Promise<{ status: string }> {
  return request("/api/v1/health");
}

export function createAnalysis(payload: AnalysisRequest): Promise<AnalysisResult> {
  return request("/api/v1/analyses", { method: "POST", body: JSON.stringify(payload) });
}

export function getAnalysis(analysisId: string): Promise<AnalysisResult> {
  return request(`/api/v1/analyses/${analysisId}`);
}

export function listAnalyses(): Promise<AnalysisResult[]> {
  return request("/api/v1/analyses");
}

export function deleteAnalysis(analysisId: string): Promise<void> {
  return request(`/api/v1/analyses/${analysisId}`, { method: "DELETE" });
}

/**
 * 분석 파이프라인을 실행하면서 각 단계가 실제로 끝날 때마다 NDJSON 이벤트를 받는다.
 * 서버가 실제로 그 단계에 도달했을 때만 이벤트를 보내므로, 가짜 진행률이 아니라
 * 실제 진행 상황이다. `onEvent`는 매 줄마다 호출되고, 최종 `result` 이벤트가 오면
 * 그 값으로 resolve한다.
 */
export async function streamAnalysis(
  payload: AnalysisRequest,
  onEvent: (event: PipelineEvent) => void,
  signal?: AbortSignal,
): Promise<AnalysisResult> {
  const response = await fetch(`${API_BASE_URL}/api/v1/analyses/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  });

  if (!response.ok || !response.body) {
    let body: ApiErrorBody | null = null;
    try {
      body = (await response.json()) as ApiErrorBody;
    } catch {
      // 응답 본문이 JSON이 아닐 수 있다.
    }
    if (body?.error) {
      throw new ApiError(body.error.code, body.error.message, body.error.retryable);
    }
    throw new ApiError("HTTP_ERROR", `요청이 실패했습니다 (${response.status})`, false);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let result: AnalysisResult | null = null;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let newlineIndex: number;
    while ((newlineIndex = buffer.indexOf("\n")) !== -1) {
      const line = buffer.slice(0, newlineIndex).trim();
      buffer = buffer.slice(newlineIndex + 1);
      if (!line) continue;

      const event = JSON.parse(line) as PipelineEvent;
      onEvent(event);
      if (event.type === "result") {
        result = event.result;
      } else if (event.type === "error") {
        throw new ApiError("PIPELINE_ERROR", event.message, false);
      }
    }
  }

  if (result === null) {
    throw new ApiError("STREAM_ENDED_WITHOUT_RESULT", "분석 결과를 받지 못했습니다.", true);
  }
  return result;
}
