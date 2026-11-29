"""Photos and videos attached to a Telegram message.

A link preview is not an attachment. Stickers, voice notes, and other files
stay behind, and the alert is still published as text.
"""

from __future__ import annotations

from collections.abc import Sequence

_PHOTO = "MessageMediaPhoto"
_DOCUMENT = "MessageMediaDocument"
_SKIPPED = {"DocumentAttributeSticker", "DocumentAttributeAudio"}
_VISUAL = {
    "DocumentAttributeVideo",
    "DocumentAttributeAnimated",
    "DocumentAttributeImageSize",
}


def visual_attachments(message) -> list:
    media = getattr(message, "media", None)
    if media is None or not _is_visual(media):
        return []
    return [media]


def post_content(messages: Sequence) -> tuple[str, list]:
    ordered = sorted(messages, key=lambda message: message.id)
    text = next(
        (
            raw
            for message in ordered
            if (raw := (getattr(message, "raw_text", None) or "")).strip()
        ),
        "",
    )
    media = [item for message in ordered for item in visual_attachments(message)]
    return text, media


def _is_visual(media) -> bool:
    kind = type(media).__name__
    if kind == _PHOTO:
        return True
    if kind != _DOCUMENT:
        return False

    document = getattr(media, "document", None)
    attributes = getattr(document, "attributes", None) or []
    names = {type(item).__name__ for item in attributes}
    if names & _SKIPPED:
        return False
    if names & _VISUAL:
        return True
    mime = getattr(document, "mime_type", "") or ""
    return mime.startswith("image/") or mime.startswith("video/")
