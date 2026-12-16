"""R1 决定性实验：纯数据入口（OBJ 文本）能否逐块复现 bpy 里的 `_raw_islands`。

三条已知风险各自单独关掉：
  A. Blender 丢弃未被引用的顶点（25820 → 25817）→ 索引基准变了。用坐标映射对齐。
  B. Blender 的 UV 是 float32 → round4 可能落在不同位置（30742 个 vt 里 318 个移位）。
  C. 面内星形并的根 / 迭代顺序 → 影响 root 值，理论上不影响划分。

输出：三种口径的 key 数、岛数、分区哈希，两两是否相等。
用法：blender -b --factory-startup --python r1_bpy_probe2.py
"""
import hashlib
import json
import os
import struct
import sys
from collections import defaultdict

import bpy

TOOL = "/home/user/dev/AI-3d-model-library/_rigcheck"
OBJ = os.path.join(TOOL, "baselines/src_snap/matsuri_school4_src.obj")
sys.path.insert(0, TOOL)


def f32(x):
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def canon(partition):
    """分区 → 稳定哈希（与顺序、root 无关，只与「谁和谁在一组」有关）。"""
    blocks = sorted(tuple(sorted(b)) for b in partition)
    return hashlib.sha256(repr(blocks).encode()).hexdigest()[:16], len(blocks)


def star_partition(corner_keys):
    """按面星形并（首角为根）。corner_keys: [[k, k, k], ...] 每面一组。"""
    idx, parent = {}, []

    def node(k):
        if k not in idx:
            idx[k] = len(idx)
            parent.append(idx[k])
        return idx[k]

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for ks in corner_keys:
        ns = [node(k) for k in ks]
        r0 = find(ns[0])
        for n in ns[1:]:
            r = find(n)
            if r != r0:
                parent[r] = r0
                r0 = find(r0)
    isl = defaultdict(set)
    for k, i in idx.items():
        isl[find(i)].add(k[0])
    return list(isl.values()), len(idx)


def parse_obj(path):
    v, vt, faces = [], [], []
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("v "):
                p = line.split()
                v.append((float(p[1]), float(p[2]), float(p[3])))
            elif line.startswith("vt "):
                p = line.split()
                vt.append((float(p[1]), float(p[2])))
            elif line.startswith("f "):
                corners = []
                for tok in line.split()[1:]:
                    a = tok.split("/")
                    vi = int(a[0])
                    ti = int(a[1]) if len(a) > 1 and a[1] else None
                    corners.append((vi, ti))
                faces.append(corners)
    return v, vt, faces


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.obj_import(filepath=OBJ)
    me = [o for o in bpy.context.scene.objects if o.type == "MESH"][0].data

    from core.uv_island import _raw_islands
    ref = _raw_islands(me)
    ref_part = [set(vs) for vs in ref.values()]
    ref_hash, ref_n = canon(ref_part)

    v, vt, faces = parse_obj(OBJ)

    # A：坐标 → bpy 顶点索引（f32 对齐；同名坐标取第一个未用的）
    by_co = defaultdict(list)
    for i, co in enumerate(me.vertices):
        by_co[(f32(co.co[0]), f32(co.co[1]), f32(co.co[2]))].append(i)
    vmap, miss = {}, 0
    for i, co in enumerate(v, 1):
        cand = by_co.get((f32(co[0]), f32(co[1]), f32(co[2])))
        if cand:
            vmap[i] = cand.pop(0)
        else:
            vmap[i] = None
            miss += 1

    # 口径 1：OBJ 十进制 UV（旧夹具口径）
    k1 = []
    for corners in faces:
        row = []
        for vi, ti in corners:
            bvi = vmap[vi]
            if bvi is None or ti is None:
                continue
            u, vv = vt[ti - 1]
            row.append((bvi, round(u, 4), round(vv, 4)))
        k1.append(row)
    part1, keys1 = star_partition(k1)

    # 口径 2：UV 先过 float32（bpy 存储精度）
    k2 = []
    for corners in faces:
        row = []
        for vi, ti in corners:
            bvi = vmap[vi]
            if bvi is None or ti is None:
                continue
            u, vv = vt[ti - 1]
            row.append((bvi, round(f32(u), 4), round(f32(vv), 4)))
        k2.append(row)
    part2, keys2 = star_partition(k2)

    # 口径 3：直接读 bpy 的 uv（= 真值），但用纯 python 的并查集重算
    uv = me.uv_layers[0].data
    k3 = []
    for poly in me.polygons:
        k3.append([(me.loops[li].vertex_index, round(float(uv[li].uv[0]), 4),
                    round(float(uv[li].uv[1]), 4)) for li in poly.loop_indices])
    part3, keys3 = star_partition(k3)
    hash3, n3 = canon(part3)

    out = dict(
        unmatched_obj_vertices=miss,
        ref_islands=ref_n, ref_hash=ref_hash,
        obj_decimal=dict(keys=keys1, islands=len(part1), hash=canon(part1)[0]),
        obj_f32=dict(keys=keys2, islands=len(part2), hash=canon(part2)[0]),
        bpy_recomputed=dict(keys=keys3, islands=n3, hash=hash3),
        eq_ref_vs_obj_decimal=canon(part1)[0] == ref_hash,
        eq_ref_vs_obj_f32=canon(part2)[0] == ref_hash,
        eq_ref_vs_bpy_recomputed=hash3 == ref_hash,
    )
    print("R1PROBE2 " + json.dumps(out, ensure_ascii=False, sort_keys=True))


main()