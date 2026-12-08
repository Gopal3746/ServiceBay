# ServiceBay

A data infrastructure prototype for ingesting automotive repair recordings and dealership records, processing audio asynchronously, and converting unstructured repair information into searchable data.

Built as an independent engineering project exploring the challenges of integrating inconsistent dealership systems, processing technician recordings, and monitoring data pipelines.

## Overview

ServiceBay simulates how repair information flows from multiple dealerships into a centralized data platform.

The system supports:

- Repair ingestion through REST APIs with Pydantic validation
- Normalization of three fictional dealership management system (DMS) formats
- PostgreSQL persistence with duplicate protection
- Audio uploads to S3-compatible object storage
- Asynchronous audio transcription using Celery, Redis, and faster-whisper
- Structured extraction of symptoms, diagnoses, fixes, and outcomes
- Operational monitoring through a minimal React dashboard

The project uses synthetic dealership data and locally generated audio recordings.

## Architecture

```text
Dealership Records                  Technician Audio
        |                                  |
        v                                  v
  DMS Normalization                   FastAPI Upload
        |                                  |
        v                                  v
  Pydantic Validation               Object Storage
        |                              (SILO / S3)
        v                                  |
    PostgreSQL                         Redis Queue
        ^                                  |
        |                                  v
        |                             Celery Worker
        |                                  |
        |                                  v
        |                             faster-whisper
        |                                  |
        +------------ Transcript ----------+
        |
        v
 Structured Repair Extraction
        |
        v
   Monitoring API
        |
        v
  React Dashboard
```

## Tech Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI, Pydantic |
| Database | PostgreSQL, SQLAlchemy, Alembic |
| Object storage | SILO (S3-compatible), MinIO Python SDK |
| Background processing | Celery, Redis |
| Speech recognition | faster-whisper |
| Structured extraction | Python, regex-based extraction |
| Frontend | React, TypeScript, Vite |
| Testing | Pytest, HTTPX |
| Infrastructure | Docker Compose |

## Key Features

### 1. Multi-Dealership Ingestion

Three simulated DMS integrations use different field names and data formats. Each incoming record is normalized into a common repair schema.

The ingestion API handles duplicate deliveries and conflicting records using database-enforced uniqueness constraints.

| Scenario | HTTP Response |
|---|---|
| New repair | 201 Created |
| Identical retry | 200 OK |
| Conflicting duplicate | 409 Conflict |
| Invalid record | 422 Unprocessable Entity |

### 2. Audio Ingestion and Transcription

Repair recordings are uploaded through FastAPI and stored in S3-compatible object storage.

File metadata, checksums, and object references are persisted in PostgreSQL.

Transcription runs asynchronously through Celery and Redis. Workers retrieve the original recording, process it using faster-whisper, and save the transcript.

Supported processing states include `not_started`, `queued`, `processing`, `completed`, and `failed`.

### 3. Structured Repair Extraction

Completed transcripts can be processed into four fields:

- Symptom
- Diagnosis
- Fix
- Outcome

The initial extraction implementation uses deterministic pattern matching and stores supporting transcript evidence.

Missing values remain null, and extracted information is marked for human review rather than treated as verified automotive ground truth.

### 4. Operational Monitoring

A minimal React dashboard provides visibility into:

- Total repair records and dealership counts
- Latest repair activity by dealership
- Recent repair records
- Audio transcription states
- Failed transcription jobs
- Incomplete repair records
- Saved transcripts and structured extractions

The dashboard reads data from FastAPI monitoring endpoints backed by PostgreSQL.

## Ingestion Benchmark

A local synthetic ingestion test was run on December 5, 2026, using 10 fictional dealerships and three DMS formats.

| Metric | Result |
|---|---|
| Unique repair records | 1,000 |
| Total HTTP requests | 1,140 |
| Identical retries | 100 |
| Conflicting records rejected | 20 |
| Invalid records rejected | 20 |
| Elapsed time | 8.24 seconds |
| Throughput | 138.38 requests/second |
| Result | PASS |

All 1,140 requests produced the expected HTTP outcomes.

This benchmark used sequential requests against a locally running API. It is not a production throughput or concurrent load benchmark.

To reproduce the workload:

```bash
python3 scripts/simulate_dealerships.py --count 1000 --dealerships 10
```

## Getting Started

### Prerequisites

- Python 3.13
- Node.js and npm
- Docker with Docker Compose

### 1. Start infrastructure

```bash
git clone https://github.com/Gopal3746/ServiceBay.git
cd ServiceBay

cp .env.example .env
docker compose up -d
```

Create a private S3-compatible bucket named `repair-audio` through the local SILO console at `http://localhost:9001`.

The default configuration uses development-only credentials. Do not expose these services publicly.

### 2. Start the backend

From the repository root:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt

set -a
source ../.env
set +a

python3 -m alembic upgrade head
python3 -m uvicorn app.main:app --reload
```

API documentation: `http://localhost:8000/docs`

### 3. Start the Celery worker

In a separate terminal, from the repository root:

```bash
cd backend
source .venv/bin/activate

set -a
source ../.env
set +a

python3 -m celery -A app.worker:celery_app worker \
  --loglevel=info --concurrency=1 --pool=solo
```

The speech recognition model may need to be downloaded on its first run.

### 4. Start the frontend

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

Dashboard: `http://localhost:5173`

## Testing

Run backend tests:

```bash
cd backend
python3 -m pytest -q
```

The backend test suite covers API validation, repair persistence, audio ingestion, transcription job submission, structured extraction, and simulated DMS integrations.

Run the demo verification script while FastAPI is running:

```bash
python3 scripts/verify_demo.py
```

For a completed audio record:

```bash
python3 scripts/verify_demo.py --audio-id YOUR_AUDIO_ID
```

Additional setup and demonstration notes are available in [docs/demo.md](docs/demo.md).

## Limitations

ServiceBay is an engineering prototype, not a production dealership platform.

- DMS integrations use fictional schemas rather than proprietary dealership APIs.
- The transcription model may misrecognize automotive terminology.
- Structured extraction is a deterministic baseline requiring human review.
- Audio validation and object-storage cleanup need further hardening.
- Background processing needs stronger crash recovery and retry reconciliation.
- Monitoring does not yet include active alerts or worker heartbeats.
- Authentication, tenant isolation, and access controls are not implemented for public deployment.

## Project Context

This project was developed independently to explore data infrastructure challenges in automotive service operations, particularly heterogeneous data ingestion, audio processing, reliability, and operational visibility.

It is not affiliated with Bayworks and does not use proprietary dealership data.
