import os, re, sqlite3
from datetime import datetime, timezone
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

DB = os.getenv("DB_PATH", "dark_reports.sqlite3")
TOKEN = os.getenv("BOT_TOKEN")

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS cases (
        id INTEGER PRIMARY KEY AUTOINCREMENT, url TEXT NOT NULL UNIQUE,
        category TEXT DEFAULT 'غير محدد', details TEXT DEFAULT '',
        status TEXT DEFAULT 'جديد', created_at TEXT NOT NULL)""")
    con.commit()
    return con

def is_tiktok_url(s):
    return bool(re.match(r"^https?://(www\\.)?(tiktok\\.com|vm\\.tiktok\\.com|vt\\.tiktok\\.com)/", s.strip(), re.I))

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👑 DARK REPORTS PRO\\nأرسل رابط TikTok أو عدة روابط، كل رابط في سطر.\\n"
        "/list — آخر الحالات\\n/count — الإحصائيات\\n/details رقم | النوع | الوصف\\n"
        "/draft رقم — مسودة البلاغ\\n/done رقم — إغلاق الحالة\\n"
        "البوت يوثق الحالات ويجهز المسودات فقط، ولا يرسل بلاغات تلقائياً."
    )

async def intake(update: Update, context: ContextTypes.DEFAULT_TYPE):
    urls = re.findall(r"https?://[^\\s]+", update.message.text or "")
    con = db(); added = 0; dup = 0
    for url in urls:
        url = url.rstrip(".,،؛)")
        if not is_tiktok_url(url): continue
        try:
            con.execute("INSERT INTO cases(url,created_at) VALUES(?,?)",
                        (url, datetime.now(timezone.utc).isoformat()))
            added += 1
        except sqlite3.IntegrityError: dup += 1
    con.commit(); con.close()
    await update.message.reply_text(f"تم تسجيل {added} حالة جديدة. الروابط المكررة المتجاهلة: {dup}.")

async def list_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    con=db(); rows=con.execute("SELECT * FROM cases ORDER BY id DESC LIMIT 15").fetchall(); con.close()
    if not rows:
        await update.message.reply_text("لا توجد حالات مسجلة."); return
    await update.message.reply_text("\\n\\n".join(
        f"#{r['id']} — {r['category']} — {r['status']}\\n{r['url']}" for r in rows),
        disable_web_page_preview=True)

async def count_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    con=db()
    total=con.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
    opened=con.execute("SELECT COUNT(*) FROM cases WHERE status!='مغلقة'").fetchone()[0]
    con.close()
    await update.message.reply_text(f"إجمالي الحالات: {total}\\nقيد المتابعة: {opened}\\nمغلقة: {total-opened}")

async def details_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    raw=update.message.text.partition(" ")[2]
    p=[x.strip() for x in raw.split("|",2)]
    if len(p)!=3 or not p[0].isdigit():
        await update.message.reply_text("الصيغة: /details رقم | نوع الحالة | وصف مختصر"); return
    con=db(); cur=con.execute("UPDATE cases SET category=?,details=? WHERE id=?",(p[1],p[2],int(p[0])))
    con.commit(); con.close()
    await update.message.reply_text("تم تحديث الحالة." if cur.rowcount else "رقم الحالة غير موجود.")

async def draft_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("استخدم /draft رقم"); return
    con=db(); r=con.execute("SELECT * FROM cases WHERE id=?",(int(context.args[0]),)).fetchone(); con.close()
    if not r:
        await update.message.reply_text("الحالة غير موجودة."); return
    await update.message.reply_text(
        f"مسودة بلاغ للمراجعة\\nالرابط: {r['url']}\\nالنوع: {r['category']}\\n"
        f"التفاصيل: {r['details'] or 'أضف وصفاً دقيقاً.'}\\n"
        "يرجى مراجعة المحتوى والأدلة والتحقق من مخالفته لإرشادات المجتمع.",
        disable_web_page_preview=True)

async def done_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("استخدم /done رقم"); return
    con=db(); cur=con.execute("UPDATE cases SET status='مغلقة' WHERE id=?",(int(context.args[0]),))
    con.commit(); con.close()
    await update.message.reply_text("تم إغلاق الحالة." if cur.rowcount else "رقم الحالة غير موجود.")

def main():
    if not TOKEN: raise SystemExit("أضف BOT_TOKEN في متغيرات البيئة.")
    db().close()
    app=Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start",start))
    app.add_handler(CommandHandler("help",start))
    app.add_handler(CommandHandler("list",list_cmd))
    app.add_handler(CommandHandler("count",count_cmd))
    app.add_handler(CommandHandler("details",details_cmd))
    app.add_handler(CommandHandler("draft",draft_cmd))
    app.add_handler(CommandHandler("done",done_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,intake))
    app.run_polling()

if __name__ == "__main__": main()
