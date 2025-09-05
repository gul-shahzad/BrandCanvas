import logging
import logging.config
import sys
from typing import Any

LOGGING_CONFIG: dict[str, Any] = {
  "version": 1,
  "disable_existing_loggers": False,
  "formatters": {
    "default": {
      "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
      "datefmt": "%Y-%m-%d %H:%M:%S",
    },
    "detailed": {
      "format": "%(asctime)s - %(name)s - %(levelname)s - "
      "%(funcName)s:%(lineno)d - %(message)s",
      "datefmt": "%Y-%m-%d %H:%M:%S",
    },
  },
  "handlers": {
    "console": {
      "class": "logging.StreamHandler",
      "formatter": "default",
      "stream": sys.stdout,
    },
  },
  "root": {
    "level": "INFO",
    "handlers": ["console"],
  },
  "loggers": {
    "uvicorn": {
      "level": "INFO",
      "handlers": ["console"],
      "propagate": False,
    },
    "uvicorn.error": {
      "level": "INFO",
      "handlers": ["console"],
      "propagate": False,
    },
    "uvicorn.access": {
      "level": "INFO",
      "handlers": ["console"],
      "propagate": False,
    },
    "app": {
      "level": "DEBUG",
      "handlers": ["console"],
      "propagate": False,
    },
  },
}


def setup_logging(level: str = "INFO") -> None:
  # Set root logger to INFO to suppress DEBUG from third-party libraries
  LOGGING_CONFIG["root"]["level"] = "INFO"

  # Set DEBUG level only for backend modules
  LOGGING_CONFIG["loggers"]["backend"] = {
    "level": level,
    "handlers": ["console"],
    "propagate": False,
  }

  logging.config.dictConfig(LOGGING_CONFIG)
