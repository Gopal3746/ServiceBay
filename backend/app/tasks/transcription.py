import os
import tempfile
from functools import lru_cache
from pathlib import Path

from faster_whisper import WhisperModel

from app.db.database import SessionLocal
from app.db.models import RepairAudio
from app.storage.client import get_bucket_name, get_storage
from app.worker import celery_app


@lru_cache(maxsize=1)
def get_model():
    return WhisperModel(
        os.getenv("WHISPER_MODEL", "tiny.en"),
        device="cpu",
        compute_type="int8",
    )


def transcribe_recording(object_key: str) -> str:
    storage = get_storage()
    response = storage.get_object(
        get_bucket_name(),
        object_key,
    )

    try:
        suffix = Path(object_key).suffix

        with tempfile.NamedTemporaryFile(suffix=suffix) as temp:
            for chunk in response.stream(1024 * 1024):
                temp.write(chunk)

            temp.flush()

            segments, _ = get_model().transcribe(
                temp.name,
                beam_size=1,
            )

            return " ".join(
                segment.text.strip()
                for segment in segments
            ).strip()

    finally:
        response.close()
        response.release_conn()


@celery_app.task(name="servicebay.transcribe_audio")
def transcribe_audio(audio_id: str):
    with SessionLocal() as db:
        audio = db.get(RepairAudio, audio_id)

        if audio is None:
            return

        if audio.transcription_status != "queued":
            return

        audio.transcription_status = "processing"
        object_key = audio.object_key
        db.commit()

    try:
        transcript = transcribe_recording(object_key)

        if not transcript:
            raise ValueError("No speech detected")

        with SessionLocal() as db:
            audio = db.get(RepairAudio, audio_id)

            if audio is None:
                return

            audio.transcript = transcript
            audio.transcription_status = "completed"
            audio.transcription_error = None
            db.commit()

    except Exception as exc:
        with SessionLocal() as db:
            audio = db.get(RepairAudio, audio_id)

            if audio is not None:
                audio.transcription_status = "failed"
                audio.transcription_error = (
                    f"{type(exc).__name__}: transcription failed"
                )
                db.commit()

        raise
