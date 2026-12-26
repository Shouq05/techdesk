import os, sqlite3, secrets
from datetime import datetime, timedelta
from markupsafe import Markup
from flask import send_from_directory, Flask, g, request, session, redirect, abort, render_template_string, flash
from werkzeug.security import generate_password_hash as hp, check_password_hash as cp

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "techdesk.db")
def secret_file(name, n):
    p = os.path.join(BASE, name)
    if not os.path.exists(p):
        with open(p, "w") as f: f.write(secrets.token_urlsafe(n))
    with open(p) as f: return f.read().strip()

UP = os.path.join(BASE, "uploads")
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 3 * 1024 * 1024
app.secret_key = secret_file("secret_key.txt", 32)
ROLES = {"admin": "مدير النظام", "tech": "فني دعم", "emp": "موظف"}
STATUS = ["مفتوح", "قيد المعالجة", "مغلق"]
CATS = ["جهاز", "إنترنت", "طابعة", "بريد", "برامج"]
PRIOS = ["منخفضة", "متوسطة", "عالية"]
now = lambda: datetime.now().isoformat(" ", "minutes")

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB); g.db.row_factory = sqlite3.Row
    return g.db
@app.teardown_appcontext
def close(e):
    if "db" in g: g.db.close()
def q(sql, *a): return db().execute(sql, a).fetchall()
def run(sql, *a):
    c = db().execute(sql, a); db().commit(); return c.lastrowid

SAMPLE = [("البريد ما يستقبل الرسائل", "بريد"), ("الطابعة لا تطبع", "طابعة"), ("الإنترنت منقطع في المكتب", "إنترنت"), ("الجهاز لا يعمل", "جهاز"),
  ("برنامج المحاسبة لا يفتح", "برامج"), ("الشاشة تطفي فجأة", "جهاز"), ("الشبكة اللاسلكية ضعيفة", "إنترنت"), ("نسيت كلمة مرور البريد", "بريد"),
  ("الورق يعلق في الطابعة", "طابعة"), ("أحتاج تثبيت Power BI", "برامج"), ("لوحة المفاتيح لا تستجيب", "جهاز"), ("ملف Excel يعلق", "برامج")]
def seed(c):
    ids = dict(c.execute("select username,id from users"))
    for n, (title, cat) in enumerate(SAMPLE):
        d = datetime.now() - timedelta(days=(11-n)*14, hours=8); st = 2 if n < 6 else (1 if n < 9 else 0)
        fmt = lambda x: x.isoformat(" ", "minutes")
        c.execute("insert into tickets(title,cat,descr,prio,status,owner,tech,created,closed) values(?,?,?,?,?,?,?,?,?)",
          (title, cat, title + "، أرجو المساعدة.", PRIOS[n % 3], st, ids["emp"], ids["tech"] if st else None, fmt(d), fmt(d + timedelta(hours=2+n % 5)) if st == 2 else None))

def init():
    c = sqlite3.connect(DB)
    c.executescript("""
    create table if not exists users(id integer primary key, username text unique, name text, pw text, role text);
    create table if not exists tickets(id integer primary key, title text, cat text, descr text, prio text,
      status int default 0, owner int, tech int, created text, closed text, rating int);
    create table if not exists comments(id integer primary key, ticket int, user int, body text, at text);
    """)
    for col in ("users add column active int default 1", "tickets add column img text"):
        try: c.execute("alter table "+col)
        except sqlite3.OperationalError: pass
    if not c.execute("select 1 from users").fetchone():
        for u, n, p, r in [("admin", "المدير", secret_file("admin_password.txt", 9), "admin"),
                           ("tech", "شوق (فني)", "demo123", "tech"), ("emp", "نورة (موظفة)", "demo123", "emp")]:
            c.execute("insert into users(username,name,pw,role) values(?,?,?,?)", (u, n, hp(p), r))
    c.execute("update users set name='شوق (فني)' where username='tech' and name='سارة (فني)'")
    if not c.execute("select 1 from tickets").fetchone(): seed(c)
    c.commit(); c.close()
init()

PAGE = """<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>TechDesk</title>
<style>
*{box-sizing:border-box}body{margin:0;font-family:Tahoma,sans-serif;background:#f4f5fa;color:#232136;display:flex;min-height:100vh;font-size:14px}a{color:#5a1596}
nav{width:220px;background:#1f1a3d;padding:18px 12px}nav b{display:block;color:#fff;font-size:22px;margin:0 8px 18px}
nav a{display:block;color:#cfcbe8;padding:11px;border-radius:9px;text-decoration:none}nav a.on,nav a:hover{background:#6d3fd1;color:#fff}
main{flex:1;padding:22px;min-width:0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:12px}
.two{display:grid;grid-template-columns:2fr 1fr;gap:12px;align-items:start}
.box{background:#fff;border:1px solid #e8e8f1;border-radius:14px;padding:16px;margin-bottom:12px}.num{font-size:30px;font-weight:bold;margin-top:6px}
table{width:100%;border-collapse:collapse;white-space:nowrap}td,th{padding:10px;text-align:right;border-bottom:1px solid #eee}th{color:#777;background:#fafafe}.scroll{overflow-x:auto}
input,select,textarea,button{font:inherit;padding:9px 12px;border-radius:9px;border:1px solid #dcdbe8;margin:4px 0;max-width:100%;background:#fff}
button{background:#6d3fd1;color:#fff;border:0;cursor:pointer}.wide{width:100%}
.tag{padding:3px 10px;border-radius:20px;background:#eee}.s0,.p2{background:#ffe4e4;color:#b42318}.s1,.p1{background:#fff1d6;color:#92600a}.s2,.p0{background:#ddf5e4;color:#17693a}
.donut{width:150px;height:150px;border-radius:50%;margin:auto;display:grid;place-items:center}.donut b{background:#fff;width:96px;height:96px;border-radius:50%;display:grid;place-items:center;font-size:24px}
.cols{display:flex;gap:10px;height:160px;align-items:flex-end;direction:ltr}.cols div{flex:1;text-align:center}.cols i{display:block;background:#6d3fd1;border-radius:6px 6px 0 0}
.bar{height:10px;border-radius:6px;background:#f28c38;margin:4px 0 10px}
@media(max-width:800px){body{display:block}nav{width:auto}nav a{display:inline-block}.two{display:block}main{padding:12px}}
a.box,a.key,.cols a{text-decoration:none;color:inherit}a.box:hover{border-color:#6d3fd1;background:#f6f1ff}a.key{display:block;padding:3px}a.key:hover{background:#f6f1ff}
.pie{width:170px;display:block;margin:auto}.pie circle:hover{opacity:.7}.cols a{flex:1;text-align:center}.cols a:hover i{opacity:.7}.cols i{display:block;background:#6d3fd1;border-radius:6px 6px 0 0}
.big{display:inline-block;background:#6d3fd1;color:#fff;padding:14px 26px;border-radius:12px;text-decoration:none;margin-bottom:12px;font-size:17px}
@media(max-width:600px){.tickets th:nth-child(3),.tickets td:nth-child(3),.tickets th:nth-child(n+6),.tickets td:nth-child(n+6){display:none}table{white-space:normal}td,th{padding:8px 4px}}
</style>
{% if me %}<nav><b>TechDesk</b>{% set links=[('/','لوحة التحكم'),('/new','بلاغ جديد'),('/tickets','البلاغات')] %}{% if me.role=='admin' %}{% set links=links+[('/users','المستخدمين'),('/reports','التقارير')] %}{% endif %}
{% for u,n in links %}<a href="{{u}}" class="{{'on' if request.path==u}}">{{n}}</a>{% endfor %}<a href="/password">كلمة المرور</a><a href="/logout">خروج ({{me.name}})</a></nav>{% endif %}
<main>{% for m in get_flashed_messages() %}<div class=box>{{m}}</div>{% endfor %}BODY</main></html>"""

COLORS = ["#6d3fd1", "#f28c38", "#3bb273", "#3a86ff", "#e05299"]
def donut(ts):
    n = len(ts) or 1; at = 0; arcs = ""; keys = ""
    for c, col in zip(CATS, COLORS):
        k = sum(t["cat"] == c for t in ts); w = 100*k/n
        if k: arcs += f'<a href="/tickets?cat={c}"><title>{c}: {k}</title><circle r="15.915" cx="21" cy="21" fill="none" stroke="{col}" stroke-width="7" stroke-dasharray="{w} {100-w}" stroke-dashoffset="{25-at}"/></a>'
        at += w
        keys += f'<a class=key href="/tickets?cat={c}"><span style="color:{col}">●</span> {c}: {k}</a>'
    return Markup(f'<svg class=pie viewBox="0 0 42 42">{arcs}<text x="21" y="23.5" text-anchor="middle" font-size="7">{len(ts)}</text></svg>{keys}')
def months(ts):
    d = {}
    for t in ts: d[t["created"][:7]] = d.get(t["created"][:7], 0) + 1
    last = sorted(d.items())[-8:]; top = max([v for k, v in last] or [1])
    return Markup('<div class=cols>' + "".join(f'<a href="/tickets?m={k}">{v}<i style="height:{120*v/top}px"></i>{k[5:]}</a>' for k, v in last) + '</div>')
def cards(ts):
    items = [("إجمالي البلاغات", len(ts), "/tickets")] + [(n, sum(t["status"] == i for t in ts), f"/tickets?st={i}") for i, n in enumerate(STATUS)]
    h = [(datetime.fromisoformat(t["closed"]) - datetime.fromisoformat(t["created"])).total_seconds()/3600 for t in ts if t["closed"]]
    items.append(("متوسط الحل (ساعة)", "%.1f" % (sum(h)/len(h)) if h else "-", "/tickets?st=2"))
    return Markup('<div class=grid>' + "".join(f'<a class=box href="{u}">{n}<div class=num>{v}</div></a>' for n, v, u in items) + '</div>')
TABLE = """<div class="box scroll"><table class=tickets><tr><th>#<th>العنوان<th>النوع<th>الحالة<th>الأولوية<th>الفني<th>التاريخ</tr>{% for t in ts %}<tr><td>{{t.id}}<td><a href="/t/{{t.id}}">{{t.title}}</a><td>{{t.cat}}
<td><span class="tag s{{t.status}}">{{STATUS[t.status]}}</span><td><span class="tag p{{PRIOS.index(t.prio)}}">{{t.prio}}</span><td>{{t.tech_name or '-'}}<td>{{t.created[:10]}}</tr>{% else %}<tr><td colspan=7>ما فيه بلاغات</tr>{% endfor %}</table></div>"""

def page(body, **kw):
    kw.update(me=g.get("me"), STATUS=STATUS, CATS=CATS, PRIOS=PRIOS, ROLES=ROLES, csrf=session.get("csrf"))
    return render_template_string(PAGE.replace("BODY", body), **kw)
T = '<input type=hidden name=csrf value="{{csrf}}">'

@app.before_request
def guard():
    session.setdefault("csrf", secrets.token_hex(16))
    if request.method == "POST" and request.form.get("csrf") != session["csrf"]: abort(400)
    r = q("select * from users where id=? and active=1", session.get("uid")); g.me = r[0] if r else None
    if not g.me and request.path != "/login" and not request.path.startswith("/demo/"): return redirect("/login")
    if session.get("demo") and request.method == "POST" and (request.path in ("/users", "/password") or request.files.get("img")):
        flash("هذي الخاصية مقفلة في الوضع التجريبي"); return redirect("/")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        r = q("select * from users where active=1 and username=?", request.form["u"].strip())
        if r and cp(r[0]["pw"], request.form["p"]):
            session.clear(); session["uid"] = r[0]["id"]; return redirect("/")
        flash("اسم المستخدم أو كلمة المرور غير صحيحة")
    return page('<div class=box style="max-width:380px;margin:8vh auto"><h2>دخول TechDesk</h2><form method=post>'+T+
      '<input class=wide name=u placeholder="اسم المستخدم" required><input class=wide name=p type=password placeholder="كلمة المرور" required><button class=wide>دخول</button></form><h3>أو جرّب بدون تسجيل</h3>{% for k,v in ROLES.items() %}<a class=big href="/demo/{{k}}">{{v}}</a> {% endfor %}</div>')
@app.route("/demo/<role>")
def demo(role):
    name = {"emp": "emp", "tech": "tech", "admin": "admin"}.get(role) or abort(404)
    r = q("select * from users where username=? and active=1", name) or abort(404)
    session.clear(); session["uid"] = r[0]["id"]; session["demo"] = True
    return redirect("/")

@app.route("/reset", methods=["POST"])
def reset():
    if g.me["role"] != "admin": abort(403)
    c = db(); c.execute("delete from comments"); c.execute("delete from tickets"); seed(c); c.commit()
    flash("رجعت البيانات التجريبية"); return redirect("/")

@app.route("/logout")
def logout(): session.clear(); return redirect("/login")

def mine():
    sql = "select t.*,u.name owner_name,x.name tech_name from tickets t join users u on u.id=t.owner left join users x on x.id=t.tech"
    return q(sql+" where t.owner=? order by t.id desc", g.me["id"]) if g.me["role"] == "emp" else q(sql+" order by t.id desc")

@app.route("/")
def dash():
    ts = mine(); role = g.me["role"]; active = [t for t in ts if t["status"] != 2]
    if role == "emp":
        return page('<h2>أهلا {{me.name}}</h2><a class=big href="/new">+ رفع بلاغ جديد</a>{{cards}}<h3>بلاغاتي</h3>'+TABLE, cards=cards(ts), ts=ts)
    if role == "tech":
        my = [t for t in active if t["tech"] == g.me["id"]]
        lists = [("مهامي الحالية", my), ("عاجلة (أولوية عالية)", [t for t in active if t["prio"] == "عالية"]), ("بانتظار الاستلام", [t for t in active if not t["tech"]])]
        head = "واجهة الفني"
    else:
        lists = [("بلاغات تنتظر تعيين فني", [t for t in active if not t["tech"]])]
        head = "لوحة المدير"
    body = "<h2>"+head+"</h2>{{cards}}"
    if role == "admin": body += '<form method=post action="/reset" class=box>'+T+'<label><input type=checkbox required> أؤكد مسح البلاغات والتعليقات</label> <button>إعادة ضبط التجربة</button></form>'
    if role == "admin": body += "<div class=two><div class=box><h3>البلاغات حسب الشهر</h3>{{months}}</div><div class=box><h3>حسب النوع</h3>{{donut}}</div></div>"
    for n, (title, rows) in enumerate(lists):
        body += f"<h3>{title} ({len(rows)})</h3>" + TABLE.replace("in ts %}", f"in l{n} %}}")
    return page(body, cards=cards(ts), months=months(ts), donut=donut(ts), **{f"l{n}": r for n, (_, r) in enumerate(lists)})

@app.route("/password", methods=["GET", "POST"])
def password():
    if request.method == "POST":
        f = request.form
        if not cp(g.me["pw"], f["old"]): flash("كلمة المرور الحالية غير صحيحة")
        elif len(f["new"]) < 8: flash("الجديدة لازم 8 خانات على الأقل")
        else: run("update users set pw=? where id=?", hp(f["new"]), g.me["id"]); flash("تم تغيير كلمة المرور")
        return redirect("/password")
    return page('<div class=box style="max-width:380px"><h2>تغيير كلمة المرور</h2><form method=post>'+T+'<input class=wide type=password name=old placeholder="الحالية" required><input class=wide type=password name=new placeholder="الجديدة" required><button class=wide>حفظ</button></form></div>')

@app.route("/new", methods=["GET", "POST"])
def new():
    f = request.form
    if request.method == "POST":
        if not f["title"].strip() or f["cat"] not in CATS or f["prio"] not in PRIOS: abort(400)
        img = None; up = request.files.get("img")
        if up and up.filename:
            ext = up.filename.rsplit(".", 1)[-1].lower()
            if ext not in ("png", "jpg", "jpeg"): flash("الصورة لازم png أو jpg"); return redirect("/new")
            img = secrets.token_hex(8) + "." + ext
            os.makedirs(UP, exist_ok=True); up.save(os.path.join(UP, img))
        i = run("insert into tickets(title,cat,descr,prio,owner,created,img) values(?,?,?,?,?,?,?)", f["title"].strip(), f["cat"], f["descr"], f["prio"], g.me["id"], now(), img)
        return redirect(f"/t/{i}")
    return page('<h2>بلاغ جديد</h2><form method=post enctype=multipart/form-data class=two>'+T+'''<div class=box>عنوان المشكلة<input class=wide name=title required>وصف المشكلة<textarea class=wide name=descr rows=7 required></textarea>صورة توضيحية (اختياري)<input class=wide type=file name=img accept="image/png,image/jpeg"></div>
    <div class=box>الموظف<input class=wide value="{{me.name}}" disabled>نوع المشكلة<select class=wide name=cat>{% for c in CATS %}<option>{{c}}</option>{% endfor %}</select>الأولوية<select class=wide name=prio>{% for p in PRIOS %}<option>{{p}}</option>{% endfor %}</select><button class=wide>إرسال البلاغ</button></div></form>''')

@app.route("/img/<int:i>")
def image(i):
    t = next((x for x in mine() if x["id"] == i and x["img"]), None) or abort(404)
    return send_from_directory(UP, t["img"])

@app.route("/tickets")
def tickets():
    s, st, o = request.args.get("s", ""), request.args.get("st", ""), request.args.get("o", "")
    all_ = mine(); ts = [t for t in all_ if s in t["title"] and st in ("", str(t["status"]))
          and request.args.get("cat", t["cat"]) == t["cat"] and request.args.get("pr", t["prio"]) == t["prio"]
          and t["created"].startswith(request.args.get("m", ""))]
    if o == "prio": ts.sort(key=lambda t: -PRIOS.index(t["prio"]))
    if o == "old": ts.reverse()
    return page("""<h2>البلاغات</h2>{{cards}}{% set f=request.args.get('cat') or request.args.get('pr') or request.args.get('m') %}{% if f %}<div class=box>تعرض: {{f}} ({{ts|length}}) <a href="/tickets">إلغاء الفلتر</a></div>{% endif %}<form class=box><input name=s value="{{s}}" placeholder="بحث بالعنوان"> <select name=st><option value="">كل الحالات</option>{% for n in STATUS %}<option value="{{loop.index0}}" {{'selected' if st==loop.index0|string}}>{{n}}</option>{% endfor %}</select>
    <select name=o><option value="">الأحدث</option><option value=old {{'selected' if o=='old'}}>الأقدم</option><option value=prio {{'selected' if o=='prio'}}>الأولوية</option></select> <button>تطبيق</button></form>"""+TABLE, cards=cards(all_), ts=ts, s=s, st=st, o=o)

@app.route("/t/<int:i>", methods=["GET", "POST"])
def ticket(i):
    t = next((x for x in mine() if x["id"] == i), None) or abort(404)
    f, role = request.form, g.me["role"]
    if request.method == "POST":
        a = f["a"]
        if a == "comment" and f["body"].strip():
            run("insert into comments(ticket,user,body,at) values(?,?,?,?)", i, g.me["id"], f["body"].strip(), now())
        elif a == "update" and (role == "admin" or role == "tech" and t["tech"] in (None, g.me["id"])):
            s, p = int(f["status"]), f["prio"]
            if s not in (0, 1, 2) or p not in PRIOS: abort(400)
            tech = t["tech"]
            if role == "admin": tech = f.get("tech", type=int)
            elif not tech: tech = g.me["id"]
            run("update tickets set status=?,prio=?,tech=?,closed=? where id=?", s, p, tech, (t["closed"] or now()) if s == 2 else None, i)
            run("insert into comments(ticket,user,body,at) values(?,?,?,?)", i, g.me["id"], f"تحديث: الحالة {STATUS[s]}، الأولوية {p}", now())
        elif a == "rate" and t["owner"] == g.me["id"] and t["status"] == 2 and not t["rating"]:
            run("update tickets set rating=? where id=?", max(1, min(5, int(f["r"]))), i)
        return redirect(f"/t/{i}")
    return page("""<h2>#{{t.id}} {{t.title}}</h2><div class=two><div><div class=box><p>{{t.descr}}</p>{% if t.img %}<img src="/img/{{t.id}}" style="max-width:100%" alt="صورة المشكلة">{% endif %}</div><div class=box><h3>التعليقات والملاحظات</h3>{% for c in cs %}<p><b>{{c.name}}</b> ({{c.at}}): {{c.body}}</p>{% endfor %}<form method=post>"""+T+"""<input type=hidden name=a value=comment><textarea class=wide name=body required></textarea><button>إضافة تعليق</button></form></div></div>
    <div><div class=box><span class="tag s{{t.status}}">{{STATUS[t.status]}}</span><p>النوع: {{t.cat}} | الأولوية: {{t.prio}}</p><p>صاحب البلاغ: {{t.owner_name}} | الفني: {{t.tech_name or 'لم يعين'}} | التاريخ: {{t.created}}</p>{% if t.rating %}<p>التقييم: {{t.rating}} من 5</p>{% endif %}</div>{% if me.role=='admin' or me.role=='tech' and t.tech in (none, me.id) %}<form method=post class=box>"""+T+"""<input type=hidden name=a value=update>
    <select name=status>{% for n in STATUS %}<option value="{{loop.index0}}" {{'selected' if t.status==loop.index0}}>{{n}}</option>{% endfor %}</select>
    <select name=prio>{% for p in PRIOS %}<option {{'selected' if t.prio==p}}>{{p}}</option>{% endfor %}</select>
    {% if me.role=='admin' %}<select name=tech><option value="">بدون فني</option>{% for u in techs %}<option value="{{u.id}}" {{'selected' if t.tech==u.id}}>{{u.name}}</option>{% endfor %}</select>{% endif %}<button>حفظ</button></form>{% endif %}
    {% if t.status==2 and t.owner==me.id and not t.rating %}<form method=post class=box>"""+T+"""<input type=hidden name=a value=rate>قيّم الخدمة <select name=r>{% for n in [5,4,3,2,1] %}<option>{{n}}</option>{% endfor %}</select> <button>إرسال</button></form>{% endif %}
    </div></div>""",
      t=t, techs=q("select * from users where role='tech'"), cs=q("select c.*,u.name from comments c join users u on u.id=c.user where ticket=?", i))

@app.route("/users", methods=["GET", "POST"])
def users():
    if g.me["role"] != "admin": abort(403)
    f = request.form
    if request.method == "POST":
        if "toggle" in f:
            run("update users set active=1-active where id=? and id!=?", f["toggle"], g.me["id"])
        elif f["role"] not in ROLES or len(f["p"]) < 6: flash("كلمة المرور 6 خانات على الأقل")
        else:
            try: run("insert into users(username,name,pw,role) values(?,?,?,?)", f["u"].strip(), f["n"], hp(f["p"]), f["role"])
            except sqlite3.IntegrityError: flash("اسم المستخدم موجود")
        return redirect("/users")
    return page('<h2>المستخدمين</h2><form method=post class=box>'+T+"""<input name=n placeholder="الاسم" required> <input name=u placeholder="اسم المستخدم" required> <input name=p type=password placeholder="كلمة المرور" required>
    <select name=role>{% for k,v in ROLES.items() %}<option value="{{k}}">{{v}}</option>{% endfor %}</select> <button>إضافة</button></form>
    <form><input name=s placeholder="بحث عن مستخدم" value="{{request.args.get('s','')}}"> <button>بحث</button></form><div class="box scroll"><table><tr><th>الاسم<th>اسم المستخدم<th>الدور<th>الحالة<th></tr>{% for u in us %}<tr><td>{{u.name}}<td>{{u.username}}<td>{{ROLES[u.role]}}<td><span class="tag s{{2 if u.active else 0}}">{{'نشط' if u.active else 'موقوف'}}</span>
    <td>{% if u.id!=me.id %}<form method=post>"""+T+"""<button name=toggle value="{{u.id}}">{{'إيقاف' if u.active else 'تفعيل'}}</button></form>{% endif %}</tr>{% endfor %}</table></div>""", us=q("select * from users where name like ?", "%"+request.args.get("s","")+"%"))

@app.route("/reports")
def reports():
    if g.me["role"] != "admin": abort(403)
    avg = q("select avg((julianday(closed)-julianday(created))*24) h, avg(rating) r from tickets")[0]
    perf = q("select u.name, count(t.id) total, sum(t.status=2) done from users u left join tickets t on t.tech=u.id where u.role='tech' group by u.id")
    ts = mine()
    return page("""<h2>التقارير</h2>{{cards}}<div class=two><div class=box><h3>حجم البلاغات شهريا</h3>{{months}}</div><div class=box><h3>أنواع المشاكل</h3>{{donut}}</div></div>
    <div class=box><h3>حسب الأولوية</h3>{% for p in PRIOS %}{% set n=ts|selectattr('prio','equalto',p)|list|length %}<a class=key href="/tickets?pr={{p}}">{{p}}: {{n}}<div class=bar style="width:{{100*n/(ts|length or 1)}}%"></div></a>{% endfor %}</div><div class=grid><div class=box>متوسط وقت الحل بالساعات<div class=num>{{'%.1f'|format(avg.h) if avg.h is not none else '-'}}</div></div>
    <div class=box>متوسط التقييم<div class=num>{{'%.1f'|format(avg.r) if avg.r else '-'}}</div></div></div>
    <div class="box scroll"><table><tr><th>الفني<th>البلاغات<th>المغلقة</tr>{% for p in perf %}<tr><td>{{p.name}}<td>{{p.total}}<td>{{p.done or 0}}</tr>{% endfor %}</table></div>""", avg=avg, perf=perf, ts=ts, cards=cards(ts), months=months(ts), donut=donut(ts))

if __name__ == "__main__": app.run()
