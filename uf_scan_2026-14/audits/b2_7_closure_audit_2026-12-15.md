# B2-7 收口审计（只读，2026-12-15）

范围：`distance_remap` / `shell_key.shells` / `shell_bbox_match.shells` / `piece_texture.shells`(exception) /
`shell_bbox_match.match()`(出界)。**未改任何代码、台账、文档**；只读核对与跑既有闸。

## 0. 结论

| 轴 | 结论 |
|---|---|
| 台账 ↔ 文档 ↔ 源码（**本地**） | **一致**：台账 16/14 错误 0 漂移 0，文档生成块同数，源码已无内联 UF |
| 台账 ↔ 文档 ↔ 源码（**远端**） | **不一致（P0）**：主仓 docs 已推 R6/R7/R8（称 16/14 + 三个 SHA），远端工具仓仍是 19/17 且**没有** `shell/shell_groups.py` |
| `shell_groups` 依赖面 | 干净：只有 `shell_key` / `shell_bbox_match` 两个同族消费者；无 `core → shell` 反向依赖；无跨族引用 |
| CI 门禁覆盖 | 步骤齐全（台账闸 + testrun 全域），输入也齐（golden 已入库）；**但三次工具仓提交未推送，CI 从未跑过它们** |

一句话：B2-7 在**本地**可以收口，"CI 层面已验收"这句话现在不成立——不是判据不够，是提交还没到 CI 能看见的地方。

## 1. 三真源一致性

### 1.1 台账自身

```
--uf-ledger check（工作区） : 16 站点 / 14 文件；错误 0 / 漂移 0
--uf-ledger check --index   : 16 站点 / 14 文件；错误 0 / 漂移 0
--uf-ledger stats           : active 16 / migrated 29 / exception 6 / 跨语言 1
                              pending 7（冻结批次 3 + UV-face 4 + 量化坐标 0）
                              unregistered 0 / stale 0
```

### 1.2 文档生成块

`docs/1204` 附录自动块首行 `共 **16** 站点 / **14** 文件`，与台账同数；
`tests/test_uf_ledger.py::test_doc_block_in_sync` 本地 PASS（该测试在 CI 的 testrun 全域里也会跑），
说明"文档块漂移"这件事本身有闸。

三个站点的行都在「已迁（29）」里，`迁移目标` 字段已指向实际 API：

| 站点 | 文档写的 target | 源码实际 |
|---|---|---|
| `weld_remap.py::distance_remap.find` | `UnionFind(n, root_of_a=True)` 直接用 | `uf = UnionFind(n, root_of_a=True)` ✓ |
| `shell/shell_key.py::shells.find` | `shell.shell_groups.groups(V,F)` | `from shell.shell_groups import groups` ✓ |
| `shell/shell_bbox_match.py::shells.find` | 同上 + 本地装配 | `sid, n = groups(V, F)` ✓ |
| `piece_texture.py::shells.f` | 不迁（exception） | 源码未动 ✓ |

### 1.3 源码

- `grep "while parent[|parent.setdefault|parent[ra]|parent[rb]"` 在四个站点文件里**只剩 `weld_remap.py:59` 的
  docstring**（解释"为什么必须 `root_of_a=True`"），不是实现。
- `shell_key.shells` 从 14 行降到 8 行装配；`shell_bbox_match.shells` 20 行 → 14 行装配。

### 1.4 不一致项

**P0 · 跨仓漂移（近端最严重）**

| | 本地 | 远端 `origin/master` |
|---|---|---|
| 工具仓台账 | 16/14 | **19/17** |
| `shell/shell_groups.py` | 存在 | **不存在**（`git cat-file` 报 Not a valid object name） |
| 主仓 docs/1204 | 含 R6/R7/R8 | **已含**（已随别人推送上去） |

即：远端主仓文档声称"16/14、实现已迁、提交 SHA `2ed8ba8` / `605a439` / `d20631a`"，而这些 SHA 与
`shell_groups.py` 只在本机。远端读者点不到提交、也看不到实现。

**P2 · 首页历史快照**：`docs/1204:29` 仍写「盘上 42 站点 / 36 文件……余 21 顶点 / 9 角键 / 4 量化键」。
这是 2026-12-14 的起点快照，与附录现值并列且未标"历史"。当前量化键实为 **0**。属文档 owner 的改写，
本轮不动。

## 2. `shell_groups` 的依赖与越层

| 检查 | 结果 |
|---|---|
| 谁 import `shell_groups` | 只有 `shell/shell_key.py`、`shell/shell_bbox_match.py`（+ `tests/test_uf_migrations.py`） |
| 导入方向 | `shell → core`（`core.topo.lazy_union_find`），合法 |
| 反向依赖 `core → shell` | 0 命中 |
| 跨族引用（hair/skirt/part/… → shell_groups） | 0 命中 |
| `shell/__init__.py` | 只有一行注释，无重导出、无导入期副作用 |
| 新增第三方依赖 | 无 |
| `import_smoke --check` | 26 包 OK / 1 SKIP(parts needs bpy) / 0 FAIL |
| `shadow_import_gate --check` | 0 处 |
| `toollint --since HEAD~2` | OK（判了 1 个文件） |
| `dup_gate` / `skip_audit` / `criteria_audit` | 均「未变差」 |

**潜在登记缺口（P2）**：`capability_scan.py` 的 `SHARED_MODS` 里只有 `shell_key`，没有 `shell_groups`。
今天无影响（没有脚本直接 import 它），但将来若有脚本直接用 `shell_groups`，会被判成"没接共享层"。
`open_ww_baseline.py` 不受影响（新模块没有 `open()`）。

## 3. CI 门禁：步骤在、输入在、提交没到

CI（`.github/workflows/ci.yml`）与本轮相关的步骤：

| 步骤 | 管什么 |
|---|---|
| `并查集台账（dupfunc_scan --uf-ledger check --index）` | 台账未登记 / 已迁回潮 / 漂移 |
| `回归（testrun 全域：312 个文件逐件跑）` | `test_uf_migrations` / `test_shell_key` / `test_weld_remap` / `test_shell_bbox_match` / `test_uf_ledger`（含文档块同步） |
| `import_smoke --check` / `shadow_import_gate --check` | 新模块可导入、无函数内遮蔽 |
| `cleanroom_audit --check` | 第三方声明、测试自举、文件入库 |
| `toollint --since` | 本分支增量 lint |

**输入齐全性（这点很重要）**：`baselines/src_snap/matsuri_school4_src.obj` 已 tracked 且在 HEAD
（`baselines/` 共 63 件入库），所以三站的**绝对真值测试在 CI 里会真跑**；不依赖本机 `.work`。

**两个必须写明的限制**：

1. **工具仓三次提交未推送**。`git rev-list --count origin/master..HEAD` = 14，我的三条
   （`2ed8ba8` / `605a439` / `d20631a`）都在其中；CI 只在 push / PR 触发，`gh` 未授权也查不到 run 记录。
   所以本轮只能说"步骤覆盖齐 + 本地等价命令复跑绿"，**不能说"CI 已验证"**。
   主仓那三篇文档提交倒是已经在 `origin/master` 上（被别人那次推送带走），于是出现 §1.4 的错位。
2. **`test_shell_bbox_match.py` 在 CI 会 SKIP**（夹具在 `.work/trials/…`，不入库）。
   该站真正的门禁是 `test_uf_migrations.py` 里的内联夹具（三角输入、无外部依赖）。
   如果不写明，很容易把"CI 绿"误读成"这个站点的 e2e 也验过了"。

**本机面的噪声**：`cleanroom_audit --check` 本地红 1 处——
`tests/test_critique_path_fix.py` import 的 `critique_path_fix.py` 未 tracked（两个 `??` 文件，属并发线在途）。
CI 的干净检出里这两个文件不存在，所以这道闸在 CI 上不受影响；但本机"全绿"与"CI 绿"不是同一件事，
判断时要分开说。

## 4. 发现清单

| 级别 | 事项 | 归属 |
|---|---|---|
| **P0** | 工具仓 3 提交未推 → 远端台账 19/17、无 `shell_groups.py`，而主仓文档已宣称 16/14 + 三个 SHA | 本会话（需走 PR + 必需检查，不许直推） |
| P1 | `test_shell_bbox_match` 在 CI 是 SKIP；门禁实际在 `test_uf_migrations` | 文档需写明，代码不必改 |
| P1 | 本机 `cleanroom_audit` 红（并发行未入库文件），与 CI 面不同 | 并发线 |
| P2 | `capability_scan.SHARED_MODS` 未含 `shell_groups` | 后续补登记 |
| P2 | `docs/1204:29` 历史快照未标"历史"，与现值并列 | 文档 owner |
| P2 | `docs/1204` 里 `已迁（29）` 的 SHA 证据只在本地可达 | 随 P0 一起解决 |
| **R1 未决** | `core/uv_island._raw_islands` 的 bpy 输入层仍无闭环（本机无 `blender`/`mathutils`）；408/408 只是**算法层**在既有输入指纹上的一致，不构成 R1 验收 | 独立事项，不随 B2-7 收口 |

## 5. 建议（只读结论，未执行）

1. **先把工具仓推到远端**（走 PR + 必需检查；`.githooks/pre-push` 目前是并发线的 `MM` 状态，推之前先确认它没被半改）。
   推完再回读 run，才能把"CI 已验证"这句话说出口。
2. 推之前顺手改一行文档口径：`test_shell_bbox_match` 是 SKIP，门禁在 `test_uf_migrations`——免得下一个人把绿当 e2e 绿。
3. `SHARED_MODS` 补 `shell_groups`（P2，非阻塞）。
4. **冻结 B2-7**，不新增抽象；剩余 pending（冻结批次 3 / UV-face 4）与 R1 的 bpy 输入层按各自条件推进。

## 附录：本次跑过的命令（可复跑）

```
cd _rigcheck
python3 dupfunc_scan.py --uf-ledger check --index
python3 dupfunc_scan.py --uf-ledger check
python3 dupfunc_scan.py --uf-ledger stats
python3 testrun.py tests/test_uf_ledger.py tests/test_uf_migrations.py tests/test_shell_key.py \
                   tests/test_shell_bbox_match.py tests/test_weld_remap.py
python3 toollint.py --since HEAD~2
python3 cleanroom_audit.py --check
python3 import_smoke.py . --check
python3 shadow_import_gate.py --check
python3 dup_gate.py --check ; python3 skip_audit.py ; python3 criteria_audit.py --check
git rev-list --count origin/master..HEAD ; git ls-files --error-unmatch baselines/src_snap/matsuri_school4_src.obj
git show origin/master:topo_uf_sites.json | python3 -c "import json,sys;d=json.load(sys.stdin);print(len(d['sites']))"
```