import asyncio
import os
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message
from aiogram.enums import ParseMode
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_IDS = {
    int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",")
    if x.strip().isdigit()
}

dp = Dispatcher()

WELCOME = """<b>◈ X17's Hideout</b>

Welcome. This bot handles community requests, reports, Q&A, and staff routing.

Use:
<b>/help</b> — command list
<b>/report</b> — report harmful or abusive behavior
<b>/request</b> — submit a community request
<b>/qna</b> — ask a question
<b>/motive</b> — read the project's mission
"""

MOTIVE = """<b>◈ PROJECT MOTIVE</b>

This project exists to protect its community and keep online spaces safer.

<b>Core principles</b>
• Evidence before conclusions.
• No harassment or retaliation.
• No doxxing, threats, swatting, DDoS, or unauthorized access.
• Do not publish private information.
• Respond proportionally and prioritize de-escalation.
• Use platform reporting tools and appropriate authorities when a serious threat exists.

<b>Goal</b>
Protect people, document legitimate concerns, and restore a safe community environment — not punish, expose, or attack people.
"""

RULES = """<b>◈ COMMUNITY RULES</b>

1. No doxxing or sharing private information.
2. No threats, swatting, DDoS, hacking, or attempts to disrupt services.
3. No targeted harassment or brigading.
4. Do not impersonate staff or authorities.
5. Keep reports factual and evidence-based.
6. Do not post sensitive personal information in public topics.
7. Staff decisions should be documented and reviewable.
8. When in doubt, de-escalate and ask staff.
"""

@dp.message(CommandStart())
async def start(message: Message):
    await message.answer(WELCOME, parse_mode=ParseMode.HTML)

@dp.message(Command("help"))
async def help_cmd(message: Message):
    await message.answer(
        "<b>Commands</b>\n\n"
        "/report — submit a safety/community report\n"
        "/request — submit a request\n"
        "/qna — ask a question\n"
        "/motive — project mission\n"
        "/rules — community rules\n"
        "/announce — staff-only announcement",
        parse_mode=ParseMode.HTML
    )

@dp.message(Command("motive"))
async def motive(message: Message):
    await message.answer(MOTIVE, parse_mode=ParseMode.HTML)

@dp.message(Command("rules"))
async def rules(message: Message):
    await message.answer(RULES, parse_mode=ParseMode.HTML)

@dp.message(Command("report"))
async def report(message: Message):
    await message.answer(
        "<b>Safety Report</b>\n\n"
        "Reply to this message with:\n"
        "• What happened\n"
        "• When it happened\n"
        "• Where it happened\n"
        "• Any non-sensitive evidence or message links\n\n"
        "Do not send addresses, phone numbers, passwords, financial information, or other private data.",
        parse_mode=ParseMode.HTML
    )

@dp.message(Command("request"))
async def request(message: Message):
    await message.answer(
        "<b>Community Request</b>\n\n"
        "Reply with what you need and why. Staff can review it and route it to the appropriate topic.",
        parse_mode=ParseMode.HTML
    )

@dp.message(Command("qna"))
async def qna(message: Message):
    await message.answer(
        "<b>Q&A</b>\n\n"
        "Send your question in your next message. Staff can answer or route it to the appropriate discussion topic.",
        parse_mode=ParseMode.HTML
    )

@dp.message(Command("announce"))
async def announce(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("You do not have permission to use this command.")
        return
    await message.answer(
        "Staff announcement mode enabled.\n"
        "Send the announcement as your next message and configure the destination chat/topic ID in the project settings."
    )

@dp.message(F.text)
async def fallback(message: Message):
    await message.answer(
        "Use /help to see available options. For a safety concern, use /report."
    )

async def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN is missing from .env")
    bot = Bot(TOKEN)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
