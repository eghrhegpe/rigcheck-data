# B2-7 第一站：`piece_texture.shells` 键与消费者审计（2026-12-15）

只读审计。未改生产代码，未调 `components`，未改台账 status。

## 0. 六项交付

### 1. 函数与全部调用点

| 项 | 内容 |
|---|---|
| 定义 | `_rigcheck/piece_texture.py:65 def shells(V, F, eps=1e-4)` |
| 调用点 1 | `piece_texture.py:380`（CLI `shells` 子命令）：`sid, n_vert_keys = shells(V, F, a.eps)` |
| 调用点 2 | `piece_texture.py:396`（CLI `export` 子命令）：`sid, _ = shells(V, F, 1e-4)` |
| 外部引用 | **无**。其他脚本只 `from piece_texture import parse_obj, write_obj`（`build_head_crop.py:12`、`build_head_crop_shells.py:12`），没有一处 import `shells` |
| 测试覆盖 | **无**。`cleanroom_audit.py:64` 已自记「piece_texture 手动跑，无测试覆盖」 |

### 2. 原始键构造表达式

```python
key = np.round(V / eps).astype(np.int64)      # 每顶点一个 3 元整数向量
d, nk = {}, np.zeros(len(V), int)
for i, k in enumerate(map(tuple, key)):
    if k not in d: d[k] = len(d)
    nk[i] = d[k]                              # nk: 顶点 -> 键 id
```

一条边界必须先说清：**`round(V/eps)` 与 `round(V,4)` 不是同一个函数**。实测：

| x | `round(x/1e-4)` | `round(x,4)` | 是否等价 |
|---|---|---|---|
| 5e-05 | 0 | 0.0001 | 否 |
| 2.5e-4 | **2** | 0.0003 | 否 |
| 3.5e-4 | **4** | 0.0003 | 否 |
| 1.23455 | 12346 | 1.2346 | 否 |

所以不能把 `_pos_ids`（`round(x,4)`）当成它的等价物直接套用——先除后 round 的浮点路径不同。

### 3. 键依赖的数据字段

只依赖 **`V`（顶点三维坐标）**。`F` 里每个元素是 `(顶点下标列表, vt 下标列表)`，`shells` 只读第一个分量；
第二分量（UV/`vt`）在函数内**完全未使用**。因此键**不含** UV、材质、法线、顶点原始下标。

### 4. 键到分组的完整流程

1. 顶点 → 量化位置键（去重得 `len(d)` 个节点）；
2. 每个多边形内部对"该面各顶点的键 id"做**星形合并**（`par[find(first)] = find(b)`，即 `ra→rb`）；
3. 每个面的代表元取**其首顶点的键根** `f(nk[vi[0]])`（同面各键已被合并，取哪个都一样）；
4. 返回 `(per_face_roots, len(d))`。

连通关系：**同键等价类** 在"共面"这条超边上做传递闭包。由于键相等本身就是等价关系（`__eq__` + 哈希），
传递性天然成立，不存在 R4 那种"量化 UV 位置撞上即连"的额外语义。所以它是标准的连通分量问题，
不是分桶问题——这一点与 `key 相等只用于分桶` 的候选情形不同。

### 5. 消费者对分组编号的使用

| 消费者 | 用法 | 是否把根号当编号 |
|---|---|---|
| CLI `shells`（L380–391） | `set(sid)` 枚举组 → 每组算面数与质心 → **`dict(shell=int(s), …)`** → 按 `-faces` 排序打印；`--json` 落盘 | **是**。根号原样进 JSON 字段 `shell` |
| CLI `export`（L396–397） | `want = [int(x) for x in --shells 拆分]`；`sel = [s in want for s in sid]`，交给 `write_obj(sel=…)` 按面过滤 | **是**。根号是用户手工输入的**选择器** |

根号 = 量化位置 id（0..`len(d)`-1），不是壳序号：真件上取值范围 `[150, 25631]`，而壳数只有 41。
模块 docstring 的用法示例 `--shells 16401,22986` 就是这种 id 的形态。

**E 级判定**
- 划分层面：**E2 成立**。面序打乱、顶点序号重排，分区都不变（实测 `True`）。
- 编号层面：**接口级 E3，无历史数据级 E3**。根号是 CLI 选择器 + JSON 字段，属对外接口；
  但仓库内无任何持久化基线或已发表文档引用过具体壳号（`grep --shells [0-9]` 与 `vert_keys=` 在 `*.md` 全无命中），
  唯一"历史引用"是 docstring 的示例。
- **根号值不稳定**：面序打乱后 `sid` 逐位不同；顶点重排后整体变形（最大根号 25,631 → 25,129）。分区不变、编号必变。

### 6. 固定小夹具（同键合并 / 异键分离）

```python
V = [[0,0,0],[1,0,0],[0,1,0],  [1,0,0],[2,0,0],[1,1,0],  [9,0,0],[10,0,0],[9,1,0]]
F = [([0,1,2],[]), ([3,4,5],[]), ([6,7,8],[])]
→ sid = [4, 4, 7], n_keys = 8
```

- 前两面共享量化位置 `(1,0,0)`（9 顶点里该位置重复一次）→ 合并成同一壳；
- 第三面位置孤立 → 独立壳；
- `n_keys = 8` 而不是 9：**重复位置只算一个节点**；
- 同一夹具加一个不被任何面引用的顶点 → `n_keys 8→9`、壳数 `2→2`；`F=[]` 时 `n_keys` 仍是 8。

即 **第二返回值是"唯一量化位置数"，不是壳数**，且**计入未引用顶点**。变量名 `n_vert_keys` 诚实，但打印成
`vert_keys=` 容易被读成壳数——这一条要写进文档，不然下一个读输出的人会误判。

## 1. 八问逐条

| 问题 | 答案 | 证据 |
|---|---|---|
| `n` 是什么 | 输出数组长度 = `len(F)`（按面）；节点域是唯一量化位置数 `len(d)` | 源码 L67/L86 |
| 键是什么 | 3 元 `np.int64` 向量（`round(V/eps)`）的 `tuple` | L66–68 |
| 是否量化 | 是，且**先除后 round**，`eps` 由 `--eps` 配置（默认 1e-4） | L66、L355 |
| 相等判据 | 整数向量精确相等（Python `tuple.__eq__` / 哈希）；无容差 | L69、L83 |
| 一对多/多对一 | 无。顶点→键是函数；键→顶点是多对一（正常分组） | 夹具 `n_keys 8 < 9 顶点` |
| 未引用节点 | **有**，且计入第二返回值 | 夹具 `8→9` |
| 是否传递闭包 | 是，且因为键相等本身是等价关系，闭包天然成立 | 两片位置全同 → 1 壳 |
| 消费者用编号/顺序/方向 | **是**：根号进 JSON `shell` 字段、作为 `--shells` 选择器；输出按 `-faces` 排序 | L386、L396 |

## 2. 结构化审计卡

```python
audit = {
    "site": "piece_texture.shells",
    "source": "piece_texture.py:65 (callers: :380 CLI shells, :396 CLI export)",
    "callers": ["shells 子命令（打印+JSON，按 -faces 排序）", "export 子命令（--shells 选择器）"],
    "key_space": "quantized-position（3 元整数向量）",
    "node_domain": "V 的唯一量化位置；节点数 len(d)，含未被面引用的顶点",
    "key_definition": "tuple(np.round(V/eps).astype(np.int64))；eps 默认 1e-4、可配",
    "equivalence_rule": "整数向量精确相等（无容差）",
    "transitive": True,              # 键相等是等价关系，传递性由构造保证
    "unreferenced_nodes": "计入 len(d)，但不进壳数",
    "output_type": "(ndarray[int] len(F) 的每面根号, int len(d))",
    "consumer_contract": "根号=对外编号（JSON shell 字段 + --shells 选择器）；分区 E2 不变，编号随面序/顶点序变化",
    "E1": "成立（壳数 41 @ golden，eps=1e-4）",
    "E2": "成立（面序打乱、顶点重排后分区均不变）",
    "E3": "接口级成立、历史数据级未成立（无已发表壳号；仅 docstring 示例）",
    "E4": "未验证（未比较 dtype/异常/副作用：本函数无异常路径，但空 F 返回 shape=(0,)，单顶点面无报错）",
    "target_api": None,              # 见 §3，未定
    "decision": "pending",
    "evidence": [
        "reports/uf_scan_2026-14/piece_texture_probe.py（本次新增，可复跑）",
        "golden 41 壳 / 25,820 唯一量化位置 = 25,820 顶点（该资产上量化未产生焊接）",
        "eps 敏感：1e-3→21 壳，1e-4→41 壳，1e-5→41 壳",
    ],
}
```

## 3. 迁移候选与风险（未执行，供裁决）

| 方案 | 做法 | 后果 |
|---|---|---|
| A. `UnionFind(n_keys, root_of_a=True)` | 只换并查集容器，合并顺序照旧（按 F 序、面内星形） | 根号**逐位不变**，但本质是"为复现旧编号重放旧顺序"= R3-B 的老问题：没有净收益 |
| B. `components(n_keys, edges)` | 用统一原语 + 体积降序重编号 | 分区不变、根号全变 → `--shells 16401` 与 JSON `shell` 全废；需显式编号迁移方案 |
| C. 保持 `exception` | 不动代码，登记口径 | 站点数不减；但避免一次无收益的接口破坏 |

三个事实支撑"倾向 C"（**尚未写台账**）：

1. 该站点与 R3 同型：编号是选择器，且编号值来自合并顺序；
2. 与 `shell_of_vertices`（`uv_area_budget`，41 壳）在 golden 上**读数相同但语义不同**——
   前者是"面共享量化位置"，后者是"面共享顶点"；在本资产上两者恰好等价（25,820 顶点全部位置互异），
   换一个带重复顶点的资产就会分叉。所以**不能因为 41 = 41 就宣称两者同族**。
3. `round(V/eps)` 不能换成 `round(x,4)`，`eps` 还是可配参数——迁移必须连量化函数一起保持原样，
   这进一步压缩了"换原语"的收益。

## 4. 若将来要做，必须先补的两件事

- 一次**编号迁移方案**（`--shells` 兼容层：接受旧 id 或打印映射表），否则 B 方案是破坏性变更；
- 输出层加一行"dense 壳序号 ↔ 根号"对照，让用户不再依赖内部 id——但这本身是接口变更，需单独立项。

## 5. 本轮没做的事

- 未改 `piece_texture.py`，未调 `components`，未改台账 status（仍 `pending-key`）。
- 未审 `shell_key` / `shell_bbox_match` / `weld_remap`（按裁决逐站推进）。
- 未做负向控制（迁移阶段才需要；本轮只读）。