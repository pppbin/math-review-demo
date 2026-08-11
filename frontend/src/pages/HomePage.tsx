import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { createAnalysis } from "../api/client";
import { SUBJECTS, type Subject } from "../types/analysis";

const MAX_PROBLEM_TEXT_LENGTH = 8000;
const MAX_SOLUTION_TEXT_LENGTH = 8000;
const MAX_ANSWER_LENGTH = 500;

const SAMPLE = {
  problem_text: "최고차항의 계수가 1인 삼차함수 f(x)가 f(3)=0이고, 3은 방정식 f(x)=0의 가장 큰 실근이다. f(1)의 값을 구하여라.",
  solution_text:
    "f(3)=0이므로 f(x)=(x-3)(x^2+ax+b) 꼴로 쓸 수 있다. 3이 가장 큰 실근이라는 조건에서 이차식 부분은 3보다 작은 실근만 가져야 한다. 편의상 f(x)=(x-3)(x-1)(x-2)로 두면 f(1)=0이다.",
  provided_answer: "0",
} as const;

export function HomePage() {
  const navigate = useNavigate();
  const [problemText, setProblemText] = useState("");
  const [solutionText, setSolutionText] = useState("");
  const [providedAnswer, setProvidedAnswer] = useState("");
  const [subject, setSubject] = useState<Subject>("기타");
  const [validationError, setValidationError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: createAnalysis,
    onSuccess: (result) => {
      navigate(`/analyses/${result.analysis_id}`);
    },
  });

  function loadSample() {
    setProblemText(SAMPLE.problem_text);
    setSolutionText(SAMPLE.solution_text);
    setProvidedAnswer(SAMPLE.provided_answer);
    setValidationError(null);
  }

  function validate(): string | null {
    if (!problemText.trim()) return "문제 원문을 입력하세요.";
    if (problemText.length > MAX_PROBLEM_TEXT_LENGTH)
      return `문제 원문은 ${MAX_PROBLEM_TEXT_LENGTH}자를 넘을 수 없습니다.`;
    if (!solutionText.trim()) return "제공된 해설을 입력하세요.";
    if (solutionText.length > MAX_SOLUTION_TEXT_LENGTH)
      return `해설은 ${MAX_SOLUTION_TEXT_LENGTH}자를 넘을 수 없습니다.`;
    if (!providedAnswer.trim()) return "제공된 정답을 입력하세요.";
    if (providedAnswer.length > MAX_ANSWER_LENGTH)
      return `정답은 ${MAX_ANSWER_LENGTH}자를 넘을 수 없습니다.`;
    return null;
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const error = validate();
    setValidationError(error);
    if (error) return;
    mutation.mutate({
      problem_text: problemText,
      solution_text: solutionText,
      provided_answer: providedAnswer,
      subject,
    });
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-10">
      <h1 className="text-2xl font-semibold text-gray-900 dark:text-gray-50">
        수능 수학 문항·해설 검수 데모
      </h1>
      <p className="mt-2 text-sm text-gray-600 dark:text-gray-400">
        모델 결과는 최종 수학 검수를 대체하지 않습니다. 오류 후보를 근거와 함께 제시하는
        검수 보조 도구입니다.
      </p>

      <form className="mt-8 space-y-6" onSubmit={handleSubmit} noValidate>
        <div>
          <label htmlFor="subject" className="block text-sm font-medium text-gray-700 dark:text-gray-300">
            과목
          </label>
          <select
            id="subject"
            className="mt-1 block w-full rounded border border-gray-300 bg-white px-3 py-2 text-sm dark:border-gray-600 dark:bg-gray-800 dark:text-gray-100"
            value={subject}
            onChange={(e) => setSubject(e.target.value as Subject)}
          >
            {SUBJECTS.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="problem" className="block text-sm font-medium text-gray-700 dark:text-gray-300">
            문제 원문
          </label>
          <textarea
            id="problem"
            rows={6}
            className="mt-1 block w-full rounded border border-gray-300 bg-white px-3 py-2 text-sm dark:border-gray-600 dark:bg-gray-800 dark:text-gray-100"
            value={problemText}
            onChange={(e) => setProblemText(e.target.value)}
            maxLength={MAX_PROBLEM_TEXT_LENGTH}
          />
        </div>

        <div>
          <label htmlFor="solution" className="block text-sm font-medium text-gray-700 dark:text-gray-300">
            제공된 해설
          </label>
          <textarea
            id="solution"
            rows={6}
            className="mt-1 block w-full rounded border border-gray-300 bg-white px-3 py-2 text-sm dark:border-gray-600 dark:bg-gray-800 dark:text-gray-100"
            value={solutionText}
            onChange={(e) => setSolutionText(e.target.value)}
            maxLength={MAX_SOLUTION_TEXT_LENGTH}
          />
        </div>

        <div>
          <label htmlFor="answer" className="block text-sm font-medium text-gray-700 dark:text-gray-300">
            제공된 정답
          </label>
          <input
            id="answer"
            type="text"
            className="mt-1 block w-full rounded border border-gray-300 bg-white px-3 py-2 text-sm dark:border-gray-600 dark:bg-gray-800 dark:text-gray-100"
            value={providedAnswer}
            onChange={(e) => setProvidedAnswer(e.target.value)}
            maxLength={MAX_ANSWER_LENGTH}
          />
        </div>

        {validationError && (
          <p role="alert" className="text-sm text-red-600 dark:text-red-400">
            {validationError}
          </p>
        )}
        {mutation.isError && (
          <p role="alert" className="text-sm text-red-600 dark:text-red-400">
            {(mutation.error as Error).message}
          </p>
        )}

        <div className="flex gap-3">
          <button
            type="button"
            onClick={loadSample}
            className="rounded border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 dark:border-gray-600 dark:text-gray-200 dark:hover:bg-gray-800"
          >
            예시 문항 불러오기
          </button>
          <button
            type="submit"
            disabled={mutation.isPending}
            className="rounded bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500 disabled:opacity-50"
          >
            {mutation.isPending ? "검수 중..." : "검수 시작"}
          </button>
        </div>
      </form>
    </div>
  );
}
