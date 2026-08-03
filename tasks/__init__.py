"""
Background task runner — uses FastAPI BackgroundTasks (no Redis/Celery required).
If you later want to scale to a distributed queue, swap these plain functions back
to @shared_task and call .delay() on them.
"""
import logging

logger = logging.getLogger("esco_platform")
