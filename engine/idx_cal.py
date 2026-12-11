# -*- coding: utf-8 -*-
"""提醒日历 · 每日三大指数涨跌：点开日历任意一天可看当天上证指数、创业板指、科创综指收盘涨跌幅。
写 data/idx_daily.json：{"updated": ..., "d": {"YYYY-MM-DD": [上证, 创业板指, 科创综指]}}（单位 %，保留 2 位），2023-01 起。
收盘后才写当天（北京时间 15:05 以后），只提交这一个文件并推送。
用法：python idx_cal.py [--no-push]
定时：tasks/setup_idx.ps1 注册「SignalIdxCal」，每个交易日北京时间 15:45。
"""
import os, sys, json, argparse, subprocess, datetime as dt
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import news_cal as N
import gitsync

OUT = os.path.join(N.ROOT, "data", "idx_daily.json")
IDX = ["sh000001", "sz399006", "sh000680"]
START = pd.Timestamp("2023-01-01")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-push", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.now(N.BJ).replace(tzinfo=None)
    today = pd.Timestamp(now.date())
    after_close = now.hour > 15 or (now.hour == 15 and now.minute >= 5)
    s = {c: N.kline(c, 1100) for c in IDX}
    if s["sh000001"] is None:
        raise RuntimeError("上证日线拉取失败")
    old = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {"d": {}}
    d = dict(old.get("d", {}))
    r = {c: (x / x.shift() - 1) * 100 if x is not None else None for c, x in s.items()}
    for day in s["sh000001"].index:
        if day < START or day > today or (day == today and not after_close):
            continue
        v = [None if r[c] is None or day not in r[c].index or pd.isna(r[c][day]) else round(float(r[c][day]), 2) for c in IDX]
        k = day.strftime("%Y-%m-%d")
        if any(x is not None for x in v):
            d[k] = [x if x is not None else (d.get(k) or [None] * 3)[i] for i, x in enumerate(v)]
    if d == old.get("d"):
        N.log("三大指数涨跌：没有变化（最新 %s）" % max(d)); return
    out = {"updated": now.strftime("%Y-%m-%d %H:%M"), "d": dict(sorted(d.items()))}
    tmp = OUT + ".tmp"
    json.dump(out, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, OUT)
    N.log("三大指数涨跌已更新：%d 天，最新 %s %s" % (len(d), max(d), d[max(d)]))
    if a.no_push:
        return
    gitsync.wait_lock()
    g = lambda *x: subprocess.run(["git", "-C", N.ROOT] + list(x), capture_output=True, text=True, encoding="utf-8")
    g("add", "data/idx_daily.json")
    msg = "%s 提醒日历：三大指数涨跌" % now.strftime("%Y-%m-%d %H:%M")
    c = g("commit", "-m", msg, "--", "data/idx_daily.json")
    if c.returncode != 0:
        N.log("没有提交：", (c.stdout + c.stderr)[-200:]); return
    gitsync.push_retry(lambda *x: N.log(*x), msg)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        N.log("三大指数涨跌出错：" + traceback.format_exc()[-800:])
        raise
