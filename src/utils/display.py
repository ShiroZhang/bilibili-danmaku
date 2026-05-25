"""终端显示模块

使用 rich 库实现彩色格式化输出。
"""

from __future__ import annotations

import sys
from datetime import datetime

from rich.console import Console
from rich.text import Text

from ..models.messages import (
    DanmakuMessage,
    EnterMessage,
    FollowMessage,
    GiftMessage,
    LiveMessage,
    MessageType,
    SuperChatMessage,
)
from .config import DisplayConfig


class Display:
    """终端显示控制器"""

    # 颜色映射
    COLORS = {
        MessageType.DANMAKU: "white",
        MessageType.GIFT: "yellow",
        MessageType.SUPER_CHAT: "red",
        MessageType.ENTER: "dim",
        MessageType.FOLLOW: "green",
        MessageType.LIVE_START: "bold cyan",
        MessageType.LIVE_END: "bold red",
        MessageType.WARNING: "bold red",
        MessageType.CUT_OFF: "bold red",
    }

    BADGE_COLORS = [
        "dim",          # 0-5
        "green",        # 6-10
        "cyan",         # 11-15
        "blue",         # 16-20
        "magenta",      # 21+
    ]

    def __init__(self, config: DisplayConfig):
        self._config = config
        self._console = Console(
            color_system="auto" if config.colorize else None,
            force_terminal=True,
        )

    def _get_badge_color(self, level: int) -> str:
        """根据勋章等级返回颜色"""
        idx = min(level // 5, len(self.BADGE_COLORS) - 1)
        return self.BADGE_COLORS[idx]

    def _format_badge(self, name: str, level: int) -> Text:
        """格式化粉丝勋章"""
        if not name:
            return Text()
        color = self._get_badge_color(level)
        return Text(f" [{name}|{level}] ", style=color)

    def _format_user_level(self, level: int) -> Text:
        """格式化用户等级"""
        if level <= 0:
            return Text()
        return Text(f" UL{level} ", style="dim cyan")

    def display(self, msg: LiveMessage) -> None:
        """显示消息"""
        if not self._should_display(msg.msg_type):
            return

        match msg:
            case DanmakuMessage():
                self._show_danmaku(msg)
            case GiftMessage():
                self._show_gift(msg)
            case SuperChatMessage():
                self._show_super_chat(msg)
            case EnterMessage():
                self._show_enter(msg)
            case FollowMessage():
                self._show_follow(msg)
            case _:
                self._show_generic(msg)

    def _should_display(self, msg_type: MessageType) -> bool:
        """判断是否应显示该类型消息"""
        match msg_type:
            case MessageType.DANMAKU:
                return self._config.show_danmaku
            case MessageType.GIFT:
                return self._config.show_gift
            case MessageType.ENTER:
                return self._config.show_enter
            case MessageType.FOLLOW:
                return self._config.show_follow
            case MessageType.SUPER_CHAT:
                return self._config.show_super_chat
            case _:
                return True

    @staticmethod
    def _display_width(s: str) -> int:
        """计算字符串的终端显示宽度（CJK字符占2列）"""
        import unicodedata
        w = 0
        for ch in s:
            if unicodedata.east_asian_width(ch) in ("W", "F"):
                w += 2
            else:
                w += 1
        return w

    def _show_danmaku(self, msg: DanmakuMessage) -> None:
        """显示弹幕（固定宽度对齐）"""
        # 构建用户信息
        user = Text()
        if msg.badge_name:
            user.append(f"{msg.badge_name}|{msg.badge_level}", style="dim")
            user.append(" ")
        user.append(msg.username, style="bold green")
        if msg.user_level > 0:
            user.append(f" {msg.user_level}", style="dim cyan")

        # 用户信息固定占 34 列（按终端显示宽度补空格）
        user_w = self._display_width(user.plain)
        pad = max(0, 34 - user_w)

        text = Text()
        text.append(f"[{msg.time_str}]", style="dim")
        text.append(" ")
        text.append_text(user)
        text.append(" " * pad)
        text.append("│ ", style="dim cyan")
        text.append(msg.content, style="white")
        self._console.print(text)

    def _show_gift(self, msg: GiftMessage) -> None:
        """显示礼物"""
        text = Text()
        text.append(f"[{msg.time_str}] ", style="dim")
        text.append("礼物 ", style="yellow bold")
        text.append(f"{msg.username}", style="bold")
        text.append(f" 赠送 ", style="dim")
        text.append(f"{msg.gift_name}", style="bold yellow")
        text.append(f" x{msg.gift_count}", style="yellow")

        # 显示价值
        if msg.coin_type == "gold":
            total = msg.price * msg.gift_count
            text.append(f"  (￥{total / 1000:.1f})", style="dim yellow")

        self._console.print(text)

    def _show_super_chat(self, msg: SuperChatMessage) -> None:
        """显示SC"""
        text = Text()
        text.append(f"[{msg.time_str}] ", style="dim")
        text.append("SC ", style="red bold")
        text.append(f" ￥{msg.price} ", style="bold red")
        text.append(f"{msg.username}", style="bold")
        text.append(f" {msg.content}", style="bold white")
        self._console.print(text)

    def _show_enter(self, msg: EnterMessage) -> None:
        """显示进场"""
        text = Text()
        text.append(f"[{msg.time_str}] ", style="dim")
        text.append("进入 ", style="dim green")
        text.append(f"{msg.username} 进入直播间", style="dim")
        self._console.print(text)

    def _show_follow(self, msg: FollowMessage) -> None:
        """显示关注"""
        text = Text()
        text.append(f"[{msg.time_str}] ", style="dim")
        text.append("关注 ", style="green bold")
        text.append(f"{msg.username}", style="bold")
        text.append(" 关注了主播", style="green")
        self._console.print(text)

    def _show_generic(self, msg: LiveMessage) -> None:
        """显示通用消息"""
        color = self.COLORS.get(msg.msg_type, "white")
        text = Text()
        text.append(f"[{msg.time_str}] ", style="dim")
        text.append(f"{msg.msg_type.name} ", style=color)
        text.append(str(msg.raw.get("cmd", "")), style="dim")
        self._console.print(text)

    def print_banner(self, room_id: int) -> None:
        """显示启动横幅"""
        banner = f"""
[bold cyan]╔══════════════════════════════════════════════╗
║       B站直播弹幕抓取工具 v1.0.0              ║
╚══════════════════════════════════════════════╝[/bold cyan]
[dim]直播间: {room_id}[/dim]
[dim]时间:   {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}[/dim]
[dim]状态:   连接中...[/dim]
"""
        self._console.print(banner)

    def print_connected(self) -> None:
        """显示连接成功"""
        self._console.print("[bold green]✓ 已连接，开始接收弹幕...[/bold green]")

    def print_disconnected(self, reason: str = "") -> None:
        """显示断开连接"""
        self._console.print(f"[bold red]✗ 连接断开 {reason}[/bold red]")

    def print_reconnecting(self, attempt: int, max_retries: int, delay: float) -> None:
        """显示重连中"""
        self._console.print(
            f"[yellow]⟳ 重连中 ({attempt}/{max_retries})，等待 {delay:.1f}s...[/yellow]"
        )

    def print_error(self, error: str) -> None:
        """显示错误"""
        self._console.print(f"[bold red]✗ 错误: {error}[/bold red]")

    def print_report(self, report: str) -> None:
        """显示统计报告"""
        self._console.print("\n" + "=" * 50)
        self._console.print(report)
        self._console.print("=" * 50 + "\n")
