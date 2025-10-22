# Copyright 2025 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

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
      "format": "%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s",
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
