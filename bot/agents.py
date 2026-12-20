"""AI 16 ตัว: สายคำนวณ 11 ตัว (กฎ/อินดิเคเตอร์) + สาย LLM 5 ตัว (Claude อ่านกราฟ/แท่งเทียน)
ทุกตัวโหวต BUY / SELL / HOLD"""
import base64, io, json
import concurrent.futures as cf
import numpy as np
import pandas as pd
from . import config as C

BUY, SELL, HOLD = "BUY", "SELL", "HOLD"


def vote(name, v, conf, reason):
    return dict(name=name, vote=v, conf=round(float(conf), 2), reason=reason)


# ---------- อินดิเคเตอร์ ----------
def ema(s, n): return s.ewm(span=n, adjust=False).mean()


def rsi(c, n=14):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def atr(df, n=14):
    pc = df.close.shift()
    tr = pd.concat([df.high - df.low, (df.high - pc).abs(), (df.low - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def adx(df, n=14):
    up, dn = df.high.diff(), -df.low.diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=df.index)
    mdm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=df.index)
    a = atr(df, n)
    pdi, mdi = 100 * pdm.ewm(alpha=1 / n, adjust=False).mean() / a, 100 * mdm.ewm(alpha=1 / n, adjust=False).mean() / a
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return dx.ewm(alpha=1 / n, adjust=False).mean()


# ---------- สายคำนวณ 11 ตัว ----------
def trend(tf):
    def f(d):
        c = d[tf].close; e20, e50 = ema(c, 20), ema(c, 50)
        up = c.iloc[-1] > e50.iloc[-1] and e20.iloc[-1] > e50.iloc[-1] and e50.iloc[-1] > e50.iloc[-5]
        dn = c.iloc[-1] < e50.iloc[-1] and e20.iloc[-1] < e50.iloc[-1] and e50.iloc[-1] < e50.iloc[-5]
        if up: return vote(f"Trend {tf}", BUY, .8, "ราคาเหนือ EMA50 และเส้นชี้ขึ้น")
        if dn: return vote(f"Trend {tf}", SELL, .8, "ราคาใต้ EMA50 และเส้นชี้ลง")
        return vote(f"Trend {tf}", HOLD, .5, "ไม่มีเทรนด์ชัดเจน")
    return f


def ema_cross(d):
    c = d["M15"].close; a, b = ema(c, 20).iloc[-1], ema(c, 50).iloc[-1]
    return vote("EMA 20/50 M15", BUY if a > b else SELL, .6, "EMA20 เหนือ EMA50" if a > b else "EMA20 ใต้ EMA50")


def rsi_agent(d):
    r = rsi(d["H1"].close).iloc[-1]
    if 50 < r < 70: return vote("RSI H1", BUY, .6, f"RSI {r:.0f} โมเมนตัมขึ้น ยังไม่ overbought")
    if 30 < r < 50: return vote("RSI H1", SELL, .6, f"RSI {r:.0f} โมเมนตัมลง ยังไม่ oversold")
    return vote("RSI H1", HOLD, .5, f"RSI {r:.0f} สุดโต่ง เสี่ยงกลับตัว")


def macd_agent(d):
    c = d["H1"].close; m = ema(c, 12) - ema(c, 26); h = m - ema(m, 9)
    if h.iloc[-1] > 0 and h.iloc[-1] > h.iloc[-2]: return vote("MACD H1", BUY, .7, "histogram บวกและเพิ่มขึ้น")
    if h.iloc[-1] < 0 and h.iloc[-1] < h.iloc[-2]: return vote("MACD H1", SELL, .7, "histogram ลบและลดลง")
    return vote("MACD H1", HOLD, .5, "โมเมนตัมไม่ชัด")


def donchian(d):
    df = d["M15"]; mid = (df.high.rolling(20).max() + df.low.rolling(20).min()) / 2
    c = df.close.iloc[-1]
    if c > mid.iloc[-1] and mid.iloc[-1] >= mid.iloc[-5]: return vote("Donchian M15", BUY, .6, "ราคาเหนือกึ่งกลางช่วง 20 แท่งที่ยกขึ้น")
    if c < mid.iloc[-1] and mid.iloc[-1] <= mid.iloc[-5]: return vote("Donchian M15", SELL, .6, "ราคาใต้กึ่งกลางช่วง 20 แท่งที่ลดลง")
    return vote("Donchian M15", HOLD, .4, "ราคาแกว่งในกรอบ")


def sr_agent(d):
    h, a, px = d["H1"].tail(200), atr(d["H1"]).iloc[-1], d["M15"].close.iloc[-1]
    hi = h.high[h.high == h.high.rolling(11, center=True).max()]
    lo = h.low[h.low == h.low.rolling(11, center=True).min()]
    s, r = lo[lo < px].max(), hi[hi > px].min()
    if pd.notna(s) and px - s <= .8 * a: return vote("แนวรับ/แนวต้าน H1", BUY, .7, f"ใกล้แนวรับ {s:.2f}")
    if pd.notna(r) and r - px <= .8 * a: return vote("แนวรับ/แนวต้าน H1", SELL, .7, f"ใกล้แนวต้าน {r:.2f}")
    return vote("แนวรับ/แนวต้าน H1", HOLD, .5, "ราคาอยู่กลางโซน ยังไม่ถึงแนวสำคัญ")


def adx_agent(d):
    x = adx(d["H1"]).iloc[-1]; c = d["H1"].close
    if x < 20: return vote("ADX H1", HOLD, .6, f"ADX {x:.0f} ตลาดไม่มีเทรนด์ ไม่เข้า")
    up = ema(c, 20).iloc[-1] > ema(c, 50).iloc[-1]
    return vote("ADX H1", BUY if up else SELL, .7, f"ADX {x:.0f} เทรนด์แข็งแรง")


QUANT = [trend(tf) for tf in ("W1", "D1", "H4", "H1", "M15")] + [ema_cross, rsi_agent, macd_agent, donchian, sr_agent, adx_agent]

# ---------- สาย LLM 5 ตัว ----------
PERSONAS = {
    "AI อ่านภาพกราฟ": "คุณเห็นภาพกราฟ M15 และ H1 ให้หาเทรนด์ แนวรับแนวต้าน และรูปแบบราคา",
    "AI Price Action": "คุณวิเคราะห์แท่งเทียนล่าสุด: แท่งกลืน, pin bar, การทะลุหรือหลอกทะลุแนว",
    "AI หลายไทม์เฟรม": "คุณตรวจว่า W1/D1/H4/H1/M15 เห็นไปทางเดียวกันหรือไม่ เข้าเฉพาะเมื่อสอดคล้อง",
    "AI ผู้คุมความเสี่ยง": f"คุณประเมินว่า SL ${C.SL_USD} / TP ${C.TP_USD} สมเหตุสมผลกับความผันผวน (ATR) ตอนนี้หรือไม่ ถ้าไม่ให้ HOLD",
    "AI ฝ่ายค้าน": "คุณหาเหตุผลที่ไม่ควรเข้าออเดอร์ ถ้าเหตุผลไม่หนักพอจึงโหวตตามเทรนด์หลัก",
}
_client = None


def snapshot(d):
    L = []
    for tf in ("W1", "D1", "H4", "H1", "M15"):
        df = d[tf]; c = df.close
        L.append(f"{tf}: close={c.iloc[-1]:.2f} ema20={ema(c,20).iloc[-1]:.2f} ema50={ema(c,50).iloc[-1]:.2f} rsi={rsi(c).iloc[-1]:.0f} atr={atr(df).iloc[-1]:.2f}")
    for tf, n in (("M15", 20), ("H1", 12)):
        L.append(f"{tf} ล่าสุด {n} แท่ง (O,H,L,C): " + " | ".join(f"{r.open:.1f},{r.high:.1f},{r.low:.1f},{r.close:.1f}" for r in d[tf].tail(n).itertuples()))
    return "\n".join(L)


def chart_png(d):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(2, 1, figsize=(10, 8))
    for ax, tf in zip(axs, ("M15", "H1")):
        df = d[tf].tail(80).reset_index(drop=True); x = range(len(df))
        ax.vlines(x, df.low, df.high, lw=1, color="#444")
        ax.vlines(x, df.open, df.close, lw=4, color=["#0E8F6B" if c >= o else "#C2412D" for o, c in zip(df.open, df.close)])
        ax.plot(x, ema(d[tf].close, 20).tail(80).values, lw=1, label="EMA20")
        ax.plot(x, ema(d[tf].close, 50).tail(80).values, lw=1, label="EMA50")
        ax.set_title(tf); ax.legend(loc="upper left")
    buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=80); plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()


def llm_agent(name, persona, d, img):
    global _client
    try:
        import anthropic
        _client = _client or anthropic.Anthropic(api_key=C.ANTHROPIC_API_KEY)
        content = []
        if name == "AI อ่านภาพกราฟ":
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": img}})
        content.append({"type": "text", "text": snapshot(d) + '\n\nควรเข้า BUY, SELL หรือ HOLD ในแท่ง M15 ถัดไป? เทรดตามเทรนด์ ถ้าไม่ชัดให้ HOLD\nตอบ JSON เท่านั้น: {"vote":"BUY|SELL|HOLD","confidence":0.0-1.0,"reason":"ประโยคเดียว"}'})
        r = _client.messages.create(model=C.LLM_MODEL, max_tokens=300, system=f"คุณคือ {name} ในทีมเทรดทอง {C.SYMBOL}. {persona}", messages=[{"role": "user", "content": content}])
        t = r.content[0].text; j = json.loads(t[t.find("{"): t.rfind("}") + 1])
        v = str(j["vote"]).upper()
        return vote(name, v if v in (BUY, SELL) else HOLD, j.get("confidence", .5), str(j.get("reason", ""))[:200])
    except Exception as ex:  # ผิดพลาด = HOLD (ปลอดภัยไว้ก่อน และยังนับในตัวหาร)
        return vote(name, HOLD, 0, f"error: {str(ex)[:80]}")


def _safe(f, d):
    try: return f(d)
    except Exception as ex: return vote(getattr(f, "__name__", "agent"), HOLD, 0, f"error: {str(ex)[:80]}")


def run_all(d):
    use_llm = bool(C.ANTHROPIC_API_KEY)
    img = chart_png(d) if use_llm else None
    with cf.ThreadPoolExecutor(16) as ex:
        fs = [ex.submit(_safe, f, d) for f in QUANT]
        if use_llm:
            fs += [ex.submit(llm_agent, n, p, d, img) for n, p in PERSONAS.items()]
        return [f.result() for f in fs]
