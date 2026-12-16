# B2-7 第三站：`shell_bbox_match` 审计（2026-12-15）

只读审计。未改 `shell_bbox_match.py`，未改台账 status（仍 `pending-key`），未预设 target API。

## 0. 这一站有两层，必须先拆开

| 层 | 函数 | 性质 |
|---|---|---|
| 连通层 | `shells(V, F)`（`:37`） | `round4` + `rb→ra` 的并查集，**与 `shell_key.shells` 同键同向的第三份副本** |
| 匹配层 | `match(src, dst)`（`:91`） | 穷举 n×m → 按 score 升序 → **贪心一对一占用** |

台账登记的站点是 `shell/shell_bbox_match.py::shells.find`，即**只有连通层在迁移范围内**。
匹配层不是连通分量问题（它是有冲突约束的指派问题），**不得**顺手迁进 `components`。

## 1. 四个必答问题（全部实测，不是读码推断）

### 1.1 候选关系：穷举 n×m，且**没有阈值**

```python
for i, a in enumerate(src):
    for j, b in enumerate(dst):
        ...  pairs.append((score, i, j, dist, iou, frac))
pairs.sort(key=lambda x: x[0])
```

- 每个 (i,j) 都产出一个候选，**没有任何 `if dist > tol: continue`**（对比 `shell_key.match` 有 `dist > tol` 与面数容差）；
- 因此只要两侧壳数相同，必然凑满 `n` 对，与几何是否合理无关。

实测（真件之外的合成件）：

| 场景 | src 壳 | dst 壳 | 结果 |
|---|---|---|---|
| 一块在 0、一块在 1000，dst 只有 0 处的 | 2 | 1 | `pairs=[(0,0,dist=0.0)]`、`unmatched_src=[1]` |
| 两块在 0 与 5，dst 两块在 500 与 505 | 2 | 2 | **`matched=2`**，距离 495 / 505，`unmatched=[]` |

即：距离 500 的两块壳照样被"匹配"上。这个工具的语义是**强制配对 + 打分排序**，不是"是否匹配"的判据。

### 1.2 非传递性：旧实现里**不存在布尔关系**

问"A-B 成立、B-C 成立、A-C 不成立时怎么处理"，前提就不成立：代码里没有 `match(a,b) -> bool`。
它一次性为所有对算 score，再全局排序。

实测 A(0)、C(0.18) 两块 src 对一块 B(0.09) 的 dst（A-B 与 C-B 等距）：

```
pairs=[(0, 0, dist=0.09, score=0.5702)]   unmatched_src=[1]
```

选中的是 `i=0`（插入序在前）——等分时靠**遍历顺序**决胜，而不是靠任何传递性规则。
所以这一站不需要 A-B-C 传递夹具来"证明非传递"；需要的是**等分决胜规则**与**分数序 ≠ 距离序**两条。

### 1.3 匹配策略：分数贪心 + 一对一占用，**不是最优分配**

```python
pairs.sort(key=lambda x: x[0])          # 只按 score
for score, i, j, ... in pairs:
    if i in used_s or j in used_d: continue
```

- 无回溯、无匈牙利、无全局最优；
- 排序键只有 `score`，并列时按插入序（`i` 主序、`j` 次序）决胜；
- `score = dist / diag(src) + 0.5*(1-IoU) + 0.2*(1-面数比)`。

关键实测：**score 序可以压过距离序**。dst 是 size=10 的大方块在原点；src 有两块——
`i=0` 在 0.5 处但 size=0.2（近、但 IoU 与面数比都差），`i=1` 在 3.0 处且 size=10（远、但形状完全一致）：

```
pairs=[(1, 0, dist=3.0, score=0.404)]    unmatched_src=[0]
距离序（近→远）[(0.5, 0), (3.0, 1)]
```

被选中的是**距离更远**的那块。所以"按距离最近匹配"这个直觉在这个函数里是错的。

### 1.4 输出身份：`src/dst` 是本次运行的壳 id

- `pairs[].src/dst` = `src[i]["shell"]` / `dst[j]["shell"]`，即 `shells()` 里的密集 id；
- `unmatched_src/dst` 也是 id 列表；
- `--json` 直接把整份 report（含 `pairs`）打到 stdout。

壳 id 的来源与 `shell_key` 相同：`ids = {r: i for i, r in enumerate({r for r in roots})}` —— 集合迭代序。
真件上自匹配：`matched=41`、最大质心距 0.0000、`src==dst` 的对数 **41/41**（两侧同一份数据、同一序）。

消费者：**无**。全仓没有任何 `.py` 读它的输出；`*.md` 里只有工具索引一行（`备用(2)`）与审计记录。
所以 id 同样是"一次运行内的局部索引"。

## 2. E 级判定（只针对连通层 `shells()`）

| 层 | 判定 | 证据 |
|---|---|---|
| E1 | 成立 | golden 41 壳，faces 前五 `[13493,7706,5563,3936,2812]` |
| E2 | 成立（与 `shell_key.shells` 逐项相同：同键、同合并方向、同遍历顺序） | faces 多重集相同；两侧同源代码 |
| E3 | 接口级存在（`--json` 落 `pairs[].src/dst`）、历史数据级不存在 | 无消费者、无存档、无已发表壳号 |
| E4 | 未验证 | 未比 dtype/异常/副作用；已知输出字段为 `shell/faces/verts/bbox_*/centroid`，bbox 与质心已 `round(4)` 成 list |

## 3. 结构化审计卡

```python
audit = {
    "site": "shell/shell_bbox_match.py::shells",
    "source": "shell/shell_bbox_match.py:37（callers: :142 main；match 在 :91 不是本站在范围）",
    "callers": ["main CLI（--json 打印 pairs）"],
    "key_space": "quantized-position（round4 三元组）",
    "node_domain": "被面引用的唯一 round4 位置；未引用顶点不建节点",
    "key_definition": "tuple(np.round(V[i], 4).tolist())，与 shell_key 完全同式",
    "equivalence_rule": "元组精确相等（无容差）",
    "transitive": True,
    "unreferenced_nodes": False,
    "output_type": "list[dict]: shell(int 密集 id) / faces / verts / bbox_min / bbox_max / centroid（后三项 round4 的 list）",
    "consumer_contract": "仅 CLI 使用；pairs[].src/dst 是本次运行壳 id；全仓无读取方",
    "E1": "成立（41）",
    "E2": "成立（与 shell_key 同分区）",
    "E3": "接口级存在、历史数据级不存在",
    "E4": "未验证",
    "target_api": None,
    "decision": "pending",
    "evidence": [
        "reports/uf_scan_2026-14/shell_bbox_probe.py（本次新增，可复跑）",
        "无阈值：等数量全远 → matched=2，距离 495/505",
        "score≠距离：远而形状一致的块胜出",
    ],
}
```

## 4. 这一站真正的迁移问题不是"换 UF"，是"第三份副本"

`shell_key.shells`、`shell_bbox_match.shells`、`piece_texture.shells` 三者：

| | 键 | 合并方向 | 输出 | 额外字段 |
|---|---|---|---|---|
| shell_key | `round4` | rb→ra | list[dict]，centroid/bbox 为 ndarray | — |
| shell_bbox_match | `round4` | rb→ra | list[dict]，centroid/bbox 为 round4 list | `verts` |
| piece_texture | `round(V/eps)` | ra→rb | (每面根号, len(d)) | — |

前两者**除输出后处理外逐行同构**。所以第三种做法是"两个文件各自调 `components`"，那只是把重复实现从"并查集"搬到"键构造 + 记录装配"，站点数减 2、重复没减。

候选（未裁决）：

| 方案 | 做法 | 代价 |
|---|---|---|
| D. 共享一个壳函数 | 抽 `shell_key.shells(V,F,with_verts=False)` 或独立 helper，`shell_bbox_match` 调用它 | 输出契约要统一（`verts`、ndarray vs list），需改一处调用方 |
| E. 各自换原语 | 两个文件各调 `components`/`lazy_union_find`，保留各自记录装配 | 站点数 -2，但键构造仍两份 |
| F. exception | 不动 | 站点数不减 |

我倾向 **D**：真正重复的是"位置量化 + 面连通 + 壳记录"整段，而不是里面的 8 行 find/union。
但 D 会动 `shell_bbox_match` 的输出字段形态（ndarray → list 或反之），属于接口变更，需你单独批。

## 5. 本轮没做的事

- 未改 `shell_bbox_match.py`，未动台账。
- 未审 `weld_remap`（第四站）。
- `match()` 的指派策略（无阈值、贪心、score≠距离）已实测记录，但**不属本站迁移范围**，如需改语义应单独立项。