/**
 * 報價代理 — 讓靜態頁面能取得會跳動的報價。
 *
 * 存在的理由：twse.com.tw 與 Finnhub 都沒有送 Access-Control-Allow-Origin，
 * 瀏覽器直接抓會被 CORS 擋掉。這支在伺服器端抓（沒有 CORS 限制），再用
 * 我們自己的標頭送回瀏覽器。
 *
 * 路由：Vercel 依檔案路徑對應，這個檔就是 /api/quotes
 *   /api/quotes?tw=2330,0050      台股 → 證交所 MIS，免金鑰
 *   /api/quotes?tw=^TWII          加權指數 → 同一個 MIS，t00 channel
 *   /api/quotes?us=AAPL,SPY       其他市場 → 需要 FINNHUB_API_KEY
 *
 * 狀態碼一律是 200，一檔都沒拿到也是。有沒有拿到要看內容：
 *   tw / other          拿到的報價
 *   gaps.tw / .other    { missing: 這一輪沒拿到的代號,
 *                         absent:  來源有回應、但裡面沒有這一檔,
 *                         why:     沒拿到的原因，寫成可以直接放上狀態列的話 }
 * 2026-12-23 證交所塞車，這支每次都回 200 加一個空清單，頁面就一直寫「已更新」。
 *
 * 用 CommonJS 是因為專案沒有 package.json，.js 會被當成 CommonJS；
 * Node 18+ 有全域 fetch，所以不影響功能。
 */

const TWSE_MIS = "https://mis.twse.com.tw/stock/api/getStockInfo.jsp";
const UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)";

// 台股的瀏覽器輪詢是 5 秒——那正好是證交所對外發布行情快照的節奏，
// 更快也只會拿到同一筆。上游同樣 5 秒共用一次，所有訪客吃同一份。
const UPSTREAM_TTL_MS = 5_000;

// MIS 的大盤指數 channel：保留代號，不是股票代號。
// 對外仍用 ^ 開頭的 key，跟頁面上的 data-quote 與建置快照一致。
const TW_INDEX = {
  "^TWII": { channel: "tse_t00.tw", code: "t00" },
  "^TWOII": { channel: "otc_o00.tw", code: "o00" },
};
// 每檔要問上市（tse）與上櫃（otc）兩個 channel，因為事前不知道它在哪個市場。
//
// 證交所塞車時，一次問越多檔越回不來（2026-12-23 盤中從這裡量的：12 秒內回得來的，1–4 檔
// 約四分之三、10 檔不到一半、20 檔三成、40 檔兩成），所以頁面最上面那五格（兩個指數、
// 三檔權值股）自己一批，其餘平分成幾批，每批最多 60 檔——120 個 channel 量過會回，196 個
// 立刻回錯誤代碼 9999。頁面一百檔加滿二十檔自選，一輪也只有三次請求。
const TW_HEAD = 5;
const TW_BATCH = 60;
// 等久一點，大批的比較常回得來（40 檔等到 45 秒約一半），但最上面那五格要陪著一起等
const MIS_TIMEOUT_MS = 12_000;

// 供應商每檔報價都要一次呼叫，而 Finnhub 免費層是 60 次/分。頁面上有
// 四十幾個非台股代號，逐檔快取讓所有訪客共用同一次上游呼叫。
const QUOTE_TTL_MS = 45_000;
const FINNHUB_TIMEOUT_MS = 10_000;
const US_LIVE_MS = 15 * 60_000;      // 最後成交在這段時間內才算開盤中

const twCache = new Map();
const quoteCache = new Map();

function setCors(res) {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, OPTIONS");
  res.setHeader("Cache-Control", "public, max-age=5");
  res.setHeader("Content-Type", "application/json; charset=utf-8");
}

/** 台股數字：帶千分位逗號，停牌或無成交時是 '-'。 */
function twNum(value) {
  if (value === null || value === undefined) return null;
  const text = String(value).replace(/,/g, "").replace(/\+/g, "").trim();
  if (["", "-", "--", "X"].includes(text)) return null;
  const n = Number(text);
  return Number.isFinite(n) ? n : null;
}

/** 依報價日期而非時鐘判斷，才能正確處理週末與國定假日。 */
function marketStatus(quotedMs) {
  if (!quotedMs) return "未知";
  const fmt = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Taipei",
    year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", hour12: false,
  });
  const at = Object.fromEntries(
    fmt.formatToParts(new Date(quotedMs)).map((p) => [p.type, p.value]));
  const now = Object.fromEntries(
    fmt.formatToParts(new Date()).map((p) => [p.type, p.value]));

  const quoteDay = `${at.year}-${at.month}-${at.day}`;
  const today = `${now.year}-${now.month}-${now.day}`;
  if (quoteDay < today) return `已收盤（${quoteDay} 最後交易日資料）`;

  const quoteMinutes = Number(at.hour) * 60 + Number(at.minute);
  const nowMinutes = Number(now.hour) * 60 + Number(now.minute);
  if (quoteMinutes >= 13 * 60 + 30) return "已收盤（本日收盤價）";
  if (nowMinutes < 9 * 60) return "盤前";
  return "盤中";
}

function shapeTaiwan(row) {
  let price = twNum(row.z);
  if (price === null) {
    price = twNum((row.b || "").split("_")[0]) ?? twNum((row.a || "").split("_")[0]);
  }
  const prev = twNum(row.y);
  // 盤前連掛單都還沒有，這時該顯示昨收而不是空白——市場狀態欄位已標明
  if (price === null) price = prev;

  const change = price !== null && prev ? Number((price - prev).toFixed(4)) : null;
  const pct = change !== null && prev ? Number(((change / prev) * 100).toFixed(4)) : null;
  const quotedMs = row.tlong ? Number(row.tlong) : null;
  const status = marketStatus(quotedMs);

  return {
    symbol: row.c, name: row.n,
    price, change, change_percent: pct,
    open: twNum(row.o), high: twNum(row.h), low: twNum(row.l),
    previous_close: prev, volume: twNum(row.v),
    limit_up: twNum(row.u), limit_down: twNum(row.w),
    trade_time: row.t,
    quoted_at: quotedMs ? new Date(quotedMs).toISOString() : null,
    market_status: status,
    is_intraday: status === "盤中",
    source: "mis.twse.com.tw",
  };
}

/** 把抓取失敗寫成讀者看得懂的話——這句會直接出現在頁面的狀態列上。 */
function plainReason(error, limitMs) {
  if (error?.name === "TimeoutError" || error?.name === "AbortError") {
    return `在 ${limitMs / 1000} 秒內沒有回應`;
  }
  if (error?.cause) return "連線失敗";      // fetch 的網路錯誤（被拒、斷線、DNS）都帶 cause
  return error?.message || String(error);
}

/** 一批代號問一次。整批不能用就丟例外。 */
async function misFetch(symbols) {
  const channels = symbols.flatMap((s) =>
    TW_INDEX[s] ? [TW_INDEX[s].channel] : [`tse_${s}.tw`, `otc_${s}.tw`]);
  const url = `${TWSE_MIS}?ex_ch=${encodeURIComponent(channels.join("|"))}&json=1&delay=0`;

  const response = await fetch(url, {
    headers: { "User-Agent": UA, Referer: "https://mis.twse.com.tw/stock/index.jsp" },
    signal: AbortSignal.timeout(MIS_TIMEOUT_MS),
  });
  if (!response.ok) throw new Error(`回了 HTTP ${response.status}`);
  const text = await response.text();
  // 塞車時的另一種樣子：HTTP 200、一秒內就回，內容整個是空白
  if (!text.trim()) throw new Error("回了空白的內容");
  let payload;
  try { payload = JSON.parse(text); } catch { throw new Error("回了看不懂的內容"); }
  // 證交所限流時回的是 HTTP 200 加非 0000 的 rtcode，只看狀態碼會誤判成功
  if (payload?.rtcode !== "0000") throw new Error(`回了錯誤代碼 ${payload?.rtcode}`);
  const rows = (payload.msgArray || []).filter((r) => r.c);
  if (!rows.length) throw new Error("回了空的清單");
  return rows;
}

/** 台股：分批問，每一批各自成敗——一批逾時不能把其他批已經拿到的也丟掉。 */
async function fetchTaiwan(symbols) {
  const value = { data: [], missing: [], absent: [], why: null };
  if (!symbols.length) return value;
  const key = symbols.join(",");
  const hit = twCache.get(key);
  if (hit && Date.now() - hit.at < UPSTREAM_TTL_MS) return hit.value;

  const batches = [symbols.slice(0, TW_HEAD)], rest = symbols.slice(TW_HEAD);
  const size = Math.ceil(rest.length / Math.ceil(rest.length / TW_BATCH));
  for (let i = 0; i < rest.length; i += size) batches.push(rest.slice(i, i + size));
  const settled = await Promise.allSettled(batches.map(misFetch));

  const reasons = new Set();
  settled.forEach((outcome, i) => {
    if (outcome.status === "rejected") {
      value.missing.push(...batches[i]);
      reasons.add(plainReason(outcome.reason, MIS_TIMEOUT_MS));
      return;
    }
    const found = new Map(outcome.value.map((row) => [row.c, row]));
    for (const symbol of batches[i]) {
      const row = found.get(TW_INDEX[symbol]?.code ?? symbol);
      if (row) value.data.push({ ...shapeTaiwan(row), symbol });   // t00 → ^TWII
      else value.absent.push(symbol);
    }
  });
  if (reasons.size) value.why = "證交所" + [...reasons].join("，另一部分");

  // 沒拿到也記住這幾秒：塞車時每一次重問都是在幫它更塞
  twCache.set(key, { at: Date.now(), value });
  return value;
}

/* ------------------------------------------------------------- 其他市場 -- */

async function quoteFinnhub(symbol, token) {
  const url = `https://finnhub.io/api/v1/quote?symbol=${encodeURIComponent(symbol)}&token=${token}`;
  const response = await fetch(url, { signal: AbortSignal.timeout(FINNHUB_TIMEOUT_MS) });
  if (!response.ok) throw new Error(`回了 HTTP ${response.status}`);
  const q = await response.json();
  // Finnhub 對不存在的代號回 200、價格 0：這是「沒有這一檔」，不是「這次沒拿到」
  if (q.c === undefined || q.c === 0) {
    throw Object.assign(new Error("沒有這一檔"), { absent: true });
  }
  const quotedMs = q.t ? q.t * 1000 : null;
  return {
    symbol, price: q.c,
    change: q.d ?? null, change_percent: q.dp ?? null,
    open: q.o ?? null, high: q.h ?? null, low: q.l ?? null,
    previous_close: q.pc ?? null,
    quoted_at: quotedMs ? new Date(quotedMs).toISOString() : null,
    // 供應商不說開盤沒有，看最後成交時間：開盤中這些大型股與 ETF 每幾秒就有成交
    market_status: "",
    is_intraday: quotedMs !== null && Date.now() - quotedMs < US_LIVE_MS,
    source: "finnhub.io",
  };
}

async function cachedQuote(symbol, token) {
  const key = `finnhub:${symbol}`;
  const hit = quoteCache.get(key);
  if (hit && Date.now() - hit.at < QUOTE_TTL_MS) {
    if (hit.error) throw hit.error;
    return hit.value;
  }
  try {
    const value = await quoteFinnhub(symbol, token);
    quoteCache.set(key, { at: Date.now(), value });
    return value;
  } catch (error) {
    // 失敗也快取，否則每次刷新都重打一輪注定失敗的請求
    quoteCache.set(key, { at: Date.now(), error });
    throw error;
  }
}

async function fetchOther(symbols) {
  const token = process.env.FINNHUB_API_KEY || process.env.MARKETDATA_API_KEY;
  const value = { supported: !!token, provider: token ? "finnhub" : null,
                  data: [], missing: [], absent: [], why: null };
  if (!symbols.length) return value;
  if (!token) {
    value.missing = symbols;
    value.why = "代理未設定 Finnhub 金鑰";
    return value;
  }

  // Finnhub 免費層不含指數，^ 開頭的一定失敗，別浪費額度去打
  const servable = symbols.filter((s) => !s.startsWith("^"));
  value.absent = symbols.filter((s) => s.startsWith("^"));

  const settled = await Promise.allSettled(
    servable.map((symbol) => cachedQuote(symbol, token)));
  const reasons = new Set();
  settled.forEach((outcome, i) => {
    if (outcome.status === "fulfilled") value.data.push(outcome.value);
    else if (outcome.reason?.absent) value.absent.push(servable[i]);
    else {
      value.missing.push(servable[i]);
      reasons.add(plainReason(outcome.reason, FINNHUB_TIMEOUT_MS));
    }
  });
  if (reasons.size) value.why = "Finnhub " + [...reasons].join("，另一部分");
  return value;
}

// 上限 200：熱力圖讓台股頁的代號到了一百出頭，60 會把後半截掉
const splitParam = (raw) =>
  String(raw || "").split(",").map((s) => s.trim()).filter(Boolean).slice(0, 200);

module.exports = async (req, res) => {
  setCors(res);
  if (req.method === "OPTIONS") return res.status(204).end();

  // 順序照頁面排的：最上面的先問
  const tw = [...new Set(splitParam(req.query.tw).map((s) => s.toUpperCase().split(".")[0]))]
    .filter((s) => TW_INDEX[s] || /^\d{4,6}[A-Z]?$/.test(s));
  const us = [...new Set(splitParam(req.query.us))];

  const [twResult, usResult] = await Promise.all([fetchTaiwan(tw), fetchOther(us)]);
  const gap = ({ missing, absent, why }) => ({ missing, absent, why });

  return res.status(200).json({
    fetched_at: new Date().toISOString(),     // 拿到的時間，不是收到請求的時間：塞車時差十幾秒
    tw: twResult.data,
    other: usResult.data,
    other_supported: usResult.supported,
    provider: usResult.provider,
    gaps: { tw: gap(twResult), other: gap(usResult) },
  });
};
