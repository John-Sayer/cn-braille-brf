# -*- coding: utf-8 -*-
"""通用盲文流水线单元测试。"""

import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import bwordx_bridge as bw  # noqa: E402
import extract_polyphones as ep  # noqa: E402
import render_brf as rb  # noqa: E402


class TestPureLogic(unittest.TestCase):
    def test_nabcc_roundtrip(self):
        uni = "".join(chr(0x2800 + i) for i in range(64))
        brf = bw.uni_to_brf(uni)
        self.assertEqual(len(brf), 64)
        self.assertEqual(bw.brf_to_uni(brf), uni)

    def test_wrap_brf_optional_width(self):
        line = "AAAA BBBB CCCC DDDD"
        self.assertEqual(bw.wrap_brf(line, max_width=0), [line])
        self.assertEqual(bw.wrap_brf(line, max_width=10), ["AAAA BBBB", "CCCC DDDD"])
        self.assertEqual(bw.wrap_brf("ABCDEFGHIJ", max_width=4), ["ABCD", "EFGH", "IJ"])

    def test_parse_plain_markdown(self):
        with tempfile.TemporaryDirectory() as td:
            fp = os.path.join(td, "sample.md")
            with open(fp, "w", encoding="utf-8") as f:
                f.write("# 第一章\n你好，世界。\n\n# 第二章\n第一部分已经结束。\n")
            docs = ep.load_input_documents(fp, ep.DEFAULT_SECTION_RE)
            self.assertEqual(len(docs), 1)
            self.assertEqual(len(docs[0]["sections"]), 2)
            self.assertEqual(docs[0]["sections"][0]["title"], "第一章")
            self.assertEqual(docs[0]["sections"][1]["paragraphs"], ["第一部分已经结束。"])


class TestEngineIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine_dir = os.environ.get("BWORDX_DIR", "")
        if not cls.engine_dir:
            raise unittest.SkipTest("未设置 BWORDX_DIR，跳过真实引擎集成测试")
        cls.engine = bw.BWordXEngine(engine_dir=cls.engine_dir)

    def test_manual_override_changes_brf(self):
        txt = "地很平整。"
        brf_de, _ = self.engine.encode_brf(txt, overrides={"0": "de5"})
        brf_di, data_di = self.engine.encode_brf(txt, overrides={"0": "di4"})
        self.assertNotEqual(brf_de, brf_di)
        self.assertEqual(data_di["pieces"][0]["syllables"][0]["source"], "manual")
        self.assertTrue(brf_di.startswith("DI"))

    def test_extract_and_render_custom_widths(self):
        docs = [{
            "id": "demo",
            "title": "示例文集",
            "sections": [
                {"title": "第一章", "paragraphs": ["地很平整，我们慢慢地走过去。", "请把这份材料分为两份。"]},
                {"title": "第二章", "paragraphs": ["第一部分已经结束，请稍候。"]},
            ],
        }]
        normalized_docs, tasks, stats = ep.extract_tasks(docs, self.engine)
        self.assertGreaterEqual(stats["occurrences"], 2)

        with tempfile.TemporaryDirectory() as td:
            tasks_path = os.path.join(td, "tasks.json")
            dec_path = os.path.join(td, "dec.jsonl")
            with open(tasks_path, "w", encoding="utf-8") as f:
                json.dump({"tasks": tasks}, f, ensure_ascii=False)
            with open(dec_path, "w", encoding="utf-8") as f:
                for t in tasks:
                    decs = {sec["char"]: {py: [] for py in sec["other_pys"]} for sec in t["sections"]}
                    f.write(json.dumps({"task_id": t["task_id"], "decisions": decs}, ensure_ascii=False) + "\n")

            overrides, _ = rb.load_overrides_from_decisions(tasks_path, dec_path)
            for width, split in ((0, False), (24, False), (32, True)):
                out_dir = os.path.join(td, f"out_{width}_{split}")
                rep = rb.render_documents(
                    normalized_docs,
                    self.engine,
                    out_dir,
                    para_overrides=overrides,
                    width=width,
                    split_sections=split,
                )
                self.assertEqual(rep["bad_bytes"], 0)
                self.assertEqual(rep["blank_lines"], 0)
                self.assertEqual(rep["files"], 2 if split else 1)
                if width > 0:
                    self.assertLessEqual(rep["max_width"], width)


if __name__ == "__main__":
    unittest.main()
