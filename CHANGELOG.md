# Changelog

All notable changes to this project will be documented in this file.

Maintenance policy: keep this as a running changelog. Every project update must append a new versioned entry that includes what changed and, when relevant, a before/after behavior delta.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- **Live filters.** Each source can skip message types (text, emoji-only messages, photos, videos, GIFs, stickers, files and so on) and messages containing given words or phrases, so a busy source stays within Telegram's hourly limit. Set them with **Filters** in the dashboard or `PUT /api/forwards/{source_id}/filters`, then restart live forwarding. They also apply to catch-up and to retries. **On by default, also for pairs you already have:** emoji-only messages, stickers, voice messages, audio, and anything containing "copyright" are no longer forwarded live until you change the filters.
- **The live status line shows what came in** since the previous one, by type, and how much the filters skipped.
- **The dashboard can run beside the live bot.** With `WEB_CONNECT_TELEGRAM=false` it never connects to Telegram, so it can start automatically without taking the session from the bot. Forwarding configurations can still be viewed and edited. The default is unchanged.
- **The dashboard shows the live bot's status when it runs beside it.** With `WEB_CONNECT_TELEGRAM=false` it said "Not Initialized" with zero counts even while the bot was forwarding. The bot now saves its status to `resources/live_status.json` every 10 seconds, and the dashboard shows it, or "Live bot not running" once it is more than a minute old. The page also refreshes the status every 10 seconds.
- **The live log shows how far behind the bot is.** Every 10 minutes it prints how many messages are waiting to be sent and when the oldest was posted, e.g. `Live status: 312 message(s) waiting, oldest posted 14m ago`, or `up to date, nothing waiting`.

### Fixed

- **Takedown notices waited behind the forward backlog.** Deletions went through the same queue as forwards, and only after the whole destination had been searched, so a backlog or rate limit held them up for hours. They now run on their own, while the search is still going. The log also shows when a search starts, and how many messages it checked and deleted.
- **Forwarding hit Telegram's hourly limit.** Telegram allows about 2000 forwarded messages per hour, counting each album item. The bot sent them in about 30 minutes and was then blocked for the rest of the hour. Forwards are now spaced at 2 seconds per message (1800 per hour), so a large backlog moves steadily. To change it, edit `FORWARD_SECONDS_PER_MESSAGE` in `source/utils/Constants.py`.

## [2.7.0] - 2026-12-25

### Added

- **Takedown notices are deleted from live destinations.** While live forwarding runs (menu, `--live` or web dashboard), every enabled pair's destination is searched at start and once a day for messages showing "This message couldn't be displayed on your device due to copyright infringement." or "This channel can't be displayed because it violated Telegram's Terms of Service.", and they are deleted for everyone. Each deletion is logged. Live Forward also no longer forwards such messages.
- **Live Forward catches up after a restart.** When Live Forward starts from the menu or with `--live`, it first forwards what each source posted since live forwarding last handled a message. A pair that has never run live starts from its newest message, so it never forwards a whole chat. Live forwarding started from the web dashboard doesn't catch up.
- **A log line per live forward.** Live mode printed only startup, catch-up and error lines, so `logs/live.log` couldn't show whether anything was forwarded. It now prints one timestamped line per forwarded message or album, e.g. `2026-11-16 17:15:06 Forwarded message 1138433 from -1001234567890 as 86396 in -1009876543210`. Bulk history runs stay quiet; they have their own progress output.
- **One process per Telegram session.** The menu, `--live` and the web dashboard used to open the same session file together, which failed with "database is locked" and made them compete for updates. The second process to connect is now refused with "This Telegram session is already in use by another process". The lock is a `.lock` file next to the session and is dropped when the process ends.

### Changed

- **Keyword Search + Forward with a start and end date now works oldest-first.** Before: it took the newest matches up to the limit and saved the newest ID as the resume point, so the older matches beyond the limit were never forwarded. After: it scans oldest-first from the resume point, stops at the limit with "Stopped at the N-message limit", and the next run continues from there. Without both dates it still takes the newest matches and can't resume.
- **The Docker `web` service is opt-in.** Before: `docker compose up -d` started the bot and the dashboard on the same session. After: only the bot starts; run the dashboard instead of the bot with `docker compose --profile web up -d --build web`.
- **Credentials are saved after a successful login,** not before, so a mistyped API ID or phone number is no longer stored. Saving a phone number that is already stored replaces that entry instead of adding a duplicate.
- **History mappings are appended to `resources/history.jsonl`** and merged into `history.json` when the bot next starts, instead of rewriting the whole of `history.json` for every forwarded message.
- README and `web/README.md` updated for the changes in this entry.
- **The startup task relaunches itself.** `scripts/install-startup-task.ps1` now adds a second trigger that starts the task again every 5 minutes (`-WatchdogMinutes`), plus restart-on-failure settings. Before: if the launcher loop was killed, live forwarding stayed down until the next logon. After: it is started again within a few minutes. While the launcher is running the extra trigger does nothing. Run the script again to update an installed task.

### Fixed

- **A failed live send was lost.** Catch-up resumed after the newest message in `history.json`, so when one message failed and a later one was sent, a restart never went back for the first. Failed live sends are now saved in `resources/live_state.json` and retried on the next start. A message Telegram itself refuses 5 times is dropped, with a log line.
- **Catch-up could forward a large backlog.** Past Forward and Live Forward shared one history, so starting Live after a Past Forward of an old date range forwarded everything posted since that range. Live Forward now keeps its own resume point per source and destination in `resources/live_state.json`. **On the first start after this update there is no saved resume point yet, so that one start doesn't catch up.**
- **Queued sends were dropped during a short connection loss.** They are now retried after 5, 15, 30 and 60 seconds.
- `requirements.txt` pinned `aiofiles~=1.0`, a version that was never published, so `pip install -r requirements.txt` and the Docker build failed. It now pins `aiofiles~=25.1`.
- **Tests wrote to the real data files.** Running the test suite added fake mappings to `resources/history.json`. Tests now use temporary paths for history, progress and sessions.
- **A new date range could start past unforwarded messages.** A progress entry saved by an older version (keyed by the bare source ID) was applied to every run for that source. It now applies only to a run with no date range, media filter or keyword.
- **Failed sends were recorded as forwarded.** In Past Forward and Forward Media Files a send that failed for good was still counted in the saved resume point, so it was never tried again. Failed message IDs are now stored with the progress entry and retried by the next run of the same range.
- **"System local timezone" was always UTC.** It now returns the machine's IANA zone (via `tzlocal`), falling back to UTC.
- **Delete My Messages returned before the deletes ran.** It now waits for the queued deletes to finish.
- **Find User Messages crashed on a first run** when `resources/wantedUser.json` didn't exist.
- **A failing menu action exited the bot.** It now prints the error and returns to the menu.
- **Catch-up could forward a message twice** when a live handler queued the same message while catch-up was running.
- **Service messages were forwarded** ("X joined the group", "pinned a message"). They are now skipped.
- **A reply was lost when its parent's copy had been deleted from the destination.** It is now forwarded without the reply link.
- **The history progress total was wrong.** It was a guess (100 messages per day of the range, or 1000); it now uses the chat's message count, or the span of message IDs for a date range or a resumed run.
- **The web dashboard could hang at startup waiting for a login code.** It now never prompts; without a logged-in session it starts with no Telegram connection.
- **XSS in the web dashboard.** Chat titles and other Telegram-supplied text were inserted as HTML. They are now escaped.
- **`POST /api/keyword-forward` accepted bad input.** A malformed date silently dropped the date filter and forwarded everything. Dates must now be `YYYY-MM-DD`, `start_date` must not be after `end_date`, `timezone_name` must be an IANA name and `limit` must be 1 to 5000; anything else returns `422`.
- **Console output could be garbled or crash on text containing `[`.** Chat titles, usernames and error messages are now escaped before Rich prints them.
- **The `telegram-forwarder` entry point didn't resolve** after `pip install`, because `main.py` wasn't packaged.

### Removed

- Unused code: `Telegram.download_media` and the `DEFAULT_RATE_LIMIT_DELAY` constant.
- Unused dependencies: `prompt`, `loguru` and `aiofiles`.

## [2.6.0] - 2026-11-01

### Added

- **Headless live forwarding for startup:** `python main.py --live` starts Live Forward with no prompts, using the saved session and saved Live Forward settings. `--account PHONE` picks the account when more than one is saved (it requires `--live`). The normal `python main.py` menu is unchanged.
  - Exit codes in `--live` mode: `2` means a permanent problem that a restart won't fix (no credentials, no saved settings, not logged in, unknown account). `1` means any other error, which is retryable. `0` means a clean stop.
- **Windows startup scripts:** `scripts/run-live.ps1` runs `--live` and restarts it after retryable failures (for example, no network at boot), logging to `logs/live.log` (rotated to `live.log.1` past 10 MB). `scripts/install-startup-task.ps1` registers it as a per-user scheduled task that starts at logon (`-Uninstall` removes it).

### Changed

- The README's Python badge now reads `requires-python` from `pyproject.toml` on `main`, so it updates automatically when the minimum Python version changes, like the release badge already does.

## [2.5.1] - 2026-10-14

### Fixed

- **Replies lost their threading when forwarded.** `forward_messages` can't set a reply target, so every forwarded reply arrived as a standalone message, even though `history.json` recorded where each parent went. Replies are now forwarded with Telegram's `reply_to` pointing at the parent's copy, keeping the "Forwarded from" header, in live, past, and media forwarding. The reply target is looked up when the message is actually sent, not when it's queued, so a parent forwarded just before its reply is found. Replies to messages that weren't forwarded are forwarded normally.
- **Albums were split up by Past Forward and Forward Media Files.** History forwarding sent each photo/video of an album as a separate message. Consecutive messages sharing an album (`grouped_id`) are now forwarded together, including albums that straddle a fetch-chunk boundary. Live forwarding already kept albums intact.
- **The web dashboard's Start/Stop Forwarding buttons did nothing.** `POST /api/start-forwarding` and `/api/stop-forwarding` returned success without acting. They now start live forwarding for every enabled configuration and stop it again; `/api/status` reports `Live forwarding` while it runs. Start returns `400` when nothing is enabled and `409` if already running; stop returns `409` if not running. The dashboard shows these errors instead of a blank alert.
- **Find User Messages found messages but never showed them.** Matches were handed to an empty placeholder. Each match is now printed with its chat, date, text, and link, followed by a total.
- **The Docker bot container couldn't run detached.** It runs the interactive menu, which exits immediately without a terminal ("Input is not a terminal"), so `docker compose up -d` left it in a restart loop. `docker-compose.yml` now gives it a TTY (`stdin_open`/`tty`), and the README explains using the menu with `docker attach telegram-forwarder-bot` and detaching with `Ctrl+P`, `Ctrl+Q`.
- README accuracy pass: the version badge (stuck at 2.3.0) now shows the latest GitHub release automatically, a CI badge was added, and the Telethon badge reads 1.40+. Feature claims now match the code (type-hints, env-var and progress-estimate wording, and Delete My Messages' scope). The project tree lists the real files, Docker commands use `docker compose`, and the unused Loguru acknowledgment is gone. `web/README.md` no longer suggests starting the dashboard from inside `web/`, which made it look for credentials in `web/resources/`.

### Changed

- README reorganized for new users and cut from about 550 to 320 lines. New sections: **Before you start** (risks of automating a personal account, protected chats, one live job at a time, session-file safety), a **First run** walkthrough (including that **List Chats** must run before any chat picker works), a **Which option do I use?** comparison of the five modes (noting that Keyword Search + Forward doesn't keep replies or albums), **Where your data lives**, and **Troubleshooting**. The three install paths are merged into one, and plain `pip install -e .` replaces `.[dev]`/`.[web]` for users. The Web API section is now a table with a `keyword-forward` example and a pointer to the interactive docs at `/docs`. The feature list is down from 17 bullets to 8.
- Developer material moved from the README to a new `CONTRIBUTING.md`: setup, CI checks, pull request and changelog rules, releasing, project layout, and architecture.
- Minimum Telethon version raised from 1.39 to **1.40**, the first release whose forward request supports `reply_to` (`requirements.txt`: `telethon~=1.40`; `pyproject.toml`: `telethon>=1.40.0`).

## [2.5.0] - 2026-10-14

### Added

- New `Watch Chat for Phrase → File` menu option (`source/service/PhraseWatcher.py`, `source/dialog/PhraseWatchDialog.py`, `Telegram.watch_phrase`). It watches one chat live and appends every new message containing a phrase (case-insensitive) to a Markdown file, `logs/phrase_<chat>.md` by default. Each entry has a UTC timestamp, the sender (in groups), a link to the message, and the quoted text. The file is created with a header on first use and appended to on later runs. Multi-line posts, like a schedule with one game per line, keep one line per entry when viewed as Markdown.
- Automatic GitHub releases: when a push to `main` passes CI and `pyproject.toml`'s version has no `v<version>` tag yet, the CI `release` job tags the commit and publishes a release with that version's `CHANGELOG.md` section as its notes (via `.github/scripts/changelog_section.py`) and the built package attached. If the version has no CHANGELOG section, GitHub's generated notes are used. See "Releasing" in the README.

## [2.4.0] - 2026-10-13

### Added

- New `Forward Media Files (Files/Images)` menu option (`source/dialog/MediaForwardDialog.py`, `Telegram.forward_media_files`) to forward only messages that carry a file/photo/video from a source chat's history, optionally filtered by keyword, in the order they were originally posted. Shares the same resumable progress tracking, date-range selection, and dry-run flow as `Past Forward Messages`.
- Dry-run preview for both `Past Forward Messages` and the new media forward now reports the **exact total count** of matching messages/files (not an estimate), and labels the count as "files" vs "messages" depending on mode.
- Extracted the shared month/date-range/timezone/dry-run prompts out of `ForwardDialog` and `KeywordForwardDialog` into a new `source/dialog/DateRangeDialog.py` mixin, reused by the new `MediaForwardDialog` — removes ~150 lines of duplicated dialog code across the three forwarding flows.
- Web dashboard now supports **dark mode**: a toggle button in the header switches between light/dark, defaults to the browser's `prefers-color-scheme`, and remembers the choice in `localStorage`. Colors were moved to CSS custom properties (`web/static/style.css`) so both themes share one set of component styles.
- The "Forwarding Configurations" and "Available Chats" sections on the web dashboard are now collapsible (`<details>`/`<summary>`), so a long chat list no longer forces you to scroll past it to reach other controls.
- `Keyword Search + Forward` is now resumable when a date range is selected: re-running the exact same source/date-range/keyword combination — whether the previous run finished or was interrupted — skips messages already forwarded and only sends what hasn't been sent yet, using the same `Clear Forward Progress Cache`-clearable progress tracking as `Past Forward Messages`/`Forward Media Files`. Extracted the persistence logic shared by all three into `source/service/ForwardProgress.py` rather than duplicating it a third time.
- Dry-run preview for `Keyword Search + Forward` now reports how many messages **remain to forward** (accounting for what's already been sent when resuming), instead of always reporting `0`.

### Changed

- `keyword` is no longer a required field for `Keyword Search + Forward` (CLI dialog and `POST /api/keyword-forward`) — leaving it blank now forwards every message in the selected range instead of blocking with a "Keyword cannot be empty" validation error.

### Fixed

- **Interrupted forwards could permanently skip messages.** `Past Forward Messages`, `Forward Media Files` and `Keyword Search + Forward` saved resume progress as soon as a message was *enqueued*, and marked the run completed before the send queue drained. Stopping the bot (Ctrl+C, crash, `docker stop`) with messages still queued meant the next run resumed past them and they were never sent. Progress is now saved only after the queue has drained (`MessageQueue.join()`), so it never runs ahead of what was actually forwarded.
- **A crash mid-write could corrupt `forward_progress.json` and re-forward everything.** Progress and `history.json` were written in place; a half-written file failed to parse, resume fell back to message 0 (duplicating the whole range), and the next save wiped every other chat's progress. Both are now written atomically (temp file + `os.replace`) via the new `source/utils/FileUtils.write_json_atomic`.
- **`Delete My Messages` never deleted anything.** It compared `message.from_id` (a Telethon `Peer` object) to an integer user ID, which never matches. It now asks Telegram for only your own messages (`from_user="me"`) and deletes them in batches of 100 instead of one request per message.
- **The web dashboard's enable/disable toggle didn't persist and wasn't honoured.** `ForwardConfig` silently dropped the `enabled` field when reading `forwardConfig.json`, so every config always came back enabled. It's now a real field (default `true`, so existing files are unaffected); disabled configs are skipped by `Live Forward Messages`/`Past Forward Messages` and shown as `[disabled]` in the saved-settings prompt, and `POST /api/forwards` now respects the `enabled` value it was sent.
- Choosing **Stop** at the destination prompt while creating new forward settings silently used the *last* chat in the list as the destination (`chats[-1]`). It now ends setup without saving that half-finished pair.
- Ctrl+C / SIGTERM printed a misleading `Error: Event loop stopped before Future completed` and exited without disconnecting the Telegram client. `main.py` now uses `asyncio.run()`, which cancels the menu so its cleanup runs, and SIGTERM is routed the same way.
- **Rate-limited sends were dropped.** When Telegram returned a `FloodWaitError` longer than Telethon's built-in auto-sleep (60s), the send queue logged it and discarded the message (or delete batch). The queue now waits the required time and retries, up to `MAX_FLOOD_WAIT_RETRIES` (3) times, before giving up and moving on. Queue error messages also name the task that failed.
- CI lint started failing with no code change once ruff 0.17 enabled extra rules by default. `pyproject.toml` now pins the lint rule set (`[tool.ruff.lint] select`) to ruff's long-standing defaults so CI results don't depend on which ruff version gets installed.
- The web dashboard's `GET /api/forwards` returned a 500 error on a fresh install (before any forward configs had been saved) because it called `ForwardConfig.read()` unconditionally instead of checking the file exists first, unlike the sibling `/api/status` endpoint. Now returns an empty list in that case.
- **Historical forwarding did not actually forward messages in the order they were posted.** `Forward._forward_chat_history` paged backward from the newest message in `DEFAULT_CHUNK_SIZE`-sized chunks and only reversed the order *within* each chunk — so across chunk boundaries, the global forward order looked like `[newest-chunk oldest→newest], [next-older-chunk oldest→newest], ...` rather than a single ascending sequence. Fixed by fetching chunks directly in ascending order via Telethon's `reverse=True`, which also lets the scan stop as soon as it passes the configured end date instead of always paging until a short chunk is returned.
- Re-running a forward (`Past Forward Messages` or the new media forward) over a source/date-range/mode that had already **completed** silently restarted from the beginning and could re-forward everything — `_load_progress` only resumed for a prior run marked `"in_progress"`, not `"completed"`. Since Telegram message IDs are never reused, it now resumes from the last processed message ID for both statuses, so re-running the same range (e.g. re-running "all of June") picks up after what's already been sent instead of duplicating it. Use `Clear Forward Progress Cache` to force a full re-scan.

- **CI was completely non-functional.** `pyproject.toml` had no `dev` or `docs` extras, so `pip install -e ".[dev]"` silently installed none of `ruff`/`mypy`/`pytest-asyncio`/`pytest-cov`, and every job in the `test` matrix failed at the linting step with `ruff: command not found`. Added `dev` and `docs` extras with the tools each CI step actually needs.
- `.github/workflows/ci.yml`'s `security` and `docs` jobs failed immediately (before running any of their steps) because `actions/upload-artifact@v3` is a hard-blocked deprecated action. Bumped to `v4`, along with `actions/setup-python@v4→v5`, `actions/cache@v3→v4`, and `codecov/codecov-action@v3→v4` in the same file to clear the accompanying deprecation warnings.
- The `docs` job's `cd docs && make html` had no `docs/` directory to build — added a minimal Sphinx scaffold (`docs/conf.py`, `docs/index.rst`, `docs/Makefile`) so the job builds real output instead of failing on a missing path.
- `mypy source/` (run with no config) failed with 16 pre-existing type errors across `DateUtils.py`, `Chat.py`, `KeywordForwardDialog.py`, and `ForwardDialog.py` — untyped-import noise from `telethon`, implicit-`Optional` parameter defaults, a `tzinfo | None` attribute access, a return-type mismatch on `Chat.scan_wanted_user`, and false positives from InquirerPy's `execute_async()` stubs being (incorrectly) typed as returning `None`. Fixed the real type issues and added `[tool.mypy]` config (`ignore_missing_imports`, and `follow_imports = "skip"` for `InquirerPy.*`) so the check reflects actual bugs instead of stub noise.
- `ruff format --check source/ tests/` (enforced by CI) failed on 13 files that had never been run through `ruff format` (only `black`, via pre-commit, had touched them, and the two formatters disagree on some edge cases). Reformatted the whole tree so the CI check and the pre-commit hook agree.
- `web/app.py`'s home page crashed with a 500 error (`TypeError: cannot use 'tuple' as a dict key`) on the pinned Starlette version — `templates.TemplateResponse("index.html", {"request": request})` uses the old, removed calling convention. Fixed to the current signature (`TemplateResponse(request, "index.html")`).
- `python-dotenv` was a declared dependency that nothing ever called — `cp .env.example .env` had no effect on a plain `python web/app.py` run, only under `docker-compose` (which substitutes `.env` itself). `web/app.py` now calls `load_dotenv()` on startup so the documented `.env` workflow actually works locally; real environment variables still take precedence.
- The web dashboard's own frontend (`web/templates/index.html`) called every `/api/*` endpoint with a bare `fetch()`, so the `X-API-Key` requirement added below broke the built-in UI (every button and the initial status load returned 401). Added an `apiFetch()` wrapper that prompts for the key once, sends it on every request, and re-prompts if the server rejects it.
- README instructions in all three install paths said to "edit `.env` with your Telegram API credentials," but `.env` only ever held web-dashboard settings (`API_KEY`, `WEB_HOST`, `WEB_PORT`) — Telegram credentials are entered interactively and stored in `resources/credentials.json`. Corrected each install path, and added a note that the web dashboard/Docker `web` service needs a session created by running `python main.py` once first.
- README had a `## Changelog Policy` section sitting between two subsections of `## Usage`, which made the `### Web API` heading that followed it read as a child of the changelog policy. Moved the changelog policy under `## Contributing` and restored `### Web API` as a subsection of `## Usage`, plus added a note there (and a `curl` example) that every `/api/*` route now requires the `X-API-Key` header.
- **History/reply mapping was broken for every queued forward.** `MessageForwardService.forward_message`/`forward_album` returned the *source* message immediately when queuing a send (since the real send happens later, asynchronously), and `Forward._forward_message`/`_forward_album` used that placeholder to record history mappings — meaning `(source_chat, source_id) -> (source_chat, source_id)` was stored instead of `(source_chat, source_id) -> (dest_chat, dest_id)`. Since `Telegram` always constructs a real queue, this hit every forward, silently breaking reply-threading. Fixed by passing an `on_sent` callback into the queue job that fires with the real destination message once it's actually sent, and updating history from that callback instead of the return value. Added regression tests covering the queued path.
- `requirements.txt` was missing `fastapi`, `uvicorn`, `jinja2`, `pydantic`, `python-dotenv`, `loguru`, and `aiofiles` (present in `pyproject.toml` but not `requirements.txt`), so `pip install -r requirements.txt` could not run `web/app.py`. Also dropped the obsolete `typing` PyPI backport, which can break stdlib `typing` on Python 3.10+.
- `web/app.py`'s startup handler checked for `TELEGRAM_API_ID`/`TELEGRAM_API_HASH`/`TELEGRAM_PHONE` env vars that the app never reads or sets (credentials come from `resources/credentials.json`) and then did nothing (`pass`), so `telegram_client` was never initialized and every `/api/*` route reported "not initialized". It now reuses the session created by the CLI (`python main.py`) via `Credentials.get_all()` + `Telegram.create()`.
- `source/model/Credentials.py` hardcoded `resources/credentials.json` separately from `Constants.CREDENTIALS_FILE_PATH`; now reuses the constant so the two can't diverge. The credentials file is also now written with `0600` permissions since it contains a plaintext `api_hash`.
- Resolved queue worker runtime error when forwarding messages on Telethon versions where `forward_messages` does not accept `reply_to`
- Updated forwarding paths (history and keyword) to use `forward_messages` without unsupported kwargs for cross-version compatibility

### Security

- All `/api/*` routes in `web/app.py` now require an `X-API-Key` header matching the `API_KEY` environment variable; the server refuses to serve API requests if `API_KEY` isn't set, rather than defaulting to an open API. Previously any network client that could reach the port could list chats, create/delete forward configs, and trigger keyword-forward against the user's real Telegram account.
- The web dashboard now binds to `127.0.0.1` by default instead of `0.0.0.0` (override with `WEB_HOST`/`WEB_PORT`). `docker-compose.yml`'s `web` service now publishes port 8000 on `127.0.0.1` only and requires `API_KEY` to be set (`docker compose up` fails fast with a clear error if it isn't).

### Removed

- Removed `source/utils/RateLimiter.py` (`RateLimitedQueue`) — dead code with zero references anywhere in the codebase; rate limiting is already handled by `MessageQueue`.
- Removed the `postgres`, `redis`, and `prometheus` services from `docker-compose.yml`. None of them were used by any application code, and the `postgres`/`prometheus` services referenced `./docker/postgres/init.sql` and `./docker/prometheus.yml`, which don't exist in the repo — enabling either profile would fail immediately.
- Removed the `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`, `TELEGRAM_PHONE`, `BOT_TOKEN`, `LOG_LEVEL`, `LOG_FILE`, `MAX_CONCURRENT_TASKS`, `MESSAGE_QUEUE_DELAY`, and `SECRET_KEY` entries from `.env.example`/`docker-compose.yml` — none of these were ever read anywhere in the application; only `API_KEY`, `WEB_HOST`, and `WEB_PORT` are real, load-bearing settings.

### Changed

- `Bot.start()` no longer wraps its body in a `try/except Exception as err: raise err`, which was a no-op that just added noise.
- `main.py`'s `shutdown()` now logs any non-cancellation exception raised by a task during shutdown instead of silently discarding it via `return_exceptions=True`.

## [2.3.0] - 2026-03-31

### Added in 2.3.0

- Web API endpoint `POST /api/keyword-forward` for keyword-based forwarding from dashboard
- Web API endpoint `GET /api/status` for dashboard status/queue telemetry
- Dashboard keyword-forward form with optional date range, timezone, scan limit, and dry-run toggle

### Changed in 2.3.0

- Web dashboard template was rebuilt to valid HTML and aligned with current API behavior
- `Telegram.list_chats()` now returns chat objects in addition to console output, enabling web API chat responses
- README badge section expanded with project-relevant Shields.io badges

### Before vs After in 2.3.0

- Before: dashboard could not run keyword-forward workflows and status endpoint used by UI was missing.
- After: dashboard can run keyword-forward requests and poll a status endpoint for queue and uptime metrics.
- Before: README had minimal badges.
- After: README includes version, Docker, FastAPI, and Telethon shields in addition to Python and license.

## [2.2.0] - 2026-03-31

### Added in 2.2.0

- Keyword-based search and forwarding workflow from the main menu
- Date + timezone filtering and dry-run preview for keyword-forward operations
- Dedicated Docker Compose `web` service for dashboard startup
- New keyword-forward unit tests

### Changed in 2.2.0

- Main menu now includes `Keyword Search + Forward` and shifts option ordering
- Docker build now includes `web/` assets for containerized web startup

### Before vs After in 2.2.0

- Before: only live/past forward workflows were available.
- After: users can search source history by keyword and forward only matching messages.
- Before: `web/README.md` referenced a compose service that was not defined.
- After: compose includes a `web` service and docs match real startup commands.

## [2.1.0] - 2026-03-31

### Added in 2.1.0

- Timezone-aware date filtering for historical forwarding windows
- Dry-run preview mode to count matching messages without forwarding
- Forward progress cache cleanup command in the main menu
- Regression and integration tests for forwarding service paging and date boundaries

### Changed in 2.1.0

- Historical forwarding now uses strict date boundaries (`start <= message.date <= end`)
- Progress tracking keys now include source + date-range to prevent resume collisions across different date windows

### Fixed

- Album forwarding crash from invalid `send_messages` call
- Queue worker stability for long-running workloads by always acknowledging completed/failed tasks

### Added in modernization cycle

- Modern Python project structure with `pyproject.toml`
- Comprehensive type hints throughout the codebase
- Async/await patterns with structured concurrency
- Rich console output with modern formatting
- Environment variable management with `.env` support
- Comprehensive test suite with pytest
- CI/CD pipeline with GitHub Actions
- Code quality tools (black, isort, ruff, mypy)
- Pre-commit hooks for automated code quality
- Security scanning with bandit and safety
- Professional documentation with README and API docs
- Logging system with loguru
- Pydantic models for data validation
- Dependency injection patterns

### Changed in modernization cycle

- Migrated from `requirements.txt` to `pyproject.toml`
- Updated to Python 3.10+ features and syntax
- Improved error handling with custom exceptions
- Enhanced async patterns with modern Python features

### Technical Improvements

- Added comprehensive type annotations
- Implemented modern async/await patterns
- Added structured logging with loguru
- Integrated Pydantic for data validation
- Added comprehensive test coverage
- Implemented CI/CD with multiple quality checks
- Added security scanning and vulnerability checks

## [2.0.0] - 2025-01-19

### Added in 2.0.0

- Initial release of Telegram Forwarder Bot v2
- Async architecture with Telethon integration
- Multi-account support
- Live and historical message forwarding
- Rate limiting and queue management
- Console-based user interface
- JSON-based data persistence

### Key Features

- Real-time message forwarding with event handlers
- Bulk message forwarding from chat history
- Multiple Telegram account management
- Built-in rate limiting to respect API limits
- Beautiful terminal interface with Rich
- Secure credential management

---

## Types of changes

- `Added` for new features
- `Changed` for changes in existing functionality
- `Deprecated` for soon-to-be removed features
- `Removed` for now removed features
- `Fixed` for any bug fixes
- `Security` in case of vulnerabilities

## Versioning

This project uses [Semantic Versioning](https://semver.org/). For the versions available, see the [tags on this repository](https://github.com/klept0/Telegram-Forwarder-Bot-v2/tags).
