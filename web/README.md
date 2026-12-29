# Telegram Forwarder Bot - Web Interface

This directory contains the FastAPI web interface for the Telegram Forwarder Bot.

## Features

- **Dashboard**: Real-time bot status monitoring
- **Forward Management**: Create, enable/disable, and delete forwarding configurations
- **Chat Browser**: View and select available Telegram chats
- **Control Panel**: Start/stop forwarding operations
- **REST API**: Full REST API for programmatic access
- **Dark mode**: Toggle in the header, follows your browser's `prefers-color-scheme` by default, remembered per-browser
- **Collapsible sections**: Long lists (Forwarding Configurations, Available Chats) collapse so they don't push other controls off-screen

## Authentication

Every `/api/*` route requires an `X-API-Key` header matching the server's
`API_KEY` environment variable — the server refuses to serve requests if
`API_KEY` isn't set. The dashboard page itself prompts for the key once and
remembers it in the browser's `localStorage`. For `curl`/scripts:

```bash
curl -H "X-API-Key: $API_KEY" http://localhost:8000/api/status
```

The dashboard also never logs into Telegram itself — run `python main.py`
once from the project root to authenticate an account; the web interface
reuses that session. Only one process can use an account at a time, so stop
the menu or `python main.py --live` before you start the dashboard. Otherwise
it starts without a Telegram connection and shows "Not Initialized".

To keep the dashboard running beside the live bot, set
`WEB_CONNECT_TELEGRAM=false`. It then never takes the Telegram session, so the
bot can always start. It shows the status the bot saves every 10 seconds, or
"Live bot not running" if there is none. You can still view and edit forwarding configurations
(restart the bot to apply them); listing chats, keyword forwarding and
starting or stopping live forwarding are unavailable.

## Quick Start

1. Install dependencies:

   ```bash
   pip install -e ".[web]"
   ```

2. Run the web interface:

   From the project root:

   ```bash
   python web/app.py
   ```

   Or using module syntax:

   ```bash
   python -m web.app
   ```

   Run it from the project root, not from `web/`: data paths like
   `resources/` are relative to the current directory, so starting it inside
   `web/` would look for credentials in `web/resources/` and find none.

3. Open your browser to `http://localhost:8000`

## API Endpoints

### Status

- `GET /api/status` - Get bot status information

### Chats

- `GET /api/chats` - List available chats

### Forwarding

- `GET /api/forwards` - List all forwarding configurations
- `POST /api/forwards` - Create new forwarding configuration
- `DELETE /api/forwards/{source_id}` - Delete forwarding configuration
- `POST /api/forwards/{source_id}/toggle` - Enable/disable forwarding
- `PUT /api/forwards/{source_id}/filters` - Replace the live filters: `skip_types` and `skip_keywords`, both lists

### Control

- `POST /api/start-forwarding` - Start live forwarding for every enabled configuration (`400` if none are enabled, `409` if already running). Configs are read at start; stop and start again after changing them.
- `POST /api/stop-forwarding` - Stop live forwarding (`409` if not running)

### Keyword Forwarding

- `POST /api/keyword-forward` - Forward messages, optionally filtered by keyword (omit it to forward everything in range) — supports date range, timezone, dry-run, and (with a date range) resumes without re-forwarding what was already sent. `limit` is 1 to 5000 (default 500); a date-ranged run that reaches it stops, and the next run continues from there. Invalid dates, a start date after the end date, an unknown timezone or an out-of-range `limit` return `422`

Example keyword forward (only `source_id` and `destination_id` are required):

```bash
curl -X POST http://localhost:8000/api/keyword-forward \
  -H "X-API-Key: $API_KEY" -H "Content-Type: application/json" \
  -d '{
        "source_id": -1001234567890,
        "destination_id": -1009876543210,
        "keyword": "invoice",
        "limit": 500,
        "start_date": "2026-06-01",
        "end_date": "2026-06-30",
        "timezone_name": "UTC",
        "dry_run": true
      }'
# {"message": "Keyword run completed: 12 messages previewed for keyword 'invoice'."}
```

Omit `keyword` to forward everything in the range. `limit` (default 500,
1 to 5000) caps how many messages one run handles; see
[Which option do I use?](../README.md#which-option-do-i-use) for what happens at the
limit. Chat IDs come from `GET /api/chats`.

The request is rejected with `422` when a date isn't `YYYY-MM-DD`,
`start_date` is after `end_date`, `timezone_name` isn't an IANA name, or
`limit` is out of range.

## Development

The web interface uses:

- **FastAPI**: Modern async web framework
- **Jinja2**: Template engine for HTML rendering
- **Vanilla JavaScript**: Frontend interactions
- **CSS**: Custom styling for modern UI

## File Structure

```text
web/
├── app.py              # FastAPI application
├── templates/
│   └── index.html      # Main dashboard template
└── static/             # Static files (CSS, JS, images)
```

## Docker Support

The web interface is an opt-in service in the Docker setup. It shares
`resources/` and `sessions/` with the bot, and only one process can use an
account, so run it instead of the bot:

```bash
docker compose stop telegram-forwarder
docker compose --profile web up -d --build web
```

The dashboard is published on `127.0.0.1:8000`.
