"""Per-pair filters for live forwarding: skip message types and keywords."""

import re

from telethon.tl.types import MessageMediaDice, MessageMediaWebPage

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
MESSAGE_TYPES = ("text", "emoji", *_MEDIA_TYPES, "other")

# Only emoji (custom ones carry a normal emoji as their text), joiners, skin
# tones, flags and spaces. A digit counts only as part of a keycap like 1️⃣.
_ONLY_EMOJI = re.compile(
    r"(?:[0-9#*]\ufe0f?\u20e3"
    r"|[\u00a9\u00ae\u203c\u2049\u2122\u2139\u2190-\u21ff\u2300-\u23ff\u24c2"
    r"\u25aa-\u25fe\u2600-\u27bf\u2900-\u297f\u2b00-\u2bff\u3030\u303d\u3297\u3299"
    r"\U0001f000-\U0001faff]"
    r"|[\u200d\ufe0f\U000e0020-\U000e007f\s])+"
)


def message_type(message) -> str:
    """One of MESSAGE_TYPES. Text with a link preview counts as text."""
    media = getattr(message, "media", None)
    if not media or isinstance(media, MessageMediaWebPage):
        text = getattr(message, "message", None)
        if isinstance(text, str) and text.strip() and _ONLY_EMOJI.fullmatch(text):
            return "emoji"
        return "text"
    if isinstance(media, MessageMediaDice):
        return "emoji"  # an animated 🎲, 🎯, 🏀, ...
    for name in _MEDIA_TYPES:
        if getattr(message, name, None):
            return name
    return "other"  # location, contact, ...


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
