"""题录解析测试。只摘取 Zeller 与 Alperin 的公开题录字段，不访问网络。"""
import json
import sys
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from metadata_check import check_metadata


class MetadataTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.file = self.folder / "R005.json"
        refs = json.loads((ROOT / "references" / "demo.json").read_text(encoding="utf-8"))["references"]
        self.ref = next(r for r in refs if r["id"] == "R005")
        self.message = {
            "type": "journal-article", "DOI": "10.1016/j.wroa.2021.100095",
            "title": ["The efficacy of Phoslock® in reducing internal phosphate loading "
                      "varies with bottom water oxygenation"],
            "author": [{"given": "Mary A", "family": "Zeller"}, {"given": "Marc J", "family": "Alperin"}],
            "published-online": {"date-parts": [[2021, 3, 5]]},
            "container-title": ["Water Research X"], "volume": "11", "article-number": "100095"
        }

    def raw(self):
        return json.dumps({"status": "ok", "message-type": "work", "message": self.message}).encode()

    def test_compare_every_field(self):
        self.file.write_bytes(self.raw())
        self.assertEqual(check_metadata(self.ref, self.folder), "")
        fields = dict(identifier="10.3390/w13152112", title=self.ref["title"][:-1],
                      authors=list(reversed(self.ref["authors"])), year=self.ref["year"] - 1,
                      journal="Water", volume="13", issue="15", pages="2112")
        for key, value in fields.items():
            with self.subTest(field=key):
                self.assertTrue(check_metadata({**self.ref, key: value}, self.folder))

    def test_unsafe_or_incomplete_files(self):
        for content in (b"", b"{}", self.raw()[:-1], b'{"message":1,"message":2}'):
            self.file.write_bytes(content)
            self.assertTrue(check_metadata(self.ref, self.folder))
        self.assertTrue(check_metadata(dict(self.ref, id="../R005"), self.folder))
        self.file.write_bytes(self.raw())
        self.file.with_suffix(".xml").touch()
        self.assertTrue(check_metadata(self.ref, self.folder))

    def test_publication_status_flags(self):
        # 仅测试拒绝条件，不描述论文的实际发表状态。
        for key in ("updated-by", "update-to"):
            self.message[key] = [{"type": "retraction"}]
            self.file.write_bytes(self.raw())
            self.assertIn("撤稿", check_metadata(self.ref, self.folder))
            del self.message[key]

    def test_jats(self):
        xml = """<article><front>
          <journal-meta><journal-title-group><journal-title>Water Research X</journal-title>
          </journal-title-group></journal-meta><article-meta>
          <article-id pub-id-type="doi">10.1016/j.wroa.2021.100095</article-id>
          <article-id pub-id-type="pmid">33763640</article-id>
          <title-group><article-title>The efficacy of Phoslock<sup>®</sup> in reducing internal
          phosphate loading varies with bottom water oxygenation</article-title></title-group>
          <contrib-group>
          <contrib contrib-type="author"><name><surname>Zeller</surname><given-names>Mary A.</given-names></name></contrib>
          <contrib contrib-type="author"><name><surname>Alperin</surname><given-names>Marc J.</given-names></name></contrib>
          </contrib-group><pub-date><year>2021</year></pub-date>
          <volume>11</volume><elocation-id>100095</elocation-id>
          </article-meta></front></article>"""
        self.file.with_suffix(".xml").write_text(xml, encoding="utf-8")
        self.assertEqual(check_metadata(self.ref, self.folder), "")
        self.assertEqual(check_metadata(dict(self.ref, identifier="PMID:33763640"), self.folder), "")
        self.assertTrue(check_metadata(dict(self.ref, identifier="PMID:24637715"), self.folder))

    @patch("metadata_check.request.build_opener")
    def test_online_is_opt_in_and_doi_only(self, opener):
        self.assertTrue(check_metadata(self.ref))
        self.assertTrue(check_metadata(dict(self.ref, identifier="PMID:33763640"), online=True))
        self.file.write_bytes(b"{}")
        self.assertTrue(check_metadata(self.ref, self.folder, online=True))
        opener.assert_not_called()
        query = opener.return_value.open
        query.return_value = BytesIO(self.raw())
        self.assertEqual(check_metadata(self.ref, online=True), "")
        req = query.call_args.args[0]
        self.assertEqual(req.full_url, "https://api.crossref.org/works/10.1016%2Fj.wroa.2021.100095")
        self.assertIsNone(req.data)
        query.side_effect = TimeoutError
        self.assertTrue(check_metadata(self.ref, online=True))
