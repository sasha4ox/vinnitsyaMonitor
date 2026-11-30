"""Plain-text notification body posted to the destination channel."""

from __future__ import annotations

TELEGRAM_LIMIT = 4096
CAPTION_LIMIT = 1024


def format_notification(text: str, signature: str = "", *, limit: int = TELEGRAM_LIMIT) -> str:
    cleaned = text.replace("\x00", "").strip()
    if not cleaned:
        raise ValueError("Cannot publish an empty message")

    footer = _footer(signature)
    if len(cleaned) + len(footer) <= limit:
        return cleaned + footer

    keep = max(0, limit - len(footer) - 1)
    return cleaned[:keep].rstrip() + "…" + footer


def _footer(signature: str) -> str:
    lines = [" ".join(line.split()) for line in signature.replace("\x00", "").splitlines()]
    lines = [line for line in lines if line]
    if not lines:
        return ""
    return "\n\n" + "\n".join(lines)
