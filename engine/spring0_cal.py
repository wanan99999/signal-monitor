# -*- coding: utf-8 -*-
"""提醒日历 · 春节（信息提示，不做涨跌提示）：春节后第一个交易日在日历上标「春节后」。
研究：春季躁动：一季度股市更容易涨吗？——只有二月明显偏强，主要在春节之后。

春节 = 1、2 月里休市 5 天以上的长假。每次运行：
  1. 重新拉交易日历（新浪，含已公布的休市安排；失败用缓存）；
  2. 2023-01 起全部重算；
  3. 下一个春节的休市安排未公布时，先按农历正月初一标在当天（周末顺延到周一，待定），公布后改到节后第一个交易日；
  4. 已过去的日子补上当天三大指数实际涨跌。
用法：python spring0_cal.py [--no-push]
定时：tasks/setup_spring0.ps1 注册「SignalSpring0Cal」，每周五北京时间 18:40。
"""
import os, sys, argparse, datetime as dt
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import news_cal as N
import holiday_cal as H
import fomc_cal as F

SRC = "spring0"
START = pd.Timestamp("2023-01-01")
CNY = ["2023-01-22", "2024-02-10", "2025-01-29", "2026-02-17", "2027-02-06", "2028-01-26", "2029-02-13", "2030-02-03"]   # 农历正月初一


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-push", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.now(N.BJ).replace(tzinfo=None)
    cal, fresh = H.trade_cal()
    ev, done = [], set()
    for i in range(len(cal) - 1):
        d0, d1 = cal[i], cal[i + 1]
        if d1 < START or (d1 - d0).days < 6 or (d0 + pd.Timedelta(days=1)).month not in (1, 2):
            continue
        s = d1.strftime("%Y-%m-%d"); done.add(d1.year)
        why = "春节休市 %s 至 %s，今天是节后第一个交易日" % (H.md(d0 + pd.Timedelta(days=1)), H.md(d1 - pd.Timedelta(days=1)))
        ev.append({"src": SRC, "grp": "春节", "ts": s + " 00:00", "day": s, "head": "春节后第一个交易日", "lb": "春节后",
                   "why_full": why, "color": "info", "alerts": [], "pending": False, "res": {}})
    today = pd.Timestamp(now.date())
    for c in CNY:                                   # 休市安排还没公布的春节：先标在正月初一
        c = pd.Timestamp(c)
        if c.year in done or c < today or c > cal[-1] + pd.Timedelta(days=400):
            continue
        d = c + pd.Timedelta(days=(7 - c.weekday()) % 7 if c.weekday() >= 5 else 0)   # 日历只显示工作日，周末顺延到周一
        s = d.strftime("%Y-%m-%d")
        ev.append({"src": SRC, "grp": "春节", "ts": s + " 00:00", "day": s, "head": "春节假期（待确认）", "lb": "春节",
                   "why_full": ("农历正月初一是 %s %s，交易所春节休市安排还没公布" % (H.md(c), ["周六", "周日"][c.weekday() - 5] if c.weekday() >= 5 else "")).replace(" ，", "，")
                   + ("；日历不显示周末，先标在 %s 周一" % H.md(d) if d != c else "") + "；公布后改标到节后第一个交易日",
                   "color": "info", "alerts": [], "pending": True, "res": {}})
        break
    F.fill_res(ev, now, {k: N.kline(c, 1000) for k, c in F.IDX.items()})
    F.save(SRC, ev, now, "spring0_check", {"cal_last": cal[-1].strftime("%Y-%m-%d"), "cal_fresh": fresh},
           "春节信息提示", "%s 提醒日历：春节更新" % now.strftime("%Y-%m-%d %H:%M"), a.no_push)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        N.log("春节出错：" + traceback.format_exc()[-800:])
        raise
