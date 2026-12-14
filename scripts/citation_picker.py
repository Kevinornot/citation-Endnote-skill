"""根据原稿生成离线选文页，校验作者回复并输出待插入清单。不会写入 Word 或 EndNote。"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile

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


def snapshot(data, docx):
    fields(data, "document", "style", "library", "version")
    check(type(data.get("demo", False)) is bool, "demo 只能是布尔值")
    demo = data.get("demo", False)
    if demo:
        check(docx is None, "演示数据不能用于真实稿件")
        digest = "demo"
    else:
        check(docx and docx.suffix.lower() == ".docx" and docx.name == data["document"],
              "请用 --docx 提供与清单同名的原始 Word 文档")
        with zipfile.ZipFile(docx) as z:
            check("word/document.xml" in z.namelist(), "未找到 Word 正文")
        digest = hashlib.sha256(docx.read_bytes()).hexdigest()
    refs, claims = index(data.get("references"), "R"), index(data.get("claims"), "C")
    check(claims, "请提供需要选择的原句")
    identities = set()
    for ref in refs.values():
        fields(ref, "citation", "identifier")
        identity = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "",
                          ref["identifier"].strip().casefold())
        check(identity and identity not in identities, "文献标识重复或缺失，请合并")
        identities.add(identity)
    view, anchors = [], set()
    for cid, claim in claims.items():
        fields(claim, "anchor", "sentence")
        key = (claim["anchor"].strip(), claim["sentence"].strip())
        check(key not in anchors, f"{cid} 重复定位，请合并或细化位置")
        anchors.add(key)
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
            check(type(target) is str and target.strip() and claim["sentence"].count(target) == 1,
                  f"{cid}/{rid} 引用片段必须在原句中唯一出现")
            why = ""
            if rid in existing:
                why = "此处已有引文"
            elif level in ("不支持", "待核验") or item["access"] in ("仅题录", "仅元数据", "未读"):
                why = "证据不足，暂不插入"
            elif level in ("部分支撑", "背景支撑") and "target" not in item:
                why = "请先标明可支撑的原句片段"
            items.append({**item, "target": target, "blocked": why})
        view.append({"id": cid, "anchor": claim["anchor"], "sentence": claim["sentence"],
                     "existing": existing, "candidates": items})
    body = {"document": data["document"], "version": data["version"], "demo": demo,
            "style": data["style"], "library": data["library"], "doc_hash": digest,
            "references": refs, "claims": view}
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
    return {**{k: pool[k] for k in ("batch", "document", "version", "doc_hash", "library", "style", "demo")},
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
    args = parser.parse_args()
    try:
        preview = args.action == "preview"
        check(args.output.suffix.lower() == (".html" if preview else ".json"), "输出扩展名错误")
        inputs = [args.pool, TEMPLATE, args.docx, getattr(args, "reply", None)]
        check(all(args.output.resolve() != p.resolve() for p in inputs if p), "输出不能覆盖输入")
        pool = snapshot(read(args.pool), args.docx)
        if preview:
            content = html(pool)
        else:
            plan = make_plan(pool, read(args.reply))
            content = json.dumps(plan, indent=2, ensure_ascii=False) + "\n"
        with args.output.open("x", encoding="utf-8") as f:
            f.write(content)
        print("batch=" + pool["batch"])
    except (ValueError, OSError, zipfile.BadZipFile) as err:
        parser.exit(1, str(err) + "\n")


if __name__ == "__main__":
    main()
