import os

from celery import Celery


celery_app = Celery(
    "servicebay",
    broker=os.getenv(
        "REDIS_URL",
        "redis://localhost:6379/0",
    ),
    include=["app.tasks.transcription"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    task_ignore_result=True,
    worker_prefetch_multiplier=1,
)
