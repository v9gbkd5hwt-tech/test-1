import asyncio
import logging
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from html import escape
from typing import Optional

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatType, ParseMode
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramConflictError,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv


# ============================================================
# X17 HIDEOUT BOT
# Community Management / Support / Safety Bot
#
# Single-file production-oriented Telegram bot.
#
# Environment variables:
# BOT_TOKEN=...
# ADMIN_IDS=123,456,789
# LOG_CHAT_ID=-100...
# ANNOUNCE_CHAT_ID=-100...
# DB_PATH=x17.db
#
# Optional:
# BROADCAST_DELAY=0.08
# ============================================================

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN", "").strip()
DB_PATH = os.getenv("DB_PATH", "x17.db").strip() or "x17.db"

LOG_CHAT_ID = int(os.getenv("LOG_CHAT_ID", "0") or 0)
ANNOUNCE_CHAT_ID = int(os.getenv("ANNOUNCE_CHAT_ID", "0") or 0)

ADMIN_IDS = {
    int(value.strip())
    for value in os.getenv("ADMIN_IDS", "").split(",")
    if value.strip().lstrip("-").isdigit()
}

try:
    BROADCAST_DELAY = max(
        0.05,
        float(os.getenv("BROADCAST_DELAY", "0.08"))
    )
except ValueError:
    BROADCAST_DELAY = 0.08


# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger("x17")

dp = Dispatcher()


# ============================================================
# CONSTANTS
# ============================================================

MAX_TELEGRAM_TEXT = 4096
MAX_TELEGRAM_CAPTION = 1024

TICKET_TYPES = {
    "request": {
        "title": "📥 REQUEST",
        "description": (
            "General questions, requests, or assistance."
        ),
    },
    "report": {
        "title": "🚨 REPORT",
        "description": (
            "Report a safety or community issue."
        ),
    },
    "appeal": {
        "title": "⚖️ APPEAL",
        "description": (
            "Request a review of a moderation decision."
        ),
    },
    "support": {
        "title": "🛠️ SUPPORT",
        "description": (
            "Technical or bot-related assistance."
        ),
    },
    "praise": {
        "title": "🏆 PRAISE",
        "description": (
            "Recognize a member or staff contribution."
        ),
    },
}


# ============================================================
# X17 MOTIVE
# ============================================================

MOTIVE = """
<b>╳ X17 HIDEOUT — DIRECTIVE 002</b>

<b>OPERATIONAL MANDATE & COMMUNITY STANDARD</b>

═══════════════════════════════════════

<b>I. PREAMBLE</b>

X17 is a private community built around discipline,
awareness, loyalty, responsibility, and the protection
of its members.

Our purpose is defensive.

We are not here to harass people, expose private
information, disrupt services, or create conflicts.

X17 does not support retaliation, vigilantism,
unauthorized access, doxxing, DDoS attacks, swatting,
account theft, or coordinated harassment.

Our standard is simple:

<b>Evidence before conclusions.
Verification before action.
Safety before ego.</b>

═══════════════════════════════════════

<b>II. THE THREAT LANDSCAPE</b>

Online communities can sometimes encounter individuals
or groups who attempt to cause harm through harassment,
privacy violations, threats, scams, account abuse,
service disruption, or coordinated attacks.

Examples include:

⊢ <b>Doxxing</b> — exposing someone's private information
without authorization.

⊢ <b>DDoS / Service Disruption</b> — attempting to disrupt
another person's or organization's online services.

⊢ <b>Coordinated Harassment</b> — organizing repeated
abuse or intimidation against an individual.

⊢ <b>Swatting</b> — making false emergency claims that
could put another person in physical danger.

⊢ <b>Account Abuse</b> — attempting to steal, compromise,
or improperly access another person's account.

⊢ <b>Impersonation</b> — pretending to be staff,
authorities, or another individual in order to deceive.

X17 does not participate in these activities.

If a serious incident occurs, our response should be
focused on documentation, moderation, platform reporting,
safety, and appropriate authorities when necessary.

═══════════════════════════════════════

<b>III. THE DEFENSIVE STANDARD</b>

X17 follows a defensive-first philosophy.

We do not act because of rumors.

We do not act because someone is disliked.

We do not act for entertainment.

We do not act to build a reputation.

We act to protect the community and maintain a safe
environment.

Any serious report must be reviewed carefully.

<b>Claims require evidence.
Evidence requires verification.
Actions require justification.</b>

═══════════════════════════════════════

<b>IV. THE WHITE KNIGHT PRINCIPLE</b>

X17 believes in helping members who are being targeted
or unfairly treated.

Helping someone does not mean becoming another aggressor.

Our members are expected to:

⊢ Remain calm.
⊢ Preserve relevant evidence.
⊢ Avoid retaliation.
⊢ Avoid spreading private information.
⊢ Report incidents through proper channels.
⊢ Allow authorized staff to review the situation.

The objective is not revenge.

<b>The objective is safety, accountability, and resolution.</b>

═══════════════════════════════════════

<b>V. THE STANDARD OF ENGAGEMENT</b>

Before any serious community action is considered,
the following questions should be answered:

<b>1.</b> What actually happened?

<b>2.</b> What evidence supports the claim?

<b>3.</b> Is the evidence authentic and relevant?

<b>4.</b> Is anyone currently at risk?

<b>5.</b> What is the safest appropriate response?

<b>6.</b> Can the issue be resolved through moderation,
platform reporting, or another legitimate channel?

No member should take matters into their own hands.

═══════════════════════════════════════

<b>VI. PRIVACY & INFORMATION PROTECTION</b>

X17 treats personal information seriously.

Members must never publish or distribute unnecessary
private information about another person.

This includes:

⊢ Home addresses
⊢ Phone numbers
⊢ Private email addresses
⊢ Financial information
⊢ Passwords
⊢ Authentication codes
⊢ Identity documents
⊢ Private account information
⊢ Other sensitive personal information

If evidence contains sensitive information, provide only
what is necessary through an appropriate staff or platform
reporting process.

═══════════════════════════════════════

<b>VII. NO RETALIATION POLICY</b>

X17 does not encourage revenge.

If someone attacks, threatens, harasses, or attempts to
harm a member, the correct response is documentation and
appropriate reporting.

Do not:

⊢ Threaten them back.
⊢ Dox them.
⊢ Attempt to access their accounts.
⊢ Disrupt their services.
⊢ Encourage others to harass them.
⊢ Publish their private information.
⊢ Attempt to intimidate them.

<b>Being attacked does not give anyone permission to become
the attacker.</b>

═══════════════════════════════════════

<b>VIII. COMMUNITY RESPONSIBILITY</b>

Every member contributes to the reputation of X17.

Members are expected to demonstrate:

⊢ Discipline
⊢ Respect
⊢ Patience
⊢ Accountability
⊢ Awareness
⊢ Good judgment
⊢ Respect for privacy

Staff members have an additional responsibility to remain
professional and impartial.

Personal disagreements must never become staff actions.

═══════════════════════════════════════

<b>IX. IF YOU ARE NOT AN AGGRESSOR</b>

X17 has no reason to target peaceful community members.

Normal members, civilians, creators, gamers, and other
communities are not the objective.

Our concern is legitimate community safety.

<b>If you are not causing harm, there is no reason for
you to be involved in an X17 incident.</b>

═══════════════════════════════════════

<b>X. FINAL DIRECTIVE</b>

X17 exists to maintain a disciplined and responsible
community environment.

Our principles are:

⊢ Protect members.
⊢ Verify information.
⊢ Respect privacy.
⊢ Document incidents.
⊢ Avoid escalation.
⊢ Use legitimate reporting channels.
⊢ Keep responses proportional.
⊢ Never turn protection into retaliation.

<b>This is not about creating conflict.

It is about preventing conflict from becoming worse.</b>

═══════════════════════════════════════

<b>╳ X17 HIDEOUT</b>

<b>PRIVATE • DISCIPLINED • RESPONSIBLE</b>
"""


# ============================================================
# RULES
# ============================================================

RULES = """
<b>╳ X17 HIDEOUT — COMMUNITY RULES</b>

═══════════════════════════════════════

<b>1. RESPECT</b>
Treat members and staff with respect.

<b>2. NO HARASSMENT</b>
Threats, targeted abuse, intimidation, and harassment
are prohibited.

<b>3. NO DOXXING</b>
Never publish or distribute another person's private
information.

<b>4. NO CYBER ABUSE</b>
No hacking, account theft, DDoS, service disruption,
or unauthorized access.

<b>5. NO SWATTING</b>
Never make false emergency reports about another person.

<b>6. NO IMPERSONATION</b>
Do not impersonate staff, authorities, or other members.

<b>7. HONEST REPORTS</b>
Reports must be made in good faith.

<b>8. NO FABRICATED EVIDENCE</b>
Do not manipulate screenshots, messages, recordings,
or other evidence.

<b>9. NO PUBLIC VIGILANTISM</b>
Do not publicly target or accuse people based solely
on rumors.

<b>10. PRIVACY</b>
Only share information necessary to resolve an issue.

<b>11. STAFF AUTHORITY</b>
Staff may review reports and take appropriate
community-management action.

<b>12. PLATFORM RULES</b>
Members must follow Telegram's rules and applicable laws.

═══════════════════════════════════════

<b>STAFF STANDARD</b>

Staff decisions should be based on evidence,
community safety, and consistent application of rules.

Personal grudges must never determine moderation.
"""


# ============================================================
# TOS
# ============================================================

TOS = """
<b>╳ X17 HIDEOUT — TERMS OF SERVICE</b>

═══════════════════════════════════════

By participating in X17, you agree to respect the
community, its members, and its staff.

X17 does not permit:

⊢ Harassment
⊢ Threats
⊢ Doxxing
⊢ Unauthorized access
⊢ Account theft
⊢ DDoS or service disruption
⊢ Swatting
⊢ Coordinated abuse
⊢ Impersonation
⊢ Malicious spam
⊢ Deliberate evidence fabrication

Reports may be reviewed by authorized staff.

Only submit information reasonably necessary to explain
the situation.

Do not submit:

⊢ Passwords
⊢ Authentication codes
⊢ Financial information
⊢ Home addresses
⊢ Private credentials
⊢ Unnecessary sensitive information

Staff may restrict, suspend, or remove access when
necessary to protect the community.

Appeals may be submitted through the ticket system
or /appeal.
"""


# ============================================================
# Q&A
# ============================================================

QNA = """
<b>╳ X17 — FREQUENTLY ASKED QUESTIONS</b>

<b>What is X17?</b>

X17 is a private community focused on discipline,
community safety, responsible reporting, and member support.

<b>Does X17 support retaliation?</b>

No.

X17 follows a defensive and responsible approach.

<b>What should I do if I have a serious report?</b>

Use /report or open a ticket through the support panel.

Provide factual information and relevant evidence.

<b>Can I post someone's private information?</b>

No.

Do not publish or distribute unnecessary personal
information.

<b>What if I disagree with a staff decision?</b>

Use /appeal and explain the situation calmly.

<b>What if someone is in immediate physical danger?</b>

Contact appropriate emergency services or another
qualified real-world authority.

This bot is not an emergency service.
"""


# ============================================================
# FSM
# ============================================================

class TicketStates(StatesGroup):
    waiting_for_submission = State()


# ============================================================
# DATABASE
# ============================================================

def db():
    connection = sqlite3.connect(
        DB_PATH,
        timeout=30,
    )
    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA busy_timeout = 30000")

    return connection


def now():
    return datetime.now(timezone.utc).isoformat()


def init_db():
    with closing(db()) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT DEFAULT '',
                first_name TEXT DEFAULT '',
                joined_at TEXT,
                last_seen TEXT,
                warnings INTEGER DEFAULT 0,
                muted INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                type TEXT NOT NULL,
                user_id INTEGER NOT NULL,
                username TEXT DEFAULT '',
                text TEXT DEFAULT '',
                status TEXT DEFAULT 'open',
                created_at TEXT NOT NULL,
                closed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS active_tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id TEXT UNIQUE,
                user_id INTEGER NOT NULL,
                username TEXT DEFAULT '',
                ticket_type TEXT NOT NULL,
                status TEXT DEFAULT 'open',
                channel_id INTEGER,
                message_id INTEGER,
                created_at TEXT NOT NULL,
                closed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS ticket_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id TEXT NOT NULL,
                user_id INTEGER NOT NULL,
                message_id INTEGER,
                message_type TEXT DEFAULT 'text',
                content TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS cases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_id TEXT UNIQUE,
                user_id INTEGER,
                category TEXT,
                summary TEXT,
                status TEXT DEFAULT 'open',
                assigned_to INTEGER,
                created_at TEXT,
                closed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS actions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                actor_id INTEGER,
                target_id INTEGER,
                action TEXT,
                reason TEXT,
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS channels (
                channel_id INTEGER PRIMARY KEY,
                channel_name TEXT,
                channel_username TEXT,
                description TEXT,
                pinned_message_id INTEGER,
                pinned_content TEXT,
                added_by INTEGER,
                created_at TEXT,
                last_updated TEXT
            );

            CREATE TABLE IF NOT EXISTS channel_audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                actor_id INTEGER,
                channel_id INTEGER,
                action TEXT,
                details TEXT,
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS broadcast_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                actor_id INTEGER,
                message_text TEXT,
                sent INTEGER DEFAULT 0,
                failed INTEGER DEFAULT 0,
                created_at TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_active_user
            ON active_tickets(user_id, status);

            CREATE INDEX IF NOT EXISTS idx_active_ticket
            ON active_tickets(ticket_id);

            CREATE INDEX IF NOT EXISTS idx_ticket_messages
            ON ticket_messages(ticket_id);

            CREATE INDEX IF NOT EXISTS idx_cases_status
            ON cases(status);

            CREATE INDEX IF NOT EXISTS idx_actions_target
            ON actions(target_id);
            """
        )

        # Safe migrations for databases made by the older bot.
        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(users)"
            ).fetchall()
        }

        if "last_seen" not in columns:
            connection.execute(
                "ALTER TABLE users ADD COLUMN last_seen TEXT"
            )

        connection.commit()


# ============================================================
# DATABASE HELPERS
# ============================================================

def register_user(user):
    if not user:
        return

    with closing(db()) as connection:
        connection.execute(
            """
            INSERT INTO users
            (
                user_id,
                username,
                first_name,
                joined_at,
                last_seen,
                warnings,
                muted
            )
            VALUES (?, ?, ?, ?, ?, 0, 0)

            ON CONFLICT(user_id)
            DO UPDATE SET
                username=excluded.username,
                first_name=excluded.first_name,
                last_seen=excluded.last_seen
            """,
            (
                user.id,
                user.username or "",
                user.first_name or "",
                now(),
                now(),
            ),
        )

        connection.commit()


def is_admin(user_id: int):
    return user_id in ADMIN_IDS


def get_active_ticket(user_id: int):
    with closing(db()) as connection:
        return connection.execute(
            """
            SELECT *
            FROM active_tickets
            WHERE user_id=?
            AND status='open'
            ORDER BY id DESC
            LIMIT 1
            """,
            (user_id,),
        ).fetchone()


def get_ticket(ticket_id: str):
    with closing(db()) as connection:
        return connection.execute(
            """
            SELECT *
            FROM active_tickets
            WHERE ticket_id=?
            """,
            (ticket_id,),
        ).fetchone()


def create_active_ticket(
    user_id: int,
    username: str,
    ticket_type: str,
):
    with closing(db()) as connection:
        existing = connection.execute(
            """
            SELECT *
            FROM active_tickets
            WHERE user_id=?
            AND status='open'
            LIMIT 1
            """,
            (user_id,),
        ).fetchone()

        if existing:
            return None, existing

        cursor = connection.execute(
            """
            INSERT INTO active_tickets
            (
                ticket_id,
                user_id,
                username,
                ticket_type,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, 'open', ?)
            """,
            (
                None,
                user_id,
                username or "",
                ticket_type,
                now(),
            ),
        )

        row_id = cursor.lastrowid
        ticket_id = f"TKT-{row_id:04d}"

        connection.execute(
            """
            UPDATE active_tickets
            SET ticket_id=?
            WHERE id=?
            """,
            (ticket_id, row_id),
        )

        connection.commit()

        row = connection.execute(
            """
            SELECT *
            FROM active_tickets
            WHERE id=?
            """,
            (row_id,),
        ).fetchone()

        return row, None


def close_active_ticket(ticket_id: str):
    closed_at = now()

    with closing(db()) as connection:
        row = connection.execute(
            """
            SELECT *
            FROM active_tickets
            WHERE ticket_id=?
            """,
            (ticket_id,),
        ).fetchone()

        if not row:
            return None

        connection.execute(
            """
            UPDATE active_tickets
            SET status='closed',
                closed_at=?
            WHERE ticket_id=?
            """,
            (closed_at, ticket_id),
        )

        # Keep the legacy tickets table synchronized.
        connection.execute(
            """
            UPDATE tickets
            SET status='closed',
                closed_at=?
            WHERE user_id=?
            AND status='open'
            AND created_at <= ?
            """,
            (
                closed_at,
                row["user_id"],
                row["created_at"],
            ),
        )

        connection.commit()

        return row


def store_ticket_message(
    ticket_id: str,
    user_id: int,
    message: Message,
    message_type: str,
    content: str = "",
):
    with closing(db()) as connection:
        connection.execute(
            """
            INSERT INTO ticket_messages
            (
                ticket_id,
                user_id,
                message_id,
                message_type,
                content,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                ticket_id,
                user_id,
                message.message_id,
                message_type,
                content,
                now(),
            ),
        )

        connection.commit()


def create_legacy_ticket(
    kind: str,
    message: Message,
    text: str,
):
    with closing(db()) as connection:
        cursor = connection.execute(
            """
            INSERT INTO tickets
            (
                type,
                user_id,
                username,
                text,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                kind,
                message.from_user.id,
                message.from_user.username or "",
                text,
                now(),
            ),
        )

        connection.commit()

        return cursor.lastrowid


def create_case(message: Message, summary: str):
    with closing(db()) as connection:
        cursor = connection.execute(
            """
            INSERT INTO cases
            (
                user_id,
                category,
                summary,
                created_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                message.from_user.id,
                "community_safety",
                summary,
                now(),
            ),
        )

        case_number = cursor.lastrowid
        case_id = f"CASE-{case_number:04d}"

        connection.execute(
            """
            UPDATE cases
            SET case_id=?
            WHERE id=?
            """,
            (case_id, case_number),
        )

        connection.commit()

        return case_id


def add_action(
    actor_id: int,
    target_id: int,
    action: str,
    reason: str,
):
    with closing(db()) as connection:
        connection.execute(
            """
            INSERT INTO actions
            (
                actor_id,
                target_id,
                action,
                reason,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                actor_id,
                target_id,
                action,
                reason,
                now(),
            ),
        )

        connection.commit()


# ============================================================
# CHANNEL DATABASE
# ============================================================

def log_channel_action(
    actor_id,
    channel_id,
    action,
    details="",
):
    with closing(db()) as connection:
        connection.execute(
            """
            INSERT INTO channel_audit
            (
                actor_id,
                channel_id,
                action,
                details,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                actor_id,
                channel_id,
                action,
                details,
                now(),
            ),
        )

        connection.commit()


def get_channel_info(channel_id):
    with closing(db()) as connection:
        return connection.execute(
            """
            SELECT *
            FROM channels
            WHERE channel_id=?
            """,
            (channel_id,),
        ).fetchone()


def add_channel(
    channel_id,
    channel_name,
    channel_username,
    added_by,
    description="",
):
    with closing(db()) as connection:
        connection.execute(
            """
            INSERT INTO channels
            (
                channel_id,
                channel_name,
                channel_username,
                description,
                added_by,
                created_at,
                last_updated
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(channel_id)
            DO UPDATE SET
                channel_name=excluded.channel_name,
                channel_username=excluded.channel_username,
                description=excluded.description,
                last_updated=excluded.last_updated
            """,
            (
                channel_id,
                channel_name,
                channel_username,
                description,
                added_by,
                now(),
                now(),
            ),
        )

        connection.commit()


def remove_channel_db(channel_id):
    with closing(db()) as connection:
        connection.execute(
            "DELETE FROM channels WHERE channel_id=?",
            (channel_id,),
        )

        connection.commit()


def list_channels_db():
    with closing(db()) as connection:
        return connection.execute(
            """
            SELECT *
            FROM channels
            ORDER BY channel_id
            """
        ).fetchall()


def update_channel_pin(
    channel_id,
    message_id,
    content,
):
    with closing(db()) as connection:
        connection.execute(
            """
            UPDATE channels
            SET
                pinned_message_id=?,
                pinned_content=?,
                last_updated=?
            WHERE channel_id=?
            """,
            (
                message_id,
                content,
                now(),
                channel_id,
            ),
        )

        connection.commit()


# ============================================================
# TEXT HELPERS
# ============================================================

def split_text(text: str, limit: int = MAX_TELEGRAM_TEXT):
    if len(text) <= limit:
        return [text]

    parts = []
    remaining = text

    while remaining:
        if len(remaining) <= limit:
            parts.append(remaining)
            break

        split_at = remaining.rfind("\n", 0, limit)

        if split_at < 500:
            split_at = remaining.rfind(" ", 0, limit)

        if split_at < 1:
            split_at = limit

        parts.append(remaining[:split_at])
        remaining = remaining[split_at:].lstrip()

    return parts


async def send_long_message(
    bot: Bot,
    chat_id: int,
    text: str,
    reply_markup=None,
):
    parts = split_text(text)

    sent_messages = []

    for index, part in enumerate(parts):
        markup = reply_markup if index == len(parts) - 1 else None

        sent_messages.append(
            await bot.send_message(
                chat_id,
                part,
                parse_mode=ParseMode.HTML,
                reply_markup=markup,
            )
        )

    return sent_messages


def safe_username(username: Optional[str]):
    if not username:
        return "none"

    return escape(username)


def user_display(message: Message):
    user = message.from_user

    return (
        f"<code>{user.id}</code> "
        f"(@{safe_username(user.username)})"
    )


# ============================================================
# BOT NOTIFICATIONS
# ============================================================

async def admins(bot: Bot, text: str):
    if not ADMIN_IDS:
        return

    for user_id in ADMIN_IDS:
        try:
            await bot.send_message(
                user_id,
                text,
                parse_mode=ParseMode.HTML,
            )

        except TelegramRetryAfter as error:
            await asyncio.sleep(error.retry_after)

            try:
                await bot.send_message(
                    user_id,
                    text,
                    parse_mode=ParseMode.HTML,
                )
            except Exception:
                logger.exception(
                    "Failed retrying admin notification to %s",
                    user_id,
                )

        except Exception:
            logger.exception(
                "Failed sending admin notification to %s",
                user_id,
            )


async def send_log(bot: Bot, text: str):
    if not LOG_CHAT_ID:
        return

    try:
        await bot.send_message(
            LOG_CHAT_ID,
            text,
            parse_mode=ParseMode.HTML,
        )

    except Exception:
        logger.exception("Failed sending log message.")


# ============================================================
# MAIN MENU
# ============================================================

def main_menu():
    builder = InlineKeyboardBuilder()

    buttons = [
        ("📜 Rules", "rules"),
        ("🎯 Motive", "motive"),
        ("⚖️ TOS", "tos"),
        ("❓ Q&A", "qna"),
        ("🎫 Tickets", "ticket_panel"),
        ("📥 Request", "start_ticket:request"),
        ("🚨 Report", "start_ticket:report"),
        ("⚖️ Appeal", "start_ticket:appeal"),
        ("🏆 Praise", "start_ticket:praise"),
    ]

    for text, data in buttons:
        builder.button(
            text=text,
            callback_data=data,
        )

    builder.adjust(2)

    return builder.as_markup()


# ============================================================
# TICKET PANEL
# ============================================================

def ticket_panel():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📥 Request",
                    callback_data="start_ticket:request",
                ),
                InlineKeyboardButton(
                    text="🚨 Report",
                    callback_data="start_ticket:report",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⚖️ Appeal",
                    callback_data="start_ticket:appeal",
                ),
                InlineKeyboardButton(
                    text="🛠️ Support",
                    callback_data="start_ticket:support",
                ),
            ],
        ]
    )


TICKET_PANEL_TEXT = """
<b>╳ X17 SUPPORT CENTER</b>

═══════════════════════════════════════

<b>Need assistance?</b>

Use one of the buttons below to contact
the X17 staff team.

📥 <b>REQUEST</b>
General questions, requests, or assistance.

🚨 <b>REPORT</b>
Report a safety or community issue.

⚖️ <b>APPEAL</b>
Request a review of a moderation decision.

🛠️ <b>SUPPORT</b>
Technical or bot-related assistance.

═══════════════════════════════════════

<b>IMPORTANT</b>

Do not submit:

• Passwords
• Authentication codes
• Financial information
• Home addresses
• Private credentials
• Unnecessary personal information

Provide factual information and allow
authorized staff to review the situation.

<b>╳ X17 STAFF OPERATIONS</b>
"""


# ============================================================
# TICKET CREATION
# ============================================================

async def create_ticket_for_user(
    bot: Bot,
    user,
    ticket_type: str,
    state: Optional[FSMContext] = None,
):
    if ticket_type not in TICKET_TYPES:
        return None

    register_user(user)

    row, existing = create_active_ticket(
        user.id,
        user.username or "",
        ticket_type,
    )

    if existing:
        return existing

    ticket_id = row["ticket_id"]
    info = TICKET_TYPES[ticket_type]

    if state:
        await state.set_state(
            TicketStates.waiting_for_submission
        )
        await state.update_data(
            ticket_id=ticket_id,
            ticket_type=ticket_type,
        )

    await bot.send_message(
        user.id,
        f"""
<b>╳ X17 SUPPORT TICKET</b>

═══════════════════════════════════════

<b>Ticket:</b>
<code>{escape(ticket_id)}</code>

<b>Type:</b>
{escape(info["title"])}

{escape(info["description"])}

═══════════════════════════════════════

<b>Your private ticket is now open.</b>

Send your information in this chat.

You may send:

• Text
• Photos
• Documents
• Screenshots
• Videos
• Other relevant evidence

Please only provide information necessary
to resolve your request.

<b>DO NOT SEND:</b>

• Passwords
• Authentication codes
• Financial information
• Private credentials
• Unnecessary sensitive information

═══════════════════════════════════════

<b>Staff will be notified when you submit
your first message.</b>
""",
        parse_mode=ParseMode.HTML,
    )

    await admins(
        bot,
        f"""
🎫 <b>NEW X17 TICKET</b>

Ticket:
<code>{escape(ticket_id)}</code>

Type:
<b>{escape(info["title"])}</b>

User:
{user.id}

Username:
@{safe_username(user.username)}

Waiting for user submission.
""",
    )

    await send_log(
        bot,
        f"""
🎫 <b>TICKET CREATED</b>

Ticket:
<code>{escape(ticket_id)}</code>

Type:
<b>{escape(info["title"])}</b>

User:
<code>{user.id}</code>

Username:
@{safe_username(user.username)}
""",
    )

    return row


# ============================================================
# START
# ============================================================

@dp.message(CommandStart())
async def start(message: Message, state: FSMContext):
    register_user(message.from_user)

    await state.clear()

    await message.answer(
        """
<b>╳ X17 HIDEOUT</b>

Welcome to the Hideout.

X17 is built around discipline,
community safety, responsibility,
and member support.

Use the buttons below or /help
to see available commands.

<b>PRIVATE • DISCIPLINED • RESPONSIBLE</b>
""",
        parse_mode=ParseMode.HTML,
        reply_markup=main_menu(),
    )


# ============================================================
# HELP
# ============================================================

@dp.message(Command("help"))
async def help_command(message: Message):
    register_user(message.from_user)

    await message.answer(
        """
<b>╳ X17 BOT COMMAND CENTER</b>

<b>Community</b>

/motive
/rules
/tos
/qna
/praise

<b>Support</b>

/request
/report
/appeal

<b>Tickets</b>

/ticket
/tickets
/close_ticket
/ticketpanel

<b>Staff</b>

/stats
/cases
/close
/warn
/unwarn
/mute
/unmute
/lookup
/announce
/broadcast

<b>Channel Management</b>

/add_channel
/remove_channel
/channel_status
/list_channels
/remake_channels
/sync_channels

<b>Utility</b>

/id
/ping
/health
""",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# COMMUNITY COMMANDS
# ============================================================

@dp.message(Command("motive"))
async def motive(message: Message):
    register_user(message.from_user)
    await send_long_message(
        message.bot,
        message.chat.id,
        MOTIVE,
    )


@dp.message(Command("rules"))
async def rules(message: Message):
    register_user(message.from_user)
    await send_long_message(
        message.bot,
        message.chat.id,
        RULES,
    )


@dp.message(Command("tos"))
async def tos(message: Message):
    register_user(message.from_user)
    await send_long_message(
        message.bot,
        message.chat.id,
        TOS,
    )


@dp.message(Command("qna"))
async def qna(message: Message):
    register_user(message.from_user)
    await send_long_message(
        message.bot,
        message.chat.id,
        QNA,
    )


# ============================================================
# DIRECT TICKET COMMANDS
# ============================================================

@dp.message(Command("request"))
async def request_command(
    message: Message,
    state: FSMContext,
):
    if message.chat.type != ChatType.PRIVATE:
        return await message.answer(
            "Please use /request in the bot's private chat."
        )

    await state.clear()

    await create_ticket_for_user(
        message.bot,
        message.from_user,
        "request",
        state,
    )


@dp.message(Command("report"))
async def report_command(
    message: Message,
    state: FSMContext,
):
    if message.chat.type != ChatType.PRIVATE:
        return await message.answer(
            "Please use /report in the bot's private chat."
        )

    await state.clear()

    await create_ticket_for_user(
        message.bot,
        message.from_user,
        "report",
        state,
    )


@dp.message(Command("appeal"))
async def appeal_command(
    message: Message,
    state: FSMContext,
):
    if message.chat.type != ChatType.PRIVATE:
        return await message.answer(
            "Please use /appeal in the bot's private chat."
        )

    await state.clear()

    await create_ticket_for_user(
        message.bot,
        message.from_user,
        "appeal",
        state,
    )


@dp.message(Command("praise"))
async def praise_command(
    message: Message,
    state: FSMContext,
):
    if message.chat.type != ChatType.PRIVATE:
        return await message.answer(
            "Please use /praise in the bot's private chat."
        )

    await state.clear()

    await create_ticket_for_user(
        message.bot,
        message.from_user,
        "praise",
        state,
    )


# ============================================================
# LEGACY REPLY SYSTEM
# ============================================================

@dp.message(F.reply_to_message, F.text)
async def legacy_replies(
    message: Message,
    state: FSMContext,
):
    # Only process replies in private chat.
    if message.chat.type != ChatType.PRIVATE:
        return

    original = message.reply_to_message.text or ""
    text = message.text.strip()

    register_user(message.from_user)

    # Prevent accidental handling of unrelated replies.
    recognized = None

    if "X17 REQUEST" in original:
        recognized = "request"

    elif "X17 SAFETY REPORT" in original:
        recognized = "report"

    elif "X17 APPEAL" in original:
        recognized = "appeal"

    elif "X17 PRAISE" in original:
        recognized = "praise"

    if not recognized:
        return

    number = create_legacy_ticket(
        recognized,
        message,
        text,
    )

    if recognized == "report":
        case_id = create_case(
            message,
            text,
        )

        await message.answer(
            f"""
<b>🚨 REPORT RECEIVED</b>

Ticket:
<code>REP-{number:04d}</code>

Case:
<code>{case_id}</code>

Staff have been notified.
""",
            parse_mode=ParseMode.HTML,
        )

        await admins(
            message.bot,
            f"""
🚨 <b>NEW SAFETY REPORT</b>

Case:
<code>{case_id}</code>

Ticket:
<code>REP-{number:04d}</code>

User:
<code>{message.from_user.id}</code>

{escape(text)}
""",
        )

    else:
        prefix = {
            "request": "REQ",
            "appeal": "APL",
            "praise": "PR",
        }.get(recognized, "TKT")

        await message.answer(
            f"""
<b>SUBMISSION RECEIVED</b>

Reference:
<code>{prefix}-{number:04d}</code>

Staff have been notified.
""",
            parse_mode=ParseMode.HTML,
        )

        await admins(
            message.bot,
            f"""
📥 <b>NEW {recognized.upper()}</b>

Reference:
<code>{prefix}-{number:04d}</code>

User:
<code>{message.from_user.id}</code>

{escape(text)}
""",
        )

    await state.clear()


# ============================================================
# TICKET SUBMISSIONS
# ============================================================

def extract_message_content(message: Message):
    if message.text:
        return "text", message.text

    if message.caption:
        return "caption", message.caption

    if message.photo:
        return "photo", message.caption or "[Photo]"

    if message.video:
        return "video", message.caption or "[Video]"

    if message.document:
        filename = message.document.file_name or "document"
        return "document", (
            f"[Document: {escape(filename)}]"
        )

    if message.audio:
        filename = message.audio.file_name or "audio"
        return "audio", (
            f"[Audio: {escape(filename)}]"
        )

    if message.voice:
        return "voice", "[Voice message]"

    if message.video_note:
        return "video_note", "[Video note]"

    if message.sticker:
        return "sticker", (
            f"[Sticker: {escape(message.sticker.emoji or '')}]"
        )

    if message.location:
        return "location", "[Location shared]"

    if message.contact:
        return "contact", "[Contact shared]"

    return "message", "[Unsupported message type]"


async def forward_ticket_submission(
    message: Message,
    ticket_row,
    message_type: str,
    content: str,
):
    ticket_id = ticket_row["ticket_id"]
    ticket_type = ticket_row["ticket_type"]

    store_ticket_message(
        ticket_id,
        message.from_user.id,
        message,
        message_type,
        content,
    )

    await admins(
        message.bot,
        f"""
📨 <b>TICKET SUBMISSION</b>

Ticket:
<code>{escape(ticket_id)}</code>

Type:
<b>{escape(ticket_type.upper())}</b>

User:
<code>{message.from_user.id}</code>

Username:
@{safe_username(message.from_user.username)}

Message type:
<b>{escape(message_type)}</b>

{escape(content)}
""",
    )

    # Send the actual message/file to every admin.
    for admin_id in ADMIN_IDS:
        try:
            await message.bot.forward_message(
                chat_id=admin_id,
                from_chat_id=message.chat.id,
                message_id=message.message_id,
            )

        except TelegramForbiddenError:
            logger.warning(
                "Admin %s cannot receive forwarded ticket.",
                admin_id,
            )

        except Exception:
            logger.exception(
                "Could not forward ticket %s to %s.",
                ticket_id,
                admin_id,
            )

    await send_log(
        message.bot,
        f"""
📨 <b>TICKET MESSAGE LOGGED</b>

Ticket:
<code>{escape(ticket_id)}</code>

User:
<code>{message.from_user.id}</code>

Type:
<b>{escape(message_type)}</b>
""",
    )


@dp.message(
    TicketStates.waiting_for_submission,
)
async def ticket_submission(
    message: Message,
    state: FSMContext,
):
    if message.chat.type != ChatType.PRIVATE:
        return

    register_user(message.from_user)

    data = await state.get_data()
    ticket_id = data.get("ticket_id")

    if not ticket_id:
        row = get_active_ticket(
            message.from_user.id
        )

        if not row:
            await state.clear()
            return await message.answer(
                "You do not currently have an open ticket."
            )

        ticket_id = row["ticket_id"]

    row = get_ticket(ticket_id)

    if not row or row["status"] != "open":
        await state.clear()

        return await message.answer(
            "This ticket is no longer open."
        )

    message_type, content = extract_message_content(
        message
    )

    await forward_ticket_submission(
        message,
        row,
        message_type,
        content,
    )

    await message.answer(
        f"""
<b>📨 SUBMISSION RECEIVED</b>

Ticket:
<code>{escape(ticket_id)}</code>

Your message has been sent to X17 staff.

You may continue sending relevant
information in this private chat.

<b>Do not send passwords or authentication
codes.</b>
""",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# CALLBACKS
# ============================================================

@dp.callback_query(F.data.in_({
    "rules",
    "motive",
    "tos",
    "qna",
}))
async def information_buttons(
    call: CallbackQuery,
):
    if call.data == "rules":
        await send_long_message(
            call.bot,
            call.from_user.id,
            RULES,
        )

    elif call.data == "motive":
        await send_long_message(
            call.bot,
            call.from_user.id,
            MOTIVE,
        )

    elif call.data == "tos":
        await send_long_message(
            call.bot,
            call.from_user.id,
            TOS,
        )

    elif call.data == "qna":
        await send_long_message(
            call.bot,
            call.from_user.id,
            QNA,
        )

    await call.answer()


@dp.callback_query(F.data == "ticket_panel")
async def ticket_panel_button(
    call: CallbackQuery,
):
    await call.message.answer(
        TICKET_PANEL_TEXT,
        parse_mode=ParseMode.HTML,
        reply_markup=ticket_panel(),
    )

    await call.answer()


@dp.callback_query(F.data.startswith("start_ticket:"))
async def ticket_button(
    call: CallbackQuery,
    state: FSMContext,
):
    ticket_type = call.data.split(
        ":",
        1,
    )[1]

    if ticket_type not in TICKET_TYPES:
        return await call.answer(
            "Invalid ticket type.",
            show_alert=True,
        )

    # A channel cannot start a private conversation by itself.
    if call.message.chat.type in {
        ChatType.CHANNEL,
        ChatType.GROUP,
        ChatType.SUPERGROUP,
    }:
        bot_username = (
            (await call.bot.get_me()).username
        )

        await call.answer(
            "Open the bot in DM to create your ticket.",
            show_alert=True,
        )

        await call.message.answer(
            f"""
<b>╳ X17 PRIVATE TICKET</b>

To keep your information private, tickets
are handled through the bot's private chat.

Open:
@{escape(bot_username)}

Then press /start and choose your ticket type.
""",
            parse_mode=ParseMode.HTML,
        )

        return

    await call.answer()

    await state.clear()

    existing = get_active_ticket(
        call.from_user.id
    )

    if existing:
        await call.message.answer(
            f"""
<b>OPEN TICKET FOUND</b>

You already have:

<code>{escape(existing['ticket_id'])}</code>

Type:
<b>{escape(existing['ticket_type'].upper())}</b>

Please finish that ticket before opening
another one.
""",
            parse_mode=ParseMode.HTML,
        )

        return

    await create_ticket_for_user(
        call.bot,
        call.from_user,
        ticket_type,
        state,
    )


# ============================================================
# UTILITY
# ============================================================

@dp.message(Command("id"))
async def id_command(message: Message):
    register_user(message.from_user)

    await message.answer(
        f"Your Telegram ID: <code>{message.from_user.id}</code>",
        parse_mode=ParseMode.HTML,
    )


@dp.message(Command("ping"))
async def ping(message: Message):
    register_user(message.from_user)

    await message.answer(
        "╳ X17 systems online."
    )


@dp.message(Command("health"))
async def health(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer(
            "Staff only."
        )

    try:
        with closing(db()) as connection:
            connection.execute(
                "SELECT 1"
            ).fetchone()

        db_status = "ONLINE"

    except Exception as error:
        logger.exception(
            "Database health check failed."
        )
        db_status = f"ERROR: {escape(str(error))}"

    await message.answer(
        f"""
<b>╳ X17 HEALTH CHECK</b>

Bot:
<b>ONLINE</b>

Database:
<b>{db_status}</b>

Admins:
<b>{len(ADMIN_IDS)}</b>

Database:
<code>{escape(DB_PATH)}</code>
""",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# STAFF CHECK
# ============================================================

async def staff_only(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer(
            "Staff only."
        )
        return False

    return True


# ============================================================
# STAFF — STATS
# ============================================================

@dp.message(Command("stats"))
async def stats(message: Message):
    if not await staff_only(message):
        return

    with closing(db()) as connection:
        members = connection.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

        tickets_total = connection.execute(
            "SELECT COUNT(*) FROM tickets"
        ).fetchone()[0]

        active_total = connection.execute(
            "SELECT COUNT(*) FROM active_tickets"
        ).fetchone()[0]

        active_open = connection.execute(
            """
            SELECT COUNT(*)
            FROM active_tickets
            WHERE status='open'
            """
        ).fetchone()[0]

        cases_total = connection.execute(
            "SELECT COUNT(*) FROM cases"
        ).fetchone()[0]

        open_cases = connection.execute(
            """
            SELECT COUNT(*)
            FROM cases
            WHERE status='open'
            """
        ).fetchone()[0]

        warnings = connection.execute(
            """
            SELECT COALESCE(SUM(warnings), 0)
            FROM users
            """
        ).fetchone()[0]

        muted = connection.execute(
            """
            SELECT COUNT(*)
            FROM users
            WHERE muted=1
            """
        ).fetchone()[0]

        managed_channels = connection.execute(
            "SELECT COUNT(*) FROM channels"
        ).fetchone()[0]

    await message.answer(
        f"""
<b>╳ X17 STATISTICS</b>

Members:
<b>{members}</b>

Legacy tickets:
<b>{tickets_total}</b>

Panel tickets:
<b>{active_total}</b>

Open tickets:
<b>{active_open}</b>

Cases:
<b>{cases_total}</b>

Open cases:
<b>{open_cases}</b>

Warnings:
<b>{warnings}</b>

Muted users:
<b>{muted}</b>

Managed channels:
<b>{managed_channels}</b>
""",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# STAFF — TICKETS
# ============================================================

@dp.message(Command("tickets"))
async def tickets_command(message: Message):
    if not await staff_only(message):
        return

    with closing(db()) as connection:
        rows = connection.execute(
            """
            SELECT *
            FROM active_tickets
            ORDER BY id DESC
            LIMIT 30
            """
        ).fetchall()

    if not rows:
        return await message.answer(
            "No tickets found."
        )

    lines = []

    for row in rows:
        lines.append(
            f"<b>{escape(row['ticket_id'])}</b> • "
            f"{escape(row['ticket_type'])} • "
            f"{escape(row['status'])} • "
            f"<code>{row['user_id']}</code>"
        )

    await message.answer(
        "<b>╳ ACTIVE / RECENT TICKETS</b>\n\n"
        + "\n".join(lines),
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# STAFF — VIEW TICKET
# ============================================================

@dp.message(Command("ticket"))
async def ticket_info(message: Message):
    if not await staff_only(message):
        return

    parts = message.text.split(
        maxsplit=1
    )

    if len(parts) < 2:
        return await message.answer(
            "Usage: <code>/ticket TKT-0001</code>",
            parse_mode=ParseMode.HTML,
        )

    ticket_id = parts[1].strip().upper()

    row = get_ticket(ticket_id)

    if not row:
        return await message.answer(
            "Ticket not found."
        )

    with closing(db()) as connection:
        submissions = connection.execute(
            """
            SELECT COUNT(*)
            FROM ticket_messages
            WHERE ticket_id=?
            """,
            (ticket_id,),
        ).fetchone()[0]

    await message.answer(
        f"""
<b>╳ TICKET INFORMATION</b>

Ticket:
<code>{escape(row['ticket_id'])}</code>

Type:
<b>{escape(row['ticket_type'].upper())}</b>

User:
<code>{row['user_id']}</code>

Username:
@{safe_username(row['username'])}

Status:
<b>{escape(row['status'].upper())}</b>

Created:
<code>{escape(row['created_at'])}</code>

Closed:
<code>{escape(row['closed_at'] or 'N/A')}</code>

Submissions:
<b>{submissions}</b>
""",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# STAFF — CLOSE TICKET
# ============================================================

@dp.message(Command("close_ticket"))
async def close_ticket(message: Message):
    if not await staff_only(message):
        return

    parts = message.text.split(
        maxsplit=1
    )

    if len(parts) < 2:
        return await message.answer(
            "Usage: <code>/close_ticket TKT-0001</code>",
            parse_mode=ParseMode.HTML,
        )

    ticket_id = parts[1].strip().upper()

    row = get_ticket(ticket_id)

    if not row:
        return await message.answer(
            "Ticket not found."
        )

    if row["status"] == "closed":
        return await message.answer(
            "That ticket is already closed."
        )

    closed_row = close_active_ticket(
        ticket_id
    )

    add_action(
        message.from_user.id,
        row["user_id"],
        "close_ticket",
        ticket_id,
    )

    await message.answer(
        f"✅ Ticket <b>{escape(ticket_id)}</b> closed.",
        parse_mode=ParseMode.HTML,
    )

    try:
        await message.bot.send_message(
            row["user_id"],
            f"""
<b>╳ X17 TICKET CLOSED</b>

Ticket:
<code>{escape(ticket_id)}</code>

Your ticket has been closed by staff.

If you still need assistance, you may
open another ticket.
""",
            parse_mode=ParseMode.HTML,
        )

    except TelegramForbiddenError:
        logger.info(
            "User %s blocked the bot.",
            row["user_id"],
        )

    except Exception:
        logger.exception(
            "Could not notify user about closed ticket."
        )

    await send_log(
        message.bot,
        f"""
🔒 <b>TICKET CLOSED</b>

Ticket:
<code>{escape(ticket_id)}</code>

Closed by:
<code>{message.from_user.id}</code>

User:
<code>{row['user_id']}</code>
""",
    )


# ============================================================
# STAFF — CASES
# ============================================================

@dp.message(Command("cases"))
async def cases_command(message: Message):
    if not await staff_only(message):
        return

    with closing(db()) as connection:
        rows = connection.execute(
            """
            SELECT
                case_id,
                category,
                status,
                user_id
            FROM cases
            ORDER BY id DESC
            LIMIT 30
            """
        ).fetchall()

    if not rows:
        return await message.answer(
            "No cases found."
        )

    lines = []

    for row in rows:
        lines.append(
            f"<b>{escape(row['case_id'])}</b> • "
            f"{escape(row['category'])} • "
            f"{escape(row['status'])} • "
            f"<code>{row['user_id']}</code>"
        )

    await message.answer(
        "<b>╳ RECENT CASES</b>\n\n"
        + "\n".join(lines),
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# STAFF — CLOSE LEGACY TICKET
# ============================================================

@dp.message(Command("close"))
async def close_command(message: Message):
    if not await staff_only(message):
        return

    parts = message.text.split()

    if len(parts) < 2 or not parts[1].isdigit():
        return await message.answer(
            "Usage: <code>/close TICKET_ID</code>",
            parse_mode=ParseMode.HTML,
        )

    ticket_number = int(parts[1])

    with closing(db()) as connection:
        cursor = connection.execute(
            """
            UPDATE tickets
            SET status='closed',
                closed_at=?
            WHERE id=?
            """,
            (
                now(),
                ticket_number,
            ),
        )

        connection.commit()

        changed = cursor.rowcount

    if not changed:
        return await message.answer(
            "Legacy ticket not found."
        )

    await message.answer(
        f"Ticket #{ticket_number:04d} closed."
    )


# ============================================================
# STAFF — WARN
# ============================================================

@dp.message(Command("warn"))
async def warn_command(message: Message):
    if not await staff_only(message):
        return

    parts = message.text.split(
        maxsplit=2
    )

    if len(parts) < 2 or not parts[1].isdigit():
        return await message.answer(
            "Usage: /warn USER_ID [reason]"
        )

    target = int(parts[1])
    reason = (
        parts[2]
        if len(parts) > 2
        else "No reason provided"
    )

    with closing(db()) as connection:
        connection.execute(
            """
            INSERT OR IGNORE INTO users
            (
                user_id,
                username,
                first_name,
                joined_at,
                last_seen
            )
            VALUES (?, '', '', ?, ?)
            """,
            (
                target,
                now(),
                now(),
            ),
        )

        connection.execute(
            """
            UPDATE users
            SET warnings=warnings+1
            WHERE user_id=?
            """,
            (target,),
        )

        connection.commit()

    add_action(
        message.from_user.id,
        target,
        "warn",
        reason,
    )

    await message.answer(
        f"⚠️ Warning recorded for <code>{target}</code>.",
        parse_mode=ParseMode.HTML,
    )

    try:
        await message.bot.send_message(
            target,
            f"""
⚠️ <b>X17 WARNING</b>

A warning has been recorded on your account.

Reason:
{escape(reason)}
""",
            parse_mode=ParseMode.HTML,
        )
    except Exception:
        logger.info(
            "Could not notify warned user %s.",
            target,
        )


# ============================================================
# STAFF — UNWARN
# ============================================================

@dp.message(Command("unwarn"))
async def unwarn_command(message: Message):
    if not await staff_only(message):
        return

    parts = message.text.split()

    if len(parts) < 2 or not parts[1].isdigit():
        return await message.answer(
            "Usage: /unwarn USER_ID"
        )

    target = int(parts[1])

    with closing(db()) as connection:
        connection.execute(
            """
            UPDATE users
            SET warnings=MAX(warnings-1,0)
            WHERE user_id=?
            """,
            (target,),
        )

        connection.commit()

    add_action(
        message.from_user.id,
        target,
        "unwarn",
        "Warning count reduced",
    )

    await message.answer(
        "Warning count reduced."
    )


# ============================================================
# STAFF — MUTE
# ============================================================

@dp.message(Command("mute"))
async def mute_command(message: Message):
    if not await staff_only(message):
        return

    parts = message.text.split(
        maxsplit=2
    )

    if len(parts) < 2 or not parts[1].isdigit():
        return await message.answer(
            "Usage: /mute USER_ID [reason]"
        )

    target = int(parts[1])
    reason = (
        parts[2]
        if len(parts) > 2
        else "No reason provided"
    )

    with closing(db()) as connection:
        connection.execute(
            """
            INSERT OR IGNORE INTO users
            (
                user_id,
                username,
                first_name,
                joined_at,
                last_seen
            )
            VALUES (?, '', '', ?, ?)
            """,
            (
                target,
                now(),
                now(),
            ),
        )

        connection.execute(
            """
            UPDATE users
            SET muted=1
            WHERE user_id=?
            """,
            (target,),
        )

        connection.commit()

    add_action(
        message.from_user.id,
        target,
        "mute",
        reason,
    )

    await message.answer(
        f"🔇 Mute recorded for <code>{target}</code>.",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# STAFF — UNMUTE
# ============================================================

@dp.message(Command("unmute"))
async def unmute_command(message: Message):
    if not await staff_only(message):
        return

    parts = message.text.split()

    if len(parts) < 2 or not parts[1].isdigit():
        return await message.answer(
            "Usage: /unmute USER_ID"
        )

    target = int(parts[1])

    with closing(db()) as connection:
        connection.execute(
            """
            UPDATE users
            SET muted=0
            WHERE user_id=?
            """,
            (target,),
        )

        connection.commit()

    add_action(
        message.from_user.id,
        target,
        "unmute",
        "Mute removed",
    )

    await message.answer(
        "🔊 Mute flag cleared."
    )


# ============================================================
# STAFF — LOOKUP
# ============================================================

@dp.message(Command("lookup"))
async def lookup_command(message: Message):
    if not await staff_only(message):
        return

    parts = message.text.split()

    if len(parts) < 2 or not parts[1].isdigit():
        return await message.answer(
            "Usage: /lookup USER_ID"
        )

    target = int(parts[1])

    with closing(db()) as connection:
        user = connection.execute(
            """
            SELECT *
            FROM users
            WHERE user_id=?
            """,
            (target,),
        ).fetchone()

    if not user:
        return await message.answer(
            "User not found."
        )

    username = (
        f"@{safe_username(user['username'])}"
        if user["username"]
        else "none"
    )

    await message.answer(
        f"""
<b>╳ USER LOOKUP</b>

ID:
<code>{user['user_id']}</code>

Username:
{username}

Name:
{escape(user['first_name'] or 'Unknown')}

Warnings:
<b>{user['warnings']}</b>

Muted:
<b>{'Yes' if user['muted'] else 'No'}</b>

Joined:
<code>{escape(user['joined_at'] or 'Unknown')}</code>

Last seen:
<code>{escape(user['last_seen'] or 'Unknown')}</code>
""",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# STAFF — ANNOUNCE
# ============================================================

@dp.message(Command("announce"))
async def announce_command(message: Message):
    if not await staff_only(message):
        return

    parts = message.text.split(
        maxsplit=1
    )

    if len(parts) < 2:
        return await message.answer(
            "Usage: /announce MESSAGE"
        )

    announcement = escape(parts[1])

    text = f"""
<b>╳ X17 ANNOUNCEMENT</b>

{announcement}
"""

    # If configured, announce to the designated channel.
    if ANNOUNCE_CHAT_ID:
        try:
            await send_long_message(
                message.bot,
                ANNOUNCE_CHAT_ID,
                text,
            )

            await message.answer(
                "✅ Announcement sent to the configured channel."
            )

        except Exception as error:
            logger.exception(
                "Announcement failed."
            )

            await message.answer(
                f"""
❌ Announcement failed.

<code>{escape(str(error))}</code>
""",
                parse_mode=ParseMode.HTML,
            )

        return

    # Otherwise announce in the current chat.
    try:
        await send_long_message(
            message.bot,
            message.chat.id,
            text,
        )

        if message.chat.id != message.from_user.id:
            await message.answer(
                "✅ Announcement posted in this chat."
            )

    except Exception as error:
        logger.exception(
            "Announcement failed."
        )

        await message.answer(
            f"""
❌ Announcement failed.

<code>{escape(str(error))}</code>
""",
            parse_mode=ParseMode.HTML,
        )


# ============================================================
# STAFF — BROADCAST
# ============================================================

@dp.message(Command("broadcast"))
async def broadcast_command(message: Message):
    if not await staff_only(message):
        return

    parts = message.text.split(
        maxsplit=1
    )

    if len(parts) < 2:
        return await message.answer(
            "Usage: /broadcast MESSAGE"
        )

    broadcast_text = parts[1]

    with closing(db()) as connection:
        ids = [
            row[0]
            for row in connection.execute(
                "SELECT user_id FROM users"
            ).fetchall()
        ]

    sent = 0
    failed = 0
    blocked = 0

    status = await message.answer(
        f"📡 Starting broadcast to <b>{len(ids)}</b> users...",
        parse_mode=ParseMode.HTML,
    )

    for index, user_id in enumerate(ids, start=1):
        try:
            await message.bot.send_message(
                user_id,
                f"""
<b>╳ X17 BROADCAST</b>

{escape(broadcast_text)}
""",
                parse_mode=ParseMode.HTML,
            )

            sent += 1

        except TelegramRetryAfter as error:
            await asyncio.sleep(
                error.retry_after
            )

            try:
                await message.bot.send_message(
                    user_id,
                    f"""
<b>╳ X17 BROADCAST</b>

{escape(broadcast_text)}
""",
                    parse_mode=ParseMode.HTML,
                )

                sent += 1

            except Exception:
                failed += 1

        except TelegramForbiddenError:
            failed += 1
            blocked += 1

        except TelegramBadRequest:
            failed += 1

        except Exception:
            failed += 1
            logger.exception(
                "Broadcast failed for %s",
                user_id,
            )

        await asyncio.sleep(
            BROADCAST_DELAY
        )

        if index % 25 == 0:
            try:
                await status.edit_text(
                    f"""
📡 <b>BROADCAST IN PROGRESS</b>

Processed:
<b>{index}/{len(ids)}</b>

Sent:
<b>{sent}</b>

Failed:
<b>{failed}</b>
""",
                    parse_mode=ParseMode.HTML,
                )
            except Exception:
                pass

    with closing(db()) as connection:
        connection.execute(
            """
            INSERT INTO broadcast_log
            (
                actor_id,
                message_text,
                sent,
                failed,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                message.from_user.id,
                broadcast_text,
                sent,
                failed,
                now(),
            ),
        )

        connection.commit()

    try:
        await status.edit_text(
            f"""
<b>╳ BROADCAST COMPLETE</b>

Total:
<b>{len(ids)}</b>

Delivered:
<b>{sent}</b>

Failed:
<b>{failed}</b>

Blocked/unavailable:
<b>{blocked}</b>
""",
            parse_mode=ParseMode.HTML,
        )
    except Exception:
        pass


# ============================================================
# CHANNEL — ADD
# ============================================================

@dp.message(Command("add_channel"))
async def add_channel_command(message: Message):
    if not await staff_only(message):
        return

    parts = message.text.split(
        maxsplit=2
    )

    if (
        len(parts) < 3
        or not parts[1].lstrip("-").isdigit()
    ):
        return await message.answer(
            "Usage: /add_channel CHANNEL_ID CHANNEL_NAME"
        )

    channel_id = int(parts[1])
    channel_name = parts[2]

    try:
        chat = await message.bot.get_chat(
            channel_id
        )

        username = chat.username or ""
        actual_name = chat.title or channel_name

    except Exception as error:
        return await message.answer(
            f"""
❌ I cannot access that channel.

Make sure the bot is in the channel and
has the required permissions.

<code>{escape(str(error))}</code>
""",
            parse_mode=ParseMode.HTML,
        )

    add_channel(
        channel_id,
        actual_name,
        username,
        message.from_user.id,
    )

    log_channel_action(
        message.from_user.id,
        channel_id,
        "add_channel",
        actual_name,
    )

    await message.answer(
        f"""
✅ <b>Channel added.</b>

Name:
<b>{escape(actual_name)}</b>

ID:
<code>{channel_id}</code>

Username:
@{safe_username(username)}
""",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# CHANNEL — REMOVE
# ============================================================

@dp.message(Command("remove_channel"))
async def remove_channel_command(message: Message):
    if not await staff_only(message):
        return

    parts = message.text.split()

    if (
        len(parts) < 2
        or not parts[1].lstrip("-").isdigit()
    ):
        return await message.answer(
            "Usage: /remove_channel CHANNEL_ID"
        )

    channel_id = int(parts[1])

    if not get_channel_info(channel_id):
        return await message.answer(
            "Channel not tracked."
        )

    remove_channel_db(channel_id)

    log_channel_action(
        message.from_user.id,
        channel_id,
        "remove_channel",
    )

    await message.answer(
        f"Channel <code>{channel_id}</code> removed.",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# CHANNEL — STATUS
# ============================================================

@dp.message(Command("channel_status"))
async def channel_status(message: Message):
    if not await staff_only(message):
        return

    rows = list_channels_db()

    if not rows:
        return await message.answer(
            "No managed channels."
        )

    lines = []

    for row in rows:
        pin = (
            row["pinned_message_id"]
            or "none"
        )

        lines.append(
            f"""
<b>{escape(row['channel_name'] or 'Unnamed')}</b>

ID:
<code>{row['channel_id']}</code>

Pinned message:
<code>{pin}</code>

Updated:
<code>{escape(row['last_updated'] or 'never')}</code>
"""
        )

    await message.answer(
        "<b>╳ CHANNEL STATUS</b>\n"
        + "\n".join(lines),
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# CHANNEL — LIST
# ============================================================

@dp.message(Command("list_channels"))
async def list_channels_command(message: Message):
    if not await staff_only(message):
        return

    rows = list_channels_db()

    if not rows:
        return await message.answer(
            "No managed channels."
        )

    lines = []

    for row in rows:
        username = (
            f"@{safe_username(row['channel_username'])}"
            if row["channel_username"]
            else "none"
        )

        lines.append(
            f"<b>{escape(row['channel_name'] or 'Unnamed')}</b> "
            f"• <code>{row['channel_id']}</code> "
            f"• {username}"
        )

    await message.answer(
        "<b>╳ MANAGED CHANNELS</b>\n\n"
        + "\n".join(lines),
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# CHANNEL CONTENT
# ============================================================

def channel_standard_content():
    return [
        ("MOTIVE", MOTIVE),
        ("RULES", RULES),
        ("TOS", TOS),
        ("QNA", QNA),
    ]


async def pin_to_channel(
    bot: Bot,
    channel_id: int,
    text: str,
):
    parts = split_text(text)

    first = None

    for part in parts:
        sent = await bot.send_message(
            channel_id,
            part,
            parse_mode=ParseMode.HTML,
        )

        if first is None:
            first = sent

    if first:
        await bot.pin_chat_message(
            channel_id,
            first.message_id,
            disable_notification=True,
        )

        return first.message_id

    return None


async def unpin_channel(
    bot: Bot,
    channel_id: int,
):
    info = get_channel_info(channel_id)

    if info and info["pinned_message_id"]:
        try:
            await bot.unpin_chat_message(
                channel_id,
                info["pinned_message_id"],
            )
            return

        except TelegramAPIError:
            logger.info(
                "Stored pinned message could not be unpinned."
            )

    try:
        await bot.unpin_chat_message(
            channel_id
        )

    except TelegramAPIError:
        pass


# ============================================================
# CHANNEL — REMAKE
# ============================================================

@dp.message(Command("remake_channels"))
async def remake_channels(message: Message):
    if not await staff_only(message):
        return

    rows = list_channels_db()

    if not rows:
        return await message.answer(
            "No managed channels."
        )

    content = "\n\n".join(
        text
        for _, text in channel_standard_content()
    )

    results = []

    for row in rows:
        channel_id = row["channel_id"]

        try:
            await unpin_channel(
                message.bot,
                channel_id,
            )

            message_id = await pin_to_channel(
                message.bot,
                channel_id,
                content,
            )

            update_channel_pin(
                channel_id,
                message_id,
                content,
            )

            log_channel_action(
                message.from_user.id,
                channel_id,
                "remake_channels",
                "success",
            )

            results.append(
                f"✅ {escape(row['channel_name'] or str(channel_id))}"
            )

        except Exception as error:
            logger.exception(
                "Failed remaking channel %s.",
                channel_id,
            )

            log_channel_action(
                message.from_user.id,
                channel_id,
                "remake_channels",
                f"failed: {error}",
            )

            results.append(
                f"❌ {escape(row['channel_name'] or str(channel_id))}"
            )

    await message.answer(
        "<b>╳ REMAKE CHANNELS</b>\n\n"
        + "\n".join(results),
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# CHANNEL — SYNC
# ============================================================

@dp.message(Command("sync_channels"))
async def sync_channels(message: Message):
    if not await staff_only(message):
        return

    rows = list_channels_db()

    if not rows:
        return await message.answer(
            "No managed channels."
        )

    content = "\n\n".join(
        text
        for _, text in channel_standard_content()
    )

    results = []

    for row in rows:
        channel_id = row["channel_id"]

        try:
            if row["pinned_message_id"]:
                try:
                    # Telegram cannot edit a message into >4096
                    # characters, so only use this when appropriate.
                    if len(content) <= MAX_TELEGRAM_TEXT:
                        await message.bot.edit_message_text(
                            chat_id=channel_id,
                            message_id=row["pinned_message_id"],
                            text=content,
                            parse_mode=ParseMode.HTML,
                        )

                        update_channel_pin(
                            channel_id,
                            row["pinned_message_id"],
                            content,
                        )

                        results.append(
                            f"✅ {escape(row['channel_name'] or str(channel_id))} — updated"
                        )

                        continue

                except Exception:
                    logger.info(
                        "Stored pin could not be edited; recreating."
                    )

            await unpin_channel(
                message.bot,
                channel_id,
            )

            message_id = await pin_to_channel(
                message.bot,
                channel_id,
                content,
            )

            update_channel_pin(
                channel_id,
                message_id,
                content,
            )

            results.append(
                f"✅ {escape(row['channel_name'] or str(channel_id))} — recreated"
            )

        except Exception as error:
            logger.exception(
                "Failed syncing channel %s.",
                channel_id,
            )

            results.append(
                f"❌ {escape(row['channel_name'] or str(channel_id))}"
            )

    await message.answer(
        "<b>╳ SYNC CHANNELS</b>\n\n"
        + "\n".join(results),
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# TICKET PANEL COMMAND
# ============================================================

@dp.message(Command("ticketpanel"))
async def ticketpanel_command(message: Message):
    if not await staff_only(message):
        return

    parts = message.text.split(
        maxsplit=1
    )

    if len(parts) < 2:
        return await message.answer(
            """
<b>Usage</b>

<code>/ticketpanel CHANNEL_ID</code>

<b>Example</b>

<code>/ticketpanel -1001234567890</code>
""",
            parse_mode=ParseMode.HTML,
        )

    channel_id_text = parts[1].strip()

    if not channel_id_text.lstrip("-").isdigit():
        return await message.answer(
            "Invalid channel ID."
        )

    channel_id = int(channel_id_text)

    try:
        chat = await message.bot.get_chat(
            channel_id
        )

    except Exception as error:
        return await message.answer(
            f"""
❌ I cannot access that channel.

<code>{escape(str(error))}</code>
""",
            parse_mode=ParseMode.HTML,
        )

    # Automatically register the channel.
    add_channel(
        channel_id,
        chat.title or "Unnamed",
        chat.username or "",
        message.from_user.id,
        "Ticket panel channel",
    )

    try:
        panel_message = await message.bot.send_message(
            channel_id,
            TICKET_PANEL_TEXT,
            parse_mode=ParseMode.HTML,
            reply_markup=ticket_panel(),
        )

        log_channel_action(
            message.from_user.id,
            channel_id,
            "ticket_panel",
            str(panel_message.message_id),
        )

        await send_log(
            message.bot,
            f"""
🎫 <b>TICKET PANEL CREATED</b>

Channel:
<code>{channel_id}</code>

Message:
<code>{panel_message.message_id}</code>

Created by:
<code>{message.from_user.id}</code>
""",
        )

        await message.answer(
            f"""
✅ <b>Ticket panel posted.</b>

Channel:
<b>{escape(chat.title or 'Unknown')}</b>

Message ID:
<code>{panel_message.message_id}</code>

The channel has also been registered
in the X17 database.
""",
            parse_mode=ParseMode.HTML,
        )

    except Exception as error:
        await message.answer(
            f"""
❌ Failed to create the ticket panel.

Make sure the bot has permission to
post messages in the channel.

<code>{escape(str(error))}</code>
""",
            parse_mode=ParseMode.HTML,
        )


# ============================================================
# FALLBACK PRIVATE MESSAGE
# ============================================================

@dp.message(F.chat.type == ChatType.PRIVATE)
async def private_fallback(
    message: Message,
    state: FSMContext,
):
    """
    If the user has an open ticket but somehow lost FSM state,
    recover the ticket automatically.
    """

    if message.text and message.text.startswith("/"):
        return

    register_user(message.from_user)

    current_state = await state.get_state()

    if current_state:
        return

    row = get_active_ticket(
        message.from_user.id
    )

    if not row:
        return

    await state.set_state(
        TicketStates.waiting_for_submission
    )

    await state.update_data(
        ticket_id=row["ticket_id"],
        ticket_type=row["ticket_type"],
    )

    message_type, content = extract_message_content(
        message
    )

    await forward_ticket_submission(
        message,
        row,
        message_type,
        content,
    )

    await message.answer(
        f"""
📨 Your message was added to
ticket <code>{escape(row['ticket_id'])}</code>.
""",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# ERROR HANDLER
# ============================================================

@dp.errors()
async def global_error_handler(event):
    logger.exception(
        "Unhandled aiogram error: %s",
        event.exception,
    )


# ============================================================
# MAIN
# ============================================================

async def main():
    init_db()

    if not TOKEN:
        raise RuntimeError(
            "BOT_TOKEN is missing. Add BOT_TOKEN to Railway Variables."
        )

    if not ADMIN_IDS:
        logger.warning(
            "ADMIN_IDS is empty. Staff commands are disabled."
        )

    bot = Bot(
        token=TOKEN,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML
        ),
    )

    try:
        me = await bot.get_me()

        logger.info(
            "Connected to Telegram as @%s (%s)",
            me.username,
            me.id,
        )

        logger.info(
            "Database: %s",
            DB_PATH,
        )

        logger.info(
            "Admins configured: %s",
            len(ADMIN_IDS),
        )

        logger.info(
            "Starting X17 polling..."
        )

        await dp.start_polling(
            bot,
            allowed_updates=dp.resolve_used_update_types(),
        )

    except TelegramConflictError:
        logger.critical(
            """
Telegram polling conflict detected.

Telegram is already receiving updates from
another process using this BOT_TOKEN.

Make sure only ONE Railway replica/process,
local development process, or other host is
running this bot.
"""
        )

        raise

    except TelegramAPIError:
        logger.exception(
            "Telegram API error while starting bot."
        )

        raise

    finally:
        await bot.session.close()

        logger.info(
            "X17 bot shutdown complete."
        )


# ============================================================
# START
# ============================================================

if __name__ == "__main__":
    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        logger.info(
            "X17 bot stopped manually."
        )

    except TelegramConflictError:
        # Already logged above.
        raise

    except Exception:
        logger.exception(
            "X17 bot stopped because of an unexpected error."
        )
        raise
