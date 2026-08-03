"""Centralised logging configuration for the ESCO Talent Intelligence Platform."""
import logging
import sys

from app.core.config import settings

_LOG_LEVEL = getattr(logging, settings.logging.level.upper(), logging.INFO)
_LOG_FORMAT = settings.logging.format

logging.basicConfig(
    level=_LOG_LEVEL,
    format=_LOG_FORMAT,
    handlers=[logging.StreamHandler(sys.stdout)],
)

# Root logger exposed as a convenience import: `from app.core.logger import logger`
logger = logging.getLogger("esco_platform")
logger.setLevel(_LOG_LEVEL)
