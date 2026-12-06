from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Repair, RepairAudio


router = APIRouter(prefix="/monitoring", tags=["monitoring"])

AUDIO_STATUSES = (
    "not_started",
    "queued",
    "processing",
    "completed",
    "failed",
)


def utc_string(value):
    if value is None:
        return None

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc).isoformat()


@router.get("/overview")
def monitoring_overview(db: Session = Depends(get_db)):
    total_repairs = db.scalar(
        select(func.count()).select_from(Repair)
    )

    total_audio = db.scalar(
        select(func.count()).select_from(RepairAudio)
    )

    total_dealerships = db.scalar(
        select(func.count(func.distinct(Repair.dealership_id)))
    )

    status_rows = db.execute(
        select(
            RepairAudio.transcription_status,
            func.count(RepairAudio.id),
        ).group_by(RepairAudio.transcription_status)
    ).all()

    statuses = {status: 0 for status in AUDIO_STATUSES}

    for status, count in status_rows:
        statuses[status] = count

    incomplete_repairs = db.scalar(
        select(func.count())
        .select_from(Repair)
        .where(
            (Repair.diagnosis.is_(None))
            | (Repair.fix.is_(None))
            | (Repair.outcome.is_(None))
        )
    )

    latest_repair = db.scalar(
        select(func.max(Repair.created_at))
    )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_repairs": total_repairs,
        "total_dealerships": total_dealerships,
        "total_audio": total_audio,
        "transcription_status": statuses,
        "incomplete_repairs": incomplete_repairs,
        "latest_repair_at": utc_string(latest_repair),
    }


@router.get("/dealerships")
def monitoring_dealerships(db: Session = Depends(get_db)):
    rows = db.execute(
        select(
            Repair.dealership_id,
            func.count(Repair.id),
            func.max(Repair.created_at),
        )
        .group_by(Repair.dealership_id)
        .order_by(Repair.dealership_id)
    ).all()

    return [
        {
            "dealership_id": dealership_id,
            "repair_count": count,
            "latest_repair_at": utc_string(latest),
        }
        for dealership_id, count, latest in rows
    ]


@router.get("/failures")
def monitoring_failures(
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(
            RepairAudio.id,
            RepairAudio.repair_id,
            Repair.dealership_id,
            RepairAudio.transcription_error,
            RepairAudio.created_at,
        )
        .join(Repair, Repair.id == RepairAudio.repair_id)
        .where(RepairAudio.transcription_status == "failed")
        .order_by(
            RepairAudio.created_at.desc(),
            RepairAudio.id.desc(),
        )
        .limit(limit)
    ).all()

    return [
        {
            "audio_id": audio_id,
            "repair_id": repair_id,
            "dealership_id": dealership_id,
            "error": error,
            "uploaded_at": utc_string(created_at),
        }
        for audio_id, repair_id, dealership_id, error, created_at
        in rows
    ]
