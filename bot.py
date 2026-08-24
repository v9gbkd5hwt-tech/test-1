import asyncio
import logging
import os
import sqlite3
from datetime import datetime, timezone
from html import escape

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv


# ============================================================
# X17 HIDEOUT BOT
# Community Management / Support / Safety Bot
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
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger("x17")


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

This includes, but is not limited to:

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
# TERMS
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

        CREATE TABLE IF NOT EXISTS active_tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id TEXT UNIQUE,
            user_id INTEGER NOT NULL,
            username TEXT,
            ticket_type TEXT NOT NULL,
            status TEXT DEFAULT 'open',
            channel_id INTEGER,
            message_id INTEGER,
            created_at TEXT NOT NULL,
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
# GENERAL HELPERS
# ============================================================

def is_admin(user_id):
    return user_id in ADMIN_IDS


def register(message: Message):
    user = message.from_user

    connection = db()

    connection.execute(
        """
        INSERT INTO users
        (user_id, username, first_name, joined_at, warnings, muted)
        VALUES (?, ?, ?, ?, 0, 0)

        ON CONFLICT(user_id)
        DO UPDATE SET
            username=excluded.username,
            first_name=excluded.first_name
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


async def admins(bot: Bot, text: str):
    for user_id in ADMIN_IDS:
        try:
            await bot.send_message(
                user_id,
                text,
                parse_mode="HTML"
            )
        except Exception:
            pass


async def send_log(bot: Bot, text: str):
    if not LOG_CHAT_ID:
        return

    try:
        await bot.send_message(
            LOG_CHAT_ID,
            text,
            parse_mode="HTML"
        )
    except Exception:
        pass


def ticket(kind, message, text):
    connection = db()

    cursor = connection.execute(
        """
        INSERT INTO tickets
        (type, user_id, username, text, created_at)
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

    ticket_number = cursor.lastrowid

    connection.commit()
    connection.close()

    return ticket_number


def create_case(message, summary):
    connection = db()

    number = (
        connection.execute(
            "SELECT COALESCE(MAX(id), 0) + 1 FROM cases"
        ).fetchone()[0]
    )

    case_id = f"CASE-{number:04d}"

    connection.execute(
        """
        INSERT INTO cases
        (case_id, user_id, category, summary, created_at)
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
    actor_id,
    channel_id,
    action,
    details=""
):
    connection = db()

    connection.execute(
        """
        INSERT INTO channel_audit
        (actor_id, channel_id, action, details, created_at)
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


def get_channel_info(channel_id):
    connection = db()

    row = connection.execute(
        "SELECT * FROM channels WHERE channel_id=?",
        (channel_id,),
    ).fetchone()

    connection.close()

    return row


def add_channel(
    channel_id,
    channel_name,
    channel_username,
    added_by,
    description=""
):
    connection = db()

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
    connection.close()


def remove_channel_db(channel_id):
    connection = db()

    connection.execute(
        "DELETE FROM channels WHERE channel_id=?",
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
    channel_id,
    message_id,
    content
):
    connection = db()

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
    connection.close()


async def pin_to_channel(bot, channel_id, text):
    message = await bot.send_message(
        channel_id,
        text,
        parse_mode="HTML"
    )

    await bot.pin_chat_message(
        channel_id,
        message.message_id,
        disable_notification=True
    )

    return message.message_id


async def unpin_channel(bot, channel_id):
    info = get_channel_info(channel_id)

    if info and info["pinned_message_id"]:
        try:
            await bot.unpin_chat_message(
                channel_id,
                info["pinned_message_id"]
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
        ("📥 Request", "request"),
        ("🚨 Report", "report"),
        ("⚖️ Appeal", "appeal"),
        ("🏆 Praise", "praise"),
    ]

    for text, data in buttons:
        builder.button(
            text=text,
            callback_data=data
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
                    callback_data="ticket_request"
                ),
                InlineKeyboardButton(
                    text="🚨 Report",
                    callback_data="ticket_report"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⚖️ Appeal",
                    callback_data="ticket_appeal"
                ),
                InlineKeyboardButton(
                    text="🛠️ Support",
                    callback_data="ticket_support"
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


def create_active_ticket(
    user_id,
    username,
    ticket_type
):
    connection = db()

    existing = connection.execute(
        """
        SELECT *
        FROM active_tickets
        WHERE user_id=?
        AND status='open'
        """,
        (user_id,),
    ).fetchone()

    if existing:
        connection.close()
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
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            "TEMP",
            user_id,
            username or "",
            ticket_type,
            "open",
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

    connection.close()

    return row, None


# ============================================================
# START
# ============================================================

@dp.message(CommandStart())
async def start(message: Message):
    register(message)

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
        parse_mode="HTML",
        reply_markup=main_menu(),
    )


# ============================================================
# HELP
# ============================================================

@dp.message(Command("help"))
async def help_command(message: Message):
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
""",
        parse_mode="HTML"
    )


# ============================================================
# COMMUNITY COMMANDS
# ============================================================

@dp.message(Command("motive"))
async def motive(message: Message):
    register(message)
    await message.answer(
        MOTIVE,
        parse_mode="HTML"
    )


@dp.message(Command("rules"))
async def rules(message: Message):
    register(message)
    await message.answer(
        RULES,
        parse_mode="HTML"
    )


@dp.message(Command("tos"))
async def tos(message: Message):
    register(message)
    await message.answer(
        TOS,
        parse_mode="HTML"
    )


@dp.message(Command("qna"))
async def qna(message: Message):
    register(message)
    await message.answer(
        QNA,
        parse_mode="HTML"
    )


# ============================================================
# PROMPTS
# ============================================================

async def prompt(message, title, body):
    await message.answer(
        f"""
<b>{title}</b>

{body}

━━━━━━━━━━━━━━━━━━━━

Reply directly to this message with
your submission.

<b>Do not provide unnecessary sensitive
personal information.</b>
""",
        parse_mode="HTML"
    )


@dp.message(Command("request"))
async def request_command(message: Message):
    register(message)

    await prompt(
        message,
        "📥 X17 REQUEST",
        "Tell us what you need help with."
    )


@dp.message(Command("report"))
async def report_command(message: Message):
    register(message)

    await prompt(
        message,
        "🚨 X17 SAFETY REPORT",
        """
Describe what happened, when it happened,
and provide appropriate evidence.

Do not investigate, expose, threaten,
or retaliate against anyone.
"""
    )


@dp.message(Command("appeal"))
async def appeal_command(message: Message):
    register(message)

    await prompt(
        message,
        "⚖️ X17 APPEAL",
        """
Explain the moderation decision and
why you believe it should be reconsidered.
"""
    )


@dp.message(Command("praise"))
async def praise_command(message: Message):
    register(message)

    await prompt(
        message,
        "🏆 X17 PRAISE",
        """
Name the member and explain what they
did that deserves recognition.
"""
    )


# ============================================================
# REPLY-BASED REQUEST SYSTEM
# ============================================================

@dp.message(F.reply_to_message, F.text)
async def replies(message: Message):
    original = message.reply_to_message.text or ""
    text = message.text.strip()

    register(message)

    if "X17 REQUEST" in original:

        number = ticket(
            "request",
            message,
            text
        )

        await message.answer(
            f"""
<b>📥 REQUEST RECEIVED</b>

Ticket: <code>REQ-{number:04d}</code>

Staff have been notified.
""",
            parse_mode="HTML"
        )

        await admins(
            message.bot,
            f"""
📥 <b>NEW REQUEST</b>

Ticket: <code>REQ-{number:04d}</code>
User: <code>{message.from_user.id}</code>

{escape(text)}
"""
        )

    elif "X17 SAFETY REPORT" in original:

        number = ticket(
            "report",
            message,
            text
        )

        case_id = create_case(
            message,
            text
        )

        await message.answer(
            f"""
<b>🚨 REPORT RECEIVED</b>

Ticket: <code>REP-{number:04d}</code>
Case: <code>{case_id}</code>

Staff have been notified.
""",
            parse_mode="HTML"
        )

        await admins(
            message.bot,
            f"""
🚨 <b>NEW SAFETY REPORT</b>

Case: <code>{case_id}</code>
Ticket: <code>REP-{number:04d}</code>
User: <code>{message.from_user.id}</code>

{escape(text)}
"""
        )

    elif "X17 APPEAL" in original:

        number = ticket(
            "appeal",
            message,
            text
        )

        await message.answer(
            f"""
<b>⚖️ APPEAL RECEIVED</b>

Ticket: <code>APL-{number:04d}</code>

Staff have been notified.
""",
            parse_mode="HTML"
        )

        await admins(
            message.bot,
            f"""
⚖️ <b>NEW APPEAL</b>

Ticket: <code>APL-{number:04d}</code>
User: <code>{message.from_user.id}</code>

{escape(text)}
"""
        )

    elif "X17 PRAISE" in original:

        number = ticket(
            "praise",
            message,
            text
        )

        await message.answer(
            f"""
<b>🏆 PRAISE RECORDED</b>

Reference: <code>PR-{number:04d}</code>
""",
            parse_mode="HTML"
        )


# ============================================================
# UTILITY
# ============================================================

@dp.message(Command("id"))
async def id_command(message: Message):
    await message.answer(
        f"Your Telegram ID: <code>{message.from_user.id}</code>",
        parse_mode="HTML"
    )


@dp.message(Command("ping"))
async def ping(message: Message):
    await message.answer(
        "╳ X17 systems online."
    )


# ============================================================
# STAFF — STATS
# ============================================================

@dp.message(Command("stats"))
async def stats(message: Message):

    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    connection = db()

    members = connection.execute(
        "SELECT COUNT(*) FROM users"
    ).fetchone()[0]

    tickets_total = connection.execute(
        "SELECT COUNT(*) FROM tickets"
    ).fetchone()[0]

    open_tickets = connection.execute(
        "SELECT COUNT(*) FROM tickets WHERE status='open'"
    ).fetchone()[0]

    active_tickets = connection.execute(
        "SELECT COUNT(*) FROM active_tickets WHERE status='open'"
    ).fetchone()[0]

    cases_total = connection.execute(
        "SELECT COUNT(*) FROM cases"
    ).fetchone()[0]

    open_cases = connection.execute(
        "SELECT COUNT(*) FROM cases WHERE status='open'"
    ).fetchone()[0]

    warnings = connection.execute(
        "SELECT COALESCE(SUM(warnings),0) FROM users"
    ).fetchone()[0]

    muted = connection.execute(
        "SELECT COUNT(*) FROM users WHERE muted=1"
    ).fetchone()[0]

    connection.close()

    await message.answer(
        f"""
<b>╳ X17 STATISTICS</b>

Members: <b>{members}</b>

Tickets: <b>{tickets_total}</b>
Open tickets: <b>{open_tickets}</b>
Active panel tickets: <b>{active_tickets}</b>

Cases: <b>{cases_total}</b>
Open cases: <b>{open_cases}</b>

Warnings: <b>{warnings}</b>
Muted users: <b>{muted}</b>
""",
        parse_mode="HTML"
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
        SELECT *
        FROM active_tickets
        ORDER BY id DESC
        LIMIT 20
        """
    ).fetchall()

    connection.close()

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
        parse_mode="HTML"
    )


# ============================================================
# STAFF — VIEW TICKET
# ============================================================

@dp.message(Command("ticket"))
async def ticket_info(message: Message):

    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split(maxsplit=1)

    if len(parts) < 2:
        return await message.answer(
            "Usage: <code>/ticket TKT-0001</code>",
            parse_mode="HTML"
        )

    ticket_id = parts[1].strip().upper()

    connection = db()

    row = connection.execute(
        """
        SELECT *
        FROM active_tickets
        WHERE ticket_id=?
        """,
        (ticket_id,)
    ).fetchone()

    connection.close()

    if not row:
        return await message.answer(
            "Ticket not found."
        )

    await message.answer(
        f"""
<b>╳ TICKET INFORMATION</b>

ID: <code>{escape(row['ticket_id'])}</code>

User ID:
<code>{row['user_id']}</code>

Username:
@{escape(row['username'] or 'none')}

Type:
<b>{escape(row['ticket_type'])}</b>

Status:
<b>{escape(row['status'])}</b>

Created:
<code>{escape(row['created_at'])}</code>

Closed:
<code>{escape(row['closed_at'] or 'N/A')}</code>
""",
        parse_mode="HTML"
    )


# ============================================================
# STAFF — CLOSE TICKET
# ============================================================

@dp.message(Command("close_ticket"))
async def close_ticket(message: Message):

    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split(maxsplit=1)

    if len(parts) < 2:
        return await message.answer(
            "Usage: <code>/close_ticket TKT-0001</code>",
            parse_mode="HTML"
        )

    ticket_id = parts[1].strip().upper()

    connection = db()

    row = connection.execute(
        """
        SELECT *
        FROM active_tickets
        WHERE ticket_id=?
        """,
        (ticket_id,)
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

    closed_at = now()

    connection.execute(
        """
        UPDATE active_tickets
        SET status='closed', closed_at=?
        WHERE ticket_id=?
        """,
        (
            closed_at,
            ticket_id,
        )
    )

    connection.commit()
    connection.close()

    await message.answer(
        f"✅ Ticket <b>{escape(ticket_id)}</b> closed.",
        parse_mode="HTML"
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
            parse_mode="HTML"
        )
    except Exception:
        pass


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
        LIMIT 20
        """
    ).fetchall()

    connection.close()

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
        parse_mode="HTML"
    )


# ============================================================
# STAFF — CLOSE OLD TICKET
# ============================================================

@dp.message(Command("close"))
async def close_command(message: Message):

    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split(maxsplit=1)

    if len(parts) < 2 or not parts[1].isdigit():
        return await message.answer(
            "Usage: <code>/close TICKET_ID</code>",
            parse_mode="HTML"
        )

    ticket_number = int(parts[1])

    connection = db()

    connection.execute(
        """
        UPDATE tickets
        SET status='closed', closed_at=?
        WHERE id=?
        """,
        (
            now(),
            ticket_number,
        )
    )

    connection.commit()
    connection.close()

    await message.answer(
        f"Ticket #{ticket_number:04d} closed."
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

    target = int(parts[1])
    reason = parts[2] if len(parts) > 2 else "No reason provided"

    connection = db()

    connection.execute(
        """
        INSERT OR IGNORE INTO users
        (user_id, username, first_name, joined_at)
        VALUES (?, '', '', ?)
        """,
        (
            target,
            now(),
        )
    )

    connection.execute(
        """
        UPDATE users
        SET warnings=warnings+1
        WHERE user_id=?
        """,
        (target,)
    )

    connection.execute(
        """
        INSERT INTO actions
        (actor_id, target_id, action, reason, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            message.from_user.id,
            target,
            "warn",
            reason,
            now(),
        )
    )

    connection.commit()
    connection.close()

    await message.answer(
        f"⚠️ Warning recorded for <code>{target}</code>.",
        parse_mode="HTML"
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

    target = int(parts[1])

    connection = db()

    connection.execute(
        """
        UPDATE users
        SET warnings=MAX(warnings-1,0)
        WHERE user_id=?
        """,
        (target,)
    )

    connection.commit()
    connection.close()

    await message.answer(
        "Warning count reduced."
    )


# ============================================================
# STAFF — MUTE FLAG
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

    target = int(parts[1])

    connection = db()

    connection.execute(
        """
        UPDATE users
        SET muted=1
        WHERE user_id=?
        """,
        (target,)
    )

    connection.execute(
        """
        INSERT INTO actions
        (actor_id, target_id, action, reason, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            message.from_user.id,
            target,
            "mute",
            parts[2] if len(parts) > 2 else "No reason",
            now(),
        )
    )

    connection.commit()
    connection.close()

    await message.answer(
        "Muted flag recorded."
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

    target = int(parts[1])

    connection = db()

    connection.execute(
        """
        UPDATE users
        SET muted=0
        WHERE user_id=?
        """,
        (target,)
    )

    connection.commit()
    connection.close()

    await message.answer(
        "Muted flag cleared."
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

    target = int(parts[1])

    connection = db()

    user = connection.execute(
        """
        SELECT *
        FROM users
        WHERE user_id=?
        """,
        (target,)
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
""",
        parse_mode="HTML"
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

    announcement = escape(parts[1])

    await message.answer(
        f"""
<b>╳ X17 ANNOUNCEMENT</b>

{announcement}
""",
        parse_mode="HTML"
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

    connection = db()

    ids = [
        row[0]
        for row in connection.execute(
            "SELECT user_id FROM users"
        ).fetchall()
    ]

    connection.close()

    sent = 0

    for user_id in ids:
        try:
            await message.bot.send_message(
                user_id,
                f"""
<b>╳ X17 BROADCAST</b>

{escape(parts[1])}
""",
                parse_mode="HTML"
            )

            sent += 1

            await asyncio.sleep(0.05)

        except Exception:
            pass

    await message.answer(
        f"Broadcast delivered to <b>{sent}</b> users.",
        parse_mode="HTML"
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
    channel_name = parts[2]

    username = ""

    try:
        chat = await message.bot.get_chat(channel_id)
        username = chat.username or ""
    except Exception:
        pass

    add_channel(
        channel_id,
        channel_name,
        username,
        message.from_user.id
    )

    log_channel_action(
        message.from_user.id,
        channel_id,
        "add_channel",
        channel_name
    )

    await message.answer(
        f"""
✅ Channel added.

Name:
<b>{escape(channel_name)}</b>

ID:
<code>{channel_id}</code>
""",
        parse_mode="HTML"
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
        "remove_channel"
    )

    await message.answer(
        f"Channel <code>{channel_id}</code> removed.",
        parse_mode="HTML"
    )


# ============================================================
# CHANNEL — STATUS
# ============================================================

@dp.message(Command("channel_status"))
async def channel_status(message: Message):

    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    rows = list_channels_db()

    if not rows:
        return await message.answer(
            "No managed channels."
        )

    lines = []

    for row in rows:

        pin = row["pinned_message_id"] or "none"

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
        parse_mode="HTML"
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
            f"<b>{escape(row['channel_name'] or 'Unnamed')}</b> "
            f"• <code>{row['channel_id']}</code> "
            f"• {username}"
        )

    await message.answer(
        "<b>╳ MANAGED CHANNELS</b>\n\n"
        + "\n".join(lines),
        parse_mode="HTML"
    )


# ============================================================
# CHANNEL — REMAKE
# ============================================================

@dp.message(Command("remake_channels"))
async def remake_channels(message: Message):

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
                channel_id
            )

            message_id = await pin_to_channel(
                message.bot,
                channel_id,
                content
            )

            update_channel_pin(
                channel_id,
                message_id,
                content
            )

            log_channel_action(
                message.from_user.id,
                channel_id,
                "remake_channels",
                "success"
            )

            results.append(
                f"✅ {escape(row['channel_name'] or str(channel_id))}"
            )

        except Exception as error:

            log_channel_action(
                message.from_user.id,
                channel_id,
                "remake_channels",
                f"failed: {error}"
            )

            results.append(
                f"❌ {escape(row['channel_name'] or str(channel_id))}"
            )

    await message.answer(
        "<b>╳ REMAKE CHANNELS</b>\n\n"
        + "\n".join(results),
        parse_mode="HTML"
    )


# ============================================================
# CHANNEL — SYNC
# ============================================================

@dp.message(Command("sync_channels"))
async def sync_channels(message: Message):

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
                        parse_mode="HTML"
                    )

                    update_channel_pin(
                        channel_id,
                        row["pinned_message_id"],
                        content
                    )

                    results.append(
                        f"✅ {escape(row['channel_name'] or str(channel_id))} — updated"
                    )

                    continue

                except Exception:
                    pass

            await unpin_channel(
                message.bot,
                channel_id
            )

            message_id = await pin_to_channel(
                message.bot,
                channel_id,
                content
            )

            update_channel_pin(
                channel_id,
                message_id,
                content
            )

            results.append(
                f"✅ {escape(row['channel_name'] or str(channel_id))} — recreated"
            )

        except Exception:

            results.append(
                f"❌ {escape(row['channel_name'] or str(channel_id))}"
            )

    await message.answer(
        "<b>╳ SYNC CHANNELS</b>\n\n"
        + "\n".join(results),
        parse_mode="HTML"
    )


# ============================================================
# TICKET PANEL COMMAND
# ============================================================

@dp.message(Command("ticketpanel"))
async def ticketpanel_command(message: Message):

    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split(maxsplit=1)

    if len(parts) < 2:
        return await message.answer(
            """
<b>Usage</b>

<code>/ticketpanel CHANNEL_ID</code>

<b>Example</b>

<code>/ticketpanel -1001234567890</code>
""",
            parse_mode="HTML"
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
            parse_mode="HTML"
        )

    try:

        panel_message = await message.bot.send_message(
            channel_id,
            TICKET_PANEL_TEXT,
            parse_mode="HTML",
            reply_markup=ticket_panel()
        )

        log_channel_action(
            message.from_user.id,
            channel_id,
            "ticket_panel",
            str(panel_message.message_id)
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
"""
        )

        await message.answer(
            f"""
✅ <b>Ticket panel posted.</b>

Channel:
<b>{escape(chat.title or 'Unknown')}</b>

Message ID:
<code>{panel_message.message_id}</code>
""",
            parse_mode="HTML"
        )

    except Exception as error:

        await message.answer(
            f"""
❌ Failed to create the ticket panel.

<code>{escape(str(error))}</code>
""",
            parse_mode="HTML"
        )


# ============================================================
# CALLBACKS
# ============================================================

@dp.callback_query()
async def buttons(call: CallbackQuery):

    data = call.data

    # --------------------------------------------------------
    # Normal menu
    # --------------------------------------------------------

    if data == "rules":

        await call.message.answer(
            RULES,
            parse_mode="HTML"
        )

        return await call.answer()

    if data == "motive":

        await call.message.answer(
            MOTIVE,
            parse_mode="HTML"
        )

        return await call.answer()

    if data == "tos":

        await call.message.answer(
            TOS,
            parse_mode="HTML"
        )

        return await call.answer()

    if data == "qna":

        await call.message.answer(
            QNA,
            parse_mode="HTML"
        )

        return await call.answer()

    # --------------------------------------------------------
    # Ticket panel shortcut
    # --------------------------------------------------------

    if data == "ticket_panel":

        await call.message.answer(
            TICKET_PANEL_TEXT,
            parse_mode="HTML",
            reply_markup=ticket_panel()
        )

        return await call.answer()

    # --------------------------------------------------------
    # Legacy support buttons
    # --------------------------------------------------------

    if data == "request":

        await prompt(
            call.message,
            "📥 X17 REQUEST",
            "Tell us what you need help with."
        )

        return await call.answer()

    if data == "report":

        await prompt(
            call.message,
            "🚨 X17 SAFETY REPORT",
            "Describe the issue factually."
        )

        return await call.answer()

    if data == "appeal":

        await prompt(
            call.message,
            "⚖️ X17 APPEAL",
            "Explain the moderation decision."
        )

        return await call.answer()

    if data == "praise":

        await prompt(
            call.message,
            "🏆 X17 PRAISE",
            "Name the member and explain the positive contribution."
        )

        return await call.answer()

    # --------------------------------------------------------
    # Ticket buttons
    # --------------------------------------------------------

    ticket_types = {
        "ticket_request": (
            "request",
            "📥 REQUEST TICKET",
            """
Tell staff what you need help with.

Provide enough information for staff
to understand your request.
"""
        ),

        "ticket_report": (
            "report",
            "🚨 REPORT TICKET",
            """
Describe the issue factually.

Do not investigate, expose, threaten,
or retaliate against anyone.
"""
        ),

        "ticket_appeal": (
            "appeal",
            "⚖️ APPEAL TICKET",
            """
Explain the moderation decision and
why you believe it should be reconsidered.
"""
        ),

        "ticket_support": (
            "support",
            "🛠️ SUPPORT TICKET",
            """
Describe the technical or community issue
you need assistance with.
"""
        ),
    }

    if data not in ticket_types:
        return await call.answer()

    ticket_type, title, description = ticket_types[data]

    register(call.message)

    row, existing = create_active_ticket(
        call.from_user.id,
        call.from_user.username or "",
        ticket_type
    )

    if existing:

        await call.answer(
            f"You already have an open ticket: "
            f"{existing['ticket_id']}",
            show_alert=True
        )

        return

    ticket_id = row["ticket_id"]

    ticket_message = f"""
<b>╳ X17 SUPPORT TICKET</b>

═══════════════════════════════════════

<b>Ticket:</b>
<code>{ticket_id}</code>

<b>Type:</b>
{escape(ticket_type.title())}

<b>User:</b>
<code>{call.from_user.id}</code>

═══════════════════════════════════════

<b>{title}</b>

{description}

═══════════════════════════════════════

Please reply to this message with
your information.

<b>DO NOT SEND:</b>

• Passwords
• Authentication codes
• Financial information
• Home addresses
• Private credentials
• Unnecessary sensitive information

═══════════════════════════════════════

<b>Staff have been notified.</b>
"""

    await call.message.answer(
        ticket_message,
        parse_mode="HTML"
    )

    await admins(
        call.bot,
        f"""
🎫 <b>NEW X17 TICKET</b>

Ticket:
<code>{ticket_id}</code>

Type:
<b>{escape(ticket_type.title())}</b>

User ID:
<code>{call.from_user.id}</code>

Username:
@{escape(call.from_user.username or 'none')}
"""
    )

    await send_log(
        call.bot,
        f"""
🎫 <b>TICKET CREATED</b>

Ticket:
<code>{ticket_id}</code>

Type:
<b>{escape(ticket_type.title())}</b>

User:
<code>{call.from_user.id}</code>
"""
    )

    await call.answer(
        f"Ticket {ticket_id} created.",
        show_alert=True
    )


# ============================================================
# ERROR HANDLER
# ============================================================

@dp.errors()
async def global_error_handler(event):
    logger.exception(
        "Unhandled bot error: %s",
        event.exception
    )


# ============================================================
# MAIN
# ============================================================

async def main():

    init_db()

    if not TOKEN:
        raise RuntimeError(
            "BOT_TOKEN is missing from your .env file."
        )

    if not ADMIN_IDS:
        logger.warning(
            "ADMIN_IDS is empty. Staff commands will not work."
        )

    bot = Bot(TOKEN)

    logger.info("X17 bot starting...")

    try:

        await dp.start_polling(bot)

    finally:

        await bot.session.close()


# ============================================================
# START BOT
# ============================================================

if __name__ == "__main__":
    asyncio.run(main())
