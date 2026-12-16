# UV 岛口径族审计（2026-12-14）：8 个站点其实是 4 种关系

> 只审计。所有读数可复现（命令见 §8）。目的不是找「下一批可迁的代码」，而是先回答：
> 这 8 处到底是不是同一个关系。

## 1. 一句话结论

「UV 岛 8 处」不是一族。按**关系**拆，是 4 种等价关系 + 2 类合法例外：

| 关系 | 角键 | 站点 | 真实件读数 |
|---|---|---|---|
| **R1** 顶点身份 + 圆整 UV | `(顶点或焊后id, round(u,4), round(v,4))` | `uv_peek`（本尊）、`uv_area_budget`、`core/uv_island` | **408 岛** |
| **R2** 纯坐标 | `(round(u,4), round(v,4))` | `uv_probe` | **396 岛** |
| **R2′** 更狠的纯坐标（每顶点只留一个 UV） | `(round(u,5), round(v,5))` × 顶点 | `papers/sleeve_seam_probe` | **41 岛** |
| **R3** UV 角索引恒等（不圆整） | `vt 索引` | `bleed_diag` | 396（本件巧合相等） |
| **R4** 面空间 + UV 角位置 | 面为节点，键 `(round(u,5), round(v,5))` | `uv_swap_core::chart_ids_of_faces` | 396 |
| 例外 | `(量化坐标 id, UV)` | `pmx_peek`、`multipart_audit`(glb 侧) | 不适用于 OBJ 件 |

同一份 `matsuri_school4_src.obj`（49,895 面 / 25,820 顶点 / 30,742 vt）：

| 关系 | 岛数 | 与 R1(408) 的差 |
|---|---|---|
| R1 | 408 | — |
| R2 | 396 | −12 |
| R2′ | 41 | **−367（约 1/10）** |
| R3 | 396 | −12 |
| R4 | 396 | −12 |

R2 的 −12 不是全局 3% 漂移，而是**一个局部热点**：R2 有一个 15 面的岛（面下标 153…45,257），
被 R1 切成 **13 块**（块面数 2/2/1/1/1…）。这 15 面所有角的 UV 坐标完全相同（退化 UV 区），
纯坐标键把它们焊成一坨，顶点身份把它们分开。也就是说：**R1 与 R2 只在退化 UV 区分歧**，
健康区域上两者一致。

## 2. 先验证「本尊口径」

`uv/uv_peek.py::uv_island_labels` 自称「岛口径唯一实现」，注释里还留着两次换义（R10-F6 补数岛、
R11-F1 弃「按 vt 索引判等」改坐标键）。我从源码推出的 R1 与它逐位比对：

```
K1 岛数 408 | uv_peek 岛数 408 | 面划分相同: True
uv_peek 焊后 0.1mm 口径: 408
```

也就是说：**R1 是我按代码推出来的，不是按名字猜的**，并且与唯一实现的划分完全一致。
后面所有「谁和谁不同」都以这个 408 为基准。

## 3. 分歧机制（实测，不是推断）

- 同一 UV 坐标被 **33 个位置**的多个不同顶点共享（最多 62 个顶点同坐标）；
- R1 带顶点身份 → 这些位置被切开；R2 纯坐标 → 被并掉。
- 但落到读数上只有 **12 个岛**的差，且集中在上面那一个 15 面退化区——不是「全面偏 3%」。

结论：**R1/R2 的差只在退化 UV 区可见**，这也是为什么两类实现能在仓库里长期共存而没人发现：
正常件上它们报同一个数，只有退化件才会露出来。
- `bleed_diag`（R3）不圆整、按 vt 索引判等：本件恰好与 R2 划分相同，但机制相反——
  它**不焊**「同坐标异 vt」，`uv_peek` 的 R11-F1 正是把这个口径判成错的（缝多的资产会多分岛）。
  本件相等只是那 39 个「同坐标异 vt」位置四周另有通路。
- `papers/sleeve_seam_probe`（R2′）：`vuv[l.vertex_index] = uv[li]` 把每个顶点的多个角 UV
  覆盖成一个，**UV 缝在顶点处被抹平**，岛退化成「顶点连通的几何块」：408 → **44**。
  这个函数把结果写进 `uv_islands` 字段——名字是岛，量的是块（408 → 41）。

## 4. 消费者（E3 判断的起点）

| 站点 | 消费者 | 消费形态 |
|---|---|---|
| `uv_peek`（R1） | `flowcheck.py:76`、`genintake.py:392`、`rigfit.py:101`、`hair/hair_attr.py:18`、`multipart_audit.py:519` | 岛**数**（AGENTS 的 >200 闸门就吃这个数）+ hair_attr 吃逐角根 |
| `uv_area_budget`（R1） | 自身 `main`：每壳 `uv_islands` 计数 + 面→岛标签 | 每壳岛数（`uv_islands>=8 且 area3_share<0.02` 触发疑点） |
| `uv_probe`（R2） | `asset_profile.py:107` 累加各件岛数 | 岛数 |
| `papers`（R2′） | 自身 JSON `uv_islands`（tool_rev 1） | 岛数（论文图表） |
| `bleed_diag`（R3） | 自身 `rasterize`：每岛一色栅格化，算渗色 | 岛标签 + 根 |
| `uv_swap_core`（R4） | 换 UV 的面级 chart id | 每面 chart 标签 |
| `pmx_peek` / `multipart_audit` | PMX / GLB 的「壳×岛」联合统计 | 岛数 + 每壳岛数 |

关键：**所有对外可见的「UV 岛数」都来自 R1**（flowcheck/genintake/rigfit/asset_profile 上报的口径）。
`asset_profile` 走 R2，若两者数字并列在一个报告里，读者会以为是同一个量的两个来源。

## 5. 为什么不建议「8 处一起收」

1. R1 内部（`uv_area_budget`、`core/uv_island`）是**真重复**，可以收敛，且有一条天然迁移路径：
   OBJ 侧调 `uv_peek.uv_island_labels`，bpy 侧调同一底层原语（角键层），各留一层薄适配。
2. R2/R2′/R3/R4 是**不同关系**，不能「统一」——统一它们等于改业务读数：
   - `asset_profile` 的岛数会从 396 口径换成 408 口径（+3%）；
   - `papers` 的 41 会变成 408（约 10×），论文图表全部要重画；
   - `bleed_diag` 的栅格 mask 会随岛边界变化，渗色率读数跟着变。
   这些必须由人决定「要哪个量」，不是工程技术问题。
3. `pmx_peek`/`multipart_audit` 用「量化坐标 id」当顶点身份，是因为 PMX/GLB 没有可共享的顶点索引；
   把它们硬塞进 `uv_peek(faces_v, faces_vt, vt, n_v)` 的签名，等于让调用方伪造 vt 表。

## 6. 台账需要修正的语义标注

现台账把 8 处全标 `key_space: uv-corner`。按实测应拆为：

- `uv_area_budget::find`、`uv_swap_core::chart_ids_of_faces` 的 `key_space` 各写各的关系
  （前者 R1「焊后顶点+UV4」，后者 R4「面空间+UV5」）；
- `bleed_diag::islands` 标 R3「vt 索引恒等」，并显式注明「与 `uv_peek` R11-F1 已弃用的口径相同」；
- `papers::uv_islands` 标 R2′，并注明「每顶点单 UV，缝被抹平，读数≈几何壳，不可与 R1 并列」；
- 两个「唯一实现」声明（`uv_peek` 与 `core/uv_island` docstring）要写清各自适用面：
  OBJ 数组侧 / bpy Mesh 侧，避免下一个人以为其中一个该删。

这些都是 notes 文本改动，不影响 `sites` 行号，`write` 不会覆盖。

## 7. 下一站建议

**先 `uv/uv_area_budget.py` 的 UV 岛段**，理由：

- 关系与 `uv_peek` 完全相同（R1，焊后 id + UV4），可做 E2+E3 逐位验收；
- 它自己已经有「唯一实现」的教训（`shell_of_vertices` 就是为壳号漂移抽的），迁移理由自洽；
- 消费者只有自身 `main`，读数 `n_island` 与每壳 `uv_islands` 都是可逐位比的整数。

`uv_probe` 排在它后面，但**迁移前必须先决定 R2 是否合法**：如果 `asset_profile` 要的是
「按坐标焊的岛数」，那它就是合法关系，应登记为 exception 并写 why，而不是硬换成 R1。

`bleed_diag`、`uv_swap_core`、`papers` 三处：建议**不动代码**，只把关系写准（R3/R4/R2′）。
`bowties` 维持「不迁」。

## 8. 复现

```
cd /home/user/dev/AI-3d-model-library/_rigcheck
python3 /tmp/uvkey_compare.py          # 五种角键的岛数与面划分对比
```
脚本已留档：`reports/uf_scan_2026-14/uv_key_compare.py`（只读，含本尊校验与机制读数）。
