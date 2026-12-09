# -*- coding: utf-8 -*-
"""提醒日历 · 大跌反弹：上证指数跌超 2% → 下一个交易日标绿（研究：上证跳空低开、大跌之后会反弹吗？）。

用法：python drop_cal.py [--mode intraday|close|auto] [--no-push]
  intraday（北京 14:40）：按当时价格预判，跌超 2% 先标绿（标「盘中预判」），没跌够就撤掉预判。
  close   （北京 15:30）：按收盘价确认；同时用腾讯日线重算近一年多的历史大跌日和次日实际涨跌。
  auto：15:00 前按 intraday，之后按 close。
定时：tasks/setup_drop.ps1 注册「SignalDropCal」。
"""
import os, sys, json, argparse, datetime as dt
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import news_cal as N

TH = -2.0           # 研究口径：收盘跌幅 ≥ 2%
CODE = "sh000001"
ALERTS_UP = [{"scope": "大跌后反弹机会（沪指）", "cell": "沪指大跌后反弹", "lvl": "up", "rid": "drop"}]


def ev(day, nxt, chg, prelim, res=None):
    when = "盘中 14:40 沪指跌 %.2f%%（预判，15:30 收盘确认）" % -chg if prelim else "收盘沪指跌 %.2f%%" % -chg
    return {"src": "drop", "grp": "大跌", "ts": day + (" 14:40" if prelim else " 15:00"), "head": "上证指数" + ("盘中" if prelim else "收盘") + "跌 %.2f%%" % -chg,
            "why": when, "day": nxt, "chg": round(chg, 2), "prelim": prelim, "color": "green", "alerts": ALERTS_UP, "res": res or {}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="auto")
    ap.add_argument("--no-push", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.now(N.BJ).replace(tzinfo=None)
    mode = a.mode if a.mode != "auto" else ("intraday" if now.hour < 15 else "close")
    days = N.trade_days()
    today = pd.Timestamp(now.date())
    if today not in days:
        N.log("大跌检查：今天不是交易日"); return
    c = N.kline(CODE, 640)
    if c is None or c.index[-1] != today:
        N.log("大跌检查：没拿到今天的沪指行情"); return
    chg = (c.iloc[-1] / c.iloc[-2] - 1) * 100
    nxt = days[days > today][0].strftime("%Y-%m-%d")
    tds = today.strftime("%Y-%m-%d")

    old = json.load(open(N.OUT, encoding="utf-8"))
    sig = json.dumps(old, sort_keys=True, ensure_ascii=False)
    keep = [e for e in old["events"] if e.get("src", "rr") != "drop"]
    drops = [e for e in old["events"] if e.get("src") == "drop"]
    if mode == "close":
        # 历史：已收盘的每个跌超 2% 的交易日（含今天）
        r = c.pct_change() * 100
        drops = []
        for i in range(1, len(c)):
            if r.iloc[i] > TH or c.index[i] < pd.Timestamp("2024-10-14"):
                continue
            d = c.index[i]; n = days[days > d][0]
            res = {"sh": round(r.iloc[i + 1], 2)} if i + 1 < len(c) else {}
            drops.append(ev(d.strftime("%Y-%m-%d"), n.strftime("%Y-%m-%d"), r.iloc[i], False, res))
    else:
        drops = [e for e in drops if e["day"] != nxt]
        if chg <= TH:
            drops.append(ev(tds, nxt, chg, True))
    N.log("大跌检查（%s）：沪指 %+.2f%%%s" % (mode, chg, "，下一交易日 %s 标绿" % nxt if chg <= TH else ""))
    old["events"] = sorted(keep + drops, key=lambda e: e["ts"])
    old["research"] = N.RESEARCH
    if json.dumps(old, sort_keys=True, ensure_ascii=False) == sig:
        return
    old["updated"] = now.strftime("%Y-%m-%d %H:%M")
    tmp = N.OUT + ".tmp"
    json.dump(old, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    os.replace(tmp, N.OUT)
    if not a.no_push:
        N.push("%s 提醒日历：%s" % (now.strftime("%Y-%m-%d %H:%M"), "大跌预判" if mode == "intraday" else "大跌确认"))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        N.log("大跌检查出错：" + traceback.format_exc()[-800:])
        raise
