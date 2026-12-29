# Telegram Forwarder Bot v2

[![Python Version](https://img.shields.io/python/required-version-toml?tomlFilePath=https%3A%2F%2Fraw.githubusercontent.com%2Fklept0%2FTelegram-Forwarder-Bot-v2%2Fmain%2Fpyproject.toml&label=python&color=blue)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Release](https://img.shields.io/github/v/release/klept0/Telegram-Forwarder-Bot-v2?color=0A66C2)](https://github.com/klept0/Telegram-Forwarder-Bot-v2/releases/latest)
[![CI](https://github.com/klept0/Telegram-Forwarder-Bot-v2/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/klept0/Telegram-Forwarder-Bot-v2/actions/workflows/ci.yml)
[![Docker](https://img.shields.io/badge/docker-supported-2496ED.svg?logo=docker&logoColor=white)](docker-compose.yml)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-009688.svg?logo=fastapi&logoColor=white)](web/app.py)
[![Telethon](https://img.shields.io/badge/Telethon-1.40+-2CA5E0.svg)](https://codeberg.org/Lonami/Telethon)

Forward Telegram messages between chats from your own account, either live as
they arrive or from a chat's history. Use it from a terminal menu, a small web
dashboard, or unattended in Docker.

## Contents

- [Features](#features)
- [Before you start](#before-you-start)
- [Quick start](#quick-start): [Docker](#docker) or [Python](#python)
- [Which option do I use?](#which-option-do-i-use)
- [Forwarding](#forwarding): [live](#live-forwarding), [takedown notices](#takedown-notices), [sending speed](#sending-speed)
- [Watch Chat for Phrase → File](#watch-chat-for-phrase--file)
- [Web dashboard](#web-dashboard)
- [Run at Windows startup](#run-at-windows-startup)
- [Where your data lives](#where-your-data-lives)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)

## Features

- 🔄 **Live forwarding** from any number of source chats. It catches up on what it missed after a restart
- 📚 **History forwarding**, oldest-first, by month, several months, or a date range in any timezone
- 🔍 **Keyword and media filters**: only messages matching a keyword, or only files, photos and videos
- 🧵 **Threads and albums kept**: replies stay replies, and albums arrive as albums
- ⏯️ **Resumable, with dry runs**: interrupted runs continue without duplicates, and a dry run counts matches before anything is sent
- 🧹 **Takedown cleanup**: messages Telegram has replaced with a takedown notice are deleted from your live destinations
- 🐢 **Paced sending** that stays under Telegram's hourly forwarding limit
- 📝 **Phrase watch → file**: log every new message containing a phrase to a Markdown file
- 🌐 **Web dashboard** and REST API, behind an API key
- 👥 **Multiple accounts**

## Before you start

> [!WARNING]
> This bot logs in as **your personal Telegram account** (not a bot account)
> and acts on its behalf.
>
> - **It deletes messages.** Live forwarding permanently deletes
>   [takedown notices](#takedown-notices) from destination chats, for everyone.
> - **Account limits:** Telegram may restrict accounts that forward large
>   volumes. The bot [paces its sends](#sending-speed), but very large history
>   runs are still at your own risk.
> - **Protected chats:** messages from chats with *Restrict saving content*
>   enabled can't be forwarded.
> - **One process per account:** the menu, `--live` and a dashboard that is
>   connected to Telegram can't use the same account at the same time. The
>   second one to start is refused.
> - **Your session file is your account:** anyone with `sessions/` can act as
>   you. It's gitignored; keep it that way.

You'll need:

- Docker, or Python 3.10 or newer
- A Telegram **API ID** and **API hash**:
  1. Sign in at [my.telegram.org](https://my.telegram.org) with your phone number
  2. Open **API development tools** and create an application
  3. Copy the `api_id` and `api_hash`

## Quick start

### Docker

1. Get the code and create `.env`:

   ```bash
   git clone https://github.com/klept0/Telegram-Forwarder-Bot-v2.git
   cd Telegram-Forwarder-Bot-v2
   cp .env.example .env
   ```

   Set `API_KEY` in `.env` to a long random value. Docker Compose needs it to
   be set even if you don't use the dashboard.

2. Log in and set up through the menu. Follow [First run](#first-run), then
   exit:

   ```bash
   docker compose run --rm telegram-forwarder
   ```

3. Start the bot in the background:

   ```bash
   docker compose up -d --build
   ```

This runs the **menu** in the background. Open it with
`docker attach telegram-forwarder-bot`, and press Enter if it doesn't redraw.
Detach **without stopping it** with `Ctrl+P` then `Ctrl+Q`; `Ctrl+C` stops the
container.

#### Live forwarding without the menu

To start live forwarding by itself, and keep the dashboard running beside it,
create `docker-compose.override.yml` next to `docker-compose.yml`:

```yaml
services:
  telegram-forwarder:
    command: ["python", "main.py", "--live"]
  web:
    profiles: !reset []
    environment:
      - WEB_CONNECT_TELEGRAM=false
```

Then run `docker compose up -d --build`. Before the first start, run **Live
Forward Messages** once from the menu so its settings are saved. `!reset`
needs Docker Compose 2.24 or newer. Leave the `web` part out if you don't want
the dashboard.

Both containers start again whenever Docker starts, unless you stopped them.

#### Everyday commands

| Task | Command |
| :-- | :-- |
| Follow the log | `docker compose logs -f telegram-forwarder` |
| Update | `git pull`, then `docker compose up -d --build` |
| Stop | `docker compose down` |

`resources/`, `sessions/`, `media/` and `logs/` are mounted from the project
folder, so they survive rebuilds.

### Python

```bash
git clone https://github.com/klept0/Telegram-Forwarder-Bot-v2.git
cd Telegram-Forwarder-Bot-v2
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e .
python main.py
```

Always run the bot and the dashboard **from the project root**. Data paths
like `resources/` are relative to the current directory.

To start live forwarding without the menu, use `python main.py --live`. With
more than one account, add `--account PHONE`.

### First run

1. Enter your **API ID**, **API hash**, and **phone number** (international
   format, e.g. `+15551234567`).
2. Enter the **login code** Telegram sends you and, if you use two-step
   verification, your **password**. You won't be asked again: the session is
   saved under `sessions/`, and the credentials in
   `resources/credentials.json`.
3. Choose **List Chats**. **Do this before anything else:** every chat picker
   reads the list it saves. Run it again whenever you join new chats.
4. Pick what you want to do from the table below. For history forwards, try a
   **dry run** first.

## Which option do I use?

| Option | Works on | Filters | Resumable | Dry run | Replies & albums kept |
| :-- | :-- | :-- | :-- | :-- | :-- |
| **Live Forward Messages** | New messages, until Ctrl+C. Catches up on messages missed since the last run | — | — | — | ✅ |
| **Past Forward Messages** | History, oldest-first | Date range | ✅ | ✅ | ✅ |
| **Forward Media Files** | History, files/photos/videos only | Date range, keyword | ✅ | ✅ | ✅ |
| **Keyword Search + Forward** | History (Telegram search when a keyword is given) | Keyword (optional), date range, max messages per run | ✅ with a start **and** end date | ✅ | ❌ sent as individual messages |
| **Watch Chat for Phrase → File** | New messages, until Ctrl+C | Phrase | — | — | Writes to a file, doesn't forward |

**Resumable** means re-running the same source, date range, and filters picks
up after the last message already forwarded, whether the previous run finished
or was interrupted, so nothing is sent twice. To deliberately start a range
over, use **Clear Forward Progress Cache** first. That clears progress for
*every* chat and range.

Two more things to know about resumable runs:

- **Failed sends are retried.** If Past Forward or Forward Media Files can't
  send a message, the next run of the same range tries it again before it
  continues. A message that can never be sent (for example, from a protected
  chat) is tried on every run.
- **Keyword Search + Forward stops at its limit.** With a start and end date
  it works oldest-first and stops after the maximum number of messages. It
  then prints "Stopped at the N-message limit". Run it again to continue from
  that point. Without both dates it takes the newest matches up to the limit
  and can't resume.

### Main menu

1. **Add/Update Credentials**: add another account's API credentials. They are saved after a successful login; a phone number that is already saved is replaced
2. **List Chats**: refresh the saved chat list
3. **Delete My Messages**: delete every message you sent in your groups, except chats on the ignore list (⚠️ irreversible)
4. **Find User Messages**: print a user's recent messages from every group/channel (chat, date, text, link) and the total found
5. **Live Forward Messages**
6. **Past Forward Messages**
7. **Keyword Search + Forward**
8. **Forward Media Files (Files/Images)**
9. **Switch Account**
10. **Clear Forward Progress Cache**
11. **Watch Chat for Phrase → File**
12. **Exit**

## Forwarding

### Source and destination pairs

Live and Past forwarding use saved **source → destination** pairs. Choose
**New settings** to pick pairs (select **Stop** when done), or reuse the saved
ones. You're then asked for a date filter (none, one month, several months,
or a custom range) and, if you choose one, a timezone (UTC, your local zone,
or any IANA name like `America/New_York`) and whether to dry-run. These only
affect Past forwarding; Live forwarding ignores them.

Pairs can be enabled or disabled from the web dashboard. Disabled pairs show
as `[disabled]` and are skipped.

### Replies and albums

- **Replies:** if the message being replied to was forwarded earlier, the
  reply is forwarded as a reply to that copy, still showing "Forwarded from".
  If the original wasn't forwarded (e.g. it's outside the date range), or its
  copy was deleted from the destination, the reply is forwarded normally.
- **Albums:** photos and videos sent together are forwarded together.
- **Service messages** ("X joined the group", "pinned a message") are not
  forwarded.

### Live forwarding

When Live Forward starts from the menu or with `--live`, it first forwards
what each source posted since live forwarding last ran, and retries live
sends that failed. Live forwarding started from the web dashboard doesn't
catch up.

- A pair that has never run live starts from its newest message, so it never
  forwards a whole chat.
- A message that Telegram refuses 5 times is dropped, with a log line.

Every forward is logged:

```text
2026-11-16 17:15:06 Forwarded message 1138433 from -1001234567890 as 86396 in -1009876543210
```

### Live filters

Live Forward can skip some of a source's messages, which also leaves more of
Telegram's hourly limit for the rest. **By default it skips emoji-only
messages, stickers, voice messages, audio, and anything containing
"copyright".** To change that, or to skip nothing, open the dashboard, click
**Filters** on a
forwarding configuration and choose:

- **Types:** text, emoji only, photos, videos, GIFs, stickers, voice messages, audio, round
  videos, files, polls, or other. Text with a link preview counts as text, and
  so does text that merely includes emoji.
- **Words or phrases:** a message containing any of them is skipped, in upper
  or lower case, anywhere in the text or caption.

Then restart live forwarding (`docker compose restart telegram-forwarder` for
Docker). Messages still waiting at that point are filtered too. In an album,
only items of a skipped type are left out, but a matching word skips the whole
album. Skipped messages are not forwarded later if you remove the filter.
Filters don't affect the other forwarding modes.

### Takedown notices

While live forwarding runs, the bot searches each destination when it starts
and once a day after that. It **permanently deletes, for everyone**, any
message that contains or is shown as one of these notices, whoever posted it:

- "This message couldn't be displayed on your device due to copyright infringement."
- "This channel can't be displayed because it violated Telegram's Terms of Service."

Messages like these are also no longer forwarded. Source chats are never
touched. Deleting other people's posts needs admin rights in the destination.

Notices are deleted while the search is still running, even when forwards are
waiting. A chat with hundreds of thousands of messages can take an hour or
more to search. The log shows each step:

```text
Searching -1009876543210 for takedown notices
Deleted 2 takedown notice(s) from -1009876543210: 86396, 86397
Takedown search of -1009876543210 finished: 5120 message(s) checked, 2 notice(s) deleted
```

To change the list, edit `TAKEDOWN_NOTICES` in `source/utils/Constants.py`.

### Sending speed

In testing in December 2026, Telegram allowed an account 2,000 forwarded messages per hour,
counting each item of an album, and then blocked forwarding until the hour was
over. The bot therefore allows 2 seconds per forwarded message, or 1,800 an
hour. An album of 5 takes 10 seconds. The first message after a quiet spell is
sent right away.

This applies to every kind of forward. If Telegram still asks the bot to wait,
it waits and retries instead of dropping the message. Messages you forward by
hand probably count towards the same limit.

Every 10 minutes the live log shows how far behind the bot is. Each album item
counts as one message:

```text
2026-12-27 09:10:00 Live status: 312 message(s) waiting, oldest posted 14m ago; 345 received (photo 200, text 120, sticker 25), 25 skipped by filters
```

"Received" covers the time since the previous status line. If the age keeps
growing from day to day, the sources post more than the bot can send: use
[live filters](#live-filters) to skip some of it.

To change the pace, edit `FORWARD_SECONDS_PER_MESSAGE` in
`source/utils/Constants.py`.

### Progress of history runs

History runs show progress against a total. For a whole chat it is the chat's
message count. For a date range or a resumed run it is an **estimate** from
the message IDs, a little high when messages were deleted. A dry run gives the
exact count.

## Watch Chat for Phrase → File

Pick a chat, type a phrase, and choose an output file (default
`logs/phrase_<chat_name>.md`). Every new message containing the phrase
(case-insensitive, anywhere in the text or caption) is appended until you
press Ctrl+C. Each entry has its UTC time, the sender (in groups), a link to
the message, and the text:

```markdown
## 2026-10-13 14:05:09 UTC

[Open in Telegram](https://t.me/c/1234/2)

> ALERT: server down in eu-1
```

Multi-line posts keep one line per entry. Re-running with the same file keeps
appending to it, and you can name it `.txt` if you prefer. Only messages that
arrive while the watch runs are logged.

## Web dashboard

The dashboard shows bot status and the send queue, browses chats, runs keyword
forwards, manages source → destination pairs, and starts or stops live
forwarding. It never asks for a Telegram login; it reuses the session from the
[first run](#first-run).

Only one process can use an account, so choose how to run it:

| | Beside the live bot | Instead of the bot |
| :-- | :-- | :-- |
| Setting | `WEB_CONNECT_TELEGRAM=false` | default |
| View and edit pairs | ✅ restart the bot to apply changes | ✅ stop and start forwarding to apply changes |
| List chats, keyword forward, start/stop forwarding | — | ✅ |
| Status shown | The live bot's status and queue, or "Live bot not running" | Live status and queue |

**With Docker**, run it beside the bot with the
[override file](#live-forwarding-without-the-menu), or instead of the bot:

```bash
docker compose stop telegram-forwarder
docker compose --profile web up -d --build web
```

**With Python**, copy `.env.example` to `.env`, set `API_KEY`, and run
`python web/app.py` from the project root.

Then open <http://localhost:8000>. The page asks for the `API_KEY` once and
remembers it in that browser.

| Setting in `.env` | Default | Meaning |
| :-- | :-- | :-- |
| `API_KEY` | none, required | Secret for the dashboard and API |
| `WEB_HOST` | `127.0.0.1` | Address to listen on. Only use `0.0.0.0` behind a reverse proxy |
| `WEB_PORT` | `8000` | Port |
| `WEB_CONNECT_TELEGRAM` | `true` | `false` leaves Telegram to the live bot |

With Docker, only `API_KEY` is read from `.env`. The other settings are in the
compose file, which publishes the dashboard on `127.0.0.1:8000` only.

For the REST API, see [web/README.md](web/README.md#api-endpoints).
Interactive API docs are at <http://localhost:8000/docs>.

## Run at Windows startup

Without Docker, this scheduled task starts Live Forward at logon, without the menu.

Prerequisites:

1. Run `python main.py` once and log in, so the session file exists.
2. In the menu, run **Live Forward** once and save its settings. The startup run uses those saved settings.

Install the scheduled task (from the project root, in PowerShell):

```powershell
.\scripts\install-startup-task.ps1
```

Remove it:

```powershell
.\scripts\install-startup-task.ps1 -Uninstall
```

The launcher restarts the bot after errors such as no network at boot. It stops
retrying when the bot needs a human, such as a login. The task also starts
again every 5 minutes if the launcher itself was stopped (change this with
`-WatchdogMinutes`). Logs go to `logs\live.log`
(the previous log is kept as `logs\live.log.1` after 10 MB). Each start,
catch-up, error and forward is logged. A forward looks like this:

```text
2026-11-16 17:15:06 Forwarded message 1138433 from -1001234567890 as 86396 in -1009876543210
```

Only one process can use the session at a time, and the bot refuses to start
when another one has it. Stop the task before you open the menu:

```powershell
Stop-ScheduledTask -TaskName TelegramForwarderLive
```

Stopping the task may not stop the `python` process it started. If you still
see it, check with `Get-Process python` and stop that process before you open
the menu. If you open the menu first instead, the task can't connect and
retries every 30 seconds until you close the menu.

## Where your data lives

| Path | Contents | If deleted |
| :-- | :-- | :-- |
| `resources/credentials.json` | API ID, API hash, phone number (owner-only permissions) | You re-enter credentials |
| `sessions/` | Logged-in Telegram session, plus a `.lock` file while a process uses it | You log in again with a code |
| `resources/chats.json` | Chat list from **List Chats** | Run **List Chats** again |
| `resources/forwardConfig.json` | Saved source → destination pairs | Saved forwarding settings are lost |
| `resources/forward_progress.json` | Resume points for history forwards, and the messages to retry | The next run starts from the beginning |
| `resources/history.json` | Source → destination message IDs, used to thread replies and skip messages already sent | Replies to earlier forwards aren't threaded |
| `resources/live_state.json` | Where Live Forward got to for each pair, and the live sends to retry | The next Live Forward start doesn't catch up |
| `resources/live_status.json` | What the dashboard shows about the live bot | Recreated within 10 seconds while live forwarding runs |
| `resources/history.jsonl` | Mappings added since the bot last started; merged into `history.json` on the next start | The newest mappings are lost |
| `logs/phrase_*.md` | Phrase-watch output | Recreated on the next match |
| `.env` | Web dashboard settings, including your API key | The dashboard refuses API requests |

All of these are gitignored.

## Troubleshooting

| Symptom | What to do |
| :-- | :-- |
| A chat is missing from the picker, or the picker is empty | Run **List Chats** to refresh the saved list. |
| `Rate limited by Telegram; waiting Ns before retrying…` | The account reached Telegram's hourly limit, often because messages were also forwarded by hand or by another app. The bot waits as long as Telegram asks and retries (up to 3 times). Leave it running. See [Sending speed](#sending-speed). |
| `Queue Worker Error (message(chat=…, id=…))` | That one message failed, often because the source chat restricts saving content. Past Forward and Forward Media Files try it again on the next run of the same range, Live Forward on its next start. |
| `This Telegram session is already in use by another process` | The menu, `--live` (or the startup task) or the dashboard already uses this account. Stop it, then start again. |
| `Stopped at the N-message limit` | Keyword Search + Forward reached its maximum. Run it again to continue. |
| Re-running a range forwards nothing | That range already completed. Use **Clear Forward Progress Cache** to redo it. |
| A forwarded reply isn't shown as a reply | Its original wasn't forwarded (e.g. outside the date range), so it was forwarded normally. |
| Asked for a login code again | The session was deleted or revoked (Telegram → Settings → Devices). Log in again. |
| Dashboard shows "Not Initialized" | There is no logged-in session yet, or the bot is using the account: complete the [first run](#first-run) or stop the bot, then restart the dashboard. |
| Dashboard shows "Live bot not running" | The bot hasn't saved its status for a minute. Check that `--live` is running, and look at its log. |
| API returns `503` "missing API_KEY" | Set `API_KEY` in `.env` and restart the dashboard. |
| API returns `401` | Wrong key. The page asks for it again. |
| Start Forwarding says "No enabled forwarding configurations" | Add a configuration, or enable one. |
| `required variable API_KEY is missing a value` | Docker Compose needs `API_KEY` in `.env`, even if you don't use the dashboard. |
| Takedown notices aren't deleted | Look for `Takedown sweep failed` in the log. Deleting other people's posts needs admin rights in the destination. A large chat takes a while to search. |
| Docker bot container keeps restarting | Make sure `docker-compose.yml` has `stdin_open: true` and `tty: true` for `telegram-forwarder`, then `docker compose up -d --build`. With `--live`, read the log: it needs a logged-in account and saved Live Forward settings. |
| Files appear in an unexpected `resources/` or `logs/` folder | You started it outside the project root. `cd` there first. |

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the
development setup, the checks CI runs, the project layout, and how releases
are made. Changes are recorded in [CHANGELOG.md](CHANGELOG.md).

Questions or problems? Open an
[issue](https://github.com/klept0/Telegram-Forwarder-Bot-v2/issues). If the
project helps you, a ⭐️ is appreciated.

## License and credits

MIT License, see [LICENSE](LICENSE). Based on the
[original Telegram Forwarder Bot](https://github.com/MohammadShabib/Telegram-Forwarder-Bot)
by Mohammad Shabib.

Built with [Telethon](https://codeberg.org/Lonami/Telethon),
[Rich](https://github.com/Textualize/rich),
[InquirerPy](https://github.com/kazhala/InquirerPy),
[FastAPI](https://github.com/tiangolo/fastapi),
[Pydantic](https://github.com/pydantic/pydantic) and
[Uvicorn](https://github.com/encode/uvicorn).
