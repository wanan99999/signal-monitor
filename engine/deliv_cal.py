# -*- coding: utf-8 -*-
"""提醒日历 · 股指期货交割日：交割日前一天标红（研究：股指期货、期权交割日，股市会跌吗？），交割日当天只作信息。

交割日 = 合约月份第三个周五，遇休市顺延到下一交易日；前一天 = 交割日之前的一个交易日。
每次运行：
  1. 重新拉交易日历（新浪，含已公布的休市安排）——休市安排公布后自动顺延；
  2. 从 2023-01 到未来 3 个月全部重算，和上次比对，有变化写日志；
  3. 已过去的交割日核对指数日线里确实是交易日，并补上当天三大指数实际涨跌；
  4. 日历还没覆盖到的月份（下一年休市安排未公布），按第三个周五暂定，标「待确认」。
用法：python deliv_cal.py [--no-push]
定时：tasks/setup_deliv.ps1 注册「SignalDelivCal」，每周一北京时间 08:30。
"""
import os, sys, json, argparse, datetime as dt
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import news_cal as N
import data as D

START = pd.Timestamp("2023-01-01")
IDX = {"sh": "sh000001", "cy": "sz399006", "kc": "sh000680"}
A_T1 = [{"scope": "上证指数下跌风险", "cell": "沪指偏弱（交割前一日）", "lvl": "high", "rid": "deliv"}]
SRCS = ("deliv", "holiday", "month")   # holiday / month 规则已撤下（研究确认后再加），留在这里是为了清掉旧数据


def trade_cal():
    try:
        d = D.retry(lambda: D._ak().tool_trade_date_hist_sina())
        cal = pd.DatetimeIndex(pd.to_datetime(d["trade_date"])).sort_values()
        D.save("calendar.pkl", cal)
        return cal, True
    except Exception as e:
        N.log("交割日：新浪交易日历拉取失败，用缓存", e)
        return pd.DatetimeIndex(D.load("calendar.pkl")), False


def third_friday(y, m):
    d = pd.Timestamp(y, m, 1)
    return d + pd.Timedelta(days=(4 - d.weekday()) % 7 + 14)


def md(d):
    return "%d月%d日" % (d.month, d.day)


WK = "一二三四五六日"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-push", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.now(N.BJ).replace(tzinfo=None)
    cal, fresh = trade_cal()
    last = cal[-1]
    horizon = pd.Timestamp(now.date()) + pd.DateOffset(months=3)

    ev = []
    y, m = START.year, START.month
    while True:
        tf = third_friday(y, m)
        if tf > horizon:
            break
        if tf <= last:
            nx = cal[cal >= tf]; T = nx[0]; t1 = cal[cal < T][-1]; ok = True
        else:                                  # 休市安排还没公布：按第三个周五暂定
            T = tf; t1 = tf - pd.Timedelta(days=1); ok = False
        shifted = T != tf
        note = ("（%s 休市，顺延）" % md(tf)) if shifted else ""
        pend = "" if ok else "（该年休市安排未公布，日期待确认）"
        ts, t1s = T.strftime("%Y-%m-%d"), t1.strftime("%Y-%m-%d")
        tag = "%s 周%s" % (md(T), WK[T.weekday()])
        ev.append({"src": "deliv", "grp": "交割前一日", "ts": t1s + " 00:00", "day": t1s, "head": "%s为股指期货交割日" % tag,
                   "why_full": "下一交易日（%s）是股指期货交割日%s%s" % (tag, note, pend), "color": "red", "alerts": A_T1,
                   "pending": not ok, "res": {}})
        ev.append({"src": "deliv", "grp": "交割日", "ts": ts + " 00:00", "day": ts, "head": "股指期货交割日",
                   "why_full": "股指期货交割日（合约月份第三个周五%s）%s" % ("，" + md(tf) + "休市顺延" if shifted else "", pend),
                   "color": "info", "alerts": [], "pending": not ok, "res": {}})
        m += 1
        if m == 13:
            y, m = y + 1, 1

    # 已过去的日子：核对确实是交易日 + 补实际涨跌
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
        N.log("交割日核对：这些日子在指数日线里不是交易日，请检查", bad)

    old = json.load(open(N.OUT, encoding="utf-8"))
    prev = {(e["grp"], e["day"]) for e in old["events"] if e.get("src") in SRCS}
    cur = {(e["grp"], e["day"]) for e in ev}
    if prev and prev != cur:
        N.log("交割日有变化：新增", sorted(cur - prev), "去掉", sorted(prev - cur))
    sig = json.dumps(old, sort_keys=True, ensure_ascii=False)
    old["events"] = sorted([e for e in old["events"] if e.get("src") not in SRCS] + ev, key=lambda e: e["ts"])
    old["research"] = N.RESEARCH
    old["deliv_check"] = {"cal_last": last.strftime("%Y-%m-%d"), "cal_fresh": fresh, "bad": bad}
    if json.dumps(old, sort_keys=True, ensure_ascii=False) == sig:
        N.log("交割日：没有变化（交易日历到 %s）" % last.date()); return
    old["updated"] = now.strftime("%Y-%m-%d %H:%M")
    tmp = N.OUT + ".tmp"
    json.dump(old, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    os.replace(tmp, N.OUT)
    nxt = [e for e in ev if e["grp"] == "交割日" and e["day"] >= today.strftime("%Y-%m-%d")][:3]
    N.log("交割日已更新：交易日历到 %s，接下来 %s" % (last.date(), [e["day"] + ("?" if e["pending"] else "") for e in nxt]))
    if not a.no_push:
        N.push("%s 提醒日历：交割日更新" % now.strftime("%Y-%m-%d %H:%M"))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        N.log("交割日出错：" + traceback.format_exc()[-800:])
        raise
