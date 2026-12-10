/**
 * 晨報的補寫按鈕 — 今天沒有出刊時，讓站主在 /morning/ 按一下就啟動寫稿。
 *
 * 為什麼需要這一層：網站是靜態的，寫稿只在 GitHub Actions 裡跑（morning.yml）。
 * GitHub 的排程常被延後八九個小時甚至整次丟掉，站主不想每次都去 Actions 頁面手動觸發。
 * 這支 function 拿一把只有 Actions 權限的權杖，替他按那個「Run workflow」。
 *
 * 網站是公開的，而每寫一期都花 API 的錢，所以有三道門：
 *   1. 今天已經有一期（data/morning/日期.json）→ 不接受。
 *   2. 今天寫過一次沒成（data/morning/failed-日期.json）或正有一輪在跑 → 不接受。
 *      也就是一天最多花一次錢；workflow 那邊用 once=true 再守一次（兩次點擊同時進來時）。
 *   3. 通行碼（環境變數 MORNING_TRIGGER_CODE）對了才觸發。
 *
 * 路由：
 *   GET  /api/morning          → { configured, today, state }，給頁面決定要不要顯示按鈕
 *   POST /api/morning {code}   → 202 已送出／401 通行碼不對／409 今天不能再寫／503 沒設定
 *   state：idle（可以寫）｜early（台北 6 點前）｜published｜failed｜running
 *
 * 需要的環境變數（Vercel Project Settings）：
 *   GITHUB_DISPATCH_TOKEN   fine-grained 權杖，只給這個 repo 的 Actions 讀寫。
 *   MORNING_TRIGGER_CODE    站主自己訂的通行碼，至少 8 個字。
 * 任何一個沒設就回 configured:false，頁面不顯示按鈕。
 *
 * 用 CommonJS 是因為專案沒有 package.json，.js 會被當成 CommonJS。
 */

const crypto = require("crypto");

const REPO = "alanwu14832-bit/Macro-Dashboard";
const WORKFLOW = "morning.yml";
const API = `https://api.github.com/repos/${REPO}`;
const TOKEN = process.env.GITHUB_DISPATCH_TOKEN || "";
const CODE = process.env.MORNING_TRIGGER_CODE || "";
const EARLIEST_HOUR = 6;            // 台北 6 點前美股才剛收盤，資料還沒進來
const GUARD_MS = 20 * 60 * 1000;    // 同一個執行個體內，送出後這段時間不再送（剛送出的那一輪還沒出現在清單裡）

let lastDispatch = 0;

function taipei() {
  const shifted = new Date(Date.now() + 8 * 3600 * 1000);
  return { today: shifted.toISOString().slice(0, 10), hour: shifted.getUTCHours() };
}

async function github(path, init = {}) {
  return fetch(API + path, {
    ...init,
    headers: {
      Authorization: `Bearer ${TOKEN}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "at-the-margin-morning-button",
      ...(init.headers || {}),
    },
  });
}

async function exists(file) {
  const r = await github(`/contents/data/morning/${file}?ref=main`, { method: "HEAD" });
  if (r.status === 200) return true;
  if (r.status === 404) return false;
  throw new Error(`GitHub contents ${r.status}`);
}

async function running(today) {
  const since = encodeURIComponent(`>=${today}T00:00:00+08:00`);
  const r = await github(`/actions/workflows/${WORKFLOW}/runs?per_page=30&created=${since}`);
  if (!r.ok) throw new Error(`GitHub runs ${r.status}`);
  const runs = (await r.json()).workflow_runs || [];
  return runs.some((run) => run.status !== "completed");
}

async function currentState() {
  const { today, hour } = taipei();
  const [published, failed, busy] = await Promise.all(
    [exists(`${today}.json`), exists(`failed-${today}.json`), running(today)]);
  let state = "idle";
  if (published) state = "published";
  else if (failed) state = "failed";
  else if (busy || Date.now() - lastDispatch < GUARD_MS) state = "running";
  else if (hour < EARLIEST_HOUR) state = "early";
  return { today, state };
}

function sameCode(given) {
  const a = crypto.createHash("sha256").update(String(given)).digest();
  const b = crypto.createHash("sha256").update(CODE).digest();
  return crypto.timingSafeEqual(a, b);
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

module.exports = async (req, res) => {
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.setHeader("Cache-Control", "no-store");
  const configured = Boolean(TOKEN) && CODE.length >= 8;

  if (req.method === "GET") {
    if (!configured) return res.status(200).json({ configured: false });
    try {
      return res.status(200).json({ configured: true, ...(await currentState()) });
    } catch (err) {
      return res.status(502).json({ configured: true, error: "查不到 GitHub 的狀態" });
    }
  }
  if (req.method !== "POST") {
    res.setHeader("Allow", "GET, POST");
    return res.status(405).json({ error: "只接受 GET 與 POST" });
  }
  if (!configured) return res.status(503).json({ error: "這個功能還沒設定" });

  let body = req.body;
  if (typeof body === "string") {
    try { body = JSON.parse(body); } catch { body = {}; }
  }
  const given = body && typeof body.code === "string" ? body.code : "";
  if (!given || given.length > 200 || !sameCode(given)) {
    await sleep(600);               // 猜通行碼的人每次都要等
    return res.status(401).json({ error: "通行碼不對" });
  }

  try {
    const { today, state } = await currentState();
    if (state !== "idle") return res.status(409).json({ today, state });
    lastDispatch = Date.now();
    const dispatch = (payload) => github(`/actions/workflows/${WORKFLOW}/dispatches`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    let r = await dispatch({ ref: "main", inputs: { once: "true" } });
    // main 上的 morning.yml 還沒有 once 這個輸入時 GitHub 回 422（預覽分支先於合併的那段時間）：
    // 不帶輸入再送一次。前面三道門已經擋過，少的只是 workflow 那一層保險。
    if (r.status === 422) r = await dispatch({ ref: "main" });
    if (r.status !== 204) {
      lastDispatch = 0;
      return res.status(502).json({ error: `GitHub 沒有接受（${r.status}）` });
    }
    return res.status(202).json({ today, state: "running" });
  } catch (err) {
    return res.status(502).json({ error: "連不上 GitHub" });
  }
};
