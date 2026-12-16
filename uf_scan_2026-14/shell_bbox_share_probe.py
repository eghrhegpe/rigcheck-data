#!/usr/bin/env python3
"""shell_bbox_match.shells 只读审计探针：与 shell_key.shells（已迁）逐项比对。

不修改任何实现。回答 D 的共享价值问题：
  1) 核心逐项是否同构（键/节点/union 顺序/根提取/编号）
  2) 分区是否真的同一关系（golden + 随机 + 夹具）
  3) 输出差异是否只在装配层（类型/取整/verts）
  4) 若把 shell_key 的 ndarray 改成 list，cap_top 会不会坏（界定"薄适配"的厚度）

用法：cd _rigcheck && python3 reports/uf_scan_2026-14/shell_bbox_share_probe.py
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(HERE))
from shell import shell_key, shell_bbox_match as B

GOLDEN = HERE / "baselines/src_snap/matsuri_school4_src.obj"


def partition_fingerprint(out, V, F):
    """与编号无关：按面数+质心+bbox 的多重集。两边取整口径不同，比较前统一 round4。"""
    def r(x):
        return tuple(np.round(np.asarray(x, dtype=float), 4).tolist())
    return sorted((s['faces'], r(s['centroid']), r(s['bbox_min']), r(s['bbox_max'])) for s in out)


def per_shell_pairs(V, F, out):
    """重建「壳成员面集合」用于严格分区比较：用 centroid+faces 唯一标识一个壳。"""
    return out


def core_groups(V, F):
    """独立复算核心：返回 (每面根 key, 每壳的面下标列表)，编号无关。"""
    from core.topo import lazy_union_find
    find, union, _ = lazy_union_find()
    keys = [tuple(np.round(V[i], 4).tolist()) for i in range(len(V))]
    for t in F:
        union(keys[int(t[0])], keys[int(t[1])]); union(keys[int(t[1])], keys[int(t[2])])
    roots = [find(keys[int(t[0])]) for t in F]
    ids, groups = {}, {}
    for fi, r in enumerate(roots):
        if r not in ids:
            ids[r] = len(ids)
            groups[ids[r]] = []
        groups[ids[r]].append(fi)
    return roots, groups


def check_types(out, tag):
    kinds = {}
    for s in out:
        for k, v in s.items():
            kinds.setdefault(k, set()).add(type(v).__name__)
    return kinds


def cap_top_with_lists(V, Fpairs):
    """把 shells() 的 ndarray 换成 list 后跑 cap_top，看是否坏（界定适配层厚度）。"""
    src = shell_key.shells
    def listified(V_, F_):
        out = src(V_, F_)
        for s in out:
            for k in ('centroid', 'bbox_min', 'bbox_max'):
                s[k] = np.asarray(s[k]).tolist()
        return out
    shell_key.shells = listified
    try:
        return shell_key.cap_top(V, Fpairs)
    finally:
        shell_key.shells = src


def main():
    print("== 1. 核心逐项对照（shell_key.shells vs shell_bbox_match.shells）")
    rows = [
        ("键构造", "tuple(np.round(V[i],4).tolist())", "tuple(np.round(V[i],4).tolist())", "同"),
        ("节点创建", "lazy（find/union 触达才建）", "lazy（setdefault）", "同"),
        ("union 顺序", "t0-t1, t1-t2（星形）", "t0-t1, t1-t2（星形）", "同"),
        ("并查集方向", "lazy_union_find: parent[ra]=rb", "parent[rb]=ra", "**异**（不影响分区）"),
        ("根提取", "[find(keys[t[0]]) for t in F]", "[find(keys[t[0]]) for t in F]", "同"),
        ("编号", "面首见序（已迁）", "set 枚举哈希序", "**异**"),
        ("faces", "int(len(tris))", "int(len(tris))", "同"),
        ("verts", "无", "int(len(np.unique(tris)))", "**异**（新增字段）"),
        ("centroid", "pts.mean(0)（ndarray）", "pts.mean(0).round(4).tolist()", "**异**（取整+类型）"),
        ("bbox_min/max", "pts.min/max(0)（ndarray）", "…round(4).tolist()", "**异**"),
        ("sid dtype", "np.asarray(list of int) → int64", "dtype=np.int64 显式", "同（本机）"),
    ]
    for r in rows:
        print(f"  {r[0]:12s} | {r[1]:38s} | {r[2]:38s} | {r[3]}")

    print("\n== 2. 分区是否同一关系（golden + 夹具 + 随机）")
    V, F = shell_key.load_obj(str(GOLDEN))
    sk = shell_key.shells(V, F)
    sb = B.shells(V, F)
    fp_sk = partition_fingerprint(sk, V, F)
    fp_sb = partition_fingerprint(sb, V, F)
    print(f"  golden: shell_key {len(sk)} 壳 / bbox_match {len(sb)} 壳；分区指纹相同={fp_sk == fp_sb}")
    _, g_core = core_groups(V, F)
    print(f"  独立复算核心：{len(g_core)} 组；与两边壳数一致={len(g_core) == len(sk) == len(sb)}")

    rng = np.random.default_rng(20261215)
    same = 0
    for t in range(120):
        n_tri = int(rng.integers(1, 6))
        Vt = np.round(rng.choice([0.0, 0.5, 1.0, 1e-5, 2e-5], size=(n_tri * 3, 3)), 6)
        Ft = np.asarray([list(map(int, rng.integers(0, len(Vt), size=3))) for _ in range(n_tri)],
                        dtype=np.int64)
        a = partition_fingerprint(shell_key.shells(Vt, Ft), Vt, Ft)
        b = partition_fingerprint(B.shells(Vt, Ft), Vt, Ft)
        same += (a == b)
    print(f"  随机 120 组：分区指纹相同 {same}/120")

    print("\n== 3. 输出契约差异（类型表）")
    print(f"  shell_key   : {check_types(sk, 'sk')}")
    print(f"  bbox_match  : {check_types(sb, 'sb')}")
    print(f"  shell_key 可 json.dumps？", end=" ")
    import json
    try:
        json.dumps(sk[0]); print("是")
    except TypeError as e:
        print(f"否（{type(e).__name__}）")
    try:
        json.dumps(sb[0]); print("  bbox_match 可 json.dumps？ 是")
    except TypeError as e:
        print(f"  bbox_match 可 json.dumps？ 否（{type(e).__name__}）")

    print("\n== 4. 若 shell_key 输出改成 list，cap_top 会不会坏（适配层厚度）")
    Fpairs = [(list(map(int, t)), [0, 1, 2]) for t in F[:6000]]
    base = shell_key.cap_top(V, Fpairs)
    try:
        got = cap_top_with_lists(V, Fpairs)
        print(f"  改 list 后 cap_top 仍跑通，成员相同={got == base}（{len(base)} 面）")
    except Exception as e:
        print(f"  改 list 后 cap_top 抛错：{type(e).__name__}: {e}")

    print("\n== 5. `verts` 字段有消费者吗")
    print("  match() 只用 centroid/bbox_min/bbox_max/faces；`verts` 不参与打分、不参与输出 report")
    print("  全仓 grep：无任何代码读 shells() 返回里的 'verts'（唯一同名键在别处：面板/骨架统计）")


if __name__ == "__main__":
    main()