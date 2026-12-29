"""Per-pair filters: live forwarding skips message types and keywords."""

import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from telethon.tl.types import MessageMediaDice, MessageMediaWebPage, WebPageEmpty

import web.app as web_app
from source.model.ForwardConfig import ForwardConfig
from source.service.Forward import Forward
from source.service.LiveProgress import LiveProgress
from source.service.MessageFilter import MESSAGE_TYPES, apply_filters, message_type

SOURCE = -100111
DEST = -100222


def _message(message_id, text="", grouped_id=None, **kinds):
    return SimpleNamespace(
        id=message_id,
        message=text,
        media=object() if kinds else None,
        grouped_id=grouped_id,
        chat_id=SOURCE,
        is_reply=False,
        date=datetime.now(timezone.utc),
        **kinds,
    )


def _config(**filters):
    return ForwardConfig(sourceID=SOURCE, destinationID=DEST, **filters)


def _forward(chat=(), **filters):
    client = AsyncMock()

    async def get_messages(_source, limit=None, min_id=0, ids=None, reverse=False):
        if ids is not None:
            return [next((m for m in chat if m.id == i), None) for i in ids]
        if not reverse:
            return list(chat)[-1:]
        return [m for m in chat if m.id > min_id][:limit]

    async def forward_messages(destination, messages):
        many = messages if isinstance(messages, list) else [messages]
        sent = [SimpleNamespace(id=m.id + 1000, chat_id=destination) for m in many]
        return sent if isinstance(messages, list) else sent[0]

    client.get_messages.side_effect = get_messages
    client.forward_messages.side_effect = forward_messages
    return Forward(client, {SOURCE: _config(**filters)}, queue=None)


def _sent_ids(forward):
    ids = []
    for call in forward.client.forward_messages.await_args_list:
        messages = call.args[1]
        many = messages if isinstance(messages, list) else [messages]
        ids += [m.id for m in many]
    return ids


async def _receive(forward, *messages):
    for message in messages:
        await forward.message_handler(
            SimpleNamespace(grouped_id=None, chat_id=SOURCE, message=message)
        )


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        (_message(1, "hi"), "text"),
        (_message(1, ""), "text"),
        (_message(1, "123"), "text"),
        (_message(1, "nice 🔥"), "text"),
        (_message(1, "🔥 ❤️\n👍🏽"), "emoji"),
        (_message(1, "👨\u200d👩\u200d👧 🇺🇸 1️⃣"), "emoji"),
        (_message(1, "🔥", photo=True), "photo"),
        (_message(1, photo=True), "photo"),
        (_message(1, video=True, document=True), "video"),
        (_message(1, gif=True, video=True, document=True), "gif"),
        (_message(1, sticker=True, video=True, document=True), "sticker"),
        (_message(1, document=True), "document"),
        (_message(1, geo=True), "other"),
    ],
)
def test_message_type(message, expected):
    assert message_type(message) == expected


def test_link_preview_with_a_photo_is_text():
    message = _message(1, "https://example.com", photo=True)
    message.media = MessageMediaWebPage(webpage=WebPageEmpty(id=1))
    assert message_type(message) == "text"


def test_animated_dice_is_emoji():
    message = _message(1)
    message.media = MessageMediaDice(value=3, emoticon="🎲")
    assert message_type(message) == "emoji"


@pytest.mark.asyncio
async def test_default_filters_skip_clutter_and_copyright_notices():
    forward = _forward()  # the default filters
    await _receive(
        forward,
        _message(1, "😂😂"),
        _message(2, sticker=True, document=True),
        _message(3, voice=True, document=True),
        _message(4, audio=True, document=True),
        _message(5, "Removed for COPYRIGHT reasons"),
        _message(6, "© Copyright 2026", video=True),
        _message(7, "good news 😂"),
        _message(8, "caption", video=True),
        _message(9, document=True),
    )
    assert _sent_ids(forward) == [7, 8, 9]


def test_album_drops_skipped_types_but_a_keyword_drops_it_all():
    album = [_message(1, "Big SALE", photo=True), _message(2, video=True)]
    assert apply_filters(album, _config()) == album
    assert apply_filters(album, _config(skip_types=["photo"])) == [album[1]]
    assert apply_filters(album, _config(skip_keywords=["sale"])) == []


@pytest.mark.asyncio
async def test_live_skips_and_does_not_come_back_for_them():
    forward = _forward([_message(1)], skip_types=["sticker"], skip_keywords=["ad:"])
    await forward.catch_up()
    await _receive(
        forward,
        _message(2, sticker=True),
        _message(3, "AD: buy now"),
        _message(4, "news"),
        _message(5, sticker=True),
    )
    assert _sent_ids(forward) == [4]
    assert forward.backlog_summary() == "up to date, nothing waiting"
    assert LiveProgress().resume_point(SOURCE, DEST) == 5


@pytest.mark.asyncio
async def test_catch_up_applies_filters():
    await _forward([_message(1)]).catch_up()
    chat = [_message(1), _message(2, sticker=True), _message(3, "news")]
    forward = _forward(chat, skip_types=["sticker"])
    assert await forward.catch_up() == 1
    assert _sent_ids(forward) == [3]


@pytest.mark.asyncio
async def test_failed_message_that_is_now_filtered_is_not_retried():
    await _forward([_message(1)]).catch_up()
    LiveProgress().send_failed(SOURCE, DEST, [1], ConnectionError("offline"))
    forward = _forward([_message(1, "spam")], skip_keywords=["spam"])
    await forward.catch_up()
    assert _sent_ids(forward) == []
    assert LiveProgress().failed_ids(SOURCE, DEST) == []


@pytest.mark.asyncio
async def test_intake_summary_counts_types_and_resets():
    forward = _forward(skip_types=["sticker"])
    await _receive(
        forward, _message(2, "a"), _message(3, "b"), _message(4, sticker=True)
    )
    assert (
        forward.intake_summary()
        == "3 received (text 2, sticker 1), 1 skipped by filters"
    )
    assert forward.intake_summary() == "0 received"


@pytest.fixture
def saved_config(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "resources").mkdir()
    ForwardConfig.write([_config(sourceName="A", destinationName="B")])


@pytest.mark.asyncio
async def test_api_saves_filters(saved_config):
    filters = web_app.ForwardFilters(
        skip_types=["sticker", "gif"], skip_keywords=[" ad ", "", "ad"]
    )
    await web_app.set_forward_filters(SOURCE, filters)
    (listed,) = await web_app.get_forwards()
    assert listed["skip_types"] == ["sticker", "gif"]
    assert listed["skip_keywords"] == ["ad"]

    # Turning the pair off keeps them.
    await web_app.toggle_forward(SOURCE)
    assert ForwardConfig.read()[0].skip_keywords == ["ad"]


@pytest.mark.asyncio
async def test_api_rejects_unknown_type_and_source(saved_config):
    with pytest.raises(ValidationError):
        web_app.ForwardFilters(skip_types=["stickers"])
    with pytest.raises(HTTPException) as error:
        await web_app.set_forward_filters(5, web_app.ForwardFilters())
    assert error.value.status_code == 404


@pytest.mark.asyncio
async def test_pair_saved_before_filters_gets_the_defaults(saved_config):
    old = {"sourceID": SOURCE, "destinationID": DEST, "enabled": True}
    with open("resources/forwardConfig.json", "w") as f:
        json.dump([old], f)
    (config,) = ForwardConfig.read()
    assert config.skip_types == ["emoji", "sticker", "voice", "audio"]
    assert config.skip_keywords == ["copyright"]
    assert set(config.skip_types) <= set(MESSAGE_TYPES)

    # Clearing them in the dashboard sticks.
    await web_app.set_forward_filters(SOURCE, web_app.ForwardFilters())
    (config,) = ForwardConfig.read()
    assert (config.skip_types, config.skip_keywords) == ([], [])


def test_dashboard_offers_every_type():
    page = Path(web_app.templates_dir, "index.html").read_text(encoding="utf-8")
    for name in MESSAGE_TYPES:
        assert f"{name}: '" in page
