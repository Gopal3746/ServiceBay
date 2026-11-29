import hashlib
import io
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Repair, RepairAudio
from app.storage.client import get_bucket_name, get_storage


router = APIRouter(tags=["audio"])

MAX_AUDIO_SIZE = 10 * 1024 * 1024

ALLOWED_TYPES = {
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
}


@router.post("/repairs/{repair_id}/audio", status_code=201)
def upload_audio(
    repair_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    storage=Depends(get_storage),
):
    repair = db.get(Repair, repair_id)

    if repair is None:
        raise HTTPException(404, "Repair not found")

    filename = Path(file.filename or "").name
    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_TYPES:
        raise HTTPException(415, "Unsupported audio format")

    content = file.file.read(MAX_AUDIO_SIZE + 1)

    if not content:
        raise HTTPException(400, "Audio file is empty")

    if len(content) > MAX_AUDIO_SIZE:
        raise HTTPException(413, "Audio file exceeds 10 MB")

    checksum = hashlib.sha256(content).hexdigest()
    audio_id = str(uuid4())

    object_key = (
        f"{repair.dealership_id}/{repair.id}/"
        f"{audio_id}{extension}"
    )

    bucket = get_bucket_name()

    try:
        storage.put_object(
            bucket_name=bucket,
            object_name=object_key,
            data=io.BytesIO(content),
            length=len(content),
            content_type=ALLOWED_TYPES[extension],
        )
    except Exception:
        raise HTTPException(503, "Object storage unavailable")

    audio = RepairAudio(
        id=audio_id,
        repair_id=repair.id,
        object_key=object_key,
        filename=filename[:255],
        content_type=ALLOWED_TYPES[extension],
        file_size=len(content),
        sha256=checksum,
    )

    try:
        db.add(audio)
        db.commit()
        db.refresh(audio)
    except Exception:
        db.rollback()

        try:
            storage.remove_object(bucket, object_key)
        except Exception:
            pass

        raise HTTPException(500, "Could not save audio metadata")

    return {
        "id": audio.id,
        "repair_id": audio.repair_id,
        "filename": audio.filename,
        "content_type": audio.content_type,
        "file_size": audio.file_size,
        "sha256": audio.sha256,
        "object_key": audio.object_key,
        "status": "stored",
    }
