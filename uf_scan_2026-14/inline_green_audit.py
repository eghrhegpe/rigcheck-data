"""扫 `tests/` 里「被 testrun 判成 PASS_INLINE、但 import 期没有任何断言会跑」的文件。

背景（2026-12-15 实测）：`tests/test_uv_probe_islands.py` 第一版把断言写在 `run()` 里、由
`if __name__ == "__main__"` 调用，`testrun` 报 **PASS_INLINE=1**，直接 `python3` 跑却是
AssertionError。根因在 `testrun._judgement_counts`：
  · `_block()` 把「模块级调用本文件内的函数」和「模块级循环」都算成判据入口（为了不误判 NOTEST）；
  · 于是只要文件顶部有 `case(...)` 这类语句，`mod_n>0`；
  · 而 `mod_n>0` 且没有 `test_*` 函数时，testrun 直接 `PASS_INLINE`，**不执行任何断言**。

本脚本只读：对每个 `tests/test_*.py` 静态算两件事——
  1. testrun 会怎么判（mod_n / 有无 test_ 函数 / 有无 TestCase）；
  2. 「import 期真会跑的判据数」（只从模块级语句出发，排除 `if __name__` 块与函数体）。
两者合起来给出假绿清单。

用法：python3 reports/uf_scan_2026-14/inline_green_audit.py [--json out.json]
"""
import argparse
import ast
from pathlib import Path
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

import testrun  # noqa: E402


def _local_funcs(tree):
    return {n.name: n for n in tree.body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def _calls_in(nodes):
    out = set()
    for node in nodes:
        for sub in ast.walk(node):
            if isinstance(sub, ast.Call):
                nm = getattr(sub.func, "id", None)
                if nm:
                    out.add(nm)
    return out


def _asserts_in(nodes):
    """判据 = assert 语句 + `_MAIN_JUDGE` 名字的调用（test_topo.py 那种 ck(...) 平铺脚本）。"""
    n = 0
    for node in nodes:
        for sub in ast.walk(node):
            if isinstance(sub, ast.Assert):
                n += 1
            elif isinstance(sub, ast.Call):
                f = sub.func
                if (getattr(f, "id", "") or getattr(f, "attr", "")) in testrun._MAIN_JUDGE:
                    n += 1
    return n


def _judging_funcs(tree):
    """本文件里「真的做判定」的函数：体内有 assert / 判据名调用 / FAIL 累积 / SystemExit。

    只看 assert 会漏掉 `truth(name, cond)`、`eq(name, a, b)` 这类本地判据助手
    （test_split_audit / test_diff_mode / test_rigfit_readout 全是这种）；
    而 `_block()` 只看「调了本文件的哪个函数」，于是把只想造夹具的 `case(...)` 也算成判据入口。
    两边都粗：这里把「判据助手」定义为能产生判定后果的函数。
    """
    funcs = _local_funcs(tree)
    strong = set()
    for name, fn in funcs.items():
        hit = False
        for sub in ast.walk(fn):
            if isinstance(sub, ast.Assert):
                hit = True
            elif isinstance(sub, ast.Raise) and "SystemExit" in ast.unparse(sub):
                hit = True
            elif isinstance(sub, ast.Call):
                f = sub.func
                nm = getattr(f, "id", "") or getattr(f, "attr", "")
                if nm in testrun._MAIN_JUDGE or nm in ("exit", "sys_exit"):
                    hit = True
                if nm == "append" and getattr(getattr(f, "value", None), "id", "").upper().endswith("FAIL"):
                    hit = True
                if nm == "add" and getattr(getattr(f, "value", None), "id", "").upper().endswith("FAIL"):
                    hit = True
        if hit:
            strong.add(name)
    for _ in range(2):
        for name, fn in funcs.items():
            if name in strong:
                continue
            if any(c in strong for c in _calls_in([fn])):
                strong.add(name)
    return strong


def reachable_at_import(tree):
    """import 期真的会跑到的判据数（模块级语句 + 被它们调用的本地函数，两跳）。"""
    funcs = _local_funcs(tree)
    top = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(node, ast.If):
            try:
                src = ast.unparse(node.test)
            except Exception:                       # noqa: BLE001
                src = ""
            if "__name__" in src:                   # `if __name__ == "__main__"` 块：import 时不跑
                continue
        top.append(node)
    n = _asserts_in(top)
    judging = _judging_funcs(tree)
    n += sum(1 for c in _calls_in(top) if c in judging)
    frontier = {c for c in _calls_in(top) if c in judging}
    seen = set()
    for _ in range(2):
        seen |= frontier
        nxt = set()
        for name in frontier:
            f = funcs.get(name)
            if f is None:
                continue
            n += _asserts_in([f])
            nxt |= {c for c in _calls_in([f]) if c in funcs and c not in seen}
        frontier = nxt
    return n


def classify(path):
    tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    names = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    has_test_fn = any(n.startswith("test_") for n in names)
    has_case = any(isinstance(n, ast.ClassDef) and any(
        (getattr(b, "id", "") or getattr(b, "attr", "")) == "TestCase" for b in n.bases)
        for n in tree.body)
    mod_n, main_n = testrun._judgement_counts(path)
    reach = reachable_at_import(tree)
    if has_case:
        mode = "unittest"
    elif has_test_fn:
        mode = "pytest_fn"
    elif mod_n > 0:
        mode = "inline"
    elif main_n > 0:
        mode = "main_subprocess"
    else:
        mode = "NOTEST"
    fake_green = (mode == "inline" and reach == 0)
    return dict(file=path.name, mode=mode, mod_n=mod_n, main_n=main_n,
                reachable_judgements=reach, fake_green=fake_green)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    a = ap.parse_args()
    tdir = Path(ROOT) / "tests"
    rows = [classify(p) for p in sorted(tdir.glob("test_*.py"))]
    fake = [r for r in rows if r["fake_green"]]
    by_mode = {}
    for r in rows:
        by_mode[r["mode"]] = by_mode.get(r["mode"], 0) + 1
    print("总文件", len(rows), "| 判档", json.dumps(by_mode, ensure_ascii=False))
    print(f"假绿候选（inline 档但 import 期 0 判据）: {len(fake)}")
    for r in fake:
        print(f"  - {r['file']:52s} mod_n={r['mod_n']:4d} main_n={r['main_n']:3d} reachable=0")
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(rows, fh, ensure_ascii=False, indent=1)
        print("写入", a.json)


if __name__ == "__main__":
    main()