import type { EvidenceType } from "../types/analysis";

const EVIDENCE_LABEL: Record<EvidenceType, string> = {
  SYMPY_VERIFIED: "SymPy 검증됨",
  SYMPY_REFUTED: "SymPy 반증됨",
  LLM_JUDGMENT: "LLM 판단",
  HEURISTIC: "휴리스틱",
  UNVERIFIED: "미검증",
};

const EVIDENCE_CLASS: Record<EvidenceType, string> = {
  SYMPY_VERIFIED: "border-emerald-500 text-emerald-700 dark:text-emerald-300",
  SYMPY_REFUTED: "border-red-500 text-red-700 dark:text-red-300",
  LLM_JUDGMENT: "border-sky-500 text-sky-700 dark:text-sky-300",
  HEURISTIC: "border-purple-500 text-purple-700 dark:text-purple-300",
  UNVERIFIED: "border-gray-400 text-gray-600 dark:text-gray-300",
};

export function EvidenceBadge({ type }: { type: EvidenceType }) {
  return (
    <span
      className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-medium ${EVIDENCE_CLASS[type]}`}
    >
      {EVIDENCE_LABEL[type]}
    </span>
  );
}
