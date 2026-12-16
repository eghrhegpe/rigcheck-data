# `uv_swap_core.chart_ids_of_faces` 审计（R4，2026-12-14，只审未迁）

台账登记：`uv/uv_swap_core.py::chart_ids_of_faces.find`，key_space `uv-corner`、target `lazy_union_find`。
读完源码，**这个登记是错的**：节点不是 UV 角，是**面**。这一站正好是 `face_components` 的第一个
真实候选——也是检验"具名入口值不值"的第一块试金石。

## 1. 语义（源码直读）

```python
n = len(dst_uv)          # dst_uv 是 (nf, 3, 2)，每个面 3 个 UV 角
par = list(range(n))     # 节点 = 面下标
for fi in range(n):
    for k in range(3):
        key = (round(u, nd), round(v, nd))     # nd 默认 5
        j = seen.setdefault(key, fi)           # 同一 UV 位置的首个面
        if find(fi) != find(j): par[ra] = rb
return np.array([find(i) for i in range(n)], int)
```

- 节点：**面**。
- 邻接：两张面**共用同一个 UV 坐标位置**（round 到 5 位）。不要求共享边、不要求共享顶点、
  与 3D 位置无关——两条面在图集里离得再远，只要某一角坐标相同就连。
- 返回：每面的**根下标**（raw root），不是重编号标签。

这与 `face_shells`（共享边）、`part_seg`（共享边∩非折痕）、`defect_inv`（只连两面共享边）
并列，是**面空间的第四种邻接口径**：UV 位置相等。

## 2. 与既有读数的关系（golden，49,895 面）

| 口径 | 节点 | 判据 | 岛数 |
|---|---|---|---|
| `uv_topology.face_shells` | 面 | 共享边（任意重数） | 62 |
| `uv_seam_metrics.chart_id` | 面 | 共享边 + 两端 UV 全等 | 411 |
| `uv_probe._islands`（R2） | UV 角 | (round4 u, round4 v) | 396 |
| **`chart_ids_of_faces`（R4）** | **面** | **UV 位置相等（round5）** | **396** |

R4 与 R2 岛数相同但**不是同一件事**：R2 在角空间连、R4 在面空间连；两者划分是否逐面一致，
本轮没做（需要先把角划分投影到面，投影规则本身有多种选法）。相同数字只能当时巧合，不能当等价。

`nd` 参数在这件资产上 4 位与 5 位给出**完全相同的划分**（实测），所以 `nd` 目前是惰性的。
不要据此简化参数：换一件 UV 精度更高的资产就会分叉，而本仓没有区分两者的夹具。

## 3. 迁移可行性（用 `face_components` 复算）

按同一判据造对（每个 UV 键桶内连首个面）：

```
face_components(nf, pairs)   岛数 396   划分与本尊逐面相同 ✓   标签值与本尊相同 ✗
```

标签不同是必然的：本尊返回根下标，`face_components` 返回按块大小降序的重编号标签。
所以兼容等级取决于消费方是否只用"是否同岛"。

## 4. 消费链（决定 E 级）

三处内部调用，全部同一模式：

| 位置 | 用法 |
|---|---|
| `uv_swap_core.py:163` | `zip(..., chart)` → `owner[pix] = cid` |
| `uv_swap_core.py:268` | 同上，跨缝混合 |
| `uv_swap_core.py:359` | 同上，跨缝跳变读数 |

`owner` 的下游只有两种用法，**都是逐像素等式比较**：

- `_nearest_other`：`ok = m & (o != owner)` —— 找"不同岛"的邻居；
- `border_distance`：`hit |= (~m) | (o != owner)` —— 到"自己岛以外"的距离。

没有 `数组[cid]` 这类按标签取值，也没有把 `owner` 写进 JSON（`diag["owner"]` 存在，但全仓无序列化点）。
外部调用只有 `tests/test_uv_swap.py:116/118` 的 `seam_step`。

**结论：E2（只依赖划分）成立。** 迁移可以改标签值，但必须证明划分逐面相同。

## 5. 迁移实施方案（已获批准并落地，见 §9 实测结果）

```python
from core.topo import face_components

def chart_ids_of_faces(dst_uv, nd=5):
    n = len(dst_uv)
    first = {}
    pairs = []
    for fi in range(n):
        for k in range(3):
            key = (round(float(dst_uv[fi][k, 0]), nd), round(float(dst_uv[fi][k, 1]), nd))
            j = first.setdefault(key, fi)
            if j != fi:
                pairs.append((fi, j))
    labels, _ = face_components(n, pairs)
    return labels
```

验收（按 B2-6 惯例）：

1. 冻结旧实现 `legacy_chart_ids_of_faces`，与新版比**划分**（不比值），随机网格 + golden；
2. golden：396 岛、划分逐面相同；`seam_step` 前后读数与迁移前**逐位相同**（它是唯一有图像输出的路径）；
3. 边界：空网格、单面、UV 全 NaN/负数、重复面；
4. 台账：status `pending-uv → migrated`，key_space 由 `uv-corner` 改成 `face`（原登记是错的）；
5. 文档：面空间调用点表补一行（判据=UV 位置相等）。

## 6. 不迁移的理由（如果裁决是保留）

只有一个：它是 UV 口径的专用函数，未来可能改用"UV 相等 **且** 共享 UV 角索引"的更严判据，
那时判据会离开"两个面一对"的形状。但这属于假设，当前没有任何证据支持。

按"关系唯一 + 无重复实现"的判准，**它不是** `bowties` 那种情况：这是第四份面空间实现，
只是判据不同；`face_components` 正为这种"节点同、判据不同"而存在。

## 7. 本轮没做的事

- 未改一行业务代码，未冻结旧实现，未写测试。
- 未核 `nd` 参数在别处的调用是否传非默认值（若传，迁移时须保留该参数语义）。
- 未把角空间的 R2 划分投影到面来与 R4 对比（需要先定投影规则，属另一件事）。
## 8. 边界实测（补充 §5 的验收夹具）

| 输入 | 本尊返回 |
|---|---|
| 空网格 `(0,3,2)` | `[]`（空 int 数组，不报错） |
| 单面 | `[0]` |
| 两面 UV 完全相同 | `[0, 0]` |
| 两面**只共享一个** UV 位置（其余角各不相同） | `[0, 0]` |

最后一行是这条判据最该被记住的性质：**只要有一个角坐标相同就并**，比"共享一条边"宽松得多。
两条面在 3D 里可以毫无关系、在图集里也隔着半个画布，只要某个角的 `(u,v)` 撞上就连成一片。

另：`nd` 参数在三个调用点**都没有覆盖**（全用默认 5）。迁移时可以保留参数、也可以内联，
但保留更安全——将来若要按精度分档，参数位还在。


## 9. 实施结果（2026-12-14）

实现落在 `uv/uv_swap_core.py::chart_ids_of_faces`：构对（每键记首面）→ `face_components(n, pairs)[0]`，
返回 dtype 仍为 int64（`components` 契约），标签改为块大小降序重编号。

**提交归属意外**：`git add` 后，实现文件被并发会话的整树提交 `676ce6a`（"part_seg: 上方向判定改为
min 平面不对称度 + axis_audit 六字段"）卷走——这是本会话第四次被 sweep。台账与测试落在我的提交
`109dc3d`，文档在 `14e2a4e`。实现内容一致，但 blame 指向了别人的提交，审计时要按本节说明回指。

实测证据：

| 项 | 结果 |
|---|---|
| 随机网格差分 | 60 seeds × n∈{0,1,2,5,17,40}，划分全一致；标签稠密且 dtype int64 |
| golden | 396 岛，逐面划分与冻结实现相同；`not np.array_equal(old, new)`（证明 E2 判定必要） |
| 单角碰撞夹具 | 同网格：共享边口径 2 壳 / UV 口径 1 岛；把重合角挪开立刻分裂成 2 |
| `nd` 语义 | 0.100011 与 0.100021：nd=4 并（1 群）、nd=5 分（2 群），新旧一致 |
| 异常对齐 | 空/单面/NaN/Inf/坏 nd/负 nd/短角(IndexError)/list 输入 —— 新旧同生同死同划分 |
| NaN 行为 | NaN 角**不**构成链接（三面只共 NaN 角 → 3 群），float NaN != NaN 的自然结果，未改 |
| 标签不变性 | owner 任意双射重标，`border_distance`/`_nearest_other` 逐位不变 |
| 业务逐字节 | `bake_by_faces` / `seam_step` / `feather_across_seams` 三个输出 tobytes 相同 |
| 台账 | 20 站点 / 18 文件；migrated 25、pending-uv 6、exception 4、non_python 1；错误 0 / 漂移 0 |

测试入口：`python3 testrun.py tests/test_uf_migrations.py tests/test_uv_swap.py`（5 文件全 PASS）。
