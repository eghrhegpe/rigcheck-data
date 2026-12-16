# -*- coding: utf-8 -*-
"""R1 验证入口探针（2026-12-15）：无 bpy 时能复现什么、不能复现什么。

三件事：
1. 从 OBJ 构造「逐面逐角 (vertex_index, round4 u, round4 v)」序列，算结构指纹——
   这就是审计基线：只要输入序列相同，`_raw_islands` 的结果（含它的编号顺序）就相同。
2. 用 `uv_peek.uv_island_labels`（纯数据入口）在 golden 上量岛数，并与
   `_raw_islands` 的逐行复刻版（shim，不是模块本身）比划分。
3. 注意 `_raw_islands` 的输出把 key 折成**顶点集合**，不同岛可以共享同一顶点
   （缝上被切开的顶点）——所以它输出的不是顶点划分，是 key 划分的投影。

用法：python3 reports/uf_scan_2026-14/uv_island_entry_probe.py [obj]
"""
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]          # _rigcheck/
sys.path.insert(0, str(ROOT))


def parse_obj(path):
    """→ (V, VT, fv0, ft0, fv1, ft1)。

    fv0/ft0 是 0-based（喂 `_raw_islands` 复刻版，对应 bpy 的 vertex_index）；
    fv1/ft1 保留 OBJ 原始 1-based/负索引（喂 `uv_peek`，它的 norm() 按 1-based 归一）。
    两套索引必须分开：uv_peek 吃 0-based 的 0 号顶点会被 norm 成 n（越界），
    实测会少 1 岛。
    """
    V, VT = [], []
    fv, ft = [], []
    fv_raw, ft_raw = [], []
    with open(path, encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            if line.startswith("v "):
                V.append(tuple(float(x) for x in line.split()[1:4]))
            elif line.startswith("vt "):
                VT.append(tuple(float(x) for x in line.split()[1:3]))
            elif line.startswith("f "):
                vs, ts = [], []          # 0-based，喂复刻版
                vs_r, ts_r = [], []      # OBJ 原值（含负数），喂 uv_peek
                for tok in line.split()[1:]:
                    a = tok.split("/")
                    vi = int(a[0])
                    ti = int(a[1]) if len(a) > 1 and a[1] else None
                    vs.append(vi - 1 if vi > 0 else len(V) + vi)
                    vs_r.append(vi)
                    if ti is not None:
                        ts.append(ti - 1 if ti > 0 else len(VT) + ti)
                        ts_r.append(ti)
                    else:
                        ts.append(None)
                        ts_r.append(None)
                # 三角化（与其它 loader 同口径：扇形）
                for k in range(1, len(vs) - 1):
                    fv.append([vs[0], vs[k], vs[k + 1]])
                    ft.append([ts[0], ts[k], ts[k + 1]])
                for k in range(1, len(vs) - 1):     # 原值三角化：uv_peek 按面序对齐
                    fv_raw.append([vs_r[0], vs_r[k], vs_r[k + 1]])
                    ft_raw.append([ts_r[0], ts_r[k], ts_r[k + 1]])
    return V, VT, fv, ft, fv_raw, ft_raw


def corner_sequence(fv, ft, vt):
    """逐面逐角的规范序列：[(vi, round4 u, round4 v)…]，顺序原样保留。"""
    seq = []
    for vs, ts in zip(fv, ft):
        row = []
        for vi, ti in zip(vs, ts):
            if ti is None or not (0 <= ti < len(vt)):
                row.append((vi, None))
            else:
                u, v = vt[ti]
                row.append((vi, round(u, 4), round(v, 4)))
        seq.append(tuple(row))
    return seq


def fingerprint(seq, n_v, n_vt):
    h = hashlib.sha256()
    h.update(b"r1|%d|%d|" % (n_v, n_vt))
    for row in seq:
        h.update(b"%d:" % len(row))
        for c in row:
            h.update(repr(c).encode() + b"|")
    return h.hexdigest()


def shim_raw_islands(seq):
    """`core/uv_island._raw_islands` 的逐行复刻（去 bpy 化，不改原模块）。"""
    key, parent = {}, []

    def kof(vi, u, v):
        k = (vi, u, v)                       # 原实现已在调用处 round(…,4)
        if k not in key:
            key[k] = len(key)
        return key[k]

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for row in seq:
        ks = [kof(*c) for c in row]
        if len(parent) < len(key):
            parent.extend(range(len(parent), len(key)))
        r0 = None
        for k in ks:
            r = find(k)
            if r0 is None:
                r0 = r
            elif r != r0:
                parent[r] = r0
                r0 = find(r0)
    if len(parent) < len(key):
        parent.extend(range(len(parent), len(key)))
    isl = {}
    for k, i in key.items():
        isl.setdefault(find(i), set()).add(k[0])
    return isl, parent, find, key


def main(argv):
    obj = argv[1] if len(argv) > 1 else str(ROOT / "baselines/src_snap/matsuri_school4_src.obj")
    V, VT, fv, ft, fv_raw, ft_raw = parse_obj(obj)
    seq = corner_sequence(fv, ft, VT)
    fp = fingerprint(seq, len(V), len(VT))
    print("obj            %s" % Path(obj).name)
    print("n_v / n_vt / n_faces  %d / %d / %d" % (len(V), len(VT), len(seq)))
    print("结构指纹 sha256  %s" % fp)

    from uv import uv_peek
    # uv_peek 要 1-based/负索引原文；它内部会三角化前先跳过角数<3 的面
    roots, cnt = uv_peek.uv_island_labels(fv_raw, ft_raw, VT, len(V))
    print("uv_peek 岛数     %d（纯数据入口）" % cnt)

    isl, parent, find, key = shim_raw_islands(seq)
    print("_raw_islands 复刻 岛数 %d / key 数 %d" % (len(isl), len(key)))

    # 划分比较：两边都归到 key 集合（不是顶点集合），逐块比
    mine = {}
    for k, i in key.items():
        mine.setdefault(find(i), set()).add(k)
    theirs = {}
    for fi, row in enumerate(roots):
        for c, r in enumerate(row or []):
            theirs.setdefault(r, set()).add(seq[fi][c])
    pa = {frozenset(v) for v in mine.values()}
    pb = {frozenset(v) for v in theirs.values()}
    print("两份实现划分相同  %s（块数 %d / %d，对称差 %d / %d）"
          % (pa == pb, len(pa), len(pb), len(pa - pb), len(pb - pa)))

    # 顶点共享：R1 输出是 key 划分投影到顶点，允许重叠
    vcount = {}
    for vs in isl.values():
        for v in vs:
            vcount[v] = vcount.get(v, 0) + 1
    multi = [v for v, c in vcount.items() if c > 1]
    print("顶点被多于一个岛引用 %d 个（最大引用次数 %d）"
          % (len(multi), max(vcount.values()) if vcount else 0))
    sizes = sorted((len(s) for s in isl.values()), reverse=True)[:5]
    print("岛大小前五     %s" % sizes)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))