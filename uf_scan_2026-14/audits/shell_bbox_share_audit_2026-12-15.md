# shell_bbox_match.shells 与 shell_key.shells 的共享价值审计（2026-12-15，只读）

只读。未改 `shell/shell_bbox_match.py`、未动 `match()`、未动台账、未动 docs。

## 0. 结论速览

| 问题 | 结论 |
|---|---|
| 共享核心是否同构 | **是同构**：键、节点创建、union 顺序、根提取 4 项逐字同；并查集方向不同但不影响分区 |
| 分区是否同一关系 | **是**：golden 41 壳、随机 120/120、独立复算 41 组，全部一致 |
| 输出差异在哪 | 全在**装配层**：`verts` 新增字段、坐标 `round(4)+tolist()`、`shell_key` 出 ndarray |
| 差异是否只是薄适配 | **是**：把 `shell_key` 的输出临时改成 list，`cap_top` 仍逐面相同（2114 面） |
| `verts` 有消费者吗 | **没有**。不进打分、不进 report、非 JSON 模式也不打印 |
| D 建议 | **可行，但必须限定为「同族分组函数」，不能进 `core/topo.py`**；编号统一为首见序需单批 |

## 1. 共享逻辑边界（逐项对照）

| 项 | `shell_key.shells`（已迁） | `shell_bbox_match.shells` | 判定 |
|---|---|---|---|
| 键构造 | `tuple(np.round(V[i],4).tolist())` | 同 | **同** |
| 节点创建 | `lazy_union_find` 的 `find/union` 触达才建 | `parent.setdefault` 触达才建 | **同** |
| union 顺序 | `t0-t1`、`t1-t2`（三角内星形） | 同 | **同** |
| 并查集方向 | `parent[ra]=rb` | `parent[rb]=ra` | **异**，但分区与取号都不依赖它 |
| 根提取 | `[find(keys[t[0]]) for t in F]` | 同 | **同** |
| 编号 | 面首见序 | `set` 枚举（哈希序） | **异** |
| `faces` | `int(len(tris))` | 同 | **同** |
| `verts` | 无 | `int(len(np.unique(tris)))` | **异**（多一个字段） |
| `centroid` | `pts.mean(0)` → ndarray、未取整 | `.round(4).tolist()` | **异** |
| `bbox_min/max` | `pts.min/max(0)` → ndarray、未取整 | `.round(4).tolist()` | **异** |
| sid dtype | `np.asarray(list[int])` → int64 | `dtype=np.int64` 显式 | 同（本机） |

即：**真正重复的是 8 行核心**（建键 → 星形并 → 取根 → 每面壳号），其余差异都发生在
"把分组装配成 dict"这一步。四个夹具串起来看，连 `GEO-001` 的 quad 欠连行为都一模一样
（两者都只 union `t0-t1` 与 `t1-t2`，第 4 个顶点既不参与连接也仍计入 bbox/质心）。

## 2. 输出契约：`ndarray` vs `list`

| | `shell_key` | `shell_bbox_match` |
|---|---|---|
| 坐标类型 | ndarray（未取整） | list（round4） |
| 可 `json.dumps(shell)` | **否**（TypeError） | 是 |
| 下游怎么用 | `cap_top`：`s['bbox_min'][1] >= y_min`、`np.linalg.norm(centroid - c)` | `match`：`np.asarray(a['centroid'])`、`bbox_iou` 内部 `np.maximum` |

两点值得记：

1. **list 化与 JSON 无关**。`shell_bbox_match` 的 `--json` report 里根本不含 `shells`，只有
   `src_shells/dst_shells` 计数和 `pairs` 的标量。取整+转 list 是历史选择，不是序列化需要。
2. **类型不敏感**。把 `shell_key` 的输出临时换成 list 后，`cap_top` 仍逐面相同——因为
   `list[1]`、`np.linalg.norm(ndarray - list)` 都成立。所以"格式差异"确实只是薄适配，
   不是行为差异。

`verts` 的独立语义：**没有**。`match()` 只用 `centroid/bbox_min/bbox_max/faces`；`report` 不含它；
非 JSON 打印也不含它。全仓无代码读 `shells()` 返回里的 `verts`（同名字段都在别处：面板/骨架统计）。
它是装饰性字段，谁装配谁算即可，**不该**因此变成共享层的开关参数。

## 3. 调用方影响

| 站点 | 消费者 | 依赖什么 |
|---|---|---|
| `shell_key.shells` | `cap_top`（`build_head_crop.py`、`build_head_crop_shells.py`）、`match`、`tests/test_shell_key.py` | 壳成员、`bbox_min[1]`、`centroid` |
| `shell_bbox_match.shells` | 仅 `tests/test_shell_bbox_match.py`；CLI 无脚本调用 | `match()` 的 centroid/bbox/faces |
| 两者 JSON 输出 | 无消费者、无存档（`.work/*.json` 里出现的只是扫描索引，列的是文件名） | — |

隐含的输入格式要求（属 FMT-001，本轮不修）：两者都要求 `F` 能被 `F[sid == s]` 掩码，
所以必须是 ndarray 或同构 list-of-3；传 `(vi, vt)` 元组列表会在 `int(t[0])` 处炸。

## 4. 抽象成本：三种可行形态

| 形态 | 做法 | 代价 | 评价 |
|---|---|---|---|
| **D-core** | 把 `shell_groups(V,F)` 放进 `core/topo.py` | 把 `round(...,4)` 量化坐标键写死进原语 | **不推荐**：`core/topo.py` 的 docstring 自己写着"邻接判据一律由调用方决定，本模块不猜"、"UV 角键的构造与 UV 口径强绑定，不上提"。坐标键同理 |
| **D-family** | 新建 `shell/shell_groups.py`：`groups(V,F) -> (sid:int64, n:int)`，round4 固定、星形并、首见序；两个 `shells()` 各留装配 | 多 1 个模块；`shell_bbox_match` 的编号改首见序（输出变） | **推荐**：同族互引，不跨层；**无 `with_verts` / `round_to` / `as_list` 开关** |
| **E 各自换原语** | 只把 `parent/find/union` 换成 `lazy_union_find()`，编号不动 | 保留 ~8 行重复 + **两套编号契约**（一套仍是哈希序） | 次选：与刚建立的"编号必须显式且稳定"政策冲突 |
| **F exception** | 不动 | 站点数不减，重复继续 | 不建议，理由同上（同键空间两套编号是已知不稳） |

关键判据（按你给的门槛）：**共享核心清楚（6/6 同构）、输出差异只是薄适配（list 化实测不破坏
消费者）→ 落在"可以考虑 D"的一侧**。唯一会把 D 推回 E 的情况是要引入开关：本方案不需要——
`verts` 留在装配层，取整留在装配层，编号由共享层统一给。

## 5. 测试边界（若批 D）

- 输入一律**三角**；`GEO-001` 的 quad 欠连不得写成等价契约（共享后这个行为只会集中成一处，
  更容易被误当规范）。
- 绝对真值：直接复用 `shell_key` 的 golden 41 壳面数表（分区已被证明相同），
  另加 `shell_bbox_match` 自己的 `faces+verts` 组合真值。
- 负向控制沿用四变体：哈希序编号、星形缺一条边、`round3` 键、未引用顶点占号。
- 不顺手修 `FMT-001`（两个 `shells` 对 `F` 格式的要求不统一），它是独立账。

## 6. 顺带发现（不属于本站在迁移范围）

`tests/test_regression.py:2079` 的 `@unittest.expectedFailure` 注释写着"shell_bbox_match.py 内联一份
并查集，应改用 mesh_topo.union_find"。**这条注释是陈旧的**：

- 该测试扫的是**顶层** `*.py`（`HERE.glob("*.py")`），够不到 `shell/` 子目录；
- 它的实际失败原因是 `mesh_topo.py` 已迁到 `mesh/mesh_topo.py`，`def lazy_union_find()` 在顶层找不到；
- 顶层现在已无 `while parent[a] != a:` 的内联实现（实测空列表）。

所以本次迁移**不会**让它 XPASS。修这条注释属他人的清理项，本轮不动。

## 7. 需要的单批（若同意 D-family）

1. 新模块：`shell/shell_groups.py`，函数 `groups(V, F) -> (sid: np.ndarray[int64], n: int)`。
2. `shell_bbox_match.shells` 改用该函数，**编号改首见序**（消费链已确认只有测试 + CLI）。
3. `shell_key.shells` 改用该函数，输出仍出 ndarray、`shell_bbox_match` 仍出 list + round4 + `verts`
   —— 装配层不动。
4. `match()` 完全不动。

若你更倾向"不新增模块"，退到 E：两个站点各自 `lazy_union_find()`，但**两处都要改成首见序**，
并把这条写进各自 docstring——代价是 8 行重复长期存在，收益是不引入新文件。
## 8. 实施结果（D-family，2026-12-15）

新增 `shell/shell_groups.py::groups(V, F) -> (sid: int64 ndarray, n: int)`，职责按批准的六条卡死：
round4 建键、懒建节点、三角内星形并、取根、面首见序编号、返回 int64 标签与组件数。**不返回 `verts`、
不做 ndarray/list 转换、不算 bbox、不 round、不碰 JSON**。

两个适配层各自保留：

| | `shell_key.shells` | `shell_bbox_match.shells` |
|---|---|---|
| 装配 | `shell` + `faces` + centroid/bbox（ndarray，未取整） | `shell` + `faces` + `verts` + bbox/centroid（round4 → list） |
| 消费者 | `cap_top`、`match` | `shell_bbox_match.match`、CLI `--json` |
| 行数 | 8 行装配（原 14 行含分组） | 14 行装配（原 20 行含分组） |

`match()` 零改动（评分/排序/贪心/等分靠插入序全部原样）。

### 验收读数（两个适配层分开验）

| 门禁 | 结果 |
|---|---|
| 共享核心夹具 | 7 条，`n` 与**逐面 sid** 全钉死：`[0,0]` / `[0,1]` / `[0,0,0,1,1,1,1,1,2]` / `[0]` 等；dtype int64、shape `(len(F),)` |
| 首见序夹具 | `faces = [3,5,1]`（与面数排序、哈希序都不同） |
| 随机差分 | 120 组：`shell_key` 120/120、`shell_bbox_match` 120/120（分区指纹） |
| `shell_key` 绝对真值 | golden 41 壳、面数表 41 项逐项相等；`cap_top` 成员 20123 面逐面相同 |
| `shell_bbox_match` 绝对真值 | golden 41 壳；每壳 `faces/verts/bbox/centroid` 与冻结旧实现逐位相同；字段集合/类型逐项不变；`json.dumps(shells)` 通过；`match` 自匹配 41/41、unmatched `0/0` |
| 两站编号一致性 | golden 上两个适配层的 `faces` 序列**逐项相等** |
| 负向控制 | 3/3：`round3` 键（`round4_boundary` n=1）、星形漏 `t1-t2`（`vertex_shared_at_t2` n=2）、哈希序编号（`separate` sid `[1,0]`） |

### 台账

站点数 **17/15 → 16/14**：`shell/shell_bbox_match.py::shells.find` → `migrated`（target_api =
`shell.shell_groups.groups` + 本地装配）；`shell_key` 的 `target_api` 改成同一共享入口。
现读数：migrated 29 / exception 6 + 跨语言 1 / pending 7（冻结批次 3 / UV-face 4 /**量化坐标键 0**）。

### 提交

工具仓 `d20631a`（5 路径：新模块 + 两个消费者 + 测试 + 台账，`attrib_scope commit` 回读 HEAD 通过，
钩子内 5 文件 PASS、台账 index 16/14 错误 0）；主仓 `dab56c4`（docs/1204 R8 + 收口表定案）。

提交过程遇到一次 `.git/index.lock`（并发线在写 188KB 索引），等锁自行释放后重跑，未手删、未绕过。
