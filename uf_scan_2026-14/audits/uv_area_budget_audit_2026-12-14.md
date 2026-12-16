# 源码审计：`uv/uv_area_budget.py` 的壳段与岛段（B2-6 第三站，只审不迁）

> 审计对象是台账里的 `uv/uv_area_budget.py::find`（第 64 行）。
> 结论：**这一条登记不成立**——它登记的是一个通用 `UF` 类，而该类同时服务两种关系、
> 两个消费者契约。按关系应拆成两条，且其中一条带跨版本硬契约。

## 1. 台账登记与代码结构不匹配

```python
class UF:                      # 第 56 行
    def new(self): ...         # 动态开点，无固定 n
    def find(self, a): ...     # 第 64 行 ← 台账登记的就是这里
    def union(self, a, b): ...
```

`UF` 有两个使用者，各自是完整的关系：

| 使用点 | 关系 | 读数（golden） | 消费者契约 |
|---|---|---|---|
| `shell_of_vertices()`（第 73 行） | **顶点空间 / 面共享顶点** | **41 壳** | 壳号 = 首见序；与存量 JSON 对齐 → **E3 硬契约** |
| `main()` 岛段（第 221 行起） | **uv-corner / 焊后 id + round4 uv** | **408 岛** | 只进 `set` 与计数 → **E2 足够** |

台账把 `find` 标成 `key_space: uv-corner`，等于把「顶点空间的壳」也记到了 UV 名下。
迁移时如果只按这条 note 去换 UV 角键原语，壳段会被一起改掉而没人审。

## 2. 壳段：不是边连通，是面共享顶点

`shell_of_vertices` 做的事：对每个面，把 `vi[0]` 与 `vi[1:]` 逐个 union——**面内星形**。

实测（自造小网格）：

| 输入 | 旧实现壳数 | 边连通会给 |
|---|---|---|
| 两三角只共享顶点 2 | **1** | 2 |
| 两三角完全不共享 | 2 | 2 |

所以它的语义是**面共享顶点**（co-face star），属 B2-2 那一族的「面共享顶点」，不是 `me.edges`
边连通，也不是 `face_shells` 的共享边。**这条必须写进 notes**，否则下次迁移会拿边表套它。

## 3. 换成 `components` 的两个坑（都已实测）

### 坑 A：域——未引用顶点会变成孤立壳

golden 有 25,820 个顶点，其中 **3 个不被任何面引用**。旧实现只为「面里出现过的顶点」开点，所以 41 壳。

```
components(全部 25,820 顶点)  → 44 壳   ← 3 个幽灵壳
components(仅 25,817 面顶点)  → 41 壳，与旧壳一一对应
```

`components(n, edges)` 的 `n` 是**节点域**，不是「读数上限」；直接把顶点总数传进去就会多出空壳。
这类差在 41 上看得见（+7%），但在几千壳的件上会被当成噪声忽略。

### 坑 B：标签序——体积降序 ≠ 首见序，会挂错壳的颜色

`components` 的标签是**体积降序**；旧实现是**首见序**（`root_new[r] = len(root_new)` 按 `vmap`
插入序，而 `vmap` 按面遍历先出现先建）。实测：

```
旧壳号 == components 标签：2/41
直接拿新标签当壳号：33/41 个壳拿到别人的 area_share 与颜色
```

为什么这是硬契约：`viewer_serve.py:2688` 调 `area3d_build(src, 存量JSON)`，
现算 `vertex_shell_map` + 读**存量** JSON 的 `shells[i]`，用 `r["shell"]` 做键：

```python
c = _area_color(float(r.get("area3_share") or 0.0))
by_sh[sh] = {"shell": sh, "share": ..., "color": "#%02x%02x%02x" % c, ...}
```

颜色由 `area3_share` 算。壳号一变，`shells[i]` 的份额就落到别人身上——正是该文件 docstring
自己写着「两处各算，壳号会漂移，颜色就会挂到错误的壳上——比没有图更糟」的那件事，
只不过这次漂移来自**代码版本**而不是两处重复实现。

这条比 `chart_id` 更强：`chart_id` 是同一进程内编号，这里是**跨版本、跨存量文件**的编号。

## 4. 岛段：R1，E2 足够

岛段逐角开点、按 `(焊后 id, round4 uv)` 合键（`keys.append((wk, coord))`），与 `uv_peek` 的 R1 同义。
golden 实测：

```
uv_area_budget  totals.uv_islands = 408
uv_peek         岛数             = 408
```

消费路径只有三处，都只吃**划分**：

- `shell_islands[sh].add(isl)` → 每壳岛数（`uv_islands`）；
- `n_island = len(isl_lab)` → 全局岛数；
- `tris` 里带 `isl`，但渲染只用 `sh`（`by_shell[sh].append(...)`）——**岛号不参与配色**。

所以岛段只需 E2：划分相同即可，标签值不必相同。这点和壳段相反，同一文件里两种强度。

## 5. 同族的另一个坑（`core/uv_island`，推导待验）

`core/uv_island.islands()` 给岛编人类可读 id（`L01/R07`），排序键是：

```python
lst.sort(key=lambda r: (-r["n"], r["root"]))
```

`r["root"]` 是并查集根值——**实现内部量**。体积并列时，换一个并查集实现就会让 `L01/L02` 互换，
而 id 是直接进 CLI（`--island L07,R08`）和人工沟通的。这一条我只能从源码推，bpy 不可 import，
未实测；但方向明确：迁移时必须把 tie-break 换成**稳定业务键**（如最小顶点下标），而不是 root。

## 6. 建议的拆法（未执行）

登记拆两条，各自带契约：

```
uv/uv_area_budget.py::UF.find              → 保留 1 行，status: exception
   why: 通用动态开点容器，同时服务顶点空间与 uv-corner；不单独迁，随两个消费者分别处理

uv/uv_area_budget.py::shell_of_vertices    → 新登记
   key_space: vertex（焊后代表顶点，仅面引用域）
   relation:  面共享顶点（co-face star）
   target_api: core.topo.components（域=面引用顶点）
   output:    壳号 = 首见序 → 必须显式重映射（E2 + E3）
   why:       viewer_serve 用壳号对齐存量 JSON 的 area_share/颜色

uv/uv_area_budget.py::main.island_loop     → 新登记（现挂在 ::find 下）
   key_space: uv-corner（焊后 id + round4 uv）
   relation:  R1，与 uv_peek 同义
   output:    只进 set/计数 → E2
```

**顺序建议：先岛段、后壳段。** 岛段是纯 E2，风险低；壳段带跨版本契约，动手前得先决定
「存量 JSON 怎么办」——是严格复刻首见序（零成本，推荐），还是给 JSON 加版本号并写迁移脚本。

## 6.5 数字口径（避免证据账本歧义）

本报告与对话里出现过两个样本数，口径不同，别混：

- **120** = `test_uv_area_budget_*` 的差分用例数（固定种子 `20261215`，见 `tests/test_uf_migrations.py`）；
- **200** = 另外跑的覆盖率抽样，只为确认用例没退化成单壳件：其中 **97/200** 是多壳（壳数 2 或 3），
  壳数取值分布 {0,1,2,3}、岛数分布 {0,1,2,3,4}。

「120 组随机」不能被读成「120 组里有 97 组多壳」——97 的分母是 200。

## 7. 实测读数汇总

```
原始顶点 25,820 / 焊后 25,820 / 面 49,895 / 被面引用顶点 25,817
旧壳段：41 壳；壳号 = 首见序（0..40 与遍历序一致）
components(全部顶点)：44 壳   ← 3 个未引用顶点
components(仅面顶点)：41 壳，与旧壳一一对应；标签序一致数 2/41
岛段：408（uv_peek 同为 408）
存量 JSON：41 行 shells，_area_color(area3_share) 决定颜色
```

## 8. 复现

```
cd /home/user/dev/AI-3d-model-library/_rigcheck
python3 reports/uf_scan_2026-14/uv_area_budget_probe.py
```