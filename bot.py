import asyncio, os, sqlite3, logging
from datetime import datetime, timezone
from html import escape
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv

load_dotenv()
TOKEN=os.getenv("BOT_TOKEN","")
ADMIN_IDS={int(x) for x in os.getenv("ADMIN_IDS","").split(",") if x.strip().isdigit()}
LOG_CHAT_ID=int(os.getenv("LOG_CHAT_ID","0") or 0)
DB_PATH=os.getenv("DB_PATH","x17.db")
dp=Dispatcher()
logging.basicConfig(level=logging.INFO)

MOTIVE="""<b>╳ X17 HIDEOUT — MOTIVE</b>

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

RULES="""<b>╳ X17 HIDEOUT — RULES</b>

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

TOS="""<b>╳ X17 HIDEOUT — TERMS</b>

By participating in X17, you agree to follow the community rules and respect member privacy and safety.

X17 is not a place for retaliation, vigilantism, harassment, exposure of private information, unauthorized access, service disruption, or coordinated abuse.

Reports may be reviewed by authorized staff. Submit only information reasonably necessary to explain an incident.

Staff may restrict, suspend, or remove access when necessary to protect the community. Appeals are available through /appeal."""

QNA="""<b>╳ X17 — Q&A</b>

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

def db():
    c=sqlite3.connect(DB_PATH); c.row_factory=sqlite3.Row; return c

def init_db():
    c=db()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(user_id INTEGER PRIMARY KEY,username TEXT,first_name TEXT,joined_at TEXT,warnings INTEGER DEFAULT 0,muted INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY AUTOINCREMENT,type TEXT,user_id INTEGER,username TEXT,text TEXT,status TEXT DEFAULT 'open',created_at TEXT,closed_at TEXT);
    CREATE TABLE IF NOT EXISTS cases(id INTEGER PRIMARY KEY AUTOINCREMENT,case_id TEXT UNIQUE,user_id INTEGER,category TEXT,summary TEXT,status TEXT DEFAULT 'open',assigned_to INTEGER,created_at TEXT,closed_at TEXT);
    CREATE TABLE IF NOT EXISTS actions(id INTEGER PRIMARY KEY AUTOINCREMENT,actor_id INTEGER,target_id INTEGER,action TEXT,reason TEXT,created_at TEXT);
    CREATE TABLE IF NOT EXISTS channels(channel_id INTEGER PRIMARY KEY,channel_name TEXT,channel_username TEXT,description TEXT,pinned_message_id INTEGER,pinned_content TEXT,added_by INTEGER,created_at TEXT,last_updated TEXT);
    CREATE TABLE IF NOT EXISTS channel_audit(id INTEGER PRIMARY KEY AUTOINCREMENT,actor_id INTEGER,channel_id INTEGER,action TEXT,details TEXT,created_at TEXT);
    \"\"\"); c.commit(); c.close()

def admin(uid): return uid in ADMIN_IDS

def register(m):
    u=m.from_user
    c=db()
    c.execute("""INSERT INTO users VALUES(?,?,?,?,0,0)
    ON CONFLICT(user_id) DO UPDATE SET username=excluded.username,first_name=excluded.first_name""",
    (u.id,u.username or "",u.first_name or "",datetime.now(timezone.utc).isoformat()))
    c.commit(); c.close()

def ticket(kind,m,text):
    c=db(); cur=c.execute("INSERT INTO tickets(type,user_id,username,text,created_at) VALUES(?,?,?,?,?)",
    (kind,m.from_user.id,m.from_user.username or "",text,datetime.now(timezone.utc).isoformat()))
    n=cur.lastrowid; c.commit(); c.close(); return n

def case(m,summary):
    c=db(); n=c.execute("SELECT COALESCE(MAX(id),0)+1 FROM cases").fetchone()[0]; cid=f"CASE-{n:04d}"
    c.execute("INSERT INTO cases(case_id,user_id,category,summary,created_at) VALUES(?,?,?,?,?)",
    (cid,m.from_user.id,"community_safety",summary,datetime.now(timezone.utc).isoformat()))
    c.commit(); c.close(); return cid

async def admins(bot,text):
    for uid in ADMIN_IDS:
        try: await bot.send_message(uid,text,parse_mode="HTML")
        except Exception: pass

def log_channel_action(actor_id,channel_id,action,details=""):
    c=db()
    c.execute("INSERT INTO channel_audit(actor_id,channel_id,action,details,created_at) VALUES(?,?,?,?,?)",
    (actor_id,channel_id,action,details,datetime.now(timezone.utc).isoformat()))
    c.commit(); c.close()

def get_channel_info(channel_id):
    c=db(); row=c.execute("SELECT * FROM channels WHERE channel_id=?",(channel_id,)).fetchone(); c.close()
    return row

def add_channel(channel_id,channel_name,channel_username,added_by,description=""):
    c=db()
    c.execute("""INSERT INTO channels(channel_id,channel_name,channel_username,description,added_by,created_at,last_updated)
    VALUES(?,?,?,?,?,?,?)
    ON CONFLICT(channel_id) DO UPDATE SET channel_name=excluded.channel_name,channel_username=excluded.channel_username""",
    (channel_id,channel_name,channel_username,description,added_by,datetime.now(timezone.utc).isoformat(),datetime.now(timezone.utc).isoformat()))
    c.commit(); c.close()

def remove_channel_db(channel_id):
    c=db(); c.execute("DELETE FROM channels WHERE channel_id=?",(channel_id,)); c.commit(); c.close()

def list_channels_db():
    c=db(); rows=c.execute("SELECT * FROM channels ORDER BY channel_id").fetchall(); c.close()
    return rows

def update_channel_pin(channel_id,message_id,content):
    c=db()
    c.execute("UPDATE channels SET pinned_message_id=?,pinned_content=?,last_updated=? WHERE channel_id=?",
    (message_id,content,datetime.now(timezone.utc).isoformat(),channel_id))
    c.commit(); c.close()

async def pin_to_channel(bot,channel_id,text):
    msg=await bot.send_message(channel_id,text,parse_mode="HTML")
    await bot.pin_chat_message(channel_id,msg.message_id,disable_notification=True)
    return msg.message_id

async def unpin_channel(bot,channel_id):
    info=get_channel_info(channel_id)
    if info and info["pinned_message_id"]:
        try: await bot.unpin_chat_message(channel_id,info["pinned_message_id"])
        except Exception: pass
    else:
        try: await bot.unpin_chat_message(channel_id)
        except Exception: pass

def channel_standard_content():
    return [("MOTIVE",MOTIVE),("RULES",RULES),("TOS",TOS),("QNA",QNA)]

def menu():
    b=InlineKeyboardBuilder()
    for text,data in [("📜 Rules","rules"),("🎯 Motive","motive"),("⚖️ TOS","tos"),("❓ Q&A","qna"),
                      ("📥 Request","request"),("🚨 Report","report"),("⚖️ Appeal","appeal"),("🏆 Praise","praise")]:
        b.button(text=text,callback_data=data)
    b.adjust(2); return b.as_markup()

@dp.message(CommandStart())
async def start(m):
    register(m); await m.answer("""<b>╳ X17 HIDEOUT</b>

Welcome to the Hideout.

Use /help for commands.

<b>Private • Loyal • Disciplined</b>""",parse_mode="HTML",reply_markup=menu())

@dp.message(Command("help"))
async def help_(m):
    await m.answer("""<b>╳ X17 BOT</b>

<b>Community</b>
/motive /rules /tos /qna /praise

<b>Support</b>
/request /report /appeal

<b>Staff</b>
/stats /tickets /cases /close /warn /unwarn /mute /unmute /lookup /announce /broadcast
/add_channel /remove_channel /channel_status /remake_channels /sync_channels /list_channels

/id — your Telegram ID
/ping — bot status""",parse_mode="HTML")

for cmd,text in [("motive",MOTIVE),("rules",RULES),("tos",TOS),("qna",QNA)]:
    async def handler(m, t=text):
        register(m); await m.answer(t,parse_mode="HTML")
    dp.message.register(handler,Command(cmd))

async def prompt(m,title,body):
    await m.answer(f"<b>{title}</b>\n\n{body}\n\nReply to this message with your submission.",parse_mode="HTML")

@dp.message(Command("request"))
async def request(m):
    register(m); await prompt(m,"📥 X17 REQUEST","Tell us what you need help with. Do not send passwords, addresses, financial data, or unnecessary personal information.")

@dp.message(Command("report"))
async def report(m):
    register(m); await prompt(m,"🚨 X17 SAFETY REPORT","Describe what happened, when/where it happened, and provide non-sensitive evidence or message links. Do not investigate, expose, or retaliate against anyone.")

@dp.message(Command("appeal"))
async def appeal(m):
    register(m); await prompt(m,"⚖️ X17 APPEAL","Explain the moderation decision and why you believe it should be reconsidered.")

@dp.message(Command("praise"))
async def praise(m):
    register(m); await prompt(m,"🏆 X17 PRAISE","Name the member and explain the positive contribution.")

@dp.message(F.reply_to_message,F.text)
async def replies(m):
    o=m.reply_to_message.text or ""; text=m.text.strip(); register(m)
    if "X17 REQUEST" in o:
        n=ticket("request",m,text); await m.answer(f"Request <b>REQ-{n:04d}</b> received.",parse_mode="HTML")
        await admins(m.bot,f"📥 <b>REQ-{n:04d}</b> from <code>{m.from_user.id}</code>\n{escape(text)}")
    elif "SAFETY REPORT" in o:
        n=ticket("report",m,text); cid=case(m,text)
        await m.answer(f"🚨 Report received.\nTicket: <b>REP-{n:04d}</b>\nCase: <b>{cid}</b>\nStaff will review it.",parse_mode="HTML")
        await admins(m.bot,f"🚨 <b>{cid}</b>\nTicket REP-{n:04d}\nFrom <code>{m.from_user.id}</code>\n\n{escape(text)}")
    elif "APPEAL" in o:
        n=ticket("appeal",m,text); await m.answer(f"Appeal <b>APL-{n:04d}</b> received.",parse_mode="HTML")
        await admins(m.bot,f"⚖️ <b>APL-{n:04d}</b>\nFrom <code>{m.from_user.id}</code>\n\n{escape(text)}")
    elif "PRAISE" in o:
        n=ticket("praise",m,text); await m.answer(f"🏆 Praise <b>PR-{n:04d}</b> recorded.")

@dp.message(Command("id"))
async def id_(m): await m.answer(f"Your Telegram ID: <code>{m.from_user.id}</code>",parse_mode="HTML")

@dp.message(Command("ping"))
async def ping(m): await m.answer("╳ X17 systems online.")

@dp.message(Command("stats"))
async def stats(m):
    if not admin(m.from_user.id): return await m.answer("Staff only.")
    c=db(); vals=[c.execute(q).fetchone()[0] for q in
        ("SELECT COUNT(*) FROM users","SELECT COUNT(*) FROM tickets","SELECT COUNT(*) FROM tickets WHERE status='open'",
         "SELECT COUNT(*) FROM cases","SELECT COUNT(*) FROM cases WHERE status='open'")]
    c.close()
    await m.answer(f"<b>╳ X17 STATISTICS</b>\n\nMembers: {vals[0]}\nTickets: {vals[1]}\nOpen tickets: {vals[2]}\nCases: {vals[3]}\nOpen cases: {vals[4]}",parse_mode="HTML")

@dp.message(Command("tickets"))
async def tickets(m):
    if not admin(m.from_user.id): return await m.answer("Staff only.")
    c=db(); rows=c.execute("SELECT id,type,user_id,status FROM tickets ORDER BY id DESC LIMIT 15").fetchall(); c.close()
    await m.answer("<b>╳ RECENT TICKETS</b>\n\n" + ("\n".join(f"#{r['id']:04d} • {r['type']} • {r['status']} • <code>{r['user_id']}</code>" for r in rows) or "None"),parse_mode="HTML")

@dp.message(Command("cases"))
async def cases(m):
    if not admin(m.from_user.id): return await m.answer("Staff only.")
    c=db(); rows=c.execute("SELECT case_id,category,status,user_id FROM cases ORDER BY id DESC LIMIT 15").fetchall(); c.close()
    await m.answer("<b>╳ RECENT CASES</b>\n\n" + ("\n".join(f"<b>{r['case_id']}</b> • {r['category']} • {r['status']} • <code>{r['user_id']}</code>" for r in rows) or "None"),parse_mode="HTML")

@dp.message(Command("close"))
async def close(m):
    if not admin(m.from_user.id): return await m.answer("Staff only.")
    p=m.text.split(maxsplit=1)
    if len(p)<2 or not p[1].isdigit(): return await m.answer("Usage: /close TICKET_ID")
    c=db(); c.execute("UPDATE tickets SET status='closed',closed_at=? WHERE id=?",(datetime.now(timezone.utc).isoformat(),int(p[1]))); c.commit(); c.close()
    await m.answer(f"Ticket #{int(p[1]):04d} closed.")

@dp.message(Command("warn"))
async def warn(m):
    if not admin(m.from_user.id): return await m.answer("Staff only.")
    p=m.text.split(maxsplit=2)
    if len(p)<2 or not p[1].isdigit(): return await m.answer("Usage: /warn USER_ID [reason]")
    target=int(p[1]); reason=p[2] if len(p)>2 else "No reason"
    c=db(); c.execute("UPDATE users SET warnings=warnings+1 WHERE user_id=?",(target,)); c.execute("INSERT INTO actions(actor_id,target_id,action,reason,created_at) VALUES(?,?,?,?,?)",(m.from_user.id,target,"warn",reason,datetime.now(timezone.utc).isoformat())); c.commit(); c.close()
    await m.answer(f"Warning recorded for <code>{target}</code>.",parse_mode="HTML")

@dp.message(Command("unwarn"))
async def unwarn(m):
    if not admin(m.from_user.id): return await m.answer("Staff only.")
    p=m.text.split()
    if len(p)<2 or not p[1].isdigit(): return await m.answer("Usage: /unwarn USER_ID")
    c=db(); c.execute("UPDATE users SET warnings=MAX(warnings-1,0) WHERE user_id=?",(int(p[1]),)); c.commit(); c.close(); await m.answer("Warning reduced.")

@dp.message(Command("mute"))
async def mute(m):
    if not admin(m.from_user.id): return await m.answer("Staff only.")
    p=m.text.split(maxsplit=2)
    if len(p)<2 or not p[1].isdigit(): return await m.answer("Usage: /mute USER_ID [reason]")
    c=db(); c.execute("UPDATE users SET muted=1 WHERE user_id=?",(int(p[1]),)); c.commit(); c.close(); await m.answer("Muted flag recorded.")

@dp.message(Command("unmute"))
async def unmute(m):
    if not admin(m.from_user.id): return await m.answer("Staff only.")
    p=m.text.split()
    if len(p)<2 or not p[1].isdigit(): return await m.answer("Usage: /unmute USER_ID")
    c=db(); c.execute("UPDATE users SET muted=0 WHERE user_id=?",(int(p[1]),)); c.commit(); c.close(); await m.answer("Muted flag cleared.")

@dp.message(Command("lookup"))
async def lookup(m):
    if not admin(m.from_user.id): return await m.answer("Staff only.")
    p=m.text.split()
    if len(p)<2 or not p[1].isdigit(): return await m.answer("Usage: /lookup USER_ID")
    c=db(); u=c.execute("SELECT * FROM users WHERE user_id=?",(int(p[1]),)).fetchone(); c.close()
    if not u: return await m.answer("User not found.")
    await m.answer(f"<b>USER</b>\nID: <code>{u['user_id']}</code>\nUsername: @{escape(u['username']) if u['username'] else 'none'}\nWarnings: {u['warnings']}\nMuted: {u['muted']}",parse_mode="HTML")

@dp.message(Command("announce"))
async def announce(m):
    if not admin(m.from_user.id): return await m.answer("Staff only.")
    p=m.text.split(maxsplit=1)
    if len(p)<2: return await m.answer("Usage: /announce MESSAGE")
    await m.answer(f"<b>╳ X17 ANNOUNCEMENT</b>\n\n{escape(p[1])}",parse_mode="HTML")

@dp.message(Command("broadcast"))
async def broadcast(m):
    if not admin(m.from_user.id): return await m.answer("Staff only.")
    p=m.text.split(maxsplit=1)
    if len(p)<2: return await m.answer("Usage: /broadcast MESSAGE")
    c=db(); ids=[r[0] for r in c.execute("SELECT user_id FROM users").fetchall()]; c.close()
    sent=0
    for uid in ids:
        try:
            await m.bot.send_message(uid,f"<b>╳ X17 BROADCAST</b>\n\n{escape(p[1])}",parse_mode="HTML"); sent+=1; await asyncio.sleep(.05)
        except Exception: pass
    await m.answer(f"Broadcast delivered to {sent} users.")

@dp.message(Command("add_channel"))
async def add_channel_cmd(m):
    if not admin(m.from_user.id): return await m.answer("Staff only.")
    p=m.text.split(maxsplit=2)
    if len(p)<3 or not p[1].lstrip("-").isdigit(): return await m.answer("Usage: /add_channel CHANNEL_ID CHANNEL_NAME")
    channel_id=int(p[1]); channel_name=p[2]
    channel_username=""
    try:
        chat=await m.bot.get_chat(channel_id)
        channel_username=chat.username or ""
    except Exception: pass
    add_channel(channel_id,channel_name,channel_username,m.from_user.id)
    log_channel_action(m.from_user.id,channel_id,"add_channel",channel_name)
    await m.answer(f"Channel <code>{channel_id}</code> (<b>{escape(channel_name)}</b>) added for management.",parse_mode="HTML")

@dp.message(Command("remove_channel"))
async def remove_channel_cmd(m):
    if not admin(m.from_user.id): return await m.answer("Staff only.")
    p=m.text.split()
    if len(p)<2 or not p[1].lstrip("-").isdigit(): return await m.answer("Usage: /remove_channel CHANNEL_ID")
    channel_id=int(p[1])
    if not get_channel_info(channel_id): return await m.answer("Channel not tracked.")
    remove_channel_db(channel_id)
    log_channel_action(m.from_user.id,channel_id,"remove_channel","")
    await m.answer(f"Channel <code>{channel_id}</code> is no longer managed.",parse_mode="HTML")

@dp.message(Command("channel_status"))
async def channel_status(m):
    if not admin(m.from_user.id): return await m.answer("Staff only.")
    rows=list_channels_db()
    if not rows: return await m.answer("No managed channels.")
    lines=[]
    for r in rows:
        pin=r["pinned_message_id"] or "none"
        lines.append(f"<b>{escape(r['channel_name'] or 'Unnamed')}</b> • <code>{r['channel_id']}</code>\nPinned msg: {pin} • Updated: {r['last_updated'] or 'never'}")
    await m.answer("<b>╳ CHANNEL STATUS</b>\n\n"+"\n\n".join(lines),parse_mode="HTML")

@dp.message(Command("list_channels"))
async def list_channels_cmd(m):
    if not admin(m.from_user.id): return await m.answer("Staff only.")
    rows=list_channels_db()
    if not rows: return await m.answer("No managed channels.")
    lines=[f"<b>{escape(r['channel_name'] or 'Unnamed')}</b> • <code>{r['channel_id']}</code> • @{escape(r['channel_username']) if r['channel_username'] else 'none'} • added by <code>{r['added_by']}</code>" for r in rows]
    await m.answer("<b>╳ MANAGED CHANNELS</b>\n\n"+"\n".join(lines),parse_mode="HTML")

@dp.message(Command("remake_channels"))
async def remake_channels(m):
    if not admin(m.from_user.id): return await m.answer("Staff only.")
    rows=list_channels_db()
    if not rows: return await m.answer("No managed channels.")
    content="\n\n".join(text for _,text in channel_standard_content())
    results=[]
    for r in rows:
        cid=r["channel_id"]
        try:
            await unpin_channel(m.bot,cid)
            msg_id=await pin_to_channel(m.bot,cid,content)
            update_channel_pin(cid,msg_id,content)
            log_channel_action(m.from_user.id,cid,"remake_channels","success")
            results.append(f"✅ {r['channel_name'] or cid}")
        except Exception as e:
            log_channel_action(m.from_user.id,cid,"remake_channels",f"failed: {e}")
            results.append(f"❌ {r['channel_name'] or cid} — {escape(str(e))}")
    await m.answer("<b>╳ REMAKE CHANNELS</b>\n\n"+"\n".join(results),parse_mode="HTML")

@dp.message(Command("sync_channels"))
async def sync_channels(m):
    if not admin(m.from_user.id): return await m.answer("Staff only.")
    rows=list_channels_db()
    if not rows: return await m.answer("No managed channels.")
    content="\n\n".join(text for _,text in channel_standard_content())
    results=[]
    for r in rows:
        cid=r["channel_id"]
        try:
            if r["pinned_message_id"]:
                try:
                    await m.bot.edit_message_text(chat_id=cid,message_id=r["pinned_message_id"],text=content,parse_mode="HTML")
                    update_channel_pin(cid,r["pinned_message_id"],content)
                    log_channel_action(m.from_user.id,cid,"sync_channels","edited")
                    results.append(f"✅ {r['channel_name'] or cid} (updated)")
                    continue
                except Exception:
                    pass
            await unpin_channel(m.bot,cid)
            msg_id=await pin_to_channel(m.bot,cid,content)
            update_channel_pin(cid,msg_id,content)
            log_channel_action(m.from_user.id,cid,"sync_channels","recreated")
            results.append(f"✅ {r['channel_name'] or cid} (recreated)")
        except Exception as e:
            log_channel_action(m.from_user.id,cid,"sync_channels",f"failed: {e}")
            results.append(f"❌ {r['channel_name'] or cid} — {escape(str(e))}")
    await m.answer("<b>╳ SYNC CHANNELS</b>\n\n"+"\n".join(results),parse_mode="HTML")

@dp.callback_query()
async def buttons(call: CallbackQuery):
    data=call.data
    if data=="rules": await call.message.answer(RULES,parse_mode="HTML")
    elif data=="motive": await call.message.answer(MOTIVE,parse_mode="HTML")
    elif data=="tos": await call.message.answer(TOS,parse_mode="HTML")
    elif data=="qna": await call.message.answer(QNA,parse_mode="HTML")
    elif data=="request": await prompt(call.message,"📥 X17 REQUEST","Tell us what you need help with. Do not include unnecessary private information.")
    elif data=="report": await prompt(call.message,"🚨 X17 SAFETY REPORT","Describe the issue factually and include only appropriate, non-sensitive evidence.")
    elif data=="appeal": await prompt(call.message,"⚖️ X17 APPEAL","Explain the moderation decision and why it should be reconsidered.")
    elif data=="praise": await prompt(call.message,"🏆 X17 PRAISE","Name the member and explain the positive contribution.")
    await call.answer()

async def main():
    init_db()
    if not TOKEN: raise RuntimeError("BOT_TOKEN is missing.")
    await dp.start_polling(Bot(TOKEN))

if __name__=="__main__": asyncio.run(main())
