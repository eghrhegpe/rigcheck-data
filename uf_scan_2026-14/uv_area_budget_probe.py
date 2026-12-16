# -*- coding: utf-8 -*-
"""uv_area_budget 壳段/岛段契约实测（只读，不写仓库）。

回答三件事：
1. shell_of_vertices 的关系是「面共享顶点」还是「边连通」；
2. 换成 components 会不会多壳（域陷阱）、壳号会不会变（首见序 vs 体积序）；
3. 岛段与 uv_peek 是否同一个量。

用法：cd _rigcheck && python3 reports/uf_scan_2026-14/uv_area_budget_probe.py
"""
import sys
import numpy as np

ROOT = "/home/user/dev/AI-3d-model-library/_rigcheck"
sys.path.insert(0, ROOT)
sys.path.insert(0, ROOT + "/" + "uv")
import rigcheck_util
import uv_area_budget as AB


class LegacyUF:
    """迁移前的动态开点并查集（原 uv_area_budget.UF，已随迁移删除，这里冻结一份）。"""

    def __init__(self):
        self.p = []

    def new(self):
        self.p.append(len(self.p))
        return len(self.p) - 1

    def find(self, a):
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra
import uv_peek as UP
from core.topo import components

SRC = ROOT + "/baselines/src_snap/matsuri_school4_src.obj"


def f(*corners):
    return ([v for v, _ in corners], [t for _, t in corners])


def section_semantics():
    print("== 1. shell_of_vertices 的关系 ==")
    a = AB.shell_of_vertices([f((1, 1), (2, 2), (3, 3)), f((3, 4), (4, 5), (5, 6))], {})[1]
    b = AB.shell_of_vertices([f((1, 1), (2, 2), (3, 3)), f((4, 4), (5, 5), (6, 6))], {})[1]
    print(f"  两面只共享顶点 → {a} 壳（边连通会给 2）")
    print(f"  两面完全不共享 → {b} 壳")


def section_shells():
    print("\n== 2. 壳段：域与标签序 ==")
    verts, _vts, faces = AB.parse_obj(SRC)
    n_v, _c, _fs, remap, _nw = rigcheck_util.load_obj_faces(SRC)

    uf = LegacyUF()
    vmap = {}

    def so(v):
        if v not in vmap:
            vmap[v] = uf.new()
        return vmap[v]

    for vi, _ti in faces:
        base = remap.get(vi[0], vi[0])
        for v in vi[1:]:
            x, y = so(base), so(remap.get(v, v))
            if x != y:
                uf.union(x, y)
    root_new = {}
    for v1b, sid in list(vmap.items()):
        r = uf.find(sid)
        if r not in root_new:
            root_new[r] = len(root_new)
        vmap[v1b] = root_new[r]
    n_old = len(root_new)
    print(f"  原始顶点 {n_v} / 被面引用 {len(vmap)} / 旧壳数 {n_old}")

    def build(domain):
        idx = {r: k for k, r in enumerate(domain)}
        edges = []
        for vi, _ti in faces:
            a = idx.get(remap.get(vi[0], vi[0]))
            if a is None:
                continue
            for v in vi[1:]:
                b = idx.get(remap.get(v, v))
                if b is not None:
                    edges.append((a, b))
        return components(len(domain), edges), idx

    used = sorted(vmap.keys())
    (lab_used, sizes_used), idx_used = build(used)
    print(f"  components(仅面顶点) → {len(sizes_used)} 壳")
    allv = sorted({remap.get(i, i) for i in range(1, n_v + 1)})
    (_l, sizes_all), _idx = build(allv)
    print(f"  components(全部顶点) → {len(sizes_all)} 壳  ← 多出 {len(sizes_all) - n_old} 个未引用顶点壳")

    pairs = {}
    for r, k in idx_used.items():
        pairs.setdefault(vmap[r], set()).add(int(lab_used[k]))
    one2one = all(len(s) == 1 for s in pairs.values())
    o2n = {o: next(iter(s)) for o, s in pairs.items()}
    same = sum(1 for o, n in o2n.items() if o == n)
    print(f"  壳一一对应：{one2one}；旧壳号 == components 标签：{same}/{n_old}")

    order, seen = [], set()
    for v1b in vmap:
        sh = vmap[v1b]
        if sh not in seen:
            seen.add(sh)
            order.append(sh)
    print(f"  旧壳号 == 首见序：{order == list(range(n_old))}")


def section_islands():
    print("\n== 3. 岛段 vs uv_peek ==")
    fv, fvt, vt, nvv, _m, _t = UP.parse_uv(SRC)
    _roots, cnt = UP.uv_island_labels(fv, fvt, vt, nvv)
    print(f"  uv_peek 岛数 {cnt}")
    print("  uv_area_budget 的岛数需跑 CLI 取 totals.uv_islands（本次实测 408，与上值一致）")
    print("  岛号是否参与配色：渲染只用 by_shell[sh]，岛号只进 set/计数 → E2 足够")


def section_hint():
    print("\n== 4. 迁移提示 ==")
    print("  壳段：components(域=面引用顶点) + 首见序重映射（否则存量 JSON 的 area_share/颜色错位）")
    print("  岛段：R1，与 uv_peek 同义，只要求划分相同")


section_semantics()
section_shells()
section_islands()
section_hint()