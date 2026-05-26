"""统计分析模块

实时统计弹幕数据，生成分析报告。
"""

from __future__ import annotations

import time
from collections import Counter, deque
from dataclasses import dataclass, field

import jieba

from ..models.messages import (
    DanmakuMessage,
    GiftMessage,
    LiveMessage,
    SuperChatMessage,
)

# 停用词：标点、语气词、高频无意义字符
_STOP_WORDS: set[str] = {
    "", " ", "的", "了", "是", "我", "你", "他", "她", "它", "们",
    "这", "那", "在", "不", "就", "也", "都", "还", "要", "会",
    "有", "和", "很", "好", "吧", "吗", "呢", "啊", "哦", "嗯",
    "哈", "呀", "呵", "嘿", "嘛", "啦", "噢", "？", "！", "。",
    "，", "、", "；", "：", "…", "!", "?", ".", ",",
}


@dataclass
class TimeWindowStats:
    """时间窗口统计"""
    start_time: float = field(default_factory=time.time)
    danmaku_count: int = 0
    gift_count: int = 0
    gift_value: int = 0      # 金瓜子
    sc_count: int = 0
    sc_value: int = 0         # 元
    unique_users: set[int] = field(default_factory=set)

    @property
    def duration(self) -> float:
        return time.time() - self.start_time

    @property
    def danmaku_rate(self) -> float:
        """弹幕速率 (条/分钟)"""
        dur = self.duration
        if dur <= 0:
            return 0
        return self.danmaku_count / dur * 60


class StatsAnalyzer:
    """弹幕统计分析器"""

    def __init__(self, top_users: int = 10, word_cloud: bool = True):
        self._top_users = top_users
        self._word_cloud = word_cloud

        # 总体统计
        self._total_danmaku = 0
        self._total_gifts = 0
        self._total_gift_value = 0
        self._total_sc = 0
        self._total_sc_value = 0
        self._start_time = time.time()

        # 用户统计
        self._user_danmaku: Counter[int] = Counter()     # uid -> 弹幕数
        self._user_gift_value: Counter[int] = Counter()  # uid -> 礼物价值
        self._user_names: dict[int, str] = {}            # uid -> 用户名

        # 词频统计
        self._word_counter: Counter[str] = Counter()

        # 礼物统计
        self._gift_counter: Counter[str] = Counter()     # gift_name -> 数量

        # 时间窗口
        self._window = TimeWindowStats()

        # 每分钟弹幕数 (滑动窗口)
        self._danmaku_times: deque[float] = deque()


    def update(self, msg: LiveMessage) -> None:
        """更新统计"""
        match msg:
            case DanmakuMessage():
                self._on_danmaku(msg)
            case GiftMessage():
                self._on_gift(msg)
            case SuperChatMessage():
                self._on_sc(msg)

    def _on_danmaku(self, msg: DanmakuMessage) -> None:
        """处理弹幕"""
        self._total_danmaku += 1
        self._window.danmaku_count += 1
        self._window.unique_users.add(msg.uid)

        self._user_danmaku[msg.uid] += 1
        self._user_names[msg.uid] = msg.username

        now = time.time()
        self._danmaku_times.append(now)
        # 主动清理过期时间戳，避免列表无限增长
        cutoff = now - 60
        while self._danmaku_times and self._danmaku_times[0] < cutoff:
            self._danmaku_times.popleft()

        # 词频统计
        if self._word_cloud:
            self._update_word_freq(msg.content)

    def _on_gift(self, msg: GiftMessage) -> None:
        """处理礼物"""
        self._total_gifts += msg.gift_count
        value = msg.price * msg.gift_count
        self._total_gift_value += value
        self._window.gift_count += msg.gift_count
        self._window.gift_value += value

        self._user_gift_value[msg.uid] += value
        self._user_names[msg.uid] = msg.username
        self._gift_counter[msg.gift_name] += msg.gift_count

    def _on_sc(self, msg: SuperChatMessage) -> None:
        """处理SC"""
        self._total_sc += 1
        self._total_sc_value += msg.price
        self._window.sc_count += 1
        self._window.sc_value += msg.price

    def _update_word_freq(self, content: str) -> None:
        """更新词频（jieba 中文分词）"""
        content = content.strip()
        if len(content) < 2:
            return
        for word in jieba.cut(content):
            word = word.strip()
            if len(word) >= 2 and word not in _STOP_WORDS:
                self._word_counter[word] += 1

    def _clean_old_times(self) -> None:
        """清理超过60秒的弹幕时间戳（兜底，_on_danmaku 已主动清理）"""
        cutoff = time.time() - 60
        while self._danmaku_times and self._danmaku_times[0] < cutoff:
            self._danmaku_times.popleft()

    @property
    def current_rate(self) -> float:
        """当前弹幕速率 (条/分钟)"""
        self._clean_old_times()
        return len(self._danmaku_times)

    @property
    def total_duration(self) -> float:
        """总运行时长(秒)"""
        return time.time() - self._start_time

    def get_top_users(self) -> list[tuple[str, int]]:
        """获取活跃用户Top N"""
        result = []
        for uid, count in self._user_danmaku.most_common(self._top_users):
            name = self._user_names.get(uid, str(uid))
            result.append((name, count))
        return result

    def get_top_gift_users(self) -> list[tuple[str, int]]:
        """获取送礼用户Top N"""
        result = []
        for uid, value in self._user_gift_value.most_common(self._top_users):
            name = self._user_names.get(uid, str(uid))
            result.append((name, value))
        return result

    def get_top_words(self, n: int = 20) -> list[tuple[str, int]]:
        """获取高频词Top N"""
        return self._word_counter.most_common(n)

    def get_top_gifts(self, n: int = 10) -> list[tuple[str, int]]:
        """获取热门礼物Top N"""
        return self._gift_counter.most_common(n)

    def generate_report(self) -> str:
        """生成统计报告"""
        duration = self.total_duration
        hours = int(duration // 3600)
        minutes = int((duration % 3600) // 60)
        seconds = int(duration % 60)

        lines = [
            "┌─────────────── 统计报告 ───────────────┐",
            f"│ 运行时长:  {hours:02d}:{minutes:02d}:{seconds:02d}",
            f"│ 弹幕总数:  {self._total_danmaku}",
            f"│ 当前速率:  {self.current_rate} 条/分钟",
            f"│ 礼物总数:  {self._total_gifts}  (￥{self._total_gift_value / 1000:.1f})",
            f"│ SC  总数:  {self._total_sc}  (￥{self._total_sc_value})",
            "├─────────── 活跃用户 Top ───────────────┤",
        ]

        for i, (name, count) in enumerate(self.get_top_users(), 1):
            lines.append(f"│ {i:2d}. {name:<16s} {count:>6d} 条")

        if self._gift_counter:
            lines.append("├─────────── 热门礼物 Top ───────────────┤")
            for i, (name, count) in enumerate(self.get_top_gifts(), 1):
                lines.append(f"│ {i:2d}. {name:<16s} x{count}")

        if self._word_cloud and self._word_counter:
            lines.append("├─────────── 高频词汇 Top ───────────────┤")
            for i, (word, count) in enumerate(self.get_top_words(10), 1):
                lines.append(f"│ {i:2d}. {word:<12s} {count:>6d} 次")

        lines.append("└────────────────────────────────────────┘")
        return "\n".join(lines)

    def reset_window(self) -> None:
        """重置时间窗口"""
        self._window = TimeWindowStats()
