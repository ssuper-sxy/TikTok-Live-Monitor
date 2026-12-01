"""Connect to a public TikTok LIVE room and record audience activity."""

from __future__ import annotations

import asyncio
import contextlib

from tiktok_live_monitor.display import Display
from tiktok_live_monitor.jsonlog import JsonlLog, write_summary
from tiktok_live_monitor.stats import Session
from tiktok_live_monitor.util import room_title, user_parts

try:
    from TikTokLive import TikTokLiveClient
    from TikTokLive.client.errors import (
        SignatureRateLimitError,
        UserNotFoundError,
        UserOfflineError,
        WebcastBlockedError,
    )
    from TikTokLive.events import (
        CommentEvent,
        ConnectEvent,
        DisconnectEvent,
        FollowEvent,
        GiftEvent,
        JoinEvent,
        LikeEvent,
        LiveEndEvent,
        RoomUserSeqEvent,
        ShareEvent,
    )
    from websockets.exceptions import ConnectionClosedError
except ImportError as exc:  # pragma: no cover - exercised only without the dependency
    raise ImportError(
        "缺少依赖 TikTokLive。请先执行: pip install -r requirements.txt"
    ) from exc


class Monitor:
    def __init__(self, config) -> None:
        self.config = config
        self.stats = Session(config.unique_id)
        self.display = Display(color=config.color, quiet=config.quiet)
        self.log = JsonlLog(config.log_path)
        self._client: TikTokLiveClient | None = None
        self._live_ended = False
        self._finished = False

    async def run(self) -> int:
        pulse: asyncio.Task | None = None
        try:
            self._client = self._build_client()
            self._bind(self._client)
            if self.config.stats_every > 0:
                pulse = asyncio.create_task(self._stats_pulse())
            return await self._loop()
        finally:
            if pulse is not None:
                pulse.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await pulse
            self._finish()

    def _build_client(self) -> TikTokLiveClient:
        kwargs: dict = {}
        if self.config.proxy:
            from httpx import Proxy

            proxy = Proxy(self.config.proxy)
            kwargs["web_proxy"] = proxy
            kwargs["ws_proxy"] = proxy
        if self.config.sign_api_key:
            kwargs["web_kwargs"] = {
                "signer_kwargs": {"sign_api_key": self.config.sign_api_key}
            }
        return TikTokLiveClient(f"@{self.config.unique_id}", **kwargs)

    def _bind(self, client: TikTokLiveClient) -> None:
        client.add_listener(ConnectEvent, self._on_connect)
        client.add_listener(DisconnectEvent, self._on_disconnect)
        client.add_listener(LiveEndEvent, self._on_live_end)
        client.add_listener(RoomUserSeqEvent, self._on_viewers)
        client.add_listener(CommentEvent, self._on_comment)
        client.add_listener(LikeEvent, self._on_like)
        client.add_listener(GiftEvent, self._on_gift)
        client.add_listener(FollowEvent, self._on_follow)
        client.add_listener(ShareEvent, self._on_share)
        client.add_listener(JoinEvent, self._on_join)

    async def _loop(self) -> int:
        assert self._client is not None
        while True:
            try:
                live = await self._client.is_live()
            except UserNotFoundError as exc:
                target = getattr(exc, "unique_id", None) or self.config.unique_id
                self.display.error(f"找不到可直播的账号: @{target}")
                return 2
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.display.error(f"查询开播状态失败: {exc}")
                if not self.config.wait:
                    return 1
                await asyncio.sleep(self.config.interval)
                continue

            if not live:
                if not self.config.wait:
                    self.display.error(f"@{self.config.unique_id} 当前没有在直播")
                    return 3
                self.display.info(
                    f"@{self.config.unique_id} 未开播，{int(self.config.interval)} 秒后重新检查"
                )
                await asyncio.sleep(self.config.interval)
                continue

            self._live_ended = False
            try:
                await self._client.connect(fetch_room_info=True, fetch_live_check=True)
            except UserOfflineError:
                if not self.config.wait:
                    self.display.error(f"@{self.config.unique_id} 当前没有在直播")
                    return 3
            except SignatureRateLimitError as exc:
                delay = float(getattr(exc, "retry_after", None) or self.config.interval)
                self.display.error(f"签名服务限流，请 {int(delay)} 秒后再试")
                if not self.config.wait:
                    return 1
                await asyncio.sleep(max(delay, self.config.interval))
                continue
            except WebcastBlockedError as exc:
                self.display.error(f"直播连接被拒绝: {exc}")
                return 4
            except ConnectionClosedError as exc:
                self.display.error(f"连接异常关闭: {exc}")
                if not self.config.wait:
                    return 1
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.display.error(f"连接失败: {exc}")
                if not self.config.wait:
                    return 1
            else:
                if not self.config.wait:
                    return 0

            await asyncio.sleep(self.config.interval)

    async def _stats_pulse(self) -> None:
        while True:
            await asyncio.sleep(self.config.stats_every)
            if self.stats.connected_at is not None and self.stats.ended_at is None:
                self.display.summary(self.stats.snapshot(), interim=True)

    def _finish(self) -> None:
        if self._finished:
            return
        self._finished = True
        self.stats.mark_ended()
        snapshot = self.stats.snapshot()
        if self.stats.connected_at is not None:
            self.display.summary(snapshot)
        try:
            write_summary(self.config.summary_path, snapshot)
        finally:
            self.log.close()

    async def _on_connect(self, event: ConnectEvent) -> None:
        room_id = str(getattr(event, "room_id", None) or getattr(self._client, "room_id", "") or "")
        title = room_title(getattr(self._client, "room_info", None))
        self.stats.mark_connected(room_id or None, title)
        detail = f"已连接 @{self.config.unique_id}"
        if room_id:
            detail += f"，房间 {room_id}"
        if title:
            detail += f"，{title}"
        self.display.info(detail)
        self.log.write(
            {
                "type": "connect",
                "unique_id": self.config.unique_id,
                "room_id": room_id or None,
                "room_title": title,
            }
        )

    async def _on_disconnect(self, _event: DisconnectEvent) -> None:
        if not self._live_ended:
            self.display.info("连接已断开")
        self.log.write({"type": "disconnect", "live_ended": self._live_ended})

    async def _on_live_end(self, event: LiveEndEvent) -> None:
        self._live_ended = True
        action = getattr(getattr(event, "action", None), "name", None) or "ENDED"
        self.display.info(f"直播已结束（{action}）")
        self.log.write({"type": "live_end", "action": action})

    async def _on_viewers(self, event: RoomUserSeqEvent) -> None:
        total = int(getattr(event, "total", 0) or 0)
        if not self.stats.record_viewers(total):
            return
        self.display.viewers(self.stats.viewers, self.stats.peak_viewers)
        self.log.write(
            {
                "type": "viewers",
                "count": self.stats.viewers,
                "peak": self.stats.peak_viewers,
            }
        )

    async def _on_comment(self, event: CommentEvent) -> None:
        label, key = user_parts(getattr(event, "user", None))
        text = getattr(event, "content", None) or getattr(event, "comment", None) or ""
        text = " ".join(str(text).split())
        if not text:
            return
        self.stats.record_comment(key)
        if self.config.show_comments:
            self.display.event("评论", f"{label}: {text}")
        self.log.write({"type": "comment", "user": label, "user_id": key, "text": text})

    async def _on_like(self, event: LikeEvent) -> None:
        label, key = user_parts(getattr(event, "user", None))
        count = int(getattr(event, "count", 0) or 0)
        total = getattr(event, "total", None)
        room_total = int(total) if total is not None else None
        self.stats.record_like(count, room_total, key)
        if self.config.show_likes:
            shown_total = room_total if room_total is not None else self.stats.like_room_total
            self.display.event("点赞", f"{label} +{count}（房间累计 {shown_total:,}）")
        self.log.write(
            {
                "type": "like",
                "user": label,
                "user_id": key,
                "count": count,
                "room_total": room_total,
            }
        )

    async def _on_gift(self, event: GiftEvent) -> None:
        label, key = user_parts(getattr(event, "user", None))
        gift = getattr(event, "gift", None)
        name = getattr(gift, "name", None) if gift is not None else None
        if not name:
            name = f"礼物 {getattr(event, 'gift_id', '?')}"
        diamond_count = int(getattr(gift, "diamond_count", 0) or 0) if gift is not None else 0
        repeat_count = int(getattr(event, "repeat_count", 0) or 0)
        streaking = bool(getattr(event, "streaking", False))
        if not self.stats.record_gift(
            streaking=streaking,
            repeat_count=repeat_count,
            diamond_count=diamond_count,
            key=key,
        ):
            return
        diamonds = repeat_count * diamond_count
        if self.config.show_gifts:
            self.display.event("礼物", f"{label} 送出 {repeat_count} × {name}（{diamonds} 钻石）")
        self.log.write(
            {
                "type": "gift",
                "user": label,
                "user_id": key,
                "gift": str(name),
                "repeat_count": repeat_count,
                "diamond_count": diamond_count,
                "diamonds": diamonds,
            }
        )

    async def _on_follow(self, event: FollowEvent) -> None:
        label, key = user_parts(getattr(event, "user", None))
        self.stats.record_follow(key)
        if self.config.show_follows:
            self.display.event("关注", f"{label} 关注了主播")
        self.log.write({"type": "follow", "user": label, "user_id": key})

    async def _on_share(self, event: ShareEvent) -> None:
        label, key = user_parts(getattr(event, "user", None))
        self.stats.record_share(key)
        joined = getattr(event, "users_joined", None)
        if self.config.show_shares:
            extra = f"，带来 {joined} 位观众" if joined else ""
            self.display.event("分享", f"{label} 分享了直播间{extra}")
        self.log.write({"type": "share", "user": label, "user_id": key, "users_joined": joined})

    async def _on_join(self, event: JoinEvent) -> None:
        label, key = user_parts(getattr(event, "user", None))
        self.stats.record_join(key)
        if self.config.show_joins:
            self.display.event("进入", f"{label} 进入直播间")
        self.log.write({"type": "join", "user": label, "user_id": key})
