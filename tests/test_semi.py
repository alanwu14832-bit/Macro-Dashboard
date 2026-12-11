"""半導體頁：手寫內容最容易壞的幾件事。

步驟編號是三份檔案共用的（semi_fab.STEPS、semi_art 的 data-a/data-z、semi.js 的索引），
公司代號是手打的，市占數字必須掛出處。這些都不會讓建置失敗，只會讓頁面悄悄講錯話，
所以釘在這裡。
"""
import re
import unittest

from macro.render import layout, semi_art as art, semi_art_back as back, semi_art_design as design_art
from macro.render import semi_art_parts as parts_art, semi_art_pcb as pcb_art
from macro.render.pages import (semi, semi_companies, semi_data, semi_design, semi_directory, semi_fab,
                                semi_packaging, semi_parts, semi_pcb, semi_seg_text, semi_segments)

CHAPTERS = (semi_fab, semi_packaging, semi_pcb)    # 有機台圖的章節
ALL_CHAPTERS = (semi_design, semi_fab, semi_packaging, semi_pcb)
# 零組件章節一頁三段，各自一組步驟、一張剖面圖
PARTS_SEQ = ((semi_parts.MLCC_STEPS, parts_art.mlcc_section, parts_art.MLCC_LEGEND),
             (semi_parts.CONN_STEPS, parts_art.conn_section, parts_art.CONN_LEGEND),
             (semi_parts.COOL_STEPS, parts_art.cool_section, parts_art.COOL_LEGEND))


class Companies(unittest.TestCase):
    def test_codes_and_market(self):
        for code, (name, market) in semi_data.COMPANIES.items():
            self.assertRegex(code, r"^\d{4}$")
            self.assertTrue(name)
            self.assertIn(market, ("L", "O"), code)

    def test_yahoo_suffix_follows_market(self):
        """上市 .TW、上櫃 .TWO；掛錯後綴 Yahoo 會開到空頁。"""
        for code, (_name, market) in semi_data.COMPANIES.items():
            url = semi_data.yahoo_url(code)
            self.assertTrue(url.endswith(f"/{code}.TW" if market == "L" else f"/{code}.TWO"), url)

    def test_every_company_is_placed_and_every_code_is_known(self):
        in_steps = {c for page in ALL_CHAPTERS for step in page.STEPS for c in step["who"][1]}
        in_steps |= {c for steps, _s, _l in PARTS_SEQ for step in steps for c in step["who"][1]}
        in_tables = {c for page in (semi_packaging, semi_design, semi_pcb, semi_parts)
                     for _n, _w, codes in page.WHO for c in codes}
        self.assertEqual((in_steps | in_tables) - set(semi_data.COMPANIES), set())
        self.assertEqual(semi.used_codes() - set(semi_data.COMPANIES), set())

    def test_directory_segments_and_wording(self):
        banned = re.compile("龍頭|領先|第一|知名|優勢|看好|成長|潛力|首選|最大|買進|目標價")
        for code, (name, market, seg, desc) in semi_directory.DIRECTORY.items():
            self.assertIn(seg, semi.SEGMENTS, code)
            self.assertTrue(12 <= len(desc) <= 48, (code, desc))
            self.assertIsNone(banned.search(desc), (code, desc))
        self.assertLessEqual(semi_directory.NOT_OFFICIAL, set(semi_directory.DIRECTORY))
        self.assertLessEqual(semi_directory.THIN, set(semi_directory.DIRECTORY))

    def test_hub_cards_agree_with_the_directory(self):
        """總覽卡片列的公司，在總表裡也要歸在同一段，兩處才不會講不一樣的話。"""
        for key, seg in semi.SEGMENTS.items():
            for code in seg["tw"]:
                self.assertEqual(semi_directory.DIRECTORY[code][2], key, (key, code))
            if key != "eda":
                self.assertGreater(semi.segment_count(key), 0, key)

    def test_directory_page_lists_everyone_without_js(self):
        html = semi_companies.render()
        self.assertEqual(html.count("<tr data-m="), len(semi_directory.DIRECTORY))
        self.assertIn('<form class="cx-f" hidden', html)
        self.assertEqual(html.count("非半導體業</small>"), len(semi_directory.NOT_OFFICIAL))

    def test_company_links_open_safely(self):
        html = semi_data.co("2330")
        self.assertIn('rel="noopener"', html)
        self.assertIn("tw.stock.yahoo.com/quote/2330.TW", html)


class Segments(unittest.TestCase):
    def test_five_answers_each(self):
        for key, seg in semi.SEGMENTS.items():
            for field in ("name", "does", "money", "moat", "world"):
                self.assertTrue(seg.get(field), f"{key} 缺 {field}")
            self.assertIn("tw", seg, key)

    def test_map_groups_and_segments_cover_the_same_set(self):
        in_map = [k for _c, _n, _w, make, feed in semi.COLUMNS + semi.PARTS for k in make + feed]
        in_groups = [k for _a, _n, keys in semi.GROUPS for k in keys]
        self.assertEqual(sorted(in_map), sorted(semi.SEGMENTS))
        self.assertEqual(sorted(in_groups), sorted(semi.SEGMENTS))
        self.assertEqual(len(in_map), len(set(in_map)))

    def test_numbers_carry_a_source(self):
        """「全球主要廠商」那一格只要出現百分比或金額，就必須掛出處與期間。"""
        for key, seg in semi.SEGMENTS.items():
            if re.search(r"\d\s*%|億美元|排第", seg["world"]):
                self.assertIn(seg.get("world_src"), semi_data.SOURCES, f"{key} 有數字沒出處")
        for key, item in semi_data.SOURCES.items():
            for field in ("what", "period", "by", "url"):
                self.assertTrue(item.get(field), f"{key} 缺 {field}")
            self.assertTrue(item["url"].startswith("https://"))

    def test_path_links_point_at_real_segments(self):
        for step in semi.PATH:
            self.assertIn(step["scene"], art.SCENES)
            for key in step["go"]:
                self.assertIn(key, semi.SEGMENTS)

    def test_no_advice_wording(self):
        body = semi.render() + "".join(page.render() for page in ALL_CHAPTERS + (semi_parts,))
        for word in ("買進", "賣出", "看好", "看壞", "目標價", "推薦買", "值得投資"):
            self.assertNotIn(word, body)
        self.assertIn("不是投資建議", semi.render())


class FabSteps(unittest.TestCase):
    def test_step_count_matches_the_drawings(self):
        """圖裡 data-a／data-z 的步數不能超過步驟數，每一步都要有一台機器的圖。"""
        for page in CHAPTERS:
            with self.subTest(page=page.__name__):
                html = page.story()
                steps = len(page.STEPS)
                self.assertEqual(page.FINAL, steps - 1)
                self.assertEqual(html.count('class="sx-step"'), steps)
                marks = [int(n) for n in re.findall(r'data-[az]="(\d+)"', html)]
                self.assertTrue(marks)
                self.assertLessEqual(max(marks), steps)
                covered = {int(n) for group in re.findall(r'class="sx-scene[^>]*data-steps="([\d,]+)"', html)
                           for n in group.split(",")}
                self.assertEqual(covered, set(range(steps)))

    def test_no_js_state_is_the_finished_transistor(self):
        html = art.cross_section(semi_fab.FINAL)
        self.assertRegex(html, r'class="[^"]*m-cu[^"]*\bon\b')        # 銅已經鋪上
        self.assertNotRegex(html, r'class="[^"]*m-pr [^"]*\bon\b')     # 光阻已經去掉

    def test_scenes_exist(self):
        for page in CHAPTERS:
            for step in page.STEPS:
                self.assertIn(step["scene"], art.SCENES)

    def test_no_js_state_is_the_finished_package(self):
        html = back.package_section(semi_packaging.FINAL)
        self.assertRegex(html, r'class="sx-el balls on"')             # 錫球已經植上
        self.assertNotRegex(html, r'class="[^"]*m-tape[^"]*\bon\b')  # 膠帶已經撕掉
        self.assertNotIn('class="sx-el cut on"', html)                 # 刀片不在畫面上

    def test_no_js_state_is_the_finished_board(self):
        html = pcb_art.board_section(semi_pcb.FINAL)
        self.assertRegex(html, r'class="[^"]*m-mask[^"]*\bon\b')     # 防焊已經蓋上
        self.assertRegex(html, r'class="[^"]*m-au[^"]*\bon\b')       # 接點已經鍍金
        self.assertNotRegex(html, r'class="[^"]*m-pr [^"]*\bon\b')   # 乾膜已經去掉
        self.assertNotIn('class="sx-el cut on"', html)                 # 鑽針不在畫面上

    def test_pcb_chapter_companies_sit_in_the_board_segments(self):
        """電路板章節列的台股公司，在總表裡要歸在電路板那幾段（或 IC 載板）。"""
        board = {k for a, _n, keys in semi.GROUPS if a == "board" for k in keys} | {"substrate"}
        codes = {c for step in semi_pcb.STEPS for c in step["who"][1]}
        codes |= {c for _n, _w, tw in semi_pcb.WHO for c in tw}
        for code in codes:
            self.assertIn(semi_directory.DIRECTORY[code][2], board, code)


class PartsSteps(unittest.TestCase):
    def test_step_count_matches_the_drawings(self):
        for steps, draw, legend in PARTS_SEQ:
            with self.subTest(first=steps[0]["title"]):
                html = semi_parts.story(steps, draw, legend, "剖面")
                n = len(steps)
                self.assertEqual(html.count('class="sx-step"'), n)
                marks = [int(m) for m in re.findall(r'data-[az]="(\d+)"', html)]
                self.assertTrue(marks)
                self.assertLessEqual(max(marks), n)
                covered = {int(m) for group in re.findall(r'class="sx-scene[^>]*data-steps="([\d,]+)"', html)
                           for m in group.split(",")}
                self.assertEqual(covered, set(range(n)))
                for step in steps:
                    self.assertIn(step["scene"], art.SCENES)

    def test_page_has_three_independent_sequences(self):
        html = semi_parts.render()
        self.assertEqual(html.count('<div class="sx" data-steps='), 3)

    def test_no_js_state_is_the_finished_part(self):
        mlcc = parts_art.mlcc_section(len(semi_parts.MLCC_STEPS) - 1)
        self.assertRegex(mlcc, r'class="[^"]*m-cerx[^"]*\bon\b')    # 已經燒結
        self.assertRegex(mlcc, r'class="[^"]*m-sn[^"]*\bon\b')      # 端電極已經鍍錫
        self.assertNotIn('class="sx-el cut on"', mlcc)                 # 刀片不在畫面上
        conn = parts_art.conn_section(len(semi_parts.CONN_STEPS) - 1)
        self.assertRegex(conn, r'class="[^"]*m-mold[^"]*\bon\b')    # 塑膠座在
        cool = parts_art.cool_section(len(semi_parts.COOL_STEPS) - 1)
        self.assertRegex(cool, r'class="sx-el\s+on" data-a="3"><rect class="m-al"')   # 鰭片在

    def test_parts_chapter_companies_sit_in_their_segments(self):
        allowed = {k for a, _n, keys in semi.GROUPS if a in ("passive", "connect", "cooling") for k in keys}
        codes = {c for steps, _s, _l in PARTS_SEQ for step in steps for c in step["who"][1]}
        codes |= {c for _n, _w, tw in semi_parts.WHO for c in tw}
        for code in codes:
            self.assertIn(semi_directory.DIRECTORY[code][2], allowed, code)


class DesignSteps(unittest.TestCase):
    def test_step_count_matches_the_drawings(self):
        html = semi_design.story()
        steps = len(semi_design.STEPS)
        self.assertEqual(html.count('class="sx-step"'), steps)
        self.assertEqual(html.count('data-mach="'), steps, "每一步都要寫用什麼工具")
        marks = [int(n) for n in re.findall(r'data-[az]="(\d+)"', html)]
        self.assertLessEqual(max(marks), steps)
        shown = {int(n) for n in re.findall(r'data-a="(\d+)"', design_art.view(0))}
        self.assertEqual(shown, set(range(steps)), "每一步右邊都要有一張圖")

    def test_every_step_sits_on_one_level(self):
        levels = [i for _name, steps in design_art.LEVELS for i in steps]
        self.assertEqual(levels, list(range(len(semi_design.STEPS))))

    def test_no_js_state_is_the_tapeout(self):
        html = design_art.view(semi_design.FINAL)
        self.assertIn('class="sx-el tapeout on"', html)
        self.assertNotIn('class="sx-el placed on"', html)


class SegmentPages(unittest.TestCase):
    def test_every_segment_has_a_page_and_full_text(self):
        self.assertEqual(set(semi_seg_text.SEG_TEXT), set(semi.SEGMENTS))
        self.assertEqual(sorted(semi_segments.order()), sorted(semi.SEGMENTS))
        for key, t in semi_seg_text.SEG_TEXT.items():
            for field in ("overview", "drivers", "cycle", "terms", "buy", "sell"):
                self.assertTrue(t[field], (key, field))
            path = semi_segments.path(key)
            self.assertEqual(layout.SUBPAGES[path], ("/semi/", f'半導體｜{semi.SEGMENTS[key]["name"]}'))

    def test_no_forecast_or_advice_wording(self):
        banned = re.compile("買進|賣出|看好|看壞|目標價|可望|預估|預計將|將大幅|值得投資|首選")
        for key, t in semi_seg_text.SEG_TEXT.items():
            text = " ".join(t["overview"] + t["cycle"] + [a + b for a, b in t["drivers"] + t["terms"]])
            self.assertIsNone(banned.search(text), key)
            self.assertNotRegex(text, r"\d+(\.\d+)?\s*%", f"{key}：數字要掛出處，放在 SEGMENTS 的 world 欄")

    def test_flow_links_resolve(self):
        for key in semi.SEGMENTS:
            html = semi_segments.flow(key)
            for target in re.findall(r'href="/semi/seg/([a-z]+)/"', html):
                self.assertIn(target, semi.SEGMENTS)
            self.assertNotIn(f'href="/semi/seg/{key}/"', html, "上下游不該連回自己")

    def test_pages_render_and_list_their_companies(self):
        for key in semi.SEGMENTS:
            html = semi_segments.render(key)
            n = sum(1 for v in semi_directory.DIRECTORY.values() if v[2] == key)
            self.assertEqual(html.count('<tr><th scope="row">'), n, key)
            anchors = [a for a, _t, _l in layout.extract_sections(html)]
            self.assertEqual(len(anchors), len(set(anchors)))


class Wiring(unittest.TestCase):
    def test_nav_and_subpage(self):
        self.assertIn("/semi/", [href for href, *_ in layout.NAV])
        for path in ("/semi/design/", "/semi/fab/", "/semi/packaging/", "/semi/pcb/", "/semi/parts/"):
            self.assertEqual(layout.SUBPAGES[path][0], "/semi/")
        ready = [href for href, _n, _w, ok in semi.CHAPTERS if ok] + [href for href, *_ in semi.LISTS]
        ready += [semi_segments.path(k) for k in semi.SEGMENTS]
        self.assertEqual(sorted(ready), sorted(layout.SUBPAGES))

    def test_assets_load_only_on_semi_pages(self):
        semi_html = layout.page(title="t", path="/semi/fab/", body="", heading="h")
        other = layout.page(title="t", path="/guide/", body="", heading="h")
        self.assertIn("/semi.css", semi_html)
        self.assertIn("/semi.js", semi_html)
        self.assertNotIn("/semi.css", other)
        self.assertNotIn("/semi.js", other)

    def test_sections_have_anchors(self):
        anchors = [a for a, _t, _l in layout.extract_sections(semi.render())]
        self.assertEqual(len(anchors), len(set(anchors)))
        for want in ("map", "path", "design", "manufacture", "backend", "upstream", "board",
                     "passive", "connect", "cooling", "notes"):
            self.assertIn(want, anchors)


if __name__ == "__main__":
    unittest.main()
