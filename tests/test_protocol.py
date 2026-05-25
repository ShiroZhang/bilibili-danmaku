"""协议模块测试"""

from __future__ import annotations

import json
import struct
import unittest

from src.core.protocol import BilibiliProtocol, Operation


class TestBilibiliProtocol(unittest.TestCase):
    """测试协议编解码"""

    def test_encode_auth(self) -> None:
        """测试编码认证包"""
        data = BilibiliProtocol.encode_auth(room_id=123456, uid=789)
        self.assertIsInstance(data, bytes)
        self.assertGreaterEqual(len(data), 16)

        # 验证头部
        packet_len, header_len, proto_ver, operation, seq = struct.unpack_from(
            ">IHHII", data, 0
        )
        self.assertEqual(header_len, 16)
        self.assertEqual(operation, Operation.ROOM_AUTH)
        self.assertEqual(packet_len, len(data))

        # 验证body
        body = json.loads(data[16:])
        self.assertEqual(body["uid"], 789)
        self.assertEqual(body["roomid"], 123456)
        self.assertEqual(body["protover"], 3)

    def test_encode_heartbeat(self) -> None:
        """测试编码心跳包"""
        data = BilibiliProtocol.encode_heartbeat()
        self.assertIsInstance(data, bytes)

        _, _, _, operation, _ = struct.unpack_from(">IHHII", data, 0)
        self.assertEqual(operation, Operation.HEARTBEAT)

    def test_encode_generic(self) -> None:
        """测试通用编码"""
        body = {"key": "value"}
        data = BilibiliProtocol.encode(Operation.NOTIFICATION, body)

        _, _, _, operation, _ = struct.unpack_from(">IHHII", data, 0)
        self.assertEqual(operation, Operation.NOTIFICATION)

    def test_decode_single_raw(self) -> None:
        """测试解码单个原始包"""
        body = {"cmd": "DANMU_MSG", "info": ["test"]}
        body_bytes = json.dumps(body).encode()
        header = struct.pack(
            ">IHHII",
            16 + len(body_bytes),
            16,
            0,  # RAW
            Operation.NOTIFICATION,
            1,
        )
        packet = header + body_bytes

        results = list(BilibiliProtocol.decode(packet))
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["operation"], Operation.NOTIFICATION)

    def test_parse_notification(self) -> None:
        """测试解析通知消息"""
        data = {"cmd": "DANMU_MSG", "info": []}
        body = json.dumps(data).encode()

        result = BilibiliProtocol.parse_notification(body)
        self.assertIsNotNone(result)
        self.assertEqual(result["cmd"], "DANMU_MSG")

    def test_parse_notification_invalid(self) -> None:
        """测试解析无效通知"""
        result = BilibiliProtocol.parse_notification(b"invalid json")
        self.assertIsNone(result)

    def test_parse_auth_reply(self) -> None:
        """测试解析认证回复"""
        data = {"code": 0}
        body = json.dumps(data).encode()

        result = BilibiliProtocol.parse_auth_reply(body)
        self.assertIsNotNone(result)
        self.assertEqual(result["code"], 0)


class TestPacketHeader(unittest.TestCase):
    """测试数据包头部"""

    def test_to_bytes(self) -> None:
        from src.core.protocol import PacketHeader

        header = PacketHeader(
            packet_len=32,
            header_len=16,
            protocol_ver=0,
            operation=7,
            sequence=1,
        )
        data = header.to_bytes()
        self.assertEqual(len(data), 16)

        packet_len, header_len, proto_ver, operation, seq = struct.unpack_from(
            ">IHHII", data, 0
        )
        self.assertEqual(packet_len, 32)
        self.assertEqual(header_len, 16)
        self.assertEqual(proto_ver, 0)
        self.assertEqual(operation, 7)
        self.assertEqual(seq, 1)


if __name__ == "__main__":
    unittest.main()
