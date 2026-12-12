import os
from celery import Celery
from kombu import Queue
from backend.config import (
    CELERY_BROKER_URL,
    CELERY_RESULT_BACKEND,
    QUEUE_LIGHTWEIGHT,
    QUEUE_CONVERSIONS,
    QUEUE_HEAVY
)


def get_queue_for_task(task_type: str) -> str:
    """Classify task into lightweight, conversions, or heavy queue."""
    t = (task_type or "").lower().replace("_", "-")
    if t in (
        "pdf-to-word", "word-to-pdf", "pdf-to-powerpoint", "powerpoint-to-pdf",
        "pdf-to-excel", "excel-to-pdf", "pdf-to-jpg", "jpg-to-pdf", "html-to-pdf"
    ):
        return QUEUE_CONVERSIONS
    elif t in (
        "compress", "compress-pdf", "ocr", "ocr-pdf", "compare", "compare-pdf",
        "redact", "redact-pdf", "convert-pdf-to-pdfa", "repair", "repair-pdf",
        "scan", "scan-pdf", "forms", "pdf-forms", "edit", "edit-pdf"
    ):
        return QUEUE_HEAVY
    else:
        return QUEUE_LIGHTWEIGHT


def route_task(name, args, kwargs, options, task=None, **kw):
    """Dynamic router ensuring tasks land on the correct Celery queue."""
    if name == "tasks.process_job" and kwargs and "task_type" in kwargs:
        return {"queue": get_queue_for_task(kwargs["task_type"])}
    return {"queue": QUEUE_LIGHTWEIGHT}


celery_app = Celery(
    "pdf_suite",
    broker=CELERY_BROKER_URL,
    backend=CELERY_RESULT_BACKEND,
    include=["backend.tasks"]
)

celery_app.conf.update(
    task_default_queue=QUEUE_LIGHTWEIGHT,
    task_queues=[
        Queue(QUEUE_LIGHTWEIGHT),
        Queue(QUEUE_CONVERSIONS),
        Queue(QUEUE_HEAVY),
    ],
    task_routes=(route_task,),
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=300,  # 5 minutes maximum runtime
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=100
)
