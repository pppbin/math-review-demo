import type { StepStatus } from "../types/analysis";

const LABEL: Record<StepStatus, string> = {
  valid: "타당",
  invalid: "오류",
  insufficient_justification: "근거 부족",
  uncertain: "불확실",
};

const ICON: Record<StepStatus, string> = {
  valid: "✓",
  invalid: "✕",
  insufficient_justification: "△",
  uncertain: "?",
};

const CLASS: Record<StepStatus, string> = {
  valid: "bg-emerald-100 text-emerald-800 dark:bg-emerald-900 dark:text-emerald-100",
  invalid: "bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-100",
  insufficient_justification: "bg-amber-100 text-amber-800 dark:bg-amber-900 dark:text-amber-100",
  uncertain: "bg-gray-200 text-gray-700 dark:bg-gray-700 dark:text-gray-200",
};

export function StepStatusBadge({ status }: { status: StepStatus }) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ${CLASS[status]}`}
    >
      <span aria-hidden="true">{ICON[status]}</span>
      {LABEL[status]}
    </span>
  );
}
