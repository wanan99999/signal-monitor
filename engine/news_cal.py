# -*- coding: utf-8 -*-
"""提醒日历：检测财联社电报里的央行逆回购公告 → 按研究结论生成每天的红/绿/白提示 → data/calendar.json 并推送。

用法：python news_cal.py [--no-push] [--pages N]
定时：tasks/setup_news.ps1 注册「SignalNewsCal」，北京时间 08:40 / 17:10 / 17:40 / 18:30 / 21:00 各跑一次。

研究依据：理论研究「央行逆回购公告与次日行情」（D:\\theory-research\\research\\reverse-repo）。
  - 只看两类公告：逆回购预告（买断式 / 7 天，「X月X日开展」）和买断式月度结果；每天早上的日常操作不算。
  - 公告当天收盘时创业板处在下跌趋势（收盘 < MA60 且 MA60 比 20 天前低）→ 反应日标红：
    创业板 / 科创综指大跌风险 + 整体（沪指）偏弱。上涨、震荡行情里研究没发现影响 → 只记「有公告」不标色。
  - 下面的分类函数 head()/kind() 抄自研究目录 cls_events.py，改那边时这里也要改。
"""
import os, re, sys, json, time, hashlib, argparse, subprocess, datetime as dt, urllib.request
import pandas as pd
import gitsync

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "data", "calendar.json")
LOG = os.path.join(ROOT, "cache", "news.log")
SEED = r"D:\theory-research\research\reverse-repo\cls_results.json"   # 研究里已整理好的历史公告（首次运行导入）
REPORT = "https://wanan99999.github.io/theory-research/reports/reverse-repo.html"
BJ = dt.timezone(dt.timedelta(hours=8))
IDX = {"cy": "sz399006", "kc": "sh000680", "sh": "sh000001"}

RESEARCH = {
    "rr": {
        "title": "央行逆回购公告与次日行情",
        "url": REPORT,
        "concl": [
            "<mark>下跌趋势里</mark>，央行收盘后宣布逆回购，<mark>第二天创业板、科创综指容易大跌</mark>，沪指也偏弱。",
            "<mark>上涨、震荡行情里没有这个规律</mark>，第二天反而偏涨。",
            "<mark>上证50 基本不受影响</mark>，越偏成长、小盘的指数反应越大。",
            "净投放<mark>加量</mark>（新做的比到期的多）时更容易跌；金额大小、星期几没有影响。",
        ],
        "stats": [
            {"k": "创业板 次日平均", "v": "-2.00%", "s": "其他日子 -0.35%"},
            {"k": "创业板 次日大跌概率", "v": "75%", "s": "其他日子 39%（跌超 1%）"},
            {"k": "科创综指次日平均", "v": "-2.17%", "s": "大跌概率 62%"},
            {"k": "沪指 次日平均", "v": "-0.86%", "s": "下跌概率 75%"},
        ],
        "src": "2026-09 至 2026-12-08 创业板处于下跌趋势时的 8 次公告次日，对比同期 57 个其他交易日；公告时间来自财联社电报，指数日线来自新浪/腾讯。",
    },
    "drop": {
        "title": "上证跳空低开、大跌之后会反弹吗？",
        "url": "https://wanan99999.github.io/theory-research/reports/gap-drop-rebound.html",
        "concl": [
            "普通大跌（跌 1~2%）后<mark>第二天没有反弹优势</mark>，比平时还弱，不适合抄底。",
            "只有<mark>跌超 2% 的恐慌大跌</mark>后，第二天才明显容易反弹。",
            "跳空低开缺口小时<mark>多数当天就补回</mark>，<mark>缺口越大当天越难翻红</mark>。",
        ],
        "stats": [
            {"k": "跌超 2% · 次日上涨概率", "v": "79%", "s": "14 次里涨 11 次；平时 55.9%"},
            {"k": "跌超 2% · 次日平均", "v": "+0.56%", "s": "跌 2~3% +0.37%，跌超 3% +1.03%"},
            {"k": "跌 1~2% · 次日上涨概率", "v": "42.9%", "s": "35 次，低于平时，不算反弹信号"},
            {"k": "跌超 2% · 次日高开概率", "v": "64%", "s": "跌 2~3% 60%，跌超 3% 75%"},
        ],
        "src": "2024-10-14 至 2026-10-12 上证指数收盘跌幅 ≥1% 的 49 个交易日，看下一交易日收盘涨跌；平时 = 同期全部交易日次日上涨比例。来源：新浪财经上证指数日线。",
    },
    "holiday": {
        "title": "节前持币过节、节后红包行情，真的存在吗？",
        "url": "https://wanan99999.github.io/theory-research/reports/holiday-effect.html",
        "concl": [
            "<mark>短假</mark>（元旦、清明、劳动节、端午、中秋）<mark>节前最后一天创业板指明显偏弱</mark>，上证指数也偏弱，<mark>跌多涨少</mark>；科创综指不明显。",
            "<mark>长假（春节、国庆）前后没有明显规律</mark>。",
            "<mark>「红包行情」不成立</mark>：节后第一天和平时差不多。",
        ],
        "stats": [
            {"k": "短假节前 · 创业板指上涨概率", "v": "24%", "s": "平时 47%，17 次里 13 次下跌"},
            {"k": "短假节前 · 创业板指平均", "v": "-0.92%", "s": "大跌概率 53%（平时 25%）"},
            {"k": "短假节前 · 上证上涨概率", "v": "35%", "s": "平时 53%，平均 -0.29%"},
            {"k": "短假节前 · 上涨家数占比", "v": "40%", "s": "平时 49%，71% 的日子跌多涨少"},
        ],
        "src": "2023-01 至 2026-12-08 共 17 个短假（元旦、清明、劳动节、端午、中秋）节前最后一个交易日，对比其余交易日；来源：腾讯财经指数日线、全 A 股日线。",
    },
    "usdrop": {
        "title": "美股隔夜大跌，A 股第二天会跟跌吗？",
        "url": "https://wanan99999.github.io/theory-research/reports/us-overnight.html",
        "concl": [
            "美股隔夜大跌（标普或纳指跌超 1%）后，<mark>A 股第二天明显跟跌</mark>，三大指数都偏弱、跌多涨少。",
            "<mark>开盘跟跌在任何行情阶段都差不多</mark>，之后怎么走取决于阶段。",
            "<mark>上升期</mark>低开后盘中大多拉回，<mark>七成收盘翻红</mark>；<mark>震荡期、下行期</mark>低开后只有三成翻红，<mark>收盘保持下跌</mark>。",
            "影响<mark>只有一天</mark>，之后几天不再偏弱。",
        ],
        "stats": [
            {"k": "上升期 · 上证低开后翻红", "v": "71%", "s": "盘中平均 +0.83%，收盘 +0.29%（15 次）"},
            {"k": "震荡期 · 上证低开后翻红", "v": "31%", "s": "收盘平均 -0.55%，上涨概率 37%（41 次）"},
            {"k": "下行期 · 上证低开后翻红", "v": "31%", "s": "收盘平均 -0.53%，上涨概率 36%（33 次）"},
            {"k": "美股跌超 1% 后 · 上证开盘", "v": "-0.5%", "s": "三个阶段低开幅度差不多；创业板指、科创综指约 -1%"},
        ],
        "src": "2024-10-11 至 2026-12-11，标普 500 或纳斯达克综合指数隔夜跌超 1% 的 A 股交易日，按指定行情阶段（上升 / 震荡 / 下行）分组；翻红 = 低开后收盘高于前收；来源：腾讯财经美股与 A 股指数日线。",
    },
    "spring": {
        "title": "春季躁动：一季度股市更容易涨吗？",
        "url": "https://wanan99999.github.io/theory-research/reports/spring-rally.html",
        "concl": [
            "「春季躁动」<mark>只体现在二月</mark>：二月三大指数普遍上涨，<mark>上涨家数明显多于平时</mark>。",
            "<mark>一月、三月并不强</mark>，1~3 月合起来和其他时间差不多。",
            "二月的强势<mark>主要在春节之后</mark>，节前没有提前上涨。",
            "2015~2022 年也是<mark>二月最强</mark>，规律比较稳定。",
        ],
        "stats": [
            {"k": "2 月 · 上证平均月涨跌", "v": "+3.03%", "s": "2023~2026 年 4 年全部上涨"},
            {"k": "2 月 · 上涨家数占比", "v": "55%", "s": "其余月份 48%（p = 0.033）"},
            {"k": "春节后 10 个交易日 · 上证", "v": "+2.03%", "s": "4 年里 3 年上涨；任意 10 天 +0.01%，次数少不显著"},
            {"k": "2 月 · 科创综指平均月涨跌", "v": "+6.78%", "s": "4 年里 3 年上涨"},
        ],
        "src": "2023-01 至 2026-11 每月涨跌和每日上涨家数，2023~2026 年 4 个春节前后 10 个交易日对比任意同长度窗口；来源：腾讯财经指数日线、全 A 股日线。",
    },
    "fomc": {
        "title": "美联储议息后的第二天，A 股会跌吗？",
        "url": "https://wanan99999.github.io/theory-research/reports/fomc-nextday.html",
        "concl": [
            "美联储议息结果公布后的第一个 A 股交易日，<mark>上证指数明显偏弱、跌多涨少</mark>，创业板指方向一致，<mark>科创综指不明显</mark>。",
            "开盘正常，<mark>弱在盘中</mark>；和<mark>加息、降息还是不变无关</mark>，和美股当晚涨跌也无关。",
            "再下一个交易日<mark>不再偏弱、但波动变大</mark>；只有<mark>上涨行情里继续偏弱</mark>。",
            "<mark>公布前一天上证反而偏涨</mark>。",
        ],
        "stats": [
            {"k": "议息次日 · 上证上涨概率", "v": "31%", "s": "平时 53%，平均 -0.25%"},
            {"k": "议息次日 · 上证盘中上涨概率", "v": "31%", "s": "平时 55%，开盘跳空和平时一样"},
            {"k": "议息次日 · 上涨家数占比", "v": "41%", "s": "平时 49%"},
            {"k": "再下一日 · 上涨行情里上证", "v": "14%", "s": "上涨概率，14 次，平时 53%，平均 -0.44%"},
        ],
        "src": "2023-01 至 2026-12-10 共 32 次美联储议息（不含 2024-09-24 至 10-14），公布后第一个、第二个 A 股交易日对比其余交易日；来源：美联储官网议息日程、腾讯财经指数日线、全 A 股日线。",
    },
    "deliv": {
        "title": "股指期货、期权交割日，股市会跌吗？",
        "url": "https://wanan99999.github.io/theory-research/reports/delivery-day.html",
        "concl": [
            "股指期货交割日<mark>前一天上证指数明显偏弱</mark>，<mark>跌多涨少</mark>的家数也更多；创业板指方向一致但较弱，<mark>科创综指不明显</mark>。",
            "交割日<mark>当天也偏弱</mark>，上证更容易大跌，但和普通周五比差别不大。",
            "交割之后几天<mark>偏强</mark>，弱势<mark>不会延续</mark>。",
            "这个现象<mark>2023 年以后才出现</mark>，2015~2022 年没有。",
        ],
        "stats": [
            {"k": "交割前一天 · 上证平均", "v": "-0.31%", "s": "其他周四 +0.09%"},
            {"k": "交割前一天 · 上证上涨概率", "v": "40%", "s": "其他周四 56%"},
            {"k": "交割前一天 · 上涨家数占比", "v": "40%", "s": "平时 49%，68% 的日子跌多涨少"},
            {"k": "交割前一天 · 创业板指平均", "v": "-0.38%", "s": "上涨概率 38%，方向一致但不够显著"},
        ],
        "src": "2023-01 至 2026-12-08 共 47 个股指期货交割日（每月第三个周五，遇休市顺延）的前一个交易日，对比其他周四和平时；来源：腾讯财经指数日线、全 A 股日线。",
    },
}
ALERTS_DOWN = [
    {"scope": "创业板指、科创综指大跌风险", "cell": "全市场偏弱（逆回购）", "lvl": "high", "rid": "rr"},
    {"scope": "上证指数下跌风险", "cell": "", "lvl": "mid", "rid": "rr"},
]


def log(*a):
    msg = "[%s] %s" % (dt.datetime.now(BJ).strftime("%m-%d %H:%M:%S"), " ".join(str(x) for x in a))
    print(msg, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(msg + "\n")


def get(url, data=None, headers=None, n=4):
    for i in range(n):
        try:
            req = urllib.request.Request(url, data=data, headers=headers or {"User-Agent": "Mozilla/5.0"})
            return urllib.request.urlopen(req, timeout=25).read().decode("utf-8")
        except Exception as e:
            if i == n - 1:
                raise
            time.sleep(2 + 3 * i)


# ---------------- 财联社电报搜索 ----------------
Q = {"app": "CailianpressWeb", "os": "web", "sv": "8.4.6"}
_s = "&".join(f"{k}={Q[k]}" for k in sorted(Q))
CLS = "https://www.cls.cn/api/sw?" + "&".join(f"{k}={v}" for k, v in Q.items()) + "&sign=" + \
      hashlib.md5(hashlib.sha1(_s.encode()).hexdigest().encode()).hexdigest()
H = {"User-Agent": "Mozilla/5.0 Chrome/120", "Content-Type": "application/json", "Referer": "https://www.cls.cn/"}


def cls_search(kw, pages):
    out = []
    for p in range(pages):
        body = {"type": "telegram", "keyword": kw, "page": p, "rn": 20, **Q}
        rows = json.loads(get(CLS, json.dumps(body).encode(), H))["data"]["telegram"]["data"] or []
        for x in rows:
            out.append({"id": x["id"], "ts": dt.datetime.fromtimestamp(x["time"], BJ).strftime("%Y-%m-%d %H:%M"),
                        "text": re.sub(r"</?em>", "", x.get("descr") or "")})
        if len(rows) < 20:
            break
        time.sleep(0.6)
    return out


def head(x):
    t = x["text"].replace("\n", " ")
    m = re.match(r"【(.*?)】", t)
    if m:
        return m.group(1), t
    t2 = re.sub(r"^财联社\d+月\d+日电[，,]\s*", "", t)
    return re.split(r"[。；]", t2)[0][:90], t


EXCL = r"下周|本周|全周|专家|人士|基金|研报|指出|认为|沙特|韩国|日本|印尼|印度|美联储|RRP|欧洲|早间|精选|日历|晚间|前瞻|解读|分析|点评|收评|周报|观点|现阶段|研究逐步|发布会|债市|有望|或将|料将|预计"


def kind(h, t, ts):
    if re.search(EXCL, h):
        return None
    if not re.search(r"央行|人民银行", h) or "逆回购" not in h:
        return None
    if re.search(r"利率.{0,12}(下调|调整为|调整至|降低)|下调.{0,10}逆回购.{0,6}利率|降低中央银行政策利率", h):
        return "逆回购利率调整"
    if re.search(r"今日(进行|开展)", h) and "买断式" not in h:
        return "日常操作"
    if "买断式" in h and re.search(r"\d+月(中国)?(人民银行|开展了)|月开展了|月开展\d|月以固定数量", h) and not re.search(r"\d+月\d+日", h):
        return "买断式·月度结果"
    if re.search(r"每个工作日|启用|即日起", h):
        return "逆回购机制公告"
    m = re.search(r"(\d+)月(\d+)日", h)
    if not m and "买断式" in h and "开展" in h and "今日" not in h and not re.search(r"续做|续作", h) and ts.hour >= 15:
        return "逆回购·预告（买断式/7天）"
    if m and re.search(r"开展", h):
        mo, dd = int(m.group(1)), int(m.group(2))
        try:
            tgt = pd.Timestamp(ts.year + (1 if mo < ts.month - 6 else 0), mo, dd)
        except ValueError:
            return None
        if tgt.normalize() > ts.normalize():
            if "隔夜" in h and re.search(r"至|、", h):
                return "隔夜逆回购·期间预告"
            return "逆回购·预告（买断式/7天）"
    return None


GRP = {"逆回购·预告（买断式/7天）": "预告", "买断式·月度结果": "月度结果"}


# ---------------- 交易日 / 指数 ----------------
def trade_days():
    sys.path.insert(0, HERE)
    import data as D          # 复用信号引擎的交易日历缓存（新浪，含当年未来日期）
    return pd.DatetimeIndex(D.calendar())


def react(ts, days):
    d = pd.Timestamp(ts.date()); hm = ts.hour * 60 + ts.minute
    if d in days and hm < 570:
        return d, "盘前"
    if d in days and hm < 900:
        return d, "盘中"
    n = days[days > d]
    return (n[0] if len(n) else None), "盘后"


def kline(code, n=320):
    """腾讯指数日线（失败返回 None）"""
    try:
        u = "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=%s,day,,,%d,qfq" % (code, n)
        rows = json.loads(get(u))["data"][code]["day"]
        if code == "sh000680" and len(rows) < n:      # 科创综指：腾讯只有 2025-01-20 发布后的数据，更早的用新浪回溯数据
            import akshare as ak
            d = ak.stock_zh_index_daily(symbol=code).tail(n)
            old = pd.Series(d.close.astype(float).values, index=pd.to_datetime(d.date))
            new = pd.Series({pd.Timestamp(r[0]): float(r[2]) for r in rows})   # 新浪日线收盘后要晚几个小时才更新，最近的用腾讯
            return new.combine_first(old).sort_index().tail(n)
        return pd.Series({pd.Timestamp(r[0]): float(r[2]) for r in rows}).sort_index()
    except Exception as e:
        log("指数日线失败", code, e)
        return None


def state(close, asof):
    """asof 当天收盘时的行情状态：上行 / 下行 / 震荡（口径同研究）"""
    c = close[close.index <= asof]
    if len(c) < 80:
        return None
    ma = c.rolling(60).mean()
    last, m0, m20 = c.iloc[-1], ma.iloc[-1], ma.iloc[-21]
    if last > m0 and m0 > m20:
        return "上行"
    if last < m0 and m0 < m20:
        return "下行"
    return "震荡"


# ---------------- 主流程 ----------------
def color_of(st_cy):
    return "red" if st_cy == "下行" else "none"


def seed_events():
    if not os.path.exists(SEED):
        return []
    S = json.load(open(SEED, encoding="utf-8"))
    ev = []
    for e in S["events"]:
        ev.append({"ts": e["ts"], "head": e["head"], "grp": e["grp"], "day": e["day"], "seg": "盘后" if e["ts"][11:] >= "15:00" else "盘前",
                   "st_cy": e.get("st_cy"), "res": {"cy": e.get("sz399006"), "kc": e.get("sh000680"), "sh": e.get("sh000001")}})
    return ev


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-push", action="store_true")
    ap.add_argument("--pages", type=int, default=2)
    a = ap.parse_args()
    if not a.no_push:
        gitsync.catch_up(lambda *x: log(*x))   # 上次没推上去的先补推
    now = dt.datetime.now(BJ).replace(tzinfo=None)

    old = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else None
    sig = lambda o: json.dumps({**o, "updated": ""}, sort_keys=True, ensure_ascii=False)
    old_sig = sig(old) if old else None
    events = old["events"] if old else seed_events()
    have = {(e["grp"], e["day"]) for e in events}
    days = trade_days()

    # 1) 新公告
    raw = {}
    for kw in ["央行 逆回购", "买断式逆回购"]:
        try:
            for x in cls_search(kw, a.pages):
                raw[x["id"]] = x
        except Exception as e:
            log("财联社搜索失败", kw, e)
    if not raw:
        log("没有拿到任何电报，这次不更新")
        return
    closes = {k: kline(c) for k, c in IDX.items()}
    new = []
    for x in sorted(raw.values(), key=lambda x: x["ts"]):
        h, t = head(x); ts = pd.Timestamp(x["ts"]); g = GRP.get(kind(h, t, ts))
        if not g:
            continue
        d, seg = react(ts, days)
        if d is None:
            continue
        day = d.strftime("%Y-%m-%d")
        if (g, day) in have:
            continue
        # 行情状态看公告前最后一个收盘：盘后 = 当天收盘，盘前/盘中 = 前一交易日收盘
        asof = pd.Timestamp(ts.date()) if seg == "盘后" else days[days < d][-1]
        st = state(closes["cy"], asof) if closes["cy"] is not None else None
        e = {"ts": x["ts"], "head": h, "grp": g, "day": day, "seg": seg, "st_cy": st, "res": {}}
        events.append(e); have.add((g, day)); new.append(e)
        log("新公告", x["ts"], g, "→", day, "创业板", st, h)

    # 2) 已过去的反应日补上实际涨跌
    for e in events:
        if e.get("src", "rr") != "rr" or all(e["res"].get(k) is not None for k in IDX):
            continue
        d = pd.Timestamp(e["day"])
        if d > pd.Timestamp(now.date()) or (d == pd.Timestamp(now.date()) and now.hour < 15) or (d == pd.Timestamp(now.date()) and now.hour == 15 and now.minute < 5):
            continue
        for k, c in closes.items():
            if c is not None and d in c.index:
                i = c.index.get_loc(d)
                if i > 0:
                    e["res"][k] = round((c.iloc[i] / c.iloc[i - 1] - 1) * 100, 2)

    # 3) 每条公告的颜色和提示
    for e in events:
        if e.get("src", "rr") != "rr":
            continue
        e["color"] = color_of(e.get("st_cy"))
        e["alerts"] = ALERTS_DOWN if e["color"] == "red" else []
    events.sort(key=lambda e: e["ts"])

    cur = {}
    for k, c in closes.items():
        if c is not None:
            cur[k] = state(c, c.index[-1])
    out = {"updated": now.strftime("%Y-%m-%d %H:%M"), "state": cur, "state_date": closes["cy"].index[-1].strftime("%Y-%m-%d") if closes["cy"] is not None else None,
           "research": RESEARCH, "events": events}
    if old_sig == sig(out):
        log("没有变化（%d 条电报）" % len(raw))
        return
    tmp = OUT + ".tmp"
    json.dump(out, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    os.replace(tmp, OUT)
    log("已写 calendar.json：共 %d 条公告，新 %d 条" % (len(events), len(new)))
    if not a.no_push:
        push("%s 提醒日历%s" % (now.strftime("%Y-%m-%d %H:%M"), "：新公告" if new else ""))


def push(msg):
    g = lambda *x: subprocess.run(["git", "-C", ROOT] + list(x), capture_output=True, text=True, encoding="utf-8")
    lock = os.path.join(ROOT, ".git", "index.lock")
    for _ in range(60):                       # 信号任务正在提交时等它（最多 5 分钟）
        if not os.path.exists(lock):
            break
        time.sleep(5)
    g("add", "data/calendar.json")
    r = g("commit", "-m", msg, "--", "data/calendar.json")
    if "nothing to commit" in (r.stdout + r.stderr) or r.returncode != 0:
        log("没有提交：", (r.stdout + r.stderr)[-200:]); return
    gitsync.push_retry(lambda *x: log(*x), msg)   # 失败会等着重试约 8 分钟，再不行下次运行补推


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        log("出错：" + traceback.format_exc()[-800:])
        raise
