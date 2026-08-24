import asyncio
import logging
import os
import sqlite3
from datetime import datetime, timezone
from html import escape

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery, ChatPermissions
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv


# ============================================================
# CONFIGURATION
# ============================================================

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN", "").strip()

ADMIN_IDS = {
    int(x.strip())
    for x in os.getenv("ADMIN_IDS", "").split(",")
    if x.strip().isdigit()
}

LOG_CHAT_ID = int(os.getenv("LOG_CHAT_ID", "0") or 0)
DB_PATH = os.getenv("DB_PATH", "x17.db")

dp = Dispatcher()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger("x17")


# ============================================================
# CONTENT
# ============================================================

MOTIVE = """<b>╳ X17 HIDEOUT — MOTIVE</b>

X17 is a private community built around loyalty, discipline, awareness, and responsible community safety.

<b>THE STANDARD</b>
• Evidence before conclusions.
• Verification before action.
• Safety before ego.
• No harassment or retaliation.
• No doxxing or sharing private information.
• No hacking, DDoS, swatting, or disruption.
• Serious threats should go through appropriate platform, moderation, security, or emergency channels.

<b>CORE IDEA</b>
Protect the community without becoming the problem we are trying to prevent."""

RULES = """<b>╳ X17 HIDEOUT — RULES</b>

1. Respect members and staff.
2. No harassment, threats, or targeted abuse.
3. No doxxing or sharing private information.
4. No raids, spam attacks, DDoS, swatting, hacking, or account theft.
5. Do not impersonate staff or authorities.
6. Reports must be honest and made in good faith.
7. Do not fabricate or manipulate evidence.
8. Do not publicly accuse people based only on rumors.
9. Keep disputes from becoming community-wide conflicts.
10. Follow Telegram's rules and applicable laws.

<b>STAFF STANDARD</b>
Staff decisions must be based on evidence and community safety, not personal grudges."""

TOS = """<b>╳ X17 HIDEOUT — TERMS</b>

By participating in X17, you agree to follow the community rules and respect member privacy and safety.

X17 is not a place for retaliation, vigilantism, harassment, exposure of private information, unauthorized access, service disruption, or coordinated abuse.

Reports may be reviewed by authorized staff. Submit only information reasonably necessary to explain an incident.

Staff may restrict, suspend, or remove access when necessary to protect the community. Appeals are available through /appeal."""

QNA = """<b>╳ X17 — Q&A</b>

<b>What is X17?</b>
A private community focused on loyalty, discipline, and responsible community safety.

<b>Does X17 retaliate?</b>
No. Personal retaliation is not part of the project's purpose.

<b>What should I do about a serious incident?</b>
Use /report and provide factual context. Do not include unnecessary private information.

<b>What if I disagree with staff?</b>
Use /appeal.

<b>What if someone is in immediate physical danger?</b>
Contact local emergency services or another appropriate real-world authority. This bot is not an emergency service."""


# ============================================================
# DATABASE
# ============================================================

def db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def now():
    return datetime.now(timezone.utc).isoformat()


def init_db():
    connection = db()

    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            joined_at TEXT,
            warnings INTEGER DEFAULT 0,
            muted INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT,
            user_id INTEGER,
            username TEXT,
            text TEXT,
            status TEXT DEFAULT 'open',
            created_at TEXT,
            closed_at TEXT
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
        """
    )

    connection.commit()
    connection.close()


# ============================================================
# USER / ADMIN HELPERS
# ============================================================

def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


def register(message: Message):
    user = message.from_user

    if not user:
        return

    connection = db()

    connection.execute(
        """
        INSERT INTO users (
            user_id,
            username,
            first_name,
            joined_at,
            warnings,
            muted
        )
        VALUES (?, ?, ?, ?, 0, 0)

        ON CONFLICT(user_id)
        DO UPDATE SET
            username = excluded.username,
            first_name = excluded.first_name
        """,
        (
            user.id,
            user.username or "",
            user.first_name or "",
            now(),
        ),
    )

    connection.commit()
    connection.close()


async def notify_admins(bot: Bot, text: str):
    for user_id in ADMIN_IDS:
        try:
            await bot.send_message(
                user_id,
                text,
                parse_mode="HTML",
            )
        except Exception as exc:
            logger.warning(
                "Could not notify admin %s: %s",
                user_id,
                exc,
            )


async def send_log(bot: Bot, text: str):
    if not LOG_CHAT_ID:
        return

    try:
        await bot.send_message(
            LOG_CHAT_ID,
            text,
            parse_mode="HTML",
        )
    except Exception as exc:
        logger.warning(
            "Could not send log message: %s",
            exc,
        )


# ============================================================
# TICKETS / CASES
# ============================================================

def create_ticket(kind: str, message: Message, text: str):
    connection = db()

    cursor = connection.execute(
        """
        INSERT INTO tickets (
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

    ticket_id = cursor.lastrowid

    connection.commit()
    connection.close()

    return ticket_id


def create_case(message: Message, summary: str):
    connection = db()

    next_id = (
        connection
        .execute(
            "SELECT COALESCE(MAX(id), 0) + 1 FROM cases"
        )
        .fetchone()[0]
    )

    case_id = f"CASE-{next_id:04d}"

    connection.execute(
        """
        INSERT INTO cases (
            case_id,
            user_id,
            category,
            summary,
            created_at
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            case_id,
            message.from_user.id,
            "community_safety",
            summary,
            now(),
        ),
    )

    connection.commit()
    connection.close()

    return case_id


# ============================================================
# CHANNEL MANAGEMENT
# ============================================================

def log_channel_action(
    actor_id: int,
    channel_id: int,
    action: str,
    details: str = "",
):
    connection = db()

    connection.execute(
        """
        INSERT INTO channel_audit (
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
    connection.close()


def get_channel_info(channel_id: int):
    connection = db()

    row = connection.execute(
        "SELECT * FROM channels WHERE channel_id = ?",
        (channel_id,),
    ).fetchone()

    connection.close()

    return row


def add_channel(
    channel_id: int,
    channel_name: str,
    channel_username: str,
    added_by: int,
    description: str = "",
):
    connection = db()

    timestamp = now()

    connection.execute(
        """
        INSERT INTO channels (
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
            channel_name = excluded.channel_name,
            channel_username = excluded.channel_username,
            description = excluded.description,
            last_updated = excluded.last_updated
        """,
        (
            channel_id,
            channel_name,
            channel_username,
            description,
            added_by,
            timestamp,
            timestamp,
        ),
    )

    connection.commit()
    connection.close()


def remove_channel_db(channel_id: int):
    connection = db()

    connection.execute(
        "DELETE FROM channels WHERE channel_id = ?",
        (channel_id,),
    )

    connection.commit()
    connection.close()


def list_channels_db():
    connection = db()

    rows = connection.execute(
        "SELECT * FROM channels ORDER BY channel_id"
    ).fetchall()

    connection.close()

    return rows


def update_channel_pin(
    channel_id: int,
    message_id: int,
    content: str,
):
    connection = db()

    connection.execute(
        """
        UPDATE channels
        SET
            pinned_message_id = ?,
            pinned_content = ?,
            last_updated = ?
        WHERE channel_id = ?
        """,
        (
            message_id,
            content,
            now(),
            channel_id,
        ),
    )

    connection.commit()
    connection.close()


async def pin_to_channel(
    bot: Bot,
    channel_id: int,
    text: str,
):
    message = await bot.send_message(
        channel_id,
        text,
        parse_mode="HTML",
    )

    await bot.pin_chat_message(
        channel_id,
        message.message_id,
        disable_notification=True,
    )

    return message.message_id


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
        except Exception:
            pass

    try:
        await bot.unpin_chat_message(channel_id)
    except Exception:
        pass


def channel_standard_content():
    return [
        ("MOTIVE", MOTIVE),
        ("RULES", RULES),
        ("TOS", TOS),
        ("QNA", QNA),
    ]


# ============================================================
# KEYBOARDS
# ============================================================

def menu():
    builder = InlineKeyboardBuilder()

    buttons = [
        ("📜 Rules", "rules"),
        ("🎯 Motive", "motive"),
        ("⚖️ TOS", "tos"),
        ("❓ Q&A", "qna"),
        ("📥 Request", "request"),
        ("🚨 Report", "report"),
        ("⚖️ Appeal", "appeal"),
        ("🏆 Praise", "praise"),
    ]

    for text, callback_data in buttons:
        builder.button(
            text=text,
            callback_data=callback_data,
        )

    builder.adjust(2)

    return builder.as_markup()


# ============================================================
# USER COMMANDS
# ============================================================

@dp.message(CommandStart())
async def start(message: Message):
    register(message)

    await message.answer(
        """<b>X17 HIDEOUT</b>

Welcome to the Hideout.

Use /help for commands.

<b>Private • Loyal • Disciplined</b>""",
        parse_mode="HTML",
        reply_markup=menu(),
    )


@dp.message(Command("help"))
async def help_command(message: Message):
    register(message)

    await message.answer(
        """<b>╳ X17 BOT COMMANDS</b>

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

<b>Staff</b>
/stats
/tickets
/cases
/close
/closecase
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
/remake_channels
/sync_channels
/list_channels

<b>Utilities</b>
/id
/ping""",
        parse_mode="HTML",
    )


# ============================================================
# STATIC COMMAND HANDLERS
# ============================================================

@dp.message(Command("motive"))
async def motive_command(message: Message):
    register(message)
    await message.answer(
        MOTIVE,
        parse_mode="HTML",
    )


@dp.message(Command("rules"))
async def rules_command(message: Message):
    register(message)
    await message.answer(
        RULES,
        parse_mode="HTML",
    )


@dp.message(Command("tos"))
async def tos_command(message: Message):
    register(message)
    await message.answer(
        TOS,
        parse_mode="HTML",
    )


@dp.message(Command("qna"))
async def qna_command(message: Message):
    register(message)
    await message.answer(
        QNA,
        parse_mode="HTML",
    )


# ============================================================
# PROMPTS
# ============================================================

async def prompt(
    message: Message,
    title: str,
    body: str,
):
    await message.answer(
        f"<b>{title}</b>\n\n"
        f"{body}\n\n"
        f"Reply to this message with your submission.",
        parse_mode="HTML",
    )


@dp.message(Command("request"))
async def request_command(message: Message):
    register(message)

    await prompt(
        message,
        "📥 X17 REQUEST",
        "Tell us what you need help with. "
        "Do not send passwords, addresses, financial data, "
        "or unnecessary personal information.",
    )


@dp.message(Command("report"))
async def report_command(message: Message):
    register(message)

    await prompt(
        message,
        "🚨 X17 SAFETY REPORT",
        "Describe what happened, when/where it happened, "
        "and provide non-sensitive evidence or message links. "
        "Do not investigate, expose, or retaliate against anyone.",
    )


@dp.message(Command("appeal"))
async def appeal_command(message: Message):
    register(message)

    await prompt(
        message,
        "⚖️ X17 APPEAL",
        "Explain the moderation decision and why you believe "
        "it should be reconsidered.",
    )


@dp.message(Command("praise"))
async def praise_command(message: Message):
    register(message)

    await prompt(
        message,
        "🏆 X17 PRAISE",
        "Name the member and explain the positive contribution.",
    )


# ============================================================
# REPLY HANDLER
# ============================================================

@dp.message(F.reply_to_message, F.text)
async def replies(message: Message):
    if not message.reply_to_message:
        return

    original_text = message.reply_to_message.text or ""
    text = message.text.strip()

    register(message)

    if not text:
        return

    if "X17 REQUEST" in original_text:
        ticket_id = create_ticket(
            "request",
            message,
            text,
        )

        ticket_code = f"REQ-{ticket_id:04d}"

        await message.answer(
            f"Request <b>{ticket_code}</b> received.",
            parse_mode="HTML",
        )

        admin_text = (
            f"📥 <b>{ticket_code}</b>\n"
            f"From <code>{message.from_user.id}</code>\n\n"
            f"{escape(text)}"
        )

        await notify_admins(message.bot, admin_text)
        await send_log(message.bot, admin_text)

    elif "X17 SAFETY REPORT" in original_text:
        ticket_id = create_ticket(
            "report",
            message,
            text,
        )

        case_id = create_case(
            message,
            text,
        )

        await message.answer(
            f"🚨 Report received.\n\n"
            f"Ticket: <b>REP-{ticket_id:04d}</b>\n"
            f"Case: <b>{case_id}</b>\n\n"
            f"Staff will review it.",
            parse_mode="HTML",
        )

        admin_text = (
            f"🚨 <b>{case_id}</b>\n"
            f"Ticket: REP-{ticket_id:04d}\n"
            f"From: <code>{message.from_user.id}</code>\n\n"
            f"{escape(text)}"
        )

        await notify_admins(message.bot, admin_text)
        await send_log(message.bot, admin_text)

    elif "X17 APPEAL" in original_text:
        ticket_id = create_ticket(
            "appeal",
            message,
            text,
        )

        ticket_code = f"APL-{ticket_id:04d}"

        await message.answer(
            f"Appeal <b>{ticket_code}</b> received.",
            parse_mode="HTML",
        )

        admin_text = (
            f"⚖️ <b>{ticket_code}</b>\n"
            f"From <code>{message.from_user.id}</code>\n\n"
            f"{escape(text)}"
        )

        await notify_admins(message.bot, admin_text)
        await send_log(message.bot, admin_text)

    elif "X17 PRAISE" in original_text:
        ticket_id = create_ticket(
            "praise",
            message,
            text,
        )

        await message.answer(
            f"🏆 Praise <b>PR-{ticket_id:04d}</b> recorded.",
            parse_mode="HTML",
        )


# ============================================================
# UTILITY COMMANDS
# ============================================================

@dp.message(Command("id"))
async def id_command(message: Message):
    register(message)

    await message.answer(
        f"Your Telegram ID: <code>{message.from_user.id}</code>",
        parse_mode="HTML",
    )


@dp.message(Command("ping"))
async def ping_command(message: Message):
    await message.answer(
        "╳ X17 systems online."
    )


# ============================================================
# STAFF — STATS
# ============================================================

@dp.message(Command("stats"))
async def stats_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    connection = db()

    members = connection.execute(
        "SELECT COUNT(*) FROM users"
    ).fetchone()[0]

    tickets = connection.execute(
        "SELECT COUNT(*) FROM tickets"
    ).fetchone()[0]

    open_tickets = connection.execute(
        "SELECT COUNT(*) FROM tickets WHERE status = 'open'"
    ).fetchone()[0]

    cases_count = connection.execute(
        "SELECT COUNT(*) FROM cases"
    ).fetchone()[0]

    open_cases = connection.execute(
        "SELECT COUNT(*) FROM cases WHERE status = 'open'"
    ).fetchone()[0]

    connection.close()

    await message.answer(
        f"""<b>╳ X17 STATISTICS</b>

Members: {members}
Tickets: {tickets}
Open tickets: {open_tickets}
Cases: {cases_count}
Open cases: {open_cases}""",
        parse_mode="HTML",
    )


# ============================================================
# STAFF — TICKETS
# ============================================================

@dp.message(Command("tickets"))
async def tickets_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    connection = db()

    rows = connection.execute(
        """
        SELECT id, type, user_id, status
        FROM tickets
        ORDER BY id DESC
        LIMIT 15
        """
    ).fetchall()

    connection.close()

    lines = []

    for row in rows:
        lines.append(
            f"#{row['id']:04d} • "
            f"{escape(row['type'])} • "
            f"{escape(row['status'])} • "
            f"<code>{row['user_id']}</code>"
        )

    await message.answer(
        "<b>╳ RECENT TICKETS</b>\n\n"
        + ("\n".join(lines) if lines else "None"),
        parse_mode="HTML",
    )


# ============================================================
# STAFF — CASES
# ============================================================

@dp.message(Command("cases"))
async def cases_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    connection = db()

    rows = connection.execute(
        """
        SELECT case_id, category, status, user_id
        FROM cases
        ORDER BY id DESC
        LIMIT 15
        """
    ).fetchall()

    connection.close()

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
        + ("\n".join(lines) if lines else "None"),
        parse_mode="HTML",
    )


# ============================================================
# STAFF — CLOSE TICKET
# ============================================================

@dp.message(Command("close"))
async def close_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split(maxsplit=1)

    if len(parts) < 2 or not parts[1].isdigit():
        return await message.answer(
            "Usage: /close TICKET_ID"
        )

    ticket_id = int(parts[1])

    connection = db()

    row = connection.execute(
        "SELECT status FROM tickets WHERE id = ?",
        (ticket_id,),
    ).fetchone()

    if not row:
        connection.close()
        return await message.answer(
            "Ticket not found."
        )

    if row["status"] == "closed":
        connection.close()
        return await message.answer(
            "That ticket is already closed."
        )

    connection.execute(
        """
        UPDATE tickets
        SET
            status = 'closed',
            closed_at = ?
        WHERE id = ?
        """,
        (
            now(),
            ticket_id,
        ),
    )

    connection.commit()
    connection.close()

    await message.answer(
        f"Ticket #{ticket_id:04d} closed."
    )


# ============================================================
# STAFF — CLOSE CASE
# ============================================================

@dp.message(Command("closecase"))
async def close_case_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split(maxsplit=1)

    if len(parts) < 2:
        return await message.answer(
            "Usage: /closecase CASE-0001"
        )

    case_id = parts[1].strip().upper()

    connection = db()

    row = connection.execute(
        "SELECT status FROM cases WHERE case_id = ?",
        (case_id,),
    ).fetchone()

    if not row:
        connection.close()
        return await message.answer(
            "Case not found."
        )

    if row["status"] == "closed":
        connection.close()
        return await message.answer(
            "That case is already closed."
        )

    connection.execute(
        """
        UPDATE cases
        SET
            status = 'closed',
            closed_at = ?
        WHERE case_id = ?
        """,
        (
            now(),
            case_id,
        ),
    )

    connection.commit()
    connection.close()

    await message.answer(
        f"Case <b>{escape(case_id)}</b> closed.",
        parse_mode="HTML",
    )


# ============================================================
# STAFF — WARN
# ============================================================

@dp.message(Command("warn"))
async def warn_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split(maxsplit=2)

    if len(parts) < 2 or not parts[1].isdigit():
        return await message.answer(
            "Usage: /warn USER_ID [reason]"
        )

    target_id = int(parts[1])
    reason = parts[2] if len(parts) > 2 else "No reason provided."

    connection = db()

    user = connection.execute(
        "SELECT user_id FROM users WHERE user_id = ?",
        (target_id,),
    ).fetchone()

    if not user:
        connection.close()
        return await message.answer(
            "User is not registered with the bot."
        )

    connection.execute(
        """
        UPDATE users
        SET warnings = warnings + 1
        WHERE user_id = ?
        """,
        (target_id,),
    )

    connection.execute(
        """
        INSERT INTO actions (
            actor_id,
            target_id,
            action,
            reason,
            created_at
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            message.from_user.id,
            target_id,
            "warn",
            reason,
            now(),
        ),
    )

    connection.commit()
    connection.close()

    await message.answer(
        f"Warning recorded for <code>{target_id}</code>.\n"
        f"Reason: {escape(reason)}",
        parse_mode="HTML",
    )


# ============================================================
# STAFF — UNWARN
# ============================================================

@dp.message(Command("unwarn"))
async def unwarn_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split()

    if len(parts) < 2 or not parts[1].isdigit():
        return await message.answer(
            "Usage: /unwarn USER_ID"
        )

    target_id = int(parts[1])

    connection = db()

    connection.execute(
        """
        UPDATE users
        SET warnings = MAX(warnings - 1, 0)
        WHERE user_id = ?
        """,
        (target_id,),
    )

    connection.commit()
    connection.close()

    await message.answer(
        "Warning reduced."
    )


# ============================================================
# STAFF — MUTE
# ============================================================

@dp.message(Command("mute"))
async def mute_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split(maxsplit=2)

    if len(parts) < 2 or not parts[1].isdigit():
        return await message.answer(
            "Usage: /mute USER_ID [reason]"
        )

    target_id = int(parts[1])
    reason = (
        parts[2]
        if len(parts) > 2
        else "No reason provided."
    )

    connection = db()

    user = connection.execute(
        "SELECT user_id FROM users WHERE user_id = ?",
        (target_id,),
    ).fetchone()

    if not user:
        connection.close()
        return await message.answer(
            "User is not registered with the bot."
        )

    connection.execute(
        """
        UPDATE users
        SET muted = 1
        WHERE user_id = ?
        """,
        (target_id,),
    )

    connection.execute(
        """
        INSERT INTO actions (
            actor_id,
            target_id,
            action,
            reason,
            created_at
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            message.from_user.id,
            target_id,
            "mute",
            reason,
            now(),
        ),
    )

    connection.commit()
    connection.close()

    # Attempt actual Telegram mute if command is used in a group.
    telegram_muted = False

    try:
        await message.bot.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=target_id,
            permissions=ChatPermissions(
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
                can_invite_users=False,
                can_pin_messages=False,
            ),
        )

        telegram_muted = True

    except Exception as exc:
        logger.warning(
            "Could not Telegram-mute %s: %s",
            target_id,
            exc,
        )

    if telegram_muted:
        await message.answer(
            f"User <code>{target_id}</code> has been muted.\n"
            f"Reason: {escape(reason)}",
            parse_mode="HTML",
        )
    else:
        await message.answer(
            f"Muted flag recorded for <code>{target_id}</code>.\n"
            f"Telegram restriction could not be applied in this chat.",
            parse_mode="HTML",
        )


# ============================================================
# STAFF — UNMUTE
# ============================================================

@dp.message(Command("unmute"))
async def unmute_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split()

    if len(parts) < 2 or not parts[1].isdigit():
        return await message.answer(
            "Usage: /unmute USER_ID"
        )

    target_id = int(parts[1])

    connection = db()

    connection.execute(
        """
        UPDATE users
        SET muted = 0
        WHERE user_id = ?
        """,
        (target_id,),
    )

    connection.commit()
    connection.close()

    telegram_unmuted = False

    try:
        await message.bot.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=target_id,
            permissions=ChatPermissions(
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
                can_invite_users=True,
            ),
        )

        telegram_unmuted = True

    except Exception as exc:
        logger.warning(
            "Could not Telegram-unmute %s: %s",
            target_id,
            exc,
        )

    if telegram_unmuted:
        await message.answer(
            f"User <code>{target_id}</code> has been unmuted.",
            parse_mode="HTML",
        )
    else:
        await message.answer(
            "Muted flag cleared. Telegram restriction "
            "could not be changed in this chat.",
        )


# ============================================================
# STAFF — LOOKUP
# ============================================================

@dp.message(Command("lookup"))
async def lookup_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split()

    if len(parts) < 2 or not parts[1].isdigit():
        return await message.answer(
            "Usage: /lookup USER_ID"
        )

    target_id = int(parts[1])

    connection = db()

    user = connection.execute(
        "SELECT * FROM users WHERE user_id = ?",
        (target_id,),
    ).fetchone()

    connection.close()

    if not user:
        return await message.answer(
            "User not found."
        )

    username = (
        f"@{escape(user['username'])}"
        if user["username"]
        else "none"
    )

    await message.answer(
        f"""<b>╳ USER LOOKUP</b>

ID: <code>{user['user_id']}</code>
Username: {username}
Name: {escape(user['first_name'] or 'Unknown')}
Warnings: {user['warnings']}
Muted: {'Yes' if user['muted'] else 'No'}
Joined: {escape(user['joined_at'] or 'Unknown')}""",
        parse_mode="HTML",
    )


# ============================================================
# STAFF — ANNOUNCE
# ============================================================

@dp.message(Command("announce"))
async def announce_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split(maxsplit=1)

    if len(parts) < 2:
        return await message.answer(
            "Usage: /announce MESSAGE"
        )

    text = escape(parts[1])

    announcement = (
        "<b>╳ X17 ANNOUNCEMENT</b>\n\n"
        f"{text}"
    )

    await message.answer(
        announcement,
        parse_mode="HTML",
    )


# ============================================================
# STAFF — BROADCAST
# ============================================================

@dp.message(Command("broadcast"))
async def broadcast_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split(maxsplit=1)

    if len(parts) < 2:
        return await message.answer(
            "Usage: /broadcast MESSAGE"
        )

    text = escape(parts[1])

    connection = db()

    user_ids = [
        row["user_id"]
        for row in connection.execute(
            "SELECT user_id FROM users"
        ).fetchall()
    ]

    connection.close()

    sent = 0
    failed = 0

    for user_id in user_ids:
        try:
            await message.bot.send_message(
                user_id,
                f"<b>╳ X17 BROADCAST</b>\n\n{text}",
                parse_mode="HTML",
            )

            sent += 1

            # Avoid hammering Telegram's API.
            await asyncio.sleep(0.05)

        except Exception:
            failed += 1

    await message.answer(
        f"Broadcast complete.\n\n"
        f"Delivered: {sent}\n"
        f"Failed: {failed}"
    )


# ============================================================
# CHANNEL — ADD
# ============================================================

@dp.message(Command("add_channel"))
async def add_channel_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split(maxsplit=2)

    if (
        len(parts) < 3
        or not parts[1].lstrip("-").isdigit()
    ):
        return await message.answer(
            "Usage: /add_channel CHANNEL_ID CHANNEL_NAME"
        )

    channel_id = int(parts[1])
    channel_name = parts[2].strip()

    if not channel_name:
        return await message.answer(
            "Channel name cannot be empty."
        )

    channel_username = ""

    try:
        chat = await message.bot.get_chat(channel_id)

        channel_username = (
            chat.username
            if chat.username
            else ""
        )

    except Exception as exc:
        logger.warning(
            "Could not fetch channel %s: %s",
            channel_id,
            exc,
        )

    add_channel(
        channel_id,
        channel_name,
        channel_username,
        message.from_user.id,
    )

    log_channel_action(
        message.from_user.id,
        channel_id,
        "add_channel",
        channel_name,
    )

    await message.answer(
        f"Channel <code>{channel_id}</code> "
        f"(<b>{escape(channel_name)}</b>) "
        f"added for management.",
        parse_mode="HTML",
    )


# ============================================================
# CHANNEL — REMOVE
# ============================================================

@dp.message(Command("remove_channel"))
async def remove_channel_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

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
        f"Channel <code>{channel_id}</code> "
        f"is no longer managed.",
        parse_mode="HTML",
    )


# ============================================================
# CHANNEL — STATUS
# ============================================================

@dp.message(Command("channel_status"))
async def channel_status_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    rows = list_channels_db()

    if not rows:
        return await message.answer(
            "No managed channels."
        )

    lines = []

    for row in rows:
        pinned_message = (
            row["pinned_message_id"]
            if row["pinned_message_id"]
            else "none"
        )

        lines.append(
            f"<b>{escape(row['channel_name'] or 'Unnamed')}</b>\n"
            f"ID: <code>{row['channel_id']}</code>\n"
            f"Pinned message: {pinned_message}\n"
            f"Updated: {escape(row['last_updated'] or 'never')}"
        )

    await message.answer(
        "<b>╳ CHANNEL STATUS</b>\n\n"
        + "\n\n".join(lines),
        parse_mode="HTML",
    )


# ============================================================
# CHANNEL — LIST
# ============================================================

@dp.message(Command("list_channels"))
async def list_channels_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    rows = list_channels_db()

    if not rows:
        return await message.answer(
            "No managed channels."
        )

    lines = []

    for row in rows:
        username = (
            f"@{escape(row['channel_username'])}"
            if row["channel_username"]
            else "none"
        )

        lines.append(
            f"<b>{escape(row['channel_name'] or 'Unnamed')}</b>\n"
            f"ID: <code>{row['channel_id']}</code>\n"
            f"Username: {username}\n"
            f"Added by: <code>{row['added_by']}</code>"
        )

    await message.answer(
        "<b>╳ MANAGED CHANNELS</b>\n\n"
        + "\n\n".join(lines),
        parse_mode="HTML",
    )


# ============================================================
# CHANNEL — REMAKE
# ============================================================

@dp.message(Command("remake_channels"))
async def remake_channels_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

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

        except Exception as exc:
            logger.exception(
                "Failed to remake channel %s",
                channel_id,
            )

            log_channel_action(
                message.from_user.id,
                channel_id,
                "remake_channels",
                f"failed: {exc}",
            )

            results.append(
                f"❌ {escape(row['channel_name'] or str(channel_id))}"
                f" — {escape(str(exc))}"
            )

    await message.answer(
        "<b>╳ REMAKE CHANNELS</b>\n\n"
        + "\n".join(results),
        parse_mode="HTML",
    )


# ============================================================
# CHANNEL — SYNC
# ============================================================

@dp.message(Command("sync_channels"))
async def sync_channels_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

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
                    await message.bot.edit_message_text(
                        chat_id=channel_id,
                        message_id=row["pinned_message_id"],
                        text=content,
                        parse_mode="HTML",
                    )

                    update_channel_pin(
                        channel_id,
                        row["pinned_message_id"],
                        content,
                    )

                    log_channel_action(
                        message.from_user.id,
                        channel_id,
                        "sync_channels",
                        "edited",
                    )

                    results.append(
                        f"✅ {escape(row['channel_name'] or str(channel_id))} "
                        f"(updated)"
                    )

                    continue

                except Exception as exc:
                    logger.warning(
                        "Could not edit pinned message in %s: %s",
                        channel_id,
                        exc,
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

            log_channel_action(
                message.from_user.id,
                channel_id,
                "sync_channels",
                "recreated",
            )

            results.append(
                f"✅ {escape(row['channel_name'] or str(channel_id))} "
                f"(recreated)"
            )

        except Exception as exc:
            logger.exception(
                "Failed syncing channel %s",
                channel_id,
            )

            log_channel_action(
                message.from_user.id,
                channel_id,
                "sync_channels",
                f"failed: {exc}",
            )

            results.append(
                f"❌ {escape(row['channel_name'] or str(channel_id))}"
                f" — {escape(str(exc))}"
            )

    await message.answer(
        "<b>╳ SYNC CHANNELS</b>\n\n"
        + "\n".join(results),
        parse_mode="HTML",
    )


# ============================================================
# CALLBACK BUTTONS
# ============================================================

@dp.callback_query()
async def buttons(callback: CallbackQuery):
    if not callback.message:
        await callback.answer()
        return

    register(callback.message)

    data = callback.data

    try:
        if data == "rules":
            await callback.message.answer(
                RULES,
                parse_mode="HTML",
            )

        elif data == "motive":
            await callback.message.answer(
                MOTIVE,
                parse_mode="HTML",
            )

        elif data == "tos":
            await callback.message.answer(
                TOS,
                parse_mode="HTML",
            )

        elif data == "qna":
            await callback.message.answer(
                QNA,
                parse_mode="HTML",
            )

        elif data == "request":
            await prompt(
                callback.message,
                "📥 X17 REQUEST",
                "Tell us what you need help with. "
                "Do not include unnecessary private information.",
            )

        elif data == "report":
            await prompt(
                callback.message,
                "🚨 X17 SAFETY REPORT",
                "Describe the issue factually and include only "
                "appropriate, non-sensitive evidence.",
            )

        elif data == "appeal":
            await prompt(
                callback.message,
                "⚖️ X17 APPEAL",
                "Explain the moderation decision and why "
                "it should be reconsidered.",
            )

        elif data == "praise":
            await prompt(
                callback.message,
                "🏆 X17 PRAISE",
                "Name the member and explain the positive contribution.",
            )

    except Exception as exc:
        logger.exception(
            "Callback error: %s",
            exc,
        )

    await callback.answer()


# ============================================================
# GLOBAL ERROR HANDLER
# ============================================================

@dp.errors()
async def error_handler(event):
    logger.exception(
        "Unhandled bot error: %s",
        event.exception,
    )


# ============================================================
# MAIN
# ============================================================

async def main():
    init_db()

    if not TOKEN:
        raise RuntimeError(
            "BOT_TOKEN is missing. "
            "Add BOT_TOKEN=your_token to your .env file."
        )

    if not ADMIN_IDS:
        logger.warning(
            "ADMIN_IDS is empty. "
            "All staff commands will be unavailable."
        )

    bot = Bot(token=TOKEN)

    logger.info("╳ X17 bot starting...")
    logger.info(
        "Database: %s",
        DB_PATH,
    )
    logger.info(
        "Admins loaded: %s",
        len(ADMIN_IDS),
    )

    try:
        await dp.start_polling(
            bot,
            allowed_updates=dp.resolve_used_update_types(),
        )
    finally:
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("╳ X17 bot stopped.")
