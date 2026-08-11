import type { Verdict } from "../types/analysis";

const VERDICT_LABEL: Record<Verdict, string> = {
  PASS: "통과",
  REVIEW_REQUIRED: "검토 필요",
  LIKELY_ERROR: "오류 의심",
  INCONCLUSIVE: "판정 불가",
};

const VERDICT_CLASS: Record<Verdict, string> = {
  PASS: "bg-emerald-100 text-emerald-800 dark:bg-emerald-900 dark:text-emerald-100",
  REVIEW_REQUIRED: "bg-amber-100 text-amber-800 dark:bg-amber-900 dark:text-amber-100",
  LIKELY_ERROR: "bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-100",
  INCONCLUSIVE: "bg-gray-200 text-gray-800 dark:bg-gray-700 dark:text-gray-100",
};

export function VerdictBadge({ verdict }: { verdict: Verdict | null | undefined }) {
  if (!verdict) {
    return (
      <span className="inline-flex items-center rounded-full bg-gray-200 px-3 py-1 text-sm font-medium text-gray-800 dark:bg-gray-700 dark:text-gray-100">
        판정 불가
      </span>
    );
  }
  return (
    <span
      className={`inline-flex items-center rounded-full px-3 py-1 text-sm font-medium ${VERDICT_CLASS[verdict]}`}
    >
      {VERDICT_LABEL[verdict]}
    </span>
  );
}
