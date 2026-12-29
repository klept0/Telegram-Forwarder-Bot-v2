import json
import os.path

from source.dialog.BaseDialog import BaseDialog
from source.model.Chat import Chat
from source.utils.Constants import (
    DEFAULT_SKIP_KEYWORDS,
    DEFAULT_SKIP_TYPES,
    FORWARD_CONFIG_FILE_PATH,
)


class ForwardConfig:
    def __init__(
        self,
        sourceID=None,
        sourceName=None,
        destinationID=None,
        destinationName=None,
        start_date=None,
        end_date=None,
        timezone_name="UTC",
        dry_run=False,
        enabled=True,
        skip_types=None,
        skip_keywords=None,
        **kwargs,
    ):
        self.sourceID = sourceID
        self.sourceName = sourceName
        self.destinationID = destinationID
        self.destinationName = destinationName
        self.start_date = start_date  # ISO format date string (YYYY-MM-DD)
        self.end_date = end_date  # ISO format date string (YYYY-MM-DD)
        self.timezone_name = timezone_name or "UTC"
        self.dry_run = bool(dry_run)
        self.enabled = bool(enabled)
        # Live Forward only; see source/service/MessageFilter.py.
        # None (never saved) means the defaults; an empty list means no filter.
        self.skip_types = list(DEFAULT_SKIP_TYPES if skip_types is None else skip_types)
        self.skip_keywords = list(
            DEFAULT_SKIP_KEYWORDS if skip_keywords is None else skip_keywords
        )

    @staticmethod
    def write(forward_config_list):
        forwardList = []
        for _ in forward_config_list:
            forwardList.append(_.__dict__)
        with open(FORWARD_CONFIG_FILE_PATH, "w") as file:
            json.dump(forwardList, file, indent=4)

    @staticmethod
    def read():
        with open(FORWARD_CONFIG_FILE_PATH) as file:
            data = json.load(file)
            return [ForwardConfig(**forwardConfig) for forwardConfig in data]

    @staticmethod
    async def scan():
        chat = Chat()
        chats = chat.read()
        forwardConfigList = []
        dialog = BaseDialog()

        while True:
            forwardConfig = ForwardConfig()
            sourceChoice = await dialog.list_chats_terminal(chats, "source")
            if sourceChoice == -1:
                break
            source = chats[sourceChoice]
            forwardConfig.sourceID = source.id
            forwardConfig.sourceName = source.title

            destinationChoice = await dialog.list_chats_terminal(chats, "destination")
            if destinationChoice == -1:
                # "Stop" returns -1; indexing with it would silently pick the
                # last chat as the destination.
                break
            destination = chats[destinationChoice]
            forwardConfig.destinationID = destination.id
            forwardConfig.destinationName = destination.title

            forwardConfigList.append(forwardConfig)
        ForwardConfig.write(forwardConfigList)
        return forwardConfigList

    @staticmethod
    async def get_all(is_saved=True):
        if is_saved and os.path.exists(FORWARD_CONFIG_FILE_PATH):
            return ForwardConfig.read()
        else:
            return await ForwardConfig.scan()

    def __repr__(self):
        date_info = ""
        if self.start_date or self.end_date:
            date_parts = []
            if self.start_date:
                date_parts.append(f"from {self.start_date}")
            if self.end_date:
                date_parts.append(f"to {self.end_date}")
            date_parts.append(f"tz {self.timezone_name}")
            if self.dry_run:
                date_parts.append("dry-run")
            date_info = f" ({' '.join(date_parts)})"
        disabled = "" if self.enabled else " [disabled]"
        skipped = self.skip_types + [f'"{k}"' for k in self.skip_keywords]
        filters = f" [live skips: {', '.join(skipped)}]" if skipped else ""
        return (
            f'"{self.sourceName}" → "{self.destinationName}"'
            f"{date_info}{filters}{disabled}"
        )
