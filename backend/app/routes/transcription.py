from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import RepairAudio
from app.tasks.transcription import transcribe_audio


router = APIRouter(prefix="/audio", tags=["transcription"])


@router.post("/{audio_id}/transcribe", status_code=202)
def start_transcription(
    audio_id: str,
    db: Session = Depends(get_db),
):
    result = db.execute(
        update(RepairAudio)
        .where(
            RepairAudio.id == audio_id,
            RepairAudio.transcription_status.in_(
                ["not_started", "failed"]
            ),
        )
        .values(
            transcription_status="queued",
            transcription_error=None,
        )
    )

    if result.rowcount == 0:
        audio = db.get(RepairAudio, audio_id)

        if audio is None:
            raise HTTPException(404, "Audio not found")

        raise HTTPException(
            409,
            "Transcription already requested or completed",
        )

    db.commit()

    try:
        transcribe_audio.delay(audio_id)

    except Exception:
        audio = db.get(RepairAudio, audio_id)

        if audio and audio.transcription_status == "queued":
            audio.transcription_status = "failed"
            audio.transcription_error = "Task dispatch failed"
            db.commit()

        raise HTTPException(
            503,
            "Transcription queue unavailable",
        )

    return {
        "audio_id": audio_id,
        "status": "queued",
    }


@router.get("/{audio_id}/transcription")
def get_transcription(
    audio_id: str,
    db: Session = Depends(get_db),
):
    audio = db.get(RepairAudio, audio_id)

    if audio is None:
        raise HTTPException(404, "Audio not found")

    return {
        "audio_id": audio.id,
        "status": audio.transcription_status,
        "transcript": audio.transcript,
        "error": audio.transcription_error,
    }
