# SpendDiary (Python v1)

Telegram bot for expense/income tracking with:
- Russian text and voice input
- Voice transcription via Groq `whisper-large-v3`
- Transaction extraction/classification via OpenRouter
- Storage in Google Sheets

`Code.gs` remains in this repo as legacy/reference and is not used by the Python runtime.

## Stack

- `aiogram` 3 (long polling)
- `groq` SDK
- OpenAI-compatible client (`openai`) for OpenRouter
- `gspread` + Google service account
- `pydantic` + `python-dotenv`
- `pytest`

## Environment

Copy `.env.example` to `.env` and fill:

```env
TELEGRAM_BOT_TOKEN=
GROQ_API_KEY=
OPENROUTER_API_KEY=
OPENROUTER_MODEL=
GOOGLE_SERVICE_ACCOUNT_JSON=
GOOGLE_SPREADSHEET_ID=
TZ=Europe/Moscow
```

`GOOGLE_SERVICE_ACCOUNT_JSON` must contain full JSON credentials as a single-line JSON string.

## Google Sheets Layout

Create one spreadsheet with tabs:

1. `users`: `user_id`, `username`, `write_mode`, `created_at`, `updated_at`
2. `categories`: `user_id`, `name`, `description`, `active`
3. `transactions`: `id`, `user_id`, `timestamp`, `type`, `amount`, `currency`, `category`, `description`, `source`, `raw_text`
4. `pending_transactions`: `pending_id`, `user_id`, `payload_json`, `created_at`, `status`

The bot will ensure headers at startup.

## Install and Run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m spenddiary.main
```

## Bot Commands

- `/start`: creates user (default mode: `confirmation`), prints `user_id`, checks categories
- `/categories`: prints active categories for current `user_id`
- `/mode`: switch between `confirmation` and `autowrite` using inline buttons

Input:
- Text message -> OpenRouter
- Voice/audio message -> Groq transcription -> OpenRouter

## Behavior Notes

- Categories are user-specific and must be pre-filled in `categories` tab.
- Validation rules:
  - `amount > 0`
  - `type` is `expense|income`
  - `category` exists in active user categories
  - missing date defaults to current time in `TZ`
- `confirmation` mode: stores parsed batch in `pending_transactions`, then requires `Save`/`Cancel`.
- `autowrite` mode: writes directly to `transactions`.

## Tests

```bash
pytest
```

