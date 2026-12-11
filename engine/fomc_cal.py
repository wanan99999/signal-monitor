# -*- coding: utf-8 -*-
"""提醒日历 · 美联储议息次日：议息结果公布后的第一个 A 股交易日标红（上证指数下跌风险，多在盘中走弱）。
研究：美联储议息后的第二天，A 股会跌吗？（理论研究 fomc-nextday，部分成立）——
2023 年以来议息次日上证上涨概率 31%（平时 53%），开盘正常、弱在盘中；和加息降息、美股当晚涨跌无关。

每次运行：
  1. 抓美联储官网议息日程（fomccalendars.htm，会议第二天美东 14:00 公布 = 北京时间次日凌晨），失败用缓存 cache/fomc_dates.json；
  2. 重新拉 A 股交易日历（新浪），公布日之后第一个交易日 = 议息次日；日历还没覆盖的按下一个工作日暂定（待确认）；
  3. 2023-01 起全部重算，和上次比对，有变化写日志；已过去的日子补上三大指数实际涨跌。
「再下一日」是另一条规则（fomc2_cal.py，任务 SignalFomc2Cal），这里不管。
用法：python fomc_cal.py [--no-push]
定时：tasks/setup_fomc.ps1 注册「SignalFomcCal」，每周一北京时间 08:20。
"""
import os, re, sys, json, argparse, datetime as dt
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import news_cal as N
import holiday_cal as H

START = pd.Timestamp("2023-01-01")
IDX = {"sh": "sh000001", "cy": "sz399006", "kc": "sh000680"}
SRC = "fomc"
A_FOMC = [{"scope": "上证指数下跌风险（多在盘中走弱）", "cell": "上证偏弱（议息）", "lvl": "mid", "rid": "fomc"}]
CACHE = os.path.join(N.ROOT, "cache", "fomc_dates.json")
URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
MON = {m: i + 1 for i, m in enumerate("January February March April May June July August September October November December".split())}


def fed_dates():
    """[(美东公布日 'YYYY-MM-DD', 是否有点阵图)]，2023 年起；官网失败用缓存"""
    try:
        s = N.get(URL)
        s = s.decode("utf-8", "ignore") if isinstance(s, bytes) else s
        out = []
        for blk in re.split(r"<h4[^>]*>", s)[1:]:
            y = re.search(r"(\d{4}) FOMC Meetings", blk[:300])
            if not y or int(y.group(1)) < START.year:
                continue
            for m, d in re.findall(r"fomc-meeting__month[^>]*>\s*<strong>([^<]+)</strong>.*?fomc-meeting__date[^>]*>([^<]+)<", blk, re.S):
                if re.search(r"notation|unscheduled|cancel", d, re.I):
                    continue
                mm = m.split("/")[-1].strip()
                mo = MON.get(mm) or [v for k, v in MON.items() if k.startswith(mm)][0]
                out.append((dt.date(int(y.group(1)), mo, int(re.findall(r"\d+", d)[-1])).isoformat(), "*" in d))
        if len(out) < 20:
            raise ValueError("议息日程解析只得到 %d 条" % len(out))
        out = sorted(set(out))
        json.dump(out, open(CACHE, "w", encoding="utf-8"))
        return [tuple(x) for x in out], True
    except Exception as e:
        N.log("美联储：官网议息日程抓取失败，用缓存", e)
        return [tuple(x) for x in json.load(open(CACHE, encoding="utf-8"))], False


def next_days(us_dates, cal):
    """每个美东公布日 → (议息次日, 是否待确认)"""
    out = {}
    for d, _ in us_dates:
        d = pd.Timestamp(d)
        nx = cal[cal > d]
        out[d] = (nx[0], False) if len(nx) else (pd.bdate_range(d + pd.Timedelta(days=1), periods=1)[0], True)
    return out


def md(d):
    return "%d月%d日" % (d.month, d.day)


def fill_res(ev, now, closes):
    today = pd.Timestamp(now.date())
    after_close = now.hour > 15 or (now.hour == 15 and now.minute >= 5)
    bad = []
    for e in ev:
        d = pd.Timestamp(e["day"])
        if e["pending"] or d > today or (d == today and not after_close):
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
    return bad


def save(src, ev, now, check_key, check, label, push, no_push):
    old = json.load(open(N.OUT, encoding="utf-8"))
    prev = {e["day"] for e in old["events"] if e.get("src") == src}
    cur = {e["day"] for e in ev}
    if prev and prev != cur:
        N.log(label + "有变化：新增", sorted(cur - prev), "去掉", sorted(prev - cur))
    sig = json.dumps(old, sort_keys=True, ensure_ascii=False)
    old["events"] = sorted([e for e in old["events"] if e.get("src") != src] + ev, key=lambda e: e["ts"])
    old["research"] = N.RESEARCH
    old[check_key] = check
    if json.dumps(old, sort_keys=True, ensure_ascii=False) == sig:
        N.log(label + "：没有变化"); return
    old["updated"] = now.strftime("%Y-%m-%d %H:%M")
    tmp = N.OUT + ".tmp"
    json.dump(old, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    os.replace(tmp, N.OUT)
    nxt = [e["day"] for e in ev if e["day"] >= now.strftime("%Y-%m-%d")][:3]
    N.log(label + "已更新，接下来 %s" % nxt)
    if not no_push:
        N.push(push)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-push", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.now(N.BJ).replace(tzinfo=None)
    us, fresh = fed_dates()
    cal, cal_fresh = H.trade_cal()
    nd = next_days(us, cal)
    ev = []
    for d, sep in us:
        d = pd.Timestamp(d); cn, pend = nd[d]
        s = cn.strftime("%Y-%m-%d")
        why = "美联储议息结果公布后第一个交易日（美东 %s 14:00 公布，北京时间 %s 凌晨）%s" % (md(d), md(d + pd.Timedelta(days=1)), "，含点阵图" if sep else "")
        if pend:
            why += "；A 股交易日历还没覆盖，日期待确认"
        ev.append({"src": SRC, "grp": "议息次日", "ts": s + " 00:00", "day": s, "head": "美联储议息次日", "us": d.strftime("%Y-%m-%d"),
                   "why_full": why, "color": "red", "alerts": A_FOMC, "pending": pend, "res": {}})
    bad = fill_res(ev, now, {k: N.kline(c, 1000) for k, c in IDX.items()})
    if bad:
        N.log("议息次日核对：这些日子在指数日线里不是交易日，请检查", bad)
    save(SRC, ev, now, "fomc_check", {"fed_fresh": fresh, "cal_last": cal[-1].strftime("%Y-%m-%d"), "cal_fresh": cal_fresh, "last_meeting": us[-1][0], "bad": bad},
         "议息次日提示", "%s 提醒日历：美联储议息次日更新" % now.strftime("%Y-%m-%d %H:%M"), a.no_push)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        N.log("议息次日出错：" + traceback.format_exc()[-800:])
        raise
