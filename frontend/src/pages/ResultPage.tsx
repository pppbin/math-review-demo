import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { getAnalysis } from "../api/client";
import { EvidenceBadge } from "../components/EvidenceBadge";
import { VerdictBadge } from "../components/VerdictBadge";

export function ResultPage() {
  const { analysisId } = useParams<{ analysisId: string }>();
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["analysis", analysisId],
    queryFn: () => getAnalysis(analysisId!),
    enabled: Boolean(analysisId),
  });

  return (
    <div className="mx-auto max-w-3xl px-4 py-10">
      <Link to="/" className="text-sm text-indigo-600 hover:underline dark:text-indigo-400">
        ← 새 분석
      </Link>

      {isLoading && <p className="mt-6 text-gray-600 dark:text-gray-400">불러오는 중...</p>}
      {isError && (
        <p role="alert" className="mt-6 text-red-600 dark:text-red-400">
          {(error as Error).message}
        </p>
      )}

      {data && (
        <div className="mt-6 space-y-6">
          <div className="flex items-center gap-3">
            <VerdictBadge verdict={data.verdict} />
            <span className="text-sm text-gray-500 dark:text-gray-400">
              분석 상태: {data.status}
            </span>
          </div>

          {data.summary && (
            <p className="text-gray-800 dark:text-gray-200">{data.summary}</p>
          )}

          {data.answer_comparison && (
            <section>
              <h2 className="text-lg font-medium text-gray-900 dark:text-gray-50">
                정답 비교
              </h2>
              <dl className="mt-2 grid grid-cols-2 gap-2 text-sm">
                <dt className="text-gray-500 dark:text-gray-400">제공된 정답</dt>
                <dd className="text-gray-900 dark:text-gray-100">
                  {data.answer_comparison.provided}
                </dd>
                <dt className="text-gray-500 dark:text-gray-400">독립 정답</dt>
                <dd className="text-gray-900 dark:text-gray-100">
                  {data.answer_comparison.independent ?? "-"}
                </dd>
              </dl>
              <div className="mt-2">
                <EvidenceBadge type={data.answer_comparison.evidence_type} />
              </div>
            </section>
          )}

          {data.failures.length > 0 && (
            <section>
              <h2 className="text-lg font-medium text-gray-900 dark:text-gray-50">
                실패 및 한계
              </h2>
              <ul className="mt-2 space-y-2">
                {data.failures.map((failure, i) => (
                  <li
                    key={i}
                    className="rounded border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-900 dark:border-amber-700 dark:bg-amber-950 dark:text-amber-200"
                  >
                    <span className="font-mono text-xs">
                      [{failure.stage}/{failure.code}]
                    </span>{" "}
                    {failure.message}
                  </li>
                ))}
              </ul>
            </section>
          )}

          <p className="text-xs text-gray-400 dark:text-gray-500">
            모델 결과는 최종 수학 검수를 대체하지 않습니다.
          </p>
        </div>
      )}
    </div>
  );
}
