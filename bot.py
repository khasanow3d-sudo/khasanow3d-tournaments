import os
import asyncio
import sqlite3
from aiohttp import web
from aiogram import Bot, Dispatcher, Router, F
from aiogram.filters import Command
from aiogram.types import Message

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_IDS = {int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()}
PORT = int(os.getenv("PORT", "10000"))

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable is missing")

DB = "tournament.db"

GROUPS = {
    "A": [
        ("🇮🇹 Italiya", "@MRT20260216"),
        ("🏴 Angliya", "@khasanow3d"),
        ("🇺🇿 O‘zbekiston", "@Javoxir_oskarmobl"),
        ("🇪🇸 Ispaniya", "@Baxodir2003"),
    ],
    "B": [
        ("🇵🇹 Portugaliya", "@Zuba_11"),
        ("🇫🇷 Fransiya", "@Shodiyor_11jr"),
        ("🇩🇪 Germaniya", "@Xushvaqovich_95"),
        ("🇬🇭 Gana", "Suxrob aka"),
    ],
    "C": [
        ("🇧🇪 Belgiya", "@KHAMRAEV_1234"),
        ("🇨🇻 Kabo-Verde", "@l001SA"),
        ("🇧🇷 Braziliya", "Sarvar"),
        ("🇯🇵 Yaponiya", "@Aktamovdoston"),
    ],
    "D": [
        ("🇿🇦 Afrika", "@Nurbek"),
        ("🇦🇷 Argentina", "Mirjalol"),
        ("🇹🇷 Turkiya", "@Saiidov_MMA"),
        ("🇮🇳 Hindiston", "@Bahoderov_Eldorbek"),
    ],
}

INITIAL_RESULTS = [
    ("A", "Italiya", "Angliya", 5, 4),
    ("A", "Italiya", "O‘zbekiston", 3, 0),
    ("A", "Angliya", "Ispaniya", 3, 2),
]

router = Router()

def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = db()
    conn.execute("""CREATE TABLE IF NOT EXISTS results(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        grp TEXT NOT NULL,
        home TEXT NOT NULL,
        away TEXT NOT NULL,
        hs INTEGER NOT NULL,
        ascore INTEGER NOT NULL
    )""")
    count = conn.execute("SELECT COUNT(*) FROM results").fetchone()[0]
    if count == 0:
        conn.executemany(
            "INSERT INTO results(grp,home,away,hs,ascore) VALUES(?,?,?,?,?)",
            INITIAL_RESULTS
        )
    conn.commit()
    conn.close()

def team_name(group, short):
    for full, user in GROUPS[group]:
        if full.split(" ", 1)[1].lower() == short.lower():
            return full
    return short

def standings(group):
    teams = {}
    for full, user in GROUPS[group]:
        name = full.split(" ", 1)[1]
        teams[name] = {"P":0,"W":0,"D":0,"L":0,"GF":0,"GA":0,"GD":0,"Pts":0}
    conn = db()
    rows = conn.execute(
        "SELECT home,away,hs,ascore FROM results WHERE grp=? ORDER BY id", (group,)
    ).fetchall()
    conn.close()
    for r in rows:
        h,a,hs,ascore = r["home"],r["away"],r["hs"],r["ascore"]
        if h not in teams or a not in teams:
            continue
        teams[h]["P"] += 1; teams[a]["P"] += 1
        teams[h]["GF"] += hs; teams[h]["GA"] += ascore
        teams[a]["GF"] += ascore; teams[a]["GA"] += hs
        if hs > ascore:
            teams[h]["W"] += 1; teams[h]["Pts"] += 3; teams[a]["L"] += 1
        elif hs < ascore:
            teams[a]["W"] += 1; teams[a]["Pts"] += 3; teams[h]["L"] += 1
        else:
            teams[h]["D"] += 1; teams[a]["D"] += 1
            teams[h]["Pts"] += 1; teams[a]["Pts"] += 1
    for t in teams:
        teams[t]["GD"] = teams[t]["GF"] - teams[t]["GA"]
    return sorted(teams.items(), key=lambda x: (-x[1]["Pts"], -x[1]["GD"], -x[1]["GF"], x[0]))

def standings_text(group):
    rows = standings(group)
    s = f"🏆 <b>{group}-GURUH — TURNIR JADVALI</b>\n\n"
    s += "<pre>№ Jamoa          O‘ G‘ D M  GF-GA  T\n"
    s += "────────────────────────────────\n"
    for i,(name,v) in enumerate(rows,1):
        s += f"{i:<2} {name[:14]:<14} {v['P']:<2} {v['W']:<2} {v['D']:<2} {v['L']:<2} {v['GF']}-{v['GA']:<4} {v['Pts']:<2}\n"
    s += "</pre>"
    return s

def groups_text():
    s = "⚽ <b>YAKKABOG‘ E-FUTBOL CUP</b>\n\n"
    for g, teams in GROUPS.items():
        s += f"<b>{g}-guruh</b>\n"
        for full,user in teams:
            s += f"• {full} — {user}\n"
        s += "\n"
    return s

def results_text(group=None):
    conn = db()
    if group:
        rows = conn.execute(
            "SELECT * FROM results WHERE grp=? ORDER BY id", (group,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM results ORDER BY grp,id").fetchall()
    conn.close()
    if not rows:
        return "Hozircha natijalar yo‘q."
    s = "📋 <b>O‘YIN NATIJALARI</b>\n\n"
    last = None
    for r in rows:
        if r["grp"] != last:
            s += f"\n<b>{r['grp']}-guruh</b>\n"
            last = r["grp"]
        s += f"⚽ {r['home']} <b>{r['hs']} : {r['ascore']}</b> {r['away']}\n"
    return s

@router.message(Command("start"))
async def start(message: Message):
    await message.answer(
        "⚽ <b>Yakkabog‘ e-Futbol Cup botiga xush kelibsiz!</b>\n\n"
        "/groups — guruhlar\n"
        "/jadval — barcha turnir jadvallari\n"
        "/A / /B / /C / /D — guruh jadvali\n"
        "/natijalar — barcha natijalar\n"
        "/help — yordam",
        parse_mode="HTML"
    )

@router.message(Command("help"))
async def help_cmd(message: Message):
    text = (
        "📌 <b>Buyruqlar</b>\n\n"
        "/groups — jamoalar va userlar\n"
        "/jadval — A-D guruhlar jadvali\n"
        "/natijalar — o‘yinlar\n\n"
        "👑 <b>Admin</b>:\n"
        "/add A | Italiya | Angliya | 5 | 4\n"
        "/delete — oxirgi natijani o‘chirish"
    )
    await message.answer(text, parse_mode="HTML")

@router.message(Command("groups"))
async def groups_cmd(message: Message):
    await message.answer(groups_text(), parse_mode="HTML")

@router.message(Command("jadval"))
async def all_tables(message: Message):
    for g in "ABCD":
        await message.answer(standings_text(g), parse_mode="HTML")

@router.message(Command("natijalar"))
async def all_results(message: Message):
    await message.answer(results_text(), parse_mode="HTML")

@router.message(F.text.regexp(r"^/[ABCD]$"))
async def group_cmd(message: Message):
    g = message.text[1].upper()
    await message.answer(standings_text(g), parse_mode="HTML")

@router.message(Command("add"))
async def add_result(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ Bu buyruq faqat admin uchun.")
        return
    raw = message.text.partition(" ")[2]
    parts = [x.strip() for x in raw.split("|")]
    if len(parts) != 5:
        await message.answer("Format:\n/add A | Italiya | Angliya | 5 | 4")
        return
    g,home,away,hs,ascore = parts
    try:
        hs,ascore = int(hs),int(ascore)
    except ValueError:
        await message.answer("Hisob son bo‘lishi kerak.")
        return
    if g.upper() not in GROUPS:
        await message.answer("Guruh A, B, C yoki D bo‘lishi kerak.")
        return
    g = g.upper()
    valid = {full.split(" ",1)[1].lower() for full,_ in GROUPS[g]}
    if home.lower() not in valid or away.lower() not in valid:
        await message.answer("Jamoa nomi shu guruhdagi nom bilan aynan bir xil yozilsin.")
        return
    conn = db()
    conn.execute(
        "INSERT INTO results(grp,home,away,hs,ascore) VALUES(?,?,?,?,?)",
        (g,home,away,hs,ascore)
    )
    conn.commit(); conn.close()
    await message.answer(
        f"✅ {home} {hs}:{ascore} {away}\n\n{standings_text(g)}",
        parse_mode="HTML"
    )

@router.message(Command("delete"))
async def delete_result(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ Bu buyruq faqat admin uchun.")
        return
    conn = db()
    row = conn.execute("SELECT * FROM results ORDER BY id DESC LIMIT 1").fetchone()
    if not row:
        conn.close()
        await message.answer("Natijalar bo‘sh.")
        return
    conn.execute("DELETE FROM results WHERE id=?", (row["id"],))
    conn.commit(); conn.close()
    await message.answer(f"🗑 O‘chirildi: {row['home']} {row['hs']}:{row['ascore']} {row['away']}")

async def health(request):
    return web.Response(text="Yakkabog e-Futbol Cup Bot OK")

async def run():
    init_db()
    bot = Bot(BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)

    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(run())
