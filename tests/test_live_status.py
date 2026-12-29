"""The live bot's status reaches a dashboard running in another process."""

import asyncio
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

import web.app as web_app
from source.service.Forward import Forward
from source.service.LiveStatus import LiveStatus
from source.utils.Constants import LIVE_STATUS_MAX_AGE


def _status(age: float = 0) -> LiveStatus:
    now = time.time() - age
    return LiveStatus(
        started_at=now - 3725,
        updated_at=now,
        active_forwards=1,
        waiting=42,
        backlog="42 message(s) waiting, oldest posted 5m ago",
    )


async def _publish_once(forward: Forward) -> None:
    task = asyncio.create_task(forward.publish_status())
    await asyncio.sleep(0.05)
    assert not task.done()
    task.cancel()


@pytest.mark.asyncio
async def test_bot_publishes_backlog() -> None:
    forward = Forward(AsyncMock(), {-1: MagicMock(), -2: MagicMock()}, MagicMock())
    posted = datetime.now(timezone.utc) - timedelta(minutes=5, seconds=5)
    forward._waiting[(-1, 7)] = posted

    await _publish_once(forward)

    status = LiveStatus.read_current()
    assert status is not None
    assert (status.active_forwards, status.waiting) == (2, 1)
    assert status.backlog == "1 message(s) waiting, oldest posted 5m ago"


@pytest.mark.asyncio
async def test_failed_save_does_not_stop_publishing(monkeypatch) -> None:
    monkeypatch.setattr(LiveStatus, "save", MagicMock(side_effect=OSError("full")))
    await _publish_once(Forward(AsyncMock(), {}, MagicMock()))


@pytest.mark.parametrize("content", ["", "[]", "{}", '{"waiting": 1}', "null"])
def test_unusable_file_is_ignored(tmp_path: Path, content: str) -> None:
    (tmp_path / "live_status.json").write_text(content)
    assert LiveStatus.read_current() is None


@pytest.mark.asyncio
async def test_dashboard_shows_live_bot(monkeypatch) -> None:
    monkeypatch.setattr(web_app, "telegram_client", None)
    monkeypatch.setattr(web_app, "CONNECT_TELEGRAM", False)
    _status().save()

    response = await web_app.get_status()

    assert response.status == "Live forwarding"
    assert (response.queue_size, response.active_forwards) == (42, 1)
    assert response.current_task == "42 message(s) waiting, oldest posted 5m ago"
    assert response.uptime == "1:02:05"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("connect", "expected"),
    [(False, "Live bot not running"), (True, "Not Initialized")],
)
async def test_dashboard_reports_stopped_bot(monkeypatch, connect, expected) -> None:
    monkeypatch.setattr(web_app, "telegram_client", None)
    monkeypatch.setattr(web_app, "CONNECT_TELEGRAM", connect)
    _status(age=LIVE_STATUS_MAX_AGE + 5).save()

    response = await web_app.get_status()

    assert (response.status, response.queue_size) == (expected, 0)
