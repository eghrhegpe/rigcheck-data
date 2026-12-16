#!/usr/bin/env python3
"""shell_key.shells 迁移的负向控制：证明绝对夹具与首见序断言不是死断言。

四个错误实现都必须被 `tests/test_uf_migrations.py::assert_shell_key_shells_contract` 抓出：
  M1 编号回退成哈希序（旧实现，分区正确、编号错）
  M2 星形并只留 0-1 一条边（`vertex_shared_at_t2` 会裂成 2 壳）
  M3 键改成 round(...,3)（`round4_boundary` 会并成 1 壳）
  M4 未引用顶点也分配节点（`unreferenced_vertex` 会多出空壳）

用法：cd _rigcheck && python3 reports/uf_scan_2026-14/shell_key_negctl.py
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tests"))

from core.topo import lazy_union_find
from test_uf_migrations import assert_shell_key_shells_contract
from shell import shell_key


def mutant(V, F, ndigits=4, numbering="first_seen", star=("0-1", "1-2"), alloc_all=False):
    find, union, _ = lazy_union_find()
    keys = [tuple(np.round(V[i], ndigits).tolist()) for i in range(len(V))]
    if alloc_all:
        for k in keys:
            find(k)
    for t in F:
        if "0-1" in star:
            union(keys[int(t[0])], keys[int(t[1])])
        if "1-2" in star:
            union(keys[int(t[1])], keys[int(t[2])])
    roots = [find(keys[int(t[0])]) for t in F]
    if numbering == "first_seen":
        ids = {}
        for r in roots:
            if r not in ids:
                ids[r] = len(ids)
    else:                                   # 旧：哈希序
        ids = {r: i for i, r in enumerate({r for r in roots})}
    if alloc_all:                           # 错误口径：未引用顶点也建节点并占壳号
        all_roots = sorted({find(k) for k in keys})
        ids = {r: i for i, r in enumerate(all_roots)}
    sid = np.asarray([ids[r] for r in roots])
    out = []
    for s in range(len(ids)):
        tris = F[sid == s]
        if len(tris) == 0:
            out.append({'shell': s, 'faces': 0, 'centroid': np.zeros(3),
                        'bbox_min': np.zeros(3), 'bbox_max': np.zeros(3)})
            continue
        pts = V[tris.reshape(-1)]
        out.append({'shell': s, 'faces': int(len(tris)),
                    'centroid': pts.mean(0), 'bbox_min': pts.min(0), 'bbox_max': pts.max(0)})
    return out


MUTANTS = {
    "M1_hash_order_numbering": lambda v, f: mutant(v, f, numbering="hash"),
    "M2_star_missing_edge": lambda v, f: mutant(v, f, star=("0-1",)),
    "M3_round3_key": lambda v, f: mutant(v, f, ndigits=3),
    "M4_unreferenced_allocated": lambda v, f: mutant(v, f, alloc_all=True),
}


def main():
    assert_shell_key_shells_contract(shell_key.shells)
    print("[ctl] real impl  : PASS（7 夹具 + 首见序 [3,5,1] + 分区指纹）")

    caught = 0
    for name, impl in MUTANTS.items():
        try:
            assert_shell_key_shells_contract(impl)
        except AssertionError as e:
            caught += 1
            print(f"[neg] {name:28s} → 抓出：{str(e)[:96]}")
        else:
            print(f"[!!!] {name}: 未被抓出 —— 测试有洞")
            raise SystemExit(1)
    print(f"\n负向控制：{caught}/{len(MUTANTS)} 全部被抓出；控制组通过。")


if __name__ == "__main__":
    main()