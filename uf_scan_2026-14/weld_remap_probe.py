# -*- coding: utf-8 -*-
"""weld_remap.distance_remap 语义探针（B2-7 第四站，只读）。

要回答一个问题：它是等价类连通分量、纯键分桶，还是带冲突策略的映射求解？
外加：根号身份、顺序依赖、阈值边界、O(n²) 代价。
跑法：python3 reports/uf_scan_2026-14/weld_remap_probe.py
"""
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))

import math

from weld_remap import distance_remap, round4_remap

GOLDEN = ROOT / "baselines/src_snap/matsuri_school4_src.obj"


def P(label, verts, tol):
    remap, n = distance_remap(verts, tol)
    print("   %-42s remap=%-22s 类数=%d" % (label, remap, n))
    return remap, n


def main() -> int:
    print("=== 0. 源码事实")
    print("  节点：顶点下标 0..n-1（不是量化键、不是空间桶）")
    print("  边：**穷举全部 i<j**，squared distance <= tol² 即 union（O(n²)）")
    print("  无候选评分、无一对一约束、无占用集合、无 tie-break → 只有 union")
    print("  输出：(remap = 每点 find(i), 类数)；根号是**顶点下标**，随合并顺序变")

    print("\n=== 1. 非传递关系 → 传递闭包（A-B 近、B-C 近、A-C 远）")
    verts = [(0.0, 0, 0), (0.06, 0, 0), (0.12, 0, 0)]
    remap, n = P("A(0) B(0.06) C(0.12)，tol=0.1", verts, 0.1)
    print("      A-C 距离 0.12 > tol=0.1，但三者仍在同一类 → **按设计做传递闭包**")
    assert n == 1

    print("\n=== 2/3. 多对一 / 一对多：没有'竞争'这回事")
    verts = [(0.0, 0, 0), (0.05, 0, 0), (-0.05, 0, 0)]
    remap, n = P("两点都靠近第三点（0.05 / -0.05，tol=0.1）", verts, 0.1)
    print("      无占用集合：三点同类（对比 shell_bbox_match 会一对一抢占）")
    assert n == 1

    print("\n=== 4. 等距候选：不存在决胜规则")
    verts = [(-0.05, 0, 0), (0.0, 0, 0), (0.05, 0, 0)]
    P("左右等距 0.05，tol=0.1", verts, 0.1)
    print("      等距直接合并，不需要也不会使用 tie-break")

    print("\n=== 5. 遍历顺序：分区不变，根号变")
    verts = [(0.0, 0, 0), (0.06, 0, 0), (5.0, 0, 0), (5.06, 0, 0)]
    r1, n1 = P("原始序", verts, 0.1)
    r2, n2 = P("倒序", list(reversed(verts)), 0.1)
    print("      类数相同=%s；根号相同=%s（倒序后根号整体换代表元）" % (n1 == n2, r1 == list(reversed(r2))))
    part1 = sorted([i for i in range(len(verts)) if r1[i] == r1[0]])
    print("      第一类成员（原始序根号 %d）=%s" % (r1[0], part1))

    print("\n=== 6. 阈值边界")
    P("距离恰好 = tol（0 与 0.1，tol=0.1）→ <= 合并", [(0.0, 0, 0), (0.1, 0, 0)], 0.1)
    P("距离略超 tol（0 与 0.1+1e-9）", [(0.0, 0, 0), (0.1 + 1e-9, 0, 0)], 0.1)
    P("tol=0 完全重合两点", [(0.0, 0, 0), (0.0, 0, 0)], 0.0)
    P("tol=0 相差 1e-12", [(0.0, 0, 0), (1e-12, 0, 0)], 0.0)
    P("空输入", [], 0.1)
    P("单点", [(0.0, 0, 0)], 0.1)
    P("含 NaN", [(0.0, 0, 0), (float("nan"), 0, 0)], 0.1)
    P("含 inf", [(0.0, 0, 0), (float("inf"), 0, 0)], 0.1)
    P("两点都 inf", [(float("inf"), 0, 0), (float("inf"), 0, 0)], 0.1)
    print("      → NaN 与 inf 不参与任何比较（NaN 比较恒 False），静默各自成类")

    print("\n=== 7. 与 round4_remap 的分歧（同输入不同口径）")
    case = [(0.000049, 0, 0), (0.000051, 0, 0)]
    print("   跨量化格但距离 2e-6：round4=%d 类，distance(tol=1e-4)=%d 类"
          % (round4_remap(case)[1], distance_remap(case, 1e-4)[1]))

    print("\n=== 8. O(n²) 实测（决定它能不能进生产）")
    for n in (200, 500, 1000, 2000):
        vs = [(i * 1e-3, (i * 37 % 100) * 1e-3, (i * 91 % 100) * 1e-3) for i in range(n)]
        t = time.time()
        _, cnt = distance_remap(vs, 1e-2)
        print("   n=%-5d %.2fs（类数 %d）" % (n, time.time() - t, cnt))

    print("\n=== 9. 真实件抽样（全量 25,820 点 O(n²)=3.3 亿对，本机不跑）")
    if not GOLDEN.is_file():
        print("   skip：基线 obj 不在")
        return 0
    vs = []
    with open(GOLDEN, encoding="utf-8") as fh:
        for ln in fh:
            if ln.startswith("v "):
                vs.append(tuple(float(x) for x in ln.split()[1:4]))
    print("   顶点 %d；取前 3000 点做距离焊（tol=1e-4）" % len(vs))
    sub = vs[:3000]
    t = time.time()
    _, cnt = distance_remap(sub, 1e-4)
    print("   3000 点 %.2fs → %d 类" % (time.time() - t, cnt))
    r4, n4 = round4_remap(sub)
    print("   同一子集 round4 口径 → %d 类（两者在真实资产上是否同数：%s）" % (n4, cnt == n4))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())