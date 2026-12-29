"""Status of live forwarding, shared with a dashboard in another process.

Only the process that holds the Telegram session knows how live forwarding is
going, so it saves a small status file that the dashboard reads.
"""

import json
import time
from dataclasses import asdict, dataclass

from source.utils.Constants import LIVE_STATUS_FILE_PATH, LIVE_STATUS_MAX_AGE
from source.utils.FileUtils import write_json_atomic


@dataclass
class LiveStatus:
    started_at: float
    updated_at: float
    active_forwards: int
    waiting: int
    backlog: str

    def save(self) -> None:
        write_json_atomic(LIVE_STATUS_FILE_PATH, asdict(self))

    @classmethod
    def read_current(cls) -> "LiveStatus | None":
        """The saved status, or None if the bot has stopped updating it."""
        try:
            with open(LIVE_STATUS_FILE_PATH, encoding="utf-8") as f:
                status = cls(**json.load(f))
            fresh = time.time() - status.updated_at <= LIVE_STATUS_MAX_AGE
        except (OSError, ValueError, TypeError):
            return None
        return status if fresh else None
