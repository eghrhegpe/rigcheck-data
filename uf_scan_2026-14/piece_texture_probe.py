# -*- coding: utf-8 -*-
"""piece_texture.shells 语义探针（B2-7 第一站，只读，不改生产实现）。

回答四件事：
  1. 键到底是什么（量化位置？含 UV/材质？）
  2. 连通关系是"同键等价类"还是"边传递闭包"，两者是否等价
  3. 第二返回值 `len(d)` 是不是壳数（怀疑不是）
  4. 根号是否稳定 / 是否被消费者当编号用
跑法：python3 reports/uf_scan_2026-14/piece_texture_probe.py
"""
import sys
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))

import numpy as np

import piece_texture as PT
from core.objfile import parse_obj

GOLDEN = HERE.parent.parent / "baselines/src_snap/matsuri_school4_src.obj"


def part(sid, idx=None):
    """把 per-face 根号折成**与编号无关**的划分：{根号: 面下标集合} 的规范形。

    不能折成"首见序 dense id"再比——换了面序首见序就变，会把等价分区误判成不同。
    """
    idx = list(range(len(sid))) if idx is None else idx
    groups = {}
    for i, s in zip(idx, sid.tolist()):
        groups.setdefault(s, set()).add(i)
    return sorted(tuple(sorted(g)) for g in groups.values())


def main() -> int:
    print("=== 0. 源码事实复核")
    key_src = "np.round(V / eps).astype(np.int64)"
    print("  键表达式：", key_src, "（eps 默认 1e-4，可由 --eps 改）")
    print("  输出：per-face 根号数组 + len(d)（唯一量化位置数）")

    print("\n=== 1. 夹具：同键合并 / 异键分离 / 传递闭包")
    V = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0],      # 第一片，x 从 0 起
                  [1, 0, 0], [2, 0, 0], [1, 1, 0],      # 第二片，与第一片共享 (1,0,0)
                  [9, 0, 0], [10, 0, 0], [9, 1, 0]], float)  # 第三片，完全不相接
    F = [([0, 1, 2], []), ([3, 4, 5], []), ([6, 7, 8], [])]
    sid, nk = PT.shells(V, F)
    print("  共享一个量化位置的两片 + 一片孤立 → sid=%s n_keys=%d（9 顶点 8 个唯一位置）" % (sid.tolist(), nk))
    assert len(set(sid.tolist())) == 2, "应为 2 壳（前两片合并、第三片独立）"
    assert nk == 8, "n_keys 应是 8 个唯一位置（9 个顶点里 (1,0,0) 重复一次）"

    # 传递性：A 与 B 同位置、B 与 C 同位置 → A、C 必须同壳（键相等是等价关系）
    V2 = np.array([[0, 0, 0], [0, 0, 0], [0, 0, 0]], float)
    F2 = [([0, 1, 2], [])]
    V3 = np.array([[0, 0, 0], [0, 0, 0], [0, 0, 0],
                   [0, 0, 0], [0, 0, 0], [0, 0, 0]], float)
    F3 = [([0, 1, 2], []), ([3, 4, 5], [])]
    print("  两片位置全同 → 壳数", len(set(PT.shells(V3, F3)[0].tolist())))
    assert len(set(PT.shells(V3, F3)[0].tolist())) == 1

    print("\n=== 2. 量化边界：round(V/eps) 与 round(V,4) 不是同一个函数")
    probes = [0.00005, 0.00015, 0.00025, 0.00035, 1.23455, 2.5e-5]
    for x in probes:
        a = int(np.round(np.array([x]) / 1e-4)[0])
        b = round(x, 4)
        print("   x=%-9s round(x/1e-4)=%-7d round(x,4)=%s  差=%s"
              % (x, a, b, "是" if abs(a * 1e-4 - b) > 1e-12 else "否"))

    print("\n=== 3. 未引用顶点进不进两个返回值")
    V4 = np.vstack([V, [[99, 99, 99]]])          # 多一个不被任何面引用的顶点
    sid4, nk4 = PT.shells(V4, F)
    print("   加 1 个未引用顶点：n_keys %d → %d，壳数 %d → %d"
          % (nk, nk4, len(set(sid.tolist())), len(set(sid4.tolist()))))
    assert nk4 == nk + 1, "n_keys 计入未引用顶点（它不是壳数）"
    assert len(set(sid4.tolist())) == len(set(sid.tolist())), "壳数不受未引用顶点影响"

    print("\n=== 3b. 退化面与重复面")
    Vd = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], float)
    sd1, _ = PT.shells(Vd, [([0, 0, 1], [])])          # 面内重复顶点
    sd2, _ = PT.shells(Vd, [([0, 1, 2], []), ([0, 1, 2], [])])  # 同一面写两遍
    sd3, _ = PT.shells(Vd, [([0], [])])                # 单顶点"面"
    print("   面内重复顶点 [0,0,1] → 壳数 %d" % len(set(sd1.tolist())))
    print("   同一面重复两遍 → 壳数 %d（幂等）" % len(set(sd2.tolist())))
    print("   单顶点面 [0] → 壳数 %d" % len(set(sd3.tolist())))

    print("\n=== 4. 空面表")
    sid5, nk5 = PT.shells(V, [])
    print("   F=[] → sid.shape=%s n_keys=%d" % (sid5.shape, nk5))

    print("\n=== 5. 真实件：壳数 / 根号稳定性")
    if not GOLDEN.is_file():
        print("   skip：基线 obj 不在")
        return 0
    Vg, _, Fg = parse_obj(str(GOLDEN))
    sid, nk = PT.shells(Vg, Fg)
    sizes = {}
    for s in sid.tolist():
        sizes[s] = sizes.get(s, 0) + 1
    top = sorted(sizes.items(), key=lambda kv: -kv[1])[:5]
    print("   顶点 %d / 面 %d / 唯一量化位置 %d / 壳数 %d"
          % (len(Vg), len(Fg), nk, len(sizes)))
    print("   前五壳（根号=面数）", top)
    print("   根号取值范围 [%d, %d]，是 0..n_keys-1 的位置 id，不是壳序号"
          % (min(sizes), max(sizes)))

    # 面序打乱：分区必须不变，根号会变
    base_part = part(sid)
    random.seed(11)
    order = list(range(len(Fg)))
    random.shuffle(order)
    Fs = [Fg[i] for i in order]
    sid2, nk2 = PT.shells(Vg, Fs)
    ok_part = part(sid2, order) == base_part
    raw_same = np.array_equal(sid2, np.array([sid[i] for i in order]))
    print("   面序打乱后：分区不变=%s，根号逐位相同=%s，n_keys 相同=%s"
          % (ok_part, raw_same, nk2 == nk))

    # 顶点顺序打乱（等价于重排 key 分配顺序）：分区不变，根号整体变形
    perm = np.arange(len(Vg))
    np.random.RandomState(5).shuffle(perm)
    inv = np.empty_like(perm)
    inv[perm] = np.arange(len(perm))
    Vp = Vg[perm]
    Fp = [(list(map(int, inv[np.array(vi)])), vt) for vi, vt in Fg]
    sid3, nk3 = PT.shells(Vp, Fp)
    print("   顶点序号打乱后：分区不变=%s，根号最大 %d（原 %d），n_keys=%d"
          % (part(sid3) == base_part, max(set(sid3.tolist())), max(sizes), nk3))
    raw_same3 = np.array_equal(sid3, sid)
    print("   顶点序号打乱后根号逐位相同=%s（根号=位置 id，重排必然整体变形）" % raw_same3)

    print("\n=== 6. eps 改变会改变壳数（键空间不是固定的）")
    for eps in (1e-3, 1e-4, 1e-5):
        s_e, _ = PT.shells(Vg, Fg, eps)
        print("   eps=%-8s 壳数=%d" % (eps, len(set(s_e.tolist()))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())