# B2-7 第二站：`shell_key.shells` 键与消费者审计（2026-12-15）

只读审计。未改生产代码，未调 `components`，未改台账 status（仍 `pending-key`）。

## 0. 六项交付

### 1. 函数与全部调用点

| 项 | 内容 |
|---|---|
| 定义 | `_rigcheck/shell/shell_key.py:27 def shells(V, F)` |
| 调用点 1 | 同文件 `:56`（`cap_top` 内）——先三角化再调 |
| 调用点 2 | 同文件 `:145`（`main` CLI，同一对 src/dst 各调一次） |
| 外部引用 | 无。`build_head_crop.py:23`、`build_head_crop_shells.py:25` 只取 `shell_key.cap_top`；`dojo.py:309` 只取 `shell_key.load_obj` |
| 测试覆盖 | 无（`tests/` 下无 shell_key 用例） |

### 2. 原始键构造表达式

```python
keys = [tuple(np.round(V[i], 4).tolist()) for i in range(len(V))]
```

每坐标独立 `round4`（单位米 → 0.1 mm 粒度）。**与 `piece_texture` 不是同一个量化**：

| | `piece_texture.shells` | `shell_key.shells` |
|---|---|---|
| 量化 | `np.round(V / eps).astype(int64)`，`eps` 可配 | `np.round(V[i], 4)`，位数写死 |
| 实测分歧 | `x=2.5e-4` → 2 | `x=2.5e-4` → 0.0003 |
| 合并方向 | `par[ra] = rb`（ra→rb） | **`parent[rb] = ra`（rb→ra）** |
| 输出 | `(每面根号数组, len(d))` | `list[dict]`（密集 id + 质心 + bbox） |
| 编号顺序 | 无（根号=位置 id） | **`{r for r in roots}` 的集合迭代序（哈希序）** |

### 3. 键依赖的数据字段

只依赖 `V[i]`。`F` 只用 `t[0]/t[1]/t[2]` **三个下标**——`shells` 不读 UV，也不读第四个及以后的顶点。

两处格式约束（函数签名都没表达）：

1. **只接受 ndarray**：`F` 被用于布尔掩码 `F[sid == s]`，传 list 直接 `TypeError`；且 ndarray 必须矩形，
   所以实际输入只能是"全三角"或"全 quad"，混排连构造都会失败。
2. **只有前三个顶点参与合并**：`union(t[0],t[1])`、`union(t[1],t[2])`，第 4 个及以后的顶点
   **不参与连通，但仍进质心/bbox 统计**。实测：两个 quad 只共享"第一 quad 的第 4 个顶点" → **2 壳**；
   同样几何三角化后 → **1 壳**。即输入格式决定读数，且不报错。

现有两条调用路径都安全（`load_obj` 已扇形三角化、`cap_top` 入口先三角化），但这是潜在雷。

### 4. 键到分组的完整流程

1. 每顶点 → `round4` 三元组（`keys` 对全部 `V` 预计算，但 `parent` 只在面里懒建）；
2. 每个三角形 `union(k0,k1)`、`union(k1,k2)`，方向 `parent[rb] = ra`；
3. `roots = [find(keys[t[0]]) for t in F]`（每面取首顶点键根）；
4. `ids = {r: i for i, r in enumerate({r for r in roots})}` ← **密集编号来自集合迭代**；
5. 按 `range(len(ids))` 逐壳统计 `faces`、`centroid`、`bbox_min/max`，返回 list。

连通关系与 `piece_texture` 同型：**同键等价类 + 共面传递闭包**，键相等本身是等价关系，传递性由构造保证。
节点域是"被面引用到的量化位置"，**未引用顶点不建节点**（实测加 1 个孤立顶点，壳数不变）。

### 5. 消费者对编号的使用

| 消费者 | 用法 | 是否把 id 当编号 |
|---|---|---|
| `cap_top`（`:50`） | `keep = {s['shell'] for s in ss if bbox_min[1] >= y_min}`；再按质心最近找 `ss[j]['shell'] in keep` | 只用**成员集合**，且依赖不变量 `ss[i]['shell'] == i`（实测成立） |
| `main`（`:145`） | `r = match(s1, s2)` → `sm.update(r)` → 打印/`--json` 落盘 | **是**。`pairs[].src/dst`、`unmatched_src/dst` 都是 `s1`/`s2` 的**列表下标**，即密集 id |
| `match`（`:71`） | 贪心一对一：`order.sort()` 按 `(dist, -face_ratio, i, j)` 后依次取未用对；一对多归"合并"、一对多归"拆分"，另有 bbox 包含兜底 | 下标参与排序 tie-break，但语义上只当索引 |

存档情况：`shell_delta` / `merged_count_estimate` 在 `*.json`、`*.md` 里**零命中**，无已落盘 dry-run 结果可被破坏。

### 6. 固定小夹具（同键合并 / 异键分离）

```python
V = [[0,0,0],[1,0,0],[0,1,0],  [1,0,0],[2,0,0],[1,1,0],  [9,0,0],[10,0,0],[9,1,0]]
F = [[0,1,2],[3,4,5],[6,7,8]]
→ 壳数 2，shell ids=[0,1]，faces=[2,1]
```

- 前两面共享 `(1,0,0)` → 合并；
- 第三面位置孤立 → 独立；
- 加一个不被任何面引用的顶点 → 壳数仍 2（未引用顶点不建节点）；
- `F=[]` → 返回 `[]`（不抛异常）。

## 1. 八问逐条

| 问题 | 答案 | 证据 |
|---|---|---|
| `n` 是什么 | 节点域=被面引用的唯一 `round4` 位置；返回长度=壳数 | `:37`、`:41` |
| 键是什么 | 3 元 `float` 元组的 `tuple` | `:37` |
| 是否量化 | 是，`np.round(V[i],4)`，位数写死不可配 | `:37` |
| 相等判据 | 元组精确相等（`==`/哈希）；无容差 | `:37` |
| 一对多/多对一 | 无。顶点→键是函数 | 夹具 |
| 未引用节点 | **不建**（懒建 + 只从面进入） | 夹具 `壳数 2→2` |
| 是否传递闭包 | 是，键相等是等价关系 | — |
| 消费者用编号/顺序/方向 | **用编号**：JSON `pairs[].src/dst` 即密集 id；`cap_top` 用成员集合 + `ss[i]['shell']==i` 不变量 | `:46`、`:97`、`:120` |

## 2. 结构化审计卡

```python
audit = {
    "site": "shell/shell_key.py::shells",
    "source": "shell/shell_key.py:27（callers: :56 cap_top、:145 main）",
    "callers": ["cap_top（只用壳成员集合 + ss[i]['shell']==i）", "main→match→JSON（pairs[].src/dst 是密集 id）"],
    "key_space": "quantized-position（round4 三元组）",
    "node_domain": "被面引用的唯一 round4 位置；未引用顶点不建节点",
    "key_definition": "tuple(np.round(V[i], 4).tolist())，位数写死 4",
    "equivalence_rule": "元组精确相等（无容差）",
    "transitive": True,
    "unreferenced_nodes": False,      # 不进节点域，也不进壳数
    "output_type": "list[dict]: {shell:int 密集 id, faces:int, centroid:(3,), bbox_min:(3,), bbox_max:(3,)}",
    "consumer_contract": "分区 E2 不变；密集 id 顺序=根元组集合迭代（哈希序），面序一变 id 归属就变；JSON 里 pairs[].src/dst 是这种 id",
    "E1": "成立（golden 41 壳；faces 前五 [13493,7706,5563,3936,2812]）",
    "E2": "成立（面序打乱、顶点重排后按面下标映射回去分组完全相等）",
    "E3": "接口级成立、历史数据级未成立：id 进 JSON，但**从来就不稳定**（面序变→逐 id 的 faces 序列变），仓库内无任何已落盘/已发表 id",
    "E4": "未验证（未比 dtype/异常/副作用；已知：多边形面只取前三个顶点、cap_top 只吃 (vi,vt) 格式）",
    "target_api": None,
    "decision": "pending",
    "evidence": [
        "reports/uf_scan_2026-14/shell_key_probe.py（本次新增，可复跑）",
        "golden：25,820 顶点 / 49,895 面 / 41 壳；唯一 round4 位置 25,820（该资产上量化未产生焊接）",
        "面序打乱：壳数 41→41、faces 多重集不变，但逐 id 的 faces 序列改变",
        "root 集合取值随面序变化（|R| 41→41），因为合并方向与顺序都会换代表元",
    ],
}
```

## 3. 与 `piece_texture` 的关系：同资产读数相同，不是同一个站点

两者在 golden 上都是 **41 壳**，`faces` 多重集也相同，因为该资产 25,820 个顶点位置两两互异——
**量化等于没焊**，于是"面共享量化位置"退化成"面共享顶点"，三个口径（含 `shell_of_vertices`）读数相同。

换一个带重复顶点的资产立刻分叉：`piece_texture` 用 `round(V/eps)` 且 `eps` 可配（`1e-3` → 21 壳），
`shell_key` 用写死的 `round4`，两者对 0.00025 这类边界值的归类不同（见 §0.2 表）。

所以 **41 = 41 不能作为同族证据**，也不能拿一个的 golden 去验另一个。

## 4. 迁移候选（未执行，供裁决）

| 方案 | 做法 | 后果 |
|---|---|---|
| A. 原样重放 | `UnionFind` + 保留 `rb→ra` + 保留 `{r for r in roots}` 迭代映射 | id 可逐位不变，但等于把哈希序写进代码：不可读、不可文档化，明确否决 |
| B. 迁移 + 编号改首见序 | `lazy_union_find`（键是元组，天然适配）+ 按面首见序给密集 id | 分区不变（E2 已证）；**id 值必变**，且从此确定、可文档化；`cap_top` 只比成员，安全；JSON `pairs[].src/dst` 变，但无存档 |
| C. exception | 不动代码，登记理由 | 站点数不减；避免一次接口变更 |

关键事实：**任何迁移都会改 id**。`lazy_union_find` / `UnionFind` 的合并方向都是 `ra→rb`，与这里的 `rb→ra` 相反，
根元组取值必然变化，哈希序也就跟着变。所以"保住旧 id"只能靠 A 那种重放，没有第三条路。

从治理角度我倾向 **B**，理由：这里的 id 不像 R3 那样是"业务编号"——它连面序都不稳，没有任何可继承内容；
把它改成首见序是**把隐性哈希序换成显性规则**，属于改善而非破坏，代价是要在文档里写一句
"`shell` id 是壳在面遍历中的首见序号，仅供当次运行内引用"。

若你不接受任何 id 契约变更，则选 **C**，理由同样充分：现有实现 22 行、无外部 import、无测试、无存档，
迁移的收益只有"少一处手写并查集"。

## 5. 顺带发现的两处格式契约不一致（与迁移无关，建议单独修）

1. **两套面表格式互补排斥**：`shell_key.load_obj` 返回三角化 ndarray，`shells` 要 ndarray（`F[sid==s]`），
   而 `cap_top` 内部 `for vi, _ in F` 只要 `(vi, vt)` 元组列表。实测把 `load_obj` 结果喂 `cap_top` → `ValueError`，
   把 `(vi, vt)` 列表喂 `shells` → `TypeError`。同一文件里两个函数接受相反格式，签名都没写。
2. **多边形欠连**：quad 的第 4+ 个顶点不参与合并、却计入质心/bbox。实测两个共享第 4 顶点的 quad → **2 壳**，
   三角化后 → **1 壳**。当前调用方都先三角化，属潜在雷。

## 6. 本轮没做的事

- 未改 `shell_key.py`，未调 `components`/`lazy_union_find`，未改台账 status。
- 未审 `shell_bbox_match` / `weld_remap`。
- 未做负向控制（迁移阶段才需要）。
---

## 7. 窄口径消费者审计：JSON 里的 `src/dst` 到底是不是持久身份（2026-12-15 补）

| 查项 | 结果 |
|---|---|
| 代码读取该 JSON 的 | **无**。`grep unmatched_src/unmatched_dst/shell_delta/merged_count_estimate` 在 `*.py`、`*.md`、`*.yml`、`*.sh` 全仓只命中一处**存档产物**与被审文件本身 |
| 存档产物 | `_archive/work-2026-12-10/_rigcheck/.work/trials/t3_w0/out/shell_key_dryrun.json`：只有 `src_shells/dst_shells/matched/merged/split/unmatched_*` 的**计数**，**没有 `pairs` 数组**，因此不含任何 shell id；且无任何脚本引用这个路径 |
| 是否被后续运行复用 | 否。`main` 每次重新 `shells()` + `match()`，不读旧结果 |
| `unmatched_*` 是否当稳定身份 | 否。无读取方；当前实现返回 id 列表，存档里的旧版返回计数，说明这一字段也从未被下游依赖 |
| 以旧 id 为键的人工配置/报告/脚本 | 无。`*.md` 里 `shell_key` 只出现在工具索引与审计记录中，没有任何壳号 |

结论：`pairs[].src/dst` 与 `unmatched_*` 是**一次运行内的局部索引**，没有持久引用。

按裁决条件，B 方案的前置风险关闭：
- 使用统一连通分量原语；
- 显式采用首见序编号；
- 文档声明 `shell id` 仅本次运行有效；
- 不兼容旧哈希序编号；
- 不为复现旧编号重放旧合并顺序。

**状态：B 已获有条件批准，本轮不执行代码修改**（等四站摸排收口后按单站提交推进）。

## 8. 实施结果（2026-12-15，用户批准 B 方案后执行）

改动只有三处，其余一字未动：

1. 本地 `parent/find/union` → `core.topo.lazy_union_find()`（键集合边扫边建，**最小替换**；
   不换成 `components`，因为这里没有预存边表，物化边表反而是新负担）。
2. 取号：`ids = {r: i for i, r in enumerate({r for r in roots})}` → 面首见序循环。
3. docstring + docs/1204 R7 声明：`shell` / `pairs[].src/dst` / `unmatched_*` 只在**本次运行内**有效。

保留：`round(V[i],4)` 键、懒建节点域（未引用顶点不建节点）、三角内星形并（0-1、1-2）、
`shells()` 的字段/类型/结构、`cap_top` 的成员判据。

### 新编号规则

遍历面列表，某个壳第一次出现时领下一个号；壳号 = 0..k-1 连续。**不排序、不枚举 set、不重放旧顺序**。

golden 实测：旧序 `faces` 前四 `[82, 51, 76, 7706]`（哈希序，与面数无关），
新序前四 `[2085, 51, 49, 48]`（= 面序首见）。41 个壳里 **38 个号变了**。

### 固定真值

| 验收 | 读数 |
|---|---|
| golden 41 壳面数（按新编号顺序） | `[2085,51,49,48,914,5563,2812,2460,306,7706,13493,76,70,488,76,78,76,3936,30,238,376,29,30,178,328,986,2144,48,50,871,2463,78,30,29,30,330,134,331,661,82,132]`，和 `49,895` |
| 7 条夹具 | 壳数/faces 全钉死；`round4_boundary` = **2 壳**（几何差 5.1e-5，按距离会焊） |
| 首见序夹具 | `faces = [3,5,1]`（与「按面数排」相反） |
| 随机差分 | 150 组三角网格，分区指纹（faces/centroid/bbox 多重集）与冻结旧实现全等 |
| `cap_top` | 成员逐面相同，20123 / 20123 |
| `match` 消费者 | 旧号按质心双射映射后，自匹配 41 对配对集合完全相同；交叉 old→new 41/41 对角、零 unmatched |

负向控制（`reports/uf_scan_2026-14/shell_key_negctl.py`）4/4 被抓出：
哈希序编号 → 首见序断言红（`[5,1,3]`）；星形并缺 0-1 或 1-2 任一 → `vertex_shared_at_t2` 2 壳红；
`round(...,3)` 键 → `round4_boundary` 1 壳红；未引用顶点占号 → 1 壳变 2 壳红。

### 消费者输出差异（`main → match → JSON`）

结构、键名、计数全不变，**只有 `src`/`dst`/`unmatched_*` 里的数字换了一套标号**。golden 自匹配实例：

| | pairs[0] | pairs[1] |
|---|---|---|
| 旧 | `src=0, dst=0, src_faces=82` | `src=1, dst=1, src_faces=51` |
| 新 | `src=0, dst=0, src_faces=2085` | `src=1, dst=1, src_faces=51` |

即：同一个 `src=0` 指向的壳换了（82 面 → 2085 面）。因为 `src` 是列表下标、列表顺序随编号变，
任何按 `src/dst` 存档或比对的脚本都必须重跑。全仓无此消费者（唯一存档是 v0 计数、无 `pairs`）。

### 台账

- `shell/shell_key.py::shells.find` → `migrated`（站点随内联 `find` 消失，站点数 18/16 → **17/15**）。
- `piece_texture.py::shells.f` → `exception`（已裁定事项登记补齐，代码未动）：量化式 `round(V/eps)` ≠
  `round(V,4)`、合并方向相反、**ID 是用户手输选择器**；future 字段写明若迁移必须先设计编号映射/版本化。
- 现读数：migrated 28 / exception 6 + 跨语言 1 / pending 8（冻结批次 3 / UV-face 4 / 量化坐标 1）。

### 提交

工具仓 `605a439`（3 路径，`attrib_scope commit` 回读 HEAD 通过，钩子内 4 文件 PASS、台账 index 17/15 错误 0）；
主仓 `27f8666`（docs/1204 新增 R7 + 收口表更新）。

### 已知边界

- `match()` 未动（不属迁移范围）：它的贪心/打分/等分靠插入序，仍未裁决。
- `shell_bbox_match.shells`（第三份同构实现）本轮未动——按用户顺序，下一步单独评估。
