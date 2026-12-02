from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import RepairAudio, RepairExtraction
from app.services.extraction import extract_repair_data


router = APIRouter(prefix="/audio", tags=["extraction"])


def format_extraction(extraction):
    return {
        "id": extraction.id,
        "audio_id": extraction.audio_id,
        "data": extraction.data,
        "review_flags": extraction.review_flags,
        "review_status": extraction.review_status,
    }


@router.post("/{audio_id}/extract", status_code=201)
def create_extraction(
    audio_id: str,
    response: Response,
    db: Session = Depends(get_db),
):
    audio = db.get(RepairAudio, audio_id)

    if audio is None:
        raise HTTPException(404, "Audio not found")

    existing = db.scalar(
        select(RepairExtraction).where(
            RepairExtraction.audio_id == audio_id
        )
    )

    if existing is not None:
        response.status_code = 200
        return format_extraction(existing)

    if audio.transcription_status != "completed" or not audio.transcript:
        raise HTTPException(
            409,
            "Audio transcription must be completed first",
        )

    result = extract_repair_data(audio.transcript)

    extraction = RepairExtraction(
        audio_id=audio.id,
        data=result["data"],
        review_flags=result["review_flags"],
        review_status=result["review_status"],
    )

    db.add(extraction)

    try:
        db.commit()
        db.refresh(extraction)
    except IntegrityError:
        db.rollback()

        # Another request may have created the extraction.
        existing = db.scalar(
            select(RepairExtraction).where(
                RepairExtraction.audio_id == audio_id
            )
        )

        if existing is None:
            raise

        response.status_code = 200
        return format_extraction(existing)

    return format_extraction(extraction)


@router.get("/{audio_id}/extraction")
def get_extraction(
    audio_id: str,
    db: Session = Depends(get_db),
):
    extraction = db.scalar(
        select(RepairExtraction).where(
            RepairExtraction.audio_id == audio_id
        )
    )

    if extraction is None:
        raise HTTPException(404, "Extraction not found")

    return format_extraction(extraction)
