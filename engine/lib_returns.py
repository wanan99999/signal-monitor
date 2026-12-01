# -*- coding: utf-8 -*-
"""量化策略库首页「近一周 / 近一月 / 近一年」收益率：每晚按各策略规则在本机数据上复算一年半净值，写 data/lib_returns.json。
由 bt_nightly.py 在夜间回测之后调用（共用同一份数据）；也可单独跑：python engine/lib_returns.py [--no-push]

键 = 量化策略库 content.py 里的 slug。没有固定规则、无法复算的策略（消息股、只有设计的）不在这里。
口径说明（与聚宽原版的差别）：
  · 信号和成交都按收盘价（原版 14:50/14:55 盘中价）；单边成本 0.15%
  · ETF 择时用指数价代替 ETF，空仓部分按货币基金年化 1.5% 计
  · 股息率用东方财富分红明细（报告期 / 除权除息日 / 每 10 股派现 / 送转），算法照抄聚宽代码
"""
import os, sys, json, time, argparse
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import data as D
import combo2 as C2
from market import Book, er_ma_ok
from strategies import Clock

ROOT = D.ROOT
OUT = os.path.join(ROOT, "data", "lib_returns.json")
DIV = "div_em.pkl"
LOOK_MONTHS = 18            # 从 18 个月前开始跑（近一年收益前留半年建仓 / 预热）

# —— 股息率区间轮动 V1.4：代码 → (名称, 卖出线, 买入线) ——
ROT_BANDS = {"sh601398": ("工商银行", .040, .045), "sh601288": ("农业银行", .035, .040), "sh601988": ("中国银行", .040, .045),
             "sh601939": ("建设银行", .040, .045), "sh601658": ("邮储银行", .045, .050), "sh601328": ("交通银行", .050, .055),
             "sh601818": ("光大银行", .055, .060), "sh601998": ("中信银行", .045, .050), "sh600016": ("民生银行", .050, .055),
             "sh600000": ("浦发银行", .040, .045), "sh601916": ("浙商银行", .050, .055), "sh600036": ("招商银行", .050, .055),
             "sh601166": ("兴业银行", .055, .060), "sh601169": ("北京银行", .055, .060), "sz000001": ("平安银行", .050, .055),
             "sh600919": ("江苏银行", .045, .050), "sh600015": ("华夏银行", .055, .060), "sh601229": ("上海银行", .050, .055),
             "sh601009": ("南京银行", .045, .050), "sh601077": ("渝农商行", .045, .050), "sz002142": ("宁波银行", .025, .030),
             "sh600926": ("杭州银行", .040, .045)}
# —— 股息率分档建仓 V1.1：5 只 + 各自区间（静态股息率） ——
LADDER = {"sh601998": (.045, .050), "sh600015": (.055, .060), "sh600016": (.050, .055), "sz000001": (.050, .055), "sh600036": (.050, .055)}
GRID = [(-0.5, 0.0), (-0.3, 0.1), (-0.1, 0.2), (0.1, 0.3), (0.3, 0.4), (0.5, 0.5), (0.7, 0.6), (0.9, 0.7), (1.1, 0.8), (1.3, 0.9), (1.5, 1.0)]


# ============================== 分红数据 ==============================
def dividends(codes, max_age=7):
    """{code: DataFrame[rd, xr, cash(每股), bonus(每股送转)]}，只含已实施；一周刷新一次，抓不到沿用缓存"""
    old = D.load(DIV) or {}
    if old and D.age_days(DIV) <= max_age and set(codes) <= set(old):
        return old
    ak = D._ak()
    out = dict(old)
    for c in codes:
        try:
            df = D.retry(lambda: ak.stock_fhps_detail_em(symbol=c[2:]))
            df = df[df["方案进度"].astype(str).str.contains("实施")]
            x = pd.DataFrame(dict(rd=pd.to_datetime(df["报告期"], errors="coerce"), xr=pd.to_datetime(df["除权除息日"], errors="coerce"),
                                  cash=pd.to_numeric(df["现金分红-现金分红比例"], errors="coerce").fillna(0) / 10,
                                  bonus=pd.to_numeric(df["送转股份-送转总比例"], errors="coerce").fillna(0) / 10))
            out[c] = x.dropna(subset=["rd", "xr"]).sort_values("xr").reset_index(drop=True)
        except Exception as e:
            D.log("分红数据 %s 抓取失败（沿用缓存）：%s" % (c, e))
    D.save(DIV, out)
    return out


def _factor(x, xr):
    f = 1.0
    for b in x[(x.xr >= xr) & (x.bonus > 0)].bonus:
        f *= 1 + b
    return f


def ttm_dps(x, today):
    """聚宽 V1.2+ 口径：最近 12 个月报告期的每股现金分红（覆盖期折算，送转折算到当前股本）"""
    d = x[(x.cash > 0) & (x.xr <= today)].sort_values("rd")
    if d.empty:
        return None
    allx = x[x.xr <= today]
    end = d.rd.max(); start = end - pd.DateOffset(months=12)
    rds = sorted(pd.Timestamp(r) for r in d.rd.unique())
    prev = {r: (rds[i - 1] if i else r - pd.DateOffset(months=12)) for i, r in enumerate(rds)}
    dps = 0.0
    for _, r in d.iterrows():
        s0 = prev[pd.Timestamp(r.rd)]; span = (r.rd - s0).days
        part = max(0, (min(r.rd, end) - max(s0, start)).days) / span if span > 0 else 0
        if part > 0:
            dps += r.cash / _factor(allx, r.xr) * part
    return dps


def static_dps(x, today):
    """分档建仓口径：最近一个年度分红已实施的财年，每股现金分红合计"""
    d = x[x.xr <= today]
    ann = d[(d.rd.dt.month == 12) & (d.cash > 0)]
    if ann.empty:
        return None
    rows = d[(d.rd.dt.year == ann.rd.dt.year.max()) & (d.cash > 0)]
    return sum(r.cash / _factor(d, r.xr) for _, r in rows.iterrows())


def window_dps(x, d0, d1):
    """银行顺势 + 股息率仓位口径：窗口内除息的每股现金分红合计"""
    y = x[(x.xr >= d0) & (x.xr <= d1) & (x.cash > 0)]
    return sum(r.cash / _factor(x[(x.xr >= d0) & (x.xr <= d1)], r.xr) for _, r in y.iterrows())


# ============================== 各策略 ==============================
def run_fixed(m, ctx, start, plugin, params):
    cfg = dict(name=plugin, max_hold=99, tol=0.25, rule=dict(type="fixed"),
               sleeves=dict(x=dict(plugin=plugin, slot="steady", params=params)), alloc=dict(normal=dict(x=1.0)))
    b, _ = C2.run(m, ctx, start, cfg)
    return b.nav


class CoalP(C2.BankP):
    """煤炭板块顺势：规则同银行顺势，股票池换成申万一级煤炭（801951 煤炭开采 + 801952 焦炭）"""
    def __init__(self, m, ctx, start, **p):
        super().__init__(m, ctx, start, **p)
        codes = [("sh" if c.startswith("6") else "sz") + c for c, l2 in ctx.ind.items() if str(l2).startswith("80195")]
        self.banks = [c for c in codes if c in m.P.columns]
        self.tsh = (ctx.q["tcap"] / ctx.q["price"]).reindex(self.banks)

    def pool(self, y):
        m, n = self.m, self.p["pool_n"]
        def f():
            ye = m.dates[m.dates.year == y - 1]
            d = ye[-1] if len(ye) else m.dates[0]
            return list((m.U.loc[d, self.banks] * self.tsh).dropna().sort_values(ascending=False).index[:n])
        return self.ctx.cached(("coal_pool", y, n), f)

    def signal(self, d):
        m, i = self.m, self.pos[d]
        def f():
            rows = []
            for c in self.pool(d.year):
                if i < 249 or m.first[c] > m.dates[i - 249]:
                    continue
                w = m.P[c].iloc[i - 249:i + 1]
                rows.append(dict(code=c, dd=w.iloc[-1] / w.max() - 1, ret=w.iloc[-1] / m.P[c].iloc[i - 20] - 1))
            return pd.DataFrame(rows, columns=["code", "dd", "ret"]).sort_values("dd", ascending=False).reset_index(drop=True)
        return self.ctx.cached(("coal_sig", d), f)


def run_coal(m, ctx, start):
    p = CoalP(m, ctx, start, hold=3, keep_rank=5, chase=0.15)
    for d in p.ck.days:
        p.step(d)
    return p.b.nav


def run_bank_yield(m, ctx, start, div):
    """银行股顺势 + 股息率定仓位：选股同银行顺势；仓位 = 池平均股息率 3%→0、5%→满，10% 一档"""
    bp = C2.BankP(m, ctx, start)
    b, ck = Book(m), Clock(m, start)
    picks = []
    for d in ck.days:
        if ck.n(d) % 5 == 0:
            sig = bp.signal(d)
            rank = {c: k for k, c in enumerate(sig.code)}
            keep = [c for c in picks if c in rank and rank[c] < 6]
            for c in picks:
                if c not in keep and c in b.sh and not m.can_sell(c, d):
                    keep.append(c)
            need, new = 4 - len(keep), []
            for _, r in sig.iterrows():
                if need <= 0:
                    break
                if r.code in keep or not m.can_buy(r.code, d) or r.ret > 0.10:
                    continue
                new.append(r.code); need -= 1
            picks = keep + new
            i = m.dates.get_loc(d)
            d0, d1 = m.dates[max(0, i - 240)], m.dates[i - 1]
            ys = []
            for c in bp.pool(d.year):
                px = m.U.at[d1, c]
                if c in div and px and not np.isnan(px):
                    ys.append(window_dps(div[c], d0, d1) / px)
            y = float(np.mean(ys)) if ys else np.nan
            w = 1.0 if np.isnan(y) else round(min(1.0, max(0.0, (y - 0.03) / 0.02)) / 0.1) * 0.1
            for c in list(b.weights(d)):
                if c not in picks:
                    b.order_value(c, d, 0)
            tv = b.value(d) * w / 4
            for c in sorted(picks, key=lambda c: -b.pos_value(c, d)):
                if b.pos_value(c, d) > tv:
                    b.order_value(c, d, tv)
            for c in picks:
                if b.pos_value(c, d) < tv:
                    b.order_value(c, d, min(tv, b.pos_value(c, d) + b.cash / 1.0015))
        b.mark(d)
    return b.nav


def run_rotation(m, start, div):
    """股息率区间轮动 V1.4：TTM 股息率高于买入线可买、跌破卖出线卖；持 2 只 × 50%，换仓门槛 0.5 个百分点"""
    b, ck = Book(m), Clock(m, start)
    codes = [c for c in ROT_BANDS if c in m.U.columns and c in div]
    for d in ck.days:
        info = {}
        for c in codes:
            px = m.U_raw.at[d, c]
            if m.paused.at[d, c] or not px or np.isnan(px):
                continue
            dps = ttm_dps(div[c], d)
            if dps:
                y = dps / px; _, lo, hi = ROT_BANDS[c]
                info[c] = dict(y=y, lo=lo, hi=hi, dist=y - lo)
        held = [c for c in b.weights(d)]
        for c in held:
            if c in info and info[c]["y"] < info[c]["lo"]:
                b.order_value(c, d, 0)
        held = [c for c in b.weights(d)]
        cands = [c for c, x in info.items() if c not in held and x["y"] > x["hi"] and m.can_buy(c, d)]
        pool = sorted([c for c in held if c in info] + cands, key=lambda c: info[c]["dist"], reverse=True)
        target = pool[:2]
        out = [c for c in held if c in info and c not in target]
        ins = [c for c in target if c not in held]
        while out and ins:
            wi = min(ins, key=lambda c: info[c]["dist"]); so = max(out, key=lambda c: info[c]["dist"])
            if info[wi]["dist"] - info[so]["dist"] >= 0.005:
                break
            ins.remove(wi); out.remove(so)
        for c in out:
            if not b.order_value(c, d, 0):
                ins = sorted(ins, key=lambda c: info[c]["dist"])[1:]
        slots = 2 - len(b.weights(d))
        for c in sorted(ins, key=lambda c: info[c]["dist"], reverse=True)[:max(slots, 0)]:
            b.order_value(c, d, min(b.value(d) * 0.5, b.cash / 1.0015))
        b.mark(d)
    return b.nav


def run_ladder(m, start, div):
    """股息率分档建仓 V1.1：5 只，每只额度 = 总资产 20%，静态股息率到哪条档位线就调到哪条线的仓位"""
    b, ck = Book(m), Clock(m, start)
    idx = {c: None for c in LADDER}
    line = lambda c, k: LADDER[c][0] + k * (LADDER[c][1] - LADDER[c][0])
    def floor_i(c, y):
        i = 0
        for j, (k, _) in enumerate(GRID):
            if y >= line(c, k) - 1e-12:
                i = j
        return i
    def ceil_i(c, y):
        for j, (k, _) in enumerate(GRID):
            if y <= line(c, k) + 1e-12:
                return j
        return len(GRID) - 1
    for d in ck.days:
        quota = b.value(d) * 0.20
        plan = {}
        for c in LADDER:
            if c not in div or c not in m.U.columns or m.paused.at[d, c]:
                continue
            dps = static_dps(div[c], d)
            if not dps:
                continue
            y = dps / m.U_raw.at[d, c]
            cur = idx[c]
            new = floor_i(c, y) if cur is None else (floor_i(c, y) if floor_i(c, y) > cur else (ceil_i(c, y) if ceil_i(c, y) < cur else cur))
            if new != cur:
                plan[c] = new
        for c, new in sorted(plan.items(), key=lambda t: GRID[t[1]][1]):
            tgt = quota * GRID[new][1]
            if b.pos_value(c, d) > tgt:
                if b.order_value(c, d, tgt) or b.pos_value(c, d) <= tgt + 1:
                    idx[c] = new
        for c, new in plan.items():
            tgt = quota * GRID[new][1]
            if b.pos_value(c, d) < tgt:
                b.order_value(c, d, min(tgt, b.pos_value(c, d) + b.cash / 1.0015))
            idx[c] = new
        b.mark(d)
    return b.nav


def run_etf_er(m, start):
    """宽基 ETF 路径效率择时：四个指数各 1/4，ER(20)>0.2 且在 20 日均线上方持有，否则货币基金（年化 1.5%）"""
    syms = ["sh000300", "sh000905", "sh000852", "sz399006"]
    px = pd.DataFrame({s: D.index_daily(s) for s in syms}).sort_index()
    px = px[px.index <= m.today].ffill()
    dates = px.index[px.index >= pd.Timestamp(start)]
    ret = px.pct_change()
    cash_r = 1.015 ** (1 / 252) - 1
    hold = {s: False for s in syms}
    legs = {s: 0.25 for s in syms}
    nav = {}
    for d in dates:
        i = px.index.get_loc(d)
        for s in syms:                                   # 昨天收盘的信号决定今天持有什么
            r = ret[s].iat[i] if hold[s] else cash_r
            legs[s] *= 1 + (0 if np.isnan(r) else r)
        tot = sum(legs.values())
        for s in syms:
            new = er_ma_ok(px[s].values[:i + 1])
            if new != hold[s]:
                legs[s] *= 1 - 0.0015
                hold[s] = new
        nav[d] = tot
    return nav


# ============================== 汇总 ==============================
def periods(nav):
    s = pd.Series(nav).sort_index().astype(float)
    s = s[s > 0]
    if len(s) < 2:
        return None
    end = s.index[-1]
    def ret(off):
        base = s[s.index <= end - off]
        return round(float(s.iloc[-1] / base.iloc[-1] - 1), 4) if len(base) else None
    return dict(w=ret(pd.DateOffset(days=7)), m=ret(pd.DateOffset(months=1)), y=ret(pd.DateOffset(years=1)))


def compute(m, ctx, navs=None):
    """navs：已在别处算好的净值（如夜间回测的 V1.4），{slug: {date: nav}}"""
    t0 = time.time()
    start = m.dates[m.dates >= m.today - pd.DateOffset(months=LOOK_MONTHS)][0]
    banks = sorted(set(ctx.bank_codes) | set(ROT_BANDS) | set(LADDER))
    div = dividends(banks)
    jobs = [("stock-steady-trend", lambda: run_fixed(m, ctx, start, "steady", dict(hold=30, buffer=60, ind_max=5))),
            ("bank-momentum", lambda: run_fixed(m, ctx, start, "bank", {})),
            ("sector-momentum", lambda: run_coal(m, ctx, start)),
            ("div-momentum-position", lambda: run_bank_yield(m, ctx, start, div)),
            ("div-rotation", lambda: run_rotation(m, start, div)),
            ("div-ladder", lambda: run_ladder(m, start, div)),
            ("etf-er-timing", lambda: run_etf_er(m, start))]
    if not navs or "full-cycle-switch" not in navs:
        jobs.append(("full-cycle-switch", lambda: C2.run(m, ctx, start, C2.V14)[0].nav))
    out = {}
    for slug, nav in (navs or {}).items():
        out[slug] = periods(nav)
    for slug, f in jobs:
        t1 = time.time()
        try:
            out[slug] = periods(f())
            D.log("  策略库收益 %s：%s（%.0fs）" % (slug, out[slug], time.time() - t1))
        except Exception as e:
            D.log("  策略库收益 %s 出错：%s" % (slug, e))
    old = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
    for k, v in (old.get("items") or {}).items():          # 这次出错的沿用上次
        if not out.get(k):
            out[k] = v
    res = dict(asof=m.today.strftime("%Y-%m-%d"), ran=D.bj_now().strftime("%Y-%m-%d %H:%M"), items=out,
               note={"sector-momentum": "煤炭", "full-cycle-switch": "V1.4", "div-rotation": "V1.4", "div-ladder": "V1.1"})
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    D.log("策略库收益率完成：%d 个策略（%.0fs）" % (len(out), time.time() - t0))
    return res


if __name__ == "__main__":
    import bt_nightly as BN
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-push", action="store_true")
    a = ap.parse_args()
    m, ctx = BN.build_ctx()
    compute(m, ctx)
    if not a.no_push:
        BN.push("%s 策略库收益率" % m.today.strftime("%Y-%m-%d"), files=["data/lib_returns.json"])
