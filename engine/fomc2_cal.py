# -*- coding: utf-8 -*-
"""提醒日历 · 美联储议息「再下一日」：议息后第二个 A 股交易日，只有议息时上证处于上涨行情才标红（上证指数下跌风险）。
研究：美联储议息后的第二天，A 股会跌吗？（理论研究 fomc-nextday，第 2 版「再下一个交易日」一节）——
再下一日整体涨跌没有规律、只是波动变大；但议息时上证在上涨行情里（议息次日前一天收盘 > 60 日均线且均线比 20 天前高），
再下一日上证上涨概率只有 14%（14 次，平时 53%）。下跌、震荡行情次数少，不提示。

每次运行（每个交易日收盘后）：
  1. 议息日程用 fomc_cal.fed_dates()（官网，失败用缓存），交易日历用新浪；
  2. 2023-01 起每个已经收盘的议息次日，按它前一天收盘判断上证行情状态，上涨行情 → 议息次日的下一交易日标红；
  3. 已过去的日子补上三大指数实际涨跌。
用法：python fomc2_cal.py [--no-push]
定时：tasks/setup_fomc2.ps1 注册「SignalFomc2Cal」，每个交易日北京时间 15:40。
"""
import os, sys, argparse, datetime as dt
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import news_cal as N
import holiday_cal as H
import fomc_cal as F

SRC = "fomc2"
A_F2 = [{"scope": "上证指数下跌风险", "cell": "上证偏弱（议息后）", "lvl": "mid", "rid": "fomc"}]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-push", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.now(N.BJ).replace(tzinfo=None)
    today = pd.Timestamp(now.date())
    after_close = now.hour > 15 or (now.hour == 15 and now.minute >= 5)
    us, _ = F.fed_dates()
    cal, _ = H.trade_cal()
    closes = {k: N.kline(c, 1100) for k, c in F.IDX.items()}
    sh = closes["sh"]
    if sh is None:
        raise RuntimeError("上证日线拉取失败")
    ma = sh.rolling(60).mean(); sl = ma / ma.shift(20) - 1
    ev, states = [], {}
    for d, _sep in us:
        cn, pend = F.next_days([(d, _sep)], cal)[pd.Timestamp(d)]
        if pend or cn > today or (cn == today and not after_close) or cn not in sh.index:
            continue
        p0 = sh.index[sh.index.get_loc(cn) - 1]            # 议息次日前一天收盘（和研究口径一致）
        up = bool(sh[p0] > ma[p0] and sl[p0] > 0)
        states[cn.strftime("%Y-%m-%d")] = "上涨行情" if up else "非上涨行情"
        if not up:
            continue
        nx = cal[cal > cn]
        if not len(nx):
            continue
        s = nx[0].strftime("%Y-%m-%d")
        why = "美联储议息后第二个交易日（议息次日 %s 之前，%s 收盘上证 %.2f 在 60 日均线 %.2f 上方、均线向上 = 上涨行情）" % (F.md(cn), F.md(p0), sh[p0], ma[p0])
        ev.append({"src": SRC, "grp": "议息再下一日", "ts": s + " 00:00", "day": s, "head": "美联储议息再下一日（上涨行情）",
                   "why_full": why, "color": "red", "alerts": A_F2, "pending": False, "res": {}})
    F.fill_res(ev, now, closes)
    F.save(SRC, ev, now, "fomc2_check", {"states": states}, "议息再下一日提示",
           "%s 提醒日历：美联储议息再下一日更新" % now.strftime("%Y-%m-%d %H:%M"), a.no_push)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        N.log("议息再下一日出错：" + traceback.format_exc()[-800:])
        raise
