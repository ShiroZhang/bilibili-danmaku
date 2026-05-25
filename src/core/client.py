"""B站直播弹幕 WebSocket 客户端

核心连接逻辑，处理：
- WebSocket 连接/断开
- 认证/心跳
- 消息接收/分发
- 自动重连（指数退避）
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import random
import time
import urllib.parse
from functools import reduce
from typing import Any, Callable, Awaitable

import aiohttp

from ..analyzers.stats import StatsAnalyzer
from ..core.protocol import BilibiliProtocol, Operation
from ..models.messages import (
    DanmakuMessage,
    EnterMessage,
    FollowMessage,
    GiftMessage,
    LiveMessage,
    MessageType,
    SuperChatMessage,
)
from ..utils.config import Config
from ..utils.display import Display
from ..utils.logger import Logger

# B站API
ROOM_INIT_URL = "https://api.live.bilibili.com/room/v1/Room/room_init"
ROOM_INFO_URL = "https://api.live.bilibili.com/room/v1/Room/get_info"
DANMAKU_INFO_URL = "https://api.live.bilibili.com/xlive/web-room/v1/index/getDanmuInfo"
NAV_URL = "https://api.bilibili.com/x/web-interface/nav"
FINGERPRINT_URL = "https://api.bilibili.com/x/frontend/finger/spi"
WS_URL = "wss://broadcastlv.chat.bilibili.com/sub"

# Wbi 混淆表
_MIXIN_KEY_ENC_TAB = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35,
    27, 43, 5, 49, 33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13,
    37, 48, 7, 16, 24, 55, 40, 61, 26, 17, 0, 1, 60, 51, 30, 4,
    22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11, 36, 20, 34, 44, 52,
]

# 消息回调类型
MessageCallback = Callable[[LiveMessage], Awaitable[None] | None]


class BilibiliLiveClient:
    """B站直播弹幕客户端"""

    def __init__(self, config: Config, logger: Logger, display: Display):
        self._config = config
        self._logger = logger
        self._display = display
        self._stats: StatsAnalyzer | None = None

        self._ws: aiohttp.ClientWebSocketResponse | None = None
        self._session: aiohttp.ClientSession | None = None
        self._running = False
        self._reconnect_count = 0
        self._real_room_id: int = 0
        self._token: str = ""

        # Wbi 签名相关
        self._wbi_mixin_key: str = ""
        self._wbi_cache_time: float = 0

        # 回调列表
        self._callbacks: list[MessageCallback] = []

        # 防止退出时重复打印报告
        self._report_printed = False

        # 统计分析
        if config.analysis.enabled:
            self._stats = StatsAnalyzer(
                top_users=config.analysis.top_users,
                word_cloud=config.analysis.word_cloud,
            )

    @staticmethod
    def _get_mixin_key(orig: str) -> str:
        """Wbi密钥混淆"""
        return reduce(lambda s, i: s + orig[i], _MIXIN_KEY_ENC_TAB, "")[:32]

    @staticmethod
    def _enc_wbi(params: dict[str, Any], mixin_key: str) -> dict[str, Any]:
        """Wbi签名: 给参数加上 wts 和 w_rid"""
        params["wts"] = int(time.time())
        # 过滤特殊字符
        params = {
            k: "".join(filter(lambda ch: ch not in "!'()*", str(v)))
            for k, v in sorted(params.items())
        }
        query = urllib.parse.urlencode(params)
        wbi_sign = hashlib.md5((query + mixin_key).encode()).hexdigest()
        params["w_rid"] = wbi_sign
        return params

    async def _init_wbi(self) -> None:
        """获取并缓存Wbi密钥"""
        now = time.time()
        # 缓存12小时
        if self._wbi_mixin_key and (now - self._wbi_cache_time) < 43200:
            return

        try:
            async with self._session.get(NAV_URL) as resp:
                data = await resp.json()
                # code=-101(未登录) 也包含wbi_img，可以正常用
                wbi_img = data.get("data", {}).get("wbi_img")
                if wbi_img:
                    img_key = wbi_img["img_url"].rsplit("/", 1)[-1].split(".")[0]
                    sub_key = wbi_img["sub_url"].rsplit("/", 1)[-1].split(".")[0]
                    self._wbi_mixin_key = self._get_mixin_key(img_key + sub_key)
                    self._wbi_cache_time = now
                    self._logger.info("Wbi密钥已更新")
                else:
                    self._logger.warning("获取Wbi信息失败: %s", data)
        except Exception as e:
            self._logger.warning("获取Wbi信息异常: %s", e)

    async def _ensure_cookies(self) -> None:
        """确保有必要的cookies (buvid3/buvid4等)，并获取登录用户的uid"""
        try:
            async with self._session.get(FINGERPRINT_URL) as resp:
                data = await resp.json()
                if data.get("code") == 0:
                    b3 = data["data"].get("b_3", "")
                    b4 = data["data"].get("b_4", "")
                    if b3:
                        self._session.cookie_jar.update_cookies({"buvid3": b3})
                    if b4:
                        self._session.cookie_jar.update_cookies({"buvid4": b4})
                    self._logger.info("获取buvid成功")
        except Exception as e:
            self._logger.warning("获取fingerprint异常: %s", e)

        # 如果有SESSDATA但没设置uid，从nav接口获取
        if self._config.cookie and self._config.uid == 0:
            try:
                async with self._session.get(NAV_URL) as resp:
                    data = await resp.json()
                    if data.get("code") == 0:
                        mid = data["data"].get("mid", 0)
                        if mid:
                            self._config.uid = mid
                            self._logger.info("获取登录uid: %d", mid)
            except Exception as e:
                self._logger.warning("获取uid异常: %s", e)

    def on_message(self, callback: MessageCallback) -> None:
        """注册消息回调"""
        self._callbacks.append(callback)

    async def start(self) -> None:
        """启动客户端"""
        self._running = True
        self._display.print_banner(self._config.room_id)
        self._logger.info("启动客户端，直播间: %d", self._config.room_id)

        # 初始化房间信息
        if not await self._init_room():
            self._display.print_error("房间初始化失败")
            return

        # 连接循环
        while self._running:
            try:
                await self._connect()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self._logger.error("连接异常: %s", e, exc_info=True)

            if not self._running:
                break

            # 重连逻辑
            self._reconnect_count += 1
            if self._reconnect_count > self._config.reconnect.max_retries:
                self._display.print_error("超过最大重试次数，停止重连")
                break

            delay = self._calc_reconnect_delay()
            self._display.print_reconnecting(
                self._reconnect_count,
                self._config.reconnect.max_retries,
                delay,
            )
            await asyncio.sleep(delay)

        self._logger.info("客户端已停止")

    async def stop(self) -> None:
        """停止客户端"""
        if self._report_printed:
            return
        self._running = False
        if self._ws and not self._ws.closed:
            await self._ws.close()
        if self._session and not self._session.closed:
            await self._session.close()

        # 打印最终报告（仅一次）
        if self._stats:
            self._report_printed = True
            self._display.print_report(self._stats.generate_report())

    async def _init_room(self) -> bool:
        """初始化房间信息（获取真实room_id和token）"""
        try:
            # B站反爬需要的headers
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                "Referer": "https://live.bilibili.com/",
                "Origin": "https://live.bilibili.com",
            }
            self._session = aiohttp.ClientSession(
                headers=headers,
                cookie_jar=aiohttp.CookieJar(unsafe=True),
            )
            room_id = self._config.room_id

            # 注入登录cookie
            if self._config.cookie:
                self._session.cookie_jar.update_cookies(
                    {"SESSDATA": self._config.cookie},
                    aiohttp.client_reqrep.URL("https://api.bilibili.com"),
                )
                self._session.cookie_jar.update_cookies(
                    {"SESSDATA": self._config.cookie},
                    aiohttp.client_reqrep.URL("https://api.live.bilibili.com"),
                )
                self._logger.info("已注入SESSDATA cookie")

            # 1. 获取必要的cookies
            await self._ensure_cookies()

            # 2. 获取Wbi密钥
            await self._init_wbi()

            # 获取真实房间ID
            async with self._session.get(
                ROOM_INIT_URL, params={"id": room_id}
            ) as resp:
                data = await resp.json()
                if data.get("code") != 0:
                    self._logger.error("获取房间信息失败: %s", data)
                    return False
                self._real_room_id = data["data"]["room_id"]
                self._logger.info("真实房间ID: %d", self._real_room_id)

            # 获取弹幕服务器token（带Wbi签名）
            params: dict[str, Any] = {"id": self._real_room_id}
            if self._wbi_mixin_key:
                params = self._enc_wbi(params, self._wbi_mixin_key)
            params["id"] = self._real_room_id  # 确保id不被覆盖

            async with self._session.get(
                DANMAKU_INFO_URL, params=params
            ) as resp:
                data = await resp.json()
                if data.get("code") != 0:
                    self._logger.error("获取弹幕信息失败: %s", data)
                    return False
                self._token = data["data"]["token"]
                self._logger.info("获取token成功")

            return True

        except Exception as e:
            self._logger.error("初始化房间失败: %s", e)
            return False

    async def _connect(self) -> None:
        """建立WebSocket连接"""
        if not self._session:
            self._session = aiohttp.ClientSession()

        self._logger.info("正在连接弹幕服务器...")
        self._ws = await self._session.ws_connect(
            WS_URL,
            heartbeat=self._config.heartbeat.interval,
            timeout=aiohttp.ClientWSTimeout(
                ws_close=self._config.heartbeat.timeout,
            ),
        )

        # 发送认证包
        auth_packet = BilibiliProtocol.encode_auth(
            self._real_room_id,
            self._config.uid,
            self._token,
        )
        await self._ws.send_bytes(auth_packet)
        self._logger.info("已发送认证包")

        # 启动心跳任务
        heartbeat_task = asyncio.create_task(self._heartbeat_loop())
        # 启动报告任务
        report_task = asyncio.create_task(self._report_loop())

        try:
            self._display.print_connected()
            self._reconnect_count = 0

            # 接收消息循环
            async for msg in self._ws:
                if msg.type == aiohttp.WSMsgType.BINARY:
                    await self._handle_binary(msg.data)
                elif msg.type == aiohttp.WSMsgType.TEXT:
                    await self._handle_text(msg.data)
                elif msg.type in (
                    aiohttp.WSMsgType.CLOSED,
                    aiohttp.WSMsgType.CLOSING,
                ):
                    self._logger.warning("WebSocket连接关闭")
                    break

        finally:
            heartbeat_task.cancel()
            report_task.cancel()
            try:
                await heartbeat_task
            except asyncio.CancelledError:
                pass
            try:
                await report_task
            except asyncio.CancelledError:
                pass

    async def _heartbeat_loop(self) -> None:
        """心跳循环"""
        try:
            while self._running and self._ws and not self._ws.closed:
                heartbeat = BilibiliProtocol.encode_heartbeat()
                await self._ws.send_bytes(heartbeat)
                self._logger.debug("发送心跳包")
                await asyncio.sleep(self._config.heartbeat.interval)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            self._logger.error("心跳异常: %s", e)

    async def _report_loop(self) -> None:
        """定时报告循环"""
        if not self._stats:
            return
        try:
            while self._running:
                await asyncio.sleep(self._config.analysis.report_interval)
                if self._stats and self._stats.total_duration > 0:
                    self._display.print_report(self._stats.generate_report())
        except asyncio.CancelledError:
            pass

    async def _handle_binary(self, data: bytes) -> None:
        """处理二进制消息"""
        for packet in BilibiliProtocol.decode(data):
            operation = packet["operation"]
            body = packet["body"]

            if operation == Operation.AUTH_REPLY:
                reply = BilibiliProtocol.parse_auth_reply(body)
                if reply:
                    self._logger.info("认证回复: %s", reply)

            elif operation == Operation.NOTIFICATION:
                await self._handle_notification(body)

            # HEARTBEAT_REPLY (operation=3) 已忽略（不再解析在线人数）

    async def _handle_text(self, data: str) -> None:
        """处理文本消息"""
        try:
            json_data = json.loads(data)
            await self._handle_notification_raw(json_data)
        except json.JSONDecodeError:
            pass

    async def _handle_notification(self, body: bytes) -> None:
        """处理通知消息"""
        data = BilibiliProtocol.parse_notification(body)
        if data:
            await self._handle_notification_raw(data)

    async def _handle_notification_raw(self, data: dict[str, Any]) -> None:
        """解析并分发通知消息"""
        cmd = data.get("cmd", "")
        msg: LiveMessage | None = None

        match cmd:
            case "DANMU_MSG":
                msg = DanmakuMessage.from_bilibili(data)
            case "SEND_GIFT":
                msg = GiftMessage.from_bilibili(data)
            case "SUPER_CHAT_MESSAGE":
                msg = SuperChatMessage.from_bilibili(data)
            case "INTERACT_WORD":
                interact_type = data.get("data", {}).get("msg_type", 0)
                if interact_type == 2:
                    msg = FollowMessage.from_bilibili(data)
                else:
                    msg = EnterMessage.from_bilibili(data)
            case "LIVE":
                msg = LiveMessage(msg_type=MessageType.LIVE_START, raw=data)
            case "PREPARING":
                msg = LiveMessage(msg_type=MessageType.LIVE_END, raw=data)
            case "WARNING":
                msg = LiveMessage(msg_type=MessageType.WARNING, raw=data)
                self._logger.warning("房间警告: %s", data)
            case "CUT_OFF":
                msg = LiveMessage(msg_type=MessageType.CUT_OFF, raw=data)
                self._logger.warning("房间被切断: %s", data)
            case _:
                self._logger.debug("未处理命令: %s", cmd)

        if msg:
            # 更新统计
            if self._stats:
                self._stats.update(msg)

            # 显示
            self._display.display(msg)

            # 触发回调
            for callback in self._callbacks:
                try:
                    result = callback(msg)
                    if asyncio.iscoroutine(result):
                        await result
                except Exception as e:
                    self._logger.error("回调执行失败: %s", e)

    def _calc_reconnect_delay(self) -> float:
        """计算重连延迟（指数退避+随机抖动）"""
        base = self._config.reconnect.base_delay
        max_delay = self._config.reconnect.max_delay
        delay = min(base * (2 ** (self._reconnect_count - 1)), max_delay)
        jitter = random.uniform(0, delay * 0.1)
        return delay + jitter
