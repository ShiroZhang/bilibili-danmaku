"""Web 服务器模块 - FastAPI + SSE 实时弹幕推送"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request, Query
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from ..analyzers.stats import StatsAnalyzer
from ..models.messages import (
    DanmakuMessage,
    EnterMessage,
    FollowMessage,
    GiftMessage,
    LiveMessage,
    MessageType,
    SuperChatMessage,
)

TEMPLATES_DIR = Path(__file__).parent / "templates"


def _message_to_dict(msg: LiveMessage) -> dict[str, Any]:
    """将消息对象转为 JSON 兼容字典"""
    base = {
        "type": msg.msg_type.name,
        "timestamp": msg.timestamp,
        "time_str": msg.time_str,
    }

    match msg:
        case DanmakuMessage():
            return {
                **base,
                "content": msg.content,
                "uid": msg.uid,
                "username": msg.username,
                "badge_name": msg.badge_name,
                "badge_level": msg.badge_level,
                "user_level": msg.user_level,
            }
        case GiftMessage():
            return {
                **base,
                "uid": msg.uid,
                "username": msg.username,
                "gift_name": msg.gift_name,
                "gift_count": msg.gift_count,
                "price": msg.price,
                "coin_type": msg.coin_type,
            }
        case SuperChatMessage():
            return {
                **base,
                "uid": msg.uid,
                "username": msg.username,
                "content": msg.content,
                "price": msg.price,
                "duration": msg.duration,
            }
        case EnterMessage():
            return {
                **base,
                "uid": msg.uid,
                "username": msg.username,
            }
        case FollowMessage():
            return {
                **base,
                "uid": msg.uid,
                "username": msg.username,
            }
        case _:
            return base


def _stats_to_dict(stats: StatsAnalyzer) -> dict[str, Any]:
    return {
        "duration": stats.total_duration,
        "total_danmaku": stats._total_danmaku,
        "current_rate": stats.current_rate,
        "total_gifts": stats._total_gifts,
        "total_gift_value": stats._total_gift_value,
        "total_sc": stats._total_sc,
        "total_sc_value": stats._total_sc_value,
        "top_users": [
            {"name": name, "count": count} for name, count in stats.get_top_users()
        ],
        "top_gift_users": [
            {"name": name, "value": value} for name, value in stats.get_top_gift_users()
        ],
        "top_words": [
            {"word": word, "count": count} for word, count in stats.get_top_words(50)
        ],
        "top_gifts": [
            {"gift": gift, "count": count} for gift, count in stats.get_top_gifts()
        ],
    }


class DanmakuWebServer:
    """弹幕 Web 服务器"""

    def __init__(self, stats: StatsAnalyzer | None = None):
        self._stats = stats
        self._queues: list[asyncio.Queue] = []
        self._app = FastAPI(title="B站弹幕直播面板", docs_url=None, redoc_url=None)
        self._setup_routes()

    def _setup_routes(self) -> None:
        app = self._app

        @app.get("/", response_class=HTMLResponse)
        async def index():
            html_path = TEMPLATES_DIR / "index.html"
            if html_path.exists():
                return HTMLResponse(html_path.read_text(encoding="utf-8"))
            return HTMLResponse("<h1>index.html not found</h1>", status_code=404)

        @app.get("/api/stats")
        async def stats():
            if self._stats is None:
                return {"error": "统计未启用"}
            return _stats_to_dict(self._stats)

        @app.get("/api/stream")
        async def stream(request: Request):
            queue: asyncio.Queue = asyncio.Queue()
            self._queues.append(queue)

            async def event_generator():
                try:
                    while True:
                        if await request.is_disconnected():
                            break
                        try:
                            data = await asyncio.wait_for(queue.get(), timeout=15)
                            yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
                        except asyncio.TimeoutError:
                            yield ": keepalive\n\n"
                finally:
                    self._queues.remove(queue)

            return StreamingResponse(
                event_generator(),
                media_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "X-Accel-Buffering": "no",
                },
            )

    async def broadcast(self, msg: LiveMessage) -> None:
        """向所有 SSE 客户端广播消息"""
        data = _message_to_dict(msg)
        for queue in self._queues:
            try:
                queue.put_nowait(data)
            except asyncio.QueueFull:
                pass

    @property
    def app(self) -> FastAPI:
        return self._app
