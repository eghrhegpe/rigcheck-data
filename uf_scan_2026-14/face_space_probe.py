#!/usr/bin/env python3
"""面空间连通关系盘点 + bowties 改写可行性复现（只读）。

两件事：
  1. 面空间「共享边连通」到底有几处实现、口径是否一致。
     golden 实测：全重数 62 壳 / 只走 2 面边 158 壳，非流形边 327 条。
  2. uv_topology.bowties 若改用一次全局 components 是否等价、代价多少。

用法：cd _rigcheck && python3 reports/uf_scan_2026-14/face_space_probe.py
"""
import os
import random
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "uv"))

from core.topo import components, nonmanifold_edges          # noqa: E402
import uv_seam_metrics as M                                   # noqa: E402
import uv_topology as UT                                      # noqa: E402

GOLDEN = os.path.join(ROOT, "baselines", "src_snap", "matsuri_school4_src.obj")


def face_edge_buckets(vi):
    ef = {}
    for fi, (a, b, c) in enumerate(vi.tolist()):
        for u, v in ((a, b), (b, c), (c, a)):
            if u > v:
                u, v = v, u
            ef.setdefault((u, v), []).append(fi)
    return ef


def shells_by(ef, nf, manifold_only=False):
    pairs = [(s[0], j) for e, s in ef.items()
             if (not manifold_only or len(s) == 2) for j in s[1:]]
    labels, _ = components(nf, pairs)
    return len(set(labels.tolist()))


def bowties_global(vi):
    """一次全局 components 版本的 bowties：节点 = (顶点, 面) 关联对。"""
    inc, neb = {}, {}
    for fi in range(len(vi)):
        a, b, c = int(vi[fi, 0]), int(vi[fi, 1]), int(vi[fi, 2])
        for x, y in ((a, b), (b, c), (c, a)):
            for u, w in ((x, y), (y, x)):
                inc.setdefault(u, []).append(fi)
                neb.setdefault(u, {}).setdefault(w, []).append(fi)
    off, n = {}, 0
    for v, lst in inc.items():
        off[v] = n
        n += len(lst)
    pos = {}
    for v, lst in inc.items():
        seen = set()
        for i, f in enumerate(lst):
            if f not in seen:
                seen.add(f)
                pos[(v, f)] = off[v] + i
    pairs = []
    for v, d in neb.items():
        for nb, lst in d.items():
            uniq = []
            for f in lst:
                if f not in uniq:
                    uniq.append(f)
            p0 = pos[(v, uniq[0])]
            for f in uniq[1:]:
                pairs.append((p0, pos[(v, f)]))
    labels, _ = components(n, pairs)
    out = []
    for v, lst in inc.items():
        k = len({int(labels[pos[(v, f)]]) for f in lst})
        if k > 1:
            out.append((v, k))
    return out


def main():
    _, F, _, _ = M.load_obj(GOLDEN)
    vi = np.array(F, dtype=np.int64).reshape(len(F), 3)
    ef = face_edge_buckets(vi)

    print("== 面空间口径")
    print("  非流形边(>=3 面)      :", len(nonmanifold_edges(vi)))
    print("  边界边(1 面)          :", sum(1 for s in ef.values() if len(s) == 1))
    print("  全重数全并（本模块口径）:", shells_by(ef, len(vi)), "壳")
    print("  只走 2 面边（trimesh 口径）:", shells_by(ef, len(vi), True), "壳")
    print("  face_shells()          :", len(UT.face_shells(vi, ef)), "壳")

    print("== bowties 改写可行性")
    t0 = time.time(); old = UT.bowties(vi); t1 = time.time()
    new = bowties_global(vi); t2 = time.time()
    print("  旧（每点局部并查）: %d 个，%.2fs" % (len(old), t1 - t0))
    print("  新（一次全局）    : %d 个，%.2fs" % (len(new), t2 - t1))
    print("  逐位相同          :", old == new)
    print("  k 分布            :", {k: sum(1 for _, kk in old if kk == k)
                                  for k in sorted({kk for _, kk in old})})

    rng = random.Random(7)
    bad = 0
    for _ in range(400):
        nv, nf = rng.randint(1, 8), rng.randint(0, 12)
        small = np.array([[rng.randrange(nv) for _ in range(3)] for _ in range(nf)],
                         dtype=np.int64).reshape(nf, 3)
        if UT.bowties(small) != bowties_global(small):
            bad += 1
    print("  随机 400 例差异    :", bad)


if __name__ == "__main__":
    main()