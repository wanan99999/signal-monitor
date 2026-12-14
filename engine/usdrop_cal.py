# -*- coding: utf-8 -*-
"""提醒日历 · 美股隔夜大跌：标普 500 或纳斯达克综合指数隔夜跌超 1% → 当天 A 股交易日按行情阶段标色。
研究：美股隔夜大跌，A 股第二天会跟跌吗？（理论研究 us-overnight，第 2 版按行情阶段）——
开盘跟跌在各阶段差不多；上升期低开后约七成收盘翻红（标绿「低开高走」），震荡期、下行期只有三成翻红、收盘保持下跌（标红「低开风险」）。

隔夜美股 = 上一个 A 股交易日（含）到当天之前所有美股交易日的累计涨跌（A 股放假期间的美股涨跌累计到节后第一天）。
行情阶段由用户指定，写在下面 STAGES；阶段变了要改这里（最后一段的结束日写 None = 至今）。

每次运行：2024-10-11 起全部重算；当天的判断要等美股前一晚的收盘出来（08:40 没出来就等 09:10 那次）；已过去的日子补上三大指数实际涨跌。
用法：python usdrop_cal.py [--no-push]
定时：tasks/setup_usdrop.ps1 注册「SignalUsDropCal」，北京时间每个工作日 08:40、09:10。
"""
import os, sys, argparse, datetime as dt
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import news_cal as N
import holiday_cal as H
import fomc_cal as F

SRC = "usdrop"
TH = -1.0
STAGES = [("2024-10-11", "2025-04-07", "震荡"), ("2025-04-08", "2025-11-13", "上升"), ("2025-11-14", "2026-03-23", "震荡"),
          ("2026-03-24", "2026-05-13", "上升"), ("2026-05-14", None, "下行")]
A_UP = [{"scope": "低开高走（上升期：低开后约七成收盘翻红）", "cell": "低开高走机会", "lvl": "up", "rid": SRC}]


def a_dn(stage):
    return [{"scope": "低开风险（%s期：低开后约七成收盘仍跌）" % stage, "cell": "低开风险", "lvl": "mid", "rid": SRC}]


def stage_of(d):
    for a, b, s in STAGES:
        if pd.Timestamp(a) <= d and (b is None or d <= pd.Timestamp(b)):
            return s
    return None


def md(d):
    return "%d月%d日" % (d.month, d.day)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-push", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.now(N.BJ).replace(tzinfo=None)
    today = pd.Timestamp(now.date())
    cal, _ = H.trade_cal()
    us = {k: N.kline(c, 640) for k, c in (("spx", "us.INX"), ("ndx", "us.IXIC"))}
    if any(v is None for v in us.values()):
        N.log("美股大跌：美股日线没拿到"); return
    ur = {k: v.pct_change() for k, v in us.items()}
    last_us = min(v.index[-1] for v in us.values())
    days = cal[(cal >= pd.Timestamp(STAGES[0][0])) & (cal <= today)]
    ev, wait = [], False
    for d in days:
        prev = cal[cal < d][-1]
        if d == today:
            need = pd.bdate_range(end=d - pd.Timedelta(days=1), periods=1)[0]   # 前一个工作日的美股收盘
            if last_us < need and (now.hour, now.minute) < (9, 5):
                wait = True; break
        r = {k: (np.prod(1 + s[(s.index >= prev) & (s.index < d)].dropna().values) - 1) * 100 for k, s in ur.items()}
        n_us = int(((ur["spx"].index >= prev) & (ur["spx"].index < d)).sum())
        if n_us == 0 or min(r.values()) > TH:
            continue
        st = stage_of(d)
        last = ur["spx"].index[ur["spx"].index < d][-1]
        s = d.strftime("%Y-%m-%d")
        tail = "（美东 %s 收盘%s）" % (md(last), "，含 A 股休市期间 %d 个美股交易日" % n_us if n_us > 1 else "")
        if st == "上升":
            color, al = "green", A_UP
            why = "隔夜美股大跌：标普 500 %+.2f%%、纳指 %+.2f%%%s；处于上升期，研究显示开盘会跟跌，但低开后约七成收盘翻红" % (r["spx"], r["ndx"], tail)
        else:
            color, al = "red", a_dn(st)
            why = "隔夜美股大跌：标普 500 %+.2f%%、纳指 %+.2f%%%s；处于%s期，研究显示开盘跟跌，低开后只有约三成翻红，收盘大概率下跌" % (r["spx"], r["ndx"], tail, st)
        ev.append({"src": SRC, "grp": "美股大跌", "ts": s + " 08:30", "day": s, "head": "美股隔夜大跌", "stage": st,
                   "spx": round(r["spx"], 2), "ndx": round(r["ndx"], 2), "why_full": why, "color": color, "alerts": al, "pending": False, "res": {}})
    if wait:
        # 美股收盘还没出来：今天先不判断，保留已有的今天这条（如果有）
        import json
        old = json.load(open(N.OUT, encoding="utf-8"))
        ev += [e for e in old["events"] if e.get("src") == SRC and e["day"] == today.strftime("%Y-%m-%d")]
        N.log("美股大跌：美股最新只到 %s，今天的判断等下一次" % last_us.date())
    F.fill_res(ev, now, {k: N.kline(c, 1000) for k, c in F.IDX.items()})
    td = [e for e in ev if e["day"] == today.strftime("%Y-%m-%d")]
    N.log("美股大跌检查：美股最新 %s；今天%s" % (last_us.date(), ("标%s（%s期）" % ("绿" if td[0]["color"] == "green" else "红", td[0]["stage"])) if td else "无提示"))
    F.save(SRC, ev, now, "usdrop_check", {"us_last": last_us.strftime("%Y-%m-%d"), "stage": STAGES[-1][2], "stage_from": STAGES[-1][0], "wait": wait},
           "美股大跌提示", "%s 提醒日历：美股隔夜大跌" % now.strftime("%Y-%m-%d %H:%M"), a.no_push)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        N.log("美股大跌出错：" + traceback.format_exc()[-800:])
        raise
