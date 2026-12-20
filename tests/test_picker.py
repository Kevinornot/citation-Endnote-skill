"""离线测试，只使用公开论文的题录和原文阅读记录。"""
import copy
import json
import sys
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import citation_picker as picker


class CitationPickerTest(unittest.TestCase):
    def setUp(self):
        self.data = picker.read(ROOT / "references" / "demo.json")
        self.pool = picker.snapshot(self.data, None)

    def plan(self, choices):
        return picker.make_plan(self.pool, {"batch": self.pool["batch"], "choices": choices})["decisions"]

    def test_multi_skip_search(self):
        first, second, third = self.plan({"C001": ["R001", "R002"], "C002": "skip", "C003": "search"})
        self.assertEqual(first["status"], "演示选中")
        self.assertEqual(len(first["groups"]), 1)
        self.assertEqual([x["id"] for x in first["groups"][0]["sources"]], ["R001", "R002"])
        self.assertEqual(second["preserve"][0]["id"], "R005")
        self.assertEqual([second["status"], third["status"]], ["跳过", "换一批"])
        self.assertFalse(second["groups"] or third["groups"])

    def test_no_default_choice(self):
        for entry in self.plan({}):
            self.assertEqual(entry["status"], "待选")
            self.assertEqual(entry["groups"], [])

    def test_only_supported_clause(self):
        target = self.plan({"C002": ["R004"]})[1]["groups"][0]["target"]
        self.assertEqual(target, self.data["claims"][1]["sentence"].split("，而")[0])
        self.assertNotIn("Jordan Lake", target)
        groups = self.plan({"C003": ["R003", "R006"]})[2]["groups"]
        self.assertEqual(len(groups), 2)
        self.assertIn("Maumee", groups[0]["target"])
        self.assertNotIn("Maumee", groups[1]["target"])

    def test_blocked_and_invalid_choices(self):
        for key, selected in [("C001", ["R005"]), ("C001", ["R004"]), ("C002", ["R005"]),
                              ("C003", ["R005"]), ("C003", ["R002"]), ("C001", ["R001", "R001"]),
                              ("C099", "skip"), ("C001", []), ("C002", "auto")]:
            with self.subTest(key=key, selected=selected), self.assertRaises(ValueError):
                self.plan({key: selected})

    def test_changed_reference(self):
        changed = copy.deepcopy(self.data)
        changed["references"][0]["title"] = self.data["references"][0]["title"].lower()
        new = picker.snapshot(changed, None)
        with self.assertRaises(ValueError):
            picker.make_plan(new, {"batch": self.pool["batch"], "choices": {"C001": ["R001"]}})

    def test_incomplete_reviews_cannot_be_selected(self):
        for key, value in [("access", "仅摘要"), ("access", "仅题录"), ("access", "全文未读"),
                           ("location", "待核验"), ("finding", "待补充"), ("boundary", "无"),
                           ("reviewed_on", "9999-01-01"), ("reviewed_on", None),
                           ("support", "待核验"), ("support", "背景支撑")]:
            with self.subTest(key=key, value=value):
                data = copy.deepcopy(self.data)
                data["claims"][0]["candidates"][0][key] = value
                self.pool = picker.snapshot(data, None)
                with self.assertRaises(ValueError):
                    self.plan({"C001": ["R001"]})

    def test_record_identity_and_sources(self):
        for key, value in [("identifier", "10."), ("title", ""), ("authors", []),
                           ("year", None), ("journal", None), ("verified_on", None),
                           ("full_text", "javascript:void(0)"), ("full_text", ""),
                           ("full_text", "https://doi.org/10.3390/w16050641")]:
            with self.subTest(key=key):
                data = copy.deepcopy(self.data)
                data["references"][0][key] = value
                self.pool = picker.snapshot(data, None)
                with self.assertRaises(ValueError):
                    self.plan({"C001": ["R001"]})
        self.data["references"][0]["identifier"] = "https://doi.org/" + self.data["references"][1]["identifier"].upper()
        with self.assertRaises(ValueError):
            picker.snapshot(self.data, None)

    def test_duplicate_anchors_and_identifiers(self):
        data = copy.deepcopy(self.data)
        data["claims"][1]["sentence"] = data["claims"][0]["sentence"]
        with self.assertRaisesRegex(ValueError, "重复定位"):
            picker.snapshot(data, None)
        article = dict(self.data["references"][4], id="R007", identifier="PMID:33763640")
        self.data["references"].append(article)
        with self.assertRaisesRegex(ValueError, "题名重复"):
            picker.snapshot(self.data, None)
        self.assertFalse(picker.unique_position("000", "00"))

    def test_partial_evidence_cannot_cover_whole_sentence(self):
        claim = self.data["claims"][1]
        claim["candidates"][0]["target"] = claim["sentence"]
        self.pool = picker.snapshot(self.data, None)
        with self.assertRaises(ValueError):
            self.plan({"C002": ["R004"]})

    def test_changed_manuscript_and_demo_separation(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            doc = root / "review.docx"
            with self.assertRaises(ValueError):
                picker.snapshot(self.data, doc)
            data = dict(self.data, demo=False, document=doc.name)
            with self.assertRaises(ValueError):
                picker.snapshot(data, None)

            def write_doc(text):
                with zipfile.ZipFile(doc, "w") as f:
                    f.writestr("word/document.xml",
                               '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                               f'<w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>')

            sentence = data["claims"][0]["sentence"]
            write_doc(sentence)
            with self.assertRaisesRegex(ValueError, "演示记录"):
                picker.snapshot(data, doc)
            ref = dict(data["references"][0])
            del ref["demo_only"]
            data["references"] = [ref]
            data["claims"] = [copy.deepcopy(data["claims"][0])]
            data["claims"][0]["candidates"] = data["claims"][0]["candidates"][:1]
            self.pool = picker.snapshot(data, doc)
            with self.assertRaises(ValueError):
                self.plan({"C001": ["R001"]})

            # 只构造比对所需的公开题录字段，测试不依赖在线服务。
            article = dict(type="journal-article", DOI=ref["identifier"], title=[ref["title"]],
                           volume=ref["volume"], issue=ref["issue"], page=ref["pages"],
                           author=[dict(given=n.split()[0], family=n.split()[1]) for n in ref["authors"]])
            article["published"] = {"date-parts": [[ref["year"]]]}
            article["container-title"] = [ref["journal"]]
            source = root / "R001.json"
            source.write_text(json.dumps({"status": "ok", "message-type": "work", "message": article}),
                              encoding="utf-8")
            good = picker.snapshot(data, doc, records=root)
            reply = {"batch": good["batch"], "choices": {"C001": ["R001"]}}
            self.assertEqual(picker.make_plan(good, reply)["decisions"][0]["status"], "已选待插入")
            write_doc("1. " + sentence)
            with self.assertRaises(ValueError):
                picker.make_plan(picker.snapshot(data, doc, records=root), reply)
            bibliography = '参考文献</w:t></w:r></w:p><w:p><w:r><w:t>' + sentence
            for text in ("", sentence * 2, bibliography):
                write_doc(text)
                with self.assertRaisesRegex(ValueError, "缺失或重复"):
                    picker.snapshot(data, doc, records=root)
            write_doc(sentence)
            source.write_text("{}", encoding="utf-8")
            self.pool = picker.snapshot(data, doc, records=root)
            with self.assertRaises(ValueError):
                picker.make_plan(self.pool, reply)
            with self.assertRaises(ValueError):
                self.plan(reply["choices"])

    def test_offline_demo_reproducible(self):
        self.assertEqual((ROOT / "demo.html").read_text(encoding="utf-8"), picker.html(self.pool))
        self.pool["document"] = "</script><script>example()</script>"
        self.assertNotIn(self.pool["document"], picker.html(self.pool))


if __name__ == "__main__":
    unittest.main()
