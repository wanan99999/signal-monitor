/* 策略信号前端：首页 = 策略卡片（买入/卖出计数）；#/策略id[/buy|sell|hold] = 该策略的操作提示 */
(function () {
  "use strict";
  var KEY = "sig-picked";
  var $ = function (id) { return document.getElementById(id); };
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var pct = function (x, d) { return x == null ? "—" : (x * 100).toFixed(d == null ? 1 : d) + "%"; };
  var spct = function (x, d) { return x == null ? "—" : (x > 0 ? "+" : "") + (x * 100).toFixed(d == null ? 2 : d) + "%"; };
  var md = function (s) { return s ? +s.slice(5, 7) + "月" + +s.slice(8, 10) + "日" : ""; };
  var WEEK = "日一二三四五六";
  // 三个位置：名称读引擎导出的 data/meta.json（load 里替换），这里只管颜色；meta 没读到时才用下面的名称
  var COLOR = { a: "#2a78d6", s: "#8a5cd1", b: "#c2871a" };
  var ALLOC = [["a", "稳健位", COLOR.a], ["s", "个股位", COLOR.s], ["b", "板块位", COLOR.b]];
  var isBuy = function (t) { return t.side === "买入" || t.side === "加仓"; };
  var isSell = function (t) { return t.side === "卖出" || t.side === "减仓"; };
  var DATA = null, CAL = null, IDXD = null, CALM = null, SKEY = "sig-start", CUR = null;   // CUR：详情页当前加载的起点数据

  // 每个策略自己的起点（存在浏览器里）；不在可选范围内就退回最早可选日
  function getStart(s) {
    var m = {}; try { m = JSON.parse(localStorage.getItem(SKEY)) || {}; } catch (e) {}
    return s.starts[m[s.id]] ? m[s.id] : s.default_start;
  }
  function setStart(id, d) {
    var m = {}; try { m = JSON.parse(localStorage.getItem(SKEY)) || {}; } catch (e) {}
    m[id] = d; try { localStorage.setItem(SKEY, JSON.stringify(m)); } catch (e) {}
  }
  function summ(s) { var x = s.starts[getStart(s)] || []; return { action: x[0], nb: x[1] || 0, ns: x[2] || 0, nh: x[3] || 0, reb: x[4], next: x[5] }; }

  function getPicked(all) {
    try {
      var x = JSON.parse(localStorage.getItem(KEY)), seen = JSON.parse(localStorage.getItem("sig-seen")) || [];
      if (Array.isArray(x)) return x.filter(function (id) { return all.indexOf(id) >= 0; })
        .concat(all.filter(function (id) { return id.indexOf("u-") === 0 && x.indexOf(id) < 0 && seen.indexOf(id) < 0; }));   // 新建的组合自动显示
    } catch (e) {}
    return all.slice();
  }
  function setPicked(x) { try { localStorage.setItem(KEY, JSON.stringify(x)); localStorage.setItem("sig-seen", JSON.stringify(DATA.strategies.map(function (s) { return s.id; }))); } catch (e) {} }
  function bjNow() { var d = new Date(); return new Date(d.getTime() + (d.getTimezoneOffset() + 480) * 60000); }
  function ymd(d) { return d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2) + "-" + ("0" + d.getDate()).slice(-2); }
  function modeTxt() { return DATA.mode === "intraday" ? "盘中提示" : "收盘复核"; }

  function load() {
    var src = (location.search.match(/[?&]src=([\w.-]+)/) || [])[1] || "signals.json";   // ?src= 仅用于本地测试
    var meta = fetch("data/meta.json?t=" + Date.now()).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; });
    fetch("data/calendar.json?t=" + Date.now()).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; })
      .then(function (c) { CAL = c; if ($("cal")) drawCal(); });
    fetch("data/idx_daily.json?t=" + Date.now()).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; })
      .then(function (x) { IDXD = x && x.d; if ($("cal") && CAL) drawCal(); });
    var sig = fetch("data/" + src + "?t=" + Date.now()).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
    Promise.all([sig, meta])
      .then(function (x) {
        if (x[1] && x[1].slots) ALLOC = x[1].slots.map(function (a) { return [a.key, a.name, COLOR[a.key] || "#888"]; });
        DATA = x[0]; route();
      })
      .catch(function () { $("view").innerHTML = '<p class="empty">数据加载失败，请稍后刷新。</p>'; });
  }

  function banners() {
    var j = DATA, now = bjNow(), mins = now.getHours() * 60 + now.getMinutes(), b = [];
    var wk = now.getDay() >= 1 && now.getDay() <= 5;
    if (j.date !== ymd(now) && wk && mins >= 14 * 60 + 45) b.push("今天的提示还没出来（最近一次是 " + md(j.date) + modeTxt() + "）。如果今天是交易日，可能是电脑没开机，请以聚宽为准。");
    if (j.date === ymd(now) && j.mode === "intraday" && mins >= 15 * 60 + 50) b.push("今天的收盘复核还没出来，下面是盘中提示。");
    (j.warnings || []).forEach(function (w) { b.push(w); });
    return b.length ? '<div class="banners">' + b.map(function (x) { return '<div class="banner">' + esc(x) + "</div>"; }).join("") + "</div>" : "";
  }

  function route() {
    if (!DATA) return;
    $("status").textContent = md(DATA.date) + " " + modeTxt() + " · 行情 " + DATA.quote_time;
    var m = location.hash.match(/^#\/([\w-]+)(?:\/(buy|sell|hold))?/);
    var s = m && DATA.strategies.filter(function (x) { return x.id === m[1]; })[0];
    if (!s) { $("view").innerHTML = home(); drawCal(); document.title = "策略信号"; return; }
    var sd = getStart(s), tab = m[2];
    document.title = s.title + " · 策略信号";
    if (CUR && CUR.id === s.id && CUR.start === sd && CUR.date === DATA.date && CUR.mode === DATA.mode) return show(s, CUR, tab);
    $("view").innerHTML = '<a class="back" href="#/">← 全部策略</a><p class="loading">加载中…</p>';
    fetch("data/s/" + s.id + "/" + sd + ".json?t=" + Date.now()).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (o) { CUR = o; show(s, o, tab); })
      .catch(function () { $("view").innerHTML = '<a class="back" href="#/">← 全部策略</a><p class="empty">这个起点的数据加载失败，请稍后刷新。</p>'; });
  }

  function show(meta, o, tab) {
    $("view").innerHTML = detail(meta, o, tab);
    chart(o); bindTabs(o);
    var sel = $("startSel");
    if (sel) sel.addEventListener("change", function () {
      setStart(meta.id, sel.value); CUR = null;
      history.replaceState(null, "", "#/" + meta.id); route();
    });
  }

  function startPicker(meta, cur) {
    var ds = Object.keys(meta.starts).sort().reverse(), today = DATA.date;
    var opt = ds.map(function (d) {
      var w = WEEK[new Date(d + "T00:00:00").getDay()];
      var tail = d === today ? "（今天）" : d === meta.default_start ? "（最早可选）" : "";
      return '<option value="' + d + '"' + (d === cur ? " selected" : "") + ">" + md(d) + " 周" + w + tail + "</option>";
    }).join("");
    return '<label class="startpick"><span>从</span><select id="startSel" aria-label="开始跟的日期">' + opt + "</select><span>开始跟</span></label>";
  }

  // ---------------- 首页 ----------------
  function home() {
    var j = DATA, all = j.strategies.map(function (s) { return s.id; }), picked = getPicked(all);
    var shown = j.strategies.filter(function (s) { return picked.indexOf(s.id) >= 0; });
    var nb = 0, ns = 0, act = 0;
    shown.forEach(function (s) {
      var x = summ(s);
      nb += x.nb; ns += x.ns; if (x.nb + x.ns) act++;
    });
    var d = new Date(j.date + "T00:00:00");
    var when = j.mode === "intraday"
      ? "按 " + j.quote_time + " 的价格估算今天 14:50 该做的操作，收盘后 15:35 用收盘价再核对一次。"
      : "已用收盘价复核今天的操作；下一个交易日 " + md(j.next_trade_day) + " 14:30 出新的盘中提示。";
    var head = shown.length ? (act ? act + " 个策略今天要操作" : "今天都不用操作") : "还没选择策略";
    var h = ['<section class="hero"><div class="eyebrow"><span class="dot' + (j.mode === "intraday" ? " live" : "") + '"></span>' + modeTxt() + " · " +
      j.date.slice(0, 4) + " 年 " + (+j.date.slice(5, 7)) + " 月 " + (+j.date.slice(8, 10)) + " 日 · 周" + WEEK[d.getDay()] + " · 行情 " + j.quote_time + "</div>",
      '<h1 class="' + (act ? "act" : "") + '">' + head + "</h1>",
      "<p>" + (shown.length ? "你关注的 " + shown.length + " 个策略。" : "") + when + "</p>",
      '<div class="stats"><div class="stat"><div class="k">今天要买入</div><div class="v num buy">' + nb + '<small>笔</small></div></div>' +
      '<div class="stat"><div class="k">今天要卖出</div><div class="v num sell">' + ns + '<small>笔</small></div></div>' +
      '<div class="stat"><div class="k">下个交易日</div><div class="v num">' + +j.next_trade_day.slice(5, 7) + "/" + +j.next_trade_day.slice(8, 10) + "</div></div></div></section>", '<section class="cal" id="cal" aria-label="提醒日历"></section>', banners()];
    if (!shown.length) h.push('<p class="empty">还没有选择策略。点右上角「选择策略」勾选要看的策略。</p>');
    (j.cats || [{ id: null, title: "策略", desc: "" }]).forEach(function (c) {
      var ss = shown.filter(function (s) { return !c.id || s.cat === c.id; });
      if (!ss.length) return;
      h.push('<section class="sec" style="--c:var(--c-' + c.id + ')"><div class="sec-h"><h2>' + esc(c.title) + '</h2><span class="n">' + ss.length + "</span></div><p>" + esc(c.desc) + '</p><div class="cards">' + ss.map(card).join("") + "</div></section>");
    });
    return h.join("");
  }

  function card(s) {
    var x = summ(s), b = x.nb, se = x.ns;
    var tag = s.stale ? "上次结果" : "今天" + x.action;
    var reb = (x.reb ? "今天调仓日" : "下次调仓 " + md(x.next)) + " · " + md(getStart(s)) + "起跟";
    return '<article class="card"><a class="cover" href="#/' + s.id + '" aria-label="查看' + esc(s.title) + '的操作提示"></a>' +
      '<div class="card-top"><span class="tag t-' + x.action + '">' + tag + '</span><span class="card-meta">' + reb + "</span></div>" +
      "<h3>" + esc(s.title) + "</h3><p>" + esc(s.tagline || s.rule) + "</p>" +
      '<div class="card-sig"><a class="sig buy' + (b ? " on" : "") + '" href="#/' + s.id + '/buy">买入 <b>' + b + '</b></a>' +
      '<a class="sig sell' + (se ? " on" : "") + '" href="#/' + s.id + '/sell">卖出 <b>' + se + "</b></a>" +
      '<span class="hold">持有 ' + x.nh + " 只</span></div></article>";
  }

  // ---------------- 详情页 ----------------
  function detail(meta, s, tab) {
    var buys = s.trades.filter(isBuy), sells = s.trades.filter(isSell);
    tab = tab || (buys.length ? "buy" : sells.length ? "sell" : "hold");
    var h = ['<a class="back" href="#/">← 全部策略</a>', banners()];
    h.push('<section class="d-head"><div class="card-top"><span class="tag t-' + s.action + '">今天' + s.action + '</span><span class="pill' + (DATA.mode === "intraday" ? " live" : "") + '"><span class="dot"></span>' + modeTxt() + " · " + DATA.quote_time + "</span></div>" +
      "<h1>" + esc(meta.title) + "</h1><p>" + esc(meta.tagline || "") + "</p>" + startPicker(meta, s.start) +
      '<p class="note">' + (s.start === DATA.date ? "今天开始跟：今天空仓，按策略清单建仓" : md(s.start) + " 空仓起步、当天建仓") +
      "，之后按规则调仓。下面的买卖提示、持有清单和走势都按这个起点计算。</p>" +
      '<div class="d-meta"><span>' + (s.rebalance_today ? "今天是例行调仓日" : "下次例行调仓：" + md(s.next_rebalance)) + "</span><span>持有 " + s.holdings.length + " 只 · 现金 " + pct(Math.max(0, s.cash)) + "</span>" +
      (meta.link ? '<a href="' + meta.link + '" target="_blank" rel="noopener">规则详细说明 ↗</a>' : "") + "</div></section>");
    if (s.alloc) {
      var al = s.alloc;
      h.push('<section class="panel"><h2>今天钱怎么分</h2><div class="alloc" role="img" aria-label="资金分配">' + ALLOC.map(function (a) { return al[a[0]] > 0 ? '<i style="flex:' + al[a[0]] + ";background:" + a[2] + '"></i>' : ""; }).join("") + "</div>" +
        '<div class="legend">' + ALLOC.map(function (a) { return '<span style="--c:' + a[2] + '">' + a[1] + " " + Math.round(al[a[0]] * 100) + "%</span>"; }).join("") + "</div></section>");
    }
    var label = DATA.mode === "intraday" ? "按 " + DATA.quote_time + " 价格估算，14:50 操作" : "收盘价复核后的今天操作";
    h.push('<section class="panel"><h2>操作提示 <span class="hint">' + label + "</span></h2>" +
      '<div class="tabs" role="tablist">' +
      tabBtn("buy", "买入", buys.length, tab) + tabBtn("sell", "卖出", sells.length, tab) + tabBtn("hold", "持有", s.holdings.length, tab) + "</div>" +
      '<div class="list" id="list">' + listHtml(s, tab) + "</div>" +
      (s.minor ? '<div class="note">另有 ' + s.minor + " 笔仓位变动不到 1.5% 的微调，可忽略。</div>" : "") +
      (s.intraday ? '<div class="cmp' + (s.intraday_same ? "" : " diff") + '">' + (s.intraday_same ? "和盘中提示一致。" :
        "和盘中提示不一致（盘中提示：" + (s.intraday.trades.length ? s.intraday.trades.map(function (t) { return t.side + t.name; }).join("、") : "不操作") + "），以这里为准。") + "</div>" : "") +
      (s.start === DATA.date ? "" : '<div class="note">如果你是今天才开始、现在空仓：照「持有」里的清单和比例买入，就和这个起点的策略同步了；或者把起点改成今天。</div>') + "</section>");
    h.push('<div class="grid2"><section class="panel"><h2>判断依据</h2><ul class="conds">' + (s.conditions || []).map(function (c) {
      return '<li><span class="' + (c.ok ? "ok" : "no") + '">' + (c.ok ? "✓" : "✗") + "</span><span>" + esc(c.text) + "</span></li>";
    }).join("") + '</ul><div class="note">规则：' + esc(s.rule) + "</div></section>" +
      '<section class="panel"><h2>模拟账户走势 <span class="hint">' + md(s.nav.dates[0]) + " 起按规则运行</span></h2>" +
      '<div class="chart" id="chart"></div><div class="note">累计 <span class="num">' + spct(s.perf.total, 1) + "</span> · 期间最大回落 <span class=\"num\">" + pct(s.perf.maxdd) + "</span>（含手续费估算）</div></section></div>");
    h.push('<section class="panel"><h2>最近的操作</h2><div class="hist">' + s.history.slice(0, 20).map(function (d) {
      return '<div><span class="d">' + d.date + "</span>" + d.trades.map(function (t) { return '<span class="s-' + t.side + '">' + t.side + "</span>" + esc(t.name); }).join("，") + "</div>";
    }).join("") + "</div></section>");
    return h.join("");
  }

  function tabBtn(id, name, n, cur) {
    var cls = id === "buy" ? "buy" : id === "sell" ? "sell" : "hold";
    return '<button type="button" role="tab" class="sig ' + cls + (n ? " on" : "") + '" data-tab="' + id + '" aria-selected="' + (id === cur) + '">' + name + " <b>" + n + "</b></button>";
  }

  function listHtml(s, tab) {
    if (tab === "hold") {
      if (!s.holdings.length) return '<p class="empty-s">现在空仓</p>';
      return s.holdings.map(function (x) {
        var c = x.chg == null ? "" : x.chg > 0 ? "up" : x.chg < 0 ? "dn" : "";
        return '<div class="row"><div class="nm">' + esc(x.name) + '<span class="cd">' + x.code + '</span></div><div class="rt num">' + pct(x.weight) +
          '<small class="' + c + '">' + (x.price != null ? x.price : "—") + " · " + spct(x.chg) + "</small></div></div>";
      }).join("");
    }
    var ts = s.trades.filter(tab === "buy" ? isBuy : isSell);
    if (!ts.length) return '<p class="empty-s">今天没有需要' + (tab === "buy" ? "买入" : "卖出") + "的股票</p>";
    return ts.map(function (t) {
      return '<div class="row"><div class="nm"><span class="side ' + t.side + '">' + t.side + "</span>" + esc(t.name) + '<span class="cd">' + t.code + "</span></div>" +
        '<div class="rt num">' + pct(t.w0) + " → " + pct(t.w1) + "<small>" + (t.price != null ? "现价 " + t.price : "") + "</small></div>" +
        (t.why ? '<div class="sub">' + esc(t.why) + "</div>" : "") + "</div>";
    }).join("");
  }

  function bindTabs(s) {
    [].forEach.call(document.querySelectorAll(".tabs [data-tab]"), function (b) {
      b.addEventListener("click", function () {
        var t = b.getAttribute("data-tab");
        history.replaceState(null, "", "#/" + s.id + "/" + t);
        [].forEach.call(document.querySelectorAll(".tabs [data-tab]"), function (x) { x.setAttribute("aria-selected", x === b); });
        $("list").innerHTML = listHtml(s, t);
      });
    });
  }

  function chart(s) {
    var el = $("chart"); if (!el || !s.nav || !s.nav.v.length) return;
    var v = s.nav.v, dts = s.nav.dates, W = 600, H = 170, P = 4;
    var lo = Math.min.apply(null, v), hi = Math.max.apply(null, v); if (hi === lo) hi = lo + 0.01;
    var x = function (i) { return P + i * (W - 2 * P) / Math.max(1, v.length - 1); };
    var y = function (val) { return P + (hi - val) * (H - 2 * P) / (hi - lo); };
    var d = v.map(function (val, i) { return (i ? "L" : "M") + x(i).toFixed(1) + " " + y(val).toFixed(1); }).join("");
    var base = y(1);
    el.innerHTML = '<svg viewBox="0 0 ' + W + " " + H + '" preserveAspectRatio="none" role="img" aria-label="模拟账户净值">' +
      '<defs><linearGradient id="fill" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="var(--accent)" stop-opacity=".16"/><stop offset="1" stop-color="var(--accent)" stop-opacity="0"/></linearGradient></defs>' +
      '<path d="' + d + "L" + x(v.length - 1) + " " + H + "L" + x(0) + " " + H + 'Z" fill="url(#fill)"/>' +
      (base > P && base < H - P ? '<line x1="0" x2="' + W + '" y1="' + base + '" y2="' + base + '" stroke="var(--rule)" stroke-dasharray="3 3" vector-effect="non-scaling-stroke"/>' : "") +
      '<path d="' + d + '" fill="none" stroke="var(--accent)" stroke-width="2" vector-effect="non-scaling-stroke"/>' +
      '<line class="cx" x1="0" x2="0" y1="0" y2="' + H + '" stroke="var(--ink-3)" stroke-width="1" vector-effect="non-scaling-stroke" visibility="hidden"/></svg>';
    var svg = el.querySelector("svg"), cx = el.querySelector(".cx"), tip = $("tip");
    function move(ev) {
      var r = svg.getBoundingClientRect(), px = (ev.touches ? ev.touches[0].clientX : ev.clientX) - r.left;
      var i = Math.round((px / r.width * W - P) / (W - 2 * P) * (v.length - 1)); i = Math.max(0, Math.min(v.length - 1, i));
      cx.setAttribute("x1", x(i)); cx.setAttribute("x2", x(i)); cx.setAttribute("visibility", "visible");
      tip.hidden = false; tip.innerHTML = dts[i] + "<br>净值 <b class='num'>" + v[i].toFixed(3) + "</b>";
      var tx = r.left + px + 12; if (tx + 130 > window.innerWidth) tx = r.left + px - 140;
      tip.style.left = tx + "px"; tip.style.top = (r.top + 8) + "px";
    }
    function out() { cx.setAttribute("visibility", "hidden"); tip.hidden = true; }
    svg.addEventListener("mousemove", move); svg.addEventListener("touchmove", move, { passive: true });
    svg.addEventListener("mouseleave", out); svg.addEventListener("touchend", out);
  }


  // ---------------- 提醒日历（data/calendar.json，engine/news_cal.py 生成） ----------------
  var LVL = { red: "下跌风险", green: "上涨机会", info: "期指交割日" };
  // 格子里的标签：只允许在 <wbr> 处换行（下跌/风险），字放不下时整齐断成两行，不会冲出格子
  var LVL_BR = { "下跌风险": "下跌<wbr>风险", "上涨机会": "上涨<wbr>机会", "多空都有": "多空<wbr>都有", "期指交割日": "期指<wbr>交割日", "议息日": "议息日", "春节后": "春节后", "春节": "春节", "有公告": "有公告" };
  function lbHtml(t) { return LVL_BR[t] || esc(t); }
  function hm(ts) { return ts.slice(11, 16); }
  function dayDiffTxt(ann, day) {            // 公告日相对反应日：昨日 / 今日 / 上周五 / M月D日
    var a = new Date(ann + "T00:00:00"), d = new Date(day + "T00:00:00"), n = Math.round((d - a) / 864e5);
    if (n === 0) return "当日";
    if (n === 1) return "昨日";
    if (n <= 3 && a.getDay() === 5) return "上周五";
    return md(ann);
  }
  // 提醒事项（每条判断规则一项）；关闭的存在本机 localStorage，不出现在日历、顶部提示和详情里
  var RULES = {
    deliv: { name: "股指期货交割前一日", rk: "deliv" },
    fomc: { name: "美联储议息次日", rk: "fomc" },
    fomc2: { name: "美联储议息再下一日（上涨行情中）", rk: "fomc" },
    holiday: { name: "短假期节前最后一天", rk: "holiday" },
    rr: { name: "央行逆回购公告次日", rk: "rr" },
    drop: { name: "上证跳空低开、大跌后", rk: "drop" },
    usdrop_up: { name: "美股隔夜大跌 · 上升期", rk: "usdrop" },
    deliv0: { name: "股指期货交割日", rk: "deliv" },
    fomc0: { name: "美联储议息日", rk: "fomc" },
    usdrop: { name: "美股隔夜大跌 · 震荡期、下行期", rk: "usdrop" },
    spring0: { name: "春节后第一个交易日", rk: "spring" }
  };
  var OFFK = "sig-cal-off";
  function ruleKey(e) { if (e.src === "deliv") return e.color === "info" ? "deliv0" : "deliv"; if (e.src === "usdrop") return e.color === "green" ? "usdrop_up" : "usdrop"; return e.src || "rr"; }
  var DEFOFF = ["usdrop_up", "usdrop"], DEFK = "sig-cal-defoff";   // 默认关闭的提醒：每台设备只预设一次，之后按用户自己的开关
  (function () {
    try {
      var done = JSON.parse(localStorage.getItem(DEFK)) || [], off = JSON.parse(localStorage.getItem(OFFK)) || [], ch = false;
      DEFOFF.forEach(function (k) { if (done.indexOf(k) < 0) { done.push(k); if (off.indexOf(k) < 0) off.push(k); ch = true; } });
      if (ch) { localStorage.setItem(OFFK, JSON.stringify(off)); localStorage.setItem(DEFK, JSON.stringify(done)); }
    } catch (x) {}
  })();
  function calOff() { try { return JSON.parse(localStorage.getItem(OFFK)) || []; } catch (x) { return []; } }
  function setCalOff(a) { try { localStorage.setItem(OFFK, JSON.stringify(a)); } catch (x) {} }
  function calByDay() {
    var m = {}, off = calOff();
    (CAL ? CAL.events : []).forEach(function (e) { if (off.indexOf(ruleKey(e)) < 0) (m[e.day] = m[e.day] || []).push(e); });
    return m;
  }
  function ruleList() {                       // 从日历数据汇总出每一项提醒：颜色、格子文字、下次日期
    var today = ymd(bjNow()), r = {};
    (CAL ? CAL.events : []).forEach(function (e) {
      var k = ruleKey(e), o = r[k] || (r[k] = { k: k, color: "none", cell: "", next: null, n: 0 });
      if (e.color === "red" || e.color === "green" || (e.color === "info" && o.color === "none")) o.color = e.color;
      var c = e.alerts.map(function (a) { return a.cell; }).filter(Boolean)[0]; if (c && !o.cell) o.cell = c;
      if (e.color !== "none" && e.day >= today && (!o.next || e.day < o.next)) o.next = e.day;
      if (e.color !== "none") o.n++;
    });
    var order = Object.keys(RULES);
    return Object.keys(r).map(function (k) { return r[k]; }).filter(function (o) { return o.color !== "none"; })
      .sort(function (a, b) { return (order.indexOf(a.k) + 99 * (order.indexOf(a.k) < 0)) - (order.indexOf(b.k) + 99 * (order.indexOf(b.k) < 0)); });
  }
  var GEAR = '<svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/></svg>';
  function ruleDlg() {
    var off = calOff(), L = ruleList(), G = [["red", "下跌风险"], ["green", "上涨机会"], ["info", "信息提示"]];
    var on = L.filter(function (o) { return off.indexOf(o.k) < 0; }).length;
    var h = ['<h2>管理提醒事项</h2><p class="rd-sub">共 ' + L.length + " 项，已开启 " + on + " 项。关掉的提醒不会出现在日历、顶部提示和详情里；设置只保存在这台设备上。</p>"];
    G.forEach(function (g) {
      var xs = L.filter(function (o) { return o.color === g[0]; }); if (!xs.length) return;
      h.push('<div class="rg-h"><i class="c-' + g[0] + '"></i>' + g[1] + " · " + xs.length + " 项</div>");
      xs.forEach(function (o) {
        var m = RULES[o.k] || {}, r = CAL.research[m.rk || o.k];
        h.push('<div class="rule' + (off.indexOf(o.k) >= 0 ? " is-off" : "") + '"><label class="rl-main" for="rs-' + o.k + '"><b>' + esc(m.name || o.k) + "</b><small>" +
          (o.cell ? "日历显示「" + esc(o.cell) + "」 · " : "") + (o.next ? "下次 " + md(o.next) : "近期没有") + "</small></label>" +
          (r ? '<a class="rl-src" href="' + r.url + '" target="_blank" rel="noopener" title="' + esc(r.title) + '">研究 ↗</a>' : "") +
          '<input type="checkbox" class="sw" role="switch" id="rs-' + o.k + '" data-k="' + o.k + '"' + (off.indexOf(o.k) < 0 ? " checked" : "") + ' aria-label="' + esc(m.name || o.k) + '"></div>');
      });
    });
    h.push('<div class="rd-act"><button type="button" class="ghost" id="ruleAll">全部开启</button><button type="button" class="primary" id="ruleOk">完成</button></div>');
    $("ruleBody").innerHTML = h.join("");
    [].forEach.call($("ruleBody").querySelectorAll(".sw"), function (i) {
      i.addEventListener("change", function () {
        var a = calOff().filter(function (k) { return k !== i.getAttribute("data-k"); });
        if (!i.checked) a.push(i.getAttribute("data-k"));
        setCalOff(a); i.closest(".rule").classList.toggle("is-off", !i.checked); drawCal();
        $("ruleBody").querySelector(".rd-sub").firstChild.nodeValue = "共 " + L.length + " 项，已开启 " + (L.length - a.length) + " 项。关掉的提醒不会出现在日历、顶部提示和详情里；设置只保存在这台设备上。";
      });
    });
    $("ruleAll").addEventListener("click", function () { setCalOff([]); drawCal(); ruleDlg(); });
    $("ruleOk").addEventListener("click", function () { $("ruleDlg").close(); });
    if (!$("ruleDlg").open) $("ruleDlg").showModal();
  }
  function infoLb(es) { var e = es.filter(function (x) { return x.color === "info"; })[0]; return (e && e.lb) || "期指交割日"; }
  function dayColor(es) {
    if (es.some(function (e) { return e.color === "red"; })) return "red";
    if (es.some(function (e) { return e.color === "green"; })) return "green";
    if (es.some(function (e) { return e.color === "info"; })) return "info";
    return "none";
  }
  function whyOf(e, day) {
    if (e.why_full) return e.why_full;
    var w = e.why || "央行发布：" + e.head.replace(/^(央行|中国人民银行|人民银行)[：:]\s*/, "");
    return dayDiffTxt(e.ts.slice(0, 10), day) + " " + (e.why ? "" : hm(e.ts) + " ") + w;
  }
  function resTxt(e, short) {
    var r = e.res || {};
    if (e.src === "deliv" || e.src === "holiday" || e.src === "month" || e.src === "fomc" || e.src === "fomc2" || e.src === "fomc0" || e.src === "spring0" || e.src === "usdrop") {
      if (r.sh == null) return "";
      var k = e.alerts.length && /创业板/.test(e.alerts[0].scope) ? ["创 ", r.cy] : ["沪 ", r.sh];
      return short ? k[0] + fmtR(k[1]) : "当天实际：上证 " + fmtR(r.sh) + " · 创业板指 " + fmtR(r.cy) + " · 科创综指 " + fmtR(r.kc);
    }
    if (e.src === "drop") return r.sh == null ? "" : (short ? "沪 " : "当天实际：沪指 ") + fmtR(r.sh);
    if (r.cy == null) return "";
    return short ? "创 " + fmtR(r.cy) : "当天实际：创业板 " + fmtR(r.cy) + " · 科创综指 " + fmtR(r.kc) + " · 沪指 " + fmtR(r.sh);
  }
  function fmtR(x) { return x == null ? "—" : (x > 0 ? "+" : "") + x.toFixed(2) + "%"; }

  function drawCal() {
    var el = $("cal"); if (!el) return;
    if (!CAL) { el.innerHTML = ""; return; }
    var today = ymd(bjNow()), by = calByDay();
    if (!CALM) CALM = today.slice(0, 7);
    var y = +CALM.slice(0, 4), mo = +CALM.slice(5, 7);
    var first = new Date(y, mo - 1, 1), last = new Date(y, mo, 0).getDate();
    var lead = (first.getDay() + 6) % 7; if (lead > 4) lead = 0;      // 周六/周日开头的月份从下周一排起
    var cells = [], i;
    for (i = 0; i < lead; i++) cells.push('<div class="cd pad"></div>');
    for (i = 1; i <= last; i++) {
      var dt = new Date(y, mo - 1, i), w = dt.getDay(); if (w === 0 || w === 6) continue;
      var key = ymd(dt), es = by[key], c = es ? dayColor(es) : "", cls = "cd" + (key === today ? " today" : "") + (key < today ? " past" : "");
      if (!es) {
        var ix = IDXD && IDXD[key];
        cells.push('<div class="' + cls + (ix ? ' ix-on" role="button" tabindex="0" data-day="' + key + '" aria-label="' + md(key) + ' 三大指数涨跌' : "") + '"><span class="dn num">' + i + "</span></div>");
        continue;
      }
      var hot = es.filter(function (e) { return e.alerts.length; }), e0 = (hot.length ? hot : es)[0], body;
      if (c === "none") body = '<span class="lb mute">有公告</span><span class="sc">研究显示无影响</span>';
      else if (c === "info") body = '<span class="lb">' + lbHtml(infoLb(es)) + '</span><span class="sc">信息提示' + (es.some(function (e) { return e.pending; }) ? "（待确认）" : "") + "</span>";
      else body = '<span class="lb">' + lbHtml(hot.some(function (e) { return e.color === "red"; }) && hot.some(function (e) { return e.color === "green"; }) ? "多空都有" : LVL[c]) + '</span><span class="sc">' +
        esc(hot.map(function (e) { return e.alerts.map(function (a) { return a.cell != null ? a.cell : a.scope.replace("下跌风险", ""); }).filter(Boolean).join(" · ") + (e.prelim ? "（预判）" : "") + (e.pending ? "（待确认）" : ""); }).join(" / ")).replace(/（([^（）]*)）/g, '<i class="sr"><b class="pp">（</b>$1<b class="pp">）</b></i>') + "</span>";
      var rt = resTxt(e0, true), res = rt ? '<span class="rs num">' + rt + "</span>" : "";
      cells.push('<button type="button" class="' + cls + " on c-" + c + '" data-day="' + key + '" aria-label="' + md(key) + " " + (c === "info" ? infoLb(es) : LVL[c] || "有公告") + '"><span class="dn num">' + i + "</span>" + body + res + "</button>");
    }
    // 顶部一句话：今天/接下来的提示；没有就说明现在的行情状态
    var up = Object.keys(by).filter(function (d) { var c = dayColor(by[d]); return d >= today && (c === "red" || c === "green"); }).sort()[0], next;
    if (up) {
      var ue = by[up].filter(function (e) { return e.alerts.length; })[0], c2 = dayColor(by[up]);
      next = '<button type="button" class="cal-next c-' + c2 + '" data-day="' + up + '"><b>' + (up === today ? "今天" : md(up)) + " " + LVL[c2] + "</b>：" +
        esc(ue.alerts.map(function (a) { return a.scope; }).join("、")) + '<span class="why">原因：' + esc(whyOf(ue, up)) + " ›</span></button>";
    } else {
      next = '<div class="cal-next">近期没有提示。</div>';
    }
    var offN = calOff().length;
    el.innerHTML = '<div class="cal-h"><div class="cal-t"><h2>提醒日历</h2><button type="button" class="cal-gear" id="calGear" aria-label="管理提醒事项" title="管理提醒事项">' + GEAR + '</button></div><div class="cal-nav"><button type="button" data-m="-1" aria-label="上个月">‹</button><span class="num">' + y + "年" + mo + '月</span><button type="button" data-m="1" aria-label="下个月">›</button>' +
      (CALM !== today.slice(0, 7) ? '<button type="button" class="tm" data-m="0">本月</button>' : "") + "</div></div>" + next +
      '<div class="cal-grid"><div class="wk">周一</div><div class="wk">周二</div><div class="wk">周三</div><div class="wk">周四</div><div class="wk">周五</div>' + cells.join("") + "</div>" +
      '<div class="cal-leg"><span><i class="c-red"></i>研究显示有下跌概率</span><span><i class="c-green"></i>有上涨概率</span><span><i class="c-info"></i>信息提示</span><span><i></i>无提示</span>' + (offN ? '<button type="button" class="cal-off" id="calOffBtn">已关闭 ' + offN + " 项提醒</button>" : "") + '<span class="upd">更新于 ' + esc(CAL.updated.slice(5)) + "</span></div>";
    $("calGear").addEventListener("click", ruleDlg);
    if ($("calOffBtn")) $("calOffBtn").addEventListener("click", ruleDlg);
    [].forEach.call(el.querySelectorAll("[data-m]"), function (b) {
      b.addEventListener("click", function () {
        var k = +b.getAttribute("data-m");
        if (!k) CALM = today.slice(0, 7);
        else { var d = new Date(y, mo - 1 + k, 1); CALM = d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2); }
        drawCal();
      });
    });
    [].forEach.call(el.querySelectorAll("[data-day]"), function (b) {
      b.addEventListener("click", function () { calDlg(b.getAttribute("data-day")); });
      if (b.tagName === "DIV") b.addEventListener("keydown", function (ev) { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); calDlg(b.getAttribute("data-day")); } });
    });
  }

  function ixHtml(day) {
    var v = IDXD && IDXD[day];
    if (!v) return day >= ymd(bjNow()) ? '<div class="ixd"><p class="ixn">还没收盘，收盘后可看三大指数涨跌。</p></div>' : "";
    var f = function (x) { return x == null ? '<b class="num">—</b>' : '<b class="num ' + (x > 0 ? "ix-up" : x < 0 ? "ix-dn" : "") + '">' + (x > 0 ? "+" : "") + x.toFixed(2) + "%</b>"; };
    return '<div class="ixd"><div class="rk">当天收盘涨跌</div><div class="ixg">' +
      [["上证指数", v[0]], ["创业板指", v[1]], ["科创综指", v[2]]].map(function (a) { return "<div><span>" + a[0] + "</span>" + f(a[1]) + "</div>"; }).join("") + "</div></div>";
  }

  function calDlg(day) {
    var es = calByDay()[day], d = new Date(day + "T00:00:00");
    if (!es) {
      if (!(IDXD && IDXD[day])) return;
      $("calBody").innerHTML = '<div class="cd-h c-none"><span class="lb">无提示</span><h2>' + md(day) + " 周" + WEEK[d.getDay()] + "</h2></div>" + ixHtml(day);
      $("calDlg").showModal(); return;
    }
    var c = dayColor(es), rids = {};
    var h = ['<div class="cd-h c-' + c + '"><span class="lb">' + (c === "info" ? "信息提示" : LVL[c] || "有公告 · 无提示") + "</span><h2>" + md(day) + " 周" + WEEK[d.getDay()] + "</h2></div>", ixHtml(day)];
    es.forEach(function (e) {
      var why = whyOf(e, day);
      if (e.alerts.length) {
        e.alerts.forEach(function (a) { rids[a.rid] = 1; });
        h.push('<div class="al l-' + e.alerts[0].lvl + '">' + e.alerts.map(function (a) { return "<b>" + esc(a.scope) + "</b>"; }).join("") + "<span>原因：" + esc(why) + "</span></div>");
      }
      else if (e.color === "info") {
        rids[(RULES[ruleKey(e)] || {}).rk || e.src] = 1;
        h.push(e.src === "spring0" ? '<div class="al l-info"><b>春节 · 信息提示</b><span>' + esc(why) + "。研究显示二月、春节后偏强，不做当天涨跌提示。</span></div>"
          : e.src === "fomc0" ? '<div class="al l-info"><b>美联储议息日 · 信息提示</b><span>' + esc(why) + "。当天不做涨跌提示；结果公布后的第一个交易日见次日提示。</span></div>"
          : '<div class="al l-info"><b>股指期货交割日 · 信息提示</b><span>' + esc(why) + "。研究显示交割日当天偏弱但和普通周五差别不大，不做涨跌提示。</span></div>");
      }
      else h.push('<div class="al l-none"><b>不提示</b><span>' + esc(why) + "。公告时创业板处于" + esc(e.st_cy || "—") + "行情，研究显示这种行情下公告对次日没有明显影响。</span></div>");
      if (resTxt(e) && !(IDXD && IDXD[day])) h.push('<div class="act num">' + resTxt(e) + "</div>");
      if (!e.alerts.length && e.color !== "info") rids.rr = 1;
    });
    Object.keys(rids).forEach(function (k) {
      var r = CAL.research[k]; if (!r) return;
      h.push('<div class="rsch"><div class="rk">触发这条提示的研究</div><h3>' + esc(r.title) + '</h3><ol>' + r.concl.map(function (x) { return "<li>" + x + "</li>"; }).join("") + "</ol>" +
        '<div class="kp">' + r.stats.map(function (s) { return '<div><span>' + esc(s.k) + '</span><b class="num">' + esc(s.v) + "</b><small>" + esc(s.s) + "</small></div>"; }).join("") + "</div>" +
        '<p class="src">' + esc(r.src) + '</p><a class="go" href="' + r.url + '" target="_blank" rel="noopener">查看完整研究报告 ↗</a></div>');
    });
    $("calBody").innerHTML = h.join("");
    $("calDlg").showModal();
  }

  $("calDlg").addEventListener("click", function (ev) { if (ev.target === $("calDlg")) $("calDlg").close(); });
  $("ruleDlg").addEventListener("click", function (ev) { if (ev.target === $("ruleDlg")) $("ruleDlg").close(); });
  $("pickBtn").addEventListener("click", function () {
    if (!DATA) return;
    var all = DATA.strategies.map(function (s) { return s.id; }), picked = getPicked(all);
    $("pickList").innerHTML = DATA.strategies.map(function (s) {
      return '<label><input type="checkbox" value="' + s.id + '"' + (picked.indexOf(s.id) >= 0 ? " checked" : "") + ">" + esc(s.title) + "</label>";
    }).join("");
    $("picker").showModal();
  });
  $("picker").addEventListener("close", function () {
    setPicked([].slice.call($("pickList").querySelectorAll("input:checked")).map(function (i) { return i.value; }));
    location.hash = "#/"; route();
  });
  window.addEventListener("hashchange", function () { route(); window.scrollTo(0, 0); });
  load();
  setInterval(function () { if (!document.hidden) load(); }, 5 * 60 * 1000);
})();
