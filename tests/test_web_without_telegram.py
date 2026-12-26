"""The dashboard can run without taking the Telegram session from the bot."""

from unittest.mock import AsyncMock, MagicMock

import pytest

import web.app as web_app


@pytest.mark.asyncio
@pytest.mark.parametrize("connect", [True, False])
async def test_connects_to_telegram_only_when_enabled(monkeypatch, connect):
    client = MagicMock(connect=AsyncMock(), disconnect=AsyncMock())
    monkeypatch.setattr(web_app, "Telegram", MagicMock(return_value=client))
    monkeypatch.setattr(web_app.Credentials, "get_all", lambda: [MagicMock()])
    monkeypatch.setattr(web_app, "telegram_client", None)
    monkeypatch.setattr(web_app, "CONNECT_TELEGRAM", connect)

    async with web_app.lifespan(web_app.app):
        assert (web_app.telegram_client is client) is connect

    assert client.connect.await_count == int(connect)
