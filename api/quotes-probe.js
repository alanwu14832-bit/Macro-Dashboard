/**
 * 量測用，暫時的，只放在預覽分支，量完就拿掉。
 * 從 Vercel 機房問證交所 MIS，拆開 DNS／TCP／TLS／等第一個位元組／收完各花多久。
 * 代號與網址都寫死，只有檔數 n（≤40）、並行數 k（≤3）、逾時秒數 t（≤55）可以調。
 */
const https = require("https");

const CODES = ("2330,2317,2454,2308,2382,2412,2881,2882,2884,2885,2891,2886,3231,2356,2376,2357,2603,2609,2615,2610,"
  + "2618,1519,1513,1503,1301,1303,1326,6505,2002,2027,9958,3008,3406,2409,3481,3045,4904,2345,3443,3661,"
  + "3711,3017,3324,2421,3653,8996,2301,6409,3023,3533,3665,3037,8046,2368,2383,8210,2059,3013,6669,3706,"
  + "6285,3596,6442,4977,3034,2379,3529,5269,2303,5347,6770,2408,2344,3006,8299,2451,6239,2449,6147,3374,"
  + "3680,3131,3583,2360,6196,6488,3532,1560,5434,3044,4958,3702,3036,0050,0056,00878,006208,009816").split(",");
const UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)";
const clamp = (v, lo, hi, d) => Math.min(hi, Math.max(lo, Number(v) || d));

function ask(path, limit) {
  return new Promise((resolve) => {
    const t0 = Date.now(), at = {}, since = () => Date.now() - t0;
    const done = (extra) => { clearTimeout(timer); resolve({ ...at, total: since(), ...extra }); };
    const req = https.request({
      host: "mis.twse.com.tw", path, agent: false,
      headers: { "User-Agent": UA, Referer: "https://mis.twse.com.tw/stock/index.jsp" },
    }, (r) => {
      at.ttfb = since();
      const chunks = [];
      r.on("data", (c) => chunks.push(c));
      r.on("end", () => {
        const text = Buffer.concat(chunks).toString("utf8").trim();
        let out = { http: r.statusCode, bytes: text.length };
        if (path.startsWith("/stock/api/")) {
          if (!text) out.result = "blank";
          else {
            try {
              const p = JSON.parse(text);
              out.rtcode = p.rtcode;
              out.got = (p.msgArray || []).filter((x) => x.c).length;
              out.result = p.rtcode === "0000" ? "ok" : "rtcode";
            } catch { out.result = "notjson"; out.head = text.slice(0, 160); }
          }
        } else out.result = "ok";
        done(out);
      });
    });
    const timer = setTimeout(() => { req.destroy(); done({ result: "timeout" }); }, limit);
    req.on("socket", (s) => {
      s.once("lookup", (_e, ip) => { at.dns = since(); at.ip = ip; });
      s.once("connect", () => { at.tcp = since(); });
      s.once("secureConnect", () => { at.tls = since(); });
    });
    req.on("error", (e) => done({ result: "error", error: String(e.code || e.message) }));
    req.end();
  });
}

module.exports = async (req, res) => {
  res.setHeader("Cache-Control", "no-store");
  const n = clamp(req.query.n, 1, 40, 2), k = clamp(req.query.k, 1, 3, 1);
  const limit = clamp(req.query.t, 1, 55, 50) * 1000;
  const jobs = [];
  for (let i = 0; i < k; i++) {
    const codes = CODES.slice(i * n, i * n + n);
    const ch = codes.flatMap((c) => [`tse_${c}.tw`, `otc_${c}.tw`]).join("|");
    jobs.push(ask(`/stock/api/getStockInfo.jsp?ex_ch=${encodeURIComponent(ch)}&json=1&delay=0`, limit)
      .then((r) => ({ asked: codes.length, ...r })));
  }
  if (req.query.static) jobs.push(ask("/favicon.ico", limit).then((r) => ({ asked: "static", ...r })));
  res.status(200).json({ at: new Date().toISOString(), region: process.env.VERCEL_REGION || null,
                         n, k, jobs: await Promise.all(jobs) });
};
