"""根据原稿生成离线选文页，校验作者回复并输出待插入清单。不会写入 Word 或 EndNote。"""
import argparse
from datetime import date
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET
import zipfile

from metadata_check import check_metadata

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "picker.html"
LEVELS = ("直接支撑", "部分支撑", "背景支撑", "不支持", "待核验")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    obj = {}
    for k, v in pairs:
        check(k not in obj, f"字段重复 {k}")
        obj[k] = v
    return obj


def read(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    check(type(data) is dict, "输入须为 JSON 对象")
    return data


def fields(obj, *keys):
    check(type(obj) is dict, "记录应为对象")
    for key in keys:
        v = obj.get(key)
        check(type(v) is str and v.strip(), f"缺少 {key}")


def index(records, prefix):
    check(type(records) is list, "记录应为列表")
    result = {}
    for r in records:
        fields(r, "id")
        key = r["id"]
        check(re.fullmatch(prefix + r"[0-9]{3,}", key) and key not in result,
              f"编号重复或格式错误 {key}")
        result[key] = r
    return result


DOI = re.compile(r"10\.[0-9]{4,9}/[^\s<>\"\\#?]+")
PMID = re.compile(r"PMID:[1-9][0-9]*")
PLACEHOLDER = re.compile(
    r"^(?:[-—…?？.]+|无|未知|略|同上|待定|待查|待核实|待核验|未核验|未读|不详|"
    r"暂无|未提供|待补充|待确认|见原文|见全文|N/?A|none|null|todo|tbd|unknown)\s*[。.]?$", re.I)


def informative(value):
    return isinstance(value, str) and value.strip() and not PLACEHOLDER.fullmatch(value.strip())


def reviewed(value):
    try:
        d = date.fromisoformat(value)
        return d.isoformat() == value and d <= date.today()
    except (ValueError, TypeError):
        return False


def source_url(value):
    if not isinstance(value, str) or re.search(r'[\s<>"\\]', value):
        return False
    try:
        u = urlsplit(value)
        return (u.scheme == "https" and u.hostname and "." in u.hostname
                and u.username is None and u.password is None and u.path.strip("/")
                and u.hostname not in ("example.com", "example.org", "example.net")
                and not u.hostname.endswith((".invalid", ".example", ".test", ".localhost")))
    except ValueError:
        return False


def identity(value):
    bare = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", value.strip(), flags=re.I)
    return bare.upper() if bare.casefold().startswith("pmid:") else bare.casefold()


def link_agrees(value, key):
    u = urlsplit(value)
    path = unquote(u.path).strip("/").casefold()
    if u.hostname in ("doi.org", "dx.doi.org", "www.doi.org"):
        return path == key
    if u.hostname == "pubmed.ncbi.nlm.nih.gov" and key.startswith("PMID:"):
        return path == key[5:]
    if DOI.fullmatch(key):
        for part in (path, unquote(u.query).casefold()):
            match = re.search(r"10\.[0-9]{4,9}/[^?&#\s]+", part)
            if match and match[0] != key:
                return False
    return True


def unique_position(text, part):
    first = text.find(part)
    return first >= 0 and first == text.rfind(part)


def reference_issue(ref, demo, records, online):
    if not (DOI.fullmatch(ref["identifier"]) or PMID.fullmatch(ref["identifier"])):
        return "缺少可核对的 DOI 或 PMID"
    if not (informative(ref.get("title")) and informative(ref.get("journal"))
            and type(ref.get("year")) is int and 1000 <= ref["year"] <= date.today().year
            and isinstance(ref.get("authors"), list) and ref["authors"]
            and all(informative(n) for n in ref["authors"])
            and all(informative(ref[k]) for k in ("volume", "issue", "pages") if k in ref)):
        return "题录不完整，请核对原刊"
    if not reviewed(ref.get("verified_on")) or not source_url(ref.get("full_text")):
        return "请提供题录核对日期和原文 HTTPS 链接"
    if not link_agrees(ref["full_text"], ref["identifier"]):
        return "原文链接中的文献标识与题录不符"
    if demo:
        return "" if ref.get("demo_only") is True else "缺少演示标记"
    return check_metadata(ref, records=records, online=online)


def describe(ref):
    # Never pass a separately entered display string through as a verified citation.
    if not (isinstance(ref.get("authors"), list) and ref["authors"]
            and all(informative(n) for n in ref["authors"])
            and all(informative(ref.get(k)) for k in ("title", "journal"))
            and type(ref.get("year")) is int):
        return "题录待核对"
    issue = f'({ref["issue"]})' if ref.get("issue") else ""
    serial = str(ref.get("volume", "")) + issue
    details = ", ".join(str(v) for v in (ref["journal"], serial, ref.get("pages")) if v)
    return f'{", ".join(ref["authors"])} ({ref["year"]}). {ref["title"]}. {details}.'


def evidence_issue(ref, item, sentence, target):
    if ref["issue_reason"]:
        return ref["issue_reason"]
    if item["support"] in ("不支持", "待核验"):
        return "此文献不能作为该句的引文"
    if item["access"] != "全文" or not reviewed(item.get("reviewed_on")):
        return "请核对全文并记录复核日期"
    if not all(informative(item.get(k)) for k in ("location", "finding", "boundary")):
        return "请补充原文位置、研究结果和适用范围"
    if item["support"] in ("部分支撑", "背景支撑"):
        if "target" not in item or target.strip(" ，,。.!！") == sentence.strip(" ，,。.!！"):
            return "请标明证据能支持的具体分句"
    return ""


def doc_text(raw_doc):
    with zipfile.ZipFile(BytesIO(raw_doc)) as z:
        check("word/document.xml" in z.namelist(), "未找到 Word 正文")
        root = ET.fromstring(z.read("word/document.xml"))
    ns = root.tag.partition("}")[0] + "}"
    check(root.tag == ns + "document", "Word 正文格式不符")
    paragraphs = []
    for p in root.iter(ns+"p"):
        text = "".join(t.text or "" for t in p.iter(ns+"t"))
        style = p.find(ns+"pPr/"+ns+"pStyle")
        fields_in_p = " ".join(t.text or "" for t in p.iter(ns+"instrText"))
        fields_in_p += " " + " ".join(t.get(ns+"instr", "") for t in p.iter(ns+"fldSimple"))
        if (re.fullmatch(r"(?:\d+[.、]?\s*)?(?:参\s*考\s*文\s*献|references|bibliography|works cited)\s*[:：]?",
                         text.strip(), re.I) or re.search(r"\b(?:EN\.REFLIST|BIBLIOGRAPHY)\b", fields_in_p, re.I)
                or (style is not None and style.get(ns+"val", "").casefold() in
                    ("endnotebibliography", "bibliography"))):
            break
        paragraphs.append(text)
    return "\n".join(paragraphs)


def snapshot(data, docx, *, records=None, online=False):
    fields(data, "document", "style", "library", "version")
    check(type(data.get("demo", False)) is bool, "demo 只能是布尔值")
    demo = data.get("demo", False)
    if demo:
        check(docx is None and not online and records is None, "演示只用于离线练习，不能关联稿件或检索题录")
        digest = "demo"
    else:
        check(docx and docx.suffix.lower() == ".docx" and docx.name == data["document"],
              "请用 --docx 提供与清单同名的原始 Word 文档")
        raw_doc = docx.read_bytes()
        digest = hashlib.sha256(raw_doc).hexdigest()
        manuscript = doc_text(raw_doc)
    raw = index(data.get("references"), "R")
    claims = index(data.get("claims"), "C")
    check(claims, "请提供需要选择的原句")
    identities, titles, refs = set(), set(), {}
    for rid, row in raw.items():
        fields(row, "identifier")
        check(demo or "demo_only" not in row, "演示记录不能用于正式稿，请从原文重新核对并建立题录")
        key = identity(row["identifier"])
        check(key and key not in identities, "文献标识重复或缺失，请合并")
        identities.add(key)
        ref = {k: row[k] for k in ("id", "title", "authors", "year", "journal", "volume", "issue",
                                    "pages", "verified_on", "full_text", "demo_only") if k in row}
        if informative(ref.get("title")):
            name = re.sub(r"[\s.,:;‐–—-]+", "", ref["title"].casefold())
            check(name and name not in titles, "题名重复，请核对 DOI、PMID 和版本后合并记录")
            titles.add(name)
        ref["identifier"] = key
        ref["citation"] = describe(ref)
        ref["issue_reason"] = reference_issue(ref, demo, records, online)
        if not source_url(ref.get("full_text")) or not link_agrees(ref["full_text"], key):
            ref.pop("full_text", None)
        refs[rid] = ref
    view, anchors, spans = [], set(), []
    for cid, claim in claims.items():
        fields(claim, "anchor", "sentence")
        key = claim["sentence"].strip()
        check(key not in anchors, f"{cid} 重复定位，请合并或细化位置")
        anchors.add(key)
        if not demo:
            check(unique_position(manuscript, claim["sentence"]),
                  f"{cid} 原句在 Word 正文中缺失或重复，请补充上下文后再定位")
            start = manuscript.index(claim["sentence"])
            end = start + len(claim["sentence"])
            check(all(end <= a or start >= b for a, b in spans), f"{cid} 原文位置重叠，请合并为一处")
            spans.append((start, end))
        existing = claim.get("existing", [])
        check(type(existing) is list and all(type(k) is str and k in refs for k in existing)
              and len(existing) == len(set(existing)), f"{cid} 已有文献编号有误")
        candidates = claim.get("candidates")
        check(type(candidates) is list, f"{cid} 缺少候选列表")
        seen, items = set(), []
        for item in candidates:
            fields(item, "ref", "support", "location", "finding", "boundary", "access")
            rid, level = item["ref"], item["support"]
            check(rid in refs and rid not in seen and level in LEVELS,
                  f"{cid}/{rid} 文献编号重复、未定义或证据效力错误")
            seen.add(rid)
            target = item.get("target", claim["sentence"])
            check(type(target) is str and target.strip() and unique_position(claim["sentence"], target),
                  f"{cid}/{rid} 引用片段必须在原句中唯一出现")
            why = evidence_issue(refs[rid], item, claim["sentence"], target)
            if rid in existing:
                why = "此处已有引文，保留原记录" + ("。"+why if why else "")
            elif any(refs[k]["issue_reason"] for k in existing):
                why = "请先核对该位置的已有引文，避免重复引用"
            items.append({**item, "target": target, "blocked": why})
        view.append({"id": cid, "anchor": claim["anchor"], "sentence": claim["sentence"],
                     "existing": existing, "candidates": items})
    body = {"document": data["document"], "version": data["version"], "demo": demo,
            "style": data["style"], "library": data["library"], "doc_hash": digest,
            "references": refs, "claims": view,
            "metadata": "演示" if demo else ("本地题录或 Crossref" if records and online else
                         "本地题录" if records else "Crossref" if online else "尚未比对")}
    token = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return {**body, "batch": token}


def make_plan(pool, response):
    check(set(response) == {"batch", "choices"} and response.get("batch") == pool["batch"],
          "原稿、候选批次或回复格式已变化，请按当前版本核对")
    choices = response["choices"]
    check(type(choices) is dict and set(choices) <= {c["id"] for c in pool["claims"]},
          "选择中包含未知原句")
    decisions = []
    for claim in pool["claims"]:
        cid = claim["id"]
        action = choices.get(cid, "pending")
        groups = {}
        if type(action) is list:
            check(action and all(type(r) is str for r in action) and len(set(action)) == len(action),
                  f"{cid} 需要非空且不重复的文献编号")
            allowed = {i["ref"]: i for i in claim["candidates"] if not i["blocked"]}
            for rid in action:
                check(rid in allowed, f"{cid}/{rid} 并非可选文献")
                ev = allowed[rid]
                target = ev["target"]
                groups.setdefault(target, []).append({**pool["references"][rid], "evidence": ev})
            status = "演示选中" if pool["demo"] else "已选待插入"
        else:
            check(action in ("pending", "skip", "search"), f"{cid} 未知选择")
            status = {"pending": "待选", "skip": "跳过", "search": "换一批"}[action]
        decisions.append({"id": cid, "anchor": claim["anchor"], "sentence": claim["sentence"],
                          "preserve": [pool["references"][k] for k in claim["existing"]],
                          "status": status, "groups": [{"target": k, "sources": v}
                                                       for k, v in groups.items()]})
    return {**{k: pool[k] for k in ("batch", "document", "version", "doc_hash", "library", "style", "demo", "metadata")},
            "decisions": decisions}


def html(pool):
    safe = json.dumps(pool, ensure_ascii=False).replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    return TEMPLATE.read_text(encoding="utf-8").replace("__POOL_JSON__", safe)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for mode in ("preview", "plan"):
        p = sub.add_parser(mode)
        p.add_argument("pool", type=Path)
        if mode == "plan":
            p.add_argument("reply", type=Path)
        p.add_argument("output", type=Path)
        p.add_argument("--docx", type=Path)
        p.add_argument("--records", type=Path, help="存放原始 Crossref JSON 或 JATS XML 的目录")
        p.add_argument("--crossref", action="store_true", help="允许将缺少本地记录的 DOI 发给 Crossref 查询")
    args = parser.parse_args()
    try:
        preview = args.action == "preview"
        check(args.output.suffix.lower() == (".html" if preview else ".json"), "输出扩展名错误")
        inputs = [args.pool, TEMPLATE, args.docx, getattr(args, "reply", None)]
        check(all(args.output.resolve() != p.resolve() for p in inputs if p), "输出不能覆盖输入")
        if args.records is not None:
            check(args.records.is_dir(), "题录目录不存在")
        pool = snapshot(read(args.pool), args.docx, records=args.records, online=args.crossref)
        for rid, ref in pool["references"].items():
            if ref["issue_reason"]:
                print(f'{rid} 不可选 · {ref["issue_reason"]}')
        if preview:
            content = html(pool)
        else:
            plan = make_plan(pool, read(args.reply))
            content = json.dumps(plan, indent=2, ensure_ascii=False) + "\n"
        with args.output.open("x", encoding="utf-8", newline="\n") as f:
            f.write(content)
        print("batch=" + pool["batch"])
    except (ValueError, OSError, zipfile.BadZipFile, ET.ParseError) as err:
        parser.exit(1, str(err) + "\n")


if __name__ == "__main__":
    main()
