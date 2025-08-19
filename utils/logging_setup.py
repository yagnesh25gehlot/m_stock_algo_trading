"""
Logging setup for M-Stock Algo Trading using loguru.
"""

from loguru import logger
from config import config
import sys
import re

_SECRET_PATTERNS = [
    re.compile(r"(MSTOCK_API_KEY|MSTOCK_API_SECRET|MSTOCK_ACCESS_TOKEN)\s*[:=]\s*([A-Za-z0-9-_\.]+)", re.IGNORECASE),
    re.compile(r"Bearer\s+[A-Za-z0-9-_\.]+", re.IGNORECASE),
]

class SecretRedactor:
    def __call__(self, record):
        msg = record["message"]
        for pat in _SECRET_PATTERNS:
            msg = pat.sub(lambda m: f"{m.group(1)}=<REDACTED>", msg)
        record["message"] = msg
        return True

def setup_logging():
    logger.remove()
    logger.add(sys.stdout, level=config.log_level, format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}")
    logger.add(
        config.log_file,
        level=config.log_level,
        rotation=f"{config.max_log_size} MB",
        retention=f"{config.log_retention} days",
        backtrace=True,
        diagnose=False,
        enqueue=True,
        filter=SecretRedactor(),
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level} | {file}:{line} | {function} | {message}"
    )

