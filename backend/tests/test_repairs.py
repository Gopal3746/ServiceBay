import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.database import Base, get_db
from app.main import app


@pytest.fixture
def client():
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=test_engine)

    TestSession = sessionmaker(bind=test_engine)

    def override_get_db():
        with TestSession() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


def sample_repair():
    return {
        "dealership_id": "DEALER-001",
        "repair_order_id": "RO-1001",
        "vehicle_vin": "1HGCM82633A004352",
        "symptom": "Engine rattles during startup",
        "diagnosis": "Worn timing chain tensioner",
        "fix": "Replaced timing chain tensioner",
        "outcome": "Noise resolved",
    }


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200


def test_create_repair(client):
    response = client.post("/repairs", json=sample_repair())

    assert response.status_code == 201
    assert response.json()["status"] == "received"
    assert response.json()["dealership_id"] == "DEALER-001"
    assert response.json()["created_at"]
    assert response.json()["id"]


def test_get_repair(client):
    created = client.post("/repairs", json=sample_repair())
    repair_id = created.json()["id"]

    response = client.get(f"/repairs/{repair_id}")

    assert response.status_code == 200
    assert response.json()["id"] == repair_id


def test_duplicate_repair(client):
    payload = sample_repair()

    first = client.post("/repairs", json=payload)
    second = client.post("/repairs", json=payload)

    assert first.status_code == 201
    assert second.status_code == 409


def test_same_order_different_dealership(client):
    first = sample_repair()
    second = sample_repair()
    second["dealership_id"] = "DEALER-002"

    assert client.post("/repairs", json=first).status_code == 201
    assert client.post("/repairs", json=second).status_code == 201


def test_invalid_vin(client):
    payload = sample_repair()
    payload["vehicle_vin"] = "INVALID"

    response = client.post("/repairs", json=payload)
    assert response.status_code == 422


def test_missing_dealership(client):
    payload = sample_repair()
    del payload["dealership_id"]

    response = client.post("/repairs", json=payload)
    assert response.status_code == 422


def test_empty_symptom(client):
    payload = sample_repair()
    payload["symptom"] = "   "

    response = client.post("/repairs", json=payload)
    assert response.status_code == 422


def test_get_nonexistent_repair(client):
    response = client.get("/repairs/missing-id")
    assert response.status_code == 404


def test_repair_persists_between_requests(client):
    created = client.post("/repairs", json=sample_repair())

    repair_id = created.json()["id"]

    first_read = client.get(f"/repairs/{repair_id}")
    second_read = client.get(f"/repairs/{repair_id}")

    assert first_read.status_code == 200
    assert second_read.status_code == 200
    assert first_read.json() == second_read.json()


def test_duplicate_does_not_delete_original(client):
    payload = sample_repair()

    original = client.post("/repairs", json=payload)
    duplicate = client.post("/repairs", json=payload)

    assert original.status_code == 201
    assert duplicate.status_code == 409

    repair_id = original.json()["id"]
    stored = client.get(f"/repairs/{repair_id}")

    assert stored.status_code == 200
    assert stored.json()["repair_order_id"] == "RO-1001"


class FakeStorage:
    def __init__(self):
        self.objects = {}

    def put_object(
        self, bucket_name, object_name, data, length, content_type
    ):
        self.objects[object_name] = data.read(length)

    def remove_object(self, bucket_name, object_name):
        self.objects.pop(object_name, None)


def setup_storage():
    from app.storage.client import get_storage

    storage = FakeStorage()
    app.dependency_overrides[get_storage] = lambda: storage
    return storage


def create_sample_repair(client):
    response = client.post("/repairs", json=sample_repair())
    assert response.status_code == 201
    return response.json()["id"]


def test_audio_upload(client):
    import hashlib

    storage = setup_storage()
    repair_id = create_sample_repair(client)
    content = b"sample audio"

    response = client.post(
        f"/repairs/{repair_id}/audio",
        files={"file": ("recording.wav", content, "audio/wav")},
    )

    assert response.status_code == 201
    assert response.json()["status"] == "stored"
    assert response.json()["file_size"] == len(content)
    assert response.json()["sha256"] == hashlib.sha256(content).hexdigest()
    assert len(storage.objects) == 1


def test_audio_missing_repair(client):
    setup_storage()

    response = client.post(
        "/repairs/missing/audio",
        files={"file": ("recording.wav", b"audio", "audio/wav")},
    )

    assert response.status_code == 404


def test_audio_invalid_format(client):
    setup_storage()
    repair_id = create_sample_repair(client)

    response = client.post(
        f"/repairs/{repair_id}/audio",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )

    assert response.status_code == 415


def test_audio_empty_file(client):
    setup_storage()
    repair_id = create_sample_repair(client)

    response = client.post(
        f"/repairs/{repair_id}/audio",
        files={"file": ("empty.wav", b"", "audio/wav")},
    )

    assert response.status_code == 400


def test_audio_too_large(client):
    storage = setup_storage()
    repair_id = create_sample_repair(client)

    response = client.post(
        f"/repairs/{repair_id}/audio",
        files={
            "file": (
                "large.wav",
                b"x" * (10 * 1024 * 1024 + 1),
                "audio/wav",
            )
        },
    )

    assert response.status_code == 413
    assert len(storage.objects) == 0


def test_multiple_audio_uploads(client):
    storage = setup_storage()
    repair_id = create_sample_repair(client)

    for content in [b"first recording", b"second recording"]:
        response = client.post(
            f"/repairs/{repair_id}/audio",
            files={"file": ("recording.wav", content, "audio/wav")},
        )
        assert response.status_code == 201

    assert len(storage.objects) == 2


def create_audio_record(client):
    setup_storage()
    repair_id = create_sample_repair(client)

    response = client.post(
        f"/repairs/{repair_id}/audio",
        files={
            "file": (
                "sample.wav",
                b"test audio",
                "audio/wav",
            )
        },
    )

    assert response.status_code == 201
    return response.json()["id"]


def test_transcription_initial_status(client):
    audio_id = create_audio_record(client)

    response = client.get(
        f"/audio/{audio_id}/transcription"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "not_started"
    assert response.json()["transcript"] is None


def test_queue_transcription(client, monkeypatch):
    from app.routes import transcription

    queued_ids = []

    monkeypatch.setattr(
        transcription.transcribe_audio,
        "delay",
        lambda audio_id: queued_ids.append(audio_id),
    )

    audio_id = create_audio_record(client)

    response = client.post(
        f"/audio/{audio_id}/transcribe"
    )

    assert response.status_code == 202
    assert response.json()["status"] == "queued"
    assert queued_ids == [audio_id]

    status = client.get(
        f"/audio/{audio_id}/transcription"
    )

    assert status.json()["status"] == "queued"


def test_duplicate_transcription_request(client, monkeypatch):
    from app.routes import transcription

    monkeypatch.setattr(
        transcription.transcribe_audio,
        "delay",
        lambda audio_id: None,
    )

    audio_id = create_audio_record(client)

    first = client.post(
        f"/audio/{audio_id}/transcribe"
    )

    second = client.post(
        f"/audio/{audio_id}/transcribe"
    )

    assert first.status_code == 202
    assert second.status_code == 409


def test_missing_audio_transcription(client):
    response = client.post(
        "/audio/nonexistent/transcribe"
    )

    assert response.status_code == 404


def test_queue_failure_sets_failed_status(client, monkeypatch):
    from app.routes import transcription

    def failed_dispatch(audio_id):
        raise ConnectionError("Redis unavailable")

    monkeypatch.setattr(
        transcription.transcribe_audio,
        "delay",
        failed_dispatch,
    )

    audio_id = create_audio_record(client)

    response = client.post(
        f"/audio/{audio_id}/transcribe"
    )

    assert response.status_code == 503

    status = client.get(
        f"/audio/{audio_id}/transcription"
    )

    assert status.json()["status"] == "failed"


def create_completed_audio(client, transcript):
    from app.db.database import get_db
    from app.db.models import RepairAudio

    audio_id = create_audio_record(client)

    # Use the database dependency override from our test fixture.
    session_generator = app.dependency_overrides[get_db]()
    db = next(session_generator)

    try:
        audio = db.get(RepairAudio, audio_id)
        audio.transcription_status = "completed"
        audio.transcript = transcript
        db.commit()
    finally:
        session_generator.close()

    return audio_id


def test_extract_complete_repair(client):
    transcript = (
        "The customer reported a rattling noise during startup. "
        "We inspected the vehicle and found a worn tensioner. "
        "We replaced the tensioner. "
        "We confirmed that the noise was resolved."
    )

    audio_id = create_completed_audio(client, transcript)

    response = client.post(f"/audio/{audio_id}/extract")

    assert response.status_code == 201

    body = response.json()

    assert body["review_status"] == "needs_review"
    assert body["data"]["symptom"]["value"] == (
        "a rattling noise during startup"
    )
    assert body["data"]["diagnosis"]["value"] == "a worn tensioner"
    assert body["data"]["fix"]["value"] == "the tensioner"
    assert body["data"]["outcome"]["value"] == (
        "the noise was resolved"
    )


def test_extract_missing_diagnosis(client):
    transcript = (
        "The customer reported engine noise. "
        "We replaced the belt."
    )

    audio_id = create_completed_audio(client, transcript)

    response = client.post(f"/audio/{audio_id}/extract")

    assert response.status_code == 201

    body = response.json()

    assert body["data"]["diagnosis"]["value"] is None
    assert "missing_diagnosis" in body["review_flags"]


def test_extraction_requires_transcription(client):
    audio_id = create_audio_record(client)

    response = client.post(f"/audio/{audio_id}/extract")

    assert response.status_code == 409


def test_extraction_missing_audio(client):
    response = client.post("/audio/missing/extract")

    assert response.status_code == 404


def test_extraction_is_idempotent(client):
    audio_id = create_completed_audio(
        client,
        "The customer reported engine noise.",
    )

    first = client.post(f"/audio/{audio_id}/extract")
    second = client.post(f"/audio/{audio_id}/extract")

    assert first.status_code == 201
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]


def test_get_saved_extraction(client):
    audio_id = create_completed_audio(
        client,
        "We replaced the battery.",
    )

    created = client.post(f"/audio/{audio_id}/extract")
    saved = client.get(f"/audio/{audio_id}/extraction")

    assert saved.status_code == 200
    assert saved.json() == created.json()


def test_uncertain_language_flag(client):
    audio_id = create_completed_audio(
        client,
        "The customer reported engine noise. "
        "We suspect a loose belt.",
    )

    response = client.post(f"/audio/{audio_id}/extract")

    assert response.status_code == 201
    assert "uncertain_language" in response.json()["review_flags"]
