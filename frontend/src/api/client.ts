import type { AnalysisRequest, AnalysisResult, ApiErrorBody } from "../types/analysis";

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
