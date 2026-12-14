"""Offline regression tests. The fixtures are fictional and never launch a desktop app."""
import copy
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
        self.assertEqual(target, "柱实验中，滤料甲的出水磷浓度较低")

    def test_blocked_and_invalid_choices(self):
        for key, selected in [("C001", ["R003"]), ("C001", ["R004"]), ("C002", ["R005"]),
                              ("C003", ["R005"]), ("C003", ["R006"]), ("C001", ["R001", "R001"]),
                              ("C099", "skip"), ("C001", []), ("C002", "auto")]:
            with self.subTest(key=key, selected=selected), self.assertRaises(ValueError):
                self.plan({key: selected})

    def test_changed_reference(self):
        changed = copy.deepcopy(self.data)
        changed["references"][0]["citation"] = "另一篇虚构文献"
        new = picker.snapshot(changed, None)
        with self.assertRaises(ValueError):
            picker.make_plan(new, {"batch": self.pool["batch"], "choices": {"C001": ["R001"]}})

    def test_changed_manuscript_and_demo_separation(self):
        with TemporaryDirectory() as folder:
            doc = Path(folder) / "fixture.docx"
            with self.assertRaises(ValueError):
                picker.snapshot(self.data, doc)
            data = dict(self.data, demo=False, document=doc.name)
            with self.assertRaises(ValueError):
                picker.snapshot(data, None)
            versions = []
            for v in ("one", "two"):
                with zipfile.ZipFile(doc, "w") as f:
                    f.writestr("word/document.xml", f"<sample>{v}</sample>")
                versions.append(picker.snapshot(data, doc))
            reply = {"batch": versions[0]["batch"], "choices": {"C001": ["R001"]}}
            self.assertEqual(picker.make_plan(versions[0], reply)["decisions"][0]["status"], "已选待插入")
            with self.assertRaises(ValueError):
                picker.make_plan(versions[1], reply)

    def test_offline_demo_reproducible(self):
        self.assertEqual((ROOT / "demo.html").read_text(encoding="utf-8"), picker.html(self.pool))
        self.pool["document"] = "</script><script>example()</script>"
        self.assertNotIn(self.pool["document"], picker.html(self.pool))


if __name__ == "__main__":
    unittest.main()
