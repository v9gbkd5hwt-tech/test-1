# X17's Hideout Telegram Bot

A defensive community-management bot for a Telegram group with topics such as:

- General
- Rules
- Announcements
- TOS
- Requests
- Motive
- Praise
- Q&A

## Safety scope

The bot is intentionally limited to moderation, reporting, routing, Q&A, announcements, and community administration.

It does **not** perform doxxing, DDoS, hacking, harassment, retaliation, or collection/distribution of private personal information.

## Setup

1. Create a bot with Telegram's official BotFather.
2. Copy `.env.example` to `.env`.
3. Put the bot token in `BOT_TOKEN`.
4. Put trusted Telegram numeric user IDs in `ADMIN_IDS`.
5. Install dependencies:

   pip install -r requirements.txt

6. Run:

   python bot.py

## Next upgrade

For a full production version, add:
- SQLite/PostgreSQL case storage
- staff-only review queue
- report IDs
- topic routing
- audit logs
- anti-spam/rate limits
- approval workflow for announcements
- configurable welcome/rules/motive text
- per-topic permissions
