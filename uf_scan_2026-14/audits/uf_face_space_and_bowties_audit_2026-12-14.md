# 面空间关系盘点 + bowties 处置（2026-12-14）

本轮不动业务代码，只做两件收口：把"面空间共享边连通"这个关系到底有几处实现、口径是否一致盘清楚；给 `bowties` 一个基于实测的最终处置。复现脚本：`reports/uf_scan_2026-14/face_space_probe.py`（只读）。

## 1. 面空间是重复最集中的关系，却是唯一没有名字的

顶点空间有 `core.topo.components` 当唯一入口；面空间没有。`components(n, edges)` 本身与节点空间无关（节点可以是面，edges 给 `(fi, fj)` 对），但**没有任何函数名或注释表明这件事**，于是每个作者都自己写了一遍：

| 站点 | 形态 | 关系口径 | 状态 |
|---|---|---|---|
| `uv/uv_topology.py::face_shells` | 并查集 | 共享边，任意重数全并 | 已迁 `components` |
| `uv/uv_area_budget.py::face_uv_islands` | 并查集 | uv 角键 | 已迁 `components` |
| `head/head_split.py::face_shells` | BFS 栈（bpy） | 共享边，任意重数（`link_faces` 返回全部面） | BFS-001 candidate |
| `asset_contract.py::islands_of` | BFS 栈 | 共享边，任意重数 | BFS-002 candidate |
| `fix_tiny_islands.py::island_faces` | BFS 栈 | 共享边，任意重数（会删面） | BFS-003 candidate |
| `defect_inv.py::_shell_count` | trimesh 第三方 | **只在恰好 2 面共享的边上连** | BFS-005 口径差 |

同一关系的自写实现共 5 处（2 已迁 + 3 BFS）。这是全仓重复密度最高的关系，比顶点空间更该有名字。

## 2. trimesh 那一处不是重复实现，是另一个口径——有机制证明

之前把它列为"借第三方库的同义实现"。实测不成立：

```
golden（49,895 面）
  非流形边（≥3 面共边）      327 条
  边界边（1 面）            2,271 条
  全重数全并                62 壳   ← face_shells / core.topo 口径
  只走 2 面边              158 壳   ← trimesh.graph.face_adjacency 口径
  trimesh 实测             158 壳
```

机制在最小例子上也成立：三张面共享同一条边 `0-1` 时，`trimesh.face_adjacency` 返回**空**，`connected_component_labels` 给出 3 块。也就是说 trimesh 把每条非流形边都当断点。

后果：`defect_inv` 的 shells 字段与 `asset_contract` 的岛数是同名不同义。**把 `defect_inv._shell_count` "收敛" 到 `components` 会让读数 158→62**，这不是重构，是改指标。已按口径差登记为 BFS-005（`in_migration_scope: false`），并在 `core/topo.py` docstring 里写明"不是重复实现，别顺手合并"。

顺带这也反证了 `face_shells` 迁移时定的"任意重数全并"不是随手选择：它和 `asset_contract`、`head_split`、`fix_tiny_islands` 三处自写实现口径一致，只有 trimesh 那处不同。

## 3. bowties：能改写、等价、但更慢——所以不迁

`bowties(vi)` 是"每点对含该点的面做一次小并查集，块数 >1 即蝴蝶结"，返回 `[(v, k)]`。台账此前登记为 `pending-uv` + `target_api: components_map`，隐含"将来要迁"。做了可行性实测：

改写方式：节点取 `(顶点, 面)` 关联对（golden 上 149,685 个），边取"同顶点同邻居"的面对，一次全局 `components`，再按顶点数块。

| 项 | 结果 |
|---|---|
| 随机 400 组小网格（含退化面、重复顶点） | 0 差异 |
| golden | 70 个蝴蝶结，`[(v,k)]` 列表**逐位相同**，k 分布 {2: 67, 3: 3} |
| 耗时 | 本地 0.40s → 全局 1.09s（约 2.7 倍） |

慢的原因很直接：局部并查集的规模是"该点的面数"（个位数），而全局版本要先建 149,685 个节点和约 15 万条对，再把它们全部送进 numpy 标签数组。原语本身没问题，是**把局部问题全局化**的代价。

因此裁决：`pending-uv` → **`exception`**，原因写成"关系唯一、无可并之物；改写等价但慢 2.7 倍，收益为负"。这与你此前"bowties 继续独立建模"一致，区别只是不再让它挂在待迁清单里假装还会迁。

消费契约顺带确认：`report()` 只把 `v` 收进 `bowtie_set`，`shell_report` 用它算 `len(verts & bowtie_set)`，**不用块数 k，也不用顺序**。所以即使将来真迁，验收等级是 E2。

## 4. 台账变化

| 项 | 前 | 后 |
|---|---|---|
| active 站点 / 文件 | 20 / 18 | 20 / 18 |
| pending-uv | 7 | **6** |
| exception | 3 | **4** |
| migrated | 24 | 24 |
| unregistered / stale | 0 / 0 | 0 / 0 |

`core/topo.py` docstring 的"五处同义实现待收编"清单已按盘上现状重写：已委派 2 处（`component_audit`、`bone_inside`）、面空间自写 3 处、顶点空间 1 处、口径差 1 处，并指向 `bfs_candidates.json` 而不是把清单硬编码在注释里——上次那份清单就是硬编码之后腐化的。

## 5. 没做的事

- 没有给面空间加具名入口（如 `face_components(nf, face_pairs)`）。它能让"面空间也有唯一入口"变成可执行事实，但会多一层薄包装；是否值得由你定。
- BFS-001~003 一行未改，仍在 `candidate`。
- `defect_inv` 的 158 与 `asset_contract` 的 62 是否应统一，属业务口径问题，本轮只记录不裁决。