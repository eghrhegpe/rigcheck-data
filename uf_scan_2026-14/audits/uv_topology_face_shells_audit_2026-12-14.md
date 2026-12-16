# 源码审计：`uv/uv_topology.py::face_shells`（B2-6 第二站）

> 只审计，不迁移。下面每条结论都附源码证据或实测读数，没有凭函数名推断。

## 0. 一句话结论

节点空间是**面**，连接判据是**共享边**（任意共享重数都并），与「共享顶点」无关；
输出是**有序的** `list[list[int]]`（大壳在前、并列按首面下标），而 `uv_verdict` 直接把
`shell_detail[0]` 当**主壳**用——所以这站的 E3 是硬契约，不是可选项。

## 1. 签名与数据契约

```python
def face_shells(vi, ef):   # vi: (nf,3) int, 0-based；ef: {(min,max): [fi,...]}
```

- `ef` 不是内部现算，而是**调用方传入**（`edge_table(vi)` 或 `report()` 里内联重建的同一形态）。
  因此 `ef` 本身就是契约的一部分：迁移**不能**抛弃它去从 `vi` 重建，否则遇到调用方自定义的
  `ef`（例如只保留部分边）会算出不同的壳。
- 面固定按三元组读（`a,b,c = int(vi[fi,0..2])`），不支持 n-gon。
- 空输入：`nf=0` → `[]`；`ef` 为空 → `nf` 个单面壳（每个面各成一块）。

## 2. 连接关系：边共享，不是顶点共享（这是最大陷阱）

代码只做一件事：对 `ef` 的每个边桶 `fs`，把 `fs[0]` 与其余面逐个 union。所以

- 一条边挂 2 个面 → 两面同壳；
- 一条边挂 3+ 个面（**非流形边**）→ 全部并进同壳；
- 两个面只共享**一个顶点**、没有共享边 → **不同壳**。

实测（直接跑现实现）：

| 输入 | 结果 |
|---|---|
| `[[0,1,2],[2,3,4]]`（只共享顶点 2） | **2 个壳**（按顶点共享会得 1 —— 语义就变了） |
| `[[0,1,2],[1,0,3],[0,1,4]]`（三面共边 0-1） | 1 个壳，size 3 |
| `[[0,0,1],[0,1,2]]`（退化面，重复顶点） | 1 个壳（`(0,1)` 这条边把两面接上） |
| `baselines/src_snap/matsuri_school4_src.obj` | 49,895 面 → **62 壳**，前五 [11871, 7400, 5487, 3817, 2812] |

结论：它的语义是 **face-space / edge-shared**，不是 `seam_zones` 的「面内顶点成链」，
也不是 `chart_id` 的「共享边 + UV 相等」。三者都是「面为节点」，但判据各不相同。

## 3. 输出契约（含消费者证据）

- 形态：`list[list[int]]`，每块内面下标**升序**（`for fi in range(nf)` 顺序 append）。
- 顺序：`sorted(buckets.values(), key=len, reverse=True)`。Python 排序稳定，并列时保持
  `buckets` 的插入顺序 = **首面下标升序**。即：`(-len, min_face_index)` 字典序。
- 无 dtype / shape（纯 Python）；无负标签概念。

消费者两处，都吃顺序：

1. `uv_topology.report()`：`shell_detail = [shell_report(...) for fs in shells]`，
   CLI 打印 `shell#0/shell#1...` —— 顺序直接可见。
2. `uv/uv_verdict.py:129-130`：`main_shell_faces = shell_detail[0]["faces"]`（**面数，int**）、
   `main_shell_loops = shell_detail[0]["loops"]`（**环数，int**）—— 第一块被当主壳。
   注意字段是计数不是面列表（审计初稿写成「写进 faces 数组」，实施时核对源码已改正；
   结论不变：顺序变了，主壳的面数/环数读数就换人）。

所以迁移必须复刻 `(-len, 首面下标)` 的顺序；只保证「划分相同」会让主壳统计换人，
属 E3 失败，不能接受。

## 4. 旧实现的可观察副作用

- 纯函数：不改 `vi`、不改 `ef`，无 I/O、无全局状态。
- 唯一隐式依赖：`ef` 的**插入顺序**（决定并列排序）。这不是 bug，是输出契约的一部分；
  迁移时若从 `vi` 重建 `ef`，字典插入顺序相同（`edge_table` 也是按面、按边遍历），
  但**仍应显式排序**，不要依赖 dict 顺序。

## 5. 迁移方案草案（本次不执行）

```python
pairs = [(fs[0], j) for fs in ef.values() for j in fs[1:]]
labels, _ = components(nf, pairs)
groups = {}
for fi in range(nf):
    groups.setdefault(int(labels[fi]), []).append(fi)
return sorted(groups.values(), key=lambda g: (-len(g), g[0]))
```

- 用 `components` 而不是 `components_map`：要的是「按标签聚成列表」，不是「代表元→成员」
  的任意键；后者键值不可比，还得再做一次映射。
- 显式 `(-len, g[0])`：把旧实现的稳定排序写成代码，而不是碰巧依赖 dict 顺序。
- `pairs` 里 `fs[0]` 与自身不产生 pair；`fs` 长度 1 时不产生边（单面壳靠 `components` 的孤立点保留）。

## 6. 验收标准（迁移时按此执行）

| 项 | 要求 |
|---|---|
| 差分 | 冻结旧实现；随机 `vi/ef`（含单面、非流形、退化、空网格）逐块**逐位**相同 |
| 不变量 | 同壳内任意两面存在共享边路径；只共享顶点的两面必异壳 |
| 消费者 | `report()["shell_detail"][0]` 的 faces/loops 与旧一致；`uv_verdict.main_shell_*` 不变 |
| 真实件 | 同一份 golden（`GOLDEN_SHA256` 已钉）跑出 62 壳、顺序逐位相同 |
| 治理 | 台账 `key_space: face-space（判据：共享边）`、`compatibility: E2+E3`；`write`/`check`/`render` 同步 |

## 7. 顺带发现：一份「不在台账里」的同语义实现

`head/head_split.py:52 face_shells(me)` 也是按**共享边**把面分壳：

- 实现是 BFS（`stack` + `seen` + `e.link_faces`），**不是并查集**，所以 W1/W2/G 扫描器一个都没抓到；
- 排序同样 `key=len, reverse=True`，但并列顺序是 **BFS 发现顺序**，不是「首面下标」——和本模块
  的 tie-break 不同；
- 输入是 bpy mesh，不能直接套本模块的 `(vi, ef)` 接口。

它恰好落在「语义重复、形态不同」这一类：不算漏登记（它不是并查集，UF 台账管不到），
但确实是同一拓扑关系的第二份实现。改本模块时不要顺手把它并进来（接口不同、并列语义也不同）。
这条留给「发现性扫描」扩展：BFS 连通（`seen` + `stack`/`deque` + 邻接遍历）应该作为
下一类召回形态登记进 `uf_scan.py` 的候选清单，而不是塞进强制闸门。

## 附录 A：打乱 `ef` 插入顺序的验证（0 例差异）

夹具：300 个随机网格（nf ≤ 14, nv ≤ 10，含退化/非流形/孤立面），每例把 `ef` 的键插入顺序
用固定种子（20261214）打乱 3 次，共 900 例；每例同时比对「旧实现(ef) vs 旧实现(打乱 ef)」
和「旧实现 vs 草案」。

结果：旧实现随 ef 顺序变化 **0** 例，草案与旧实现不一致 **0** 例，另有独立断言
`a == sorted(a, key=(-len, g[0]))` 全部通过。

**为什么打乱不影响**：并列顺序不来自 `ef`，来自 `buckets` 的填充循环
`for fi in range(nf): buckets.setdefault(find(fi), []).append(fi)` —— 按面下标升序遍历，
所以每块的插入时刻由它的**最小面下标**决定；`sorted(key=len, reverse=True)` 对相等键保持
插入顺序（Python 的 reverse 排序是稳定的）。`ef` 顺序只影响「谁是根」，不影响「谁先被建桶」。

因此 `(-len, min_face_index)` 是旧契约本身，不是只对 `edge_table()` 默认顺序成立。

真实件复测：`matsuri_school4_src.obj` 49,895 面 → 62 壳，打乱 ef 与草案均**逐位相同**，
前五 `[11871, 7400, 5487, 3817, 2812]`，canon 断言通过。

## 附录 B：`ef` 合法输入域（实测）

| 输入 | 旧实现 | 草案 | 处理 |
|---|---|---|---|
| `ef={}`，nf=3 | `[[0],[1],[2]]` | 同 | 合法（孤立面） |
| `nf=1, ef={}` | `[[0]]` | 同 | 合法 |
| 重复面下标 `fs=[0,0,2]` | `[[0,2],[1]]` | 同 | 合法，重复 union 幂等 |
| 越界下标 `fs=[0,7]`，nf=3 | `IndexError` | `IndexError` | **非法**，两者同类异常 |
| 负下标 `fs=[-1,2]` | `[[0],[1],[2]]` | 同 | **非法但双方都静默**：`par[-1]` 别名到 `nf-1` |
| 负下标 `fs=[-1,-1]` | `[[0],[1],[2]]` | 同 | 同上 |
| **空桶 `fs=[]`** | `IndexError: list index out of range` | **`[[0,1],[2]]`** | **唯一真分歧** |

空桶之所以分歧：草案里 `fs[0]` 写在 `for j in fs[1:]` 的表达式内，内层空循环从不求值，
于是静默放过；旧实现先 `r0 = find(fs[0])` 必然抛。`edge_table()` 与 `report()` 内联重建
都不会产出空桶，所以这是**输入域外**行为——但迁移时不得静默接受：必须在聚合前显式
`if not fs: raise IndexError(...)`（保异常类型），或在文档里把「空桶非法」写成前置条件并加断言。

契约登记结论（迁移时写进 notes）：

```
ef 前置条件：键为 (min,max) 顶点对；值非空且元素 ∈ [0, nf)；
             重复元素允许（幂等）；负下标与越界均属未定义输入。
```

## 附录 C：`head/head_split.py` BFS 实现——发现性候选登记

| 字段 | 值 |
|---|---|
| 文件 | `head/head_split.py:52 face_shells(me)` |
| 形态 | BFS/DFS（`seen` + `stack.pop()` + `e.link_faces`），**无并查集** |
| 关系语义 | face-space / edge-shared（与本站**相同**） |
| 输入接口 | bpy `Mesh`（`bmesh.from_mesh`），**不是** `(vi, ef)` |
| 成员顺序 | 每块内为栈弹出顺序（LIFO），**非**下标升序（推导：`stack.pop()` 是 DFS，需 bpy 实测确认） |
| 并列顺序 | 推导 = 最小面下标（`bm.faces` 升序首次发现），与本站同键 |
| 消费者 | `head/head_split.py:317`、`:357`；都用 `shells[0]` 当主壳 |
| 台账状态 | **不入 UF 台账**（W1/W2/G 均不命中，不是并查集） |
| 本判决 | 发现性候选，非强制闸门对象，**不在本次迁移范围** |

登记产物：`reports/uf_scan_2026-14/bfs_candidates.json`（机器可读，`status: candidate`，
`planned_rule` 只描述未来召回形态，明确未实现）。

为什么不能合并：关系相同不等于契约相同——成员顺序不同（升序 vs DFS 序），且两处都把
`[0]` 当主壳。若某天并列壳的主壳判定需要逐位一致，直接互换会静默换主壳。

## 实施记录（2026-12-14，迁移已落地）

- 实现：`uv/uv_topology.py::face_shells` 改为 `core.topo.components(nf, pairs)` + 显式
  `(-len(块), 首面下标)`；`ef` 原样消费（不从 `vi` 重建），空桶显式 `raise IndexError`。
- 测试：`tests/test_uf_migrations.py` 新增 6 例——随机逐位、ef 插入顺序回归、边界
  （空网格/空 ef/重复/空桶/越界）、非流形+「只共享顶点不连通」、输出契约、真实件 golden。
- E3 实测：golden 62 壳、主壳 11871 面 / 19 环、面积一致，每壳面数逐位同冻结实现。
