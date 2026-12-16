#!/usr/bin/env python3
"""distance_remap 迁移的真件核验：golden 顶点子集上旧新逐位相同 + 计时。

只做小规模（n ≤ 8000）。全量 25,820 点是 3.33 亿对，属外推范围，不作为实测成绩。

用法：
  cd _rigcheck && python3 reports/uf_scan_2026-14/distance_remap_realdata.py
"""
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tests"))

from test_uf_migrations import _legacy_distance_remap
from weld_remap import distance_remap

GOLDEN = HERE / "baselines/src_snap/matsuri_school4_src.obj"
TOL = 1e-4


def read_verts(path):
    out = []
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith("v "):
                p = line.split()
                out.append((float(p[1]), float(p[2]), float(p[3])))
    return out


def main():
    verts = read_verts(GOLDEN)
    print(f"golden 顶点 {len(verts)}；tol={TOL}")
    for n in (1000, 3000, 8000):
        sub = verts[:n]
        t0 = time.time(); old = _legacy_distance_remap(sub, TOL); t1 = time.time()
        new = distance_remap(sub, TOL); t2 = time.time()
        same = old == new
        print(f"  n={n:5d}  逐位相同={same}  类数={new[1]:5d}  "
              f"old {t1-t0:.2f}s / new {t2-t1:.2f}s")
        assert same, f"n={n} 逐位不一致"
    print("结论：子集上旧新 remap 与类数逐位相同。")


if __name__ == "__main__":
    main()