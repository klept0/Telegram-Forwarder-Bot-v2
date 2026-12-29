RESOURCE_FILE_PATH = "resources"
CHAT_FILE_PATH = f"{RESOURCE_FILE_PATH}/chats.json"
CREDENTIALS_FILE_PATH = f"{RESOURCE_FILE_PATH}/credentials.json"
FORWARD_CONFIG_FILE_PATH = f"{RESOURCE_FILE_PATH}/forwardConfig.json"
HISTORY_FILE_PATH = f"{RESOURCE_FILE_PATH}/history.json"
IGNORE_CHATS_FILE_PATH = f"{RESOURCE_FILE_PATH}/ignoreChats.json"
WANTED_USER_FILE_PATH = f"{RESOURCE_FILE_PATH}/wantedUser.json"
FORWARD_PROGRESS_FILE_PATH = f"{RESOURCE_FILE_PATH}/forward_progress.json"
LIVE_STATE_FILE_PATH = f"{RESOURCE_FILE_PATH}/live_state.json"
LIVE_STATUS_FILE_PATH = f"{RESOURCE_FILE_PATH}/live_status.json"

MEDIA_FOLDER_PATH = "media"
PHRASE_LOG_FOLDER_PATH = "logs"

SESSION_FOLDER_PATH = "sessions"
SESSION_PREFIX_PATH = f"{SESSION_FOLDER_PATH}/session_"

# Forwarding configuration constants
DEFAULT_CHUNK_SIZE = 500  # Messages per chunk when retrieving from Telegram
DEFAULT_BATCH_SIZE = 50  # Messages to process before saving progress
DELETE_BATCH_SIZE = 100  # Telegram's max message IDs per delete request
CONNECTION_RETRY_DELAYS = (5, 15, 30, 60)  # Seconds between retries while offline
LIVE_STATUS_INTERVAL = 10 * 60  # Seconds between live forwarding status lines
LIVE_STATUS_SAVE_INTERVAL = 10  # Seconds between status saves for the dashboard
LIVE_STATUS_MAX_AGE = 60  # Seconds until a saved status means the bot is down
TAKEDOWN_SWEEP_INTERVAL = 24 * 60 * 60  # Seconds between destination sweeps
TAKEDOWN_FLUSH_INTERVAL = 1000  # Messages searched before deleting a partial batch
# Messages containing one of these are deleted from live destinations.
TAKEDOWN_NOTICES = (
    "This message couldn't be displayed on your device due to copyright infringement.",
    "This channel can't be displayed because it violated Telegram's Terms of Service.",
)
# Live filters of a pair that has none saved. Types: see MESSAGE_TYPES.
DEFAULT_SKIP_TYPES = ("emoji", "sticker", "voice", "audio")
DEFAULT_SKIP_KEYWORDS = ("copyright",)
MAX_LIVE_SEND_ATTEMPTS = 5  # Refusals before live forwarding drops a message
# Telegram allows an account about 2000 forwarded messages per hour (each album
# item counts), then blocks forwarding for the rest of that hour. 2s per message
# is 1800 an hour, which leaves room for messages forwarded by hand.
FORWARD_SECONDS_PER_MESSAGE = 2.0
MAX_FLOOD_WAIT_RETRIES = 3  # Times a queued send waits out a FloodWait and retries
