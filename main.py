import threading
import uvicorn
from bot import config as C, engine

if __name__ == "__main__":
    threading.Thread(target=engine.run, daemon=True).start()
    print(f"Dashboard: http://{C.DASH_HOST}:{C.DASH_PORT}  |  โหมด: {'DRY_RUN (จำลอง)' if C.DRY_RUN else 'LIVE (เทรดจริง)'}")
    uvicorn.run("dashboard.app:app", host=C.DASH_HOST, port=C.DASH_PORT, log_level="warning")
