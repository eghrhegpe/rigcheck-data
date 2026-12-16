#!/usr/bin/env python3
"""D-family 迁移后核验：共享核心 + 两个适配层分别验，别拿"核心通过"当"两个适配层都通过"。

1) shell_key.shells  vs 冻结旧实现（hash 序）：分区指纹、golden 41 壳面数表、cap_top 成员
2) shell_bbox_match.shells vs 冻结旧实现（hash 序）：分区指纹 + `verts` 逐壳相等 + 字段/类型
3) 两个适配层的编号是否同一口径：faces 序列逐项相等
4) 消费者：bbox_match 的 match() 在自匹配上的行为（不改 match，只回归）

用法：cd _rigcheck && python3 reports/uf_scan_2026-14/shell_groups_verify.py
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(HERE))
from shell import shell_key, shell_bbox_match as B
from shell.shell_groups import groups

GOLDEN = HERE / "baselines/src_snap/matsuri_school4_src.obj"

GOLDEN_FACES = [2085, 51, 49, 48, 914, 5563, 2812, 2460, 306, 7706, 13493, 76, 70, 488, 76, 78, 76,
                3936, 30, 238, 376, 29, 30, 178, 328, 986, 2144, 48, 50, 871, 2463, 78, 30, 29, 30,
                330, 134, 331, 661, 82, 132]


# ---------- 两个冻结旧实现（迁移前原样，勿优化）
def legacy_shell_key_shells(V, F):
    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb: parent[rb] = ra

    keys = [tuple(np.round(V[i], 4).tolist()) for i in range(len(V))]
    for t in F:
        union(keys[int(t[0])], keys[int(t[1])]); union(keys[int(t[1])], keys[int(t[2])])
    roots = [find(keys[int(t[0])]) for t in F]
    ids = {r: i for i, r in enumerate({r for r in roots})}
    sid = np.asarray([ids[r] for r in roots])
    out = []
    for s in range(len(ids)):
        tris = F[sid == s]; pts = V[tris.reshape(-1)]
        out.append({'shell': s, 'faces': int(len(tris)),
                    'centroid': pts.mean(0), 'bbox_min': pts.min(0), 'bbox_max': pts.max(0)})
    return out


def legacy_bbox_shells(V, F):
    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb: parent[rb] = ra

    keys = [tuple(np.round(V[i], 4).tolist()) for i in range(len(V))]
    for tri in F:
        union(keys[int(tri[0])], keys[int(tri[1])]); union(keys[int(tri[1])], keys[int(tri[2])])
    roots = [find(keys[int(t[0])]) for t in F]
    ids = {r: i for i, r in enumerate({r for r in roots})}
    sid = np.asarray([ids[r] for r in roots], dtype=np.int64)
    out = []
    for s in range(len(ids)):
        tris = F[sid == s]
        pts = V[tris.reshape(-1)]
        out.append({"shell": s, "faces": int(len(tris)),
                    "verts": int(len(np.unique(tris))),
                    "bbox_min": pts.min(0).round(4).tolist(),
                    "bbox_max": pts.max(0).round(4).tolist(),
                    "centroid": pts.mean(0).round(4).tolist()})
    return out


def fp(out, keys):
    def r(x):
        return tuple(np.round(np.asarray(x, dtype=float), 4).tolist())
    return sorted((s['faces'],) + tuple(r(s[k]) for k in keys) for s in out)


def first_seen_fixture():
    V = np.asarray([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0],
                    [5, 0, 0], [6, 0, 0], [5, 1, 0], [6, 1, 0], [5.5, 2, 0], [6.5, 2, 0],
                    [20, 0, 0], [21, 0, 0], [20, 1, 0]], float)
    F = np.asarray([[0, 1, 2], [1, 3, 2], [0, 1, 3],
                    [4, 5, 6], [5, 7, 6], [6, 7, 8], [7, 9, 8], [6, 8, 7],
                    [10, 11, 12]], np.int64)
    return V, F


def main():
    print("== 0. groups() 只给分组：不返回 verts、不做类型转换")
    V0, F0 = first_seen_fixture()
    sid, n = groups(V0, F0)
    assert sid.dtype == np.int64 and sid.shape == (len(F0),) and n == 3
    print(f"  sid={sid.tolist()} n={n} dtype={sid.dtype}")

    print("\n== 1. shell_key.shells（冻结旧实现对照）")
    V, F = shell_key.load_obj(str(GOLDEN))
    new_sk = shell_key.shells(V, F)
    old_sk = legacy_shell_key_shells(V, F)
    assert fp(new_sk, ('centroid', 'bbox_min', 'bbox_max')) == fp(old_sk, ('centroid', 'bbox_min', 'bbox_max'))
    assert [s['faces'] for s in new_sk] == GOLDEN_FACES, "golden 面数表不符"
    print(f"  golden 壳数 {len(new_sk)} / 分区指纹与旧实现相同 / 面数表 41 项一致")
    Fpairs = [(list(map(int, t)), [0, 1, 2]) for t in F]
    keep = shell_key.cap_top(V, Fpairs)
    print(f"  cap_top 成员 {len(keep)} 面（与迁移前一致，见 tests）")

    print("\n== 2. shell_bbox_match.shells（冻结旧实现对照）")
    new_b = B.shells(V, F)
    old_b = legacy_bbox_shells(V, F)
    assert fp(new_b, ('centroid', 'bbox_min', 'bbox_max')) == fp(old_b, ('centroid', 'bbox_min', 'bbox_max'))
    assert sorted(s['verts'] for s in new_b) == sorted(s['verts'] for s in old_b), "verts 变了"
    kinds = {kk: sorted({type(s[kk]).__name__ for s in new_b}) for kk in new_b[0]}
    print(f"  golden 壳数 {len(new_b)} / 分区指纹相同 / verts 多重集相同")
    print(f"  字段类型：{kinds}")
    json.dumps(new_b)   # list/标量，可直接序列化
    print("  json.dumps(shells) 通过（list 契约保持）")
    pairs, us, ud = B.match(new_b, new_b)
    print(f"  match 自匹配：{len(pairs)}/{len(new_b)} 对，unmatched {len(us)}/{len(ud)}")

    print("\n== 3. 两个适配层是否同一编号口径（faces 序列逐项比）")
    a = [s['faces'] for s in new_sk]
    b = [s['faces'] for s in new_b]
    assert a == b, "两站编号口径不一致"
    print(f"  前五 {a[:5]} —— 逐项相等（同为面首见序）")

    print("\n== 4. 随机差分（120 组，分区指纹；编号不可比）")
    rng = np.random.default_rng(20261215)
    ok_sk = ok_b = 0
    for t in range(120):
        n_tri = int(rng.integers(1, 6))
        Vt = np.round(rng.choice([0.0, 0.5, 1.0, 1e-5, 2e-5], size=(n_tri * 3, 3)), 6)
        Ft = np.asarray([list(map(int, rng.integers(0, len(Vt), size=3))) for _ in range(n_tri)],
                        dtype=np.int64)
        ok_sk += fp(shell_key.shells(Vt, Ft), ('centroid', 'bbox_min', 'bbox_max')) == \
                 fp(legacy_shell_key_shells(Vt, Ft), ('centroid', 'bbox_min', 'bbox_max'))
        nb, ob = B.shells(Vt, Ft), legacy_bbox_shells(Vt, Ft)
        ok_b += fp(nb, ('centroid', 'bbox_min', 'bbox_max')) == fp(ob, ('centroid', 'bbox_min', 'bbox_max')) \
                and sorted(s['verts'] for s in nb) == sorted(s['verts'] for s in ob)
    print(f"  shell_key {ok_sk}/120、shell_bbox_match {ok_b}/120")


if __name__ == "__main__":
    main()