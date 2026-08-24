import asyncio
import html
import logging
import os
import re
import sqlite3
import time
from collections import defaultdict, deque
from contextlib import closing
from datetime import datetime, timedelta, timezone
from typing import Optional

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatMemberStatus, ChatType, ParseMode
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramConflictError,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
)
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (
    CallbackQuery,
    ChatPermissions,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv


# ============================================================
# X17 HIDEOUT BOT
# Community Management / Support / Safety / AutoMod
#
# aiogram 3.x
# Python 3.11+
# ============================================================


# ============================================================
# ENVIRONMENT
# ============================================================

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN", "").strip()

DB_PATH = os.getenv("DB_PATH", "x17.db").strip() or "x17.db"

LOG_CHAT_ID = 0
try:
    LOG_CHAT_ID = int(os.getenv("LOG_CHAT_ID", "0") or 0)
except ValueError:
    LOG_CHAT_ID = 0


def parse_id_set(value: str) -> set[int]:
    result = set()

    for item in value.split(","):
        item = item.strip()

        if not item:
            continue

        try:
            result.add(int(item))
        except ValueError:
            logging.warning("Ignoring invalid Telegram ID: %s", item)

    return result


ADMIN_IDS = parse_id_set(os.getenv("ADMIN_IDS", ""))

# Optional additional staff IDs.
STAFF_IDS = parse_id_set(os.getenv("STAFF_IDS", ""))

ALL_STAFF_IDS = ADMIN_IDS | STAFF_IDS


# ============================================================
# AUTOMOD CONFIGURATION
# ============================================================

AUTOMOD_ENABLED = os.getenv("AUTOMOD_ENABLED", "true").lower() in {
    "1",
    "true",
    "yes",
    "on",
}

AUTOMOD_DELETE_LINKS = os.getenv(
    "AUTOMOD_DELETE_LINKS",
    "false",
).lower() in {"1", "true", "yes", "on"}

AUTOMOD_BLOCK_CAPS = os.getenv(
    "AUTOMOD_BLOCK_CAPS",
    "true",
).lower() in {"1", "true", "yes", "on"}

AUTOMOD_MAX_MENTIONS = int(
    os.getenv("AUTOMOD_MAX_MENTIONS", "6")
)

AUTOMOD_MAX_MESSAGES = int(
    os.getenv("AUTOMOD_MAX_MESSAGES", "7")
)

AUTOMOD_MESSAGE_WINDOW = float(
    os.getenv("AUTOMOD_MESSAGE_WINDOW", "8")
)

AUTOMOD_DUPLICATE_WINDOW = float(
    os.getenv("AUTOMOD_DUPLICATE_WINDOW", "30")
)

AUTOMOD_MAX_WARNINGS_BEFORE_MUTE = int(
    os.getenv("AUTOMOD_MAX_WARNINGS_BEFORE_MUTE", "3")
)

AUTOMOD_MUTE_MINUTES = int(
    os.getenv("AUTOMOD_MUTE_MINUTES", "5")
)

AUTOMOD_MAX_MESSAGE_LENGTH = int(
    os.getenv("AUTOMOD_MAX_MESSAGE_LENGTH", "4000")
)

# Put your own terms in Railway variables:
#
# BLOCKED_WORDS=word1,word2,word3
#
# Keep this list focused on words your community actually wants
# automatically moderated.
BLOCKED_WORDS = {
    item.strip().lower()
    for item in os.getenv("BLOCKED_WORDS", "").split(",")
    if item.strip()
}


# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger("x17")


# ============================================================
# DISPATCHER
# ============================================================

dp = Dispatcher()


# ============================================================
# IN-MEMORY AUTOMOD STATE
# ============================================================

message_times: dict[tuple[int, int], deque[float]] = defaultdict(
    lambda: deque(maxlen=30)
)

recent_messages: dict[tuple[int, int], deque[tuple[float, str]]] = defaultdict(
    lambda: deque(maxlen=10)
)

automod_cooldowns: dict[tuple[int, int], float] = {}

# Prevents repeated button presses from creating duplicate tickets.
ticket_button_locks: dict[int, float] = {}


# ============================================================
# TEXT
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

Online communities can encounter individuals or groups
who attempt to cause harm through harassment, privacy
violations, threats, scams, account abuse, service
disruption, or coordinated attacks.

X17 does not participate in these activities.

Serious incidents should be handled through documentation,
moderation, platform reporting, safety procedures, and
appropriate authorities when necessary.

═══════════════════════════════════════

<b>III. THE DEFENSIVE STANDARD</b>

X17 follows a defensive-first philosophy.

We do not act because of rumors.

We do not act because someone is disliked.

We do not act for entertainment.

We do not act to build a reputation.

We act to protect the community and maintain a safe
environment.

<b>Claims require evidence.
Evidence requires verification.
Actions require justification.</b>

═══════════════════════════════════════

<b>IV. THE WHITE KNIGHT PRINCIPLE</b>

X17 believes in helping members who are being targeted
or unfairly treated.

Helping someone does not mean becoming another aggressor.

Members are expected to:

⊢ Remain calm.
⊢ Preserve relevant evidence.
⊢ Avoid retaliation.
⊢ Avoid spreading private information.
⊢ Report incidents through proper channels.
⊢ Allow authorized staff to review the situation.

<b>The objective is safety, accountability, and resolution.</b>

═══════════════════════════════════════

<b>V. THE STANDARD OF ENGAGEMENT</b>

Before serious community action is considered:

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

Do not:

⊢ Threaten someone back.
⊢ Dox someone.
⊢ Attempt to access another person's accounts.
⊢ Disrupt another person's services.
⊢ Encourage harassment.
⊢ Publish private information.
⊢ Attempt intimidation.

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

═══════════════════════════════════════

<b>IX. FINAL DIRECTIVE</b>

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

══════════════════════════════════════════════════════════

<b>╳ X17 HIDEOUT</b>

<b>PRIVATE • DISCIPLINED • RESPONSIBLE</b>
"""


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


TICKET_PANEL_TEXT = """
<b>╳ X17 SUPPORT CENTER</b>

═══════════════════════════════════════

<b>Need assistance?</b>

Use one of the buttons below to privately
contact the X17 staff team.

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
# DATABASE
# ============================================================

def db() -> sqlite3.Connection:
    connection = sqlite3.connect(
        DB_PATH,
        timeout=20,
        check_same_thread=False,
    )

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA busy_timeout=20000")

    return connection


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_db() -> None:
    connection = db()

    try:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT DEFAULT '',
                first_name TEXT DEFAULT '',
                joined_at TEXT NOT NULL,
                warnings INTEGER DEFAULT 0,
                muted INTEGER DEFAULT 0,
                banned INTEGER DEFAULT 0,
                automod_warnings INTEGER DEFAULT 0,
                last_seen TEXT
            );

            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id TEXT UNIQUE,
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
                closed_at TEXT,
                assigned_to INTEGER,
                last_message_at TEXT
            );

            CREATE TABLE IF NOT EXISTS ticket_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id TEXT NOT NULL,
                user_id INTEGER,
                direction TEXT NOT NULL,
                message_id INTEGER,
                text TEXT DEFAULT '',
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
                created_at TEXT NOT NULL,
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
                channel_name TEXT DEFAULT '',
                channel_username TEXT DEFAULT '',
                description TEXT DEFAULT '',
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

            CREATE TABLE IF NOT EXISTS automod_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER,
                user_id INTEGER,
                action TEXT,
                reason TEXT,
                message_id INTEGER,
                created_at TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_active_ticket_user
            ON active_tickets(user_id, status);

            CREATE INDEX IF NOT EXISTS idx_ticket_messages_ticket
            ON ticket_messages(ticket_id);

            CREATE INDEX IF NOT EXISTS idx_actions_target
            ON actions(target_id);

            CREATE INDEX IF NOT EXISTS idx_automod_events_user
            ON automod_events(user_id);
            """
        )

        # Existing databases from your previous bot may be missing
        # these columns. SQLite does not support IF NOT EXISTS for
        # ALTER TABLE, so check before adding them.
        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(users)"
            ).fetchall()
        }

        migrations = {
            "banned": "ALTER TABLE users ADD COLUMN banned INTEGER DEFAULT 0",
            "automod_warnings": (
                "ALTER TABLE users "
                "ADD COLUMN automod_warnings INTEGER DEFAULT 0"
            ),
            "last_seen": (
                "ALTER TABLE users "
                "ADD COLUMN last_seen TEXT"
            ),
        }

        for column, statement in migrations.items():
            if column not in columns:
                connection.execute(statement)

        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(active_tickets)"
            ).fetchall()
        }

        active_migrations = {
            "assigned_to": (
                "ALTER TABLE active_tickets "
                "ADD COLUMN assigned_to INTEGER"
            ),
            "last_message_at": (
                "ALTER TABLE active_tickets "
                "ADD COLUMN last_message_at TEXT"
            ),
        }

        for column, statement in active_migrations.items():
            if column not in columns:
                connection.execute(statement)

        connection.commit()

    finally:
        connection.close()


# ============================================================
# DATABASE HELPERS
# ============================================================

def register_user_from_message(message: Message) -> None:
    if not message.from_user:
        return

    user = message.from_user

    connection = db()

    try:
        connection.execute(
            """
            INSERT INTO users
            (
                user_id,
                username,
                first_name,
                joined_at,
                warnings,
                muted,
                banned,
                automod_warnings,
                last_seen
            )
            VALUES (?, ?, ?, ?, 0, 0, 0, 0, ?)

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

    finally:
        connection.close()


def get_user(user_id: int):
    connection = db()

    try:
        return connection.execute(
            "SELECT * FROM users WHERE user_id=?",
            (user_id,),
        ).fetchone()
    finally:
        connection.close()


def is_staff(user_id: int) -> bool:
    return user_id in ALL_STAFF_IDS


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


# ============================================================
# SAFE TEXT HELPERS
# ============================================================

def esc(value) -> str:
    return html.escape(str(value or ""))


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def message_text(message: Message) -> str:
    return (message.text or message.caption or "").strip()


def split_text(text: str, limit: int = 3900) -> list[str]:
    if not text:
        return [""]

    chunks = []

    while len(text) > limit:
        split_at = text.rfind("\n", 0, limit)

        if split_at < 500:
            split_at = text.rfind(" ", 0, limit)

        if split_at < 500:
            split_at = limit

        chunks.append(text[:split_at])
        text = text[split_at:].lstrip()

    if text:
        chunks.append(text)

    return chunks


async def send_long_message(
    bot: Bot,
    chat_id: int,
    text: str,
    parse_mode: Optional[ParseMode] = ParseMode.HTML,
    reply_markup=None,
) -> list[Message]:
    results = []

    chunks = split_text(text)

    for index, chunk in enumerate(chunks):
        markup = reply_markup if index == len(chunks) - 1 else None

        result = await bot.send_message(
            chat_id,
            chunk,
            parse_mode=parse_mode,
            reply_markup=markup,
        )

        results.append(result)

        if len(chunks) > 1:
            await asyncio.sleep(0.05)

    return results


# ============================================================
# LOGGING HELPERS
# ============================================================

async def send_log(bot: Bot, text: str) -> None:
    if not LOG_CHAT_ID:
        return

    try:
        await send_long_message(
            bot,
            LOG_CHAT_ID,
            text,
            ParseMode.HTML,
        )

    except Exception as error:
        logger.warning("Unable to send log message: %s", error)


async def notify_staff(bot: Bot, text: str) -> None:
    for user_id in ALL_STAFF_IDS:
        try:
            await send_long_message(
                bot,
                user_id,
                text,
                ParseMode.HTML,
            )

        except TelegramRetryAfter as error:
            await asyncio.sleep(error.retry_after)

            try:
                await send_long_message(
                    bot,
                    user_id,
                    text,
                    ParseMode.HTML,
                )
            except Exception as retry_error:
                logger.warning(
                    "Staff notification retry failed: %s",
                    retry_error,
                )

        except Exception as error:
            logger.warning(
                "Unable to notify staff %s: %s",
                user_id,
                error,
            )


# ============================================================
# ACTION LOGGING
# ============================================================

def record_action(
    actor_id: int,
    target_id: int,
    action: str,
    reason: str,
) -> None:
    connection = db()

    try:
        connection.execute(
            """
            INSERT INTO actions
            (actor_id, target_id, action, reason, created_at)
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

    finally:
        connection.close()


def record_automod_event(
    chat_id: int,
    user_id: int,
    action: str,
    reason: str,
    message_id: int,
) -> None:
    connection = db()

    try:
        connection.execute(
            """
            INSERT INTO automod_events
            (chat_id, user_id, action, reason, message_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                chat_id,
                user_id,
                action,
                reason,
                message_id,
                now(),
            ),
        )

        connection.commit()

    finally:
        connection.close()


# ============================================================
# TELEGRAM PERMISSIONS
# ============================================================

async def bot_is_admin(bot: Bot, chat_id: int) -> bool:
    try:
        me = await bot.get_me()

        member = await bot.get_chat_member(
            chat_id,
            me.id,
        )

        return member.status in {
            ChatMemberStatus.ADMINISTRATOR,
            ChatMemberStatus.CREATOR,
        }

    except Exception:
        return False


async def restrict_user(
    bot: Bot,
    chat_id: int,
    user_id: int,
    minutes: int,
) -> bool:
    until_date = datetime.now(timezone.utc) + timedelta(
        minutes=max(1, minutes)
    )

    permissions = ChatPermissions(
        can_send_messages=False,
        can_send_audios=False,
        can_send_documents=False,
        can_send_photos=False,
        can_send_videos=False,
        can_send_video_notes=False,
        can_send_voice_notes=False,
        can_send_polls=False,
        can_send_other_messages=False,
        can_add_web_page_previews=False,
        can_change_info=False,
        can_invite_users=True,
        can_pin_messages=False,
        can_manage_topics=False,
    )

    try:
        await bot.restrict_chat_member(
            chat_id,
            user_id,
            permissions=permissions,
            until_date=until_date,
        )

        return True

    except TelegramBadRequest as error:
        logger.warning(
            "Could not restrict %s in %s: %s",
            user_id,
            chat_id,
            error,
        )

        return False

    except TelegramForbiddenError:
        logger.warning(
            "Bot lacks permission to restrict users in %s",
            chat_id,
        )

        return False


async def unrestrict_user(
    bot: Bot,
    chat_id: int,
    user_id: int,
) -> bool:
    permissions = ChatPermissions(
        can_send_messages=True,
        can_send_audios=True,
        can_send_documents=True,
        can_send_photos=True,
        can_send_videos=True,
        can_send_video_notes=True,
        can_send_voice_notes=True,
        can_send_polls=True,
        can_send_other_messages=True,
        can_add_web_page_previews=True,
        can_change_info=False,
        can_invite_users=True,
        can_pin_messages=False,
        can_manage_topics=False,
    )

    try:
        await bot.restrict_chat_member(
            chat_id,
            user_id,
            permissions=permissions,
        )

        return True

    except Exception as error:
        logger.warning(
            "Could not unrestrict %s in %s: %s",
            user_id,
            chat_id,
            error,
        )

        return False


# ============================================================
# AUTOMOD HELPERS
# ============================================================

URL_RE = re.compile(
    r"(https?://|www\.|t\.me/|telegram\.me/)",
    re.IGNORECASE,
)

MENTION_RE = re.compile(
    r"@\w+",
)

COMMAND_RE = re.compile(
    r"^/",
)


def contains_blocked_word(text: str) -> Optional[str]:
    if not BLOCKED_WORDS:
        return None

    lowered = text.lower()

    for word in BLOCKED_WORDS:
        if not word:
            continue

        pattern = rf"(?<!\w){re.escape(word)}(?!\w)"

        if re.search(pattern, lowered):
            return word

    return None


def looks_like_caps_spam(text: str) -> bool:
    letters = [character for character in text if character.isalpha()]

    if len(letters) < 12:
        return False

    uppercase = sum(
        1 for character in letters if character.isupper()
    )

    ratio = uppercase / len(letters)

    return ratio >= 0.85


def too_many_mentions(message: Message) -> bool:
    text = message_text(message)

    return len(MENTION_RE.findall(text)) > AUTOMOD_MAX_MENTIONS


def contains_link(message: Message) -> bool:
    text = message_text(message)

    if URL_RE.search(text):
        return True

    if message.entities:
        for entity in message.entities:
            if entity.type in {
                "url",
                "text_link",
            }:
                return True

    return False


def is_command_message(message: Message) -> bool:
    text = message_text(message)
    return bool(COMMAND_RE.match(text))


def automod_reason(message: Message) -> Optional[str]:
    text = message_text(message)

    if not text:
        return None

    if len(text) > AUTOMOD_MAX_MESSAGE_LENGTH:
        return "message too long"

    blocked = contains_blocked_word(text)

    if blocked:
        return "blocked word"

    if AUTOMOD_DELETE_LINKS and contains_link(message):
        return "unauthorized link"

    if AUTOMOD_BLOCK_CAPS and looks_like_caps_spam(text):
        return "excessive caps"

    if too_many_mentions(message):
        return "mention spam"

    return None


async def add_automod_warning(
    bot: Bot,
    message: Message,
    reason: str,
) -> int:
    user_id = message.from_user.id

    connection = db()

    try:
        connection.execute(
            """
            INSERT OR IGNORE INTO users
            (
                user_id,
                username,
                first_name,
                joined_at,
                warnings,
                muted,
                banned,
                automod_warnings,
                last_seen
            )
            VALUES (?, ?, ?, ?, 0, 0, 0, 0, ?)
            """,
            (
                user_id,
                message.from_user.username or "",
                message.from_user.first_name or "",
                now(),
                now(),
            ),
        )

        connection.execute(
            """
            UPDATE users
            SET automod_warnings=automod_warnings+1
            WHERE user_id=?
            """,
            (user_id,),
        )

        connection.commit()

        row = connection.execute(
            """
            SELECT automod_warnings
            FROM users
            WHERE user_id=?
            """,
            (user_id,),
        ).fetchone()

        warning_count = row["automod_warnings"]

    finally:
        connection.close()

    record_automod_event(
        message.chat.id,
        user_id,
        "warning",
        reason,
        message.message_id,
    )

    if warning_count >= AUTOMOD_MAX_WARNINGS_BEFORE_MUTE:
        success = await restrict_user(
            bot,
            message.chat.id,
            user_id,
            AUTOMOD_MUTE_MINUTES,
        )

        if success:
            record_automod_event(
                message.chat.id,
                user_id,
                "temporary_mute",
                f"{reason}; warning threshold reached",
                message.message_id,
            )

    return warning_count


async def run_automod(message: Message) -> bool:
    if not AUTOMOD_ENABLED:
        return False

    if message.chat.type not in {
        ChatType.GROUP,
        ChatType.SUPERGROUP,
    }:
        return False

    if not message.from_user:
        return False

    if message.from_user.is_bot:
        return False

    if is_staff(message.from_user.id):
        return False

    if is_command_message(message):
        return False

    # Don't moderate admins/owners.
    try:
        member = await message.bot.get_chat_member(
            message.chat.id,
            message.from_user.id,
        )

        if member.status in {
            ChatMemberStatus.ADMINISTRATOR,
            ChatMemberStatus.CREATOR,
        }:
            return False

    except Exception:
        pass

    key = (
        message.chat.id,
        message.from_user.id,
    )

    current = time.monotonic()

    # --------------------------------------------------------
    # Flood protection
    # --------------------------------------------------------

    timestamps = message_times[key]

    while timestamps and current - timestamps[0] > AUTOMOD_MESSAGE_WINDOW:
        timestamps.popleft()

    timestamps.append(current)

    if len(timestamps) >= AUTOMOD_MAX_MESSAGES:
        cooldown_key = key

        if current >= automod_cooldowns.get(cooldown_key, 0):
            automod_cooldowns[cooldown_key] = current + 15

            try:
                await message.delete()
            except Exception:
                pass

            warning_count = await add_automod_warning(
                message.bot,
                message,
                "message flood",
            )

            if warning_count < AUTOMOD_MAX_WARNINGS_BEFORE_MUTE:
                try:
                    await message.answer(
                        f"⚠️ Please slow down. "
                        f"AutoMod warning {warning_count}/"
                        f"{AUTOMOD_MAX_WARNINGS_BEFORE_MUTE}."
                    )
                except Exception:
                    pass

            return True

    # --------------------------------------------------------
    # Duplicate messages
    # --------------------------------------------------------

    text = normalize_text(message_text(message))

    if text:
        recent = recent_messages[key]

        while recent and current - recent[0][0] > AUTOMOD_DUPLICATE_WINDOW:
            recent.popleft()

        duplicates = sum(
            1
            for _, previous in recent
            if previous == text
        )

        recent.append((current, text))

        if duplicates >= 2:
            try:
                await message.delete()
            except Exception:
                pass

            await add_automod_warning(
                message.bot,
                message,
                "repeated message spam",
            )

            return True

    # --------------------------------------------------------
    # Content checks
    # --------------------------------------------------------

    reason = automod_reason(message)

    if reason:
        try:
            await message.delete()
        except TelegramBadRequest:
            pass
        except TelegramForbiddenError:
            pass
        except Exception as error:
            logger.warning(
                "AutoMod could not delete message: %s",
                error,
            )

        warning_count = await add_automod_warning(
            message.bot,
            message,
            reason,
        )

        try:
            await message.answer(
                f"⚠️ Message removed by AutoMod.\n"
                f"Reason: <b>{esc(reason)}</b>\n"
                f"Warning: <b>{warning_count}/"
                f"{AUTOMOD_MAX_WARNINGS_BEFORE_MUTE}</b>",
                parse_mode=ParseMode.HTML,
            )
        except Exception:
            pass

        return True

    return False


# ============================================================
# USER MUTE CHECK
# ============================================================

async def user_is_locally_muted(message: Message) -> bool:
    if not message.from_user:
        return False

    row = get_user(message.from_user.id)

    if not row:
        return False

    return bool(row["muted"])


# ============================================================
# TICKET DATABASE
# ============================================================

def create_active_ticket(
    user_id: int,
    username: str,
    ticket_type: str,
):
    connection = db()

    try:
        existing = connection.execute(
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
                created_at,
                last_message_at
            )
            VALUES (?, ?, ?, ?, 'open', ?, ?)
            """,
            (
                "PENDING",
                user_id,
                username or "",
                ticket_type,
                now(),
                now(),
            ),
        )

        active_id = cursor.lastrowid
        ticket_id = f"TKT-{active_id:04d}"

        connection.execute(
            """
            UPDATE active_tickets
            SET ticket_id=?
            WHERE id=?
            """,
            (
                ticket_id,
                active_id,
            ),
        )

        connection.commit()

        row = connection.execute(
            """
            SELECT *
            FROM active_tickets
            WHERE id=?
            """,
            (active_id,),
        ).fetchone()

        return row, None

    finally:
        connection.close()


def get_active_ticket(ticket_id: str):
    connection = db()

    try:
        return connection.execute(
            """
            SELECT *
            FROM active_tickets
            WHERE ticket_id=?
            """,
            (ticket_id.upper(),),
        ).fetchone()
    finally:
        connection.close()


def get_user_active_ticket(user_id: int):
    connection = db()

    try:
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
    finally:
        connection.close()


def save_ticket_message(
    ticket_id: str,
    user_id: int,
    direction: str,
    message_id: int,
    text: str,
) -> None:
    connection = db()

    try:
        connection.execute(
            """
            INSERT INTO ticket_messages
            (
                ticket_id,
                user_id,
                direction,
                message_id,
                text,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                ticket_id,
                user_id,
                direction,
                message_id,
                text,
                now(),
            ),
        )

        connection.execute(
            """
            UPDATE active_tickets
            SET last_message_at=?
            WHERE ticket_id=?
            """,
            (
                now(),
                ticket_id,
            ),
        )

        connection.commit()

    finally:
        connection.close()


def close_active_ticket(ticket_id: str) -> bool:
    connection = db()

    try:
        cursor = connection.execute(
            """
            UPDATE active_tickets
            SET
                status='closed',
                closed_at=?
            WHERE ticket_id=?
            AND status='open'
            """,
            (
                now(),
                ticket_id.upper(),
            ),
        )

        connection.execute(
            """
            UPDATE tickets
            SET
                status='closed',
                closed_at=?
            WHERE ticket_id=?
            AND status='open'
            """,
            (
                now(),
                ticket_id.upper(),
            ),
        )

        connection.commit()

        return cursor.rowcount > 0

    finally:
        connection.close()


def ensure_legacy_ticket(
    ticket_id: str,
    ticket_type: str,
    user_id: int,
    username: str,
    text: str,
) -> None:
    connection = db()

    try:
        connection.execute(
            """
            INSERT OR IGNORE INTO tickets
            (
                ticket_id,
                type,
                user_id,
                username,
                text,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, 'open', ?)
            """,
            (
                ticket_id,
                ticket_type,
                user_id,
                username,
                text,
                now(),
            ),
        )

        connection.commit()

    finally:
        connection.close()


# ============================================================
# TICKET KEYBOARD
# ============================================================

def ticket_panel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📥 Request",
                    callback_data="ticket_request",
                ),
                InlineKeyboardButton(
                    text="🚨 Report",
                    callback_data="ticket_report",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⚖️ Appeal",
                    callback_data="ticket_appeal",
                ),
                InlineKeyboardButton(
                    text="🛠️ Support",
                    callback_data="ticket_support",
                ),
            ],
        ]
    )


def main_menu() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    buttons = [
        ("📜 Rules", "rules"),
        ("🎯 Motive", "motive"),
        ("⚖️ TOS", "tos"),
        ("❓ Q&A", "qna"),
        ("🎫 Tickets", "ticket_panel"),
        ("📥 Request", "ticket_request"),
        ("🚨 Report", "ticket_report"),
        ("⚖️ Appeal", "ticket_appeal"),
        ("🏆 Praise", "praise"),
    ]

    for text, callback in buttons:
        builder.button(
            text=text,
            callback_data=callback,
        )

    builder.adjust(2)

    return builder.as_markup()


# ============================================================
# BOT STARTUP
# ============================================================

@dp.message(CommandStart())
async def start(
    message: Message,
    command: CommandObject,
):
    register_user_from_message(message)

    args = (command.args or "").strip()

    # --------------------------------------------------------
    # Deep-link ticket start
    # --------------------------------------------------------

    if args.lower().startswith("ticket_"):
        ticket_type = args[7:].lower()

        valid_types = {
            "request",
            "report",
            "appeal",
            "support",
        }

        if ticket_type in valid_types:
            await begin_private_ticket(
                message,
                ticket_type,
                force_new=False,
            )

            return

    if args.upper().startswith("TKT-"):
        existing = get_active_ticket(args.upper())

        if existing and existing["user_id"] == message.from_user.id:
            await message.answer(
                f"""
<b>╳ X17 TICKET RECONNECTED</b>

Ticket:
<code>{esc(existing["ticket_id"])}</code>

Type:
<b>{esc(existing["ticket_type"].title())}</b>

Your ticket is still open.

Send your next message here and it
will be delivered to X17 staff.
""",
                parse_mode=ParseMode.HTML,
            )

            return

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
    register_user_from_message(message)

    text = """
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
/reply
/ticketpanel

<b>Staff Moderation</b>

/stats
/cases
/case
/closecase
/warn
/unwarn
/mute
/unmute
/ban
/unban
/purge
/lookup
/history

<b>AutoMod</b>

/automod

<b>Announcements</b>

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
"""
    await send_long_message(
        message.bot,
        message.chat.id,
        text,
        ParseMode.HTML,
    )


# ============================================================
# COMMUNITY COMMANDS
# ============================================================

@dp.message(Command("motive"))
async def motive(message: Message):
    register_user_from_message(message)

    await send_long_message(
        message.bot,
        message.chat.id,
        MOTIVE,
        ParseMode.HTML,
    )


@dp.message(Command("rules"))
async def rules(message: Message):
    register_user_from_message(message)

    await send_long_message(
        message.bot,
        message.chat.id,
        RULES,
        ParseMode.HTML,
    )


@dp.message(Command("tos"))
async def tos(message: Message):
    register_user_from_message(message)

    await send_long_message(
        message.bot,
        message.chat.id,
        TOS,
        ParseMode.HTML,
    )


@dp.message(Command("qna"))
async def qna(message: Message):
    register_user_from_message(message)

    await send_long_message(
        message.bot,
        message.chat.id,
        QNA,
        ParseMode.HTML,
    )


# ============================================================
# PRIVATE TICKET CREATION
# ============================================================

TICKET_TYPES = {
    "request": (
        "📥 REQUEST TICKET",
        "Tell staff what you need help with.",
    ),
    "report": (
        "🚨 REPORT TICKET",
        (
            "Describe what happened factually.\n\n"
            "Do not investigate, expose, threaten, "
            "or retaliate against anyone."
        ),
    ),
    "appeal": (
        "⚖️ APPEAL TICKET",
        (
            "Explain the moderation decision and "
            "why you believe it should be reconsidered."
        ),
    ),
    "support": (
        "🛠️ SUPPORT TICKET",
        (
            "Describe the technical or community issue "
            "you need assistance with."
        ),
    ),
}


async def begin_private_ticket(
    message: Message,
    ticket_type: str,
    force_new: bool = False,
):
    if message.chat.type != ChatType.PRIVATE:
        return await message.answer(
            "Please use the private ticket button or open "
            "the bot in a direct message."
        )

    if ticket_type not in TICKET_TYPES:
        return await message.answer("Invalid ticket type.")

    existing = get_user_active_ticket(
        message.from_user.id
    )

    if existing and not force_new:
        return await message.answer(
            f"""
<b>╳ YOU ALREADY HAVE AN OPEN TICKET</b>

Ticket:
<code>{esc(existing["ticket_id"])}</code>

Type:
<b>{esc(existing["ticket_type"].title())}</b>

Send your message here to continue
your existing ticket.
""",
            parse_mode=ParseMode.HTML,
        )

    row, existing = create_active_ticket(
        message.from_user.id,
        message.from_user.username or "",
        ticket_type,
    )

    if existing:
        return await message.answer(
            f"""
You already have an open ticket:

<code>{esc(existing["ticket_id"])}</code>
""",
            parse_mode=ParseMode.HTML,
        )

    ticket_id = row["ticket_id"]

    ensure_legacy_ticket(
        ticket_id,
        ticket_type,
        message.from_user.id,
        message.from_user.username or "",
        "",
    )

    title, description = TICKET_TYPES[ticket_type]

    await message.answer(
        f"""
<b>╳ X17 SUPPORT TICKET</b>

Ticket:
<code>{esc(ticket_id)}</code>

Type:
<b>{esc(ticket_type.title())}</b>

═══════════════════════════════════════

<b>{esc(title)}</b>

{description}

═══════════════════════════════════════

Send your information as your next
message in this private chat.

Your messages will be delivered to
authorized X17 staff.

<b>DO NOT SEND:</b>

• Passwords
• Authentication codes
• Financial information
• Home addresses
• Private credentials
• Unnecessary sensitive information

═══════════════════════════════════════

<b>Ticket status: OPEN</b>
""",
        parse_mode=ParseMode.HTML,
    )

    await notify_staff(
        message.bot,
        f"""
🎫 <b>NEW X17 TICKET</b>

Ticket:
<code>{esc(ticket_id)}</code>

Type:
<b>{esc(ticket_type.title())}</b>

User ID:
<code>{message.from_user.id}</code>

Username:
@{esc(message.from_user.username or "none")}
""",
    )

    await send_log(
        message.bot,
        f"""
🎫 <b>TICKET CREATED</b>

Ticket:
<code>{esc(ticket_id)}</code>

Type:
<b>{esc(ticket_type.title())}</b>

User:
<code>{message.from_user.id}</code>
""",
    )


# ============================================================
# COMMAND TICKETS
# ============================================================

@dp.message(Command("request"))
async def request_command(message: Message):
    register_user_from_message(message)

    if message.chat.type != ChatType.PRIVATE:
        return await message.answer(
            "For privacy, please DM me and use /request there."
        )

    await begin_private_ticket(
        message,
        "request",
    )


@dp.message(Command("report"))
async def report_command(message: Message):
    register_user_from_message(message)

    if message.chat.type != ChatType.PRIVATE:
        return await message.answer(
            "For privacy, please DM me and use /report there."
        )

    await begin_private_ticket(
        message,
        "report",
    )


@dp.message(Command("appeal"))
async def appeal_command(message: Message):
    register_user_from_message(message)

    if message.chat.type != ChatType.PRIVATE:
        return await message.answer(
            "For privacy, please DM me and use /appeal there."
        )

    await begin_private_ticket(
        message,
        "appeal",
    )


@dp.message(Command("praise"))
async def praise_command(message: Message):
    register_user_from_message(message)

    if message.chat.type != ChatType.PRIVATE:
        return await message.answer(
            "Please DM me to submit praise."
        )

    await begin_private_ticket(
        message,
        "support",
    )


# ============================================================
# TICKET MESSAGE HANDLER
# ============================================================

@dp.message(
    F.chat.type == ChatType.PRIVATE,
    F.text,
)
async def private_ticket_messages(message: Message):
    register_user_from_message(message)

    if is_staff(message.from_user.id):
        return

    if is_command_message(message):
        return

    ticket_row = get_user_active_ticket(
        message.from_user.id
    )

    if not ticket_row:
        return await message.answer(
            """
<b>╳ X17 HIDEOUT</b>

You do not currently have an open ticket.

Use /request, /report, /appeal, or /help
to get started.
""",
            parse_mode=ParseMode.HTML,
        )

    ticket_id = ticket_row["ticket_id"]

    text = message_text(message)

    if not text:
        return await message.answer(
            "Please send your ticket information as text."
        )

    save_ticket_message(
        ticket_id,
        message.from_user.id,
        "user",
        message.message_id,
        text,
    )

    connection = db()

    try:
        connection.execute(
            """
            UPDATE tickets
            SET text=?
            WHERE ticket_id=?
            """,
            (
                text,
                ticket_id,
            ),
        )

        connection.commit()

    finally:
        connection.close()

    await notify_staff(
        message.bot,
        f"""
📨 <b>TICKET MESSAGE</b>

Ticket:
<code>{esc(ticket_id)}</code>

Type:
<b>{esc(ticket_row["ticket_type"].title())}</b>

User:
<code>{message.from_user.id}</code>

Username:
@{esc(message.from_user.username or "none")}

Message:

{esc(text)}

Use:
<code>/reply {esc(ticket_id)} YOUR MESSAGE</code>
to respond.
""",
    )

    await message.answer(
        f"""
<b>MESSAGE RECEIVED</b>

Your message has been added to
<code>{esc(ticket_id)}</code> and sent
to X17 staff.

You can send additional information
here while the ticket remains open.
""",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# CALLBACKS
# ============================================================

@dp.callback_query()
async def buttons(call: CallbackQuery):
    data = call.data or ""

    if not call.from_user:
        return await call.answer()

    # --------------------------------------------------------
    # Standard information
    # --------------------------------------------------------

    if data == "rules":
        await send_long_message(
            call.bot,
            call.from_user.id,
            RULES,
            ParseMode.HTML,
        )
        return await call.answer()

    if data == "motive":
        await send_long_message(
            call.bot,
            call.from_user.id,
            MOTIVE,
            ParseMode.HTML,
        )
        return await call.answer()

    if data == "tos":
        await send_long_message(
            call.bot,
            call.from_user.id,
            TOS,
            ParseMode.HTML,
        )
        return await call.answer()

    if data == "qna":
        await send_long_message(
            call.bot,
            call.from_user.id,
            QNA,
            ParseMode.HTML,
        )
        return await call.answer()

    # --------------------------------------------------------
    # Ticket panel
    # --------------------------------------------------------

    if data == "ticket_panel":
        await call.message.answer(
            TICKET_PANEL_TEXT,
            parse_mode=ParseMode.HTML,
            reply_markup=ticket_panel_keyboard(),
        )

        return await call.answer()

    # --------------------------------------------------------
    # Ticket buttons
    # --------------------------------------------------------

    if data.startswith("ticket_"):
        ticket_type = data.removeprefix("ticket_")

        if ticket_type not in TICKET_TYPES:
            return await call.answer()

        current = time.monotonic()

        previous = ticket_button_locks.get(
            call.from_user.id,
            0,
        )

        if current - previous < 2:
            return await call.answer(
                "Please wait a moment.",
                show_alert=True,
            )

        ticket_button_locks[
            call.from_user.id
        ] = current

        existing = get_user_active_ticket(
            call.from_user.id
        )

        if existing:
            return await call.answer(
                f"You already have {existing['ticket_id']}.",
                show_alert=True,
            )

        # Telegram bots generally cannot start a DM with a user
        # who has never opened the bot. We therefore provide a
        # deep-link fallback.
        bot_info = await call.bot.get_me()

        username = bot_info.username

        if not username:
            return await call.answer(
                "The bot username could not be determined.",
                show_alert=True,
            )

        deep_link = (
            f"https://t.me/{username}"
            f"?start=ticket_{ticket_type}"
        )

        try:
            # If the user already started the bot, this succeeds.
            row, existing = create_active_ticket(
                call.from_user.id,
                call.from_user.username or "",
                ticket_type,
            )

            if existing:
                return await call.answer(
                    f"You already have {existing['ticket_id']}.",
                    show_alert=True,
                )

            ticket_id = row["ticket_id"]

            ensure_legacy_ticket(
                ticket_id,
                ticket_type,
                call.from_user.id,
                call.from_user.username or "",
                "",
            )

            title, description = TICKET_TYPES[ticket_type]

            await call.bot.send_message(
                call.from_user.id,
                f"""
<b>╳ X17 SUPPORT TICKET</b>

Ticket:
<code>{esc(ticket_id)}</code>

Type:
<b>{esc(ticket_type.title())}</b>

═══════════════════════════════════════

<b>{esc(title)}</b>

{description}

═══════════════════════════════════════

Send your information in this private
chat.

<b>DO NOT SEND:</b>

• Passwords
• Authentication codes
• Financial information
• Home addresses
• Private credentials
• Unnecessary sensitive information

Your messages will be delivered to
authorized X17 staff.
""",
                parse_mode=ParseMode.HTML,
            )

            await notify_staff(
                call.bot,
                f"""
🎫 <b>NEW X17 TICKET</b>

Ticket:
<code>{esc(ticket_id)}</code>

Type:
<b>{esc(ticket_type.title())}</b>

User:
<code>{call.from_user.id}</code>

Username:
@{esc(call.from_user.username or "none")}
""",
            )

            await call.answer(
                f"Ticket {ticket_id} opened in your DM.",
                show_alert=True,
            )

            return

        except TelegramForbiddenError:
            # Ticket was not created because the user hasn't
            # opened the bot yet. Let them use the deep link.
            await call.answer(
                "Open the bot privately to start your ticket.",
                show_alert=True,
            )

            try:
                await call.message.answer(
                    f"""
<b>╳ OPEN YOUR PRIVATE TICKET</b>

Telegram requires you to open the bot
privately before it can send you a ticket.

Tap this button:

<a href="{esc(deep_link)}">Open X17 Ticket</a>

Then press <b>Start</b>.
""",
                    parse_mode=ParseMode.HTML,
                )
            except Exception:
                pass

            return

        except Exception as error:
            logger.exception(
                "Ticket callback failed: %s",
                error,
            )

            return await call.answer(
                "Unable to create the ticket right now.",
                show_alert=True,
            )

    await call.answer()


# ============================================================
# STAFF TICKETS
# ============================================================

@dp.message(Command("tickets"))
async def tickets_command(message: Message):
    if not is_staff(message.from_user.id):
        return await message.answer("Staff only.")

    connection = db()

    try:
        rows = connection.execute(
            """
            SELECT *
            FROM active_tickets
            ORDER BY id DESC
            LIMIT 30
            """
        ).fetchall()

    finally:
        connection.close()

    if not rows:
        return await message.answer("No tickets found.")

    lines = [
        "<b>╳ X17 TICKETS</b>",
        "",
    ]

    for row in rows:
        lines.append(
            f"<code>{esc(row['ticket_id'])}</code> • "
            f"<b>{esc(row['ticket_type'])}</b> • "
            f"{esc(row['status'])} • "
            f"<code>{row['user_id']}</code>"
        )

    await send_long_message(
        message.bot,
        message.chat.id,
        "\n".join(lines),
        ParseMode.HTML,
    )


@dp.message(Command("ticket"))
async def ticket_info(
    message: Message,
    command: CommandObject,
):
    if not is_staff(message.from_user.id):
        return await message.answer("Staff only.")

    ticket_id = (command.args or "").strip().upper()

    if not ticket_id:
        return await message.answer(
            "Usage: <code>/ticket TKT-0001</code>",
            parse_mode=ParseMode.HTML,
        )

    row = get_active_ticket(ticket_id)

    if not row:
        return await message.answer(
            "Ticket not found."
        )

    connection = db()

    try:
        message_count = connection.execute(
            """
            SELECT COUNT(*)
            FROM ticket_messages
            WHERE ticket_id=?
            """,
            (ticket_id,),
        ).fetchone()[0]

    finally:
        connection.close()

    await message.answer(
        f"""
<b>╳ TICKET INFORMATION</b>

Ticket:
<code>{esc(row["ticket_id"])}</code>

Type:
<b>{esc(row["ticket_type"].title())}</b>

User:
<code>{row["user_id"]}</code>

Username:
@{esc(row["username"] or "none")}

Status:
<b>{esc(row["status"])}</b>

Created:
<code>{esc(row["created_at"])}</code>

Last message:
<code>{esc(row["last_message_at"] or "none")}</code>

Messages:
<b>{message_count}</b>

Assigned:
<code>{row["assigned_to"] or "unassigned"}</code>

Closed:
<code>{esc(row["closed_at"] or "N/A")}</code>
""",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# STAFF REPLY
# ============================================================

@dp.message(Command("reply"))
async def reply_ticket(
    message: Message,
    command: CommandObject,
):
    if not is_staff(message.from_user.id):
        return await message.answer("Staff only.")

    args = (command.args or "").strip()

    parts = args.split(maxsplit=1)

    if len(parts) < 2:
        return await message.answer(
            "Usage: <code>/reply TKT-0001 Your message</code>",
            parse_mode=ParseMode.HTML,
        )

    ticket_id = parts[0].upper()
    reply_text = parts[1].strip()

    if not reply_text:
        return await message.answer("Reply cannot be empty.")

    row = get_active_ticket(ticket_id)

    if not row:
        return await message.answer(
            "Ticket not found."
        )

    if row["status"] != "open":
        return await message.answer(
            "That ticket is closed."
        )

    try:
        await message.bot.send_message(
            row["user_id"],
            f"""
<b>╳ X17 STAFF RESPONSE</b>

Ticket:
<code>{esc(ticket_id)}</code>

Staff:

{esc(reply_text)}

You can reply to this message by
sending your next message in this chat.
""",
            parse_mode=ParseMode.HTML,
        )

    except TelegramForbiddenError:
        return await message.answer(
            "Telegram prevented the bot from messaging this user."
        )

    except Exception as error:
        logger.exception(
            "Ticket reply failed: %s",
            error,
        )

        return await message.answer(
            "Failed to send the reply."
        )

    save_ticket_message(
        ticket_id,
        message.from_user.id,
        "staff",
        message.message_id,
        reply_text,
    )

    await message.answer(
        f"✅ Reply sent to <code>{esc(ticket_id)}</code>.",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# CLOSE TICKET
# ============================================================

@dp.message(Command("close_ticket"))
async def close_ticket(
    message: Message,
    command: CommandObject,
):
    if not is_staff(message.from_user.id):
        return await message.answer("Staff only.")

    ticket_id = (command.args or "").strip().upper()

    if not ticket_id:
        return await message.answer(
            "Usage: <code>/close_ticket TKT-0001</code>",
            parse_mode=ParseMode.HTML,
        )

    row = get_active_ticket(ticket_id)

    if not row:
        return await message.answer("Ticket not found.")

    if row["status"] == "closed":
        return await message.answer(
            "That ticket is already closed."
        )

    success = close_active_ticket(ticket_id)

    if not success:
        return await message.answer(
            "Unable to close that ticket."
        )

    try:
        await message.bot.send_message(
            row["user_id"],
            f"""
<b>╳ X17 TICKET CLOSED</b>

Ticket:
<code>{esc(ticket_id)}</code>

Your ticket has been closed by staff.

If you still need assistance, you may
open another ticket.
""",
            parse_mode=ParseMode.HTML,
        )
    except Exception:
        pass

    record_action(
        message.from_user.id,
        row["user_id"],
        "close_ticket",
        ticket_id,
    )

    await send_log(
        message.bot,
        f"""
🔒 <b>TICKET CLOSED</b>

Ticket:
<code>{esc(ticket_id)}</code>

Closed by:
<code>{message.from_user.id}</code>
""",
    )

    await message.answer(
        f"✅ Ticket <code>{esc(ticket_id)}</code> closed.",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# CASES
# ============================================================

@dp.message(Command("cases"))
async def cases_command(message: Message):
    if not is_staff(message.from_user.id):
        return await message.answer("Staff only.")

    connection = db()

    try:
        rows = connection.execute(
            """
            SELECT case_id, category, status, user_id,
                   created_at, assigned_to
            FROM cases
            ORDER BY id DESC
            LIMIT 30
            """
        ).fetchall()

    finally:
        connection.close()

    if not rows:
        return await message.answer("No cases found.")

    lines = [
        "<b>╳ X17 CASES</b>",
        "",
    ]

    for row in rows:
        lines.append(
            f"<code>{esc(row['case_id'])}</code> • "
            f"{esc(row['category'])} • "
            f"<b>{esc(row['status'])}</b> • "
            f"<code>{row['user_id']}</code>"
        )

    await send_long_message(
        message.bot,
        message.chat.id,
        "\n".join(lines),
        ParseMode.HTML,
    )


@dp.message(Command("case"))
async def case_command(
    message: Message,
    command: CommandObject,
):
    if not is_staff(message.from_user.id):
        return await message.answer("Staff only.")

    args = (command.args or "").strip()

    if not args:
        return await message.answer(
            "Usage: <code>/case CASE-0001</code>",
            parse_mode=ParseMode.HTML,
        )

    connection = db()

    try:
        row = connection.execute(
            """
            SELECT *
            FROM cases
            WHERE case_id=?
            """,
            (args.upper(),),
        ).fetchone()

    finally:
        connection.close()

    if not row:
        return await message.answer("Case not found.")

    await message.answer(
        f"""
<b>╳ CASE INFORMATION</b>

Case:
<code>{esc(row["case_id"])}</code>

User:
<code>{row["user_id"]}</code>

Category:
<b>{esc(row["category"])}</b>

Status:
<b>{esc(row["status"])}</b>

Assigned:
<code>{row["assigned_to"] or "unassigned"}</code>

Created:
<code>{esc(row["created_at"])}</code>

Closed:
<code>{esc(row["closed_at"] or "N/A")}</code>

Summary:

{esc(row["summary"])}
""",
        parse_mode=ParseMode.HTML,
    )


@dp.message(Command("closecase"))
async def close_case(
    message: Message,
    command: CommandObject,
):
    if not is_staff(message.from_user.id):
        return await message.answer("Staff only.")

    case_id = (command.args or "").strip().upper()

    if not case_id:
        return await message.answer(
            "Usage: <code>/closecase CASE-0001</code>",
            parse_mode=ParseMode.HTML,
        )

    connection = db()

    try:
        cursor = connection.execute(
            """
            UPDATE cases
            SET status='closed', closed_at=?
            WHERE case_id=?
            AND status='open'
            """,
            (
                now(),
                case_id,
            ),
        )

        connection.commit()

    finally:
        connection.close()

    if cursor.rowcount == 0:
        return await message.answer(
            "Case not found or already closed."
        )

    await message.answer(
        f"✅ Case <code>{esc(case_id)}</code> closed.",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# STAFF WARN
# ============================================================

@dp.message(Command("warn"))
async def warn_command(
    message: Message,
    command: CommandObject,
):
    if not is_staff(message.from_user.id):
        return await message.answer("Staff only.")

    args = (command.args or "").strip()
    parts = args.split(maxsplit=1)

    if not parts or not parts[0].isdigit():
        return await message.answer(
            "Usage: <code>/warn USER_ID [reason]</code>",
            parse_mode=ParseMode.HTML,
        )

    target = int(parts[0])
    reason = (
        parts[1]
        if len(parts) > 1
        else "No reason provided"
    )

    connection = db()

    try:
        connection.execute(
            """
            INSERT OR IGNORE INTO users
            (
                user_id,
                username,
                first_name,
                joined_at,
                warnings,
                muted,
                banned,
                automod_warnings,
                last_seen
            )
            VALUES (?, '', '', ?, 0, 0, 0, 0, ?)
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
            VALUES (?, ?, 'warn', ?, ?)
            """,
            (
                message.from_user.id,
                target,
                reason,
                now(),
            ),
        )

        row = connection.execute(
            """
            SELECT warnings
            FROM users
            WHERE user_id=?
            """,
            (target,),
        ).fetchone()

        connection.commit()

    finally:
        connection.close()

    warning_count = row["warnings"]

    await message.answer(
        f"""
⚠️ <b>WARNING RECORDED</b>

User:
<code>{target}</code>

Warnings:
<b>{warning_count}</b>

Reason:
{esc(reason)}
""",
        parse_mode=ParseMode.HTML,
    )

    try:
        await message.bot.send_message(
            target,
            f"""
⚠️ <b>X17 COMMUNITY WARNING</b>

You received a warning.

Reason:
{esc(reason)}

Current warning count:
<b>{warning_count}</b>
""",
            parse_mode=ParseMode.HTML,
        )
    except Exception:
        pass


# ============================================================
# STAFF UNWARN
# ============================================================

@dp.message(Command("unwarn"))
async def unwarn_command(
    message: Message,
    command: CommandObject,
):
    if not is_staff(message.from_user.id):
        return await message.answer("Staff only.")

    args = (command.args or "").strip()

    if not args.isdigit():
        return await message.answer(
            "Usage: <code>/unwarn USER_ID</code>",
            parse_mode=ParseMode.HTML,
        )

    target = int(args)

    connection = db()

    try:
        connection.execute(
            """
            UPDATE users
            SET warnings=MAX(warnings-1, 0)
            WHERE user_id=?
            """,
            (target,),
        )

        connection.commit()

    finally:
        connection.close()

    record_action(
        message.from_user.id,
        target,
        "unwarn",
        "Warning removed",
    )

    await message.answer(
        f"✅ Warning count reduced for <code>{target}</code>.",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# STAFF MUTE
# ============================================================

@dp.message(Command("mute"))
async def mute_command(
    message: Message,
    command: CommandObject,
):
    if not is_staff(message.from_user.id):
        return await message.answer("Staff only.")

    args = (command.args or "").strip()
    parts = args.split(maxsplit=2)

    if not parts or not parts[0].lstrip("-").isdigit():
        return await message.answer(
            "Usage: <code>/mute USER_ID [minutes] [reason]</code>",
            parse_mode=ParseMode.HTML,
        )

    target = int(parts[0])

    minutes = 10

    if len(parts) >= 2 and parts[1].isdigit():
        minutes = max(1, min(int(parts[1]), 10080))
        reason = (
            parts[2]
            if len(parts) >= 3
            else "No reason provided"
        )
    else:
        reason = (
            " ".join(parts[1:])
            if len(parts) >= 2
            else "No reason provided"
        )

    connection = db()

    try:
        connection.execute(
            """
            INSERT OR IGNORE INTO users
            (
                user_id,
                username,
                first_name,
                joined_at,
                warnings,
                muted,
                banned,
                automod_warnings,
                last_seen
            )
            VALUES (?, '', '', ?, 0, 1, 0, 0, ?)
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

    finally:
        connection.close()

    actual = False

    if message.chat.type in {
        ChatType.GROUP,
        ChatType.SUPERGROUP,
    }:
        actual = await restrict_user(
            message.bot,
            message.chat.id,
            target,
            minutes,
        )

    record_action(
        message.from_user.id,
        target,
        "mute",
        reason,
    )

    await send_log(
        message.bot,
        f"""
🔇 <b>MUTE</b>

Target:
<code>{target}</code>

Actor:
<code>{message.from_user.id}</code>

Duration:
<b>{minutes} minutes</b>

Telegram restriction:
<b>{"Yes" if actual else "No / not in group"}</b>

Reason:
{esc(reason)}
""",
    )

    await message.answer(
        f"""
🔇 <b>MUTE RECORDED</b>

User:
<code>{target}</code>

Duration:
<b>{minutes} minutes</b>

Telegram restriction:
<b>{"Applied" if actual else "Database flag only"}</b>
""",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# STAFF UNMUTE
# ============================================================

@dp.message(Command("unmute"))
async def unmute_command(
    message: Message,
    command: CommandObject,
):
    if not is_staff(message.from_user.id):
        return await message.answer("Staff only.")

    args = (command.args or "").strip()

    if not args.lstrip("-").isdigit():
        return await message.answer(
            "Usage: <code>/unmute USER_ID</code>",
            parse_mode=ParseMode.HTML,
        )

    target = int(args)

    connection = db()

    try:
        connection.execute(
            """
            UPDATE users
            SET muted=0
            WHERE user_id=?
            """,
            (target,),
        )

        connection.commit()

    finally:
        connection.close()

    actual = False

    if message.chat.type in {
        ChatType.GROUP,
        ChatType.SUPERGROUP,
    }:
        actual = await unrestrict_user(
            message.bot,
            message.chat.id,
            target,
        )

    record_action(
        message.from_user.id,
        target,
        "unmute",
        "Manual unmute",
    )

    await message.answer(
        f"""
🔊 <b>UNMUTE</b>

User:
<code>{target}</code>

Telegram restriction removed:
<b>{"Yes" if actual else "Not applied in this chat"}</b>
""",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# STAFF BAN
# ============================================================

@dp.message(Command("ban"))
async def ban_command(
    message: Message,
    command: CommandObject,
):
    if not is_staff(message.from_user.id):
        return await message.answer("Staff only.")

    args = (command.args or "").strip()
    parts = args.split(maxsplit=1)

    if not parts or not parts[0].lstrip("-").isdigit():
        return await message.answer(
            "Usage: <code>/ban USER_ID [reason]</code>",
            parse_mode=ParseMode.HTML,
        )

    target = int(parts[0])
    reason = (
        parts[1]
        if len(parts) > 1
        else "No reason provided"
    )

    if target in ALL_STAFF_IDS:
        return await message.answer(
            "You cannot ban a configured staff member."
        )

    success = False

    if message.chat.type in {
        ChatType.GROUP,
        ChatType.SUPERGROUP,
    }:
        try:
            await message.bot.ban_chat_member(
                message.chat.id,
                target,
            )

            success = True

        except Exception as error:
            logger.warning(
                "Ban failed: %s",
                error,
            )

    connection = db()

    try:
        connection.execute(
            """
            INSERT OR IGNORE INTO users
            (
                user_id,
                username,
                first_name,
                joined_at,
                warnings,
                muted,
                banned,
                automod_warnings,
                last_seen
            )
            VALUES (?, '', '', ?, 0, 0, 1, 0, ?)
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
            SET banned=1
            WHERE user_id=?
            """,
            (target,),
        )

        connection.commit()

    finally:
        connection.close()

    record_action(
        message.from_user.id,
        target,
        "ban",
        reason,
    )

    await message.answer(
        f"""
🔨 <b>BAN RECORDED</b>

User:
<code>{target}</code>

Telegram ban:
<b>{"Applied" if success else "Not applied"}</b>

Reason:
{esc(reason)}
""",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# STAFF UNBAN
# ============================================================

@dp.message(Command("unban"))
async def unban_command(
    message: Message,
    command: CommandObject,
):
    if not is_staff(message.from_user.id):
        return await message.answer("Staff only.")

    args = (command.args or "").strip()

    if not args.lstrip("-").isdigit():
        return await message.answer(
            "Usage: <code>/unban USER_ID</code>",
            parse_mode=ParseMode.HTML,
        )

    target = int(args)

    success = False

    if message.chat.type in {
        ChatType.GROUP,
        ChatType.SUPERGROUP,
    }:
        try:
            await message.bot.unban_chat_member(
                message.chat.id,
                target,
                only_if_banned=True,
            )

            success = True

        except Exception as error:
            logger.warning(
                "Unban failed: %s",
                error,
            )

    connection = db()

    try:
        connection.execute(
            """
            UPDATE users
            SET banned=0
            WHERE user_id=?
            """,
            (target,),
        )

        connection.commit()

    finally:
        connection.close()

    record_action(
        message.from_user.id,
        target,
        "unban",
        "Manual unban",
    )

    await message.answer(
        f"""
🔨 <b>UNBAN</b>

User:
<code>{target}</code>

Telegram unban:
<b>{"Applied" if success else "Not applied"}</b>
""",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# PURGE
# ============================================================

@dp.message(Command("purge"))
async def purge_command(
    message: Message,
    command: CommandObject,
):
    if not is_staff(message.from_user.id):
        return await message.answer("Staff only.")

    args = (command.args or "").strip()

    if not args.isdigit():
        return await message.answer(
            "Usage: <code>/purge NUMBER</code>",
            parse_mode=ParseMode.HTML,
        )

    amount = max(1, min(int(args), 100))

    if message.chat.type not in {
        ChatType.GROUP,
        ChatType.SUPERGROUP,
    }:
        return await message.answer(
            "Purge can only be used in a group."
        )

    deleted = 0

    for offset in range(1, amount + 1):
        message_id = message.message_id - offset

        if message_id <= 0:
            break

        try:
            await message.bot.delete_message(
                message.chat.id,
                message_id,
            )

            deleted += 1

        except Exception:
            pass

    try:
        await message.bot.delete_message(
            message.chat.id,
            message.message_id,
        )
    except Exception:
        pass

    # No response here because the purge command itself is
    # normally deleted with the rest of the messages.


# ============================================================
# USER LOOKUP
# ============================================================

@dp.message(Command("lookup"))
async def lookup_command(
    message: Message,
    command: CommandObject,
):
    if not is_staff(message.from_user.id):
        return await message.answer("Staff only.")

    args = (command.args or "").strip()

    if not args.lstrip("-").isdigit():
        return await message.answer(
            "Usage: <code>/lookup USER_ID</code>",
            parse_mode=ParseMode.HTML,
        )

    target = int(args)

    user = get_user(target)

    if not user:
        return await message.answer(
            "User not found."
        )

    username = (
        f"@{esc(user['username'])}"
        if user["username"]
        else "none"
    )

    await message.answer(
        f"""
<b>╳ USER LOOKUP</b>

ID:
<code>{user["user_id"]}</code>

Username:
{username}

Name:
{esc(user["first_name"] or "Unknown")}

Warnings:
<b>{user["warnings"]}</b>

AutoMod warnings:
<b>{user["automod_warnings"]}</b>

Muted:
<b>{"Yes" if user["muted"] else "No"}</b>

Banned:
<b>{"Yes" if user["banned"] else "No"}</b>

Joined:
<code>{esc(user["joined_at"])}</code>

Last seen:
<code>{esc(user["last_seen"] or "Unknown")}</code>
""",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# USER HISTORY
# ============================================================

@dp.message(Command("history"))
async def history_command(
    message: Message,
    command: CommandObject,
):
    if not is_staff(message.from_user.id):
        return await message.answer("Staff only.")

    args = (command.args or "").strip()

    if not args.lstrip("-").isdigit():
        return await message.answer(
            "Usage: <code>/history USER_ID</code>",
            parse_mode=ParseMode.HTML,
        )

    target = int(args)

    connection = db()

    try:
        rows = connection.execute(
            """
            SELECT actor_id, action, reason, created_at
            FROM actions
            WHERE target_id=?
            ORDER BY id DESC
            LIMIT 25
            """,
            (target,),
        ).fetchall()

    finally:
        connection.close()

    if not rows:
        return await message.answer(
            "No moderation history found."
        )

    lines = [
        f"<b>╳ MODERATION HISTORY</b>",
        f"User: <code>{target}</code>",
        "",
    ]

    for row in rows:
        lines.append(
            f"<b>{esc(row['action'])}</b> • "
            f"actor <code>{row['actor_id']}</code>\n"
            f"{esc(row['reason'])}\n"
            f"<code>{esc(row['created_at'])}</code>\n"
        )

    await send_long_message(
        message.bot,
        message.chat.id,
        "\n".join(lines),
        ParseMode.HTML,
    )


# ============================================================
# ANNOUNCE
# ============================================================

@dp.message(Command("announce"))
async def announce_command(
    message: Message,
    command: CommandObject,
):
    if not is_staff(message.from_user.id):
        return await message.answer("Staff only.")

    args = (command.args or "").strip()

    if not args:
        return await message.answer(
            "Usage: <code>/announce MESSAGE</code>",
            parse_mode=ParseMode.HTML,
        )

    if message.chat.type not in {
        ChatType.GROUP,
        ChatType.SUPERGROUP,
        ChatType.CHANNEL,
    }:
        return await message.answer(
            "Use /announce inside the target group/channel."
        )

    announcement = (
        "<b>╳ X17 ANNOUNCEMENT</b>\n\n"
        + esc(args)
    )

    try:
        await send_long_message(
            message.bot,
            message.chat.id,
            announcement,
            ParseMode.HTML,
        )

    except Exception as error:
        logger.exception(
            "Announcement failed: %s",
            error,
        )

        await message.answer(
            "Failed to send announcement."
        )


# ============================================================
# BROADCAST
# ============================================================

@dp.message(Command("broadcast"))
async def broadcast_command(
    message: Message,
    command: CommandObject,
):
    if not is_admin(message.from_user.id):
        return await message.answer("Admin only.")

    args = (command.args or "").strip()

    if not args:
        return await message.answer(
            "Usage: <code>/broadcast MESSAGE</code>",
            parse_mode=ParseMode.HTML,
        )

    connection = db()

    try:
        rows = connection.execute(
            "SELECT user_id FROM users"
        ).fetchall()

    finally:
        connection.close()

    sent = 0
    failed = 0
    blocked = 0

    for row in rows:
        user_id = row["user_id"]

        try:
            await message.bot.send_message(
                user_id,
                (
                    "<b>╳ X17 BROADCAST</b>\n\n"
                    + esc(args)
                ),
                parse_mode=ParseMode.HTML,
            )

            sent += 1

            await asyncio.sleep(0.08)

        except TelegramRetryAfter as error:
            await asyncio.sleep(
                error.retry_after + 1
            )

            try:
                await message.bot.send_message(
                    user_id,
                    (
                        "<b>╳ X17 BROADCAST</b>\n\n"
                        + esc(args)
                    ),
                    parse_mode=ParseMode.HTML,
                )

                sent += 1

            except Exception:
                failed += 1

        except TelegramForbiddenError:
            blocked += 1

        except Exception as error:
            logger.warning(
                "Broadcast failed for %s: %s",
                user_id,
                error,
            )

            failed += 1

    await message.answer(
        f"""
<b>╳ BROADCAST COMPLETE</b>

Sent:
<b>{sent}</b>

Failed:
<b>{failed}</b>

Blocked users:
<b>{blocked}</b>
""",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# AUTOMOD STATUS
# ============================================================

@dp.message(Command("automod"))
async def automod_command(message: Message):
    if not is_staff(message.from_user.id):
        return await message.answer("Staff only.")

    await message.answer(
        f"""
<b>╳ X17 AUTOMOD</b>

Enabled:
<b>{"YES" if AUTOMOD_ENABLED else "NO"}</b>

Flood limit:
<b>{AUTOMOD_MAX_MESSAGES}</b> messages /
<b>{AUTOMOD_MESSAGE_WINDOW:g}s</b>

Duplicate window:
<b>{AUTOMOD_DUPLICATE_WINDOW:g}s</b>

Caps protection:
<b>{"ON" if AUTOMOD_BLOCK_CAPS else "OFF"}</b>

Link filtering:
<b>{"ON" if AUTOMOD_DELETE_LINKS else "OFF"}</b>

Mention limit:
<b>{AUTOMOD_MAX_MENTIONS}</b>

Auto-mute threshold:
<b>{AUTOMOD_MAX_WARNINGS_BEFORE_MUTE}</b>

Auto-mute duration:
<b>{AUTOMOD_MUTE_MINUTES} minutes</b>

Blocked words:
<b>{len(BLOCKED_WORDS)}</b>
""",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# STATS
# ============================================================

@dp.message(Command("stats"))
async def stats(message: Message):
    if not is_staff(message.from_user.id):
        return await message.answer("Staff only.")

    connection = db()

    try:
        members = connection.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

        tickets_total = connection.execute(
            "SELECT COUNT(*) FROM active_tickets"
        ).fetchone()[0]

        open_tickets = connection.execute(
            """
            SELECT COUNT(*)
            FROM active_tickets
            WHERE status='open'
            """
        ).fetchone()[0]

        closed_tickets = connection.execute(
            """
            SELECT COUNT(*)
            FROM active_tickets
            WHERE status='closed'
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

        automod_warnings = connection.execute(
            """
            SELECT COALESCE(SUM(automod_warnings), 0)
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

        banned = connection.execute(
            """
            SELECT COUNT(*)
            FROM users
            WHERE banned=1
            """
        ).fetchone()[0]

        automod_events = connection.execute(
            """
            SELECT COUNT(*)
            FROM automod_events
            """
        ).fetchone()[0]

    finally:
        connection.close()

    await message.answer(
        f"""
<b>╳ X17 STATISTICS</b>

Members:
<b>{members}</b>

Tickets:
<b>{tickets_total}</b>

Open tickets:
<b>{open_tickets}</b>

Closed tickets:
<b>{closed_tickets}</b>

Cases:
<b>{cases_total}</b>

Open cases:
<b>{open_cases}</b>

Staff warnings:
<b>{warnings}</b>

AutoMod warnings:
<b>{automod_warnings}</b>

AutoMod events:
<b>{automod_events}</b>

Muted users:
<b>{muted}</b>

Banned users:
<b>{banned}</b>
""",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# CHANNEL DATABASE
# ============================================================

def log_channel_action(
    actor_id: int,
    channel_id: int,
    action: str,
    details: str = "",
) -> None:
    connection = db()

    try:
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

    finally:
        connection.close()


def get_channel_info(channel_id: int):
    connection = db()

    try:
        return connection.execute(
            """
            SELECT *
            FROM channels
            WHERE channel_id=?
            """,
            (channel_id,),
        ).fetchone()
    finally:
        connection.close()


def add_channel(
    channel_id: int,
    channel_name: str,
    channel_username: str,
    added_by: int,
    description: str = "",
) -> None:
    connection = db()

    try:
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

    finally:
        connection.close()


def remove_channel_db(channel_id: int) -> None:
    connection = db()

    try:
        connection.execute(
            "DELETE FROM channels WHERE channel_id=?",
            (channel_id,),
        )

        connection.commit()

    finally:
        connection.close()


def list_channels_db():
    connection = db()

    try:
        return connection.execute(
            """
            SELECT *
            FROM channels
            ORDER BY channel_id
            """
        ).fetchall()

    finally:
        connection.close()


def update_channel_pin(
    channel_id: int,
    message_id: int,
    content: str,
) -> None:
    connection = db()

    try:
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

    finally:
        connection.close()


# ============================================================
# CHANNEL CONTENT
# ============================================================

def channel_standard_content() -> list[tuple[str, str]]:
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
) -> int:
    chunks = split_text(text)

    first_message = await bot.send_message(
        channel_id,
        chunks[0],
        parse_mode=ParseMode.HTML,
    )

    for chunk in chunks[1:]:
        await bot.send_message(
            channel_id,
            chunk,
            parse_mode=ParseMode.HTML,
        )

    await bot.pin_chat_message(
        channel_id,
        first_message.message_id,
        disable_notification=True,
    )

    return first_message.message_id


async def unpin_channel(
    bot: Bot,
    channel_id: int,
) -> None:
    info = get_channel_info(channel_id)

    if info and info["pinned_message_id"]:
        try:
            await bot.unpin_chat_message(
                channel_id,
                info["pinned_message_id"],
            )
            return

        except Exception:
            pass

    try:
        await bot.unpin_chat_message(channel_id)
    except Exception:
        pass


# ============================================================
# ADD CHANNEL
# ============================================================

@dp.message(Command("add_channel"))
async def add_channel_command(
    message: Message,
    command: CommandObject,
):
    if not is_admin(message.from_user.id):
        return await message.answer("Admin only.")

    args = (command.args or "").strip()

    parts = args.split(maxsplit=1)

    if len(parts) < 2:
        return await message.answer(
            "Usage: <code>/add_channel CHANNEL_ID CHANNEL_NAME</code>",
            parse_mode=ParseMode.HTML,
        )

    if not parts[0].lstrip("-").isdigit():
        return await message.answer(
            "Invalid channel ID."
        )

    channel_id = int(parts[0])
    channel_name = parts[1]

    try:
        chat = await message.bot.get_chat(
            channel_id
        )

    except Exception as error:
        return await message.answer(
            f"""
❌ I cannot access that channel.

<code>{esc(error)}</code>
""",
            parse_mode=ParseMode.HTML,
        )

    add_channel(
        channel_id,
        channel_name,
        chat.username or "",
        message.from_user.id,
    )

    log_channel_action(
        message.from_user.id,
        channel_id,
        "add_channel",
        channel_name,
    )

    await message.answer(
        f"""
✅ <b>CHANNEL ADDED</b>

Name:
<b>{esc(channel_name)}</b>

ID:
<code>{channel_id}</code>

Username:
@{esc(chat.username or "none")}
""",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# REMOVE CHANNEL
# ============================================================

@dp.message(Command("remove_channel"))
async def remove_channel_command(
    message: Message,
    command: CommandObject,
):
    if not is_admin(message.from_user.id):
        return await message.answer("Admin only.")

    args = (command.args or "").strip()

    if not args.lstrip("-").isdigit():
        return await message.answer(
            "Usage: <code>/remove_channel CHANNEL_ID</code>",
            parse_mode=ParseMode.HTML,
        )

    channel_id = int(args)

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
# CHANNEL STATUS
# ============================================================

@dp.message(Command("channel_status"))
async def channel_status(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Admin only.")

    rows = list_channels_db()

    if not rows:
        return await message.answer(
            "No managed channels."
        )

    lines = [
        "<b>╳ CHANNEL STATUS</b>",
        "",
    ]

    for row in rows:
        lines.append(
            f"""
<b>{esc(row["channel_name"] or "Unnamed")}</b>

ID:
<code>{row["channel_id"]}</code>

Pinned:
<code>{row["pinned_message_id"] or "none"}</code>

Updated:
<code>{esc(row["last_updated"] or "never")}</code>
"""
        )

    await send_long_message(
        message.bot,
        message.chat.id,
        "\n".join(lines),
        ParseMode.HTML,
    )


# ============================================================
# LIST CHANNELS
# ============================================================

@dp.message(Command("list_channels"))
async def list_channels_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Admin only.")

    rows = list_channels_db()

    if not rows:
        return await message.answer(
            "No managed channels."
        )

    lines = [
        "<b>╳ MANAGED CHANNELS</b>",
        "",
    ]

    for row in rows:
        username = (
            f"@{esc(row['channel_username'])}"
            if row["channel_username"]
            else "none"
        )

        lines.append(
            f"<b>{esc(row['channel_name'] or 'Unnamed')}</b> "
            f"• <code>{row['channel_id']}</code> "
            f"• {username}"
        )

    await send_long_message(
        message.bot,
        message.chat.id,
        "\n".join(lines),
        ParseMode.HTML,
    )


# ============================================================
# REMAKE CHANNELS
# ============================================================

@dp.message(Command("remake_channels"))
async def remake_channels(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Admin only.")

    rows = list_channels_db()

    if not rows:
        return await message.answer(
            "No managed channels."
        )

    results = []

    for row in rows:
        channel_id = row["channel_id"]

        content = "\n\n".join(
            text
            for _, text in channel_standard_content()
        )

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
                f"✅ {esc(row['channel_name'] or str(channel_id))}"
            )

        except Exception as error:
            logger.warning(
                "Channel remake failed for %s: %s",
                channel_id,
                error,
            )

            log_channel_action(
                message.from_user.id,
                channel_id,
                "remake_channels",
                f"failed: {error}",
            )

            results.append(
                f"❌ {esc(row['channel_name'] or str(channel_id))}"
            )

    await send_long_message(
        message.bot,
        message.chat.id,
        "<b>╳ REMAKE CHANNELS</b>\n\n"
        + "\n".join(results),
        ParseMode.HTML,
    )


# ============================================================
# SYNC CHANNELS
# ============================================================

@dp.message(Command("sync_channels"))
async def sync_channels(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Admin only.")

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
                    chunks = split_text(content)

                    if len(chunks) == 1:
                        await message.bot.edit_message_text(
                            chat_id=channel_id,
                            message_id=row["pinned_message_id"],
                            text=chunks[0],
                            parse_mode=ParseMode.HTML,
                        )

                        update_channel_pin(
                            channel_id,
                            row["pinned_message_id"],
                            content,
                        )

                        results.append(
                            f"✅ {esc(row['channel_name'] or str(channel_id))} — updated"
                        )

                        continue

                except Exception:
                    pass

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
                f"✅ {esc(row['channel_name'] or str(channel_id))} — recreated"
            )

        except Exception as error:
            logger.warning(
                "Channel sync failed for %s: %s",
                channel_id,
                error,
            )

            results.append(
                f"❌ {esc(row['channel_name'] or str(channel_id))}"
            )

    await send_long_message(
        message.bot,
        message.chat.id,
        "<b>╳ SYNC CHANNELS</b>\n\n"
        + "\n".join(results),
        ParseMode.HTML,
    )


# ============================================================
# TICKET PANEL COMMAND
# ============================================================

@dp.message(Command("ticketpanel"))
async def ticketpanel_command(
    message: Message,
    command: CommandObject,
):
    if not is_admin(message.from_user.id):
        return await message.answer("Admin only.")

    args = (command.args or "").strip()

    if not args or not args.lstrip("-").isdigit():
        return await message.answer(
            """
<b>Usage</b>

<code>/ticketpanel CHANNEL_ID</code>

<b>Example</b>

<code>/ticketpanel -1001234567890</code>
""",
            parse_mode=ParseMode.HTML,
        )

    channel_id = int(args)

    try:
        chat = await message.bot.get_chat(
            channel_id
        )

    except Exception as error:
        return await message.answer(
            f"""
❌ I cannot access that channel.

<code>{esc(error)}</code>
""",
            parse_mode=ParseMode.HTML,
        )

    # Automatically register the channel.
    add_channel(
        channel_id,
        chat.title or str(channel_id),
        chat.username or "",
        message.from_user.id,
    )

    try:
        panel_message = await message.bot.send_message(
            channel_id,
            TICKET_PANEL_TEXT,
            parse_mode=ParseMode.HTML,
            reply_markup=ticket_panel_keyboard(),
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
<b>{esc(chat.title or "Unknown")}</b>

Message ID:
<code>{panel_message.message_id}</code>
""",
            parse_mode=ParseMode.HTML,
        )

    except Exception as error:
        await message.answer(
            f"""
❌ Failed to create the ticket panel.

<code>{esc(error)}</code>
""",
            parse_mode=ParseMode.HTML,
        )


# ============================================================
# ID
# ============================================================

@dp.message(Command("id"))
async def id_command(message: Message):
    await message.answer(
        f"Your Telegram ID: <code>{message.from_user.id}</code>",
        parse_mode=ParseMode.HTML,
    )


# ============================================================
# PING
# ============================================================

@dp.message(Command("ping"))
async def ping(message: Message):
    start_time = time.perf_counter()

    sent = await message.answer(
        "╳ X17 systems online."
    )

    latency = round(
        (time.perf_counter() - start_time) * 1000
    )

    try:
        await sent.edit_text(
            f"╳ X17 systems online.\nLatency: <b>{latency}ms</b>",
            parse_mode=ParseMode.HTML,
        )
    except Exception:
        pass


# ============================================================
# AUTOMOD MESSAGE HANDLER
#
# This must be broad enough to see ordinary group messages.
# It intentionally skips staff and commands.
# ============================================================

@dp.message()
async def generic_message_handler(message: Message):
    if not message.from_user:
        return

    register_user_from_message(message)

    if message.chat.type not in {
        ChatType.GROUP,
        ChatType.SUPERGROUP,
    }:
        return

    await run_automod(message)


# ============================================================
# ERROR HANDLER
# ============================================================

@dp.errors()
async def global_error_handler(event):
    exception = event.exception

    if isinstance(exception, TelegramConflictError):
        logger.error(
            "TELEGRAM CONFLICT: another process is polling "
            "this bot token."
        )
        return

    logger.exception(
        "Unhandled bot error: %s",
        exception,
    )


# ============================================================
# STARTUP
# ============================================================

async def main():
    init_db()

    if not TOKEN:
        raise RuntimeError(
            "BOT_TOKEN is missing. "
            "Set BOT_TOKEN in Railway Variables."
        )

    if not ADMIN_IDS:
        logger.warning(
            "ADMIN_IDS is empty. Staff commands will not work."
        )

    logger.info(
        "Starting X17 bot..."
    )

    bot = Bot(
        token=TOKEN,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML,
        ),
    )

    try:
        bot_info = await bot.get_me()

        logger.info(
            "Authenticated as @%s (%s)",
            bot_info.username,
            bot_info.id,
        )

        # This prevents Telegram from keeping an old webhook
        # active when the bot is supposed to use polling.
        try:
            await bot.delete_webhook(
                drop_pending_updates=False
            )
        except Exception as error:
            logger.warning(
                "Could not delete webhook: %s",
                error,
            )

        logger.info(
            "X17 bot is ready."
        )

        await dp.start_polling(
            bot,
            allowed_updates=dp.resolve_used_update_types(),
        )

    except TelegramConflictError:
        logger.error(
            """
============================================================
TELEGRAM CONFLICT

Telegram reports that another process is already polling
this bot token.

Make sure only ONE Railway replica/process is running.

Check:
- Railway replicas = 1
- No second Railway service uses the same BOT_TOKEN
- No local bot.py is running
- No second hosting provider is running the bot
============================================================
"""
        )

    finally:
        await bot.session.close()


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        logger.info(
            "X17 bot stopped."
        )
