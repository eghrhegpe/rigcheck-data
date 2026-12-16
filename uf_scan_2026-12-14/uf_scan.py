# -*- coding: utf-8 -*-
"""B2-SCAN：全仓拓扑实现发现性扫描（只读，不改生产代码）

口径比 UF_GATE 的窄判据宽两档，目的是**召回**而不是判定：
  W1 窄：while Subscript[v] != v（同索引自比）——UF_GATE 用这一档
  W2 宽：while 里 Subscript 与 Name/Subscript 比较（不同名也收）
  W3 无 while：函数内对同一 base 的 Subscript 赋值 ≥2 次，且 base 名像 parent/par/uf/root
  G  分组：函数内出现 `X[find(...)]` / `X[ root(...) ]`（先找根再当键）
  L  词法：par[/parent[/union_find/components( 关键词（只召回，不判定）
排除：tests/ archive/ reports/ legacy/ __pycache__
"""
import ast, json, os, re, sys
from collections import OrderedDict

ROOT = os.environ.get("UF_SCAN_ROOT", "/home/user/dev/AI-3d-model-library/_rigcheck")
SKIP_DIRS = {"tests", "archive", "reports", "legacy", "__pycache__", "testdata",
             "fixtures", "templates", "node_modules"}
EXTS = (".py",)

def func_path(fn):
    return ".".join(fn)

def walk_defs(tree):
    """→ [(qualname, node)]，含嵌套。"""
    out = []
    def rec(node, stack):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out.append((".".join(stack + [ch.name]), ch))
                rec(ch, stack + [ch.name])
            else:
                rec(ch, stack)
    rec(tree, [])
    return out

def is_sub(node, base=None):
    if not isinstance(node, ast.Subscript):
        return False
    if base is None:
        return True
    return isinstance(node.value, ast.Name) and node.value.id == base

def w1(test):
    if not isinstance(test, ast.Compare) or len(test.ops) != 1:
        return False
    if not isinstance(test.ops[0], ast.NotEq):
        return False
    for sub, other in ((test.left, test.comparators[0]),
                       (test.comparators[0], test.left)):
        if (is_sub(sub) and isinstance(sub.slice, ast.Name)
                and isinstance(other, ast.Name) and sub.slice.id == other.id
                and not (isinstance(sub.value, ast.Name) and sub.value.id == other.id)):
            return True
    return False

def w2(test):
    if not isinstance(test, ast.Compare) or len(test.ops) != 1:
        return False
    if not isinstance(test.ops[0], ast.NotEq):
        return False
    a, b = test.left, test.comparators[0]
    return is_sub(a) or is_sub(b)

def w3(node):
    """函数内对同一 base 的 Subscript 赋值 ≥2 次，base 名像父指针数组。→ [(base, n)]"""
    names = {}
    lines = {}
    for x in ast.walk(node):
        if isinstance(x, ast.Assign):
            for t in x.targets:
                if is_sub(t) and isinstance(t.value, ast.Name):
                    k = t.value.id
                    names[k] = names.get(k, 0) + 1
                    lines.setdefault(k, t.lineno)
    bases = {"par", "parent", "parents", "uf", "ufs"}
    return [(k, names[k], lines[k]) for k in names
            if names[k] >= 2 and k.lower() in bases]

def grouping(node):
    """`out[find(i)]` 形态：Subscript 的键是 Name 调用的 find/root/uf_*。"""
    for x in ast.walk(node):
        if isinstance(x, ast.Subscript) and isinstance(x.slice, ast.Call):
            f = x.slice.func
            nm = f.id if isinstance(f, ast.Name) else getattr(f, "attr", "")
            if re.search(r"find|root|uf_", nm or "", re.I):
                return True
    return False

LEX = re.compile(r"par\[|parent\[|union_find|components\(|islands\(|shells\(", re.I)

def classify(text):
    t = text
    def has(*pats):
        return any(p.search(t) for p in pats)
    if has(re.compile(r"uv_layer|\.loops|uv_lay|loop\["), re.compile(r"face_verts|faces")):
        return "uv-corner 或 face"
    if has(re.compile(r"round\(|int\(.*\*1000|\* ?1e5|quant")):
        return "quantized"
    if has(re.compile(r"bm\.edges|bmesh")):
        return "vertex/bmesh-edge"
    if has(re.compile(r"\.edges")):
        return "vertex/mesh-edge"
    if has(re.compile(r"faces")):
        return "vertex/face-shared"
    return "unknown"

def main(write_dir):
    ledger = json.load(open(os.path.join(ROOT, "topo_uf_sites.json"), encoding="utf-8"))
    notes = ledger["notes"]
    site_keys = {"%s::%s" % (s["site"], s["func"]) for s in ledger["sites"]}
    files, jsfiles = [], []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            if fn.endswith(EXTS) and fn != "ufdiscover.py":
                files.append(os.path.relpath(os.path.join(dirpath, fn), ROOT))
            elif fn.endswith((".js", ".mjs")):
                jsfiles.append(os.path.relpath(os.path.join(dirpath, fn), ROOT))
    cands = []
    parse_fail = []
    for rel in sorted(files):
        try:
            src = open(os.path.join(ROOT, rel), encoding="utf-8").read()
            tree = ast.parse(src)
        except Exception as e:
            parse_fail.append({"file": rel, "err": "%s: %s" % (type(e).__name__, e)})
            continue
        defs = walk_defs(tree)
        def has_match(d):
            return any(isinstance(x, ast.While) and (w1(x.test) or w2(x.test))
                       for x in ast.walk(d))
        def is_owner(qual, fn):
            """只给「自己持有 while」的最内层 def 记名，外层不重复吃子函数。"""
            return not any(has_match(ch) for nm, ch in defs
                           if nm.startswith(qual + ".") and nm != qual)
        for qual, fn in defs:
            if not is_owner(qual, fn):
                continue
            crit = []
            whiles = [x for x in ast.walk(fn) if isinstance(x, ast.While)]
            if any(w1(x.test) for x in whiles):
                crit.append("W1")
            if any(w2(x.test) for x in whiles):
                crit.append("W2")
            w3hits = w3(fn)
            if w3hits:
                crit.append("W3")
            ghit = grouping(fn)
            if ghit:
                crit.append("G")
            if not crit and not LEX.search(src.splitlines()[fn.lineno-1] if fn.lineno else ""):
                # 词法层只对函数首行做轻量召回，避免整文件命中把噪声灌满
                pass
            if not crit:
                continue
            key = "%s::%s" % (rel, qual)
            n = notes.get(key, {})
            status = n.get("status")
            if key in site_keys:
                bucket = "registered-" + (status or "?")
            elif status == "migrated":
                bucket = "history-migrated(实现已不在)"
            elif status:
                bucket = "note-orphan-" + status
            else:
                bucket = "NEW-UNREGISTERED"
            seg = ast.get_source_segment(src, fn) or ""
            uses_canon = bool(re.search(r"uf_find|uf_union|UnionFind|components_map\(|components\(",
                                        seg))
            if uses_canon and bucket == "NEW-UNREGISTERED":
                bucket = "uses-canonical-primitive"
            cands.append(OrderedDict(
                file=rel, func=qual, line=fn.lineno, criteria=crit,
                relation_guess=classify(seg), bucket=bucket,
                note_space=n.get("key_space"), note_status=status,
                triggers={"W3": w3hits or None,
                          "G": (ghit or None) and next((ast.unparse(x.slice) for x in ast.walk(fn)
                              if isinstance(x, ast.Subscript) and isinstance(x.slice, ast.Call)
                              and re.search(r"find|root|uf_", ast.unparse(x.slice), re.I)), "?")},
                evidence=seg.strip().splitlines()[1][:100] if len(seg.strip().splitlines())>1 else ""))
    # ── 非 Python（JS/MJS）：只能文件级召回，浏览器里没有 core.topo
    for rel in sorted(jsfiles):
        if "/vendor/" in rel:
            continue
        src = open(os.path.join(ROOT, rel), encoding="utf-8", errors="replace").read()
        if len(re.findall(r"parent\[", src)) >= 2 and re.search(r"find\s*\(", src):
            cands.append(OrderedDict(
                file=rel, func="(file-level)", line=1, criteria=["JS-LEX"],
                relation_guess="非 Python（前端）", bucket="NEW-UNREGISTERED",
                note_space=None, note_status=None,
                triggers={"W3": None, "G": "parent[ x%d" % len(re.findall(r"parent\[", src))},
                canonical_call=False, evidence="js parent[] union-find"))
    # 词法层：整文件级命中（只作召回索引，不进 candidates 判定）
    lex = []
    for rel in files:
        src = open(os.path.join(ROOT, rel), encoding="utf-8").read()
        hits = [(i+1, l.strip()[:90]) for i, l in enumerate(src.splitlines())
                if LEX.search(l)]
        if hits:
            lex.append({"file": rel, "n": len(hits), "top": hits[:3]})
    out = OrderedDict(
        generated_from="git working tree (只读扫描，未改任何生产代码)",
        files_scanned=len(files), parse_fail=parse_fail,
        criteria={"W1": "窄：同索引自比（UF_GATE 口径）",
                  "W2": "宽：while 里 Subscript 与 Name/Subscript 比较",
                  "W3": "无 while：parent 类数组 Subscript 赋值 ≥2",
                  "G": "分组：X[find(i)] 形态"},
        candidates=cands, lexical=lex)
    os.makedirs(write_dir, exist_ok=True)
    json.dump(out, open(os.path.join(write_dir, "uf_candidates.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    new = [c for c in cands if c["bucket"] == "NEW-UNREGISTERED"]
    buckets = {}
    for c in cands:
        buckets[c["bucket"]] = buckets.get(c["bucket"], 0) + 1
    diff = OrderedDict(scanned_files=len(files),
                       candidates=len(cands), buckets=buckets,
                       new_unregistered=new,
                       parse_fail=parse_fail,
                       ledger_sites=len(ledger["sites"]),
                       ledger_site_keys=sorted(site_keys),
                       notes_orphans=[k for k in sorted(notes) if k not in site_keys
                                      and notes[k].get("status") != "migrated"])
    json.dump(diff, open(os.path.join(write_dir, "uf_inventory_diff.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps({"candidates": len(cands), "buckets": buckets,
                      "new": [c["file"] + "::" + c["func"] for c in new],
                      "parse_fail": len(parse_fail)}, ensure_ascii=False, indent=1))
    return cands

if __name__ == "__main__":
    main(sys.argv[1])
