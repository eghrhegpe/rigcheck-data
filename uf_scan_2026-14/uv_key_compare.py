# -*- coding: utf-8 -*-
"""UV 岛口径横评（只读）：同一份真实件在 R1/R2/R2'/R3/R4 五种关系下各是多少岛，
面划分差在哪。配套报告：reports/uv_island_family_audit_2026-14.md。

用法：cd _rigcheck && python3 reports/uf_scan_2026-14/uv_key_compare.py
"""
import sys
import numpy as np
from collections import Counter

ROOT = "/home/user/dev/AI-3d-model-library/_rigcheck"
sys.path.insert(0, ROOT)
sys.path.insert(0, ROOT + "/" + "uv")
import uv_peek as UP
import uv_seam_metrics as M

GOLDEN = ROOT + "/baselines/src_snap/matsuri_school4_src.obj"


def corners():
    P, F, UVi, UVc = M.load_obj(GOLDEN)
    F, UVi = np.asarray(F, np.int64), np.asarray(UVi, np.int64)
    return len(F), len(P), F, UVi, UVc[UVi]


def corner_parts(keys, faces):
    par = list(range(len(keys)))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a

    first = {}
    for i, k in enumerate(keys):
        j = first.setdefault(k, i)
        if j != i:
            ra, rb = find(j), find(i)
            if ra != rb:
                par[ra] = rb
    for f in faces:
        r0 = find(f[0])
        for x in f[1:]:
            r = find(x)
            if r != r0:
                par[r] = r0
                r0 = find(r0)
    return [find(i) for i in range(len(keys))]


def face_labels(roots, k=3):
    lab, out = {}, []
    for i in range(0, len(roots), k):
        r = roots[i]
        if r not in lab:
            lab[r] = len(lab)
        out.append(lab[r])
    return out, len(lab)


def main():
    n_f, n_v, F, UVi, cu = corners()
    faces = np.arange(n_f * 3).reshape(n_f, 3).tolist()
    print(f"真实件：{n_f} 面 / {n_v} 顶点 / {len(UVi.ravel())} 角（vt 去重后)")

    def keys_r(kind):
        if kind == "R1":
            return [(int(F[i, k]), round(float(cu[i, k, 0]), 4), round(float(cu[i, k, 1]), 4))
                    for i in range(n_f) for k in range(3)]
        if kind == "R2":
            return [(round(float(cu[i, k, 0]), 4), round(float(cu[i, k, 1]), 4))
                    for i in range(n_f) for k in range(3)]
        if kind == "R2p":  # papers：每顶点单 UV（覆盖赋值），round5
            vuv = [None] * n_v
            for i in range(n_f):
                for k in range(3):
                    vuv[int(F[i, k])] = (round(float(cu[i, k, 0]), 5), round(float(cu[i, k, 1]), 5))
            kid = {}
            kidx = [0] * n_v
            for i in range(n_v):
                key = vuv[i] if vuv[i] is not None else ("unused", i)
                kidx[i] = kid.setdefault(key, len(kid))
            return [(kidx[int(F[i, k])],) for i in range(n_f) for k in range(3)]
        if kind == "R3":
            return [(int(UVi[i, k]),) for i in range(n_f) for k in range(3)]
        raise ValueError(kind)

    res = {}
    for kind in ("R1", "R2", "R2p", "R3"):
        roots = corner_parts(keys_r(kind), faces)
        lab, n = face_labels(roots)
        res[kind] = (lab, n)
        print(f"  {kind:4s} 岛数 {n}")

    # R4：面空间，键=(round5 u,v)
    fpar = list(range(n_f))

    def ff(a):
        while fpar[a] != a:
            fpar[a] = fpar[fpar[a]]
            a = fpar[a]
        return a

    seen = {}
    for fi in range(n_f):
        for k in range(3):
            key = (round(float(cu[fi, k, 0]), 5), round(float(cu[fi, k, 1]), 5))
            j = seen.setdefault(key, fi)
            ra, rb = ff(fi), ff(j)
            if ra != rb:
                fpar[ra] = rb
    print(f"  R4   岛数 {len({ff(i) for i in range(n_f)})}")

    # 本尊校验
    fv, fvt, vt, nvv, _m, _t = UP.parse_uv(GOLDEN)
    roots_peek, cnt_peek = UP.uv_island_labels(fv, fvt, vt, nvv)
    peek_lab, _ = face_labels([x[0] if x else -1 for x in roots_peek], k=1)
    print(f"  uv_peek(R1) 岛数 {cnt_peek}；与我推出的 R1 面划分相同：{peek_lab == res['R1'][0]}")

    print("\n关系两两比较（A 粗于 B 表示 A 把 B 的岛合并了）：")
    for a, b in (("R1", "R2"), ("R1", "R3"), ("R2", "R3")):
        la, lb = res[a][0], res[b][0]
        m_ab, m_ba = {}, {}
        for x, y in zip(la, lb):
            m_ab.setdefault(x, set()).add(y)
            m_ba.setdefault(y, set()).add(x)
        split_b = sum(1 for v in m_ba.values() if len(v) > 1)   # B 的岛被 A 切开
        print(f"  {a}({res[a][1]}) vs {b}({res[b][1]}): {a} 岛被 {b} 合并 {split_b} 个")

    # 机制
    uv_pos = {}
    for i in range(n_f):
        for k in range(3):
            uv_pos.setdefault((round(float(cu[i, k, 0]), 4), round(float(cu[i, k, 1]), 4)),
                              set()).add(int(F[i, k]))
    multi = [v for v in uv_pos.values() if len(v) > 1]
    print(f"\n同 UV 坐标被多个顶点共享：{len(multi)} 个位置（最多 {max((len(v) for v in multi), default=0)} 个顶点）")
    vt_dup = {}
    for i in range(n_f):
        for k in range(3):
            vt_dup.setdefault((round(float(cu[i, k, 0]), 4), round(float(cu[i, k, 1]), 4)),
                              set()).add(int(UVi[i, k]))
    print(f"同坐标但 vt 索引不同：{sum(1 for v in vt_dup.values() if len(v) > 1)} 个位置")


main()
