import os
from fastapi import FastAPI
from fastapi.responses import FileResponse
from bot.engine import LOCK, STATE

app = FastAPI()
HTML = os.path.join(os.path.dirname(__file__), "index.html")


@app.get("/")
def index(): return FileResponse(HTML)


@app.get("/api/state")
def state():
    with LOCK: return dict(STATE)


@app.post("/api/pause")
def pause(): STATE["paused"] = True; return {"ok": True}


@app.post("/api/resume")
def resume(): STATE["paused"] = False; return {"ok": True}
