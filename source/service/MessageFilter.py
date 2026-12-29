"""Per-pair filters for live forwarding: skip message types and keywords."""

from telethon.tl.types import MessageMediaWebPage

# In the order they are checked: a GIF or video sticker is also a video, and
# all of them are documents.
_MEDIA_TYPES = (
    "sticker",
    "gif",
    "video_note",
    "voice",
    "audio",
    "video",
    "photo",
    "poll",
    "document",
)
MESSAGE_TYPES = ("text", *_MEDIA_TYPES, "other")


def message_type(message) -> str:
    """One of MESSAGE_TYPES. Text with a link preview counts as text."""
    media = getattr(message, "media", None)
    if not media or isinstance(media, MessageMediaWebPage):
        return "text"
    for name in _MEDIA_TYPES:
        if getattr(message, name, None):
            return name
    return "other"  # location, contact, dice, ...


def apply_filters(messages: list, config) -> list:
    """The messages of one unit (a single message or an album) to forward.

    Skipped types are dropped item by item. A keyword drops the whole album,
    because only one of its items carries the caption.
    """
    text = "\n".join(
        message.message
        for message in messages
        if isinstance(getattr(message, "message", None), str)
    ).casefold()
    if any(k.casefold() in text for k in getattr(config, "skip_keywords", None) or []):
        return []
    skip_types = getattr(config, "skip_types", None) or []
    return [m for m in messages if message_type(m) not in skip_types]
