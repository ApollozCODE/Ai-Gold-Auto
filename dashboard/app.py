import asyncio, hashlib, hmac, os, secrets, time
from collections import defaultdict
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel
from bot import config as C
from bot.engine import LOCK, STATE

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
D = os.path.dirname(__file__)
PASSWORD = C.DASH_PASSWORD
if not PASSWORD:  # ไม่ตั้งรหัส = สุ่มให้ใหม่ทุกครั้งที่เปิดบอท
    PASSWORD = secrets.token_urlsafe(9)
    print(f"[dashboard] ไม่ได้ตั้ง DASH_PASSWORD — รหัสผ่านชั่วคราวครั้งนี้: {PASSWORD}")
SECRET = (C.DASH_SECRET or secrets.token_hex(32)).encode()
FAILS = defaultdict(list)  # ip -> เวลาที่กรอกผิด
OPEN = ("/login", "/api/login", "/api/logout")


def _sig(exp): return hmac.new(SECRET, exp.encode(), hashlib.sha256).hexdigest()


def make_token():
    exp = str(int(time.time()) + C.SESSION_HOURS * 3600)
    return f"{exp}.{_sig(exp)}"


def valid(tok):
    exp, _, sig = (tok or "").partition(".")
    return bool(sig) and hmac.compare_digest(sig, _sig(exp)) and int(exp) > time.time()


def locked(ip):
    now = time.time(); FAILS[ip] = [t for t in FAILS[ip] if now - t < 300]
    return len(FAILS[ip]) >= 5


@app.middleware("http")
async def guard(request: Request, call_next):
    p = request.url.path
    if p in OPEN or valid(request.cookies.get("session")):
        r = await call_next(request)
    elif p.startswith("/api/"):
        r = JSONResponse({"error": "unauthorized"}, status_code=401)
    else:
        r = RedirectResponse("/login")
    r.headers["X-Frame-Options"] = "DENY"; r.headers["Cache-Control"] = "no-store"
    return r


class Login(BaseModel):
    password: str


@app.get("/login")
def login_page(request: Request):
    if valid(request.cookies.get("session")): return RedirectResponse("/")
    return FileResponse(os.path.join(D, "login.html"))


@app.post("/api/login")
async def login(body: Login, request: Request):
    ip = request.client.host if request.client else "?"
    if locked(ip):
        return JSONResponse({"error": "กรอกผิดหลายครั้งเกินไป รอ 5 นาทีแล้วลองใหม่"}, status_code=429)
    if not hmac.compare_digest(body.password.encode(), PASSWORD.encode()):
        FAILS[ip].append(time.time()); await asyncio.sleep(1)
        return JSONResponse({"error": "รหัสผ่านไม่ถูกต้อง"}, status_code=401)
    FAILS.pop(ip, None)
    r = JSONResponse({"ok": True})
    r.set_cookie("session", make_token(), httponly=True, samesite="strict", secure=C.DASH_HTTPS, max_age=C.SESSION_HOURS * 3600)
    return r


@app.post("/api/logout")
def logout():
    r = JSONResponse({"ok": True}); r.delete_cookie("session"); return r


@app.get("/")
def index(): return FileResponse(os.path.join(D, "index.html"))


@app.get("/api/state")
def state():
    with LOCK: return dict(STATE)


@app.post("/api/pause")
def pause(): STATE["paused"] = True; return {"ok": True}


@app.post("/api/resume")
def resume(): STATE["paused"] = False; return {"ok": True}
