# B2-6 剩余工作可行性 / 工时摸排（2026-12-15）

口径：工时按"含源码核对、实测探针、测试、台账与文档同步"的净投入估；不含等待并发会话的时间。
"阻塞"列只写**真实外部依赖**，不写"还要想清楚"之类的软条件。

## 0. 剩余站点账（12 pending）

| 分类 | 站点 | 数 |
|---|---|---|
| UV / face 角键 | R1 `core/uv_island`、R2 `uv/uv_probe`、R2′ `papers/sleeve_seam_probe`、pmx `pmx/pmx_peek`、`part/part_seg` | 5 |
| 量化坐标键 | `piece_texture.shells`、`shell/shell_bbox_match`、`shell/shell_key`、`weld_remap.distance_remap` | 4 |
| 冻结批次副本 | `hair/hair_seam`、`hair/hair_wind_test`、`seam/seam_budget` | 3 |

本轮已把 pmx 从"未审计"推进到"入口闭环、E1 已证"，余量见下。

## 1. 可立即推进（本机纯 python，无外部依赖）

| # | 项 | 现在到哪 | 还缺什么 | 估时 |
|---|---|---|---|---|
| 1 | posmap 量化单一源（pmx 前置） | 两处各建一份，无断言 | 提成一处函数或加逐位相等断言 | 0.5h |
| 2 | pmx_peek 两域迁移 | 语义/E1/顺序不敏感已证；5 语料快照已留 | 两域各迁 + 5 语料 JSON 逐字节 diff + 测试 | 2h |
| 3 | `piece_texture.shells` | 未审 | 节点域 + 代表元 + 编号是否外泄 | 1.5h |
| 4 | `shell/shell_key.shells` | 未审 | 同上（量化 coord 键） | 1h |
| 5 | `shell/shell_bbox_match.shells` | 未审 | 同上 | 1h |
| 6 | `weld_remap.distance_remap` | 已知是**距离判据**不是边连通 | 大概率 exception（`bmesh.remove_doubles` 对照），只需登记理由 | 0.5h |
| 7 | BFS-001 `head_split.face_shells` | 已扫出，`in_migration_scope:false` | 成员序=DFS 只是推导（需 bpy 才能证）→ 先只登记语义 | 0.5h |
| 8 | BFS-002 `asset_contract.islands_of` | 同上 | 语义登记 + 判定是否 E1 | 0.5h |
| 9 | BFS-003 `fix_tiny_islands.island_faces` | 同上 | 纯共享顶点，可能直接迁 | 1h |
| 10 | BFS-004 `body_metrics.islands` | 顶点空间 | 语义登记，可能 exception（读数用途） | 0.5h |
| 11 | BFS-005 `defect_inv._shell_count` | 已证 158 vs 62，差额由 327 条非流形边解释 | 写成 exception（口径不同，禁合并） | 0.3h |
| 12 | BFS 无机器校验 | 5 处 BFS 无台账校验 | 扩展扫描器（BFS 识别）或**明确不扩展**并记入文档 | 1.5h / 0.3h |
| 13 | 扫描器 `non_python` 盲区 | `uv_islands.js` 仍误报 NEW-UNREGISTERED | 让发现性扫描读 `non_python` | 0.5h |
| 14 | `docs/016` 生成器偏差 | 重生成会丢 `dep_contract`/`dep_meta` 两行 | 修生成器或修登记口径 | 1h |
| 15 | `nf` 越界拒绝 | 传小 `nf` 静默截断 | 决策（拒 or 契约写明）+ 断言/测试 | 0.5h |
| 16 | `numpy_label_propagation` 盲区 | 扫不到，未记 | 文档写明盲区 | 0.3h |
| 17 | 冻结批次副本 3 处 | `pending-batchcopy`，模板副本 | **需先解冻**；解冻后整模板一起迁 | 1.5h |
| — | 小计 | | | **约 14–15h** |

说明：17 若保持冻结，则实际可推进项合计 **约 12.5–13.5h**，且 #1/#2 是同一串（合并计 2.5h）。

## 2. 需外部条件（阻塞不在本机）

| # | 项 | 阻塞 | 一旦解阻的估时 |
|---|---|---|---|
| 18 | R1 输入层闭环 | 本机无 `blender`、无 `mathutils`；需与 golden 同源的 `.blend` | 导出脚本 1–1.5h + 指纹比对 0.5h + golden 对齐 0.5h ≈ **2–3h** |
| 19 | R1 编号 E2/E3 夹具 | 排序机制可在纯 py 侧证（0.5h），但 Blender 集成必须 #18 | 夹具 0.5h + 消费者审计 1–1.5h ≈ **1.5–2h**（可与 18 并行） |
| 20 | R2 `uv/uv_probe` | 顶层 `import bpy`；且处置未拍板 | 若改口径 = 3h（含 asset_profile 重跑回归）；若 exception = 0.5h |
| 21 | R2′ `papers/sleeve_seam_probe` | 顶层 `import bpy` | 审计 1h + 迁移 1h ≈ 2h |
| 22 | P1 平台执行权核验 | `gh` 未授权（rc=2 UNVERIFIED） | 授权后 0.5h |
| 23 | P2 pre-push 快速反馈 | `.githooks/pre-push`、`ci.yml` 均为并发线 `MM` 在途 | 不可估（须等对方收口） |
| — | 小计 | | **6–7h（不含 23）** |

## 3. 需用户拍板（本身 0h，决定后续工时）

| 项 | 选项 | 影响 |
|---|---|---|
| R2 三处置 | 对齐 R1 / 字段改名 `uv_keys` / 删字段 | 0.5h / 3h / 1h（含回归） |
| 冻结副本是否解冻 | 解冻 / 继续冻结 | 1.5h 有或无 |
| `part_split.weld_material_aware` 代表元 | 独立接口 / 保持例外 | 0.5h / 0 |
| `claim` 是否记 blob sha | 做 / 不做 | 1h（内容级证明增强） |
| BFS 是否纳入机器校验 | 扩扫描器 / 只文档记盲区 | 1.5h / 0.3h |

## 4. 建议顺序（按"证据增量 / 工时"排序）

1. **pmx 收口**（#1+#2，2.5h）：唯一一个"入口闭环 + E1 已证 + 快照在手"的站点，性价比最高，
   且能顺手把"双域不该合并"的第一个正面样本写进 1204。
2. **pending-key 四连**（#3–#6，4h）：同一键空间家族，一次摸清可批量裁决，其中 #6 预计 exception。
3. **BFS 五处登记**（#7–#11，2.8h）：都是"只登记不迁"为主，把 5 处无校验的洞先记账。
4. **治理尾巴**（#12–#16，2.8h）：扫描器盲区、生成器偏差、`nf` 契约。
5. **R1 输入层**（#18+#19，3.5–5h）：等 Blender 环境，是唯一还需要新工具链的项。

## 5. 不建议现在做的

- 冻结副本 3 处：模板仍在改，迁了要返工。
- P2 pre-push：并发线在途，动了会互相覆盖。
- 任何"为减站点数"的合并：R2/R4/R3 三例已证明划分相同不等于可替换。