# -*- coding: utf-8 -*-
"""shell_bbox_match 语义探针（B2-7 第三站，只读）。

四问：候选关系 / 非传递 / 匹配策略 / 输出身份。外加两个实测性质：无阈值、score≠距离。
跑法：python3 reports/uf_scan_2026-14/shell_bbox_probe.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "shell"))

import numpy as np

from shell import shell_bbox_match as B
from shell import shell_key as SK

GOLDEN = ROOT / "baselines/src_snap/matsuri_school4_src.obj"
CUBE_F = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5],
                   [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6],
                   [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]], np.int64)


def cube(center, size=1.0):
    c = np.asarray(center, float)
    h = size / 2.0
    v = np.array([[x, y, z] for x in (-h, h) for y in (-h, h) for z in (-h, h)], float) + c
    return v, CUBE_F.copy()


def scene(pieces):
    """pieces: [(center, size), …] → 一个大 V/F，每块一个壳。"""
    V, F, off = [], [], 0
    for c, s in pieces:
        v, f = cube(c, s)
        V.append(v)
        F.append(f + off)
        off += len(v)
    return np.vstack(V), np.vstack(F)


def show(tag, pairs, us, ud):
    print("   %s → pairs=%s" % (tag, [(p["src"], p["dst"], p["centroid_dist"], p["score"]) for p in pairs]))
    print("      unmatched_src=%s unmatched_dst=%s" % (us, ud))


def main() -> int:
    print("=== 0. 源码事实")
    print("  shells()：round4 + rb→ra（与 shell_key.shells 同键同向，第三份副本）")
    print("  match()：穷举 n×m 全部组合 → 按 score 升序 → 贪心一对一占用")
    print("  score = dist/diag(src) + 0.5*(1-IoU) + 0.2*(1-面数比)；diag 只取 src")

    print("\n=== 1. 有没有阈值？（2 src vs 1 dst，含一块在 1000 远处）")
    V, F = scene([((0, 0, 0), 1.0), ((1000, 0, 0), 1.0)])
    ss = B.shells(V, F)
    Vd, Fd = scene([((0, 0, 0), 1.0)])
    ds = B.shells(Vd, Fd)
    show("src 两块（0 与 1000）vs dst 一块（0）", *B.match(ss, ds))
    print("   → 无任何距离/IoU 阈值：只要计数不同，必然凑满 min(n,m) 对")

    print("\n=== 2. 非传递：A(0) C(0.18) vs B(0.09)，A-B 与 C-B 等距")
    V, F = scene([((0, 0, 0), 0.2), ((0.18, 0, 0), 0.2)])
    Vd, Fd = scene([((0.09, 0, 0), 0.2)])
    show("2 src vs 1 dst", *B.match(B.shells(V, F), B.shells(Vd, Fd)))
    print("   → 旧实现里不存在「A-B 成立」这种布尔关系，因此也无所谓传递性；")
    print("     它只有一个全局得分序 + 一对一占用，等分时按插入序（i 小者先）决胜")

    print("\n=== 3. 一对多：1 src 同时靠近 2 dst")
    V, F = scene([((0, 0, 0), 1.0)])
    Vd, Fd = scene([((0.01, 0, 0), 1.0), ((0.02, 0, 0), 1.0)])
    show("1 src vs 2 dst", *B.match(B.shells(V, F), B.shells(Vd, Fd)))
    print("   → 一对一硬约束：更近的那对接上，另一个 dst 进 unmatched_dst（不是「合并」信号）")

    print("\n=== 4. 多对一：2 src 同时靠近 1 dst")
    V, F = scene([((0, 0, 0), 1.0), ((0.01, 0, 0), 1.0)])
    Vd, Fd = scene([((0, 0, 0), 1.0)])
    show("2 src vs 1 dst", *B.match(B.shells(V, F), B.shells(Vd, Fd)))

    print("\n=== 5. score 序 ≠ 距离序：远处更像的那块会赢")
    # dst：大立方体 at 0（size 10）；src：小块 at 0.5（近但 IoU/面数比都差）vs 同样大小 at 3.0
    V, F = scene([((0.5, 0, 0), 0.2), ((3.0, 0, 0), 10.0)])
    Vd, Fd = scene([((0, 0, 0), 10.0)])
    ss, ds = B.shells(V, F), B.shells(Vd, Fd)
    by_dist = sorted(((float(np.linalg.norm(np.asarray(a["centroid"]) - np.asarray(b["centroid"]))), i)
                      for i, a in enumerate(ss) for b in ds))
    show("近但不像 vs 远但一样", *B.match(ss, ds))
    print("   距离序（近→远）%s" % [(round(d, 2), i) for d, i in by_dist])
    print("   → 选中的是距离更远的那块：score 里 IoU 与面数比的权重压过了距离项")

    print("\n=== 6. 归一化不对称：交换 src/dst")
    V, F = scene([((0, 0, 0), 0.2)])
    Vd, Fd = scene([((0.5, 0, 0), 10.0)])
    a, b = B.shells(V, F), B.shells(Vd, Fd)
    show("match(小, 大)", *B.match(a, b))
    show("match(大, 小)", *B.match(b, a))
    print("   → 同几何、交换方向后 score 不同（diag 只取 src 的 bbox 对角线）")

    print("\n=== 7. 真实件")
    if not GOLDEN.is_file():
        print("   skip：基线 obj 不在")
        return 0
    Vg, Fg = B.load_obj(str(GOLDEN))
    sg = B.shells(Vg, Fg)
    sgk = SK.shells(Vg, Fg)
    print("   bbox 版 shells：壳数 %d，faces 前五 %s" % (len(sg), sorted((s["faces"] for s in sg), reverse=True)[:5]))
    print("   shell_key 版 ：壳数 %d，faces 前五 %s" % (len(sgk), sorted((s["faces"] for s in sgk), reverse=True)[:5]))
    print("   faces 多重集相同=%s（多出的 verts 字段只有 bbox 版有）"
          % (sorted(s["faces"] for s in sg) == sorted(s["faces"] for s in sgk)))
    pairs, us, ud = B.match(sg, sg)
    print("   自己配自己：matched=%d，最大质心距 %.4f，src==dst 的对数 %d/%d"
          % (len(pairs), max(p["centroid_dist"] for p in pairs),
             sum(1 for p in pairs if p["src"] == p["dst"]), len(pairs)))
    print("   （src==dst 全对，因为两边编号来自同一份根的集合迭代序）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())