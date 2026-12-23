/**
 * 給 test_quotes_live.py 用：真的代理（api/quotes.js）接真的頁面腳本（static/quotes.js），
 * 只有上游（證交所、Finnhub）、時鐘與 DOM 是假的。不連網、不等真的時間。
 *
 * 從 stdin 讀一份 JSON：
 *   html     equities.py 產出的頁面（欄位、燈、報價時間都從這裡讀）
 *   now      開頁的時間
 *   rounds   每一輪上游怎麼回，用完之後重複最後一個：
 *            { answer: "all" | "head" | "none" | "blank" | "rtcode" | "mixed"
 *              price, quoted（報價時間；不給就是當下）, took（幾毫秒才回） }
 *            head：只有包含大盤指數的那一批有回應，其他批逾時；mixed：那一批回空白，其他批逾時
 *   run      跑幾輪
 *   watch    自選清單裡的代號；unknown 上游沒有的代號
 *   proxy    "404" | "html" | "500" | "down"：代理本身的狀況
 *   env      給代理的環境變數
 *   leave    第幾輪問到一半時切到背景又回來
 * 輸出每一輪之後讀者看到的樣子。
 */
"use strict";
const fs = require("node:fs"), path = require("node:path"), vm = require("node:vm");

const ROOT = path.dirname(__dirname);
const input = JSON.parse(fs.readFileSync(0, "utf8"));

/* ---------------------------------------------------------------- 時鐘 -- */
let now = Date.parse(input.now), serial = 0;
const timers = new Map();
const setTimer = (fn, ms = 0) => { timers.set(++serial, { at: now + ms, fn }); return serial; };
const clearTimer = (id) => { timers.delete(id); };
const later = (ms) => new Promise((resolve) => setTimer(resolve, ms));
const flush = async () => { for (let i = 0; i < 12; i++) await new Promise(setImmediate); };
async function tick() {
  const next = [...timers].sort((a, b) => a[1].at - b[1].at || a[0] - b[0])[0];
  if (!next) return false;
  timers.delete(next[0]);
  now = Math.max(now, next[1].at);
  next[1].fn();
  await flush();
  return true;
}

function load(file, globals) {
  const context = vm.createContext({ console, URL, URLSearchParams, now: () => now, ...globals });
  vm.runInContext(`globalThis.Date = class extends Date {
    constructor(...a) { if (a.length) super(...a); else super(now()); }
    static now() { return now(); }
  };`, context);
  vm.runInContext(fs.readFileSync(path.join(ROOT, file), "utf8"), context, { filename: file });
  return context;
}

/* ---------------------------------------------------------------- 上游 -- */
let asks = 0;
const upstream = [];                                  // 每一次問上游：問了幾個 channel
const plan = () => input.rounds[Math.min(asks, input.rounds.length) - 1];
const reply = (body, status = 200) => ({ ok: status === 200, status,
  text: async () => (typeof body === "string" ? body : JSON.stringify(body)),
  json: async () => body });

async function exchange(url) {
  const { hostname, searchParams } = new URL(url);
  const { answer = "all", price = 100, quoted, took = 300 } = plan();
  const when = quoted ? Date.parse(quoted) : now;
  const timeout = async () => {
    await later(12_000);
    throw Object.assign(new Error("aborted"), { name: "TimeoutError" });
  };
  if (hostname === "finnhub.io") {
    if (answer === "none") return timeout();
    await later(took);
    const known = !(input.unknown || []).includes(searchParams.get("symbol"));
    return reply(known ? { c: price, d: 1, dp: 1, h: price, l: price, o: price, pc: price - 1, t: when / 1000 }
                       : { c: 0, d: null, dp: null, h: 0, l: 0, o: 0, pc: 0, t: 0 });
  }
  const channels = searchParams.get("ex_ch").split("|");
  upstream.push(channels.length);
  if (answer === "none" || (["head", "mixed"].includes(answer) && !channels.includes("tse_t00.tw"))) return timeout();
  await later(took);
  if (["blank", "mixed"].includes(answer)) return reply("\r\n".repeat(21));
  if (answer === "rtcode") return reply({ rtcode: "9999", rtmessage: "" });
  const codes = [...new Set(channels.map((c) => c.split("_")[1].split(".")[0]))]
    .filter((c) => !(input.unknown || []).includes(c));
  return reply({ rtcode: "0000", msgArray: codes.map((c) => ({
    c, n: c, z: String(price), y: "99", o: "99", h: String(price), l: "99", tlong: String(when) })) });
}

const proxy = load("api/quotes.js", {
  module: {}, process: { env: input.env || {} }, fetch: exchange, AbortSignal: { timeout: () => undefined },
}).module.exports;

/* ---------------------------------------------------------------- 頁面 -- */
class Node {
  constructor(dataset = {}, text = "", classes = "") {
    Object.assign(this, { dataset, style: {}, text, lead: "" });
    const set = this.classes = new Set(classes.split(" ").filter(Boolean));
    this.classList = {
      add: (c) => set.add(c), remove: (c) => set.delete(c), contains: (c) => set.has(c),
      toggle: (c, on = !set.has(c)) => { if (on) set.add(c); else set.delete(c); return on; },
    };
  }
  get textContent() { return this.text; }
  set textContent(value) { this.text = String(value); this.lead = ""; }
  append(part) {
    if (part instanceof Node) this.lead = part.text;
    this.text += part instanceof Node ? part.text : part;
  }
}
const attrs = (tag) => Object.fromEntries(
  [...tag.matchAll(/data-([\w-]+)="([^"]*)"/g)].map(([, key, value]) => [key, value]));
const tags = (name) => (input.html.match(new RegExp(`<[^>]*\\sdata-${name}[=\\s>][^>]*>`, "g")) || []);

const [barTag] = tags("quotes-live");
const bar = new Node(attrs(barTag), "", /class="([^"]*)"/.exec(barTag)[1]);
const status = new Node({}, /id="quote-status">([^<]*)</.exec(input.html)[1]);
const times = new Node({}, /id="quote-times">(.*?)<\/script>/.exec(input.html)[1]);
const cells = tags("quote").map((tag) => new Node(attrs(tag)));
const tiles = tags("heat").map((tag) => new Node(attrs(tag)));
const market = cells[0].dataset.market;
const watched = (input.watch || []).map((quote) =>
  new Node({ quote, field: "price", market: market === "tw" ? "tw" : "us", digits: "2" }, "—"));
let collected = 0;                                    // 自選清單的列在第一次收集之後才長出來
const listeners = {};
const document = {
  hidden: false, documentElement: new Node(),
  addEventListener: (type, fn) => { listeners[type] = fn; },
  createElement: () => new Node(),
  getElementById: (id) => ({ "quote-status": status, "quote-times": times })[id] || null,
  querySelector: (sel) => (sel === "[data-quotes-live]" ? bar : null),
  querySelectorAll: (sel) => ({ "[data-quote]": collected++ ? [...cells, ...watched] : cells,
                                "[data-heat]": tiles })[sel] || [],
};

let open = 0, peak = 0, done = 0;
async function ask(url) {
  asks++;
  peak = Math.max(peak, ++open);
  try {
    if (input.proxy === "down") throw new TypeError("fetch failed");
    if (input.proxy === "404") return { ok: false, status: 404 };
    if (input.proxy === "500") return { ok: false, status: 500 };
    if (input.proxy === "html") return { ok: true, status: 200, json: async () => JSON.parse("<!doctype") };
    const out = { setHeader() {}, status(code) { this.code = code; return this; }, json(body) { this.body = body; } };
    await proxy({ method: "GET", query: Object.fromEntries(new URL(url, "http://x").searchParams) }, out);
    return reply(JSON.parse(JSON.stringify(out.body)), out.code);
  } finally { open--; done++; }
}

const seen = [];
const lamp = () => (bar.classes.has("is-static") ? "灰" : bar.classes.has("is-partial") ? "空心" : "亮");
const old = (nodes, key) => [...new Set(nodes.filter((n) => n.classes.has("q-old")).map((n) => n.dataset[key]))];

(async () => {
  const before = { status: status.text, lamp: lamp() };
  load("macro/render/static/quotes.js", {
    document, window: {}, navigator: { onLine: true }, localStorage: { getItem: () => null, setItem() {} },
    fetch: ask, setTimeout: setTimer, clearTimeout: clearTimer, AbortSignal: { timeout: () => undefined },
  });
  await flush();
  for (;;) {
    if (input.leave && asks === input.leave && open) {   // 問到一半切到背景、又切回來
      for (document.hidden of [true, false]) listeners.visibilitychange();
      input.leave = 0;
      await flush();
    }
    if (done > seen.length) {
      const next = [...timers.values()].map((t) => t.at - now).sort((a, b) => a - b)[0];
      seen.push({ status: status.text, lead: status.lead, lamp: lamp(), wait: next ?? null,
                  old: old([...cells, ...watched], "quote"), tiles: old(tiles, "heat"),
                  muted: status.classes.has("muted") });
      if (seen.length === input.run) break;
    }
    if (!await tick()) break;
  }
  console.log(JSON.stringify({ before, rounds: seen, peak, asks, upstream }));
})();
