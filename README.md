# At the Margin

（原名「總經儀表板」。）

把勞動、通膨、聯準會與利率、長端與債務、成長與信用、全球對照、大宗商品、市場面
八個面向，用固定規則收斂成一個**可追蹤、可回溯、可反駁**的判斷，
再配一頁國際新聞，讓當天的事件跟這些數字對得起來。

產出是純靜態網站（`site/`），部署在 Vercel，也可以直接丟到任何靜態主機。

## 跑起來

```bash
python3 build.py
```

只需要 Python 3.10+，**沒有任何第三方套件**。首次執行約 3 分鐘（抓 196 檔序列），
之後有快取，重建約 1 秒。

```bash
python3 build.py --fresh       # 忽略快取，全部重抓
python3 build.py --offline     # 只用快取，完全不連網
python3 build.py --no-archive  # 不寫入當天存檔
```

本機預覽：

```bash
python3 -m http.server 8787 --directory site
```

## 設計上的幾個取捨

**零第三方依賴。** 圖表是自己寫的 SVG 引擎（`macro/render/static/chart.js`），
模板是 Python 字串組件（`macro/render/html.py`）。理由是這東西要每天自動跑、
要能離線看、要十年後還跑得動。

**抓取層一定要有節流與快取。** FRED 對密集呼叫會回 429 並升級成 403 暫封。
`macro/http.py` 對每個主機做最小間隔、指數退避、磁碟快取，失敗時退回舊快取，
讓單一來源掛掉不會毀掉整份報告。

**判定門檻全部寫死、集中在一處。** 見 `macro/compute/scenario.py` 的
`EMPLOYMENT_BANDS` / `INFLATION_BANDS` / `REGIME_RULES`，以及
`macro/compute/signals.py` 每條規則內的數字。同一份資料每次執行結果一致，
也才能拿去跟上期比對。改門檻等於改判斷，不會藏在別處。

**沒有來源就留白。** 日本 CPI 在 FRED 與 OECD 都停在 2021-06，頁面會標示
「停更於 2021-06」並且**不拿它去算實質殖利率**。缺口在 `/global/` 頁明列。

## 資料來源

| 來源 | 用途 | 備註 |
|---|---|---|
| FRED | 美國全部、國際公債殖利率、匯率、IMF 商品價格 | 需 `FRED_API_KEY` |
| OECD SDMX | 各國 CPI 年增率 | 免金鑰 |
| ECB Data Portal | 歐元區失業率、核心 HICP | 免金鑰 |
| 行政院主計總處 | 台灣 CPI | 免金鑰；網址由政府資料開放平臺解析（見下） |
| LBMA | 黃金、白銀官方定盤價 | 免金鑰 |
| 證交所 mis.twse.com.tw | 台股加權／櫃買指數、個股與 ETF 報價 | 免金鑰 |
| 證交所 www.twse.com.tw | 三大法人、融資融券、大盤日線與成交量 | 免金鑰，rwd JSON |
| Fincept Terminal | 美股、台股與新興市場指數報價 | 需本機安裝，見下 |

FRED 金鑰讀取順序：環境變數 `FRED_API_KEY` → `~/.config/fincept/keys.json`。
金鑰不會進版控，快取寫入前也會 redact 掉 URL 中的金鑰參數。

主計總處放 CPI 檔案的伺服器（`ws.dgbas.gov.tw`）沒有送出中介憑證，OpenSSL 補不齊
憑證鏈。`macro/http.py` 遇到這個錯誤時，會照憑證上的 AIA 網址把中介憑證抓回來接上，
跟瀏覽器做的一樣 —— **TLS 驗證仍然完整開啟**：根憑證只認系統信任庫裡的，
抓回來的憑證只准用來接鏈。

## 股市報價

股市報價分兩頁：`/equities/` 美股與國際（含新興市場）、`/tw/` 台股
（指數、熱力圖、三大法人資金流向、融資融券）。分工照來源特性：

- **美股與新興市場指數、個股** → Fincept Terminal 的 `yfinance_data.py`，
  以子行程呼叫。預設路徑 `~/Desktop/fincept-mcp`，可用環境變數 `FINCEPT_ROOT`
  覆寫。Fincept 不在時這一頁會顯示提示訊息，其餘 12 頁不受影響。
- **台股加權指數、個股與 ETF** → 直接打證交所 `mis.twse.com.tw`，用 stdlib
  實作（fincept 的 twse_source 需要 requests，與本專案的零依賴原則衝突）。
  加權指數走 MIS 的 `tse_t00.tw` channel，對外代號維持 `^TWII`。
  個股含漲跌停價，並依「報價日期 vs 今天」判斷盤中／收盤／盤前。

### 即時更新（serverless function 代理）

`api/quotes.js` 在伺服器端代抓報價再加上 CORS 標頭送回瀏覽器，
`macro/render/static/quotes.js` 就地換掉頁面上的數字。兩種節奏：

- **台股（含加權指數）每 5 秒** — 證交所 MIS 每 5 秒對外發布一次行情快照，
  這是它公開資料的即時上限，再快也只會拿到同一筆。真正的逐筆行情要
  付費的資訊源，免費管道沒有。
- **美股與新興市場每 45 秒** — 頁面上有四十幾個非台股代號，而 Finnhub
  免費層是每分鐘 60 次呼叫，45 秒是單一訪客不超額的最短間隔。

代理端另有快取（台股 5 秒、Finnhub 逐檔 45 秒），所有訪客共用同一次
上游呼叫，多人同時開頁不會把額度乘上去。

**拿到了才說「已更新」。** 代理一律回 HTTP 200，有沒有拿到要看內容：`tw`／`other`
是拿到的報價，`gaps` 寫缺了哪些、為什麼。狀態列照這個分三種寫法：

| 這一輪 | 狀態列 | 燈 |
|---|---|---|
| 全部拿到 | 已更新 10:13:42　·　台股每 5 秒 | 亮（收盤、放慢、報價落後超過 1 分鐘時是灰的，並寫最後報價幾點） |
| 只拿到一部分 | **只拿到 53／100 檔**（10:13:42）：原因。畫虛線的 47 檔停在 09:19–09:20，5 秒後再試。 | 空心、不閃（拿到的也落後超過 1 分鐘時是灰的） |
| 完全沒有 | **沒拿到新報價**：原因（10:13:42 試過，10 秒後再試）。現在顯示的是 09:45 的建置快照，報價時間 09:19–09:40。 | 灰、不閃 |

台股一輪問三次，各自成敗：最上面五格（兩個指數、三檔權值股）自己一批，其餘平分成
兩批。證交所塞車時，一次問越多檔越回不來，所以先讓最上面那幾格有機會更新。

**收盤後自動放慢。** 連兩輪報價完全沒有變化（收盤、週末、假日）就把
輪詢間隔加倍，一路放慢到台股 90 秒、美股 5 分鐘；一偵測到變化立刻
回到基本節奏。台股一天只有 4.5 小時盤中，這把其餘時間的呼叫量砍掉
九成以上，而且不用維護交易日曆——假日自己會慢下來。分頁切到背景時
則完全停止輪詢。

| 區塊 | 部署後是否即時 | 條件 |
|---|---|---|
| 台股加權指數、個股與 ETF | ✅ 每 5 秒 | 免金鑰，證交所 MIS |
| 美股個股、類股 ETF、大盤 ETF、新興市場 ETF | ✅ 每 45 秒 | 需設定 `FINNHUB_API_KEY` |
| 美股與新興市場原始指數（^GSPC、^KS11…） | ❌ | 報價 API 免費層不開放，維持建置快照 |

要啟用美股與新興市場的即時更新：到 https://finnhub.io 申請免費金鑰，
在 Vercel 的 Project Settings → Environment Variables 新增 `FINNHUB_API_KEY`
（`MARKETDATA_API_KEY` 是相容用的舊名，但代理端只認 Finnhub 的 API 形狀，
放進去的必須是 Finnhub 金鑰）。
沒設定時那些欄位維持建置快照，狀態列會明說，不會假裝有更新。

原始指數改用追蹤同標的的 ETF 代表（SPY／QQQ／DIA／IWM 等），那一組是會動的。

**沒有代理的環境會安靜降級。** 本機用 `python3 -m http.server` 預覽時
`/api/quotes` 不存在，腳本重試一次後就停用，狀態列寫「此環境沒有報價代理」與
建置快照的時間。燈從頁面送出來時就是灰的，拿到盤中的報價才會亮。

不能用 Fincept Terminal 當這個代理的資料源：它是跑在本機的 Python 程式，
serverless function 在雲端，碰不到；底層的 Yahoo 也會擋資料中心 IP。
Fincept 的角色是**建置時**取得快照，那部分照舊。

## 國際新聞（`/news/`）

新聞來源目錄取自 [WorldMonitor](https://github.com/koala73/worldmonitor)——一個
開源的全球情勢儀表板，維護著 287 個 RSS feed、16 個分類的來源清單。

**接的是它的目錄，不是它的服務。** 它的 REST API 與 MCP server 都要 API key
（`tools/list` 公開，`tools/call` 一律 401/403），但來源目錄就寫在原始碼裡
（`src/config/feeds.ts`），公開可讀。所以這裡在建置時抓那個檔、解析出 feed 清單，
再自己去抓各家 RSS。不需要金鑰、不需要 Node、不需要在本機跑它那套前端，
而且它換掉死掉的來源時，我們下次建置就跟著換。

**排序看「幾家報導」，不看「誰先報」。** 標題去停用詞後比對實詞重疊，共用 3 個
以上且重疊率達 34% 視為同一件事。單一媒體的獨家會沉下去，這是刻意的：對總經
判讀來說，一件事的重要性比較接近它被多少家編輯台同時認為重要。

只取英文來源（目錄裡還有匈牙利文、克羅埃西亞文等在地媒體），時間窗 36 小時，
每次約 64 個來源、耗時 45 秒左右。單一來源抓不到不影響其他來源，
失敗清單列在頁面底部。

授權：WorldMonitor 是 AGPL-3.0。這裡取用的是 feed 網址與分類名稱這類事實資料，
沒有內含或改作它的原始碼；新聞內容版權屬各原始媒體，頁面只存標題與連結。

## 記帳（`/expense/`，獨立 App）

**跟儀表板是兩個不同的 App**：同一個 repo 與網域部署（共用 style.css、
Supabase 帳號與 `/api/expense`），但 `/expense/` 有自己的外殼（沒有儀表板的
側欄與導覽）、自己的 manifest（scope 限在 `/expense/`）、自己的名字與圖示。
從 `/expense/` 加入主畫面得到的是獨立的「記帳」App；儀表板的側欄也不會
出現記帳的入口，兩邊互不相干。頁面由 `build.py` 尾段以
`expense_page.render_page()` 直接產出完整 HTML，不經過 `layout.page()`。

功能：手動記一筆，或讓 iPhone 在 **Apple Pay 刷卡當下自動入帳**。

**自動記帳的原理。** iOS 不讓第三方直接讀 Apple Pay 交易，官方唯一的管道是
捷徑的「交易」自動化：刷卡觸發捷徑，把金額與商家 POST 到 `/api/expense`。
捷徑做不了 OAuth，所以用 ingest token 認人——使用者在頁面上登入後產生
（存 `expense_tokens` 表、RLS 保護），貼進捷徑；function 用 service role key
查 token → user_id 再寫入 `expenses` 表。商家名稱照關鍵字自動分類
（全聯→超市、星巴克→餐飲……規則在 `api/expense.js` 與 `expense.js` 各一份，
兩邊要一起改），兩分鐘內同商家同金額視為重複觸發、不重複入帳。

**掃描發票與條碼。** 記一筆的表單裡有掃描鈕（`html5-qrcode`，按了才載入）。
電子發票左邊那顆 QR 的前 77 字是固定欄位：字軌號碼、民國日期、銷售額與總計
（十六進位）、買賣方統編；之後是品項。解碼在裝置上做，一掃就把總計、日期填進表單，
品項、數量、單價列成確認卡；店名不在 QR 裡（只有統編），由 `/api/lookup?ban=` 查財政部商工
登記的公開資料補上，查過的統編存本機。右邊那顆 QR 只有其餘品項，先掃到會暫存、
等左邊那顆一起合併。商品條碼（EAN/UPC）走 `/api/lookup?code=` 查 Open Food Facts
帶品名、品牌、容量與小圖（表單裡顯示確認卡；圖直接取自 OFF 圖床，CSP 放行
那個網域）——涵蓋不全，而且條碼本身沒有價格，所以記過一次後同一個條碼會自動帶入
上次付的價格。兩種查詢都是公開資料、不需要金鑰；`/api/lookup` 存在是因為前端
CSP 只放行自己與 Supabase，且商工登記 API 沒開 CORS。

**儲存與同步。** 與自選清單同一套哲學：localStorage 優先（沒登入全功能可用、
資料不離開裝置），登入後同步到 Supabase（RLS 隔離），頁面開著每分鐘拉一次，
刷完卡回來看就有了。可匯出 CSV。

開通需要兩步：

1. Supabase SQL Editor 執行 `tools/expense_schema.sql`（建表 + RLS）
2. Vercel 環境變數加 `SUPABASE_SERVICE_ROLE_KEY`（沒設時 `/api/expense` 回 503，
   手動記帳不受影響）

## 目錄

```
build.py                    建置入口
macro/
  http.py                   節流 + 快取 + 重試的抓取層
  series.py                 時間序列容器與轉換（yoy、年化、z 分數、相關係數）
  catalogue.py              指標目錄：series id → 中文名／單位／頻率
  data.py                   載入目錄，記錄缺漏
  archive.py                每日判斷快照與期間比對
  sources/                  fred / sdmx / taiwan / lbma / quotes / worldmonitor
  compute/                  labor inflation rates debt growth world market
                            commodities equities news freshness signals scenario
  render/
    html.py                 元件庫（跳脫、格式化、卡片、表格）
    layout.py               頁面外殼、導覽、深淺色
    common.py               圖表規格建構
    static/                 style.css、chart.js
    pages/                  每頁一個 renderer
data/cache/                 原始 API 回應（可安全刪除）
data/archive/               每日判斷快照（刪掉就失去歷史）
site/                       產出，部署這個目錄
api/
  quotes.js                 報價代理（證交所 MIS + Finnhub）
  series.js                 FRED 序列代理，給 /explore/ 用
  expense.js                自動記帳收單（iOS 捷徑 → Supabase）
  lookup.js                 掃描用查詢：統編 → 店名、商品條碼 → 品名
tools/expense_schema.sql    記帳資料表與 RLS（在 Supabase 執行一次）
vercel.json                 Vercel 設定：只 serve site/，不在雲端 build
.github/workflows/build.yml 每天兩次建置，產出 commit 回 repo
```

## 部署（Vercel）

分工是：**GitHub Actions 建置，Vercel 只負責 serve。**

```
Actions（每天 08:45 / 21:45 台北）
  → python3 build.py
  → commit site/、data/archive/、data/quotes_snapshot.json 回 main
  → Vercel 偵測到 push，直接上架 site/ 與 api/
```

Vercel 不重跑 `build.py`。這樣做的兩個理由：

1. `data/archive/` 的判斷歷史只有 repo 裡一份，不會和雲端建置的另一份分岔
2. Vercel 端不需要 `FRED_API_KEY` 去抓那 196 檔序列

Vercel 專案設定：Framework Preset 選 **Other**、Build Command 留空、
Output Directory 是 `site`（都寫在 `vercel.json` 裡了）。
根目錄的 `api/*.js` 會自動變成 `/api/quotes` 與 `/api/series` 兩個 function，
用 Node 的 CommonJS 寫（專案沒有 `package.json`，`.js` 就是 CommonJS）。

需要在 Vercel 設的環境變數：

| 變數 | 給誰用 | 沒設會怎樣 |
|---|---|---|
| `FRED_API_KEY` | `api/series.js` | `/explore/` 取不到序列，回 503 |
| `FINNHUB_API_KEY` | `api/quotes.js` | 非台股報價維持建置快照（台股照常即時） |
| `SUPABASE_SERVICE_ROLE_KEY` | `api/expense.js` | Apple Pay 自動記帳回 503（手動記帳不受影響） |

GitHub Actions 那邊另外要有同名的 repository secrets 給建置用，兩邊各一份。

**靜態 JSON 在 `/data/`，不在 `/api/`。** `catalogue.json` 與 `state.json` 是建置
產物、放 `site/data/`；`/api/` 整個命名空間留給 function，兩者不共用路徑。

## 自動更新

排程寫在 `.github/workflows/build.yml`，**每天 08:45 與 21:45（台北時間）**：

| 時間（台北） | 對應 | 抓得到什麼 |
|---|---|---|
| 08:45 | 美國前一交易日收盤後 | 公債殖利率、匯率、股價 |
| 21:45 | 美國 8:30am ET 數據發布後約 75 分鐘 | 非農、CPI、PCE、零售、初領失業金 |

**為什麼沒有「即時」。** 這個儀表板的資料本身不是即時的：非農與 CPI 月頻、
GDP 季頻、JOLTS 還延遲一個月，而 FRED 的日頻序列也是收盤後隔天才發布。
再高的重建頻率也改變不了這件事。

所以本站的做法不是提高重整頻率，而是把新鮮度攤開：`/freshness/` 頁列出每個
指標的最新資料日期、FRED 上次更新時間、**下次發布日與倒數天數**（取自 FRED
官方發布行事曆），總覽頁也會用一列 chip 標出七天內即將發布的項目。

每次執行會寫入一筆 `data/archive/YYYY-MM-DD.json`（同一天重跑會覆蓋），
隔天起 `/archive/` 頁與總覽的「跟上期比，什麼變了」就會有內容。

## 免責

本站為資料整理，不構成投資建議。`/scenario/` 的部位對照是情境到方向的機械
對照，未考慮任何個人的風險承受度、稅務與既有部位。
