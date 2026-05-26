"""配置管理模块"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class ReconnectConfig:
    max_retries: int = 10
    base_delay: float = 2.0
    max_delay: float = 60.0


@dataclass
class HeartbeatConfig:
    interval: float = 30.0
    timeout: float = 10.0


@dataclass
class LoggingConfig:
    level: str = "INFO"
    console: bool = True
    file: bool = True
    file_path: str = "logs/danmaku.log"
    max_size_mb: int = 50
    backup_count: int = 5


@dataclass
class DisplayConfig:
    show_danmaku: bool = True
    show_gift: bool = True
    show_enter: bool = False
    show_follow: bool = True
    show_super_chat: bool = True
    colorize: bool = True


@dataclass
class AnalysisConfig:
    enabled: bool = True
    report_interval: int = 300
    top_users: int = 10
    word_cloud: bool = True


@dataclass
class WebConfig:
    host: str = "0.0.0.0"
    port: int = 8080
    max_feed_items: int = 500


@dataclass
class Config:
    """应用配置"""
    room_id: int = 0
    uid: int = 0
    cookie: str = ""
    reconnect: ReconnectConfig = field(default_factory=ReconnectConfig)
    heartbeat: HeartbeatConfig = field(default_factory=HeartbeatConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    display: DisplayConfig = field(default_factory=DisplayConfig)
    analysis: AnalysisConfig = field(default_factory=AnalysisConfig)
    web: WebConfig = field(default_factory=WebConfig)

    @classmethod
    def load(cls, path: str | Path = "config/config.yaml") -> Config:
        """从YAML文件加载配置"""
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"配置文件不存在: {path}")

        with open(path, "r", encoding="utf-8") as f:
            data: dict[str, Any] = yaml.safe_load(f) or {}

        config = cls()
        config.room_id = data.get("room_id", 0)
        config.uid = data.get("uid", 0)
        config.cookie = data.get("cookie", "")

        # 重连配置
        reconnect = data.get("reconnect", {})
        config.reconnect = ReconnectConfig(
            max_retries=reconnect.get("max_retries", 10),
            base_delay=reconnect.get("base_delay", 2.0),
            max_delay=reconnect.get("max_delay", 60.0),
        )

        # 心跳配置
        heartbeat = data.get("heartbeat", {})
        config.heartbeat = HeartbeatConfig(
            interval=heartbeat.get("interval", 30.0),
            timeout=heartbeat.get("timeout", 10.0),
        )

        # 日志配置
        logging_cfg = data.get("logging", {})
        config.logging = LoggingConfig(
            level=logging_cfg.get("level", "INFO"),
            console=logging_cfg.get("console", True),
            file=logging_cfg.get("file", True),
            file_path=logging_cfg.get("file_path", "logs/danmaku.log"),
            max_size_mb=logging_cfg.get("max_size_mb", 50),
            backup_count=logging_cfg.get("backup_count", 5),
        )

        # 显示配置
        display = data.get("display", {})
        config.display = DisplayConfig(
            show_danmaku=display.get("show_danmaku", True),
            show_gift=display.get("show_gift", True),
            show_enter=display.get("show_enter", False),
            show_follow=display.get("show_follow", True),
            show_super_chat=display.get("show_super_chat", True),
            colorize=display.get("colorize", True),
        )

        # 分析配置
        analysis = data.get("analysis", {})
        config.analysis = AnalysisConfig(
            enabled=analysis.get("enabled", True),
            report_interval=analysis.get("report_interval", 300),
            top_users=analysis.get("top_users", 10),
            word_cloud=analysis.get("word_cloud", True),
        )

        # web 配置
        web = data.get("web", {})
        config.web = WebConfig(
            host=web.get("host", "0.0.0.0"),
            port=web.get("port", 8080),
            max_feed_items=web.get("max_feed_items", 500),
        )

        return config

    @classmethod
    def from_env(cls, room_id: int) -> Config:
        """从环境变量创建最小配置"""
        config = cls()
        config.room_id = room_id
        return config

    def validate(self) -> list[str]:
        """校验配置，返回错误列表"""
        errors = []
        if self.room_id <= 0:
            errors.append("room_id 必须大于 0")
        if self.reconnect.max_retries < 0:
            errors.append("reconnect.max_retries 不能为负数")
        if self.heartbeat.interval <= 0:
            errors.append("heartbeat.interval 必须大于 0")
        return errors
