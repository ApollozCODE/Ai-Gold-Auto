import os
from dotenv import load_dotenv

load_dotenv()
e = os.getenv
MT5_LOGIN = int(e("MT5_LOGIN", "0")); MT5_PASSWORD = e("MT5_PASSWORD", "")
MT5_SERVER = e("MT5_SERVER", ""); MT5_PATH = e("MT5_PATH", "")
SYMBOL = e("SYMBOL", "XAUUSD"); LOT = float(e("LOT", "0.01"))
TP_USD = float(e("TP_USD", "10")); SL_USD = float(e("SL_USD", "2"))
THRESHOLD = float(e("THRESHOLD", "0.75"))
DRY_RUN = e("DRY_RUN", "true").lower() != "false"
MAX_POSITIONS = int(e("MAX_POSITIONS", "1")); MAX_SPREAD = float(e("MAX_SPREAD", "0.6"))
MAX_DAILY_LOSS = float(e("MAX_DAILY_LOSS", "5")); MAGIC = 750075
ANTHROPIC_API_KEY = e("ANTHROPIC_API_KEY", ""); LLM_MODEL = e("LLM_MODEL", "claude-sonnet-5-5")
DASH_HOST = e("DASH_HOST", "127.0.0.1"); DASH_PORT = int(e("DASH_PORT", "8000"))
MT5_COMMON_FILES = e("MT5_COMMON_FILES", "")  # ว่าง = หาโฟลเดอร์ Common\Files ของ MT5 อัตโนมัติ
DASH_PASSWORD = e("DASH_PASSWORD", ""); DASH_SECRET = e("DASH_SECRET", "")
DASH_HTTPS = e("DASH_HTTPS", "false").lower() == "true"; SESSION_HOURS = int(e("SESSION_HOURS", "12"))
