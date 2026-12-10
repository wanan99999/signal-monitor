# -*- coding: utf-8 -*-
"""提醒日历 · 短假节前：元旦、清明、劳动节、端午、中秋节前最后一个交易日标红（创业板指下跌风险）。
研究：节前持币过节、节后红包行情，真的存在吗？（第2版）——只有短假节前最后一天创业板指明显偏弱；
春节、国庆长假前后、节后第一天都没有规律，不提示。

节假日 = 两个相邻交易日之间有工作日休市。每次运行：
  1. 重新拉交易日历（新浪，含已公布的休市安排）；
  2. 从 2023-01 到日历覆盖的最后一天全部重算，和上次比对，有变化写日志；
  3. 日历只到年底时（下一年休市安排未公布），年末最后一个交易日按元旦节前处理（1月1日一定休市）；
  4. 已过去的日子核对指数日线里确实是交易日，并补上当天三大指数实际涨跌。
用法：python holiday_cal.py [--no-push]
定时：tasks/setup_holiday.ps1 注册「SignalHolidayCal」，每周五北京时间 18:30。
"""
import os, sys, json, argparse, datetime as dt
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import news_cal as N
import data as D

START = pd.Timestamp("2023-01-01")
IDX = {"sh": "sh000001", "cy": "sz399006", "kc": "sh000680"}
A_HOL = [{"scope": "创业板指下跌风险", "cell": "创业板偏弱（节前）", "lvl": "high", "rid": "holiday"}]
SRC = "holiday"


def trade_cal():
    try:
        d = D.retry(lambda: D._ak().tool_trade_date_hist_sina())
        cal = pd.DatetimeIndex(pd.to_datetime(d["trade_date"])).sort_values()
        D.save("calendar.pkl", cal)
        return cal, True
    except Exception as e:
        N.log("节假日：新浪交易日历拉取失败，用缓存", e)
        return pd.DatetimeIndex(D.load("calendar.pkl")), False


def md(d):
    return "%d月%d日" % (d.month, d.day)


def name_of(rng, gap):
    s = {(x.month, x.day) for x in rng}
    if (10, 1) in s:
        return "国庆"
    if (5, 1) in s:
        return "劳动节"
    if (1, 1) in s:
        return "元旦"
    if rng[0].month in (1, 2) and gap >= 5:
        return "春节"
    return {4: "清明", 5: "端午", 6: "端午", 9: "中秋"}.get(rng[0].month, "节假日")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-push", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.now(N.BJ).replace(tzinfo=None)
    cal, fresh = trade_cal()
    last = cal[-1]
    full = cal[cal >= START - pd.Timedelta(days=40)]
    if last.month == 12 and last.day >= 28:          # 日历只到年底：1月1日一定休市
        full = full.append(pd.DatetimeIndex([pd.Timestamp(last.year + 1, 1, 2)]))

    ev = []
    for i in range(len(full) - 1):
        d0, d1 = full[i], full[i + 1]
        if d0 < START or len(pd.bdate_range(d0 + pd.Timedelta(days=1), d1 - pd.Timedelta(days=1))) == 0:
            continue
        rng = pd.date_range(d0 + pd.Timedelta(days=1), d1 - pd.Timedelta(days=1))
        nm = name_of(rng, (d1 - d0).days - 1)
        if nm in ("春节", "国庆"):                    # 长假：研究里没有规律，不提示
            continue
        s0 = d0.strftime("%Y-%m-%d")
        known = d1 in cal
        why = ("%s节前最后一个交易日（%s 至 %s 休市）" % (nm, md(rng[0]), md(rng[-1]))) if known else \
              ("%s节前最后一个交易日（%s 起休市，具体安排未公布）" % (nm, md(rng[0])))
        ev.append({"src": SRC, "grp": "短假节前", "ts": s0 + " 00:00", "day": s0, "head": nm + "节前最后一个交易日",
                   "why_full": why, "color": "red", "alerts": A_HOL, "pending": False, "res": {}})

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
        N.log("节假日核对：这些日子在指数日线里不是交易日，请检查", bad)

    old = json.load(open(N.OUT, encoding="utf-8"))
    prev = {e["day"] for e in old["events"] if e.get("src") == SRC}
    cur = {e["day"] for e in ev}
    if prev and prev != cur:
        N.log("节前提示有变化：新增", sorted(cur - prev), "去掉", sorted(prev - cur))
    sig = json.dumps(old, sort_keys=True, ensure_ascii=False)
    old["events"] = sorted([e for e in old["events"] if e.get("src") != SRC] + ev, key=lambda e: e["ts"])
    old["research"] = N.RESEARCH
    old["holiday_check"] = {"cal_last": last.strftime("%Y-%m-%d"), "cal_fresh": fresh, "bad": bad}
    if json.dumps(old, sort_keys=True, ensure_ascii=False) == sig:
        N.log("节假日：没有变化（交易日历到 %s）" % last.date()); return
    old["updated"] = now.strftime("%Y-%m-%d %H:%M")
    tmp = N.OUT + ".tmp"
    json.dump(old, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    os.replace(tmp, N.OUT)
    nxt = [e["day"] for e in ev if e["day"] >= today.strftime("%Y-%m-%d")][:3]
    N.log("节前提示已更新：交易日历到 %s，接下来 %s" % (last.date(), nxt))
    if not a.no_push:
        N.push("%s 提醒日历：节前提示更新" % now.strftime("%Y-%m-%d %H:%M"))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        N.log("节假日出错：" + traceback.format_exc()[-800:])
        raise
