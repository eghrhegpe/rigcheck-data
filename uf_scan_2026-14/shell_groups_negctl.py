#!/usr/bin/env python3
"""shell_groups 的负向控制：证明 `assert_shell_groups_contract` 不是死断言。

三个错误实现必须被抓出：
  M1 round4 改成 round3（`round4_boundary` 两壳并成一壳）
  M2 星形并漏掉 t1-t2（`vertex_shared_at_t2` 一壳裂成两壳）
  M3 编号回退成哈希序（`first_seen_order` 的 sid 序列变）

用法：cd _rigcheck && python3 reports/uf_scan_2026-14/shell_groups_negctl.py
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tests"))

from core.topo import lazy_union_find
from test_uf_migrations import assert_shell_groups_contract
from shell.shell_groups import groups


def mutant(V, F, ndigits=4, star=("0-1", "1-2"), numbering="first_seen"):
    find, union, _ = lazy_union_find()
    keys = [tuple(np.round(V[i], ndigits).tolist()) for i in range(len(V))]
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
    else:
        ids = {r: i for i, r in enumerate({r for r in roots})}
    sid = np.asarray([ids[r] for r in roots], dtype=np.int64)
    return sid, len(ids)


MUTANTS = {
    "M1_round3_key": lambda v, f: mutant(v, f, ndigits=3),
    "M2_star_missing_edge": lambda v, f: mutant(v, f, star=("0-1",)),
    "M3_hash_order_numbering": lambda v, f: mutant(v, f, numbering="hash"),
}


def main():
    assert_shell_groups_contract(groups)
    print("[ctl] real impl  : PASS（7 夹具的 n + 逐面 sid + dtype/shape）")

    caught = 0
    for name, impl in MUTANTS.items():
        try:
            assert_shell_groups_contract(impl)
        except AssertionError as e:
            caught += 1
            print(f"[neg] {name:24s} → 抓出：{str(e)[:96]}")
        else:
            print(f"[!!!] {name}: 未被抓出 —— 测试有洞")
            raise SystemExit(1)
    print(f"\n负向控制：{caught}/{len(MUTANTS)} 全部被抓出；控制组通过。")


if __name__ == "__main__":
    main()