"""Delete messages Telegram has replaced with a takedown notice.

Telegram takes content down after it was posted, so destination chats collect
messages that only show a notice. They are searched when live forwarding
starts and once a day after that.
"""

import asyncio

from rich.markup import escape
from telethon import TelegramClient
from telethon.errors import FloodWaitError

from source.utils.Console import Terminal
from source.utils.Constants import (
    DELETE_BATCH_SIZE,
    MAX_FLOOD_WAIT_RETRIES,
    TAKEDOWN_FLUSH_INTERVAL,
    TAKEDOWN_NOTICES,
    TAKEDOWN_SWEEP_INTERVAL,
)

console = Terminal.console


def _normalize(text: str) -> str:
    # Telegram uses both ' and ’ in these notices.
    return " ".join(text.replace("\u2019", "'").split()).casefold()


_NOTICES = tuple(_normalize(notice) for notice in TAKEDOWN_NOTICES)


def is_takedown_notice(message) -> bool:
    """True if the message contains, or is displayed as, a takedown notice.

    Apps show the notice from the message's `restriction_reason`; the message
    text itself can still be the original.
    """
    texts = [getattr(message, "message", None)]
    for reason in getattr(message, "restriction_reason", None) or []:
        texts.append(reason.text)
    return any(
        notice in _normalize(text)
        for text in texts
        if isinstance(text, str)
        for notice in _NOTICES
    )


class TakedownCleaner:
    def __init__(self, client: TelegramClient, chat_ids: list[int]) -> None:
        self.client = client
        self.chat_ids = list(dict.fromkeys(chat_ids))

    async def run(self) -> None:
        """Sweep every chat now and then once a day, until cancelled."""
        while True:
            for chat_id in self.chat_ids:
                try:
                    await self.sweep(chat_id)
                except Exception as e:
                    console.print(
                        f"[bold red]Takedown sweep failed for {chat_id}:[/bold red] "
                        f"{escape(str(e))}"
                    )
            await asyncio.sleep(TAKEDOWN_SWEEP_INTERVAL)

    async def sweep(self, chat_id: int) -> int:
        """Delete every takedown notice in a chat; returns how many.

        Deletes while still searching, and not through the forward queue: a
        large chat takes long to search, and a backlog or rate limit on
        forwards would hold the deletions up for hours.
        """
        console.print(f"[dim]Searching {chat_id} for takedown notices[/dim]")
        scanned = deleted = 0
        batch: list[int] = []
        async for message in self.client.iter_messages(chat_id):
            scanned += 1
            if is_takedown_notice(message):
                batch.append(message.id)
            if len(batch) == DELETE_BATCH_SIZE or (
                batch and scanned % TAKEDOWN_FLUSH_INTERVAL == 0
            ):
                await self._delete(chat_id, batch)
                deleted += len(batch)
                batch = []
        if batch:
            await self._delete(chat_id, batch)
            deleted += len(batch)
        console.print(
            f"[dim]Takedown search of {chat_id} finished: {scanned} message(s) "
            f"checked, {deleted} notice(s) deleted[/dim]"
        )
        return deleted

    async def _delete(self, chat_id: int, message_ids: list[int]) -> None:
        for attempt in range(MAX_FLOOD_WAIT_RETRIES + 1):
            try:
                await self.client.delete_messages(chat_id, message_ids)
                break
            except FloodWaitError as e:
                if attempt == MAX_FLOOD_WAIT_RETRIES:
                    raise
                console.print(
                    f"[bold yellow]Rate limited by Telegram; waiting {e.seconds}s "
                    "before deleting takedown notices[/bold yellow]"
                )
                await asyncio.sleep(e.seconds)
        console.print(
            f"[bold yellow]Deleted {len(message_ids)} takedown notice(s) from "
            f"{chat_id}: {', '.join(map(str, message_ids))}[/bold yellow]"
        )
