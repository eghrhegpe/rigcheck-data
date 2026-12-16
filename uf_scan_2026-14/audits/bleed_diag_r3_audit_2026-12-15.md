# `bleed_diag.islands` 审计（R3，2026-12-15，只审未迁）

台账登记：`bleed_diag.py::islands.find`，旧记 `key_space=uv-corner`、`分组 only`、`rb→ra`。
**三条都不对。** 这一站是本轮第一个"关系可以表达、但编号不可复现"的站点，结论与
`bowties`（性能）、`part_split`（内核语义）都不同类。

## 1. 语义（源码直读 + 实测）

```python
def islands(vt, faces):
    parent = list(range(len(vt)))          # 节点域 = vt 表的条目数
    for f in faces:
        ts = [ti for _, ti in f]           # 该面三个角的 vt 索引
        for k in range(1, len(ts)):
            union(ts[0], ts[k])            # 星形：全部并到首角
    roots = sorted(set(find(t) for t in range(len(vt))))
    return roots, {r: i for i, r in enumerate(roots)}, find
```

- **节点域**：OBJ 的 **vt 索引**（`vt` 表第几条），不是面、不是角、不是坐标键。
- **等价关系**：同一面内的 vt 索引并到一起（星形接首角），跨面传递。等价于"两张面共享
  一个 vt 索引即连通"，也就是 OBJ 索引空间的 UV 岛。
- 实测三条定性判据：

| 夹具 | 结果 | 说明 |
|---|---|---|
| 两面共享一个 vt 索引 | 1 岛 | 同索引即连 |
| **两条 vt 坐标完全相同、索引不同** | **2 岛** | 不做坐标量化、不做焊接——与 R1/R2 的根本区别 |
| 未引用 vt | 自成 1 岛，且**占用编号** | 幽灵岛会顶掉真实岛的号 |

对应地，台账旧记的 `uv-corner`（角键）与"角键连通（面内 ti 成链）"只对了一半：连接确实
沿面内 ti 走，但节点是 **vt 索引**，不是角、更不是量化坐标键。

## 2. 与另外三种 UV 口径并排

| 口径 | 站点 | 节点域 | 判据 | golden 读数 |
|---|---|---|---|---|
| R1 | `core/uv_island._raw_islands` | 焊后顶点 × round4 uv | 同顶点同 uv 键 | —（待审） |
| R2 | `uv_probe._islands` | 量化坐标键 | (round(u/eps), round(v/eps)) 相等 | 396 |
| **R3** | **`bleed_diag.islands`** | **vt 索引** | **同面共现（传递）** | **396** |
| R4 | `uv_swap_core.chart_ids_of_faces` | 面 | 共享量化 UV 位置（round5） | 396 |

四者 golden 读数里三个都是 396。这不是"同一个数"，是**同一件资产在四种不同节点空间里
恰好分量数相同**——R3 只要 vt 表本身不重复坐标，就与坐标量化的结果一致；一旦 OBJ 里有
重复 vt（导出器常见），两者就会分叉。**数量相同不构成等价声明。**

## 3. 输出契约：这是 E3，不是 E2

`islands()` 返回 `(roots, rid, find)`，`rid` 是**稠密编号**（升序根代表 → 0..k-1）。消费链：

| 位置 | 用法 | 对编号的依赖 |
|---|---|---|
| `rasterize:102` | `isl = rid[find(f[0][1])]`，写进 `own` 栅格 | 值要稠密 |
| `pick_face_island:133` | `for i in range(N): m = own == i` | 值要稠密 0..N-1 |
| `pick_face_island:143` | `cand.sort(reverse=True)`，元素是 `(n, i)` | **并列时大编号优先** |
| CLI `--island N` | 用户显式指定诊断哪一岛 | **编号是选择器** |
| `bleed_diag.json` | `"face_island": int(fid)` 落盘 | **编号是持久读数** |
| `docs/721` | 已发表结论写"face island **164**" | **编号是文档证据** |

四条里任意一条就足以否掉 E2。台账旧记"分组 only"错在只看了 `find` 的用法，没看 `rid`。

## 4. 编号能不能复现？——不能，它是并查集顺序的产物

根代表由合并方向决定（`parent[ra]=rb`，`rb=find(ts[k])`，即**后出现的角胜出**），
所以编号 = "升序**根代表**"，而不是任何自然规则：

| 检验 | 结果 |
|---|---|
| 编号顺序 == 岛内最小 vt 下标升序？ | **否**，396 个岛**全部**错位（是整排列，不是个别） |
| 打乱 face 顺序后岛数 | 396 → 396（不变） |
| 打乱 face 顺序后每个 vt 的岛号 | **变**（`False`） |
| 直接用 `components` 求同一批对 | 划分相同 ✓，标签 **30,650 / 30,742** 位不同（99.7%） |

也就是说：想把编号原样留住，只能**重放同一合并顺序**——那就等于不迁移。

## 5. 边界行为（实测）

| 输入 | 行为 |
|---|---|
| 空 `vt` / 空 `faces` | `roots=[]`、`rid={}`，不报错 |
| 未引用 vt | 自成岛并占号（golden 30,742 vt 全部被引用，所以今天没有幽灵岛） |
| 面内重复 vt 索引 | 自并，无副作用 |
| 2 角面 | 两个 vt 并起来（星形循环 `range(1,2)` 生效） |
| 1 角面 | 不并（`range(1,1)` 为空） |
| vt 索引越界 | `IndexError`（`parent[x]` 越界），不是静默截断 |

## 6. 三个选项与代价

| 选项 | 做法 | 代价 |
|---|---|---|
| **A 保留独立口径（建议）** | 台账改 `exception`，理由写"编号即对外接口" | 站点数不减；但关系与编号都保持现状 |
| B 迁 `components` + 重放合并顺序复现编号 | 迁移里内嵌旧 union 序列 | 等于把旧实现搬进新函数，净收益为负 |
| C 迁 `components` + 改用"最小 vt 升序"编号 | 编号规则变清晰 | golden 396/396 全错位；`--island 164`、`docs/721` 的读数全部失效，需重录 |

若选 C，必须同时改：`--island` 参数说明、`bleed_diag.json` 的 `face_island` 语义、docs/721
的 164 回指，并在台账写"编号规则变更日 + 旧号映射"。这是一条独立决策，不是迁移副作用。

## 7. 台账需要改的三处事实（不含状态裁决）

1. `key_space`：`uv-corner` → **`vt-index`**（节点是 vt 表条目）。
2. `root_policy`：`rb→ra` → **`ra→rb`**（源码 `parent[ra]=rb`）。
3. `output_policy`：`分组 only` → **编号即对外接口**（CLI 选择器 + JSON 持久化 + 文档证据），
   并列时大编号优先（`cand.sort(reverse=True)`）。

状态暂不擅改：`exception` 需要你拍板（本报告 §6 的建议是 A）。

## 8. 本轮没做的事

- 未改一行业务代码，未冻结旧实现，未写测试。
- 未核 `docs/721` 的 island 164 是在哪一份 OBJ 上取的号（那件资产不在 golden 里）；
  若将来要按 C 迁移，必须先定位那份资产并重跑，才能给出旧号→新号的映射。
- 未审 `pick_face_island` 的肤色判据（`mean[0] > 170 and mean[0] > mean[1] > mean[2]`）是否
  仍然适用于当前贴图——它属诊断阈值，不在本轮的拓扑关系范围内。