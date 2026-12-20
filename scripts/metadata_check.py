"""核对期刊论文的题录。元数据相符不代替阅读论文或查验本地文件的来源。"""
import json
import re
import unicodedata
from html import unescape
from pathlib import Path
from urllib import request
from urllib.parse import quote
from xml.etree import ElementTree as ET


def _text(value):
    """保留文字、数字与运算符，忽略出版排版中的字形和空格差异。"""
    value = re.sub(r"</?(?:jats:)?(?:italic|bold|sup|sub|i|b)>", "", value, flags=re.I)
    value = unicodedata.normalize("NFC", unescape(value)).casefold()
    return " ".join(value.replace("–", "-").replace("‑", "-").split())


def _names(authors):
    if not isinstance(authors, list) or not authors:
        raise ValueError
    names = [_text(name).replace(".", "") for name in authors]
    if not all(names):
        raise ValueError
    return names


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def _crossref(raw):
    response = json.loads(raw, object_pairs_hook=_unique)
    m = response["message"]
    if (response["status"] != "ok" or response["message-type"] != "work"
            or m["type"] != "journal-article"):
        raise ValueError
    authors = []
    for a in m["author"]:
        authors.append(a.get("name") or " ".join(filter(None, (
            a.get("given"), a["family"], a.get("suffix")))))
    dates = [m[key] for key in ("published-print", "published-online", "published") if key in m]
    updates = [u["type"] for key in ("updated-by", "update-to") for u in m.get(key, [])]
    return {
        "identifier": m["DOI"].casefold(), "title": m["title"][0],
        "authors": authors, "journal": m["container-title"][0],
        "years": {date["date-parts"][0][0] for date in dates},
        "volume": m.get("volume"), "issue": m.get("issue"),
        "pages": [m.get("page"), m.get("article-number")],
        "updates": updates + list(m.get("relation", {})),
    }


def _jats(raw, pmid):
    article = ET.fromstring(raw)
    for node in article.iter():
        node.tag = node.tag.rsplit("}", 1)[-1]
    if article.tag != "article":
        raise ValueError
    meta = article.find("front/article-meta")
    journal = article.find("front/journal-meta")
    kind = "pmid" if pmid else "doi"
    ids = meta.findall(f"article-id[@pub-id-type='{kind}']")
    if len(ids) != 1:
        raise ValueError
    identifier = ids[0].text.strip()
    authors = []
    for a in meta.findall("contrib-group/contrib[@contrib-type='author']"):
        name = a.find("name")
        if name is None:
            name = a.find("string-name")
        if name is None:
            authors.append(a.findtext("collab"))
        else:
            authors.append(" ".join(filter(None, (name.findtext("given-names"),
                                                  name.findtext("surname"), name.findtext("suffix")))))
    dates = [int(year.text) for year in meta.findall("pub-date/year")]
    first, last = meta.findtext("fpage"), meta.findtext("lpage")
    pages = f"{first}-{last}" if last and first and first != last else first
    updates = [article.get("article-type", "")]
    updates.extend(x.get("related-article-type", "") for x in meta.findall(".//related-article"))
    return {
        "identifier": "PMID:" + identifier if pmid else identifier.casefold(),
        "title": "".join(meta.find("title-group/article-title").itertext()),
        "authors": authors, "journal": journal.findtext(".//journal-title"),
        "years": dates, "volume": meta.findtext("volume"), "issue": meta.findtext("issue"),
        "pages": [pages, meta.findtext("elocation-id")], "updates": updates,
    }


class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _lookup(doi):
    url = "https://api.crossref.org/works/" + quote(doi, safe="")
    req = request.Request(url, headers={"Accept": "application/json",
                                        "User-Agent": "citation-Endnote-skill (https://github.com/Kevinornot/citation-Endnote-skill)"})
    with request.build_opener(_NoRedirect()).open(req, timeout=12) as response:
        return response.read(8 * 1024 * 1024)


def _compare(ref, record):
    if record["identifier"] != ref["identifier"]:
        return "题录中的 DOI 或 PMID 与候选不一致"
    if (any(re.search(r"retract|withdraw|concern|removal", flag, re.I)
            for flag in record["updates"])
            or re.match(r"[\s\[(]*(?:retracted|withdrawn|retraction\b|撤稿|撤回)",
                        _text(record["title"]))):
        return "有撤稿、撤回或关注声明标记，请核对出版方公告"
    for key, label in (("title", "题名"), ("journal", "期刊"),
                       ("volume", "卷号"), ("issue", "期号")):
        if key in ("volume", "issue") and not ref.get(key):
            continue
        if not record[key] or not _text(ref[key]) or _text(ref[key]) != _text(record[key]):
            return label + "缺失或与来源不一致"
    if _names(ref["authors"]) != _names(record["authors"]):
        return "作者姓名或顺序与来源不一致"
    if type(ref["year"]) is not int or ref["year"] not in record["years"]:
        return "发表年份与来源不一致"
    if ref.get("pages") and _text(ref["pages"]) not in [_text(x) for x in record["pages"] if x]:
        return "页码或文章号与来源不一致"
    return ""


def check_metadata(ref, records=None, online=False):
    """返回空字符串表示题录字段一致。出现疑问时返回禁用原因，不自动替换文献。"""
    try:
        rid, identifier = ref["id"], ref["identifier"]
        if not re.fullmatch(r"R[0-9]{3,}", rid):
            return "文献编号格式错误"
        pmid = bool(re.fullmatch(r"PMID:[1-9][0-9]*", identifier))
        if not pmid and not re.fullmatch(r"10\.[0-9]{4,9}/[!-~]+", identifier):
            return "缺少有效的 DOI 或 PMID"
        if records is not None:
            folder = Path(records).resolve(strict=True)
            if not folder.is_dir():
                return "题录目录无效"
            paths = [folder / (rid + ext) for ext in (".json", ".xml")]
            files = [p for p in paths if p.exists() or p.is_symlink()]
            if len(files) > 1:
                return "同一编号有多份题录，请核对后仅保留一份"
            if files:
                path = files[0]
                if path.is_symlink() or not path.is_file() or path.resolve().parent != folder:
                    return "请在题录目录内提供普通文件"
                raw = path.read_bytes()
                data = _jats(raw, pmid) if path.suffix == ".xml" else _crossref(raw)
                return _compare(ref, data)
        if pmid:
            return "请提供含 PMID 的出版方 JATS XML"
        if online is not True:
            return "缺少独立题录，请提供 Crossref JSON、JATS XML 或开启 DOI 查询"
        return _compare(ref, _crossref(_lookup(identifier)))
    except OSError:
        return "无法读取题录或连接 Crossref，请检查文件及网络"
    except Exception:
        return "题录格式错误或缺少核验字段，请回到原始来源核查"
