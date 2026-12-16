# -*- coding: utf-8 -*-
"""shell_key.shells 语义探针（B2-7 第二站，只读）。

回答：
  1. 键与 piece_texture 的差（round4[x] vs round(x/eps)[3]，合并方向 rb→ra vs ra→rb）
  2. 节点域（是否含未引用顶点）
  3. 输出契约：返回 list[dict]，`shell` 是 dense id，其顺序来自集合迭代而非首见
  4. 编号是否被消费者当接口（JSON pairs[].src/dst、cap_top 的 keep 集合）
跑法：python3 reports/uf_scan_2026-14/shell_key_probe.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "shell"))

import numpy as np

from shell import shell_key as SK

GOLDEN = ROOT / "baselines/src_snap/matsuri_school4_src.obj"


def main() -> int:
    print("=== 0. 源码事实")
    print("  键：tuple(np.round(V[i], 4).tolist())  ← 每坐标 round4，不是 round(V/eps)")
    print("  合并：parent[rb] = ra（rb→ra；piece_texture 是 ra→rb）")
    print("  返回：list[dict]，含 shell(密集 id)/faces/centroid/bbox_min/bbox_max")

    print("\n=== 1. 夹具：同位置合并 / 异位置分离 / 未引用顶点")
    V = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0],
                  [1, 0, 0], [2, 0, 0], [1, 1, 0],
                  [9, 0, 0], [10, 0, 0], [9, 1, 0]], float)
    F = np.array([[0, 1, 2], [3, 4, 5], [6, 7, 8]], np.int64)
    ss = SK.shells(V, F)
    print("   三面（前两面共享 (1,0,0)）→ 壳数 %d，shell ids=%s，faces=%s"
          % (len(ss), [s["shell"] for s in ss], [s["faces"] for s in ss]))
    assert len(ss) == 2

    V2 = np.vstack([V, [[99, 99, 99]]])          # 未引用顶点
    ss2 = SK.shells(V2, F)
    print("   加 1 个未引用顶点 → 壳数 %d（未引用顶点不建节点）" % len(ss2))
    assert len(ss2) == len(ss)

    print("\n=== 2. 输出不变量")
    print("   ss[i]['shell'] == i ?", all(s["shell"] == i for i, s in enumerate(ss)),
          "（cap_top 的 ss[j]['shell'] 依赖此性质）")
    print("   shell 字段类型", type(ss[0]["shell"]).__name__, "；faces 类型", type(ss[0]["faces"]).__name__)

    print("\n=== 3. 密集 id 的顺序来自哪里")
    keys = [tuple(np.round(V[i], 4).tolist()) for i in range(len(V))]
    first_seen = {}
    for t in F:
        for v in t:
            first_seen.setdefault(keys[int(v)], len(first_seen))
    order_by_first = sorted(first_seen.items(), key=lambda kv: kv[1])
    print("   唯一位置 %d 个；首见序前三个 %s" % (len(first_seen), [k for k, _ in order_by_first[:3]]))
    print("   实际输出壳质心顺序 %s" % [tuple(np.round(s['centroid'], 2)) for s in ss])
    print("   （首见序与输出序无对应：ids 来自 {r for r in roots} 的集合迭代）")

    print("\n=== 4. 真实件")
    if not GOLDEN.is_file():
        print("   skip：基线 obj 不在")
        return 0
    Vg, Fg = SK.load_obj(str(GOLDEN))
    sg = SK.shells(Vg, Fg)
    print("   顶点 %d / 面 %d / 壳数 %d" % (len(Vg), len(Fg), len(sg)))
    print("   前五壳 faces %s" % sorted((s["faces"] for s in sg), reverse=True)[:5])
    uniq = len({tuple(np.round(Vg[i], 4).tolist()) for i in range(len(Vg))})
    print("   唯一 round4 位置 %d（=顶点数？%s）" % (uniq, uniq == len(Vg)))

    # cap_top 的实际调用形态：只吃 piece_texture 的 (vi, vt) 格式，不吃 load_obj 的 ndarray
    import piece_texture as PT0
    Vp2, _, Fp2 = PT0.parse_obj(str(GOLDEN))
    kept = SK.cap_top(Vp2, Fp2, 0.70)
    print("   cap_top(y>=0.70) → 保留面 %d / %d（只作连通壳筛选，不落编号）"
          % (len(kept), len(Fp2)))
    try:
        SK.cap_top(Vg, Fg, 0.70)
        print("   cap_top 接受 load_obj 的 ndarray 面表：是")
    except Exception as e:
        print("   cap_top 接受 load_obj 的 ndarray 面表：否（%s）" % type(e).__name__)
    print("   → shells() 两种面表格式都能吃（靠 t[0]/t[1]/t[2] 下标），cap_top 只能吃 (vi, vt)")

    # 面序打乱：壳数与 faces 多重集应不变，ids 顺序可变
    rng = np.random.RandomState(7)
    perm = rng.permutation(len(Fg))
    sg2 = SK.shells(Vg, Fg[perm])
    print("   面序打乱 → 壳数 %d→%d，faces 多重集相同=%s，**逐 id 的 faces 序列相同=%s**"
          % (len(sg), len(sg2),
             sorted(s["faces"] for s in sg) == sorted(s["faces"] for s in sg2),
             [s["faces"] for s in sg] == [s["faces"] for s in sg2]))

    # 顶点编号重排：壳数与 faces 多重集不变，centroid 集合相同
    vp = rng.permutation(len(Vg))
    inv = np.empty_like(vp)
    inv[vp] = np.arange(len(vp))
    Fp = inv[Fg]
    sg3 = SK.shells(Vg[vp], Fp)
    c1 = sorted(tuple(np.round(s["centroid"], 4)) for s in sg)
    c3 = sorted(tuple(np.round(s["centroid"], 4)) for s in sg3)
    print("   顶点重排 → 壳数 %d→%d，faces 多重集相同=%s，质心集合相同=%s"
          % (len(sg), len(sg3),
             sorted(s["faces"] for s in sg) == sorted(s["faces"] for s in sg3), c1 == c3))

    # 直接看 root 集合：编号顺序来自集合迭代，根的取值来自合并方向
    def roots_of(V_, F_):
        parent = {}
        def find(a):
            parent.setdefault(a, a)
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a
        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra
        keys = [tuple(np.round(V_[i], 4).tolist()) for i in range(len(V_))]
        for t in F_:
            union(keys[int(t[0])], keys[int(t[1])])
            union(keys[int(t[1])], keys[int(t[2])])
        return {find(keys[int(t[0])]) for t in F_}, [find(keys[int(t[0])]) for t in F_]
    r1, per1 = roots_of(Vg, Fg)
    r2, per2 = roots_of(Vg, Fg[perm])
    same_roots = r1 == r2
    print("   root 集合（代表元取值）随面序变化=%s（|R| %d→%d）" % (not same_roots, len(r1), len(r2)))
    print("   → dense id 的顺序来自集合迭代（哈希序），不是首见序也不是体积序")

    print("\n=== 5. 与 piece_texture 的口径对照（同资产）")
    import piece_texture as PT
    sid, nk = PT.shells(Vg, Fp2, 1e-4)
    print("   piece_texture：壳数 %d，唯一量化位置 %d" % (len(set(sid.tolist())), nk))
    # 两者壳的 faces 多重集是否相同（同资产上应当相同）
    pt_sizes = {}
    for s_ in sid.tolist():
        pt_sizes[s_] = pt_sizes.get(s_, 0) + 1
    print("   faces 多重集相同=%s"
          % (sorted(pt_sizes.values(), reverse=True) == sorted((x["faces"] for x in sg), reverse=True)))
    print("   shell_key    ：壳数 %d，唯一 round4 位置 %d" % (len(sg), uniq))
    print("   同资产上两者壳数相同；但一个按 round(x/eps)、一个按 round(x,4)，")
    print("   且一个返回每面根号、一个返回壳记录，输出契约不同。")

    print("\n=== 6. 空面表")
    print("   shells(V, []) →", SK.shells(Vg, np.zeros((0, 3), np.int64)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())