# 顶点组对账 + 孤儿组清理（2026-12-09）

工具：`_rigcheck/weight_group_audit.py`（registry: `weight_group_audit`，runner blender_file，entry None）

## 样本
`/.work/tripo_h35_miko_2026-12-08/chain_koharu_keep_split.blend`
Koharu_Tripo_Refit_Rig（222 骨）× hair_long_L（29912 顶点，35 组，单壳）

## 读数（json 同目录）

| 阶段 | 组数 | 孤儿 | 有效影响 max | 权重和中位 | 判词 |
|---|---|---|---|---|---|
| 合并前 | 35 | 0 | 4 | 0.9479 | PASS |
| XF_Tools Merge（003→004）后 | 35 | 1（DEF-spine.003，3201 顶点，质量 453.07） | 4 | 0.9541 | WARN |
| 清孤儿后 | 34 | 0 | 4 | 0.9541 | PASS |

## 导出侧对照
清孤儿前后各导一份 GLB（riglib.export_glb，deform-only、≤4 影响）：
**两份 md5 完全相同（见 glb.md5），glb_gate 判词也相同（FAIL 的 ANIM_CONSTANT/EMPTY_CHAIN 为既有动作问题，与权重无关）**。
→ 结论：孤儿组本来就不进 GLB，清理不改成品字节；它是数据卫生（防重建同名骨复活旧权重、防统计被污染），不是导出修复。

## 未做 / 下一步
- 没跑 `run.py table --write`：docs/016 现 395 行 vs 现算 650 行，属文档收口那路的共享文档，避免抢写。
- 未提交 git：工具文件与 registry 还在 _rigcheck 工作树（该仓另有他人未提交改动）。
- 合并后未做形变对照（G6/G6t、四同位移）；本次只验「组账」。
