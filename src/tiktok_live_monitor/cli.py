"""Command-line entry for the public live monitor."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from tiktok_live_monitor import __version__
from tiktok_live_monitor.util import normalize_unique_id


@dataclass(frozen=True)
class Config:
    unique_id: str
    log_path: Path | None
    summary_path: Path | None
    wait: bool
    interval: float
    stats_every: float
    show_comments: bool
    show_likes: bool
    show_gifts: bool
    show_follows: bool
    show_shares: bool
    show_joins: bool
    quiet: bool
    color: bool
    proxy: str | None
    sign_api_key: str | None


def parse_args(argv: list[str] | None = None) -> Config:
    parser = argparse.ArgumentParser(
        prog="tiktok-live-monitor",
        description="监控公开 TikTok 直播间的在线人数和互动。不需要登录。",
    )
    parser.add_argument("username", help="用户名、@用户名，或直播/主页链接")
    parser.add_argument("--log", type=Path, help="把事件追加写入 JSONL 文件")
    parser.add_argument("--summary", type=Path, help="结束时把本场统计写入 JSON 文件")
    parser.add_argument("--wait", action="store_true", help="未开播或断开后继续等待")
    parser.add_argument(
        "--interval",
        type=_at_least_five,
        default=30,
        help="等待或重连的间隔秒数，最少 5，默认 30",
    )
    parser.add_argument(
        "--stats-every",
        type=_non_negative,
        default=60,
        help="每隔多少秒打印一次统计，0 表示只在结束时打印，默认 60",
    )
    parser.add_argument("--no-comments", action="store_true", help="不在终端打印评论")
    parser.add_argument("--no-likes", action="store_true", help="不在终端打印点赞")
    parser.add_argument("--no-gifts", action="store_true", help="不在终端打印礼物")
    parser.add_argument("--no-follows", action="store_true", help="不在终端打印关注")
    parser.add_argument("--no-shares", action="store_true", help="不在终端打印分享")
    parser.add_argument("--no-joins", action="store_true", help="不在终端打印进入事件")
    parser.add_argument("--quiet", action="store_true", help="只打印在线人数、统计和错误")
    parser.add_argument("--no-color", action="store_true", help="关闭彩色输出")
    parser.add_argument(
        "--proxy",
        type=_proxy_url,
        help="同时用于网页请求和 WebSocket 的代理，例如 http://127.0.0.1:7890 或 socks5://127.0.0.1:7890",
    )
    parser.add_argument(
        "--sign-api-key",
        help="可选的签名服务密钥。未提供时读取环境变量 TIKTOK_SIGN_API_KEY",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)
    try:
        unique_id = normalize_unique_id(args.username)
    except ValueError:
        parser.error(f"无法识别的用户名: {args.username}")
    sign_api_key = args.sign_api_key or os.environ.get("TIKTOK_SIGN_API_KEY") or None
    return Config(
        unique_id=unique_id,
        log_path=args.log,
        summary_path=args.summary,
        wait=args.wait,
        interval=args.interval,
        stats_every=args.stats_every,
        show_comments=not args.no_comments,
        show_likes=not args.no_likes,
        show_gifts=not args.no_gifts,
        show_follows=not args.no_follows,
        show_shares=not args.no_shares,
        show_joins=not args.no_joins,
        quiet=args.quiet,
        color=not args.no_color and sys.stdout.isatty(),
        proxy=args.proxy,
        sign_api_key=sign_api_key,
    )


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    config = parse_args(argv)
    try:
        from tiktok_live_monitor.monitor import Monitor
    except ImportError as exc:
        print(exc, file=sys.stderr)
        return 1
    monitor = Monitor(config)
    try:
        return asyncio.run(monitor.run())
    except KeyboardInterrupt:
        return 130


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            continue


def _at_least_five(value: str) -> float:
    number = float(value)
    if number < 5:
        raise argparse.ArgumentTypeError("间隔不能小于 5 秒")
    return number


def _non_negative(value: str) -> float:
    number = float(value)
    if number < 0:
        raise argparse.ArgumentTypeError("不能为负数")
    return number


def _proxy_url(value: str) -> str:
    if not value.startswith(("http://", "socks5://", "socks4://")):
        raise argparse.ArgumentTypeError("代理需要以 http://、socks5:// 或 socks4:// 开头")
    return value
