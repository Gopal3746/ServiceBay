from app.routes.recent_repairs import router as recent_router
from app.routes.monitoring import router as monitoring_router
from app.routes.integrations import router as integrations_router
from app.routes.extraction import router as extraction_router
from app.routes.transcription import router as transcription_router
from app.routes.audio import router as audio_router
from fastapi import FastAPI

from app.routes.repairs import router as repairs_router

app = FastAPI(
    title="ServiceBay",
    description="Automotive repair data ingestion API",
    version="0.1.0",
)

app.include_router(repairs_router)


@app.get("/health")
def health():
    return {"status": "ok"}

app.include_router(audio_router)

app.include_router(transcription_router)

app.include_router(extraction_router)

app.include_router(integrations_router)

app.include_router(monitoring_router)

app.include_router(recent_router)
