import datetime as dt
import os
import MetaTrader5 as mt5
import pandas as pd
from . import config as C

TF = {"W1": mt5.TIMEFRAME_W1, "D1": mt5.TIMEFRAME_D1, "H4": mt5.TIMEFRAME_H4,
      "H1": mt5.TIMEFRAME_H1, "M15": mt5.TIMEFRAME_M15}


def connect():
    kw = dict(login=C.MT5_LOGIN, password=C.MT5_PASSWORD, server=C.MT5_SERVER)
    if C.MT5_PATH:
        kw["path"] = C.MT5_PATH
    if not mt5.initialize(**kw):
        raise RuntimeError(f"login MT5 ไม่สำเร็จ: {mt5.last_error()}")
    if not mt5.symbol_select(C.SYMBOL, True):
        raise RuntimeError(f"ไม่พบสัญลักษณ์ {C.SYMBOL} ในโบรกเกอร์นี้")


def candles(n=300):
    out = {}
    for k, tf in TF.items():
        r = mt5.copy_rates_from_pos(C.SYMBOL, tf, 0, n)
        if r is None or len(r) < 80:
            raise RuntimeError(f"โหลดแท่งเทียน {k} ไม่ครบ")
        df = pd.DataFrame(r)
        df["time"] = pd.to_datetime(df["time"], unit="s")
        out[k] = df.iloc[:-1].reset_index(drop=True)  # ตัดแท่งที่ยังไม่ปิด
    return out


def common_files():
    """โฟลเดอร์ Common\\Files ของ MT5 (ที่ MQL5 อ่านได้ด้วย FILE_COMMON)"""
    p = C.MT5_COMMON_FILES or os.path.join(mt5.terminal_info().commondata_path, "Files")
    os.makedirs(p, exist_ok=True)
    return p


def account():
    a = mt5.account_info()
    return dict(balance=a.balance, equity=a.equity, profit=a.profit, login=a.login, server=a.server)


def positions():
    ps = mt5.positions_get(symbol=C.SYMBOL) or []
    return [dict(ticket=p.ticket, side="BUY" if p.type == 0 else "SELL", volume=p.volume,
                 open=p.price_open, sl=p.sl, tp=p.tp, profit=p.profit)
            for p in ps if p.magic == C.MAGIC]


def spread():
    t = mt5.symbol_info_tick(C.SYMBOL)
    return t.ask - t.bid


def today_pnl():
    now = dt.datetime.now(dt.timezone.utc)
    deals = mt5.history_deals_get(now - dt.timedelta(days=2), now + dt.timedelta(days=1)) or []
    return sum(d.profit + d.commission + d.swap for d in deals if d.magic == C.MAGIC
               and dt.datetime.fromtimestamp(d.time, dt.timezone.utc).date() == now.date())


def send(side):
    info, t = mt5.symbol_info(C.SYMBOL), mt5.symbol_info_tick(C.SYMBOL)
    buy = side == "BUY"
    price = t.ask if buy else t.bid
    sl = price - C.SL_USD if buy else price + C.SL_USD
    tp = price + C.TP_USD if buy else price - C.TP_USD
    req = dict(action=mt5.TRADE_ACTION_DEAL, symbol=C.SYMBOL, volume=C.LOT,
               type=mt5.ORDER_TYPE_BUY if buy else mt5.ORDER_TYPE_SELL, price=price,
               sl=round(sl, info.digits), tp=round(tp, info.digits), deviation=20,
               magic=C.MAGIC, comment="ai-consensus", type_time=mt5.ORDER_TIME_GTC)
    r = None
    for fill in (mt5.ORDER_FILLING_IOC, mt5.ORDER_FILLING_FOK):
        req["type_filling"] = fill
        r = mt5.order_send(req)
        if r and r.retcode == mt5.TRADE_RETCODE_DONE:
            return True, f"ticket {r.order} @ {price}"
    return False, f"retcode={getattr(r, 'retcode', None)} {getattr(r, 'comment', '')}"
