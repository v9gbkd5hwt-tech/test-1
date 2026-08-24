import asyncio
import csv
import io
import logging
import os
import sqlite3
from datetime import datetime, timezone
from html import escape

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery, BufferedInputFile
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv


# ============================================================
# X17 HIDEOUT BOT
# Community Safety / Moderation / Case Management
# ============================================================

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN", "").strip()
DB_PATH = os.getenv("DB_PATH", "x17.db").strip()

ADMIN_IDS = {
    int(x.strip())
    for x in os.getenv("ADMIN_IDS", "").split(",")
    if x.strip().isdigit()
}

LOG_CHAT_ID = int(os.getenv("LOG_CHAT_ID", "0") or 0)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)

logger = logging.getLogger("x17")

dp = Dispatcher()


# ============================================================
# TEXT / MOTIVE
# ============================================================

MOTIVE = """
<b>╳ X17 HIDEOUT — DIRECTIVE №002</b>
<b>OPERATIONAL MANDATE & COMMUNITY SAFETY STANDARD</b>

═══════════════════════════════════════

<b>I. PREAMBLE</b>

X17 is a private community built around loyalty, discipline,
awareness, accountability, and responsible digital safety.

Our purpose is not to create conflict, search for enemies, or
turn online disagreements into larger problems.

X17 operates on a simple principle:

<b>Protect the community without becoming the threat.</b>

We are not a hacking group, harassment organization, retaliation
network, or unauthorized intelligence operation.

Our work is centered around:

⊢ Documentation
⊢ Verification
⊢ Moderation
⊢ Threat awareness
⊢ Evidence preservation
⊢ Community protection
⊢ Responsible reporting
⊢ Conflict de-escalation

═══════════════════════════════════════

<b>II. THREAT LANDSCAPE</b>

Online communities can encounter serious forms of abuse,
including:

⊢ Doxxing and exposure of private information
⊢ Account compromise attempts
⊢ Phishing and impersonation
⊢ Coordinated harassment
⊢ Threats and intimidation
⊢ Swatting threats
⊢ DDoS threats or disruption
⊢ Raids and spam campaigns
⊢ Malicious impersonation
⊢ Fraud and scams
⊢ Targeted abuse
⊢ Attempts to manipulate or fabricate evidence

These situations should be handled carefully.

X17 does not encourage members to investigate people through
unauthorized means, expose personal information, compromise
accounts, disrupt services, or retaliate.

<b>Evidence comes before conclusions.</b>

═══════════════════════════════════════

<b>III. THE X17 DEFENSIVE DOCTRINE</b>

X17 follows a defensive and proportional approach.

When a legitimate concern is reported, members are expected to:

⊢ Remain calm.
⊢ Preserve relevant evidence.
⊢ Verify information where reasonably possible.
⊢ Avoid spreading unverified accusations.
⊢ Avoid contacting or threatening alleged offenders.
⊢ Avoid exposing personal information.
⊢ Report serious violations through the appropriate platform.
⊢ Escalate immediate real-world danger to appropriate authorities.

The objective is not revenge.

<b>The objective is safety, documentation, and resolution.</b>

═══════════════════════════════════════

<b>IV. THE WHITE KNIGHT PRINCIPLE</b>

X17 recognizes the idea of protecting people who are being
targeted without expecting recognition or personal benefit.

However, protection does not mean retaliation.

A member acting in the name of X17 must never:

⊢ Harass another person.
⊢ Dox another person.
⊢ Threaten another person.
⊢ Break into accounts.
⊢ Attack networks or services.
⊢ Coordinate harassment.
⊢ Conduct unauthorized surveillance.
⊢ Publish private information.
⊢ Fabricate evidence.

<b>We protect people by refusing to become part of the abuse.</b>

═══════════════════════════════════════

<b>V. THE STANDARD OF EVIDENCE</b>

Not every accusation is a confirmed incident.

X17 separates:

<b>CLAIM</b>
Information reported by a member.

<b>LEAD</b>
Information that may require additional verification.

<b>DOCUMENTED INCIDENT</b>
An incident supported by credible information.

<b>CONFIRMED VIOLATION</b>
An incident supported by sufficient evidence and appropriate
review.

Members must never treat rumors as confirmed facts.

Screenshots, message links, timestamps, usernames, platform
information, and other relevant context should be preserved
without unnecessary personal information.

═══════════════════════════════════════

<b>VI. ZERO-RETALIATION STANDARD</b>

X17 does not operate on revenge.

If someone attacks, threatens, harasses, or attempts to expose
members of the community, the appropriate response is to:

⊢ Preserve evidence.
⊢ Secure affected accounts.
⊢ Report the incident.
⊢ Notify responsible moderators.
⊢ Escalate serious threats appropriately.
⊢ Protect affected members.

<b>Do not respond to abuse with more abuse.</b>

═══════════════════════════════════════

<b>VII. OPERATIONAL DISCIPLINE</b>

Every X17 member represents the community.

Therefore:

⊢ Do not act impulsively.
⊢ Do not exaggerate incidents.
⊢ Do not fabricate information.
⊢ Do not leak internal reports.
⊢ Do not publicly accuse individuals without verification.
⊢ Do not use X17 as justification for personal disputes.
⊢ Do not impersonate authorities or organizations.
⊢ Do not claim to possess capabilities you do not have.
⊢ Do not attempt unauthorized access to systems or accounts.

Discipline is more valuable than intimidation.

═══════════════════════════════════════

<b>VIII. WHEN ACTION IS REQUIRED</b>

X17 may take internal community action when:

⊢ Credible evidence of a rule violation exists.
⊢ A member is being targeted or harassed.
⊢ Private information is being improperly distributed.
⊢ A credible threat is reported.
⊢ Community systems are being abused.
⊢ Coordinated disruption is occurring.
⊢ A member's safety may be at risk.

Internal action can include:

⊢ Moderation
⊢ Warnings
⊢ Restrictions
⊢ Removal from the community
⊢ Evidence preservation
⊢ Platform reporting
⊢ Case escalation

Any real-world emergency should be handled by appropriate
emergency services or authorities.

═══════════════════════════════════════

<b>IX. THE X17 CODE</b>

<b>LOYALTY</b>
Stand with your community.

<b>DISCIPLINE</b>
Do not let emotion control your decisions.

<b>AWARENESS</b>
Understand what is happening before acting.

<b>VERIFICATION</b>
Separate facts from assumptions.

<b>PRIVACY</b>
Protect information that does not belong in public.

<b>ACCOUNTABILITY</b>
Every action has consequences.

<b>PROPORTIONALITY</b>
Respond to the actual problem, not personal anger.

<b>RESPONSIBILITY</b>
Never use X17 as an excuse for harmful behavior.

═══════════════════════════════════════

<b>X. FINAL DIRECTIVE</b>

X17 exists to create a safer and more disciplined digital
community.

We do not seek conflict.

We do not manufacture enemies.

We do not retaliate for entertainment.

We do not expose innocent people.

We do not attack systems.

We do not confuse intimidation with strength.

Our strength comes from preparation, evidence, discipline,
organization, and responsible action.

<b>Observe.</b>
<b>Document.</b>
<b>Verify.</b>
<b>Protect.</b>
<b>Report.</b>

That is the X17 standard.

═══════════════════════════════════════

<b>╳ X17 HIDEOUT</b>
<b>PRIVATE • DISCIPLINED • ACCOUNTABLE</b>

═══════════════════════════════════════
"""


RULES = """
<b>╳ X17 HIDEOUT — RULES</b>

<b>1. RESPECT</b>
Treat members and staff with basic respect.

<b>2. NO HARASSMENT</b>
Threats, targeted abuse, intimidation, or harassment are prohibited.

<b>3. NO DOXXING</b>
Never share private addresses, phone numbers, financial information,
identity documents, passwords, or other sensitive information.

<b>4. NO HACKING</b>
Do not attempt unauthorized access to accounts, devices, systems,
or services.

<b>5. NO DISRUPTION</b>
No DDoS attacks, raids, spam attacks, or deliberate service disruption.

<b>6. NO SWATTING</b>
Never make false emergency reports against another person.

<b>7. NO IMPERSONATION</b>
Do not impersonate staff, authorities, organizations, or other users.

<b>8. REPORT HONESTLY</b>
Reports must be made in good faith.

<b>9. NO FABRICATED EVIDENCE</b>
Do not edit, manipulate, manufacture, or falsify evidence.

<b>10. PROTECT PRIVACY</b>
Only submit information necessary to explain an incident.

<b>11. NO RETALIATION</b>
Do not turn a dispute into a campaign against another person.

<b>12. FOLLOW PLATFORM RULES</b>
Members must follow Telegram's rules and applicable laws.

<b>13. STAFF AUTHORITY</b>
Staff may restrict access when necessary to protect the community.

<b>14. ACCOUNTABILITY</b>
Staff are also expected to follow the same standards.

<b>15. COMMON SENSE</b>
If an action could unnecessarily put someone at risk, don't do it.
"""


TOS = """
<b>╳ X17 HIDEOUT — TERMS OF SERVICE</b>

By participating in X17, you agree to follow the community rules
and respect the privacy and safety of other members.

X17 is not intended to facilitate:

⊢ Harassment
⊢ Doxxing
⊢ Unauthorized access
⊢ Network attacks
⊢ Swatting
⊢ Threats
⊢ Fraud
⊢ Coordinated abuse
⊢ Exposure of private information

Reports may be reviewed by authorized staff.

Only submit information reasonably necessary to explain the issue.

Staff may warn, restrict, suspend, or remove members when necessary
to protect the community.

False reports, fabricated evidence, and malicious accusations may
result in moderation action.

Appeals can be submitted through /appeal.

X17 may retain limited moderation records for legitimate community
safety and administrative purposes.
"""


QNA = """
<b>╳ X17 — Q&A</b>

<b>What is X17?</b>
A private community focused on organization, discipline,
digital awareness, and responsible community safety.

<b>Is X17 a hacking group?</b>
No.

<b>Does X17 retaliate against people?</b>
No. Personal retaliation is prohibited.

<b>What should I do if I am being targeted?</b>
Preserve evidence, secure your accounts, report the incident,
and use /report to notify X17 staff.

<b>What should I include in a report?</b>
Explain what happened, when it happened, where it occurred,
and provide relevant evidence or links.

<b>Should I investigate the person myself?</b>
No. Do not attempt unauthorized access or expose private information.

<b>What if I disagree with staff?</b>
Use /appeal.

<b>What if someone is in immediate physical danger?</b>
Contact appropriate emergency services or authorities.
This bot is not an emergency service.
"""


PRIVACY = """
<b>╳ X17 — PRIVACY NOTICE</b>

X17 attempts to collect only information necessary for community
administration and moderation.

The bot may store:

⊢ Telegram user ID
⊢ Username
⊢ First name
⊢ Moderation records
⊢ Ticket information
⊢ Case information
⊢ Staff action records

Do not submit:

⊢ Passwords
⊢ Financial information
⊢ Home addresses
⊢ Government ID numbers
⊢ Private credentials
⊢ Unnecessary sensitive information

Staff should only access information necessary for legitimate
community administration.
"""


ABOUT = """
<b>╳ X17 HIDEOUT</b>

<b>Purpose:</b>
Community safety and administration.

<b>Core Principles:</b>

⊢ Loyalty
⊢ Discipline
⊢ Awareness
⊢ Verification
⊢ Accountability
⊢ Privacy
⊢ Proportionality

<b>Operational Philosophy:</b>

Observe → Document → Verify → Protect → Report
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

    connection.executescript("""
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
            type TEXT NOT NULL,
            user_id INTEGER NOT NULL,
            username TEXT,
            text TEXT,
            status TEXT DEFAULT 'open',
            assigned_to INTEGER,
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
    """)

    connection.commit()
    connection.close()


# ============================================================
# HELPERS
# ============================================================

def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


def register(message: Message):
    user = message.from_user

    connection = db()

    connection.execute("""
        INSERT INTO users (
            user_id,
            username,
            first_name,
            joined_at
        )
        VALUES (?, ?, ?, ?)

        ON CONFLICT(user_id)
        DO UPDATE SET
            username = excluded.username,
            first_name = excluded.first_name
    """, (
        user.id,
        user.username or "",
        user.first_name or "",
        now()
    ))

    connection.commit()
    connection.close()


async def admins(bot: Bot, text: str):
    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(
                admin_id,
                text,
                parse_mode="HTML"
            )
        except Exception as error:
            logger.warning(
                "Could not notify admin %s: %s",
                admin_id,
                error
            )


async def log_to_chat(bot: Bot, text: str):
    if not LOG_CHAT_ID:
        return

    try:
        await bot.send_message(
            LOG_CHAT_ID,
            text,
            parse_mode="HTML"
        )
    except Exception as error:
        logger.warning(
            "Log chat failed: %s",
            error
        )


def ticket(ticket_type: str, message: Message, text: str) -> int:
    connection = db()

    cursor = connection.execute("""
        INSERT INTO tickets (
            type,
            user_id,
            username,
            text,
            created_at
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        ticket_type,
        message.from_user.id,
        message.from_user.username or "",
        text,
        now()
    ))

    ticket_id = cursor.lastrowid

    connection.commit()
    connection.close()

    return ticket_id


def create_case(message: Message, summary: str, category="community_safety"):
    connection = db()

    cursor = connection.execute(
        "SELECT COALESCE(MAX(id), 0) + 1 FROM cases"
    )

    number = cursor.fetchone()[0]
    case_id = f"CASE-{number:04d}"

    connection.execute("""
        INSERT INTO cases (
            case_id,
            user_id,
            category,
            summary,
            created_at
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        case_id,
        message.from_user.id,
        category,
        summary,
        now()
    ))

    connection.commit()
    connection.close()

    return case_id


def record_action(actor_id, target_id, action, reason=""):
    connection = db()

    connection.execute("""
        INSERT INTO actions (
            actor_id,
            target_id,
            action,
            reason,
            created_at
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        actor_id,
        target_id,
        action,
        reason,
        now()
    ))

    connection.commit()
    connection.close()


# ============================================================
# CHANNEL MANAGEMENT
# ============================================================

def get_channel_info(channel_id):
    connection = db()

    row = connection.execute(
        "SELECT * FROM channels WHERE channel_id=?",
        (channel_id,)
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

    connection.execute("""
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
            channel_name=excluded.channel_name,
            channel_username=excluded.channel_username,
            description=excluded.description,
            last_updated=excluded.last_updated
    """, (
        channel_id,
        channel_name,
        channel_username,
        description,
        added_by,
        now(),
        now()
    ))

    connection.commit()
    connection.close()


def remove_channel_db(channel_id):
    connection = db()

    connection.execute(
        "DELETE FROM channels WHERE channel_id=?",
        (channel_id,)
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


def update_channel_pin(channel_id, message_id, content):
    connection = db()

    connection.execute("""
        UPDATE channels
        SET
            pinned_message_id=?,
            pinned_content=?,
            last_updated=?
        WHERE channel_id=?
    """, (
        message_id,
        content,
        now(),
        channel_id
    ))

    connection.commit()
    connection.close()


def log_channel_action(
    actor_id,
    channel_id,
    action,
    details=""
):
    connection = db()

    connection.execute("""
        INSERT INTO channel_audit (
            actor_id,
            channel_id,
            action,
            details,
            created_at
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        actor_id,
        channel_id,
        action,
        details,
        now()
    ))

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
        ("QNA", QNA)
    ]


# ============================================================
# INLINE MENU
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
        ("🔐 Privacy", "privacy"),
        ("ℹ️ About", "about"),
        ("🆘 Help", "help")
    ]

    for text, callback in buttons:
        builder.button(
            text=text,
            callback_data=callback
        )

    builder.adjust(2)

    return builder.as_markup()


# ============================================================
# START / HELP
# ============================================================

@dp.message(CommandStart())
async def start(message: Message):
    register(message)

    await message.answer(
        """
<b>╳ X17 HIDEOUT</b>

Welcome to the Hideout.

A private community focused on discipline,
awareness, organization, and responsible
digital safety.

Use the buttons below or /help to get started.

<b>Private • Disciplined • Accountable</b>
        """,
        parse_mode="HTML",
        reply_markup=menu()
    )


@dp.message(Command("help"))
async def help_command(message: Message):
    register(message)

    text = """
<b>╳ X17 BOT COMMAND CENTER</b>

<b>COMMUNITY</b>

/start
/help
/motive
/rules
/tos
/qna
/about
/privacy
/praise

<b>SUPPORT</b>

/request
/report
/appeal

<b>ACCOUNT</b>

/id
/userinfo
/ping

<b>STAFF</b>

/stats
/tickets
/cases
/lookup
/actions
/close
/reopen
/assign
/setstatus
/warn
/unwarn
/mute
/unmute
/announce
/broadcast

<b>CHANNEL MANAGEMENT</b>

/add_channel
/remove_channel
/list_channels
/channel_status
/remake_channels
/sync_channels

<b>ADMIN UTILITIES</b>

/export
/purge_db
    """

    await message.answer(
        text,
        parse_mode="HTML"
    )


# ============================================================
# STATIC COMMANDS
# ============================================================

@dp.message(Command("motive"))
async def motive(message: Message):
    register(message)
    await message.answer(MOTIVE, parse_mode="HTML")


@dp.message(Command("rules"))
async def rules(message: Message):
    register(message)
    await message.answer(RULES, parse_mode="HTML")


@dp.message(Command("tos"))
async def tos(message: Message):
    register(message)
    await message.answer(TOS, parse_mode="HTML")


@dp.message(Command("qna"))
async def qna(message: Message):
    register(message)
    await message.answer(QNA, parse_mode="HTML")


@dp.message(Command("privacy"))
async def privacy(message: Message):
    register(message)
    await message.answer(PRIVACY, parse_mode="HTML")


@dp.message(Command("about"))
async def about(message: Message):
    register(message)
    await message.answer(ABOUT, parse_mode="HTML")


@dp.message(Command("id"))
async def get_id(message: Message):
    register(message)

    await message.answer(
        f"Your Telegram ID: "
        f"<code>{message.from_user.id}</code>",
        parse_mode="HTML"
    )


@dp.message(Command("ping"))
async def ping(message: Message):
    await message.answer(
        "╳ X17 systems operational."
    )


# ============================================================
# SUBMISSION PROMPTS
# ============================================================

async def prompt(message: Message, title: str, body: str):
    await message.answer(
        f"""
<b>{title}</b>

{body}

<b>Reply directly to this message with your submission.</b>
        """,
        parse_mode="HTML"
    )


@dp.message(Command("request"))
async def request_command(message: Message):
    register(message)

    await prompt(
        message,
        "📥 X17 REQUEST",
        "Tell staff what you need help with. "
        "Do not send passwords, financial information, "
        "addresses, or unnecessary private information."
    )


@dp.message(Command("report"))
async def report_command(message: Message):
    register(message)

    await prompt(
        message,
        "🚨 X17 SAFETY REPORT",
        "Describe what happened, when it happened, "
        "where it happened, and provide relevant "
        "non-sensitive evidence or links."
    )


@dp.message(Command("appeal"))
async def appeal_command(message: Message):
    register(message)

    await prompt(
        message,
        "⚖️ X17 APPEAL",
        "Explain the moderation decision and why "
        "you believe it should be reconsidered."
    )


@dp.message(Command("praise"))
async def praise_command(message: Message):
    register(message)

    await prompt(
        message,
        "🏆 X17 PRAISE",
        "Name the member and explain the positive "
        "contribution you want staff to recognize."
    )


# ============================================================
# REPLY HANDLER
# ============================================================

@dp.message(F.reply_to_message, F.text)
async def reply_handler(message: Message):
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
            f"Request <b>REQ-{number:04d}</b> received.",
            parse_mode="HTML"
        )

        await admins(
            message.bot,
            f"""
📥 <b>REQ-{number:04d}</b>

From:
<code>{message.from_user.id}</code>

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
🚨 <b>Report received.</b>

Ticket: <b>REP-{number:04d}</b>
Case: <b>{case_id}</b>

Staff will review the information.
            """,
            parse_mode="HTML"
        )

        await admins(
            message.bot,
            f"""
🚨 <b>{case_id}</b>

Ticket:
REP-{number:04d}

Reporter:
<code>{message.from_user.id}</code>

{escape(text)}
            """
        )

        await log_to_chat(
            message.bot,
            f"""
🚨 <b>New X17 Report</b>

Case: {case_id}
Ticket: REP-{number:04d}
User: <code>{message.from_user.id}</code>
            """
        )

    elif "X17 APPEAL" in original:
        number = ticket(
            "appeal",
            message,
            text
        )

        await message.answer(
            f"Appeal <b>APL-{number:04d}</b> received.",
            parse_mode="HTML"
        )

        await admins(
            message.bot,
            f"""
⚖️ <b>APL-{number:04d}</b>

From:
<code>{message.from_user.id}</code>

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
            f"🏆 Praise <b>PR-{number:04d}</b> recorded.",
            parse_mode="HTML"
        )


# ============================================================
# USER INFO
# ============================================================

@dp.message(Command("userinfo"))
async def userinfo(message: Message):
    register(message)

    target_id = message.from_user.id

    if is_admin(message.from_user.id):
        parts = message.text.split()

        if len(parts) >= 2 and parts[1].isdigit():
            target_id = int(parts[1])

    connection = db()

    user = connection.execute(
        "SELECT * FROM users WHERE user_id=?",
        (target_id,)
    ).fetchone()

    connection.close()

    if not user:
        await message.answer("User not found.")
        return

    username = (
        f"@{escape(user['username'])}"
        if user["username"]
        else "None"
    )

    await message.answer(
        f"""
<b>╳ USER INFORMATION</b>

ID:
<code>{user['user_id']}</code>

Username:
{username}

First Name:
{escape(user['first_name'] or 'None')}

Warnings:
{user['warnings']}

Muted:
{'Yes' if user['muted'] else 'No'}

Joined:
{escape(user['joined_at'] or 'Unknown')}
        """,
        parse_mode="HTML"
    )


# ============================================================
# STAFF STATS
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

    tickets_open = connection.execute(
        "SELECT COUNT(*) FROM tickets WHERE status='open'"
    ).fetchone()[0]

    cases_total = connection.execute(
        "SELECT COUNT(*) FROM cases"
    ).fetchone()[0]

    cases_open = connection.execute(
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

Members: {members}

Tickets:
• Total: {tickets_total}
• Open: {tickets_open}

Cases:
• Total: {cases_total}
• Open: {cases_open}

Warnings: {warnings}
Muted Users: {muted}
        """,
        parse_mode="HTML"
    )


# ============================================================
# TICKETS
# ============================================================

@dp.message(Command("tickets"))
async def tickets(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    connection = db()

    rows = connection.execute("""
        SELECT id, type, user_id, status, assigned_to
        FROM tickets
        ORDER BY id DESC
        LIMIT 20
    """).fetchall()

    connection.close()

    if not rows:
        return await message.answer("No tickets found.")

    lines = []

    for row in rows:
        assigned = row["assigned_to"] or "unassigned"

        lines.append(
            f"#{row['id']:04d} • "
            f"{escape(row['type'])} • "
            f"{escape(row['status'])} • "
            f"<code>{row['user_id']}</code> • "
            f"{assigned}"
        )

    await message.answer(
        "<b>╳ RECENT TICKETS</b>\n\n"
        + "\n".join(lines),
        parse_mode="HTML"
    )


# ============================================================
# CASES
# ============================================================

@dp.message(Command("cases"))
async def cases_command(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    connection = db()

    rows = connection.execute("""
        SELECT case_id, category, status, user_id, assigned_to
        FROM cases
        ORDER BY id DESC
        LIMIT 20
    """).fetchall()

    connection.close()

    if not rows:
        return await message.answer("No cases found.")

    lines = []

    for row in rows:
        assigned = row["assigned_to"] or "unassigned"

        lines.append(
            f"<b>{escape(row['case_id'])}</b> • "
            f"{escape(row['category'])} • "
            f"{escape(row['status'])}\n"
            f"User: <code>{row['user_id']}</code> • "
            f"Assigned: {assigned}"
        )

    await message.answer(
        "<b>╳ X17 CASE REGISTER</b>\n\n"
        + "\n\n".join(lines),
        parse_mode="HTML"
    )


# ============================================================
# CLOSE / REOPEN
# ============================================================

@dp.message(Command("close"))
async def close_ticket(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split()

    if len(parts) < 2 or not parts[1].isdigit():
        return await message.answer(
            "Usage: /close TICKET_ID"
        )

    ticket_id = int(parts[1])

    connection = db()

    cursor = connection.execute("""
        UPDATE tickets
        SET status='closed',
            closed_at=?
        WHERE id=?
    """, (
        now(),
        ticket_id
    ))

    connection.commit()
    connection.close()

    record_action(
        message.from_user.id,
        0,
        "close_ticket",
        f"Ticket #{ticket_id}"
    )

    if cursor.rowcount == 0:
        return await message.answer("Ticket not found.")

    await message.answer(
        f"Ticket #{ticket_id:04d} closed."
    )


@dp.message(Command("reopen"))
async def reopen_ticket(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split()

    if len(parts) < 2 or not parts[1].isdigit():
        return await message.answer(
            "Usage: /reopen TICKET_ID"
        )

    ticket_id = int(parts[1])

    connection = db()

    cursor = connection.execute("""
        UPDATE tickets
        SET status='open',
            closed_at=NULL
        WHERE id=?
    """, (
        ticket_id,
    ))

    connection.commit()
    connection.close()

    if cursor.rowcount == 0:
        return await message.answer("Ticket not found.")

    record_action(
        message.from_user.id,
        0,
        "reopen_ticket",
        f"Ticket #{ticket_id}"
    )

    await message.answer(
        f"Ticket #{ticket_id:04d} reopened."
    )


# ============================================================
# WARNINGS
# ============================================================

@dp.message(Command("warn"))
async def warn(message: Message):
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

    cursor = connection.execute("""
        UPDATE users
        SET warnings=warnings+1
        WHERE user_id=?
    """, (
        target,
    ))

    connection.commit()
    connection.close()

    if cursor.rowcount == 0:
        return await message.answer(
            "User is not registered."
        )

    record_action(
        message.from_user.id,
        target,
        "warn",
        reason
    )

    await message.answer(
        f"""
Warning recorded.

User:
<code>{target}</code>

Reason:
{escape(reason)}
        """,
        parse_mode="HTML"
    )


@dp.message(Command("unwarn"))
async def unwarn(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split()

    if len(parts) < 2 or not parts[1].isdigit():
        return await message.answer(
            "Usage: /unwarn USER_ID"
        )

    target = int(parts[1])

    connection = db()

    connection.execute("""
        UPDATE users
        SET warnings=MAX(warnings-1, 0)
        WHERE user_id=?
    """, (
        target,
    ))

    connection.commit()
    connection.close()

    record_action(
        message.from_user.id,
        target,
        "unwarn"
    )

    await message.answer(
        f"Warning count reduced for <code>{target}</code>.",
        parse_mode="HTML"
    )


# ============================================================
# MUTE
# ============================================================

@dp.message(Command("mute"))
async def mute(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split(maxsplit=2)

    if len(parts) < 2 or not parts[1].isdigit():
        return await message.answer(
            "Usage: /mute USER_ID [reason]"
        )

    target = int(parts[1])
    reason = parts[2] if len(parts) > 2 else "No reason provided"

    connection = db()

    cursor = connection.execute("""
        UPDATE users
        SET muted=1
        WHERE user_id=?
    """, (
        target,
    ))

    connection.commit()
    connection.close()

    if cursor.rowcount == 0:
        return await message.answer(
            "User is not registered."
        )

    record_action(
        message.from_user.id,
        target,
        "mute",
        reason
    )

    await message.answer(
        f"User <code>{target}</code> marked as muted.",
        parse_mode="HTML"
    )


@dp.message(Command("unmute"))
async def unmute(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split()

    if len(parts) < 2 or not parts[1].isdigit():
        return await message.answer(
            "Usage: /unmute USER_ID"
        )

    target = int(parts[1])

    connection = db()

    connection.execute("""
        UPDATE users
        SET muted=0
        WHERE user_id=?
    """, (
        target,
    ))

    connection.commit()
    connection.close()

    record_action(
        message.from_user.id,
        target,
        "unmute"
    )

    await message.answer(
        f"Muted flag cleared for <code>{target}</code>.",
        parse_mode="HTML"
    )


# ============================================================
# LOOKUP
# ============================================================

@dp.message(Command("lookup"))
async def lookup(message: Message):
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
        "SELECT * FROM users WHERE user_id=?",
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

Warnings:
{user['warnings']}

Muted:
{'Yes' if user['muted'] else 'No'}

Joined:
{escape(user['joined_at'] or 'Unknown')}
        """,
        parse_mode="HTML"
    )


# ============================================================
# ACTION HISTORY
# ============================================================

@dp.message(Command("actions"))
async def actions(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split()

    if len(parts) < 2 or not parts[1].isdigit():
        return await message.answer(
            "Usage: /actions USER_ID"
        )

    target = int(parts[1])

    connection = db()

    rows = connection.execute("""
        SELECT actor_id, action, reason, created_at
        FROM actions
        WHERE target_id=?
        ORDER BY id DESC
        LIMIT 20
    """, (
        target,
    )).fetchall()

    connection.close()

    if not rows:
        return await message.answer(
            "No recorded actions."
        )

    lines = []

    for row in rows:
        lines.append(
            f"<b>{escape(row['action'])}</b>\n"
            f"Actor: <code>{row['actor_id']}</code>\n"
            f"Reason: {escape(row['reason'] or 'None')}\n"
            f"Time: {escape(row['created_at'])}"
        )

    await message.answer(
        "<b>╳ ACTION HISTORY</b>\n\n"
        + "\n\n".join(lines),
        parse_mode="HTML"
    )


# ============================================================
# ASSIGN TICKET
# ============================================================

@dp.message(Command("assign"))
async def assign(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split()

    if len(parts) < 3:
        return await message.answer(
            "Usage: /assign TICKET_ID STAFF_ID"
        )

    if not parts[1].isdigit() or not parts[2].isdigit():
        return await message.answer(
            "Ticket ID and Staff ID must be numbers."
        )

    ticket_id = int(parts[1])
    staff_id = int(parts[2])

    connection = db()

    cursor = connection.execute("""
        UPDATE tickets
        SET assigned_to=?
        WHERE id=?
    """, (
        staff_id,
        ticket_id
    ))

    connection.commit()
    connection.close()

    if cursor.rowcount == 0:
        return await message.answer(
            "Ticket not found."
        )

    record_action(
        message.from_user.id,
        staff_id,
        "assign_ticket",
        f"Ticket #{ticket_id}"
    )

    await message.answer(
        f"Ticket #{ticket_id:04d} assigned to <code>{staff_id}</code>.",
        parse_mode="HTML"
    )


# ============================================================
# SET STATUS
# ============================================================

@dp.message(Command("setstatus"))
async def setstatus(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split()

    if len(parts) < 3:
        return await message.answer(
            "Usage: /setstatus TICKET_ID STATUS"
        )

    if not parts[1].isdigit():
        return await message.answer(
            "Invalid ticket ID."
        )

    allowed = {
        "open",
        "closed",
        "pending",
        "review",
        "escalated"
    }

    status = parts[2].lower()

    if status not in allowed:
        return await message.answer(
            "Allowed statuses: "
            + ", ".join(sorted(allowed))
        )

    ticket_id = int(parts[1])

    connection = db()

    cursor = connection.execute("""
        UPDATE tickets
        SET status=?
        WHERE id=?
    """, (
        status,
        ticket_id
    ))

    connection.commit()
    connection.close()

    if cursor.rowcount == 0:
        return await message.answer(
            "Ticket not found."
        )

    await message.answer(
        f"Ticket #{ticket_id:04d} status set to <b>{status}</b>.",
        parse_mode="HTML"
    )


# ============================================================
# ANNOUNCE
# ============================================================

@dp.message(Command("announce"))
async def announce(message: Message):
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
# BROADCAST
# ============================================================

@dp.message(Command("broadcast"))
async def broadcast(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split(maxsplit=1)

    if len(parts) < 2:
        return await message.answer(
            "Usage: /broadcast MESSAGE"
        )

    text = escape(parts[1])

    connection = db()

    users = connection.execute(
        "SELECT user_id FROM users"
    ).fetchall()

    connection.close()

    sent = 0
    failed = 0

    for row in users:
        try:
            await message.bot.send_message(
                row["user_id"],
                f"""
<b>╳ X17 BROADCAST</b>

{text}
                """,
                parse_mode="HTML"
            )

            sent += 1

            await asyncio.sleep(0.05)

        except Exception:
            failed += 1

    await message.answer(
        f"""
<b>Broadcast complete.</b>

Delivered: {sent}
Failed: {failed}
        """,
        parse_mode="HTML"
    )


# ============================================================
# CHANNEL ADD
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
Channel <code>{channel_id}</code> added.

Name:
<b>{escape(channel_name)}</b>

Username:
@{escape(username) if username else 'none'}
        """,
        parse_mode="HTML"
    )


# ============================================================
# CHANNEL REMOVE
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
            "Channel is not being tracked."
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
# LIST CHANNELS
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
        parse_mode="HTML"
    )


# ============================================================
# CHANNEL STATUS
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
            f"<b>{escape(row['channel_name'] or 'Unnamed')}</b>\n"
            f"ID: <code>{row['channel_id']}</code>\n"
            f"Pinned Message: {pin}\n"
            f"Last Updated: "
            f"{escape(row['last_updated'] or 'never')}"
        )

    await message.answer(
        "<b>╳ CHANNEL STATUS</b>\n\n"
        + "\n\n".join(lines),
        parse_mode="HTML"
    )


# ============================================================
# REMAKE CHANNELS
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
# SYNC CHANNELS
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
            pin_id = row["pinned_message_id"]

            if pin_id:
                try:
                    await message.bot.edit_message_text(
                        chat_id=channel_id,
                        message_id=pin_id,
                        text=content,
                        parse_mode="HTML"
                    )

                    update_channel_pin(
                        channel_id,
                        pin_id,
                        content
                    )

                    results.append(
                        f"✅ {escape(row['channel_name'] or str(channel_id))} "
                        f"(updated)"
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
                f"✅ {escape(row['channel_name'] or str(channel_id))} "
                f"(recreated)"
            )

        except Exception as error:
            log_channel_action(
                message.from_user.id,
                channel_id,
                "sync_channels",
                f"failed: {error}"
            )

            results.append(
                f"❌ {escape(row['channel_name'] or str(channel_id))}"
            )

    await message.answer(
        "<b>╳ SYNC CHANNELS</b>\n\n"
        + "\n".join(results),
        parse_mode="HTML"
    )


# ============================================================
# EXPORT
# ============================================================

@dp.message(Command("export"))
async def export_data(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    connection = db()

    users = connection.execute(
        "SELECT * FROM users ORDER BY user_id"
    ).fetchall()

    connection.close()

    output = io.StringIO()

    writer = csv.writer(output)

    writer.writerow([
        "user_id",
        "username",
        "first_name",
        "joined_at",
        "warnings",
        "muted"
    ])

    for user in users:
        writer.writerow([
            user["user_id"],
            user["username"],
            user["first_name"],
            user["joined_at"],
            user["warnings"],
            user["muted"]
        ])

    data = output.getvalue().encode("utf-8")

    file = BufferedInputFile(
        data,
        filename="x17_users.csv"
    )

    await message.answer_document(
        file,
        caption="╳ X17 user database export."
    )


# ============================================================
# PURGE
# ============================================================

@dp.message(Command("purge_db"))
async def purge_db(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Staff only.")

    parts = message.text.split()

    if len(parts) < 2 or parts[1].upper() != "CONFIRM":
        return await message.answer(
            "This removes moderation records.\n\n"
            "Use /purge_db CONFIRM if you actually intend "
            "to clear tickets and cases."
        )

    connection = db()

    connection.execute("DELETE FROM tickets")
    connection.execute("DELETE FROM cases")
    connection.execute("DELETE FROM actions")

    connection.commit()
    connection.close()

    await message.answer(
        "Moderation tickets, cases, and action history cleared."
    )


# ============================================================
# CALLBACK BUTTONS
# ============================================================

@dp.callback_query()
async def buttons(callback: CallbackQuery):
    data = callback.data

    if not callback.message:
        await callback.answer()
        return

    if data == "rules":
        await callback.message.answer(
            RULES,
            parse_mode="HTML"
        )

    elif data == "motive":
        await callback.message.answer(
            MOTIVE,
            parse_mode="HTML"
        )

    elif data == "tos":
        await callback.message.answer(
            TOS,
            parse_mode="HTML"
        )

    elif data == "qna":
        await callback.message.answer(
            QNA,
            parse_mode="HTML"
        )

    elif data == "privacy":
        await callback.message.answer(
            PRIVACY,
            parse_mode="HTML"
        )

    elif data == "about":
        await callback.message.answer(
            ABOUT,
            parse_mode="HTML"
        )

    elif data == "help":
        await help_command(callback.message)

    elif data == "request":
        await prompt(
            callback.message,
            "📥 X17 REQUEST",
            "Tell staff what you need help with."
        )

    elif data == "report":
        await prompt(
            callback.message,
            "🚨 X17 SAFETY REPORT",
            "Describe the issue factually and include "
            "only relevant evidence."
        )

    elif data == "appeal":
        await prompt(
            callback.message,
            "⚖️ X17 APPEAL",
            "Explain the moderation decision and why "
            "you believe it should be reconsidered."
        )

    elif data == "praise":
        await prompt(
            callback.message,
            "🏆 X17 PRAISE",
            "Explain who you want to recognize and why."
        )

    await callback.answer()


# ============================================================
# ERROR HANDLER
# ============================================================

@dp.errors()
async def global_error(event):
    logger.exception(
        "Unhandled bot error: %s",
        event.exception
    )


# ============================================================
# MAIN
# ============================================================

async def main():
    if not TOKEN:
        raise RuntimeError(
            "BOT_TOKEN is missing from your .env file."
        )

    init_db()

    bot = Bot(
        token=TOKEN
    )

    logger.info("Starting X17 Hideout bot...")

    try:
        await dp.start_polling(
            bot,
            allowed_updates=dp.resolve_used_update_types()
        )

    finally:
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("X17 bot stopped.")
