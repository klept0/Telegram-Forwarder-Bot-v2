RESOURCE_FILE_PATH = "resources"
CHAT_FILE_PATH = f"{RESOURCE_FILE_PATH}/chats.json"
CREDENTIALS_FILE_PATH = f"{RESOURCE_FILE_PATH}/credentials.json"
FORWARD_CONFIG_FILE_PATH = f"{RESOURCE_FILE_PATH}/forwardConfig.json"
HISTORY_FILE_PATH = f"{RESOURCE_FILE_PATH}/history.json"
IGNORE_CHATS_FILE_PATH = f"{RESOURCE_FILE_PATH}/ignoreChats.json"
WANTED_USER_FILE_PATH = f"{RESOURCE_FILE_PATH}/wantedUser.json"
FORWARD_PROGRESS_FILE_PATH = f"{RESOURCE_FILE_PATH}/forward_progress.json"
LIVE_STATE_FILE_PATH = f"{RESOURCE_FILE_PATH}/live_state.json"

MEDIA_FOLDER_PATH = "media"
PHRASE_LOG_FOLDER_PATH = "logs"

SESSION_FOLDER_PATH = "sessions"
SESSION_PREFIX_PATH = f"{SESSION_FOLDER_PATH}/session_"

# Forwarding configuration constants
DEFAULT_CHUNK_SIZE = 500  # Messages per chunk when retrieving from Telegram
DEFAULT_BATCH_SIZE = 50  # Messages to process before saving progress
DELETE_BATCH_SIZE = 100  # Telegram's max message IDs per delete request
CONNECTION_RETRY_DELAYS = (5, 15, 30, 60)  # Seconds between retries while offline
MAX_LIVE_SEND_ATTEMPTS = 5  # Refusals before live forwarding drops a message
MAX_FLOOD_WAIT_RETRIES = 3  # Times a queued send waits out a FloodWait and retries
