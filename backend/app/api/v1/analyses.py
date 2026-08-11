import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.analysis import AnalysisRecord
from app.schemas.analysis_request import AnalysisRequest
from app.schemas.analysis_result import AnalysisFailure, AnalysisResult
from app.schemas.common import AnalysisStatus
from app.services.pipeline import run_analysis_pipeline

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/analyses", tags=["analyses"])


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
        record.error_json = [
            {
                "stage": "pipeline",
                "code": "UNEXPECTED_ERROR",
                "message": "분석 파이프라인 실행 중 예상치 못한 오류가 발생했습니다.",
                "retryable": True,
            }
        ]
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
