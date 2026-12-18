import os, re, sqlite3, csv, io
from datetime import datetime, timezone
from flask import Flask, request, redirect, url_for, render_template_string, flash, Response

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.getenv("DB_PATH", os.path.join(APP_DIR, "dark_reports.sqlite3"))
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET", "change-this-secret-before-deploying")

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("""
        CREATE TABLE IF NOT EXISTS cases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL UNIQUE,
            category TEXT DEFAULT 'غير محدد',
            details TEXT DEFAULT '',
            status TEXT DEFAULT 'جديد',
            created_at TEXT NOT NULL
        )
    """)
    con.commit()
    return con

def valid_tiktok_url(value):
    return bool(re.match(r"^https?://(www\\.)?(tiktok\\.com|vm\\.tiktok\\.com|vt\\.tiktok\\.com)/", value.strip(), re.I))

PAGE = r"""
<!doctype html><html lang="ar" dir="rtl"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#07130f"><title>DARK REPORTS PRO</title>
<style>
:root{--bg:#07130f;--panel:#10231b;--panel2:#142c22;--line:#244735;--green:#39d98a;--red:#ff5964;--gold:#e7bd59;--muted:#a9c1b4;--white:#f4fff8}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(circle at top,#163c2a 0,#07130f 42%);color:var(--white);font-family:system-ui,-apple-system,Segoe UI,Tahoma,sans-serif}
.wrap{max-width:980px;margin:auto;padding:18px 14px 45px}.top{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:18px}
.brand{font-weight:900;letter-spacing:1px;font-size:23px}.brand span{color:var(--green)}.sub{color:var(--muted);font-size:12px}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:16px 0}.stat,.panel,.case{background:linear-gradient(145deg,var(--panel2),var(--panel));border:1px solid var(--line);border-radius:16px;padding:15px;box-shadow:0 10px 28px #0003}
.stat b{font-size:25px;display:block;color:var(--green)}.stat small{color:var(--muted)}
h2{font-size:17px;margin:0 0 13px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:13px}.field{margin-bottom:10px}label{display:block;color:var(--muted);font-size:12px;margin:0 0 6px}
input,textarea,select{width:100%;border:1px solid var(--line);border-radius:11px;background:#081810;color:var(--white);padding:12px;font:inherit;outline:none}
textarea{min-height:86px;resize:vertical}button,.btn{border:0;border-radius:11px;background:var(--green);color:#062014;padding:11px 15px;font-weight:800;font-size:14px;cursor:pointer;text-decoration:none;display:inline-block}
.secondary{background:#1d3b2c;color:var(--white);border:1px solid var(--line)}.gold{background:var(--gold);color:#241b05}
.list{display:grid;gap:10px;margin-top:12px}.case-head{display:flex;justify-content:space-between;gap:8px;align-items:center;flex-wrap:wrap}.tag{border:1px solid var(--line);padding:4px 9px;border-radius:99px;color:var(--green);font-size:11px}.url{display:block;direction:ltr;text-align:left;overflow-wrap:anywhere;color:#9be9bd;font-size:12px;margin:10px 0}.meta{font-size:11px;color:var(--muted)}.actions{display:flex;gap:7px;flex-wrap:wrap;margin-top:10px}.actions form{display:inline}
.flash{background:#183c2b;border:1px solid #347a53;padding:10px;border-radius:10px;margin:10px 0}.empty{color:var(--muted);text-align:center;padding:25px}
.search{margin:14px 0}.footer{text-align:center;color:#789487;font-size:11px;margin-top:24px}
@media(max-width:650px){.grid{grid-template-columns:1fr}.stats{gap:7px}.stat{padding:11px}.stat b{font-size:21px}.wrap{padding:13px 11px 35px}.brand{font-size:20px}}
</style></head><body><div class="wrap">
<header class="top"><div><div class="brand">👑 DARK <span>REPORTS</span> PRO</div><div class="sub">مركز إدارة وتوثيق الحالات — واجهة مناسبة للموبايل</div></div><a class="btn secondary" href="{{ url_for('export_csv') }}">تصدير CSV</a></header>
{% with messages = get_flashed_messages() %}{% for m in messages %}<div class="flash">{{m}}</div>{% endfor %}{% endwith %}
<section class="stats"><div class="stat"><b>{{total}}</b><small>إجمالي الحالات</small></div><div class="stat"><b>{{open_count}}</b><small>قيد المتابعة</small></div><div class="stat"><b>{{closed}}</b><small>مغلقة</small></div></section>
<div class="grid">
<section class="panel"><h2>＋ تسجيل رابط جديد</h2><form method="post" action="{{url_for('add_case')}}">
<div class="field"><label>رابط فيديو أو حساب TikTok</label><input name="url" required placeholder="https://www.tiktok.com/@..."></div>
<div class="field"><label>نوع الحالة</label><select name="category"><option>غير محدد</option><option>انتحال شخصية</option><option>تحرش أو إساءة</option><option>تهديد</option><option>تشهير</option><option>محتوى مخالف</option><option>أخرى</option></select></div>
<div class="field"><label>تفاصيل مختصرة</label><textarea name="details" placeholder="اكتب وصفاً واقعياً للواقعة والأدلة المتاحة..."></textarea></div>
<button type="submit">حفظ الحالة</button></form></section>
<section class="panel"><h2>🛡️ طريقة الاستخدام</h2><p class="sub" style="font-size:13px;line-height:1.9">سجّل الرابط، أضف وصفاً دقيقاً، ثم افتح مسودة البلاغ لمراجعتها يدوياً قبل إرسالها عبر قنوات TikTok الرسمية. النظام لا يرسل بلاغات تلقائياً ولا يكررها.</p><p class="sub">نصيحة: احتفظ بلقطات الشاشة والتواريخ وروابط الأدلة الأصلية، ولا تسجل إلا الحالات التي لديك سبب حقيقي للإبلاغ عنها.</p></section>
</div>
<section class="panel" style="margin-top:14px"><div class="case-head"><h2>📂 سجل الحالات</h2><span class="tag">{{cases|length}} معروض</span></div>
<form class="search" method="get"><input name="q" value="{{q}}" placeholder="ابحث برقم الحالة أو الرابط أو نوع الحالة..."></form>
<div class="list">{% for c in cases %}<article class="case"><div class="case-head"><strong>#{{c.id}} — {{c.category}}</strong><span class="tag">{{c.status}}</span></div>
<a class="url" href="{{c.url}}" target="_blank" rel="noopener">{{c.url}}</a>
{% if c.details %}<div style="font-size:13px;line-height:1.7">{{c.details}}</div>{% endif %}
<div class="meta">تاريخ التسجيل: {{c.created_at[:19].replace('T',' ')}} UTC</div>
<div class="actions"><a class="btn gold" href="{{url_for('draft',case_id=c.id)}}">عرض مسودة البلاغ</a>
<form method="post" action="{{url_for('toggle_case',case_id=c.id)}}"><button class="secondary" type="submit">{{'إعادة فتح' if c.status=='مغلقة' else 'إغلاق الحالة'}}</button></form>
<form method="post" action="{{url_for('delete_case',case_id=c.id)}}" onsubmit="return confirm('تأكيد حذف الحالة؟')"><button style="background:#4b2026;color:#ffdce0" type="submit">حذف</button></form></div></article>{% else %}<div class="empty">لا توجد حالات مطابقة.</div>{% endfor %}</div></section>
<div class="footer">DARK REPORTS PRO • تخزين محلي SQLite • لا يوجد إرسال آلي للبلاغات</div></div></body></html>
"""

@app.get("/")
def index():
    q = request.args.get("q", "").strip()
    con = db()
    total = con.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
    opened = con.execute("SELECT COUNT(*) FROM cases WHERE status!='مغلقة'").fetchone()[0]
    sql = "SELECT * FROM cases"
    args = []
    if q:
        sql += " WHERE CAST(id AS TEXT) LIKE ? OR url LIKE ? OR category LIKE ? OR details LIKE ?"
        args = [f"%{q}%"] * 4
    sql += " ORDER BY id DESC LIMIT 100"
    cases = con.execute(sql, args).fetchall()
    con.close()
    return render_template_string(PAGE, cases=cases, total=total, open_count=opened, closed=total-opened, q=q)

@app.post("/add")
def add_case():
    url = request.form.get("url", "").strip()
    if not valid_tiktok_url(url):
        flash("الرابط غير صالح. أدخل رابط TikTok صحيحاً.")
        return redirect(url_for("index"))
    con = db()
    try:
        con.execute("INSERT INTO cases(url,category,details,created_at) VALUES(?,?,?,?)",
                    (url, request.form.get("category","غير محدد"), request.form.get("details","").strip(),
                     datetime.now(timezone.utc).isoformat()))
        con.commit()
        flash("تم حفظ الحالة بنجاح.")
    except sqlite3.IntegrityError:
        flash("هذا الرابط مسجل بالفعل.")
    finally:
        con.close()
    return redirect(url_for("index"))

@app.post("/toggle/<int:case_id>")
def toggle_case(case_id):
    con = db()
    row = con.execute("SELECT status FROM cases WHERE id=?", (case_id,)).fetchone()
    if row:
        new_status = "جديد" if row["status"] == "مغلقة" else "مغلقة"
        con.execute("UPDATE cases SET status=? WHERE id=?", (new_status, case_id))
        con.commit()
        flash("تم تحديث حالة السجل.")
    con.close()
    return redirect(url_for("index"))

@app.post("/delete/<int:case_id>")
def delete_case(case_id):
    con = db()
    con.execute("DELETE FROM cases WHERE id=?", (case_id,))
    con.commit()
    con.close()
    flash("تم حذف السجل.")
    return redirect(url_for("index"))

@app.get("/draft/<int:case_id>")
def draft(case_id):
    con = db()
    c = con.execute("SELECT * FROM cases WHERE id=?", (case_id,)).fetchone()
    con.close()
    if not c:
        return "الحالة غير موجودة", 404
    return f"""<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>مسودة البلاغ #{c['id']}</title><body style="font-family:system-ui;background:#07130f;color:#f4fff8;padding:22px;line-height:1.9">
<h2>مسودة بلاغ للمراجعة — DARK REPORTS</h2><p><b>الرابط:</b> <a style="color:#39d98a" href="{c['url']}">{c['url']}</a></p>
<p><b>نوع الحالة:</b> {c['category']}</p><p><b>التفاصيل:</b> {c['details'] or 'لم تتم إضافة تفاصيل بعد.'}</p>
<p>أرجو مراجعة المحتوى المرتبط بالرابط والتحقق مما إذا كان يخالف إرشادات المجتمع، وتقييم الواقعة بناءً على المحتوى الفعلي والأدلة المرفقة.</p>
<button onclick="navigator.clipboard.writeText(document.getElementById('draft').innerText)" style="padding:12px">نسخ المسودة</button>
<div id="draft">الرابط: {c['url']}\\nنوع الحالة: {c['category']}\\nالتفاصيل: {c['details']}\\nيرجى مراجعة المحتوى والأدلة والتحقق من مخالفته لإرشادات المجتمع.</div>
<p><a style="color:#39d98a" href="/">العودة للوحة التحكم</a></p></body></html>"""

@app.get("/export.csv")
def export_csv():
    con = db()
    rows = con.execute("SELECT id,url,category,details,status,created_at FROM cases ORDER BY id DESC").fetchall()
    con.close()
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["id","url","category","details","status","created_at"])
    writer.writerows([tuple(r) for r in rows])
    return Response("\\ufeff" + out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition":"attachment; filename=dark_reports_cases.csv"})

if __name__ == "__main__":
    db().close()
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8080")), debug=False)
