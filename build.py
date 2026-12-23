#!/usr/bin/env python3
"""建置整個網站。

    python3 build.py              # 一般建置（6 小時內的快取直接用）
    python3 build.py --fresh      # 忽略快取，全部重抓
    python3 build.py --offline    # 只用快取，不連網（快取無限期有效）
    python3 build.py --no-archive # 不寫入當天存檔

產出在 site/，是純靜態檔案，可直接部署到 Vercel 或用任何靜態伺服器開。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from datetime import date, datetime

from macro import archive, cbc_board, clock, data, deepdive, fomc, morning, paths
from macro import http as http_layer
from macro.sources import cbc as cbc_source, fomc_text
from macro.sources import taiwan as dgbas_source
from macro.compute import (capital, commodities, debt, due, equities, expectations, fedfunds, freshness,
                           reaction, events,
                           growth, inflation, labor, market, news, rates,
                           scenario, signals, taiwan, world)
from macro.render import api, layout
from macro.render.pages import (archive as archive_page,
                                capital as capital_page,
                                deepdive as deepdive_page,
                                expense as expense_page,
                                guide as guide_page,
                                semi as semi_page,
                                semi_companies as semi_companies_page,
                                semi_design as semi_design_page,
                                semi_fab as semi_fab_page,
                                semi_packaging as semi_packaging_page,
                                semi_parts as semi_parts_page,
                                semi_pcb as semi_pcb_page,
                                semi_segments as semi_segments_page,
                                morning as morning_page,
                                commodities as commodities_page,
                                debt as debt_page,
                                equities as equities_page,
                                explore as explore_page,
                                find as find_page,
                                freshness as freshness_page,
                                fed as fed_page, growth as growth_page,
                                inflation as inflation_page, labor as labor_page,
                                market as market_page, news as news_page,
                                overview,
                                release as release_page,
                                sources as sources_page,
                                taiwan as taiwan_page,
                                scenario as scenario_page, world as world_page)

MODULES = [
    ("labor", labor), ("inflation", inflation), ("rates", rates),
    ("fedfunds", fedfunds), ("debt", debt), ("growth", growth), ("market", market), ("world", world),
    ("commodities", commodities), ("equities", equities),
    ("taiwan", taiwan), ("capital", capital),
    ("news", news), ("freshness", freshness),
    ("expectations", expectations),
]


def taipei_stamp() -> str:
    return clock.stamp()


def main() -> int:
    parser = argparse.ArgumentParser(description="建置 At the Margin")
    parser.add_argument("--fresh", action="store_true", help="忽略快取，全部重抓")
    parser.add_argument("--offline", action="store_true", help="只用快取，不連網")
    parser.add_argument("--ttl", type=int, default=None, metavar="秒",
                        help="快取有效期（預設 6 小時）。排程每小時建置時要壓在"
                             "間隔以下，否則整輪都在重用舊快取")
    parser.add_argument("--no-archive", action="store_true", help="不寫入當天存檔")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    started = time.time()
    # --offline 在 HTTP 層強制：一律只讀快取、沒有快取就失敗，任何來源都不連網
    http_layer.OFFLINE = args.offline
    ttl = (0 if args.fresh else float("inf") if args.offline
           else args.ttl if args.ttl is not None else 6 * 3600)
    verbose = not args.quiet
    # 新聞平常走自己的短 TTL，只有使用者明講要全抓或全離線時才跟著全站走。
    if args.fresh or args.offline:
        news.TTL_OVERRIDE = ttl

    print("== 1/6 載入資料 ==", flush=True)
    # 公布時間已過、資料還沒跟上的那幾份發布：這一輪繞過快取重新抓（compute/due.py）。
    # --fresh 本來就全部重抓；--offline 不連網，兩種都不用問。問不出來（行事曆抓不到、
    # 沒有金鑰）就照一般的快取走，不擋建置。
    overdue: dict = {}
    refresh: set[str] = set()
    prior_dates = freshness.load_state()
    if not (args.fresh or args.offline):
        try:
            calendar = due.calendar()
            overdue = due.waiting(clock.us_now(), calendar, prior_dates)
            refresh = due.refresh_ids(clock.us_now(), calendar, prior_dates)
        except Exception:
            traceback.print_exc()
            overdue, refresh = {}, set()
    freshness.REFRESH = set(overdue)
    if refresh:
        print(f"   公布時間已過、資料還沒跟上：{'、'.join(sorted(overdue)) or '同一份發布裡晚到的'}"
              f"——{len(refresh)} 檔這一輪繞過快取重新抓", flush=True)
    bundle = data.load(verbose=verbose, ttl=ttl, refresh=refresh)
    # 重抓的結果照實印：2026-11-10 那次建置早了五分鐘沒抓到 CPI，事後從紀錄裡看不出
    # 它是「來源還沒登出」還是「讀了快取」。
    for series_id, at in sorted(overdue.items()):
        have = bundle[series_id].last_date
        before = (prior_dates.get(series_id) or {}).get("date")
        if have is not None and before and have.isoformat() > before:
            print(f"   ✓ {series_id}：重抓到 {have}（上一輪是 {before}）", flush=True)
        else:
            print(f"   · {series_id}：{at:%m/%d %H:%M} 美東應已公布，重抓之後仍是 "
                  f"{have or '沒有值'}——來源還沒登出，下一輪再抓", flush=True)
    print(f"   {len(bundle.series)} 檔序列，缺漏 {len(bundle.missing)} 檔", flush=True)
    # 內部缺格要一直看得見：2025-10 政府關門停發讓 34 檔 BLS 序列缺一格，
    # 位置型轉換因此默默用錯基期。轉換層已改日曆對齊，這行是第二道防線。
    for (year, month), ids in sorted(data.calendar_gaps(bundle).items()):
        sample = ", ".join(ids[:6]) + ("…" if len(ids) > 6 else "")
        print(f"   ⚠ 月頻缺格 {year}-{month:02d}：{len(ids)} 檔（{sample}）", flush=True)

    # 大面積缺漏 = 資料源整個失效（金鑰、限流、快取沒還原），不是單一序列
    # 的小狀況。這時繼續建置只會產出一整站的「—」並 commit 出去——
    # 2026-08-13 就發生過一次。單一來源掛掉（缺幾檔）照舊容忍。
    if len(bundle.missing) > 10:
        print(f"\n缺漏 {len(bundle.missing)} 檔，超過容忍上限 10 檔——"
              f"資料源大面積失效，中止建置，不產出空數字。", flush=True)
        return 1

    print("== 2/6 計算 ==", flush=True)
    # 總覽的全指標下拉要讀原始序列的最新值，所以把 bundle 也放進 ctx
    ctx: dict = {"_bundle": bundle}
    failures: list[str] = []

    # FOMC 決議排在所有模組之前：政策利率要在任何人讀它之前就依聲明校正好。
    # 決議遺漏刻意不列入 failures——建置失敗會讓 CI 跳過提交，網站停在一個
    # 連「決議遺漏」缺口都沒顯示的舊版本，比顯示缺口更糟。
    try:
        decision = fomc_text.latest_decision(ttl=min(ttl, fomc_text.RSS_TTL))
        ctx["fomc_patch"] = fomc.reconcile_policy(bundle, decision)
        ctx["fomc"] = fomc.decision_states(decision)
    except Exception:
        # 判斷程式本身出錯也要看得見：退成「決議遺漏」那一列，而不是整列消失
        traceback.print_exc()
        ctx["fomc_patch"] = {"patched": False, "conflict": [], "effective": None}
        ctx["fomc"] = [{"state": "missing", "meeting": clock.us_today().isoformat(),
                        "reason": "本站判斷 FOMC 決議的程式這一輪出錯"}]
    for state in ctx["fomc"]:
        if state["state"] == "announced":
            note = "（FRED 尚未更新，政策利率依聲明校正）" if ctx["fomc_patch"]["patched"] else ""
            print(f"   ✓ FOMC {state['date']}：{state['headline']}{note}", flush=True)
        elif state["state"] == "missing":
            print(f"   ✗ FOMC {state['meeting']} 決議遺漏：{state['reason']}"
                  f"——總覽會置頂顯示缺口", flush=True)
            if os.environ.get("GITHUB_ACTIONS"):
                print(f"::error title=FOMC 決議遺漏::{state['meeting']} {state['reason']}",
                      flush=True)
        elif state["state"] == "pending" and state.get("overdue"):
            print(f"   ⚠ FOMC {state['meeting']} 已過公布時間，聲明尚未取得", flush=True)
    for series_id in ctx["fomc_patch"]["conflict"]:
        print(f"   ⚠ FRED 的 {series_id} 與 FOMC 聲明不一致，以 FRED 為準", flush=True)
    if (fomc.MEETINGS[-1] - clock.us_today()).days < 120:
        print(f"   ⚠ FOMC 行事曆只排到 {fomc.MEETINGS[-1]}，請把下一年的會議日期加進"
              f" macro/fomc.py——排完之後會議遺漏將無法被偵測", flush=True)
    for name, module in MODULES:
        try:
            ctx[name] = module.compute(bundle)
            if verbose:
                print(f"   ✓ {name}", flush=True)
        except Exception:
            failures.append(name)
            ctx[name] = {}
            print(f"   ✗ {name}", flush=True)
            traceback.print_exc()

    # 台灣的資料缺口不會讓建置失敗（頁面會標「缺」），但要在紀錄裡看得見——
    # 台灣 CPI 曾經在雲端建置裡缺了很久，因為抓取的例外被吞掉、紀錄裡一個字都沒有。
    for gap in (ctx.get("taiwan") or {}).get("gaps") or []:
        print(f"   ⚠ 台灣：{gap}", flush=True)
    if dgbas_source.LAST_ERROR:
        print(f"   ⚠ 台灣 CPI：{dgbas_source.LAST_ERROR}", flush=True)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::warning title=台灣 CPI 抓不到::{dgbas_source.LAST_ERROR}", flush=True)
    for gap in (ctx.get("capital") or {}).get("gaps") or []:
        print(f"   ⚠ 台灣資本市場：{gap}", flush=True)
    # 公布前的模型預估抓不到時頁面會講明「這一輪沒有取得」，紀錄裡也要看得見
    expect_error = (ctx.get("expectations") or {}).get("error")
    if expect_error:
        print(f"   ⚠ 公布前的預期：{expect_error}", flush=True)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::warning title=模型預估抓不到::{expect_error}", flush=True)
    for host, source in http_layer.CHAINS_COMPLETED.items():
        print(f"   · {host} 沒有送中介憑證，已依憑證上的網址補上（{source}）；驗證照常", flush=True)

    # 台灣央行理監事會：決議在 taiwan 模組裡讀（它要用來校正重貼現率），
    # 會議日程從央行 RSS 的預定日期公告讀，狀態定義跟 FOMC 一樣。
    tw_ctx = ctx.get("taiwan") or {}
    published_schedule = tw_ctx.get("cbc_schedule") or []
    schedule = cbc_board.meetings(published_schedule)
    try:
        ctx["cbc"] = cbc_board.decision_states(tw_ctx.get("cbc_decision"), schedule)
    except Exception:
        traceback.print_exc()
        ctx["cbc"] = [{"state": "missing", "meeting": clock.today().isoformat(),
                       "reason": "本站判斷台灣央行決議的程式這一輪出錯"}]
    for state in ctx["cbc"]:
        if state["state"] == "announced":
            note = ("（貼放利率表尚未更新，重貼現率依新聞稿校正）"
                    if (tw_ctx.get("cbc_patch") or {}).get("patched") else "")
            print(f"   ✓ 台灣央行 {state['date']}：{state['headline']}{note}", flush=True)
        elif state["state"] == "missing":
            print(f"   ✗ 台灣央行 {state['meeting']} 決議遺漏：{state['reason']}"
                  f"——總覽會置頂顯示缺口", flush=True)
            if os.environ.get("GITHUB_ACTIONS"):
                print(f"::error title=台灣央行決議遺漏::{state['meeting']} {state['reason']}",
                      flush=True)
    if (tw_ctx.get("cbc_patch") or {}).get("reason"):
        print(f"   ⚠ 台灣央行：{tw_ctx['cbc_patch']['reason']}", flush=True)
    if not any(m >= clock.today() for m in schedule):
        print("   ⚠ 台灣央行理監事會日程已排完：等央行 12 月公告隔年預定日期，"
              "公告前會議遺漏將無法被偵測", flush=True)
    if published_schedule and max(published_schedule) > cbc_board.MEETINGS_FALLBACK[-1]:
        print(f"   ⚠ 央行已公告到 {max(published_schedule)} 的理監事會日程，請把新日期補進"
              f" macro/cbc_board.py 的 MEETINGS_FALLBACK（RSS 抓不到時的退路）", flush=True)

    # 總覽第一個區塊「今天」：政策決議與重大數據。要等 freshness、fomc、cbc 都好了才算。
    try:
        ctx["events"] = events.compute(ctx)
        print(f"   ✓ 今天：{ctx['events']['verdict']}", flush=True)
    except Exception:
        ctx["events"] = {}
        failures.append("events")
        print("   ✗ events", flush=True)
        traceback.print_exc()

    # 「剛公布」狀態落地：每小時建置都寫一份，發送端跟上一輪比對，
    # 有「新出現」的指標才推播——同一次發布只推一次。
    # 市場反應：發布落點頁要用，推播也用同一個函式（macro/compute/reaction.py）
    try:
        ctx["reaction"] = reaction.snapshot()
    except Exception:
        ctx["reaction"] = None
        print("   ✗ reaction（期貨報價抓不到，落點頁會說明沒量到）", flush=True)

    fresh_state = dict((ctx.get("freshness") or {}).get("fresh") or {})
    # 央行決議也走「數據更新」推播：鍵在上一輪不存在才推，同一次決議只推一次。
    for state in ctx.get("fomc") or []:
        if (state["state"] == "announced"
                and (clock.us_today() - date.fromisoformat(state["date"])).days <= 2):
            fresh_state[f"FOMC:{state['date']}"] = {
                "name": (f"FOMC 決議：{fomc.action_label(state)}"
                         f"（{fomc.range_label(state['lower'], state['upper'])}）"),
                "date": state["date"],
            }
    for state in ctx.get("cbc") or []:
        if (state["state"] == "announced"
                and (clock.today() - date.fromisoformat(state["date"])).days <= 2):
            fresh_state[f"CBC:{state['date']}"] = {"name": state["headline"],
                                                   "date": state["date"]}
    with open(os.path.join(paths.DATA_DIR, "fresh_state.json"), "w",
              encoding="utf-8") as fh:
        json.dump(fresh_state, fh, ensure_ascii=False, indent=1)
    # 每檔序列的資料日期：下一輪拿來判斷「今天到了哪些新數據」。
    series_state = (ctx.get("freshness") or {}).get("series_state")
    if series_state:
        with open(freshness.STATE_FILE, "w", encoding="utf-8") as fh:
            json.dump(series_state, fh, ensure_ascii=False, indent=0, sort_keys=True)

    print("== 3/6 規則引擎與情境 ==", flush=True)
    found = signals.evaluate(ctx)
    summary = signals.summarise(found)
    scenario_data = scenario.compute(ctx["labor"], ctx["inflation"], ctx["rates"],
                                     ctx["debt"], ctx["growth"], summary)
    print(f"   訊號 {summary['total']} 條（{summary['tilt']}）→ "
          f"{scenario_data['name']}／{scenario_data['regime_label']}", flush=True)

    print("== 4/6 存檔與比對 ==", flush=True)
    snapshot = archive.build_snapshot(ctx, found, summary, scenario_data)
    prior = archive.previous()
    diff = signals.diff(found, (prior or {}).get("signals"))
    reading_changes = archive.reading_changes(snapshot, prior)
    # 台灣讀數的變動：頭版台灣版自己算自己的（overview.render），這一份是給存檔頁的
    # 完整清單用的——頭版「看全部 N 項」連過去，那裡要找得到。換燈那一項是文字，
    # 存檔頁的表只收數字（分數的變動已經在裡面）。
    tw_reading_changes = [c for c in archive.taiwan_changes(snapshot["readings_tw"], prior) or []
                          if not c.get("text")]
    if not args.no_archive:
        archive.save(snapshot)
    snapshots = archive.load_all()
    print(f"   存檔共 {len(snapshots)} 筆"
          f"{'；與上期相同' if diff.get('same') else ''}", flush=True)

    print("== 5/6 產生頁面 ==", flush=True)
    updated = taipei_stamp()

    # 深度專題的報告寫在另一個專案目錄（deep-dive/reports/），先鏡像進
    # data/deep-dive/ 再讀——雲端建置只看得到 repo 裡的檔案。
    synced = deepdive.sync()
    reports = deepdive.load_all()
    if verbose and synced:
        print(f"   深度專題同步 {len(synced)} 個檔案", flush=True)
    # 每日晨報（tools/morning_brief.py 在雲端寫、提交進 data/morning/）。不合格的期數
    # 在這裡就擋掉並印出原因——那是寫稿以外唯一知道它沒上站的地方。
    issues, bad_issues = morning.load_all()
    for name, why in bad_issues.items():
        print(f"   ⚠ 晨報 {name} 沒有上站：{'；'.join(why[:4])}", flush=True)
    if (not issues or issues[0]["day"] != clock.today()) and clock.now().hour >= 8:
        reason = (morning.failure(clock.today()) or {}).get("reason") or "排程還沒跑或還沒提交"
        print(f"   ⚠ 晨報：今天（{clock.today()}）沒有出刊——{reason}；/morning/ 照登上一期並標明日期",
              flush=True)
    if (morning.NYSE_CALENDAR_END - clock.today()).days < 60:
        print(f"   ⚠ 美股休市日只排到 {morning.NYSE_CALENDAR_END}，請把下一年補進 macro/morning.py"
              "——排完之後假日那天的晨報會把前一個交易日說成昨夜", flush=True)
    pages = [
        ("/", "頭版", "",
         "把勞動、通膨、利率、債務、成長、全球與市場七個面向，收斂成一個可追蹤的判斷。",
         lambda: overview.render(ctx, found, summary, scenario_data, diff,
                                 reading_changes, updated, prior=prior,
                                 morning_issues=issues)),
        ("/labor/", "勞動市場", "勞動市場",
         "損益兩平、初值修正追蹤、行業別拆解與綜合強弱指數。",
         lambda: labor_page.render(ctx, found)),
        ("/inflation/", "通膨", "通膨",
         "分項貢獻、漲勢廣度、住房落後、能源與薪資傳導。",
         lambda: inflation_page.render(ctx, found)),
        ("/fed/", "聯準會與利率", "聯準會與利率",
         "政策立場、完整殖利率曲線、長端拆解與信用利差。",
         lambda: fed_page.render(ctx, found)),
        ("/debt/", "長端與債務", "長端與債務",
         "r−g 債務動態、利息負擔、買盤結構與長端供給壓力。",
         lambda: debt_page.render(ctx, found)),
        ("/growth/", "成長與信用", "成長與信用",
         "消費、住宅、放款標準、違約率與衰退風險刻度。",
         lambda: growth_page.render(ctx, found)),
        ("/global/", "全球對照", "全球對照",
         "主要經濟體的通膨、失業、利率與匯率，每格標明資料日期。",
         lambda: world_page.render(ctx)),
        ("/news/", "國際新聞", "國際新聞",
         "多家獨立媒體同時報導的事件，來源目錄取自 WorldMonitor。",
         lambda: news_page.render(ctx)),
        ("/commodities/", "大宗商品", "大宗商品",
         "貴金屬、能源、工業金屬、農產，以及銅金比與金銀比這些總經讀數。",
         lambda: commodities_page.render(ctx)),
        ("/equities/", "美股與國際", "美股與國際",
         "美股指數、權值股、類股輪動與新興市場，個股與 ETF 每 45 秒更新。",
         lambda: equities_page.render_us(ctx)),
        ("/taiwan/", "台灣總經", "台灣總經",
         "景氣對策信號與領先指標、外銷訂單與積體電路出口、GDP 與內需、"
         "失業率與無薪假、央行利率與 M1B／M2——台灣自己的循環，不是從美國外推。",
         lambda: taiwan_page.render(ctx, found)),
        ("/tw/", "台股", "台股",
         "加權與櫃買指數、權值股、熱力圖、三大法人資金流向與融資融券，每 5 秒更新。",
         lambda: equities_page.render_tw(ctx)),
        ("/capital/", "台灣資本市場", "台灣資本市場", capital_page.LEDE,
         lambda: capital_page.render(ctx)),
        ("/market/", "市場面", "市場面",
         "股債相關性、波動率定位與實質利率張力——總經判斷被定價了多少。",
         lambda: market_page.render(ctx, found)),
        ("/scenario/", "情境與部位", "情境與部位",
         "九宮格定位、三種政策重心、轉換門檻與部位對照。",
         lambda: scenario_page.render(ctx, scenario_data, summary)),
        ("/morning/", "晨報", "晨報",
         "每天台北 7 點前後一篇：今日要聞、昨夜美國市場、台股美股、今天要看什麼、"
         "本站判定。語言模型寫的，新聞附出處，市場數字逐一比對本站資料。",
         lambda: morning_page.render_index(issues,
                                           reason=morning_page.failure_reason())),
        ("/deep-dive/", "深度專題", "資本市場深度專題",
         "每天一篇的產業與個股研究：結論先行、論點展開、量化佐證，"
         "以及反方觀點與證偽條件。",
         lambda: deepdive_page.render_index(reports)),
        ("/explore/", "自選比較", "自選比較",
         "從目錄裡的全部序列自選最多 4 個比較，轉換方式與區間隨你調，"
         "資料即時取自 FRED。",
         lambda: explore_page.render(ctx)),
        ("/freshness/", "資料新鮮度", "資料新鮮度",
         "每個指標多新、下次什麼時候更新，以及為什麼總經資料沒有即時可言。",
         lambda: freshness_page.render(ctx)),
        ("/release/", "發布與反應", "發布與反應",
         "一個數字公布之後只需要看一次的那一頁：讀數、門檻距離、市場反應。",
         lambda: release_page.render_index(ctx)),
        ("/find/", "尋找", "尋找",
         "打字前先瀏覽：最近看過的頁面，以及按分組排好的全部目的地。",
         lambda: find_page.render(ctx)),
        ("/sources/", "資料來源", "資料來源",
         "數字從哪裡來、判斷怎麼產生，以及我們拿不到什麼。",
         lambda: sources_page.render(ctx)),
        ("/guide/", "使用講義", "使用講義",
         "這個網站怎麼用、每個指標在說什麼、升與降各意味著什麼。",
         lambda: guide_page.render(ctx)),
        # 產業頁是手寫的說明，不吃資料。章節頁（/semi/fab/）不在側欄佔一項，
        # 側欄停在哪一項由 layout.SUBPAGES 決定。
        ("/semi/", "半導體", "半導體產業概覽", semi_page.LEDE,
         lambda: semi_page.render(ctx)),
        ("/semi/companies/", "公司總表", "半導體公司總表", semi_companies_page.LEDE,
         lambda: semi_companies_page.render(ctx)),
        ("/semi/design/", "IC 設計流程", "IC 設計流程：從規格到投片",
         "規格、架構、程式碼、驗證、合成、擺放、繞線、簽核、投片。一顆晶片在進晶圓廠之前，要先在電腦裡做出來。",
         lambda: semi_design_page.render(ctx)),
        ("/semi/fab/", "晶圓製造前段", "晶圓製造前段：一顆電晶體怎麼做出來",
         "沉積、微影、蝕刻、研磨四個動作重複幾十遍。機台裡發生什麼事、晶圓表面變成什麼樣，一步一步看。",
         lambda: semi_fab_page.render(ctx)),
        ("/semi/packaging/", "封裝與測試", "封裝與測試：晶圓怎麼變成一顆晶片",
         "測、磨、切、黏、打線、封膠、植球、再測。晶圓做好之後的十個步驟，以及把好幾顆晶片做成一顆的先進封裝。",
         lambda: semi_packaging_page.render(ctx)),
        ("/semi/pcb/", "電路板製程", "電路板製程：從玻纖布到一片多層板",
         "含浸、熱壓、曝光、蝕刻、壓合、鑽孔、鍍銅、防焊。銅箔基板怎麼做出來，電路板廠又怎麼把它變成一片多層板。",
         lambda: semi_pcb_page.render(ctx)),
        ("/semi/parts/", "零組件怎麼做", "零組件怎麼做：電容、連接器、散熱模組",
         "調漿、成膜、印電極、疊層、燒結；沖壓、電鍍、射出；燒結銅粉、注水封口、焊上鰭片。板子上三樣最常見的零組件怎麼做出來。",
         lambda: semi_parts_page.render(ctx)),
        # 環節頁：/semi/seg/<鍵>/
        *[(semi_segments_page.path(k), semi_page.SEGMENTS[k]["name"], semi_segments_page.title(k),
           semi_segments_page.lede(k), (lambda k=k: semi_segments_page.render(k, ctx)))
          for k in semi_segments_page.order()],
        ("/archive/", "存檔", "存檔",
         "每天的判斷與關鍵讀數，可回看任一天的結論。",
         lambda: archive_page.render(snapshots, diff=diff,
                                    reading_changes=reading_changes + tw_reading_changes)),
    ]

    # 兩段式：先渲染出全部頁面的內文、抽出各頁的區塊清單，
    # 再包外殼——側欄的小標才能列出「所有」頁的區塊，而不是只有當前頁。
    bodies: dict[str, str] = {}
    for path, title, heading, lede, render_fn in pages:
        try:
            bodies[path] = render_fn()
        except Exception:
            print(f"   ✗ {path}", flush=True)
            traceback.print_exc()
            failures.append(path)

    # 總覽的版面預算。結構超標＝建置失敗（只有改程式才會動）；字數超標只警告
    # （它隨訊號條數與新聞長度浮動，用硬失敗擋它會讓網站因為版面而停止更新）。
    # 今日導讀沒有上版的原因（太長、沒帶時間、太舊）：排程寫完會跑這支建置，
    # 這一行是它知道要回頭修的唯一線索，所以 --quiet 也照印。
    from macro import brief as brief_module
    for problem in brief_module.problems(brief_module.load()):
        print(f"   ⚠ {problem}", flush=True)
    hard, soft = overview.budget_report(bodies.get("/", ""))
    for line in soft:
        print(f"   ⚠ 總覽版面：{line}", flush=True)
    if hard:
        for line in hard:
            print(f"   ✗ 總覽版面：{line}", flush=True)
        failures.append("總覽版面預算")

    section_map = {path: layout.extract_sections(body)
                   for path, body in bodies.items()}

    # 尋找頁要列出全站的區塊錨點，所以它必須在 section_map 算好之後才渲染。
    # 這是兩段式建置的第三段：先全部渲染、抽出錨點、再讓索引頁重畫一次。
    try:
        bodies["/find/"] = find_page.render(ctx, section_map=section_map,
                                            reports=reports)
        section_map["/find/"] = layout.extract_sections(bodies["/find/"])
    except Exception:
        print("   ✗ /find/ 索引", flush=True)
        traceback.print_exc()
        failures.append("/find/ 索引")

    written = []
    for path, title, heading, lede, render_fn in pages:
        if path not in bodies:
            continue
        html = layout.page(title=title, path=path, body=bodies[path],
                           heading=heading, lede=lede, updated=updated,
                           description=lede, sections=section_map)
        target = layout.write_page(path, html)
        written.append(target)
        if verbose:
            print(f"   ✓ {path}", flush=True)

    # 深度專題的文章頁。側欄用 nav_path 停在 /deep-dive/，讀者在文章裡
    # 仍看得到自己在哪一區；區塊目錄也沿用索引頁的，文章自己的大綱在內文裡。
    for position, report in enumerate(reports):
        try:
            article = layout.page(
                title=report["title"], path=report["path"],
                nav_path="/deep-dive/",
                body=deepdive_page.render_article(
                    report,
                    newer=reports[position - 1] if position else None,
                    older=reports[position + 1] if position + 1 < len(reports) else None),
                heading=report["title"],
                # 不放 lede：結論先行就在下面第一段，頁首再放一次是同一段
                # 文字連出現兩遍。摘要留給 <meta description>。
                lede="", updated=updated,
                description=report.get("summary", ""), sections=section_map)
            written.append(layout.write_page(report["path"], article))
        except Exception:
            print(f'   ✗ {report["path"]}', flush=True)
            traceback.print_exc()
            failures.append(report["path"])
    if verbose and reports:
        print(f"   ✓ /deep-dive/ 文章 {len(reports)} 篇", flush=True)

    # 晨報的每一期。側欄停在 /morning/，跟深度專題的文章頁同一個做法。
    for position, issue in enumerate(issues):
        try:
            html = layout.page(
                title=f"晨報 {issue['date']}", path=issue["path"], nav_path="/morning/",
                body=morning_page.render_issue(
                    issue,
                    newer=issues[position - 1] if position else None,
                    older=issues[position + 1] if position + 1 < len(issues) else None),
                heading=f"晨報　{issue['date']} {morning.weekday(issue['day'])}",
                lede="", updated=updated, description=issue["lede"], sections=section_map)
            written.append(layout.write_page(issue["path"], html))
        except Exception:
            print(f'   ✗ {issue["path"]}', flush=True)
            traceback.print_exc()
            failures.append(issue["path"])
    if verbose and issues:
        print(f"   ✓ /morning/ 共 {len(issues)} 期", flush=True)

    # 每個追蹤指標一頁發布落點。推播直接打開它，所以它必須是真路由、
    # 伺服器端渲染、離線可讀——不是一張 sheet，也不是總覽上的一個錨點。
    release_written = 0
    for series_id in release_page.SPECS:
        try:
            body = release_page.render_one(ctx, series_id, scenario=scenario_data,
                                           prior_snapshot=prior)
            name = next((label for sid, label, _m, _r in freshness.TRACKED
                         if sid == series_id), series_id)
            html = layout.page(
                title=f"{name}　發布與反應", path=f"/release/{series_id}/",
                nav_path="/release/", body=body, heading=f"{name}　發布與反應",
                lede=f"{name} 這一期的讀數、它跨過哪些寫死的門檻，以及期貨在這段時間動了多少。",
                updated=updated, description=f"{name} 的發布落點", sections=section_map)
            written.append(layout.write_page(f"/release/{series_id}/", html))
            release_written += 1
        except Exception:
            print(f"   ✗ /release/{series_id}/", flush=True)
            traceback.print_exc()
            failures.append(f"/release/{series_id}/")
    if verbose and release_written:
        print(f"   ✓ /release/ 落點 {release_written} 頁", flush=True)

    # 記帳是獨立的 PWA（自己的外殼與 manifest），不進側欄、不包儀表板版型。
    # 同一份程式出兩個部署：/expense/（掛儀表板網域）與 standalone/——
    # 後者是給獨立 repo（alanwu14832-bit/expense-app，自己的網域）同步用的
    # 建置產物，不進版控（.gitignore），要更新那邊時把內容推過去。
    try:
        written.append(layout.write_page("/expense/", expense_page.render_page()))
        expense_page.write_standalone(paths.ROOT_DIR)
        if verbose:
            print("   ✓ /expense/ 與 standalone/（獨立 App）", flush=True)
    except Exception:
        print("   ✗ /expense/", flush=True)
        traceback.print_exc()
        failures.append("/expense/")

    layout.copy_static()

    print("== 6/6 輸出 JSON API ==", flush=True)
    stats = api.write_series(bundle)
    # build_id 優先用 commit SHA（雲端建置才有），本機退回時間戳：
    # 前端只需要它「每次建置都不同」，不需要它有語意。
    stamp = clock.now()
    build_id = (os.environ.get("GITHUB_SHA", "")[:7]
                or stamp.strftime("%Y%m%d-%H%M"))
    api.write_readings(ctx, found, summary, scenario_data,
                       generated_at=stamp, build_id=build_id)
    print(f"   {stats['count']} 檔序列，共 {stats['bytes'] / 1024 / 1024:.1f} MB", flush=True)

    elapsed = time.time() - started
    print(f"\n完成：{len(written)} 頁，耗時 {elapsed:.1f} 秒 → {paths.SITE_DIR}")
    if bundle.missing:
        print(f"缺漏序列：{', '.join(bundle.missing)}")
    if failures:
        print(f"失敗：{', '.join(failures)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
