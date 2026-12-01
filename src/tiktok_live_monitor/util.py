"""Small helpers that do not depend on the TikTok client."""

from __future__ import annotations

import re

_UNIQUE_ID = re.compile(r"^[A-Za-z0-9._]{2,24}$")


def normalize_unique_id(raw: str) -> str:
    """Accept a username, @username, or a TikTok profile/live URL.

    Returns the bare unique id. Raises ValueError when the input does not
    look like a public username.
    """
    text = raw.strip()
    lower = text.lower()
    marker = "tiktok.com/"
    position = lower.find(marker)
    if position >= 0:
        text = text[position + len(marker) :]
        text = text.split("?", 1)[0].split("#", 1)[0].strip("/")
        text = text.split("/", 1)[0]
    if text.startswith("@"):
        text = text[1:]
    text = text.strip()
    if not _UNIQUE_ID.fullmatch(text):
        raise ValueError(raw)
    return text


def user_parts(user: object | None) -> tuple[str, str | None]:
    """Return a display label and a stable key for a public user object."""
    if user is None:
        return "未知用户", None
    nickname = _as_text(getattr(user, "nickname", None))
    handle = _as_text(getattr(user, "unique_id", None)) or _as_text(
        getattr(user, "display_id", None)
    )
    key = handle or nickname or None
    if nickname and handle:
        return f"{nickname} (@{handle})", key
    if handle:
        return f"@{handle}", key
    if nickname:
        return nickname, key
    return "未知用户", None


def room_title(info: object) -> str | None:
    """Pull a room title out of the optional room-info payload."""
    if not isinstance(info, dict):
        return None
    nodes: list[dict] = [info]
    data = info.get("data")
    if isinstance(data, dict):
        nodes.append(data)
    for node in nodes:
        for key in ("title", "room_title"):
            value = node.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


def format_duration(seconds: int) -> str:
    seconds = max(int(seconds), 0)
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def _as_text(value: object) -> str:
    if isinstance(value, str):
        return value.strip()
    return ""
