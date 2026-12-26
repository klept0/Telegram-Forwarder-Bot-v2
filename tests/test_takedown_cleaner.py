"""Takedown notices are deleted from live destinations and never forwarded."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from telethon.errors import FloodWaitError
from telethon.tl.types import RestrictionReason

from source.core.Telegram import Telegram
from source.service.Forward import Forward
from source.service.TakedownCleaner import TakedownCleaner, is_takedown_notice

SOURCE = -100111
DEST = -100222
COPYRIGHT = (
    "This message couldn't be displayed on your device due to copyright infringement."
)
TERMS = (
    "This channel can\u2019t be displayed because it violated Telegram's "
    "Terms of Service."
)


def _message(message_id, text="hello", reason=None):
    reasons = [RestrictionReason("all", "copyright", reason)] if reason else None
    return SimpleNamespace(
        id=message_id,
        message=text,
        restriction_reason=reasons,
        grouped_id=None,
        chat_id=SOURCE,
    )


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        (_message(1, COPYRIGHT), True),
        (_message(1, TERMS), True),
        (_message(1, TERMS.replace("\u2019", "'")), True),
        (_message(1, f"Notice:\n{COPYRIGHT}\nmore"), True),
        (_message(1, "original text", reason=COPYRIGHT), True),
        (_message(1, None, reason=TERMS), True),
        (_message(1, "copyright infringement"), False),
        (_message(1, "text", reason="Pornographic content"), False),
        (_message(1, None), False),
    ],
)
def test_is_takedown_notice(message, expected):
    assert is_takedown_notice(message) is expected


def _client(messages):
    client = MagicMock()
    client.delete_messages = AsyncMock()

    async def iter_messages(_chat_id):
        for message in messages:
            yield message

    client.iter_messages = iter_messages
    return client


@pytest.mark.asyncio
async def test_sweep_deletes_only_notices_in_batches():
    notices = [_message(i, COPYRIGHT) for i in range(1, 151)]
    client = _client([_message(500), *notices, _message(501)])

    assert await TakedownCleaner(client, [DEST]).sweep(DEST) == 150

    calls = [call.args for call in client.delete_messages.await_args_list]
    assert calls == [
        (DEST, list(range(1, 101))),
        (DEST, list(range(101, 151))),
    ]


@pytest.mark.asyncio
async def test_sweep_deletes_before_the_search_ends(monkeypatch):
    monkeypatch.setattr("source.service.TakedownCleaner.TAKEDOWN_FLUSH_INTERVAL", 3)
    client = _client([])
    deleted_mid_search = []

    async def iter_messages(_chat_id):
        for message in (_message(9, COPYRIGHT), _message(8), _message(7)):
            yield message
        deleted_mid_search.extend(client.delete_messages.await_args_list)
        yield _message(6)

    client.iter_messages = iter_messages

    assert await TakedownCleaner(client, [DEST]).sweep(DEST) == 1
    assert [call.args for call in deleted_mid_search] == [(DEST, [9])]
    client.delete_messages.assert_awaited_once()


@pytest.mark.asyncio
async def test_delete_waits_out_a_rate_limit():
    client = _client([_message(1, COPYRIGHT)])
    client.delete_messages.side_effect = [FloodWaitError(None, capture=0), None]

    assert await TakedownCleaner(client, [DEST]).sweep(DEST) == 1
    assert client.delete_messages.await_count == 2


@pytest.mark.asyncio
async def test_sweep_without_notices_deletes_nothing():
    client = _client([_message(1), _message(2)])

    assert await TakedownCleaner(client, [DEST]).sweep(DEST) == 0
    client.delete_messages.assert_not_awaited()


@pytest.mark.asyncio
async def test_run_continues_after_one_chat_fails():
    cleaner = TakedownCleaner(MagicMock(), [1, 2, 1])
    cleaner.sweep = AsyncMock(side_effect=[RuntimeError("no access"), 0])
    task = asyncio.create_task(cleaner.run())
    await asyncio.sleep(0.01)
    task.cancel()
    assert [call.args[0] for call in cleaner.sweep.await_args_list] == [1, 2]


@pytest.mark.asyncio
async def test_live_handlers_do_not_forward_notices():
    config = SimpleNamespace(destinationID=DEST)
    forward = Forward(AsyncMock(), {SOURCE: config}, None)
    forward._send_live = AsyncMock()
    notice, normal = _message(1, COPYRIGHT), _message(2)

    await forward.message_handler(
        SimpleNamespace(grouped_id=None, chat_id=SOURCE, message=notice)
    )
    forward._send_live.assert_not_awaited()

    await forward.album_handler(
        SimpleNamespace(chat_id=SOURCE, messages=[notice, normal])
    )
    forward._send_live.assert_awaited_once_with(SOURCE, DEST, [normal])


@pytest.mark.asyncio
async def test_live_forwarding_sweeps_destinations_not_sources(monkeypatch):
    monkeypatch.setattr("source.core.Telegram.TelegramClient", MagicMock())
    swept = []

    async def sweep(_self, chat_id):
        swept.append(chat_id)

    monkeypatch.setattr(TakedownCleaner, "sweep", sweep)
    telegram = Telegram(MagicMock(phone_number="+1"))
    telegram.start_live_forwarding({SOURCE: SimpleNamespace(destinationID=DEST)})
    task = telegram._cleaner_task
    await asyncio.sleep(0.01)
    telegram.stop_live_forwarding()
    await asyncio.sleep(0)

    assert swept == [DEST]
    assert task is not None and task.cancelled()
