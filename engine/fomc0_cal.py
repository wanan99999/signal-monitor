# -*- coding: utf-8 -*-
"""提醒日历 · 美联储议息日（信息提示，不做涨跌提示）：议息会议第二天（美东公布日）在日历上标「议息日」，
结果在北京时间次日凌晨公布；次日的下跌风险是另一条规则（fomc_cal.py）。

每次运行：抓美联储官网议息日程（失败用缓存 cache/fomc_dates.json），2023-01 起全部重算；
已过去且是 A 股交易日的补上当天三大指数实际涨跌。
用法：python fomc0_cal.py [--no-push]
定时：tasks/setup_fomc0.ps1 注册「SignalFomc0Cal」，每周一北京时间 08:25。
"""
import os, sys, argparse, datetime as dt
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import news_cal as N
import fomc_cal as F

SRC = "fomc0"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-push", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.now(N.BJ).replace(tzinfo=None)
    us, fresh = F.fed_dates()
    ev = []
    for d, sep in us:
        d = pd.Timestamp(d); s = d.strftime("%Y-%m-%d"); n1 = d + pd.Timedelta(days=1)
        why = "美联储议息会议结束，结果在北京时间 %s 凌晨公布（美东 %s 14:00）%s" % (F.md(n1), F.md(d), "，含点阵图" if sep else "")
        ev.append({"src": SRC, "grp": "议息日", "ts": s + " 00:00", "day": s, "head": "美联储议息日", "us": s, "lb": "议息日",
                   "why_full": why, "color": "info", "alerts": [], "pending": False, "res": {}})
    F.fill_res(ev, now, {k: N.kline(c, 1000) for k, c in F.IDX.items()})   # 非交易日直接跳过，不算异常
    F.save(SRC, ev, now, "fomc0_check", {"fed_fresh": fresh, "last_meeting": us[-1][0]},
           "议息日信息提示", "%s 提醒日历：美联储议息日更新" % now.strftime("%Y-%m-%d %H:%M"), a.no_push)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        N.log("议息日出错：" + traceback.format_exc()[-800:])
        raise
