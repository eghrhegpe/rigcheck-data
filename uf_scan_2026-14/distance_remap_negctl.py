#!/usr/bin/env python3
"""distance_remap 迁移的负向控制：证明新测试不是死断言。

三个错误实现都必须被 `tests/test_uf_migrations.py` 的夹具抓出：
  M1 根方向翻转（root_of_a=False）—— 分区相同、remap 整片变
  M2 阈值改成严格小于（< 而非 <=）—— 恰好等于 tol 的对不再合并
  M3 过滤非有限坐标（把含 NaN/inf 的顶点剔出节点域）—— remap 长度短一截

用法（只读，不改仓库文件）：
  cd _rigcheck && python3 reports/uf_scan_2026-14/distance_remap_negctl.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tests"))

from core.topo import UnionFind
from test_uf_migrations import assert_distance_remap_contract, DISTANCE_CASES, _legacy_distance_remap
from weld_remap import distance_remap as real


def _loop(verts, tol, uf=None, root_of_a=True, strict=False, finite_filter=False):
    n = len(verts)
    if finite_filter:
        keep = [i for i, v in enumerate(verts)
                if all(isinstance(c, (int, float)) and c == c and abs(c) != float("inf") for c in v)]
        verts = [verts[i] for i in keep]
        n = len(verts)
    uf = uf or UnionFind(n, root_of_a=root_of_a)
    tol2 = tol * tol
    for i in range(n):
        for j in range(i + 1, n):
            dx = verts[i][0] - verts[j][0]
            dy = verts[i][1] - verts[j][1]
            dz = verts[i][2] - verts[j][2]
            d2 = dx * dx + dy * dy + dz * dz
            if (d2 < tol2) if strict else (d2 <= tol2):
                uf.union(i, j)
    remap = [uf.find(i) for i in range(n)]
    return remap, len(set(remap))


MUTANTS = {
    "M1_root_flipped": lambda v, t: _loop(v, t, root_of_a=False),
    "M2_strict_lt": lambda v, t: _loop(v, t, strict=True),
    "M3_nonfinite_filtered": lambda v, t: _loop(v, t, finite_filter=True),
}


def main():
    # 控制组：真实现必须全过
    assert_distance_remap_contract(real)
    print("[ctl] real impl  : PASS（14 夹具绝对读数 + list[int] 类型）")

    rows = []
    for name, impl in MUTANTS.items():
        caught_by, detail = None, ""
        # 1) 绝对夹具
        try:
            assert_distance_remap_contract(impl)
        except AssertionError as e:
            caught_by, detail = "absolute_fixtures", str(e)[:110]
        # 2) 逐位差分（夹具表之外的补充）
        if caught_by is None:
            for nm, verts, tol, _, _ in DISTANCE_CASES:
                if impl(verts, tol) != _legacy_distance_remap(verts, tol):
                    caught_by, detail = "root_bit_parity", f"{nm}: {impl(verts, tol)} != legacy"
                    break
        if caught_by is None:
            print(f"[!!!] {name}: 未被抓出 —— 测试有洞")
            raise SystemExit(1)
        rows.append((name, caught_by, detail))
        print(f"[neg] {name:24s} → 抓出 by {caught_by}: {detail}")

    print(f"\n负向控制：{len(rows)}/{len(MUTANTS)} 全部被抓出；控制组通过。")


if __name__ == "__main__":
    main()