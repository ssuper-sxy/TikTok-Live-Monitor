"""Console output for the live monitor."""

from __future__ import annotations

import os
import sys
from datetime import datetime

from tiktok_live_monitor.util import format_duration

_COLORS = {
    "reset": "\033[0m",
    "dim": "\033[2m",
    "red": "\033[31m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "blue": "\033[34m",
    "magenta": "\033[35m",
    "cyan": "\033[36m",
    "gray": "\033[90m",
}

_TAG_COLOR = {
    "在线": "cyan",
    "评论": "reset",
    "礼物": "yellow",
    "点赞": "magenta",
    "关注": "green",
    "分享": "blue",
    "进入": "gray",
    "信息": "cyan",
    "错误": "red",
    "统计": "dim",
}


def ansi_supported() -> bool:
    if os.name != "nt":
        return True
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)
        mode = ctypes.c_uint()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)) == 0:
            return False
        enable_virtual_terminal = 0x0004
        return kernel32.SetConsoleMode(handle, mode.value | enable_virtual_terminal) != 0
    except (AttributeError, OSError):
        return False


class Display:
    def __init__(self, *, color: bool, quiet: bool) -> None:
        self.quiet = quiet
        self.color = color and ansi_supported()

    def event(self, tag: str, text: str) -> None:
        if self.quiet:
            return
        self._write(tag, text)

    def viewers(self, count: int, peak: int) -> None:
        self._write("在线", f"{count:,} 人（峰值 {peak:,}）")

    def info(self, text: str) -> None:
        self._write("信息", text)

    def error(self, text: str) -> None:
        self._write("错误", text, stream=sys.stderr)

    def summary(self, snapshot: dict[str, object], *, interim: bool = False) -> None:
        title = "本场统计" if interim else "监控结束"
        lines = [
            f"账号        @{snapshot['unique_id']}",
            f"房间        {_room_line(snapshot)}",
            f"在线        {snapshot['viewers']:,} 人（峰值 {snapshot['peak_viewers']:,}）",
            f"评论        {snapshot['comments']:,} 条，互动用户 {snapshot['unique_users']:,} 人",
            (
                f"点赞        本场计入 {snapshot['likes_reported']:,}，"
                f"房间累计 {snapshot['like_room_total']:,}"
            ),
            (
                f"礼物        {snapshot['gifts']:,} 次，"
                f"{snapshot['gift_pieces']:,} 个，标价 {snapshot['diamonds']:,} 钻石"
            ),
            f"关注        {snapshot['follows']:,}",
            f"分享        {snapshot['shares']:,}",
            f"进入事件    {snapshot['joins']:,}",
            f"已连接      {format_duration(int(snapshot['duration_seconds']))}",
        ]
        self._write("统计", title)
        for line in lines:
            self._write("统计", line)

    def _write(self, tag: str, text: str, stream=None) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        target = stream or sys.stdout
        if self.color:
            color = _COLORS[_TAG_COLOR.get(tag, "reset")]
            reset = _COLORS["reset"]
            rendered = f"{_COLORS['dim']}[{stamp}]{reset} {color}{tag:<4}{reset} {text}"
        else:
            rendered = f"[{stamp}] {tag:<4} {text}"
        print(rendered, file=target, flush=True)


def _room_line(snapshot: dict[str, object]) -> str:
    room_id = snapshot.get("room_id") or "-"
    title = snapshot.get("room_title")
    if title:
        return f"{room_id}  {title}"
    return str(room_id)
