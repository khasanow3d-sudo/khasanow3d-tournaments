import asyncio, os, sqlite3
from datetime import datetime
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_IDS = {int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip()}
DB = "tournament.db"

GROUPS = {
"A":[("🇮🇹","Italiya","@MRT20260216"),("🇺🇿","O'zbekiston","@Javoxir_oskarmobl"),("🇪🇸","Ispaniya","@Baxodir2003"),("🏴","Angliya","@khasanow3d")],
"B":[("🇵🇹","Portugaliya","@Zuba_11"),("🇫🇷","Fransiya","@Shodiyor_11jr"),("🇩🇪","Germaniya","@Xushvaqovich_95"),("🇧🇷","Braziliya","Sarvar")],
"C":[("🌍","Afrika","@Nurbek"),("🇧🇪","Belgiya","@KHAMRAEV_1234"),("🇦🇷","Argentina","Mirjalol"),("🇨🇻","Kobaverdi","@l001SA")],
"D":[("🇯🇵","Yaponiya","@Aktamovdoston"),("🇬🇭","Gana","Suxrob aka"),("🇹🇷","Turkiya","@Saiidov_MMA"),("🇮🇳","Hindiston","@Bahoderov_Eldorbek")]
}

def conn():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c

def init_db():
    c=conn(); q=c.cursor()
    q.execute("CREATE TABLE IF NOT EXISTS teams(id INTEGER PRIMARY KEY,grp TEXT,flag TEXT,name TEXT,user TEXT)")
    q.execute("CREATE TABLE IF NOT EXISTS matches(id INTEGER PRIMARY KEY,grp TEXT,home_id INTEGER,away_id INTEGER,home_goals INTEGER,away_goals INTEGER,created_at TEXT)")
    if q.execute("SELECT COUNT(*) n FROM teams").fetchone()["n"]==0:
        for g,ts in GROUPS.items():
            for f,n,u in ts: q.execute("INSERT INTO teams(grp,flag,name,user) VALUES(?,?,?,?)",(g,f,n,u))
    if q.execute("SELECT COUNT(*) n FROM matches").fetchone()["n"]==0:
        def tid(n): return q.execute("SELECT id FROM teams WHERE name=?",(n,)).fetchone()["id"]
        for h,a,hg,ag in [("Italiya","Angliya",5,4),("Italiya","O'zbekiston",3,0)]:
            q.execute("INSERT INTO matches(grp,home_id,away_id,home_goals,away_goals,created_at) VALUES(?,?,?,?,?,?)",("A",tid(h),tid(a),hg,ag,datetime.now().isoformat()))
    c.commit(); c.close()

def admin(m): return m.from_user and m.from_user.id in ADMIN_IDS

def stats(g):
    c=conn(); ts=c.execute("SELECT * FROM teams WHERE grp=? ORDER BY id",(g,)).fetchall(); ms=c.execute("SELECT * FROM matches WHERE grp=?",(g,)).fetchall(); c.close()
    s={t["id"]:{"t":t,"p":0,"w":0,"d":0,"l":0,"gf":0,"ga":0,"pts":0} for t in ts}
    for m in ms:
        h,a=s[m["home_id"]],s[m["away_id"]]; hg,ag=m["home_goals"],m["away_goals"]
        h["p"]+=1;a["p"]+=1;h["gf"]+=hg;h["ga"]+=ag;a["gf"]+=ag;a["ga"]+=hg
        if hg>ag:h["w"]+=1;a["l"]+=1;h["pts"]+=3
        elif ag>hg:a["w"]+=1;h["l"]+=1;a["pts"]+=3
        else:h["d"]+=1;a["d"]+=1;h["pts"]+=1;a["pts"]+=1
    return sorted(s.values(),key=lambda x:(x["pts"],x["gf"]-x["ga"],x["gf"]),reverse=True)

def table(g):
    out=[f"🏆 YAKKABOG' e-FUTBOL CUP","",f"📊 {g} GURUHI",""]
    for i,x in enumerate(stats(g),1):
        t=x["t"]; gd=x["gf"]-x["ga"]
        out.append(f"{i}. {t['flag']} {t['name']} — O:{x['p']} G:{x['w']} D:{x['d']} M:{x['l']} | {x['gf']}-{x['ga']} | F:{gd:+d} | ⭐{x['pts']}")
    return "\n".join(out)

def all_tables(): return "\n\n".join(table(g) for g in "ABCD")

def menu(isadm=False):
    rows=[[KeyboardButton(text="📊 Turnir jadvali"),KeyboardButton(text="👥 Guruhlar")],[KeyboardButton(text="⚽ Natijalar"),KeyboardButton(text="🏆 Play-off")]]
    if isadm: rows.insert(0,[KeyboardButton(text="➕ Natija qo'shish"),KeyboardButton(text="🗑 Oxirgi natijani o'chirish")])
    return ReplyKeyboardMarkup(keyboard=rows,resize_keyboard=True)

async def start(m):
    await m.answer("🏆 Yakkabog' e-Futbol Cup\n\nKerakli bo'limni tanlang.",reply_markup=menu(admin(m)))

async def groups(m):
    c=conn(); out=["👥 GURUHLAR",""]
    for g in "ABCD":
        out.append(f"🔹 {g} GURUHI")
        for t in c.execute("SELECT * FROM teams WHERE grp=? ORDER BY id",(g,)).fetchall(): out.append(f"{t['flag']} {t['name']} — {t['user']}")
        out.append("")
    c.close(); await m.answer("\n".join(out))

async def results(m):
    c=conn(); rows=c.execute("SELECT m.*,h.name hn,a.name an FROM matches m JOIN teams h ON h.id=m.home_id JOIN teams a ON a.id=m.away_id ORDER BY m.id DESC").fetchall(); c.close()
    await m.answer("⚽ NATIJALAR\n\n"+"\n".join(f"{r['grp']} guruhi: {r['hn']} {r['home_goals']}:{r['away_goals']} {r['an']}" for r in rows) if rows else "Hali natija yo'q.")

async def add(m):
    if not admin(m): return await m.answer("⛔ Faqat admin.")
    await m.answer("Format:\nA | Italiya | Angliya | 5 | 4")

async def save(m):
    if not admin(m): return
    p=[x.strip() for x in (m.text or "").split("|")]
    if len(p)!=5 or p[0].upper() not in "ABCD": return
    try: g,h,a,hg,ag=p[0].upper(),p[1],p[2],int(p[3]),int(p[4])
    except: return
    c=conn(); ts=c.execute("SELECT * FROM teams WHERE grp=?",(g,)).fetchall(); d={t["name"].lower():t for t in ts}
    H,A=d.get(h.lower()),d.get(a.lower())
    if not H or not A or H["id"]==A["id"]: c.close(); return await m.answer("❌ Jamoa nomi noto'g'ri.")
    c.execute("INSERT INTO matches(grp,home_id,away_id,home_goals,away_goals,created_at) VALUES(?,?,?,?,?,?)",(g,H["id"],A["id"],hg,ag,datetime.now().isoformat())); c.commit(); c.close()
    await m.answer(f"✅ {H['name']} {hg}:{ag} {A['name']}\n\n"+table(g))

async def delete(m):
    if not admin(m): return
    c=conn(); r=c.execute("SELECT m.*,h.name hn,a.name an FROM matches m JOIN teams h ON h.id=m.home_id JOIN teams a ON a.id=m.away_id ORDER BY m.id DESC LIMIT 1").fetchone()
    if not r: c.close(); return await m.answer("Natija yo'q.")
    c.execute("DELETE FROM matches WHERE id=?",(r["id"],)); c.commit(); c.close()
    await m.answer(f"🗑 O'chirildi: {r['hn']} {r['home_goals']}:{r['away_goals']} {r['an']}")

async def main():
    if not TOKEN: raise RuntimeError("BOT_TOKEN .env faylida yo'q.")
    init_db(); bot=Bot(TOKEN); dp=Dispatcher()
    dp.message.register(start,CommandStart())
    dp.message.register(lambda m:m.answer(all_tables()),F.text=="📊 Turnir jadvali")
    dp.message.register(groups,F.text=="👥 Guruhlar")
    dp.message.register(results,F.text=="⚽ Natijalar")
    dp.message.register(lambda m:m.answer("🏆 PLAY-OFF\n\nA1 🆚 B2\nC1 🆚 D2\nB1 🆚 A2\nD1 🆚 C2"),F.text=="🏆 Play-off")
    dp.message.register(add,F.text=="➕ Natija qo'shish")
    dp.message.register(delete,F.text=="🗑 Oxirgi natijani o'chirish")
    dp.message.register(save,F.text.regexp(r"^[ABCD]\s*\|"))
    await dp.start_polling(bot)

if __name__=="__main__": asyncio.run(main())
