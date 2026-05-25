"""B站直播弹幕协议处理

协议格式:
┌──────────┬──────────┬──────────┬──────────┬──────────┬──────────┐
│ Header   │ Header   │ Header   │ Header   │ Protocol │ Operation│
│ (4 bytes)│ (4 bytes)│ (4 bytes)│ (4 bytes)│ (2 bytes)│ (4 bytes)│
│ PacketLen│ HeaderLen│ Ver      │ Opcode   │          │          │
└──────────┴──────────┴──────────┴──────────┴──────────┴──────────┘
┌──────────┬───────────────────────────────────────────────────────┐
│ Sequence │ Body                                                  │
│ (4 bytes)│ (variable)                                            │
└──────────┴───────────────────────────────────────────────────────┘

协议版本:
  0 - Raw JSON
  2 - zlib 压缩
  3 - Brotli 压缩

操作码:
  2  - HEARTBEAT (心跳)
  5  - NOTIFICATION (通知/弹幕)
  7  - ROOM_AUTH (房间认证)
  8  - AUTH_REPLY (认证回复)
"""

from __future__ import annotations

import json
import struct
import zlib
from dataclasses import dataclass
from enum import IntEnum
from typing import Any, Generator

import brotli  # 需要额外安装

HEADER_SIZE = 16
MAX_PACKET_SIZE = 10 * 1024 * 1024  # 10MB


class Operation(IntEnum):
    """操作码"""
    HEARTBEAT = 2
    NOTIFICATION = 5
    ROOM_AUTH = 7
    AUTH_REPLY = 8


class ProtocolVersion(IntEnum):
    """协议版本"""
    RAW = 0
    ZLIB = 2
    BROTLI = 3


@dataclass(frozen=True, slots=True)
class PacketHeader:
    """数据包头部"""
    packet_len: int
    header_len: int
    protocol_ver: int
    operation: int
    sequence: int

    def to_bytes(self) -> bytes:
        return struct.pack(
            ">IHHII",
            self.packet_len,
            self.header_len,
            self.protocol_ver,
            self.operation,
            self.sequence,
        )


class BilibiliProtocol:
    """B站弹幕协议编解码器"""

    @staticmethod
    def encode(operation: Operation, body: dict | None = None, sequence: int = 1) -> bytes:
        """编码数据包"""
        body_bytes = json.dumps(body or {}, separators=(",", ":")).encode("utf-8")
        header = PacketHeader(
            packet_len=HEADER_SIZE + len(body_bytes),
            header_len=HEADER_SIZE,
            protocol_ver=ProtocolVersion.RAW,
            operation=operation,
            sequence=sequence,
        )
        return header.to_bytes() + body_bytes

    @staticmethod
    def encode_auth(room_id: int, uid: int = 0, token: str = "") -> bytes:
        """编码认证包"""
        body = {
            "uid": uid,
            "roomid": room_id,
            "protover": 3,
            "platform": "web",
            "type": 2,
            "key": token,
        }
        return BilibiliProtocol.encode(Operation.ROOM_AUTH, body)

    @staticmethod
    def encode_heartbeat() -> bytes:
        """编码心跳包"""
        return BilibiliProtocol.encode(Operation.HEARTBEAT, {"ts": 0})

    @staticmethod
    def decode(data: bytes) -> Generator[dict[str, Any], None, None]:
        """解码数据包，可能包含多个包"""
        offset = 0
        while offset < len(data):
            if len(data) - offset < HEADER_SIZE:
                break

            packet_len, header_len, proto_ver, operation, sequence = struct.unpack_from(
                ">IHHII", data, offset
            )

            if packet_len < HEADER_SIZE or packet_len > MAX_PACKET_SIZE:
                break

            body = data[offset + header_len : offset + packet_len]

            # 处理压缩
            if proto_ver == ProtocolVersion.ZLIB:
                try:
                    body = zlib.decompress(body)
                    yield from BilibiliProtocol.decode(body)
                except zlib.error:
                    pass
            elif proto_ver == ProtocolVersion.BROTLI:
                try:
                    body = brotli.decompress(body)
                    yield from BilibiliProtocol.decode(body)
                except brotli.error:
                    pass
            else:
                yield {
                    "operation": operation,
                    "sequence": sequence,
                    "body": body,
                }

            offset += packet_len

    @staticmethod
    def parse_notification(body: bytes) -> dict[str, Any] | None:
        """解析通知消息（JSON）"""
        try:
            return json.loads(body.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None

    @staticmethod
    def parse_auth_reply(body: bytes) -> dict[str, Any] | None:
        """解析认证回复"""
        try:
            return json.loads(body.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None

