"""消息模型测试"""

from __future__ import annotations

import unittest

from src.models.messages import (
    DanmakuMessage,
    GiftMessage,
    MessageType,
    SuperChatMessage,
)


class TestDanmakuMessage(unittest.TestCase):
    """测试弹幕消息解析"""

    def test_from_bilibili(self) -> None:
        data = {
            "info": [
                [0, 5, 0],      # info[0]
                "你好世界",       # info[1] 弹幕内容
                [12345, "测试用户", 0, 0, 0, ""],  # info[2] 用户信息
                [10, "勋章", 1, "主播名", 12345, 100],  # info[3] 勋章
                [15, 0, 10000],  # info[4] 用户等级
            ]
        }
        msg = DanmakuMessage.from_bilibili(data)

        self.assertIsNotNone(msg)
        self.assertEqual(msg.content, "你好世界")
        self.assertEqual(msg.uid, 12345)
        self.assertEqual(msg.username, "测试用户")
        self.assertEqual(msg.badge_name, "勋章")
        self.assertEqual(msg.badge_level, 10)
        self.assertEqual(msg.user_level, 15)
        self.assertEqual(msg.msg_type, MessageType.DANMAKU)

    def test_from_bilibili_invalid(self) -> None:
        msg = DanmakuMessage.from_bilibili({})
        self.assertIsNone(msg)

        msg = DanmakuMessage.from_bilibili({"info": []})
        self.assertIsNone(msg)


class TestGiftMessage(unittest.TestCase):
    """测试礼物消息解析"""

    def test_from_bilibili(self) -> None:
        data = {
            "data": {
                "uid": 67890,
                "uname": "送礼用户",
                "giftName": "小电视",
                "giftId": 1,
                "num": 5,
                "price": 1000,
                "coin_type": "gold",
            }
        }
        msg = GiftMessage.from_bilibili(data)

        self.assertIsNotNone(msg)
        self.assertEqual(msg.uid, 67890)
        self.assertEqual(msg.username, "送礼用户")
        self.assertEqual(msg.gift_name, "小电视")
        self.assertEqual(msg.gift_count, 5)
        self.assertEqual(msg.price, 1000)
        self.assertEqual(msg.coin_type, "gold")
        self.assertEqual(msg.msg_type, MessageType.GIFT)


class TestSuperChatMessage(unittest.TestCase):
    """测试SC消息解析"""

    def test_from_bilibili(self) -> None:
        data = {
            "data": {
                "uid": 11111,
                "user_info": {"uname": "SC用户"},
                "message": "这是一条SC",
                "price": 30,
                "time": 120,
                "message_font_color": "#FFFFFF",
            }
        }
        msg = SuperChatMessage.from_bilibili(data)

        self.assertIsNotNone(msg)
        self.assertEqual(msg.uid, 11111)
        self.assertEqual(msg.username, "SC用户")
        self.assertEqual(msg.content, "这是一条SC")
        self.assertEqual(msg.price, 30)
        self.assertEqual(msg.duration, 120)
        self.assertEqual(msg.msg_type, MessageType.SUPER_CHAT)


if __name__ == "__main__":
    unittest.main()
