import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { getAnalysis } from "../api/client";
import { Collapsible } from "../components/Collapsible";
import { EvidenceBadge } from "../components/EvidenceBadge";
import { StepStatusBadge } from "../components/StepStatusBadge";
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

          {data.summary && <p className="text-gray-800 dark:text-gray-200">{data.summary}</p>}

          {data.solution_review?.first_suspected_error_step != null && (
            <p className="rounded border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-900 dark:border-amber-700 dark:bg-amber-950 dark:text-amber-200">
              최초 오류 의심 단계: 해설 {data.solution_review.first_suspected_error_step}번째 단계
            </p>
          )}

          {data.answer_comparison && (
            <section>
              <h2 className="text-lg font-medium text-gray-900 dark:text-gray-50">정답 비교</h2>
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

          {data.problem_ir && (
            <Collapsible title="문제 구조화 (IR)" defaultOpen>
              {data.problem_ir.objects.length > 0 && (
                <div>
                  <h3 className="text-sm font-semibold text-gray-700 dark:text-gray-300">대상</h3>
                  <ul className="mt-1 space-y-1 text-sm text-gray-800 dark:text-gray-200">
                    {data.problem_ir.objects.map((obj) => (
                      <li key={obj.id}>
                        <span className="font-mono text-xs text-gray-500 dark:text-gray-400">
                          {obj.id}
                        </span>{" "}
                        ({obj.type}) {obj.description}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {data.problem_ir.variables.length > 0 && (
                <div>
                  <h3 className="text-sm font-semibold text-gray-700 dark:text-gray-300">변수</h3>
                  <ul className="mt-1 space-y-1 text-sm text-gray-800 dark:text-gray-200">
                    {data.problem_ir.variables.map((v) => (
                      <li key={v.symbol}>
                        <span className="font-mono">{v.symbol}</span> ({v.type}, {v.scope})
                        {v.assumptions.length > 0 && ` — ${v.assumptions.join(", ")}`}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div>
                <h3 className="text-sm font-semibold text-gray-700 dark:text-gray-300">조건</h3>
                <ul className="mt-1 space-y-1 text-sm text-gray-800 dark:text-gray-200">
                  {data.problem_ir.constraints.map((c) => (
                    <li key={c.id} className="rounded bg-gray-50 px-2 py-1 dark:bg-gray-800">
                      <span className="font-mono text-xs text-gray-500 dark:text-gray-400">
                        {c.id}
                      </span>{" "}
                      {c.natural_language}
                      <span className="ml-2 font-mono text-xs text-gray-400">{c.formal}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div>
                <h3 className="text-sm font-semibold text-gray-700 dark:text-gray-300">질의</h3>
                <p className="mt-1 text-sm text-gray-800 dark:text-gray-200">
                  {data.problem_ir.query.natural_language}
                  <span className="ml-2 font-mono text-xs text-gray-400">
                    ({data.problem_ir.query.answer_type})
                  </span>
                </p>
              </div>

              {data.problem_ir.ambiguities.length > 0 && (
                <div>
                  <h3 className="text-sm font-semibold text-amber-700 dark:text-amber-400">
                    애매한 부분
                  </h3>
                  <ul className="mt-1 list-inside list-disc text-sm text-amber-800 dark:text-amber-300">
                    {data.problem_ir.ambiguities.map((a, i) => (
                      <li key={i}>{a}</li>
                    ))}
                  </ul>
                </div>
              )}

              {data.problem_ir.parse_warnings.length > 0 && (
                <div>
                  <h3 className="text-sm font-semibold text-gray-500 dark:text-gray-400">
                    파싱 경고
                  </h3>
                  <ul className="mt-1 list-inside list-disc text-sm text-gray-500 dark:text-gray-400">
                    {data.problem_ir.parse_warnings.map((w, i) => (
                      <li key={i}>{w}</li>
                    ))}
                  </ul>
                </div>
              )}
            </Collapsible>
          )}

          {data.independent_solution && (
            <Collapsible title="독립 풀이" defaultOpen>
              <p className="text-sm text-gray-700 dark:text-gray-300">
                <span className="font-semibold">상태:</span> {data.independent_solution.status}
                {data.independent_solution.strategy && (
                  <>
                    {" "}
                    <span className="font-semibold">전략:</span> {data.independent_solution.strategy}
                  </>
                )}
              </p>
              {data.independent_solution.steps.length > 0 && (
                <ol className="list-inside list-decimal space-y-1 text-sm text-gray-800 dark:text-gray-200">
                  {data.independent_solution.steps.map((step) => (
                    <li key={step.index}>
                      {step.statement}
                      {step.expressions.length > 0 && (
                        <span className="ml-1 font-mono text-xs text-gray-500 dark:text-gray-400">
                          [{step.expressions.join("; ")}]
                        </span>
                      )}
                    </li>
                  ))}
                </ol>
              )}
              {data.independent_solution.final_answer && (
                <p className="text-sm text-gray-800 dark:text-gray-200">
                  <span className="font-semibold">최종 답:</span>{" "}
                  {data.independent_solution.final_answer}
                </p>
              )}
              {data.independent_solution.self_check && (
                <p className="text-sm text-gray-600 dark:text-gray-400">
                  <span className="font-semibold">자체 검산:</span>{" "}
                  {data.independent_solution.self_check}
                </p>
              )}
              {data.independent_solution.uncertainties.length > 0 && (
                <ul className="list-inside list-disc text-sm text-amber-700 dark:text-amber-400">
                  {data.independent_solution.uncertainties.map((u, i) => (
                    <li key={i}>{u}</li>
                  ))}
                </ul>
              )}
            </Collapsible>
          )}

          {data.solution_review ? (
            <Collapsible title="해설 단계별 검토" defaultOpen>
              <ul className="space-y-3">
                {data.solution_review.steps.map((step) => (
                  <li
                    key={step.index}
                    className={`rounded border px-3 py-2 ${
                      data.solution_review!.first_suspected_error_step === step.index
                        ? "border-amber-400 bg-amber-50 dark:border-amber-600 dark:bg-amber-950"
                        : "border-gray-200 dark:border-gray-700"
                    }`}
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-gray-500 dark:text-gray-400">
                        {step.index}.
                      </span>
                      <StepStatusBadge status={step.status} />
                      <EvidenceBadge type={step.evidence_type} />
                    </div>
                    <p className="mt-1 text-sm text-gray-800 dark:text-gray-200">
                      {step.normalized_claim}
                    </p>
                    <p className="mt-1 text-sm text-gray-600 dark:text-gray-400">{step.reason}</p>
                  </li>
                ))}
              </ul>

              {data.solution_review.missing_justifications.length > 0 && (
                <div>
                  <h3 className="text-sm font-semibold text-gray-700 dark:text-gray-300">
                    설명이 부족한 부분
                  </h3>
                  <ul className="mt-1 list-inside list-disc text-sm text-gray-700 dark:text-gray-300">
                    {data.solution_review.missing_justifications.map((m, i) => (
                      <li key={i}>{m}</li>
                    ))}
                  </ul>
                </div>
              )}

              {data.solution_review.unused_condition_candidates.length > 0 && (
                <p className="text-sm text-gray-600 dark:text-gray-400">
                  사용되지 않은 것으로 보이는 조건:{" "}
                  {data.solution_review.unused_condition_candidates.join(", ")}
                </p>
              )}
            </Collapsible>
          ) : (
            <p className="text-sm text-gray-500 dark:text-gray-400">
              해설이 제공되지 않아 해설 검토는 건너뛰었습니다.
            </p>
          )}

          {data.condition_usage.length > 0 && (
            <Collapsible title="조건 사용 현황">
              <ul className="space-y-1 text-sm text-gray-800 dark:text-gray-200">
                {data.condition_usage.map((c) => (
                  <li key={c.constraint_id} className="flex items-center gap-2">
                    <span className="font-mono text-xs text-gray-500 dark:text-gray-400">
                      {c.constraint_id}
                    </span>
                    <span>독립 풀이: {c.used_in_independent_solution ? "사용됨" : "사용 안 됨으로 보임"}</span>
                    <span>·</span>
                    <span>해설: {c.used_in_solution_review ? "사용됨" : "사용 안 됨으로 보임"}</span>
                  </li>
                ))}
              </ul>
            </Collapsible>
          )}

          {data.verification_results.length > 0 && (
            <Collapsible title="SymPy 검증 로그">
              <ul className="space-y-2">
                {data.verification_results.map((v) => (
                  <li key={v.id} className="rounded bg-gray-50 px-3 py-2 text-sm dark:bg-gray-800">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs text-gray-500 dark:text-gray-400">
                        {v.kind}
                      </span>
                      <span className="font-medium text-gray-800 dark:text-gray-100">
                        {v.outcome}
                      </span>
                      <EvidenceBadge type={v.evidence_type} />
                    </div>
                    <p className="mt-1 text-gray-700 dark:text-gray-300">{v.description}</p>
                    {v.detail && (
                      <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">{v.detail}</p>
                    )}
                  </li>
                ))}
              </ul>
            </Collapsible>
          )}

          {data.failures.length > 0 && (
            <section>
              <h2 className="text-lg font-medium text-gray-900 dark:text-gray-50">실패 및 한계</h2>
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

          {data.model_info && (
            <Collapsible title="모델 및 분석 메타데이터">
              <dl className="grid grid-cols-2 gap-2 text-sm">
                <dt className="text-gray-500 dark:text-gray-400">provider</dt>
                <dd className="text-gray-900 dark:text-gray-100">{data.model_info.provider}</dd>
                <dt className="text-gray-500 dark:text-gray-400">model_id</dt>
                <dd className="text-gray-900 dark:text-gray-100">{data.model_info.model_id}</dd>
                <dt className="text-gray-500 dark:text-gray-400">prompt_version</dt>
                <dd className="text-gray-900 dark:text-gray-100">
                  {data.model_info.prompt_version ?? "-"}
                </dd>
                <dt className="text-gray-500 dark:text-gray-400">분석 ID</dt>
                <dd className="font-mono text-xs text-gray-900 dark:text-gray-100">
                  {data.analysis_id}
                </dd>
              </dl>
            </Collapsible>
          )}

          <p className="text-xs text-gray-400 dark:text-gray-500">
            모델 결과는 최종 수학 검수를 대체하지 않습니다.
          </p>
        </div>
      )}
    </div>
  );
}
