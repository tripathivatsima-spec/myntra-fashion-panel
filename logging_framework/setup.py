"""
logging_framework/setup.py
---------------------------
Configures structlog for consistent, structured log output across the pipeline.

Call `configure_logging()` once at process startup (in scripts/run_*.py before
any imports that log). All subsequent `structlog.get_logger()` calls anywhere
in the codebase will use this configuration.

Two output modes:
  - Development (human=True): coloured, aligned key=value lines for terminal use.
  - Production (human=False): JSON lines, one object per log entry, for log
    aggregation pipelines (Datadog, Loki, etc.).

Both modes include: timestamp (UTC ISO 8601), log level, logger name, message,
and any bound context variables.

Usage:
    from logging_framework.setup import configure_logging

    configure_logging(level="INFO", human=True)   # terminal, colourful
    configure_logging(level="INFO", human=False)  # JSON, production

Anywhere in application code:
    import structlog
    logger = structlog.get_logger(__name__)
    logger.info("snapshot_upserted", product_id=pid, platform="myntra")
"""

from __future__ import annotations

import logging
import sys
from typing import Literal

import structlog


def configure_logging(
    level: str = "INFO",
    human: bool = True,
    silence: list[str] | None = None,
) -> None:
    """
    Configure structlog + stdlib logging for the pipeline.

    Must be called once before any logging calls, typically at the top of
    a script's main() function.

    Args:
        level:   Log level string: "DEBUG", "INFO", "WARNING", "ERROR".
        human:   True → coloured console output (dev). False → JSON (prod).
        silence: Optional list of logger names to silence at WARNING level,
                 e.g. ["playwright", "urllib3"]. Defaults to a standard set.
    """
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    # Processors applied to every log record
    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
    ]

    if human:
        # Development: aligned, coloured output
        renderer = structlog.dev.ConsoleRenderer(colors=True)
    else:
        # Production: compact JSON lines
        renderer = structlog.processors.JSONRenderer()

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        processor=renderer,
        foreign_pre_chain=shared_processors,
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(numeric_level)

    # Silence noisy third-party loggers
    _default_silence = ["playwright", "asyncio", "urllib3", "httpx", "sqlalchemy.engine"]
    for name in (silence or _default_silence):
        logging.getLogger(name).setLevel(logging.WARNING)
