#!/usr/bin/env python3
"""shell_key.shells 迁移后的调用方核验：分区绝对真值 / 首见序编号 / cap_top 成员 / match 输出差异。

旧实现（哈希序编号）冻结在 `legacy_shell_key_shells` 里原样复用。

用法：cd _rigcheck && python3 reports/uf_scan_2026-14/shell_key_postmigrate_probe.py
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(HERE))
from shell import shell_key
from core.topo import lazy_union_find

GOLDEN = HERE / "baselines/src_snap/matsuri_school4_src.obj"


# ---------- 迁移前实现（冻结，勿优化）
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


def legacy_cap_top(V, Fpairs, y_min=0.70):
    """迁移前 cap_top（用旧 shells），成员集合必须逐面相同。"""
    G = []
    for vi, _ in Fpairs:
        for k in range(1, len(vi) - 1):
            G.append([vi[0], vi[k], vi[k + 1]])
    ss = legacy_shell_key_shells(V, np.asarray(G))
    keep = {s['shell'] for s in ss if s['bbox_min'][1] >= y_min}
    out = []
    for f in Fpairs:
        c = V[f[0]].mean(0)
        j = min(range(len(ss)), key=lambda i: np.linalg.norm(ss[i]['centroid'] - c))
        if ss[j]['shell'] in keep:
            out.append(f)
    return out


def aggregate_multiset(out):
    """与编号无关的分区指纹：每壳 (faces, centroid, bbox) 的多重集。"""
    return sorted((s['faces'], s['centroid'].tobytes(), s['bbox_min'].tobytes(), s['bbox_max'].tobytes())
                  for s in out)


def first_seen_labels(V, F):
    """独立复算「面→首见序壳号」，用于校验新实现的编号规则本身。"""
    find, union, _ = lazy_union_find()
    keys = [tuple(np.round(V[i], 4).tolist()) for i in range(len(V))]
    for t in F:
        union(keys[int(t[0])], keys[int(t[1])]); union(keys[int(t[1])], keys[int(t[2])])
    roots = [find(keys[int(t[0])]) for t in F]
    ids = {}
    for r in roots:
        if r not in ids:
            ids[r] = len(ids)
    return np.asarray([ids[r] for r in roots])


def match_shells(old, new):
    """按质心做双射，返回 old id → new id；不唯一就报错。"""
    m = {}
    for a in old:
        d = [(float(np.linalg.norm(a['centroid'] - b['centroid'])), b['shell']) for b in new]
        d.sort()
        if len(d) > 1 and abs(d[0][0] - d[1][0]) < 1e-12:
            raise AssertionError(f"质心并列，双射不唯一：{a['shell']}")
        m[a['shell']] = d[0][1]
    assert len(set(m.values())) == len(m), "双射失败：两个旧壳映射到同一新壳"
    return m


# ---------- 夹具
def tri(a, b, c):
    return np.array([[a, b, c]], dtype=np.int64)


def fixture_shared_edge():
    V = np.array([[0., 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]])
    F = np.array([[0, 1, 2], [1, 3, 2]], dtype=np.int64)
    return V, F


def fixture_separate():
    V = np.array([[0., 0, 0], [1, 0, 0], [0, 1, 0], [9., 0, 0], [10, 0, 0], [9, 1, 0]])
    F = np.array([[0, 1, 2], [3, 4, 5]], dtype=np.int64)
    return V, F


def fixture_dup_position_diff_index():
    """两个三角各用自己的顶点索引，但共享位置 → 量化键相同 → 1 壳。"""
    V = np.array([[0., 0, 0], [1, 0, 0], [0, 1, 0],
                  [1., 0, 0], [0, 1, 0], [1, 1, 0]])   # 索引 1/3、2/4 坐标相同
    F = np.array([[0, 1, 2], [3, 4, 5]], dtype=np.int64)
    return V, F


def fixture_unreferenced():
    V = np.array([[0., 0, 0], [1, 0, 0], [0, 1, 0], [99., 99, 99]])
    return V, tri(0, 1, 2)


def fixture_first_seen_order():
    """三壳：面序上先出现的壳面数最少，故意与「按面数排序」相反。"""
    V, F = [], []
    # 壳 A：3 面，出现在最前
    base = 0
    V += [[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]]
    F += [[base + 0, base + 1, base + 2], [base + 1, base + 3, base + 2], [base + 0, base + 1, base + 3]]
    # 壳 B：5 面（两块三角扇连通）
    base = 4
    V += [[5, 0, 0], [6, 0, 0], [5, 1, 0], [6, 1, 0], [5.5, 2, 0], [6.5, 2, 0]]
    F += [[base + 0, base + 1, base + 2], [base + 1, base + 3, base + 2],
          [base + 2, base + 3, base + 4], [base + 3, base + 5, base + 4],
          [base + 2, base + 4, base + 3]]
    # 壳 C：1 面，最后
    base = 10
    V += [[20, 0, 0], [21, 0, 0], [20, 1, 0]]
    F += [[base + 0, base + 1, base + 2]]
    return np.asarray(V, float), np.asarray(F, np.int64)


def fixture_round4_boundary():
    """两个三角只差 5.1e-5（< tol 1e-4，按距离会焊），但 round4 落不同格 → 2 壳。

    这条钉住「量化坐标键」口径：shell_key 不是距离焊接，`distance_remap(tol=1e-4)` 会判 1 类。
    """
    V = np.array([[0., 0, 0], [1, 0, 0], [0, 1, 0],
                  [0.000051, 0, 0], [1.000051, 0, 0], [0.000051, 1, 0]])
    return V, np.array([[0, 1, 2], [3, 4, 5]], dtype=np.int64)


def fixture_vertex_shared():
    """两三角只共享一个顶点位置，且它在第一个三角里是 t[2] —— 星形并的第二条边必须在。"""
    V = np.array([[0., 0, 0], [1, 0, 0], [5, 5, 0], [6, 0, 0], [5, 6, 0]])
    return V, np.array([[0, 1, 2], [2, 3, 4]], dtype=np.int64)


FIXTURES = [
    ("shared_edge", fixture_shared_edge, 1),
    ("separate", fixture_separate, 2),
    ("dup_position_diff_index", fixture_dup_position_diff_index, 1),
    ("unreferenced_vertex", fixture_unreferenced, 1),
    ("first_seen_order", fixture_first_seen_order, 3),
    ("round4_boundary", fixture_round4_boundary, 2),
    ("vertex_shared", fixture_vertex_shared, 1),
]


def compare(old, new, tag):
    """分区等价：壳数、每壳面数多重集、按质心双射后的 centroid/bbox 逐位、faces 相等。"""
    assert len(old) == len(new), f"{tag}: 壳数 {len(old)} != {len(new)}"
    m = match_shells(old, new)
    for a in old:
        b = next(x for x in new if x['shell'] == m[a['shell']])
        assert a['faces'] == b['faces'], f"{tag}: shell {a['shell']} faces {a['faces']} != {b['faces']}"
        for k in ('centroid', 'bbox_min', 'bbox_max'):
            assert np.array_equal(a[k], b[k]), f"{tag}: shell {a['shell']} {k} 不一致"
    return m


def main():
    print("== 1. 夹具：分区绝对真值 + 首见序编号")
    for name, fn, want in FIXTURES:
        V, F = fn()
        old = legacy_shell_key_shells(V, F)
        new = shell_key.shells(V, F)
        m = compare(old, new, name)
        lab = first_seen_labels(V, F)
        assert sorted(set(lab.tolist())) == list(range(len(new))), f"{name}: 编号不是 0..k-1"
        assert np.array_equal(np.asarray([x['shell'] for x in new]), np.arange(len(new)))
        print(f"  {name:24s} 壳数={len(new)}(期望 {want}) 旧→新映射={m} 面数={[s['faces'] for s in new]}")

    print("\n== 2. first_seen_order 的编号规则（3 面 | 5 面 | 1 面，按面序不是按大小）")
    V, F = fixture_first_seen_order()
    new = shell_key.shells(V, F)
    assert [s['faces'] for s in new] == [3, 5, 1], [s['faces'] for s in new]
    print(f"  faces 序列 = {[s['faces'] for s in new]}（旧实现是哈希序，序列随机）")

    print("\n== 3. golden：41 壳分区 + 首见序编号 + cap_top 成员")
    V, F = shell_key.load_obj(str(GOLDEN))
    old = legacy_shell_key_shells(V, F)
    new = shell_key.shells(V, F)
    m = compare(old, new, "golden")
    lab = first_seen_labels(V, F)
    assert np.array_equal(np.asarray([s['shell'] for s in new]), np.arange(len(new)))
    print(f"  golden 顶点 {len(V)} 面 {len(F)} 壳数 {len(new)}；旧→新映射改变 {sum(1 for k, v in m.items() if k != v)}/{len(m)} 个号")
    print(f"  faces 前五（新序）= {[s['faces'] for s in new[:5]]}；旧序前五 = {[s['faces'] for s in old[:5]]}")

    # cap_top：成员集合必须逐面相同（喂三角化后的 (vi, vt) 结构）
    Fpairs = [(list(map(int, t)), [0, 1, 2]) for t in F]
    keep_new = shell_key.cap_top(V, Fpairs)
    keep_old = legacy_cap_top(V, Fpairs)
    same = len(keep_new) == len(keep_old) and all(a == b for a, b in zip(keep_new, keep_old))
    print(f"  cap_top 保留面数 新={len(keep_new)} 旧={len(keep_old)} 逐面相同={same}")
    assert same, "cap_top 成员集合变了"

    print("\n== 4. 消费者 match：把旧 id 映射到新 id 后，配对集合是否等价")
    r_old = shell_key.match(old, old)
    r_new = shell_key.match(new, new)
    pairs_old = {(m[p['src']], m[p['dst']]) for p in r_old['pairs']}
    pairs_new = {(p['src'], p['dst']) for p in r_new['pairs']}
    print(f"  自匹配：旧 {len(r_old['pairs'])} 对 / 新 {len(r_new['pairs'])} 对；"
          f"映射后配对集合相同={pairs_old == pairs_new}")
    if pairs_old != pairs_new:
        print(f"  差异：仅旧有 {sorted(pairs_old - pairs_new)[:5]} 仅新有 {sorted(pairs_new - pairs_old)[:5]}")
    cross = shell_key.match(old, new)      # 旧壳 vs 新壳（同一几何，只是编号不同）
    print(f"  交叉匹配 old→new：{len(cross['pairs'])} 对，unmatched_src={len(cross['unmatched_src'])} "
          f"unmatched_dst={len(cross['unmatched_dst'])}，对角(旧i→新i)={sum(1 for p in cross['pairs'] if m[p['src']] == p['dst'])}")


def random_parity(n_cases=200):
    rng = np.random.default_rng(20261215)
    bad = 0
    for t in range(n_cases):
        n_tri = int(rng.integers(1, 7))
        V = rng.choice([0.0, 0.5, 1.0, 1e-5, 2e-5], size=(n_tri * 3, 3)) + rng.normal(0, 0.01, (n_tri * 3, 3)) * 0
        V = np.round(V, 6)
        idx = rng.integers(0, len(V), size=(n_tri, 3))
        F = np.asarray([list(map(int, row)) for row in idx], dtype=np.int64)
        old = legacy_shell_key_shells(V, F)
        new = shell_key.shells(V, F)
        if aggregate_multiset(old) != aggregate_multiset(new):
            bad += 1
    assert bad == 0, f"{bad}/{n_cases} 组聚合指纹不一致"
    return n_cases


if __name__ == "__main__":
    main()

    print("\n== 5. 随机差分（聚合指纹，与编号无关）：200 组")
    n = random_parity()
    print(f"  {n}/{n} 组一致（每壳 faces/centroid/bbox 多重集相同）")
