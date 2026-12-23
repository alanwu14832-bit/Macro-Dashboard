/* ============================================================================
 * quotes.js — 讓報價頁在部署環境下自己更新。
 *
 * 頁面上每個報價欄位都帶 data-quote="代號" 與 data-field="price|change|..."，
 * 這支腳本向 /api/quotes（serverless function 代理）拿新報價後就地換掉數字。
 *
 * 狀態列只講這一輪真的發生的事，三種結果的寫法都不一樣：
 *   全部拿到  已更新 10:13:42　·　台股每 5 秒
 *   一部分    只拿到 53／100 檔……沒拿到的那幾格畫虛線，寫明停在幾點
 *   完全沒有  沒拿到新報價……寫明現在顯示的是哪個時間的數字
 * 代理回 HTTP 200 不等於拿到報價：2026-12-23 證交所塞車，代理每次都回 200 加空清單，
 * 頁面照樣寫「已更新」，讀者看到的其實是建置快照。
 *
 * 「沒有變化」（收盤、假日）跟「沒有拿到」也是兩回事：都會放慢，但要說清楚是哪一種。
 *
 * 燈號只有一個意思：畫面上的數字現在是活的。頁面送出來時就是灰的（沒有 JS 也不會說謊），
 * 拿到盤中的報價才亮；收盤、放慢、沒拿到都是灰的；只拿到一部分是空心的。
 *
 * 沒有 /api/quotes 時（本機用 python http.server 預覽、或部署到不支援
 * functions 的主機）停止輪詢，頁面維持建置時烤進去的快照並註明。
 * ========================================================================== */
(() => {
  "use strict";

  const root = document.querySelector("[data-quotes-live]");
  if (!root) return;
  const status = document.getElementById("quote-status");

  // 兩種節奏。台股 5 秒——證交所 MIS 每 5 秒對外發布一次行情快照，
  // 這是它公開資料的即時上限，再快也只會拿到同一筆。
  // 美股與新興市場 45 秒——頁面上有四十幾個非台股代號，而 Finnhub
  // 免費層是每分鐘 60 次呼叫，45 秒是單一訪客不超額的最短間隔。
  //
  // idleMax：連兩輪完全沒有任何欄位變化（收盤、週末、假日）就把間隔加倍，
  // 一路放慢到這裡；一偵測到變化立刻回到基本節奏。台股一天只有 4.5 小時盤中，
  // 這一招把其餘 19.5 小時的呼叫量砍掉九成以上，而且不用維護交易日曆。
  // retryMax：沒拿到、或盤中卻停住不動時的上限。低得多——來源恢復了要很快接上。
  // fresh：最新一筆報價超過這麼久，就算來源說還在盤中，數字也不是活的
  // （平常台股落後 5–15 秒；2026-12-23 塞車時證交所給的報價落後到三四分鐘）。
  const GROUPS = {
    tw: { param: "tw", name: "台股", base: 5_000, idleMax: 90_000, retryMax: 30_000, fresh: 60_000 },
    other: { param: "us", name: "美股", base: 45_000, idleMax: 300_000, retryMax: 300_000, fresh: 180_000 },
  };
  // 代理自己 12 秒就會放棄。再等下去只可能是這一段連線斷了（手機換網路時請求會懸著），
  // 不設上限的話燈會一直亮著等
  const ASK_MS = 20_000;

  const pace = {};
  for (const kind of Object.keys(GROUPS)) {
    pace[kind] = { wait: GROUPS[kind].base, idle: 0, misses: 0,
                   timer: null, busy: false, again: false, round: null };
  }

  // 自選清單的列是動態生成的，所以 cells 與代號清單要能重收集
  let cells = [];
  const symbols = { tw: [], other: [] };
  const groupOf = (cell) => (cell.dataset.market === "tw" ? "tw" : "other");
  const kinds = () => Object.keys(GROUPS).filter((kind) => symbols[kind].length);
  function recollect() {
    cells = [...document.querySelectorAll("[data-quote]")];
    const of = (kind) => [...new Set(cells.filter((c) => groupOf(c) === kind)
                                          .map((c) => c.dataset.quote))];
    symbols.tw = of("tw");
    // ^ 開頭的原始指數不在供應商的免費層，問了一定沒有；頁面上的說明寫明它們維持快照
    symbols.other = of("other").filter((s) => !s.startsWith("^"));
  }
  recollect();
  if (!cells.length && !document.querySelector("[data-watchlist]")) return;

  // 畫面上每一檔的數字是幾點的報價：先是建置時寫進頁面的，拿到新的就換掉。
  // 用報價自己的時間，不用建置時間——建置那一輪也可能沒抓到、拿更早的補上
  // （2026-12-23 10:42 那次建置，100 檔裡有 80 檔其實是 09:19–09:40 的報價）。
  const quotedAt = new Map(Object.entries(
    JSON.parse(document.getElementById("quote-times")?.textContent || "{}"))
    .map(([symbol, when]) => [symbol, Date.parse(when)]));
  const builtAt = Date.parse(root.dataset.built);
  const updated = new Set();                 // 開頁之後由代理更新過的
  const listed = new Set(cells.map((c) => c.dataset.quote));   // 頁面自己列的，一定存在

  let strikes = 0;
  let answered = false;                      // 代理有沒有好好回過話
  let disabled = false;

  // 時間一律寫台北的（+8，沒有日光節約）：更新時間、報價時間、建置時間會出現在同一句裡
  const taipei = (ms) => new Date(ms + 8 * 3_600_000).toISOString();
  const clock = (ms) => taipei(ms).slice(11, 19);

  /** 一組時間 → 「09:19–10:38」；不是今天的，前面加上日期。 */
  function span(times) {
    const sorted = times.filter(Number.isFinite).sort((a, b) => a - b);
    if (!sorted.length) return "時間不明";
    const write = (ms, today) => {
      const [day, time] = taipei(ms).split("T");
      return (day === today ? "" : `${day.slice(5).replace("-", "/")} `) + time.slice(0, 5);
    };
    const first = sorted[0], last = sorted[sorted.length - 1];
    const from = write(first, taipei(Date.now()).slice(0, 10));
    const to = write(last, taipei(first).slice(0, 10));
    return from.endsWith(to) ? from : `${from}–${to}`;
  }

  const fmt = (value, digits) =>
    value === null || value === undefined || Number.isNaN(value)
      ? "—"
      : value.toLocaleString("en-US", { minimumFractionDigits: digits,
                                        maximumFractionDigits: digits });

  const signed = (value, digits, suffix = "") =>
    value === null || value === undefined ? "—"
      : (value > 0 ? "+" : "") + fmt(value, digits) + suffix;

  function setText(node, text) {
    if (node.textContent === text) return false;
    node.textContent = text;
    node.classList.remove("q-flash");
    void node.offsetWidth;            // 重新觸發動畫
    node.classList.add("q-flash");
    return true;
  }

  // 熱力圖磁磚底色。跟 Python 端 heat_style() 同一套公式：
  // ±3% 封頂，之內線性調透明度，綠漲紅跌。改一邊就要一起改另一邊。
  function heatColor(pct) {
    if (pct === null || pct === undefined) return "rgba(137,135,129,0.10)";
    const clamped = Math.max(-3, Math.min(3, pct));
    const alpha = 0.06 + (Math.abs(clamped) / 3) * 0.42;
    const rgb = clamped > 0 ? "12,132,58"
              : clamped < 0 ? "199,55,55" : "137,135,129";
    return `rgba(${rgb},${alpha.toFixed(3)})`;
  }

  function apply(quotes) {
    const bySymbol = new Map(quotes.map(q => [String(q.symbol), q]));
    let changed = 0;

    // 先算後比再寫：108 個磁磚每 5 秒無條件寫 inline style 會強迫整片重算樣式，
    // 即使顏色根本沒變。底色本身就是 300ms 的 crossfade，不再疊閃光——
    // 熱力圖要看的是整片的形狀，逐格閃爍會把形狀打散成噪音。
    for (const tile of document.querySelectorAll("[data-heat]")) {
      const quote = bySymbol.get(tile.dataset.heat);
      if (!quote || quote.change_percent === undefined) continue;
      const next = heatColor(quote.change_percent);
      if (tile.style.background !== next) tile.style.background = next;
    }

    // 自選清單的名稱欄：MIS 的報價自帶名稱，第一輪回來就補上
    for (const nameCell of document.querySelectorAll("[data-wl-name]")) {
      const quote = bySymbol.get(nameCell.dataset.wlName);
      if (quote?.name && nameCell.textContent !== quote.name) {
        nameCell.textContent = quote.name;
      }
    }

    for (const cell of cells) {
      const quote = bySymbol.get(cell.dataset.quote);
      if (!quote) continue;
      const field = cell.dataset.field;
      const digits = Number(cell.dataset.digits || 2);
      const value = quote[field];
      if (value === null || value === undefined) continue;

      let text;
      if (field === "change_percent") text = signed(value, 2, "%");
      else if (field === "change") text = signed(value, digits);
      else text = fmt(value, digits);

      if (setText(cell, text)) changed++;

      // 漲跌欄位的顏色跟著新數字走
      if (field === "change" || field === "change_percent") {
        cell.classList.toggle("pos", value > 0);
        cell.classList.toggle("neg", value < 0);
        cell.classList.toggle("muted", value === 0);
      }
    }

    // 市場狀態以台股那筆為準（其他市場的供應商不一定給）
    const withStatus = quotes.find(q => q.market_status);
    for (const node of document.querySelectorAll("[data-market-status]")) {
      if (withStatus && node.dataset.marketStatus === "tw") {
        node.textContent = withStatus.market_status;
      }
    }
    return changed;
  }

  /* --------------------------------------------------- 狀態列與燈號 ---- */

  const seconds = (ms) => `${ms / 1000} 秒`;

  /** 這幾檔現在畫面上的數字是什麼時候的。 */
  function showing(list) {
    const known = list.filter((s) => quotedAt.has(s));     // 剛加進自選、還沒拿到過的不算
    const when = span(known.map((s) => quotedAt.get(s)));
    const old = known.filter((s) => !updated.has(s)).length;
    const built = `${span([builtAt])} 的建置快照`;
    if (old === known.length) return `現在顯示的是 ${built}，報價時間 ${when}`;
    if (!old) return `現在顯示的是稍早拿到的報價（${when}）`;
    return `現在顯示的報價停在 ${when}，其中 ${old} 檔是 ${built}`;
  }

  /** 一組報價的狀態：[要讀者先看到的那句, 其餘]。正常時沒有前面那句。 */
  function line(kind) {
    const { name, base } = GROUPS[kind], { round, wait } = pace[kind];
    if (!round) return null;                 // 還沒問完第一輪：維持頁面送出來的那句
    const { at, got, missing, absent, why, newest, live, session } = round;
    const retry = `${seconds(wait)}後再試`, last = `最後報價 ${span([newest])}`;

    if (!got) {
      return ["沒拿到新報價", `：${why}（${clock(at)} 試過，${retry}）。${showing(symbols[kind])}。`];
    }
    if (missing.length) {
      const known = missing.filter((s) => quotedAt.has(s));
      const rest = known.length
        ? `畫虛線的 ${missing.length} 檔停在 ${span(known.map((s) => quotedAt.get(s)))}`
        : `另外 ${missing.length} 檔還沒有報價`;
      return [`只拿到 ${got}／${got + missing.length} 檔`,
              `（${clock(at)}${live ? "" : `，${last}`}）：${why}。${rest}，${retry}。`];
    }

    // 全部拿到。燈沒亮的時候一定要說為什麼
    const note = wait > base ? (session ? `${last}，沒有變化，自動放慢` : "盤外沒有變化，自動放慢")
               : live ? "" : last;
    const via = kind === "other" && round.provider ? `　·　美股經 ${round.provider}` : "";
    const none = absent.length ? `　·　沒有 ${absent.join("、")} 這個代號的報價` : "";
    return ["", `已更新 ${clock(at)}${via}　·　${name}每 ${seconds(wait)}`
                + (note ? `（${note}）` : "") + none];
  }

  function report(parts) {
    if (!status) return;
    status.textContent = "";
    parts.forEach(([lead, text], i) => {
      if (i) status.append("　·　");
      if (lead) {
        const strong = document.createElement("strong");
        strong.textContent = lead;
        status.append(strong);
      }
      status.append(text);
    });
  }

  /** 燈：亮＝數字是活的；空心＝有一部分是活的；灰＝不是（沒拿到、收盤、放慢、還沒問）。 */
  function lamp(state) {
    root.classList.toggle("is-static", state === "off");
    root.classList.toggle("is-partial", state === "part");
  }

  function show() {
    const lines = kinds().map(line).filter(Boolean);
    if (lines.length) report(lines);
    const lit = kinds().filter((kind) => pace[kind].round?.live
                                         && pace[kind].wait <= GROUPS[kind].base);
    lamp(!lit.length ? "off"
         : lit.some((kind) => pace[kind].round.missing.length) ? "part" : "on");
  }

  /** 沒拿到的那幾格旁邊就是剛更新的數字，不標出來會被當成同一個時間的。 */
  function markOld(kind, missing) {
    const old = new Set(missing);
    for (const cell of cells) {
      if (groupOf(cell) === kind) cell.classList.toggle("q-old", old.has(cell.dataset.quote));
    }
    if (kind !== "tw") return;
    for (const tile of document.querySelectorAll("[data-heat]")) {
      tile.classList.toggle("q-old", old.has(tile.dataset.heat));
    }
  }

  /* --------------------------------------------------------- 輪詢 ------ */

  function stopTimers() {
    for (const p of Object.values(pace)) clearTimeout(p.timer);
  }

  function schedule(kind, delay = pace[kind].wait) {
    clearTimeout(pace[kind].timer);
    if (disabled || document.hidden) return;          // 分頁在背景時不必一直打 API
    pace[kind].timer = setTimeout(() => refresh(kind), delay);
  }

  /** 問一次代理。拿不到就回 { why }；noProxy 表示這個環境根本沒有代理。 */
  async function ask(kind, list) {
    const query = new URLSearchParams({ [GROUPS[kind].param]: list.join(",") });
    let response;
    try {
      response = await fetch("/api/quotes?" + query,
                             { cache: "no-store", signal: AbortSignal.timeout?.(ASK_MS) });
    } catch {
      return { why: navigator.onLine === false ? "這台裝置沒有網路" : "連不上本站的報價代理" };
    }
    if (response.ok) {
      try { return await response.json(); } catch { return { noProxy: true }; }
    }
    return response.status === 404 ? { noProxy: true }
         : { why: `本站的報價代理回了 HTTP ${response.status}` };
  }

  async function refresh(kind) {
    const p = pace[kind], list = symbols[kind];
    // 上一輪還沒回來就不再送。塞車時一輪要十幾秒，照 5 秒的節拍硬送會變成兩條輪詢
    // 同時跑，只是在幫證交所更塞。
    if (disabled || p.busy || !list.length) return;
    p.busy = true;
    clearTimeout(p.timer);
    const payload = await ask(kind, list);
    p.busy = false;

    if (payload.noProxy && !answered) {
      // 沒有 functions 的環境（本機預覽、其他靜態主機）第一次就會這樣。
      // 隔 2 秒再確認一次不是暫時的，再停用。
      if (++strikes < 2) return schedule(kind, 2000);
      disabled = true;
      stopTimers();
      lamp("off");
      report([["", `此環境沒有報價代理。${showing(list)}。`]]);
      status?.classList.add("muted");
      return;
    }
    if (!payload.noProxy && !payload.why) answered = true;

    settle(kind, list, payload);
    show();
    if (p.again) { p.again = false; refresh(kind); } else schedule(kind);
  }

  /** 把一輪的結果記下來：拿到幾檔、缺哪些、為什麼、下一輪隔多久。 */
  function settle(kind, list, payload) {
    const p = pace[kind], { base, idleMax, retryMax, fresh } = GROUPS[kind];
    const quotes = payload[kind] || [], gap = payload.gaps?.[kind] || {};
    const have = new Set(quotes.map((q) => String(q.symbol)));
    // 來源說「沒有這一檔」只有對自選清單才可信（打錯或已下市）。頁面自己列的、
    // 先前拿到過的都一定存在，這一輪少了就是沒拿到。
    const absent = (gap.absent || []).filter((s) => !listed.has(s) && !updated.has(s));
    const missing = list.filter((s) => !have.has(s) && !absent.includes(s));
    const changed = apply(quotes);

    let newest = null;
    for (const q of quotes) {
      const when = Date.parse(q.quoted_at);
      if (when) quotedAt.set(String(q.symbol), when);
      updated.add(String(q.symbol));
      if (when > (newest?.when ?? 0)) newest = { when, session: q.is_intraday };
    }
    const at = Date.parse(payload.fetched_at) || Date.now();
    p.round = {
      at, got: have.size, missing, absent, provider: payload.provider,
      why: payload.why || gap.why || (have.size ? "來源這次沒有給其餘的" : "代理沒有回任何報價"),
      newest: newest?.when, session: !!newest?.session,
      live: !!newest?.session && at - newest.when < fresh,
    };

    if (!have.size) {                        // 沒有拿到：退避，但這不是「沒有變化」
      p.idle = 0;
      p.wait = Math.min(base * 2 ** ++p.misses, retryMax);
      return;
    }
    markOld(kind, missing);
    if (p.misses || changed || (missing.length && p.round.session)) {
      p.misses = p.idle = 0;                 // 剛恢復、有變化、盤中還缺幾檔 → 基本節奏
      p.wait = base;
    } else if (++p.idle >= 2) {
      p.wait = Math.min(p.wait * 2, p.round.session ? retryMax : idleMax);
    }
  }

  /* ------------------------------------------------------- 自選清單 ------
   * 清單存 localStorage（wl-tw / wl-us），列動態生成、儲存格帶
   * data-quote 屬性，跟其他表格共用同一套輪詢與更新。
   * 沒有帳號系統是刻意的：不上傳、不跨裝置，網站維持純靜態。
   * ---------------------------------------------------------------------- */
  const WL_RULES = {
    tw: { max: 20, pattern: /^\d{4,6}[A-Z]?$/,
          bad: "台股代號是 4–6 位數字（可帶一個字母），例如 2330、00878" },
    us: { max: 20, pattern: /^[A-Z][A-Z0-9.\-]{0,9}$/,
          bad: "美股代號是字母開頭，例如 AAPL、BRK.B；^ 開頭的指數不支援" },
  };

  function kick(kind) {
    const p = pace[kind];
    p.wait = GROUPS[kind].base;
    p.idle = 0;
    if (p.busy) p.again = true;              // 這一輪回來之後立刻再問一次
    else refresh(kind);
  }

  function wlRow(market, symbol) {
    const dq = (field) =>
      `data-quote="${symbol}" data-field="${field}" ` +
      `data-market="${market}" data-digits="2"`;
    const name = market === "tw"
      ? `<td class="wl-name" data-wl-name="${symbol}">…</td>` : "";
    return `<tr><td>${symbol}</td>${name}` +
      `<td class="num" ${dq("price")}>—</td>` +
      `<td class="num" ${dq("change")}>—</td>` +
      `<td class="num" ${dq("change_percent")}>—</td>` +
      `<td class="num" ${dq("previous_close")}>—</td>` +
      `<td><button type="button" class="wl-remove" ` +
      `data-wl-remove="${symbol}" aria-label="移除 ${symbol}">✕</button></td></tr>`;
  }

  for (const box of document.querySelectorAll("[data-watchlist]")) {
    const market = box.dataset.watchlist;            // "tw" | "us"
    const kind = market === "tw" ? "tw" : "other";
    const rules = WL_RULES[market];
    const storageKey = "wl-" + market;
    const tbody = box.querySelector("tbody");
    const emptyNote = box.querySelector(".wl-empty");
    const message = box.querySelector(".wl-msg");
    const input = box.querySelector(".wl-input");

    const load = () => {
      try { return JSON.parse(localStorage.getItem(storageKey)) || []; }
      catch { return []; }
    };
    const save = (list) => {
      try { localStorage.setItem(storageKey, JSON.stringify(list)); } catch {}
      pushCloud();                       // 有登入才會真的送出，見下
    };

    // 雲端同步（account.js 登入後提供 window.__wlCloud）。
    // localStorage 永遠是操作的即時來源，雲端是它的備份與同步管道，
    // 所以沒網路、沒登入、Supabase 掛了，清單功能都照常。
    function pushCloud() {
      const cloud = window.__wlCloud;
      if (!cloud) return;
      const tw = JSON.parse(localStorage.getItem("wl-tw") || "[]");
      const us = JSON.parse(localStorage.getItem("wl-us") || "[]");
      cloud.set(tw, us).catch(() => {});  // 失敗就等下一次變動再送
    }

    document.addEventListener("wl-cloud-ready", async () => {
      const cloud = window.__wlCloud;
      if (!cloud) return;
      try {
        const remote = await cloud.get();
        // 第一次登入：本機與雲端聯集（誰都不丟），之後以合併結果為準
        const merged = [...new Set([...(remote[market] || []), ...load()])]
          .slice(0, rules.max);
        try { localStorage.setItem(storageKey, JSON.stringify(merged)); } catch {}
        renderList();
        recollect();
        kick(kind);
        pushCloud();
      } catch { /* 拉不到就維持本機清單 */ }
    });

    function renderList() {
      const list = load();
      emptyNote.hidden = list.length > 0;
      tbody.innerHTML = list.map((s) => wlRow(market, s)).join("");
      for (const btn of tbody.querySelectorAll("[data-wl-remove]")) {
        btn.addEventListener("click", () => {
          save(load().filter((s) => s !== btn.dataset.wlRemove));
          renderList();
          recollect();
        });
      }
    }

    box.querySelector("[data-wl-form]").addEventListener("submit", (event) => {
      event.preventDefault();
      const symbol = input.value.trim().toUpperCase().split(".TW")[0];
      message.textContent = "";
      if (!symbol) return;
      if (!rules.pattern.test(symbol)) { message.textContent = rules.bad; return; }
      const list = load();
      if (list.includes(symbol)) { message.textContent = "已在清單裡"; return; }
      if (list.length >= rules.max) {
        message.textContent = `最多 ${rules.max} 檔`; return;
      }
      save([...list, symbol]);
      input.value = "";
      renderList();
      recollect();
      kick(kind);                       // 立刻抓一輪，不等下一個節拍
    });

    renderList();
  }
  recollect();

  for (const kind of kinds()) refresh(kind);

  // 分頁在背景時不輪詢；回到前景先熄燈再問——離開多久沒人知道，那段時間的數字不是活的
  document.addEventListener("visibilitychange", () => {
    document.documentElement.classList.toggle("page-hidden", document.hidden);
    if (document.hidden) { stopTimers(); return; }
    if (disabled) return;
    lamp("off");
    for (const kind of kinds()) refresh(kind);
  });
})();
