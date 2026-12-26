import os, sqlite3, hashlib, secrets, html
from contextlib import contextmanager
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.middleware.sessions import SessionMiddleware

APP_NAME = "TaskEarn-BD"
DB_PATH = os.getenv("DB_PATH", "taskearn.db")
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
TASK_REWARD = 1.50
MIN_WITHDRAW = 200.00

app = FastAPI(title=APP_NAME)
app.add_middleware(SessionMiddleware, secret_key=os.getenv("SESSION_SECRET", "dev-only-change-this-secret"), https_only=os.getenv("COOKIE_SECURE", "false").lower()=="true", same_site="lax")

@contextmanager
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally: conn.close()

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT, balance REAL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, title TEXT, description TEXT, active INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS submissions(id INTEGER PRIMARY KEY, user_id INTEGER, task_id INTEGER, proof TEXT, status TEXT DEFAULT 'pending');
        CREATE TABLE IF NOT EXISTS withdrawals(id INTEGER PRIMARY KEY, user_id INTEGER, amount REAL, method TEXT, account TEXT, status TEXT DEFAULT 'pending');
        """)
        if c.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0:
            c.execute("INSERT INTO tasks(title,description) VALUES(?,?)", ("নমুনা কাজ: একটি ছোট জরিপ", "নমুনা কাজের নির্দেশনা পড়ুন এবং আপনার মতামত লিখে জমা দিন। এটি পরীক্ষামূলক কাজ।"))

init_db()

def pw_hash(p): return hashlib.pbkdf2_hmac("sha256", p.encode(), b"taskearn-salt-v1", 180000).hex()
def esc(v): return html.escape(str(v or ""), quote=True)
def page(body, user=None):
    nav = '<a href="/">হোম</a> · <a href="/dashboard">ড্যাশবোর্ড</a> · <a href="/logout">লগআউট</a>' if user else '<a href="/login">লগইন</a> · <a href="/register">রেজিস্টার</a>'
    return HTMLResponse(f"""<!doctype html><html lang="bn"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{APP_NAME}</title><style>
    body{{font-family:system-ui,sans-serif;background:#0b1714;color:#eef8f2;margin:0;padding:18px}}main{{max-width:760px;margin:auto}}header,.card{{background:#142720;padding:18px;border-radius:14px;margin:12px 0}}a{{color:#8ee6b2}}input,textarea,select,button{{box-sizing:border-box;width:100%;padding:12px;margin:7px 0;border-radius:8px;border:1px solid #557365;background:#102019;color:white}}button{{background:#16834c;border:0;font-weight:bold}}small{{color:#b9cfc2}}.muted{{color:#b9cfc2}}.ok{{color:#8ee6b2}}.warn{{color:#ffd28a}}
    </style><main><header><h2>🌿 {APP_NAME}</h2><nav>{nav}</nav></header>{body}<p class="muted"><small>পরীক্ষামূলক সংস্করণ। কোনো আয় বা পেমেন্ট নিশ্চিত নয়।</small></p></main></html>""")

def current_user(request):
    uid = request.session.get("uid")
    if not uid: return None
    with db() as c: return c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return page("""<section class="card"><h2>কাজ করুন, কাজ জমা দিন</h2><p>প্রতিটি অনুমোদিত পরীক্ষামূলক কাজের জন্য ৳১.৫০ হিসাব দেখানো হবে। সর্বনিম্ন উত্তোলন অনুরোধ ৳২০০।</p><p class="warn">এটি শুধু ডেমো। বাস্তব আয়, বিজ্ঞাপনে ক্লিক, ভুয়া লাইক/ভিউ বা ডিপোজিট-ভিত্তিক আয় নয়।</p><a href="/register">শুরু করুন →</a></section>""", current_user(request))

@app.get("/register", response_class=HTMLResponse)
def register_form():
    return page("""<section class="card"><h3>নতুন অ্যাকাউন্ট</h3><form method="post"><input name="username" placeholder="ইউজারনেম" required minlength="3"><input name="password" type="password" placeholder="পাসওয়ার্ড (কমপক্ষে ৮ অক্ষর)" required minlength="8"><button>রেজিস্টার</button></form></section>""")

@app.post("/register")
def register(username: str=Form(...), password: str=Form(...)):
    username=username.strip()
    if len(username)<3 or len(password)<8: return page('<section class="card">ইউজারনেম বা পাসওয়ার্ডের দৈর্ঘ্য ঠিক নয়। <a href="/register">আবার চেষ্টা করুন</a></section>')
    try:
        with db() as c: c.execute("INSERT INTO users(username,password) VALUES(?,?)",(username,pw_hash(password)))
    except sqlite3.IntegrityError: return page('<section class="card">এই ইউজারনেম আছে। <a href="/register">আবার চেষ্টা করুন</a></section>')
    return RedirectResponse("/login",303)

@app.get("/login", response_class=HTMLResponse)
def login_form():
    return page("""<section class="card"><h3>লগইন</h3><form method="post"><input name="username" placeholder="ইউজারনেম" required><input name="password" type="password" placeholder="পাসওয়ার্ড" required><button>লগইন</button></form></section>""")

@app.post("/login")
def login(request: Request, username: str=Form(...), password: str=Form(...)):
    with db() as c: u=c.execute("SELECT * FROM users WHERE username=?",(username.strip(),)).fetchone()
    if not u or not secrets.compare_digest(u["password"],pw_hash(password)):
        return page('<section class="card">লগইন তথ্য ভুল। <a href="/login">আবার চেষ্টা করুন</a></section>')
    request.session["uid"]=u["id"]
    return RedirectResponse("/dashboard",303)

@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/",303)

@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    u=current_user(request)
    if not u: return RedirectResponse("/login",303)
    with db() as c:
        tasks=c.execute("SELECT * FROM tasks WHERE active=1").fetchall()
        subs=c.execute("SELECT s.*,t.title FROM submissions s JOIN tasks t ON t.id=s.task_id WHERE user_id=? ORDER BY s.id DESC",(u["id"],)).fetchall()
        withdrawals=c.execute("SELECT * FROM withdrawals WHERE user_id=? ORDER BY id DESC",(u["id"],)).fetchall()
    task_html="".join(f'<div class="card"><b>{esc(t["title"])}</b><p>{esc(t["description"])}</p><form method="post" action="/submit"><input type="hidden" name="task_id" value="{t["id"]}"><textarea name="proof" placeholder="কাজের প্রমাণ/উত্তর লিখুন" required></textarea><button>জমা দিন</button></form></div>' for t in tasks) or "<p>এখন কোনো কাজ নেই।</p>"
    sub_html="".join(f'<p>{esc(s["title"])} — {esc(s["status"])}</p>' for s in subs) or "<p>এখনো কাজ জমা দেননি।</p>"
    w_html="".join(f'<p>৳{w["amount"]:.2f} · {esc(w["method"])} · {esc(w["status"])}</p>' for w in withdrawals) or "<p>কোনো উত্তোলন অনুরোধ নেই।</p>"
    body=f'<section class="card"><h3>স্বাগতম, {esc(u["username"])}</h3><h2>ব্যালেন্স: ৳{u["balance"]:.2f}</h2><small>অনুমোদিত কাজের পুরস্কার: ৳{TASK_REWARD:.2f} · সর্বনিম্ন উত্তোলন: ৳{MIN_WITHDRAW:.0f}</small></section><h3>উপলভ্য কাজ</h3>{task_html}<section class="card"><h3>উত্তোলনের অনুরোধ</h3><form method="post" action="/withdraw"><input name="amount" type="number" min="200" step=".01" placeholder="টাকার পরিমাণ" required><select name="method"><option>bKash</option><option>Nagad</option><option>Rocket</option></select><input name="account" placeholder="আপনার পেমেন্ট নম্বর" required><button>অনুরোধ জমা দিন</button></form></section><section class="card"><h3>আমার জমা দেওয়া কাজ</h3>{sub_html}<h3>উত্তোলনের ইতিহাস</h3>{w_html}</section>'
    return page(body,u)

@app.post("/submit")
def submit(request: Request, task_id: int=Form(...), proof: str=Form(...)):
    u=current_user(request)
    if not u: return RedirectResponse("/login",303)
    if not proof.strip(): return RedirectResponse("/dashboard",303)
    with db() as c:
        task=c.execute("SELECT id FROM tasks WHERE id=? AND active=1",(task_id,)).fetchone()
        if task: c.execute("INSERT INTO submissions(user_id,task_id,proof) VALUES(?,?,?)",(u["id"],task_id,proof.strip()[:2000]))
    return RedirectResponse("/dashboard",303)

@app.post("/withdraw")
def withdraw(request: Request, amount: float=Form(...), method: str=Form(...), account: str=Form(...)):
    u=current_user(request)
    if not u: return RedirectResponse("/login",303)
    if amount<MIN_WITHDRAW or amount>u["balance"] or method not in ("bKash","Nagad","Rocket") or len(account.strip())<8:
        return page('<section class="card">পরিমাণ, ব্যালেন্স বা নম্বর সঠিক নয়। <a href="/dashboard">ফিরে যান</a></section>',u)
    with db() as c:
        c.execute("UPDATE users SET balance=balance-? WHERE id=?",(amount,u["id"]))
        c.execute("INSERT INTO withdrawals(user_id,amount,method,account) VALUES(?,?,?,?)",(u["id"],amount,method,account.strip()))
    return RedirectResponse("/dashboard",303)

def admin_ok(request): return request.session.get("admin") is True

@app.get("/admin", response_class=HTMLResponse)
def admin(request: Request):
    if not admin_ok(request):
        return page("""<section class="card"><h3>Admin Login</h3><form method="post" action="/admin/login"><input name="username" placeholder="Admin username"><input name="password" type="password" placeholder="Admin password"><button>Login</button></form></section>""")
    with db() as c:
        subs=c.execute("SELECT s.*,u.username,t.title FROM submissions s JOIN users u ON u.id=s.user_id JOIN tasks t ON t.id=s.task_id ORDER BY s.id").fetchall()
        ws=c.execute("SELECT w.*,u.username FROM withdrawals w JOIN users u ON u.id=w.user_id ORDER BY w.id").fetchall()
    shtml="".join(f'<div class="card"><b>#{s["id"]} {esc(s["username"])} — {esc(s["title"])}</b><p>{esc(s["proof"])}</p><p>অবস্থা: {esc(s["status"])}</p><form method="post" action="/admin/submission"><input type="hidden" name="sid" value="{s["id"]}"><button name="decision" value="approve">Approve (+৳1.50)</button><button name="decision" value="reject">Reject</button></form></div>' for s in subs) or "<p>কোনো জমা নেই।</p>"
    whtml="".join(f'<div class="card">#{w["id"]} {esc(w["username"])} · ৳{w["amount"]:.2f} · {esc(w["method"])} · {esc(w["account"])} · {esc(w["status"])}<form method="post" action="/admin/withdrawal"><input type="hidden" name="wid" value="{w["id"]}"><button name="decision" value="paid">Mark paid (ম্যানুয়াল)</button><button name="decision" value="reject">Reject + ফেরত</button></form></div>' for w in ws) or "<p>কোনো অনুরোধ নেই।</p>"
    return page(f'<section class="card"><h2>Admin Panel</h2><form method="post" action="/admin/task"><input name="title" placeholder="নতুন কাজের শিরোনাম" required><textarea name="description" placeholder="কাজের বিবরণ" required></textarea><button>কাজ যোগ করুন</button></form></section><h3>কাজ যাচাই</h3>{shtml}<h3>উত্তোলন যাচাই</h3>{whtml}')

@app.post("/admin/login")
def admin_login(request: Request, username: str=Form(...), password: str=Form(...)):
    if not ADMIN_PASSWORD: return page('<section class="card">Render-এ ADMIN_PASSWORD সেট করা হয়নি।</section>')
    if secrets.compare_digest(username,ADMIN_USERNAME) and secrets.compare_digest(password,ADMIN_PASSWORD):
        request.session["admin"]=True
        return RedirectResponse("/admin",303)
    return page('<section class="card">Admin login ভুল।</section>')

@app.post("/admin/task")
def admin_task(request: Request, title: str=Form(...), description: str=Form(...)):
    if not admin_ok(request): return RedirectResponse("/admin",303)
    with db() as c: c.execute("INSERT INTO tasks(title,description) VALUES(?,?)",(title.strip()[:120],description.strip()[:1000]))
    return RedirectResponse("/admin",303)

@app.post("/admin/submission")
def review_submission(request: Request, sid: int=Form(...), decision: str=Form(...)):
    if not admin_ok(request) or decision not in ("approve","reject"): return RedirectResponse("/admin",303)
    with db() as c:
        s=c.execute("SELECT * FROM submissions WHERE id=?",(sid,)).fetchone()
        if s and s["status"]=="pending":
            c.execute("UPDATE submissions SET status=? WHERE id=?",("approved" if decision=="approve" else "rejected",sid))
            if decision=="approve": c.execute("UPDATE users SET balance=balance+? WHERE id=?",(TASK_REWARD,s["user_id"]))
    return RedirectResponse("/admin",303)

@app.post("/admin/withdrawal")
def review_withdrawal(request: Request, wid: int=Form(...), decision: str=Form(...)):
    if not admin_ok(request) or decision not in ("paid","reject"): return RedirectResponse("/admin",303)
    with db() as c:
        w=c.execute("SELECT * FROM withdrawals WHERE id=?",(wid,)).fetchone()
        if w and w["status"]=="pending":
            c.execute("UPDATE withdrawals SET status=? WHERE id=?",("paid" if decision=="paid" else "rejected",wid))
            if decision=="reject": c.execute("UPDATE users SET balance=balance+? WHERE id=?",(w["amount"],w["user_id"]))
    return RedirectResponse("/admin",303)

@app.get("/health")
def health(): return {"status":"ok","app":APP_NAME}
