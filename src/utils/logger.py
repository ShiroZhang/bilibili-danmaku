"""日志模块"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from .config import LoggingConfig


class Logger:
    """统一日志管理"""

    def __init__(self, config: LoggingConfig, name: str = "bili-danmaku"):
        self._config = config
        self._logger = logging.getLogger(name)
        self._logger.setLevel(getattr(logging, config.level.upper(), logging.INFO))
        self._logger.handlers.clear()

        # 控制台输出
        if config.console:
            self._setup_console()

        # 文件输出
        if config.file:
            self._setup_file()

    def _setup_console(self) -> None:
        """配置控制台handler"""
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(logging.DEBUG)
        formatter = logging.Formatter(
            "[%(asctime)s] %(levelname)-7s %(message)s",
            datefmt="%H:%M:%S",
        )
        handler.setFormatter(formatter)
        self._logger.addHandler(handler)

    def _setup_file(self) -> None:
        """配置文件handler(带轮转)"""
        log_path = Path(self._config.file_path)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        handler = RotatingFileHandler(
            log_path,
            maxBytes=self._config.max_size_mb * 1024 * 1024,
            backupCount=self._config.backup_count,
            encoding="utf-8",
        )
        handler.setLevel(logging.DEBUG)
        formatter = logging.Formatter(
            "[%(asctime)s] %(levelname)-7s [%(name)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        self._logger.addHandler(handler)

    @property
    def logger(self) -> logging.Logger:
        return self._logger

    def debug(self, msg: str, *args: object) -> None:
        self._logger.debug(msg, *args)

    def info(self, msg: str, *args: object) -> None:
        self._logger.info(msg, *args)

    def warning(self, msg: str, *args: object) -> None:
        self._logger.warning(msg, *args)

    def error(self, msg: str, *args: object) -> None:
        self._logger.error(msg, *args)

    def critical(self, msg: str, *args: object) -> None:
        self._logger.critical(msg, *args)
