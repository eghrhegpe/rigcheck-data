# B2-7 四站裁决矩阵（2026-12-15，待用户裁决）

只做汇总，不含新结论。四份审计卡：`audits/{piece_texture,shell_key,shell_bbox_match,weld_remap}_*2026-12-15.md`。

## 1. 分类：三档只取一档

| 站点 | 判定 | 依据 |
|---|---|---|
| `piece_texture.shells` | **等价类连通分量** | 同键等价类 + 共面传递闭包；键相等是等价关系 |
| `shell_key.shells` | **等价类连通分量** | 同上（`round4` 键、`rb→ra`） |
| `shell_bbox_match.shells` | **等价类连通分量** | 与 `shell_key` 逐行同构（第三份副本） |
| `shell_bbox_match.match` | **带冲突策略的映射求解** | 穷举打分 → 排序 → 贪心一对一；无阈值、score≠距离、等分靠插入序 |
| `weld_remap.distance_remap` | **等价类连通分量** | 距离阈值的传递闭包；无评分、无占用、无 tie-break |

结论：**4 个站点是第 1 类，1 个函数是第 3 类**（`match` 不在迁移范围，已单独裁决）。

## 2. 键空间与量化口径并不统一

| 站点 | 键 | 量化 | 合并方向 | 输出 |
|---|---|---|---|---|
| piece_texture | `round(V/eps)` 三元整数 | 先除后 round，`eps` 可配 | ra→rb | (每面根号, `len(d)`) |
| shell_key | `round(V[i],4)` | 每坐标 round4，写死 | rb→ra | list[dict]，ndarray |
| shell_bbox_match | 同 shell_key | 同 | rb→ra | list[dict]，round4 list，多 `verts` |
| distance_remap | 无键（顶点下标） | 无 | ra→rb | (remap, 类数) |

**同资产 golden 上三者都是 41 壳，但这是"顶点位置两两互异"导致的巧合**，不是同族证据。

## 3. E 级汇总

| 站点 | E1 | E2 | E3 | E4 |
|---|---|---|---|---|
| piece_texture | ✓ 41 | ✓ | 接口级（CLI 选择器 + JSON `shell`），历史数据级无 | 未验证 |
| shell_key | ✓ 41 | ✓ | 接口级（JSON `pairs[].src/dst`），历史数据级无；**id 连面序都不稳** | 未验证 |
| shell_bbox_match | ✓ 41 | ✓ | 接口级（`--json` 落 pairs），无消费者 | 未验证 |
| distance_remap | ✓ | ✓ | 不成立（只用类数） | 未验证（NaN/inf/tol=0 无测试） |

## 4. 推荐处置（我的意见，未执行）

| 站点 | 推荐 | 理由 | 代价 |
|---|---|---|---|
| `piece_texture.shells` | **exception（C）** | 编号是 CLI 选择器且来自合并顺序；量化式与 eps 不可替换；换原语只能靠重放旧顺序 | 站点数不减 |
| `shell_key.shells` | **B（已获有条件批准）** | 消费链已确认无持久引用；id 本来就随面序变，改首见序属改善 | 需一句接口声明 + 三角输入测试 |
| `shell_bbox_match.shells` | **D（共享壳函数）或 F（exception）** | 真正重复的是"量化+连通+记录装配"整段；只换 UF 是把重复搬到别处 | D 需统一输出字段形态 |
| `distance_remap` | **G（`UnionFind(root_of_a=True)`）** | 唯一"第 1 类 + 根号逐位不变 + 无接口"的站点；但**不要用 `components`**（需 O(n²) 边表物化） | 12 行 → 6 行 |

## 5. 顺序建议

1. **`distance_remap`**（最小、零接口、根号不变）——先把"第 1 类迁移长什么样"跑通一遍；
2. **`shell_key`**（B）——有消费链结论背书，改编号策略但要写清"本次运行内有效"；
3. **`shell_bbox_match`**——等 `shell_key` 落地后，看是否能顺势并入共享壳函数（D）；
4. **`piece_texture`**——建议 exception 收口，除非将来立项做编号迁移方案。

## 6. 需要单独批的三件事

1. **D 是否单独立项**：抽共享壳函数会统一两个文件的输出字段形态（ndarray ↔ list、`verts` 有无），属接口变更。
2. **`piece_texture` 是否接受 exception**：它的 id 是用户手输的选择器，与 `shell_key` 的"无人读的 id"性质不同。
3. **`distance_remap` 的 NaN/inf 行为是否要写进测试**：现在无断言保护，将来换实现会静默改类数。

## 7. 本轮四站共同的边界

- 四站全部保持 `pending` 状态，台账未改（`19 站点 / 17 文件`，errors 0 / drift 0）。
- 无代码提交；探针与审计卡在账仓，按惯例不入库。
- 迁移测试一律用**三角输入**（`FMT-001`/`GEO-001` 未修，quad 欠连行为不得冻成等价契约）。