# -*- coding: utf-8 -*-
"""提醒日历 · 月初首日：每月第一个交易日标绿（上证指数上涨机会）。
研究：月末、季末资金紧张，股市会跌吗？（第2版）——月初第一个交易日上证指数明显偏涨，创业板指、科创综指没有这个规律。

每次运行：
  1. 重新拉交易日历（新浪，含已公布的休市安排）；
  2. 从 2023-01 到日历覆盖的最后一个月全部重算，和上次比对，有变化写日志（下一年休市安排公布后自动补上）；
  3. 已过去的日子核对指数日线里确实是交易日，并补上当天三大指数实际涨跌。
用法：python month_cal.py [--no-push]
定时：tasks/setup_month.ps1 注册「SignalMonthCal」，每周四北京时间 18:30。
"""
import os, sys, json, argparse, datetime as dt
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import news_cal as N
import data as D

START = pd.Timestamp("2023-01-01")
IDX = {"sh": "sh000001", "cy": "sz399006", "kc": "sh000680"}
A_MON = [{"scope": "上证指数上涨机会", "cell": "沪指偏涨（月初首日）", "lvl": "up", "rid": "month"}]
SRC = "month"


def trade_cal():
    try:
        d = D.retry(lambda: D._ak().tool_trade_date_hist_sina())
        cal = pd.DatetimeIndex(pd.to_datetime(d["trade_date"])).sort_values()
        D.save("calendar.pkl", cal)
        return cal, True
    except Exception as e:
        N.log("月初：新浪交易日历拉取失败，用缓存", e)
        return pd.DatetimeIndex(D.load("calendar.pkl")), False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-push", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.now(N.BJ).replace(tzinfo=None)
    cal, fresh = trade_cal()
    last = cal[-1]
    cc = cal[cal >= START]
    ev = []
    for d in pd.Series(cc, index=cc).groupby([cc.year, cc.month]).min():
        s0 = d.strftime("%Y-%m-%d")
        ev.append({"src": SRC, "grp": "月初首日", "ts": s0 + " 00:00", "day": s0, "head": "%d月第一个交易日" % d.month,
                   "why_full": "%d月第一个交易日" % d.month, "color": "green", "alerts": A_MON, "pending": False, "res": {}})

    closes = {k: N.kline(c, 1000) for k, c in IDX.items()}
    today = pd.Timestamp(now.date())
    after_close = now.hour > 15 or (now.hour == 15 and now.minute >= 5)
    bad = []
    for e in ev:
        d = pd.Timestamp(e["day"])
        if d > today or (d == today and not after_close):
            continue
        for k, c in closes.items():
            if c is None:
                continue
            if d not in c.index:
                if k == "sh":
                    bad.append(e["day"])
                continue
            i = c.index.get_loc(d)
            if i > 0:
                e["res"][k] = round((c.iloc[i] / c.iloc[i - 1] - 1) * 100, 2)
    if bad:
        N.log("月初核对：这些日子在指数日线里不是交易日，请检查", bad)

    old = json.load(open(N.OUT, encoding="utf-8"))
    prev = {e["day"] for e in old["events"] if e.get("src") == SRC}
    cur = {e["day"] for e in ev}
    if prev and prev != cur:
        N.log("月初提示有变化：新增", sorted(cur - prev), "去掉", sorted(prev - cur))
    sig = json.dumps(old, sort_keys=True, ensure_ascii=False)
    old["events"] = sorted([e for e in old["events"] if e.get("src") != SRC] + ev, key=lambda e: e["ts"])
    old["research"] = N.RESEARCH
    old["month_check"] = {"cal_last": last.strftime("%Y-%m-%d"), "cal_fresh": fresh, "bad": bad}
    if json.dumps(old, sort_keys=True, ensure_ascii=False) == sig:
        N.log("月初：没有变化（交易日历到 %s）" % last.date()); return
    old["updated"] = now.strftime("%Y-%m-%d %H:%M")
    tmp = N.OUT + ".tmp"
    json.dump(old, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    os.replace(tmp, N.OUT)
    nxt = [e["day"] for e in ev if e["day"] >= today.strftime("%Y-%m-%d")][:3]
    N.log("月初提示已更新：交易日历到 %s，接下来 %s" % (last.date(), nxt))
    if not a.no_push:
        N.push("%s 提醒日历：月初提示更新" % now.strftime("%Y-%m-%d %H:%M"))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        N.log("月初出错：" + traceback.format_exc()[-800:])
        raise
