import json
import logging
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.db import SessionLocal, get_db
from app.models.analysis import AnalysisRecord
from app.schemas.analysis_request import AnalysisRequest
from app.schemas.analysis_result import AnalysisFailure, AnalysisResult
from app.schemas.common import AnalysisStatus
from app.services.pipeline import run_analysis_pipeline, stream_analysis_pipeline

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/analyses", tags=["analyses"])

_UNEXPECTED_ERROR_FAILURE = {
    "stage": "pipeline",
    "code": "UNEXPECTED_ERROR",
    "message": "분석 파이프라인 실행 중 예상치 못한 오류가 발생했습니다.",
    "retryable": True,
}


def _record_to_result(record: AnalysisRecord) -> AnalysisResult:
    if record.result_json:
        return AnalysisResult.model_validate(record.result_json)
    failures = [AnalysisFailure.model_validate(f) for f in (record.error_json or [])]
    return AnalysisResult(
        analysis_id=record.id,
        status=AnalysisStatus(record.status),
        failures=failures,
    )


@router.post("", response_model=AnalysisResult)
async def create_analysis(payload: AnalysisRequest, db: Session = Depends(get_db)) -> AnalysisResult:
    """분석 요청을 저장하고 파이프라인(services/pipeline.py)을 실행한다.

    파이프라인 내부에서 처리되지 못한 예외적인 실패(예상치 못한 예외)만 이 계층에서
    잡아 정직하게 failed 상태로 남긴다. 결과를 지어내지 않는다.
    """
    record = AnalysisRecord(
        status=AnalysisStatus.RUNNING.value,
        problem_text=payload.problem_text,
        solution_text=payload.solution_text,
        provided_answer=payload.provided_answer,
        subject=payload.subject.value,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    try:
        result = await run_analysis_pipeline(payload, analysis_id=record.id)
    except Exception:
        logger.exception("analysis pipeline crashed for %s", record.id)
        record.status = AnalysisStatus.FAILED.value
        record.error_json = [_UNEXPECTED_ERROR_FAILURE]
        db.add(record)
        db.commit()
        db.refresh(record)
        return _record_to_result(record)

    record.status = result.status.value
    record.result_json = result.model_dump(mode="json")
    if result.model_info:
        record.provider = result.model_info.provider
        record.model_id = result.model_info.model_id
        record.prompt_version = result.model_info.prompt_version
    db.add(record)
    db.commit()
    db.refresh(record)
    return _record_to_result(record)


@router.post("/stream")
async def create_analysis_stream(payload: AnalysisRequest) -> StreamingResponse:
    """POST /analyses와 같은 파이프라인을 실행하되, 각 단계가 끝날 때마다 NDJSON
    한 줄씩(문제 구조화 -> 독립 풀이 -> 해설 검토 -> SymPy 검증 -> 판정 종합) 실시간으로
    내려보낸다. 프런트엔드가 실제 진행 상황을 보여주는 데 사용하며, 가짜 진행률이 아니라
    파이프라인이 실제로 그 단계에 도달했을 때만 이벤트가 나간다.

    Depends(get_db) 대신 자체 세션을 연다: StreamingResponse의 본문은 라우트 함수가
    반환한 뒤에 소비되는데, 요청 스코프 의존성은 그 시점에 이미 정리되어 버리기 때문이다.
    """

    async def event_stream() -> AsyncIterator[bytes]:
        db = SessionLocal()
        try:
            record = AnalysisRecord(
                status=AnalysisStatus.RUNNING.value,
                problem_text=payload.problem_text,
                solution_text=payload.solution_text,
                provided_answer=payload.provided_answer,
                subject=payload.subject.value,
            )
            db.add(record)
            db.commit()
            db.refresh(record)
            yield _ndjson_line({"type": "created", "analysis_id": record.id})

            try:
                async for event in stream_analysis_pipeline(payload, analysis_id=record.id):
                    if event["type"] == "result":
                        result = event["result"]
                        record.status = result.status.value
                        record.result_json = result.model_dump(mode="json")
                        if result.model_info:
                            record.provider = result.model_info.provider
                            record.model_id = result.model_info.model_id
                            record.prompt_version = result.model_info.prompt_version
                        db.add(record)
                        db.commit()
                        yield _ndjson_line({"type": "result", "result": result.model_dump(mode="json")})
                    else:
                        yield _ndjson_line(dict(event))
            except Exception:
                logger.exception("streaming analysis pipeline crashed for %s", record.id)
                record.status = AnalysisStatus.FAILED.value
                record.error_json = [_UNEXPECTED_ERROR_FAILURE]
                db.add(record)
                db.commit()
                yield _ndjson_line({"type": "error", "message": _UNEXPECTED_ERROR_FAILURE["message"]})
        finally:
            db.close()

    return StreamingResponse(event_stream(), media_type="application/x-ndjson")


def _ndjson_line(payload: dict) -> bytes:
    return (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")


@router.get("/{analysis_id}", response_model=AnalysisResult)
def get_analysis(analysis_id: str, db: Session = Depends(get_db)) -> AnalysisResult:
    record = db.get(AnalysisRecord, analysis_id)
    if record is None:
        raise HTTPException(status_code=404, detail="분석 결과를 찾을 수 없습니다.")
    return _record_to_result(record)


@router.get("", response_model=list[AnalysisResult])
def list_analyses(db: Session = Depends(get_db)) -> list[AnalysisResult]:
    records = db.query(AnalysisRecord).order_by(AnalysisRecord.created_at.desc()).all()
    return [_record_to_result(r) for r in records]


@router.delete("/{analysis_id}", status_code=204)
def delete_analysis(analysis_id: str, db: Session = Depends(get_db)) -> None:
    record = db.get(AnalysisRecord, analysis_id)
    if record is None:
        raise HTTPException(status_code=404, detail="분석 결과를 찾을 수 없습니다.")
    db.delete(record)
    db.commit()
