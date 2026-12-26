"""Forwards are spaced so an account stays under Telegram's hourly limit."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from source.core.Telegram import Telegram
from source.service.MessageForwardService import MessageForwardService
from source.service.MessageQueue import MessageQueue
from source.service.MessageService import MessageService

TELEGRAM_HOURLY_LIMIT = 2000


@pytest.fixture
def clock(monkeypatch):
    """Fake time: sleeping moves the clock instead of waiting."""
    state = SimpleNamespace(now=1000.0)

    async def sleep(seconds):
        state.now += seconds

    monkeypatch.setattr(
        "source.service.MessageQueue.asyncio",
        SimpleNamespace(
            sleep=sleep,
            get_running_loop=lambda: SimpleNamespace(time=lambda: state.now),
            Queue=MagicMock,
        ),
    )
    return state


@pytest.mark.asyncio
async def test_each_album_item_counts(clock):
    queue = MessageQueue(forward_interval=2)
    started = []
    for count in (5, 1, 1):
        await queue.pace_forward(count)
        started.append(clock.now)
    assert started == [1000, 1010, 1012]


@pytest.mark.asyncio
async def test_no_wait_after_a_quiet_spell(clock):
    queue = MessageQueue(forward_interval=2)
    await queue.pace_forward(1)
    clock.now += 60
    await queue.pace_forward(1)
    assert clock.now == 1060


@pytest.mark.asyncio
async def test_bot_stays_under_the_hourly_limit(clock, monkeypatch):
    monkeypatch.setattr("source.core.Telegram.TelegramClient", MagicMock())
    queue = Telegram(MagicMock(phone_number="+1")).queue
    sent = 0
    while True:
        await queue.pace_forward(10)
        if clock.now >= 1000 + 3600:
            break
        sent += 10
    assert 1500 < sent < TELEGRAM_HOURLY_LIMIT


@pytest.mark.asyncio
async def test_messages_and_albums_are_paced():
    queue = MessageQueue(delay=0)
    queue.pace_forward = AsyncMock()
    service = MessageForwardService(AsyncMock(), queue=queue)
    await service.forward_message(-1, MagicMock(id=1))
    await service.forward_album(-1, [MagicMock(id=i) for i in (2, 3, 4)])
    await queue.join()
    await queue.stop()
    assert [call.args for call in queue.pace_forward.await_args_list] == [(1,), (3,)]


@pytest.mark.asyncio
async def test_keyword_forwards_are_paced():
    queue = MagicMock(pace_forward=AsyncMock())
    client = AsyncMock()
    service = MessageService(client, MagicMock(), queue=queue)
    await service._forward_message(-1, MagicMock(id=1))
    queue.pace_forward.assert_awaited_once_with(1)
    client.forward_messages.assert_awaited_once()
