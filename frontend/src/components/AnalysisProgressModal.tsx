import { STAGE_LABELS, STAGE_ORDER, type StageName } from "../types/analysis";

export type StageStatus = "pending" | "running" | "done" | "failed" | "skipped";

export interface StageState {
  status: StageStatus;
  detail?: string;
}

export type StageStates = Record<StageName, StageState>;

export function createInitialStageStates(): StageStates {
  return Object.fromEntries(STAGE_ORDER.map((stage) => [stage, { status: "pending" }])) as StageStates;
}

const ICON_CLASS = "flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold";

function StageIcon({ status }: { status: StageStatus }) {
  switch (status) {
    case "done":
      return (
        <span className={`${ICON_CLASS} bg-emerald-100 text-emerald-700 dark:bg-emerald-900 dark:text-emerald-200`}>
          ✓
        </span>
      );
    case "failed":
      return (
        <span className={`${ICON_CLASS} bg-red-100 text-red-700 dark:bg-red-900 dark:text-red-200`}>✕</span>
      );
    case "skipped":
      return (
        <span className={`${ICON_CLASS} bg-gray-100 text-gray-500 dark:bg-gray-700 dark:text-gray-400`}>–</span>
      );
    case "running":
      return (
        <span
          className={`${ICON_CLASS} border-2 border-indigo-500 border-t-transparent animate-spin`}
          aria-label="진행 중"
        />
      );
    default:
      return (
        <span
          className={`${ICON_CLASS} border-2 border-gray-300 dark:border-gray-600`}
          aria-hidden="true"
        />
      );
  }
}

export function AnalysisProgressModal({
  stages,
  errorMessage,
  onClose,
}: {
  stages: StageStates;
  errorMessage?: string | null;
  onClose: () => void;
}) {
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="검수 진행 상황"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4"
    >
      <div className="w-full max-w-md rounded-lg bg-white p-6 shadow-xl dark:bg-gray-900">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-gray-900 dark:text-gray-50">검수 진행 중</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="닫기"
            className="rounded p-1 text-gray-400 hover:bg-gray-100 hover:text-gray-600 dark:hover:bg-gray-800"
          >
            ✕
          </button>
        </div>

        <ul className="mt-5 space-y-4">
          {STAGE_ORDER.map((stage) => {
            const state = stages[stage];
            return (
              <li key={stage} className="flex items-start gap-3">
                <StageIcon status={state.status} />
                <div className="min-w-0">
                  <p className="text-sm font-medium text-gray-900 dark:text-gray-100">
                    {STAGE_LABELS[stage]}
                  </p>
                  {state.detail && (
                    <p className="mt-0.5 truncate text-xs text-gray-500 dark:text-gray-400">
                      {state.detail}
                    </p>
                  )}
                </div>
              </li>
            );
          })}
        </ul>

        {errorMessage && (
          <p
            role="alert"
            className="mt-5 rounded border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-700 dark:bg-red-950 dark:text-red-300"
          >
            {errorMessage}
          </p>
        )}
      </div>
    </div>
  );
}
