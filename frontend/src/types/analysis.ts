// backend/app/schemas 아래 Pydantic 모델을 그대로 미러링한다 (section 6).
// 백엔드 스키마가 바뀌면 이 파일도 함께 갱신해야 한다.

export const SUBJECTS = [
  "수학Ⅰ",
  "수학Ⅱ",
  "확률과 통계",
  "미적분",
  "기하",
  "기타",
] as const;
export type Subject = (typeof SUBJECTS)[number];

export type EvidenceType =
  | "SYMPY_VERIFIED"
  | "SYMPY_REFUTED"
  | "LLM_JUDGMENT"
  | "HEURISTIC"
  | "UNVERIFIED";

export type Verdict = "PASS" | "REVIEW_REQUIRED" | "LIKELY_ERROR" | "INCONCLUSIVE";

export type SolutionStatus = "solved" | "uncertain" | "unsolved";

export type StepStatus = "valid" | "invalid" | "insufficient_justification" | "uncertain";

export type AnalysisStatus = "pending" | "running" | "completed" | "failed";

export interface AnalysisRequest {
  problem_text: string;
  solution_text?: string;
  provided_answer: string;
  subject: Subject;
  metadata?: Record<string, string>;
}

export interface MathObject {
  id: string;
  type: string;
  domain?: string | null;
  description?: string | null;
}

export interface Variable {
  symbol: string;
  type: string;
  scope: string;
  assumptions: string[];
}

export interface Constraint {
  id: string;
  natural_language: string;
  formal: string;
  kind: string;
  source_span?: string | null;
}

export interface Query {
  natural_language: string;
  formal: string;
  answer_type: string;
}

export interface ProblemIR {
  objects: MathObject[];
  variables: Variable[];
  constraints: Constraint[];
  query: Query;
  ambiguities: string[];
  parse_warnings: string[];
}

export interface SolutionStep {
  index: number;
  statement: string;
  expressions: string[];
  depends_on_constraints: string[];
}

export interface IndependentSolution {
  status: SolutionStatus;
  strategy?: string | null;
  steps: SolutionStep[];
  final_answer?: string | null;
  answer_normalized?: string | null;
  self_check?: string | null;
  uncertainties: string[];
}

export interface SympyCheckCandidate {
  kind: string;
  lhs?: string | null;
  rhs?: string | null;
  assumptions: string[];
}

export interface ReviewStep {
  index: number;
  original_text: string;
  normalized_claim: string;
  status: StepStatus;
  reason: string;
  depends_on: string[];
  evidence_type: EvidenceType;
  sympy_check_candidate?: SympyCheckCandidate | null;
}

export interface SolutionReview {
  steps: ReviewStep[];
  first_suspected_error_step?: number | null;
  missing_justifications: string[];
  unused_condition_candidates: string[];
  overall_notes: string[];
}

export interface AnswerComparison {
  provided: string;
  independent?: string | null;
  matched?: boolean | null;
  method?: string | null;
  evidence_type: EvidenceType;
}

export interface ConditionUsage {
  constraint_id: string;
  used_in_independent_solution?: boolean | null;
  used_in_solution_review?: boolean | null;
  evidence_type: EvidenceType;
}

export interface VerificationResult {
  id: string;
  description: string;
  kind: string;
  outcome: "verified" | "refuted" | "unsupported" | "parse_failed";
  detail?: string | null;
  evidence_type: EvidenceType;
}

export interface AnalysisFailure {
  stage: string;
  code: string;
  message: string;
  retryable: boolean;
}

export interface ModelInfo {
  provider: string;
  model_id: string;
  prompt_version?: string | null;
}

export interface AnalysisResult {
  analysis_id: string;
  status: AnalysisStatus;
  verdict?: Verdict | null;
  summary?: string | null;
  confidence?: number | null;
  problem_ir?: ProblemIR | null;
  independent_solution?: IndependentSolution | null;
  answer_comparison?: AnswerComparison | null;
  solution_review?: SolutionReview | null;
  condition_usage: ConditionUsage[];
  verification_results: VerificationResult[];
  failures: AnalysisFailure[];
  model_info?: ModelInfo | null;
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    retryable: boolean;
    details?: unknown;
  };
}

// backend/app/services/pipeline.py의 StageName/STAGE_LABELS와 대응한다.
export type StageName =
  | "problem_ir"
  | "independent_solution"
  | "solution_review"
  | "sympy_verification"
  | "verdict";

export const STAGE_ORDER: StageName[] = [
  "problem_ir",
  "independent_solution",
  "solution_review",
  "sympy_verification",
  "verdict",
];

export const STAGE_LABELS: Record<StageName, string> = {
  problem_ir: "문제 구조화",
  independent_solution: "독립 풀이",
  solution_review: "해설 검토",
  sympy_verification: "SymPy 검증",
  verdict: "판정 종합",
};

export type PipelineEvent =
  | { type: "created"; analysis_id: string }
  | { type: "stage_start"; stage: StageName; label: string }
  | { type: "stage_complete"; stage: StageName; label: string; detail?: string }
  | { type: "stage_failed"; stage: StageName; label: string; message: string }
  | { type: "stage_skipped"; stage: StageName; label: string; reason: string }
  | { type: "result"; result: AnalysisResult }
  | { type: "error"; message: string };
