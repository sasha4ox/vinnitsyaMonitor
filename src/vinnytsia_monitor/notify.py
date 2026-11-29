"""Plain-text notification body posted to the destination channel."""

from __future__ import annotations

TELEGRAM_LIMIT = 4096
CAPTION_LIMIT = 1024


def format_notification(text: str, source_label: str, *, limit: int = TELEGRAM_LIMIT) -> str:
    cleaned = text.replace("\x00", "").strip()
    if not cleaned:
        raise ValueError("Cannot publish an empty message")

    label = " ".join(source_label.split())[:80] or "Telegram"
    footer = f"\n\nДжерело: {label}"
    if len(cleaned) + len(footer) <= limit:
        return cleaned + footer

    keep = max(0, limit - len(footer) - 1)
    return cleaned[:keep].rstrip() + "…" + footer
