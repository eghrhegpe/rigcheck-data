# B2-SCAN：全仓拓扑实现盘点与台账校准（2026-12-14）

> 只读扫描，未改任何生产代码。三个产物：`uf_candidates.json`（召回）、
> `uf_inventory_diff.json`（与台账差集）、本文（语义审计）。扫描器 `uf_scan.py` 可重跑。

## 0. 先回答两个计数问题

**30 个站点是怎么组成的**（不是「14 migrated + 9 pending + 7 未知」）：

| 状态 | 数 | 含义 |
|---|---|---|
| pending（顶点空间） | 9 | B2-4 的正选，含 `bindlab`「顶点(焊后)」这一处 |
| pending-uv（角键空间） | 9 | B2-6，UV/face corner 键，不与顶点空间混 |
| pending-key（量化键） | 4 | B2-7，坐标量化后分组 |
| pending-batchcopy（冻结副本） | 3 | B2-8，`hair_seam`/`hair_wind_test`/`seam_budget` 的整模板副本 |
| canonical | 3 | `core/topo.py` 自己的 `find`/`lazy_union_find.find`/`uf_find`，本来就是真源 |
| exception | 2 | `pixlib`（像素空间）、`skin_classify`（空间聚类） |
| **合计** | **30** | 9+9+4+3+3+2 |

`migrated` 那 14 条是**历史注记**，对应的实现已从盘上消失，所以不出现在 `sites` 里。
账上「30 站点 / 14 migrated」不矛盾：一个是现存，一个是留档。

**第 9 个顶点站点**：`bindlab.py::bone_coverage._find`，`key_space` 写的是
「vertex(焊后)」而不是 `vertex`，所以我上一轮按 `key_space=="vertex"` 过滤清单时把它漏在
打印之外——**不是未登记，是我展示口径太窄**。扫描已确认，8+1 全部登记在册。

## 1. 扫描口径（比 UF_GATE 宽，只为召回）

| 判据 | 定义 | 用途 |
|---|---|---|
| W1 | `while Subscript[v] != v`（同索引自比） | UF_GATE 现役口径 |
| W2 | `while` 里 Subscript 与 Name/Subscript 比较（不同名也收） | 抓 `while x != par[x]` 类变体 |
| W3 | 函数内同名 parent 类数组 Subscript 赋值 ≥2 次 | 抓没有 `while` 的单趟写法 |
| G | `out[find(i)]` 形态（键是 find/root 调用） | 抓「实现藏在分组处」 |
| JS-LEX | 非 vendor 的 `.js/.mjs` 里 `parent[` ≥2 且 `find(` 存在 | 抓浏览器侧实现 |

排除 `tests/ archive/ reports/ legacy/ vendor/ testdata/ fixtures/ templates/`。
扫描 1,105 个 `.py`（排除目录已剔除）+ 全部前端 js/mjs，`parse_fail = 0`。

**敏感性实验**（`/tmp/probe/case.py`，4 个手写变体）：

| 变体 | 结果 |
|---|---|
| dict 型 `par = {}` + while | 捕获（W1+W2） |
| `while x != par[x]`（名字不同） | 捕获 |
| 单趟压缩、无第二遍 | 捕获 |
| `labels[labels == labels[a]] = labels[b]`（numpy 标签传播） | **漏** |

第 4 类是已知盲区：AST 找「父指针数组」，向量化标签传播不是父指针形态。
它也是唯一一种「算法等价、实现不同、性能差一个量级」的写法；真要收，得在 UF-02 里加
`labels[` 比较 + `connected_components` 调用的词法签名，代价是误报变多。

## 2. 差集结果：Python 侧零新增，跨语言侧一个真缺口

37 个召回候选的分布：

| 桶 | 数 | 会员 |
|---|---|---|
| 台账已登记（pending/canonical/exception 各档） | 30 | 与 `sites` 逐条对应 |
| 已用统一原语（`uf_find/uf_union/UnionFind/components`） | 3 | `core/quadq.singular_clusters`、`head/head_split_scan.scan`、`mesh/mesh_topology.build` |
| 消费者（拿现成 find/root 当掩码或键） | 3 | `bleed_diag.rasterize`、`bleed_diag.pick_face_island`、`uv/uv_area_budget.main`（吃 `uv_swap_core` 的 `loop_uf`） |
| **未登记（真缺口）** | **1** | `defect_viewer/js/uv_islands.js`（前端并查集） |

前端这一条不是偷偷写的：`docs/decisions/ADR-011` 明确写了「后端 `glb_uv_peek` + 前端
`uv_islands.js` 各实现一次」，理由是浏览器里没有 Python。但它**没有进台账**，
所以账上「零个未经解释的重复实现」这句，严格讲不成立——它属于「有解释、未登记」。
两条路：在 `notes` 里给它一条 `status: exception / key_space: uv-corner / 语言 JS`，
并注明 ADR-011；或者把台账口径从「Python 全仓」改成「全语言」，后者会立刻把 `vendor/`
噪音拖进来，不建议。**推荐前者，一条注记即可。**

## 3. 语义分类（按连接关系，不按代码形状）

| relation | 站点示例 | 键空间 | 迁移口径 |
|---|---|---|---|
| mesh_edge | `mesh_health`（已迁） | vertex | E1 计数/大小 |
| bmesh_edge | `mesh_hygiene`（已迁） | vertex | E2 划分 |
| face_shared | `part_join` 三处、`head_align_apply`、`repack`（已迁） | vertex（面索引诱导） | E2 + 有序壳列表 E3 |
| uv_corner | `uv_topology`、`uv_seam_metrics`、`uv_swap_core`、`pmx_peek`…（9） | 角键 | 不能拿 `me.edges` 套；键是角点编号 |
| quantized | `shell_key`、`shell_bbox_match`、`piece_texture`、`weld_remap` | 量化坐标 | 先定精度/舍入/碰撞，再谈连通 |
| pixel / spatial | `pixlib`、`skin_classify` | 像素 / 特征 | 不是图连通，登记例外 |

这张表正好对应你说的六个分类；`DIRECTED` 目前**没有命中**——扫描里没有站点依赖合并方向。
但 `weight_rebind` 的 `ra→rb` 曾让人误读成方向契约，实为编号，已在 B2-3 里钉过。

## 4. 文档审计：三类危险表述的现状

1. **仍把旧实现当推荐实现**：`topology.py:18` 的 docstring 还写着
   「2026-12-11 `131affc` 声称转发但没落」——历史属实，但现在已转发，
   读者会以为仍是坏的。建议改成「已转发（`12f286f`），历史见 docs/1204」。
2. **仍把 root ID 描述为稳定标识**：`weight_ops`/`weight_rebind` 的 docstring 已在 B2-3
   改成「编号不可比、签名才稳定」；盘上没找到第二处仍在这样写的说明。
3. **面共享顶点与边连通混为一谈**：`docs/1121` 记过这个坑（view_selfcheck 初版按共享顶点
   并岛、head_09 报 0 件），是正面案例不是错误；`docs/1123` 同样记了口径混用的代价。
   `docs/1188` 两处仍把 `shell_bbox_match.py` 列为「重复并查集」失败项——它仍是 pending-key，
   表述没错，但读起来像旧账，建议注明「待 B2-7 处理」。

## 5. 建议给台账加的最小字段（先不改格式，只提议）

```json
{
  "domain": "vertex",              // 索引空间
  "relation": "face_shared",       // 连接关系来源
  "consumer_contract": ["shell_sizes", "shell_order"],
  "equivalence": "E2+E3",          // 或 ["E1","E4"]
  "tests": ["test_head_shells_order_is_stable"],
  "commit": "d837bda"
}
```

`notes` 现有 `key_space/semantic/target_api/root_policy/output_policy/compatibility/status/why`
已经覆盖一半；缺的是**等价等级**和**证据指针**（测试名 + 提交号）。这两项是可机器校验的，
值得补；`domain/relation` 与 `key_space/semantic` 有重叠，不建议重复造。

## 6. 闸门怎么落（UF-01…04）

| 闸门 | 现状 | 缺口 |
|---|---|---|
| UF-01 已知实现不许回潮 | 已有（`check` 的 migrated 回潮红） | 无 |
| UF-02 新实现必须登记 | **无** | 需要把 W1+W2 扫描放进 pre-commit。实测这两档在现盘上零误报（3 条噪声全来自更宽的 G 判据），可以直接上；G 与 JS-LEX 只留在盘点工具里，不进闸 |
| UF-03 迁移后仍守消费契约 | 部分（各迁移点的差分测试） | 缺「契约指针」字段，测试名散落在提交信息里 |
| UF-04 文档/台账/代码一致 | 已有（`render` + 文档块过期红） | 无 |

UF-02 是真缺口，也是这次扫描最有价值的产出：**它证明现在的 30 是完整的，但也证明
「新增一处手写并查集」目前不会在 CI 里被拦**——只有等它被 `write` 重算时才会暴露，
而 `write` 是人手动跑的。

## 7. 如果继续，顺序建议

1. 给前端 JS 补一条 exception 注记（一行，不迁移）；
2. 把 W2 扫描 + allowlist 接进 `uf-ledger check`（即 UF-02），这是唯一能防「新代码继续写」的闸；
3. 再回 B2-4 剩余 9 个顶点站点（先分 relation，再逐族迁）；
4. UV 角键 9 个单独建模，不与顶点空间混；
5. 量化键 4 个先定精度契约；
6. 冻结副本 3 个等实验结项或整模板一起动。

没在本次做的事：没有改 `topo_uf_sites.json`，没有提交这些产物，没有动生产代码。
