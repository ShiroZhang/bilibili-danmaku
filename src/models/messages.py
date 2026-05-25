"""消息数据模型

定义从B站直播间解析出的各类消息结构。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any


class MessageType(Enum):
    """消息类型"""
    DANMAKU = auto()        # 弹幕
    GIFT = auto()           # 礼物
    SUPER_CHAT = auto()     # SC
    ENTER = auto()          # 进场
    FOLLOW = auto()         # 关注
    LIVE_START = auto()     # 开播
    LIVE_END = auto()       # 下播
    ROOM_CHANGE = auto()    # 房间信息变更
    WARNING = auto()        # 警告
    CUT_OFF = auto()        # 切断
    UNKNOWN = auto()        # 未知


@dataclass(slots=True)
class LiveMessage:
    """消息基类"""
    msg_type: MessageType
    timestamp: float = field(default_factory=time.time)
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def time_str(self) -> str:
        return time.strftime("%H:%M:%S", time.localtime(self.timestamp))


@dataclass(slots=True)
class DanmakuMessage(LiveMessage):
    """弹幕消息

    B站命令: DANMU_MSG
    格式: info[1] = 弹幕内容, info[2] = [uid, 用户名, ...]
    """
    msg_type: MessageType = MessageType.DANMAKU
    content: str = ""
    uid: int = 0
    username: str = ""
    badge_name: str = ""        # 粉丝勋章名
    badge_level: int = 0        # 粉丝勋章等级
    user_level: int = 0         # 用户等级
    is_admin: bool = False      # 房管
    is_vip: bool = False        # 大航海

    @classmethod
    def from_bilibili(cls, data: dict[str, Any]) -> DanmakuMessage | None:
        """从B站原始数据解析"""
        try:
            info = data.get("info", [])
            if not info or len(info) < 3:
                return None

            content = str(info[1])
            user_info = info[2] if len(info) > 2 else []
            uid = user_info[0] if len(user_info) > 0 else 0
            username = user_info[1] if len(user_info) > 1 else ""

            # 粉丝勋章
            medal_info = info[3] if len(info) > 3 else []
            badge_name = medal_info[1] if len(medal_info) > 1 else ""
            badge_level = medal_info[0] if len(medal_info) > 0 else 0

            # 用户等级
            user_level_info = info[4] if len(info) > 4 else []
            user_level = user_level_info[0] if len(user_level_info) > 0 else 0

            return cls(
                content=content,
                uid=int(uid),
                username=str(username),
                badge_name=str(badge_name),
                badge_level=int(badge_level),
                user_level=int(user_level),
                is_admin=bool(info[2][2]) if len(info) > 2 and len(info[2]) > 2 else False,
                raw=data,
            )
        except (IndexError, KeyError, TypeError, ValueError):
            return None


@dataclass(slots=True)
class GiftMessage(LiveMessage):
    """礼物消息

    B站命令: SEND_GIFT
    """
    msg_type: MessageType = MessageType.GIFT
    uid: int = 0
    username: str = ""
    gift_name: str = ""
    gift_id: int = 0
    gift_count: int = 0
    price: int = 0              # 单价(金瓜子)
    coin_type: str = ""         # silver/gold

    @classmethod
    def from_bilibili(cls, data: dict[str, Any]) -> GiftMessage | None:
        try:
            gift_data = data.get("data", {})
            return cls(
                uid=int(gift_data.get("uid", 0)),
                username=str(gift_data.get("uname", "")),
                gift_name=str(gift_data.get("giftName", "")),
                gift_id=int(gift_data.get("giftId", 0)),
                gift_count=int(gift_data.get("num", 0)),
                price=int(gift_data.get("price", 0)),
                coin_type=str(gift_data.get("coin_type", "")),
                raw=data,
            )
        except (KeyError, TypeError, ValueError):
            return None


@dataclass(slots=True)
class SuperChatMessage(LiveMessage):
    """醒目留言(SC)

    B站命令: SUPER_CHAT_MESSAGE
    """
    msg_type: MessageType = MessageType.SUPER_CHAT
    uid: int = 0
    username: str = ""
    content: str = ""
    price: int = 0              # 价格(元)
    duration: int = 0           # 持续时间(秒)
    color: str = ""

    @classmethod
    def from_bilibili(cls, data: dict[str, Any]) -> SuperChatMessage | None:
        try:
            sc_data = data.get("data", {})
            return cls(
                uid=int(sc_data.get("uid", 0)),
                username=str(sc_data.get("user_info", {}).get("uname", "")),
                content=str(sc_data.get("message", "")),
                price=int(sc_data.get("price", 0)),
                duration=int(sc_data.get("time", 0)),
                color=str(sc_data.get("message_font_color", "")),
                raw=data,
            )
        except (KeyError, TypeError, ValueError):
            return None


@dataclass(slots=True)
class EnterMessage(LiveMessage):
    """进场消息

    B站命令: INTERACT_WORD
    """
    msg_type: MessageType = MessageType.ENTER
    uid: int = 0
    username: str = ""

    @classmethod
    def from_bilibili(cls, data: dict[str, Any]) -> EnterMessage | None:
        try:
            msg_data = data.get("data", {})
            return cls(
                uid=int(msg_data.get("uid", 0)),
                username=str(msg_data.get("uname", "")),
                raw=data,
            )
        except (KeyError, TypeError, ValueError):
            return None


@dataclass(slots=True)
class FollowMessage(LiveMessage):
    """关注消息

    B站命令: INTERACT_WORD (msg_type=2)
    """
    msg_type: MessageType = MessageType.FOLLOW
    uid: int = 0
    username: str = ""

    @classmethod
    def from_bilibili(cls, data: dict[str, Any]) -> FollowMessage | None:
        try:
            msg_data = data.get("data", {})
            return cls(
                uid=int(msg_data.get("uid", 0)),
                username=str(msg_data.get("uname", "")),
                raw=data,
            )
        except (KeyError, TypeError, ValueError):
            return None
