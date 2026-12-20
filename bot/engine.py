import datetime as dt, json, os, threading, time
from . import agents, config as C, mt5_client as M

HIST = "data/history.json"
LOCK = threading.Lock()
STATE = dict(mode="DRY_RUN" if C.DRY_RUN else "LIVE", paused=False, status="กำลังเชื่อมต่อ MT5", error=None,
             threshold=C.THRESHOLD, symbol=C.SYMBOL, last=None, history=[], account=None, positions=[])


def consensus(votes):
    """นับเสียงต่อจำนวน AI ทั้งหมด (HOLD นับเป็นไม่เห็นด้วย) ต้อง >= THRESHOLD ถึงจะออกสัญญาณ"""
    n = len(votes); cnt = {k: sum(v["vote"] == k for v in votes) for k in ("BUY", "SELL", "HOLD")}
    lead = "BUY" if cnt["BUY"] >= cnt["SELL"] else "SELL"
    pct = cnt[lead] / n
    return (lead if pct >= C.THRESHOLD else "HOLD"), lead, pct, cnt


def _c(x): return str(x).replace("\n", " ").replace("|", "/")


def write_state():
    """เขียนสถานะให้แผง MT5 (mql5/AI_Gold_Panel.mq5) อ่าน — เรียกทุก ~15 วินาทีเป็น heartbeat"""
    try:
        L = STATE["last"]
        out = [f"updated={int(time.time())}", f"mode={STATE['mode']}", f"paused={int(STATE['paused'])}", f"threshold={C.THRESHOLD}"]
        if L:
            out += [f"decision={L['decision']}", f"lead={L['lead']}", f"pct={L['pct']:.4f}",
                    f"buy={L['counts']['BUY']}", f"sell={L['counts']['SELL']}", f"hold={L['counts']['HOLD']}",
                    f"action={_c(L['action'])}", f"note={_c(L['note'])}", f"time={L['time']}"]
            out += [f"ag{i}={_c(v['name'])}|{v['vote']}|{v['conf']}|{_c(v['reason'])}" for i, v in enumerate(L["votes"])]
        dst = os.path.join(M.common_files(), "ai_gold_bot_state.txt")
        tmp = dst + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(out) + "\n")
        try: os.replace(tmp, dst)
        except PermissionError:  # MT5 กำลังเปิดไฟล์อยู่ — เขียนทับตรงๆ
            with open(dst, "w", encoding="utf-8", newline="\n") as f: f.write("\n".join(out) + "\n")
    except Exception as e:
        STATE["error"] = f"เขียนไฟล์สถานะให้ MT5 ไม่สำเร็จ: {e}"


def risk_block():
    if len(M.positions()) >= C.MAX_POSITIONS: return "มีออเดอร์เปิดอยู่ครบจำนวนแล้ว"
    if M.spread() > C.MAX_SPREAD: return f"สเปรดกว้างเกินกำหนด ({M.spread():.2f})"
    if M.today_pnl() <= -C.MAX_DAILY_LOSS: return "ขาดทุนวันนี้ถึงลิมิต หยุดเทรดวันนี้"
    return None


def cycle(d):
    votes = agents.run_all(d)
    decision, lead, pct, cnt = consensus(votes)
    action, note = "ไม่เข้าออเดอร์", f"เห็นตรงกัน {pct:.0%} ต่ำกว่าเกณฑ์ {C.THRESHOLD:.0%}"
    if decision != "HOLD":
        block = risk_block()
        if block: action, note = "ถูกบล็อกโดยระบบความเสี่ยง", block
        elif C.DRY_RUN: action, note = f"จำลอง {decision}", "DRY_RUN: ไม่ได้ส่งออเดอร์จริง"
        else:
            ok, msg = M.send(decision)
            action, note = (f"ส่ง {decision}" if ok else f"ส่ง {decision} ไม่สำเร็จ"), msg
    rec = dict(time=dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), decision=decision, lead=lead, pct=pct,
               counts=cnt, action=action, note=note, votes=votes, price=float(d["M15"].close.iloc[-1]))
    with LOCK:
        STATE["last"] = rec
        STATE["history"] = (STATE["history"] + [{k: v for k, v in rec.items() if k != "votes"}])[-200:]
    os.makedirs("data", exist_ok=True)
    json.dump(STATE["history"], open(HIST, "w"), ensure_ascii=False)


def run():
    try: STATE["history"] = json.load(open(HIST))
    except Exception: pass
    try: M.connect()
    except Exception as e:
        STATE.update(status="เชื่อมต่อไม่สำเร็จ", error=str(e)); return
    last_bar = None
    while True:
        try:
            d = M.candles(); bar = d["M15"].time.iloc[-1]
            with LOCK:
                STATE.update(account=M.account(), positions=M.positions(), error=None,
                             status="หยุดชั่วคราว" if STATE["paused"] else "กำลังทำงาน")
            if bar != last_bar and not STATE["paused"]:  # วิเคราะห์ 1 รอบต่อ 1 แท่ง M15
                last_bar = bar; cycle(d)
            write_state()
        except Exception as e:
            STATE["error"] = str(e)
        time.sleep(15)
