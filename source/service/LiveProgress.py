"""Where Live Forward got to for each source → destination pair.

Kept apart from history.json, which every forwarding mode writes to: a Past
Forward of an old date range must not move the point Live Forward resumes from.
"""

import json
from dataclasses import dataclass, field

from telethon.errors import FloodWaitError, RPCError, ServerError

from source.utils.Console import Terminal
from source.utils.Constants import LIVE_STATE_FILE_PATH, MAX_LIVE_SEND_ATTEMPTS
from source.utils.FileUtils import write_json_atomic

console = Terminal.console


@dataclass
class _Pair:
    last_id: int | None = None  # everything up to here was sent or is in `failed`
    failed: dict[int, int] = field(default_factory=dict)  # message ID → attempts
    pending: set[int] = field(default_factory=set)  # queued, outcome unknown
    settled_id: int = 0  # newest message that was sent or failed
    caught_up: bool = False


class LiveProgress:
    """Resume point and failed sends per pair, saved after every send.

    The resume point only moves once catch-up has queued everything missed
    (`mark_caught_up`), and never past a message that is still queued. So
    whenever the process dies, the next catch-up starts early enough.
    """

    def __init__(self) -> None:
        self._pairs: dict[str, _Pair] = {}
        for key, entry in self._read().items():
            try:
                self._pairs[key] = _Pair(
                    last_id=entry["last_message_id"],
                    failed={int(i): int(n) for i, n in entry["failed"].items()},
                )
            except (KeyError, TypeError, ValueError, AttributeError):
                continue  # unusable entry: treated like a new pair

    def resume_point(self, source: int, destination: int) -> int | None:
        """Last message dealt with, or None if this pair never ran live."""
        return self._pair(source, destination).last_id

    def failed_ids(self, source: int, destination: int) -> list[int]:
        return sorted(self._pair(source, destination).failed)

    def begin(self, source: int, destination: int, ids: list[int]) -> None:
        """Record that `ids` are about to be queued."""
        pair = self._pair(source, destination)
        # A retried message is already saved in `failed`, so it doesn't need
        # to hold the resume point back.
        pair.pending.update(i for i in ids if i not in pair.failed)

    def sent(self, source: int, destination: int, ids: list[int]) -> None:
        pair = self._pair(source, destination)
        for message_id in ids:
            pair.failed.pop(message_id, None)
        self._settle(source, destination, ids)

    def send_failed(
        self, source: int, destination: int, ids: list[int], error: Exception
    ) -> None:
        """Keep `ids` for the next catch-up. Gives up on a message Telegram
        itself has refused MAX_LIVE_SEND_ATTEMPTS times."""
        refused = isinstance(error, RPCError) and not isinstance(
            error, (FloodWaitError, ServerError)
        )
        pair = self._pair(source, destination)
        for message_id in ids:
            attempts = pair.failed.get(message_id, 0) + int(refused)
            if attempts >= MAX_LIVE_SEND_ATTEMPTS:
                pair.failed.pop(message_id, None)
                console.print(
                    f"[bold red]Giving up on message {message_id} from {source} "
                    f"after {attempts} attempts[/bold red]"
                )
            else:
                pair.failed[message_id] = attempts
        self._settle(source, destination, ids)

    def forget_failed(self, source: int, destination: int, ids: list[int]) -> None:
        """Drop failed messages that no longer exist in the source."""
        pair = self._pair(source, destination)
        for message_id in ids:
            pair.failed.pop(message_id, None)
        self._save(source, destination)

    def mark_caught_up(self, source: int, destination: int, upper_id: int) -> None:
        """Everything up to `upper_id` has been queued or needs no sending."""
        pair = self._pair(source, destination)
        pair.caught_up = True
        self._settle(source, destination, [upper_id])

    def _settle(self, source: int, destination: int, ids: list[int]) -> None:
        pair = self._pair(source, destination)
        pair.pending.difference_update(ids)
        pair.settled_id = max(pair.settled_id, *ids)
        if pair.caught_up:
            reached = min(pair.pending) - 1 if pair.pending else pair.settled_id
            pair.last_id = max(pair.last_id or 0, reached)
        self._save(source, destination)

    @staticmethod
    def _key(source: int, destination: int) -> str:
        return f"{source}|{destination}"

    def _pair(self, source: int, destination: int) -> _Pair:
        return self._pairs.setdefault(self._key(source, destination), _Pair())

    @staticmethod
    def _read() -> dict:
        try:
            with open(LIVE_STATE_FILE_PATH, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def _save(self, source: int, destination: int) -> None:
        # Re-read so another account's process sharing the file keeps its pairs.
        data = self._read()
        pair = self._pair(source, destination)
        data[self._key(source, destination)] = {
            "last_message_id": pair.last_id,
            "failed": {str(i): n for i, n in sorted(pair.failed.items())},
        }
        try:
            write_json_atomic(LIVE_STATE_FILE_PATH, data)
        except OSError as e:
            # Must not raise: the queue would take it for a failed send.
            console.print(f"[bold red]Could not save live progress: {e}[/bold red]")
