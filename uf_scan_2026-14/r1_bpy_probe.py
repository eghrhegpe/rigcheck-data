"""R1 层 1+2 探针：在真实 Blender 里跑 `core.uv_island._raw_islands`，只读。

回答三件事（不迁移、不改实现）：
  1. 输入结构：Blender 导入器给出的 顶点/面/角/UV 数与 OBJ 纯 python 解析是否一致。
  2. 原函数执行：`_raw_islands` 在真实 bpy mesh 上的读数（岛数 / key 数 / 岛大小）。
  3. 契约陷阱：float32 存储是否会让 `round(u, 4)` 落在不同的第 5 位上。

用法：blender -b --factory-startup --python r1_bpy_probe.py
"""
import hashlib
import json
import os
import struct
import sys

import bpy
import numpy as np

TOOL = "/home/user/dev/AI-3d-model-library/_rigcheck"
OBJ = os.path.join(TOOL, "baselines/src_snap/matsuri_school4_src.obj")
sys.path.insert(0, TOOL)

OUT = {}


def f32(x):
    """float32 往返（Blender 的存储精度）。"""
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def obj_counts(path):
    """纯 python 侧读数：v / vt / f 与逐面角数分布，用于和 bpy 对照。"""
    nv = nvt = nf = 0
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("v "):
                nv += 1
            elif line.startswith("vt "):
                nvt += 1
            elif line.startswith("f "):
                nf += 1
    return nv, nvt, nf


def round4_boundary_shift(path):
    """vt 文本 → round4(十进制) 与 round4(float32(十进制)) 的差集大小。

    这是 R1 的输入契约风险：Blender 存 float32，OBJ 存十进制文本。
    若两者在第 4 位小数上判出不同的键，纯数据夹具就替代不了真实 bpy 输入。
    """
    diff = 0
    total = 0
    examples = []
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if not line.startswith("vt "):
                continue
            parts = line.split()
            u_dec, v_dec = float(parts[1]), float(parts[2])
            u32, v32 = f32(u_dec), f32(v_dec)
            total += 1
            if (round(u_dec, 4), round(v_dec, 4)) != (round(u32, 4), round(v32, 4)):
                diff += 1
                if len(examples) < 5:
                    examples.append((u_dec, u32, v_dec, v32))
    return total, diff, examples


def main():
    nv_o, nvt_o, nf_o = obj_counts(OBJ)
    OUT["obj_counts"] = dict(v=nv_o, vt=nvt_o, f=nf_o)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.obj_import(filepath=OBJ)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    OUT["imported_objects"] = [o.name for o in meshes]
    me = meshes[0].data

    n_loops = len(me.loops)
    n_polys = len(me.polygons)
    n_verts = len(me.vertices)
    OUT["bpy_counts"] = dict(verts=n_verts, edges=len(me.edges), polygons=n_polys,
                             loops=n_loops, uv_layers=len(me.uv_layers))

    uv = me.uv_layers[0].data if me.uv_layers else None
    OUT["uv"] = dict(
        name=(me.uv_layers[0].name if me.uv_layers else None),
        dtype=type(uv[0].uv[0]).__name__ if uv else None,
        n=len(uv) if uv else 0,
    )

    # 逐面角数分布：Blender 是否保留四边形（这正是 GEO-001 的输入前提）
    from collections import Counter
    OUT["face_corner_hist"] = dict(Counter(len(p.loop_indices) for p in me.polygons))
    # loop_indices 是否连续且升序（顺序契约的一条可测事实）
    contiguous = all(
        list(p.loop_indices) == list(range(p.loop_indices[0], p.loop_indices[0] + len(p.loop_indices)))
        for p in me.polygons
    )
    OUT["loop_indices_contiguous"] = contiguous

    # uv 值的 float32 一致性：Blender 给的就是 float32 的 double 化
    sample = [float(uv[i].uv[0]) for i in range(0, len(uv), max(1, len(uv) // 20000))][:20000]
    OUT["uv_float32_roundtrip_equal"] = all(f32(x) == x for x in sample)

    # 层 2：真实执行原函数
    from core.uv_island import _raw_islands
    isl = _raw_islands(me)
    sizes = sorted((len(vs) for vs in isl.values()), reverse=True)
    OUT["raw_islands"] = dict(
        islands=len(isl), keys=sum(1 for _ in isl), island_sizes_top5=sizes[:5],
        vertices_in_islands=sum(sizes),
    )

    # key 数：复刻 key 规则再数一遍，交叉核对（只读）
    key = set()
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            key.add((vi, round(float(uv[li].uv[0]), 4), round(float(uv[li].uv[1]), 4)))
    OUT["key_count_recomputed"] = len(key)
    multi = Counter()
    for vs in isl.values():
        for v in vs:
            multi[v] += 1
    OUT["verts_in_multiple_islands"] = sum(1 for c in multi.values() if c > 1)
    OUT["max_islands_per_vertex"] = max(multi.values()) if multi else 0

    # 层 1 的契约陷阱：float32 vs 十进制 的 round4 差集
    total, diff, examples = round4_boundary_shift(OBJ)
    OUT["round4_float32_shift"] = dict(vt_total=total, shifted=diff,
                                       examples=[list(map(float, e)) for e in examples])

    print("R1PROBE " + json.dumps(OUT, ensure_ascii=False, sort_keys=True))


main()