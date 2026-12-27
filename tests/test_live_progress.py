"""Live Forward keeps its own resume point and retries failed sends."""

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from telethon.errors import BadRequestError

from source.service.Forward import Forward
from source.service.LiveProgress import LiveProgress
from source.service.MessageQueue import MessageQueue
from source.utils.Constants import MAX_LIVE_SEND_ATTEMPTS

SOURCE = -100111
DEST = -100222


class FakeClient:
    """A source chat holding messages 1..newest; sends of `errors` IDs fail."""

    def __init__(self, newest, errors=None):
        self.newest = newest
        self.errors = errors or {}
        self.sent = []
        self.deleted = set()

    def message(self, message_id):
        return SimpleNamespace(
            id=message_id,
            chat_id=SOURCE,
            grouped_id=None,
            is_reply=False,
            media=None,
            text="x",
            message="x",
            date=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )

    async def get_messages(
        self, _source, limit=None, min_id=None, ids=None, reverse=False
    ):
        if ids is not None:
            return [None if i in self.deleted else self.message(i) for i in ids]
        if min_id is None:
            return [self.message(self.newest)]
        found = [self.message(i) for i in range(min_id + 1, self.newest + 1)]
        return found[:limit]

    async def forward_messages(self, destination, message):
        if message.id in self.errors:
            raise self.errors[message.id]
        self.sent.append(message.id)
        return SimpleNamespace(id=message.id + 1000, chat_id=destination)


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr("source.service.MessageQueue.CONNECTION_RETRY_DELAYS", (0, 0))


def _start(client):
    queue = MessageQueue(delay=0)
    config = SimpleNamespace(destinationID=DEST)
    return Forward(client, {SOURCE: config}, queue)


async def _live(forward, *ids):
    for i in ids:
        message = forward.client.message(i)
        await forward.message_handler(
            SimpleNamespace(grouped_id=None, chat_id=SOURCE, message=message)
        )


async def _finish(forward):
    await forward.queue.join()
    await forward.queue.stop()


async def _run(client, *live_ids):
    forward = _start(client)
    await forward.catch_up()
    await _live(forward, *live_ids)
    await _finish(forward)
    return forward


@pytest.mark.asyncio
async def test_failed_live_send_is_retried_after_restart():
    first = FakeClient(300, {302: ConnectionError("offline")})
    await _run(first, 301, 302, 303)
    assert first.sent == [301, 303]

    second = FakeClient(304)
    await _run(second)
    assert second.sent == [302, 304]

    third = FakeClient(304)
    await _run(third)
    assert third.sent == []


@pytest.mark.asyncio
async def test_past_forward_history_does_not_set_the_live_resume_point():
    client = FakeClient(300)
    forward = _start(client)
    forward.history.add_mapping(SOURCE, 10, DEST, 1010)
    assert await forward.catch_up() == 0
    await _finish(forward)
    assert client.sent == []

    # The first start recorded a baseline, so the next one does catch up.
    client = FakeClient(302)
    await _run(client)
    assert client.sent == [301, 302]


@pytest.mark.asyncio
async def test_killed_with_sends_still_queued_resumes_before_them():
    await _run(FakeClient(300))
    forward = _start(FakeClient(300))
    await forward.catch_up()
    forward.queue.start = AsyncMock()  # nothing gets sent
    await _live(forward, 301, 302)
    forward.live.sent(SOURCE, DEST, [302])  # out of order: 301 is still queued

    assert LiveProgress().resume_point(SOURCE, DEST) == 300


@pytest.mark.asyncio
async def test_failed_catch_up_leaves_the_resume_point():
    await _run(FakeClient(300))
    client = FakeClient(305)
    forward = _start(client)
    forward._catch_up_source = AsyncMock(side_effect=RuntimeError("boom"))
    await forward.catch_up()
    await _live(forward, 306)
    await _finish(forward)
    assert client.sent == [306]

    client = FakeClient(306)
    forward = await _run(client)
    assert client.sent == [301, 302, 303, 304, 305]


@pytest.mark.asyncio
async def test_live_without_catch_up_does_not_skip_the_gap():
    """The web dashboard starts live forwarding without catching up."""
    await _run(FakeClient(300))
    forward = _start(FakeClient(305))
    await _live(forward, 306)
    await _finish(forward)
    assert LiveProgress().resume_point(SOURCE, DEST) == 300


@pytest.mark.asyncio
async def test_gives_up_on_a_message_telegram_keeps_refusing():
    refusal = {301: BadRequestError(None, "CHAT_FORWARDS_RESTRICTED")}
    await _run(FakeClient(300, refusal), 301)
    for _ in range(MAX_LIVE_SEND_ATTEMPTS - 1):
        assert LiveProgress().failed_ids(SOURCE, DEST) == [301]
        await _run(FakeClient(301, refusal))
    assert LiveProgress().failed_ids(SOURCE, DEST) == []


@pytest.mark.asyncio
async def test_failed_message_deleted_from_source_is_forgotten():
    await _run(FakeClient(300, {301: ConnectionError("offline")}), 301)
    client = FakeClient(302)
    client.deleted = {301}
    await _run(client)
    assert client.sent == [302]
    assert LiveProgress().failed_ids(SOURCE, DEST) == []


@pytest.mark.asyncio
async def test_queue_retries_a_send_after_a_connection_error():
    send = AsyncMock(side_effect=[ConnectionError("offline"), None])
    on_error = AsyncMock()
    queue = MessageQueue(delay=0)
    await queue.put((send, (DEST, "x"), on_error))
    await queue.join()
    await queue.stop()
    assert send.await_count == 2
    on_error.assert_not_called()


@pytest.mark.asyncio
async def test_backlog_summary_counts_waiting_messages_and_oldest_age():
    forward = _start(FakeClient(300, {302: BadRequestError(None, "REFUSED")}))
    start_worker, forward.queue.start = forward.queue.start, AsyncMock()
    assert forward.backlog_summary() == "up to date, nothing waiting"

    now = datetime.now(timezone.utc)
    for message_id, minutes in ((301, 134), (302, 5)):
        message = forward.client.message(message_id)
        message.date = now - timedelta(minutes=minutes)
        await forward.message_handler(
            SimpleNamespace(grouped_id=None, chat_id=SOURCE, message=message)
        )
    assert forward.backlog_summary() == "2 message(s) waiting, oldest posted 2h 14m ago"

    # Sent and failed messages both stop counting.
    await start_worker()
    await _finish(forward)
    assert forward.backlog_summary() == "up to date, nothing waiting"


@pytest.mark.asyncio
async def test_status_line_is_logged_while_live_and_stops_after(monkeypatch):
    from source.core.Telegram import Telegram

    console = MagicMock()
    monkeypatch.setattr("source.service.Forward.console", console)
    monkeypatch.setattr("source.service.Forward.LIVE_STATUS_INTERVAL", 0)
    monkeypatch.setattr("source.core.Telegram.TelegramClient", MagicMock())
    telegram = Telegram(MagicMock(phone_number="+1"))
    telegram.start_live_forwarding({SOURCE: SimpleNamespace(destinationID=DEST)})
    task = telegram._status_task
    await asyncio.sleep(0.01)
    telegram.stop_live_forwarding()
    await asyncio.sleep(0)

    assert "Live status: up to date" in console.print.call_args_list[0].args[0]
    assert task is not None and task.cancelled()
