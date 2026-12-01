"""In-memory counters for one monitoring session."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Session:
    unique_id: str
    room_id: str | None = None
    room_title: str | None = None
    started_at: datetime = field(default_factory=_utcnow)
    connected_at: datetime | None = None
    ended_at: datetime | None = None
    viewers: int = 0
    peak_viewers: int = 0
    comments: int = 0
    likes_reported: int = 0
    like_events: int = 0
    like_room_total: int = 0
    gifts: int = 0
    gift_pieces: int = 0
    diamonds: int = 0
    follows: int = 0
    shares: int = 0
    joins: int = 0
    _users: set[str] = field(default_factory=set)

    def mark_connected(self, room_id: str | None, title: str | None) -> None:
        self.connected_at = self.connected_at or _utcnow()
        if room_id:
            self.room_id = room_id
        if title:
            self.room_title = title

    def mark_ended(self) -> None:
        self.ended_at = self.ended_at or _utcnow()

    def note_user(self, key: str | None) -> None:
        if key:
            self._users.add(key)

    @property
    def unique_users(self) -> int:
        return len(self._users)

    def record_viewers(self, total: int) -> bool:
        total = max(int(total), 0)
        changed = total != self.viewers
        self.viewers = total
        if total > self.peak_viewers:
            self.peak_viewers = total
        return changed

    def record_comment(self, key: str | None) -> None:
        self.comments += 1
        self.note_user(key)

    def record_like(self, count: int, total: int | None, key: str | None) -> None:
        self.like_events += 1
        self.likes_reported += max(int(count), 0)
        if total is not None:
            self.like_room_total = max(self.like_room_total, int(total))
        self.note_user(key)

    def record_gift(
        self,
        *,
        streaking: bool,
        repeat_count: int,
        diamond_count: int,
        key: str | None,
    ) -> bool:
        """Count a gift once, when its streak finishes.

        Intermediate streak updates return False so callers can skip them.
        Diamond totals use TikTok's listed price, not creator payout.
        """
        if streaking:
            return False
        pieces = max(int(repeat_count), 0)
        self.gifts += 1
        self.gift_pieces += pieces
        self.diamonds += pieces * max(int(diamond_count), 0)
        self.note_user(key)
        return True

    def record_follow(self, key: str | None) -> None:
        self.follows += 1
        self.note_user(key)

    def record_share(self, key: str | None) -> None:
        self.shares += 1
        self.note_user(key)

    def record_join(self, key: str | None) -> None:
        self.joins += 1
        self.note_user(key)

    def snapshot(self) -> dict[str, object]:
        end = self.ended_at or _utcnow()
        start = self.connected_at or self.started_at
        duration = int((end - start).total_seconds()) if self.connected_at else 0
        return {
            "unique_id": self.unique_id,
            "room_id": self.room_id,
            "room_title": self.room_title,
            "started_at": self.started_at.isoformat(),
            "connected_at": self.connected_at.isoformat() if self.connected_at else None,
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "duration_seconds": duration,
            "viewers": self.viewers,
            "peak_viewers": self.peak_viewers,
            "comments": self.comments,
            "unique_users": self.unique_users,
            "likes_reported": self.likes_reported,
            "like_events": self.like_events,
            "like_room_total": self.like_room_total,
            "gifts": self.gifts,
            "gift_pieces": self.gift_pieces,
            "diamonds": self.diamonds,
            "follows": self.follows,
            "shares": self.shares,
            "joins": self.joins,
        }
