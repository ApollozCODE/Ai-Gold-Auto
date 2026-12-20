import threading
import uvicorn
from bot import config as C, engine

if __name__ == "__main__":
    if C.DASH_PASSWORD and len(C.DASH_PASSWORD) < 8:
        raise SystemExit("DASH_PASSWORD ต้องยาวอย่างน้อย 8 ตัวอักษร")
    if C.DASH_HOST not in ("127.0.0.1", "localhost") and not C.DASH_PASSWORD:
        raise SystemExit("เปิด UI ออกนอกเครื่อง (DASH_HOST) ต้องตั้ง DASH_PASSWORD ใน .env ก่อน")
    threading.Thread(target=engine.run, daemon=True).start()
    print(f"Dashboard: http://{C.DASH_HOST}:{C.DASH_PORT}  |  โหมด: {'DRY_RUN (จำลอง)' if C.DRY_RUN else 'LIVE (เทรดจริง)'}")
    uvicorn.run("dashboard.app:app", host=C.DASH_HOST, port=C.DASH_PORT, log_level="warning")
