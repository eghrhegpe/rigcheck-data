# `shots --cel` 迭代预览：口径、计时与三联图（2026-12-08）

> 一句话：`shots` 现在是三档并列——默认 EEVEE（验收）、`--fast` Workbench 灰模（结构目检）、`--cel` 四阶 cel 预览（迭代）；茉子主件 1024 热跑三次取中位，`--cel` 18.88s vs `--fast` 12.15s = **1.55×**，`--cel` 产物 manifest 生成时写死 `acceptance=false`。
> 服役：现役
> 来源：2026-12-08 用户 T6 指令「最小切片 … `--cel` 第三档 … manifest 的 acceptance=false 要在生成时就写死」
> 状态：已落地（`_rigcheck/cel_shader.py`、`shot_turnaround.py --cel/--cel-hair`、`shotlib.stamp(acceptance=)`、`run.py shots --cel`；`test_cel_shader` 17/17）

## 一、三档口径

| 档 | 入口 | 引擎 | 用途 | 能否作验收引用 |
|---|---|---|---|---|
| 默认 | `run.py shots` | EEVEE + 贴图 | 观感、贴图、交付裁定 | **能** |
| 灰模 | `run.py shots --fast` | Workbench | 结构目检（骨架/姿态/穿模） | 能，仅结构 |
| cel | `run.py shots --cel`（可选 `--cel-hair`） | EEVEE + 内存 cel 材质 | 迭代期看色块分区与明暗结构 | **不能**（`acceptance=false`） |

T6 的收益是**看得见色块与转折**，不是省时间：本批 12 件全是 1 材质，EEVEE 本身不慢（下表 27.08s vs 灰模 12.15s），原来的「快材质层」说法不成立。cel 的定位是「把中间调压成可数色阶」，让肩肘转折、同一件/不同件的分区一眼可判。

## 二、实现要点（最小切片）

- `_rigcheck/cel_shader.py`：`Diffuse(基色) → ShaderToRGB → ColorRamp(CONSTANT)` 四阶 + `LayerWeight` rim。基色先归一化到 0.58 中调（glTF 的 `baseColorFactor` 近白，原样用会把四阶全挤进最亮一档，实测渲成近白图）；颜色只保色相，不承诺配色准确。
- 四阶 factor `0.22 / 0.42 / 0.70 / 1.00`，位置 `0.12 / 0.38 / 0.64 / 0.84`（与 `docs/1149` 原型同位置，便于跨件比较）。rim 只在 `Facing 0.90–0.99`（掠射边）叠加——早前用 0.62–0.86 会把正对镜头的腿面整体提亮，色阶被抹平。
- pure Diffuse 而非 Principled：Principled 的镜面会在大腿/裙摆拉出一条光滑高光，直接穿透四阶（实测）。
- 每向主光：`前向 0.75 + 侧向 0.45 + 上 0.45`。固定太阳会把背视图压成单一暗块；纯 headlight 又让正面整片同档，只有侧向偏移才有大块明暗交界。
- hair 三件套（Z 渐变 / 竖丝 / 天使环）只在 `--cel-hair` 开，坐标用 Generated，不写死独角兽尺度。
- 材质只换内存槽，不 `save_mainfile`：茉子 `blend_sha` 跑前跑后均为 `2db98d1e4199`。
- `--cel` **整体跳过** `view_selfcheck`（rim/硬色阶会被 C6 当跨视图配色缺陷），只保留产物存在性/尺寸硬检查；manifest 顶层与每条都 `acceptance=false`、`extra.mode="cel"`，`run.py` 渲完自己复核，缺一条就 `CEL_BAD` 返回 2。
- 不做描边：Freestyle / 反向外壳改轮廓后 C2/C5 不可比，要做得单开目录另立口径。

## 三、计时（茉子 `matsuri_tripo_animated.blend`，1024，热跑三次取中位）

单次口径 = 一次完整 `run.py shots` 进程（含 Blender 启动 + 三视图 + grid + stamp），同一台机、同一份 blend，先各跑一次热身。

| 档 | 三次（ms） | 中位 | 相对灰模 |
|---|---|---|---|
| `--fast` | 14560 / 11954 / 12153 | **12153（12.15s）** | 1.00× |
| `--cel` | 17959 / 19878 / 18878 | **18878（18.88s）** | **1.55×** |
| 默认 EEVEE | 27075 / 29333 / 26964 | **27075（27.08s）** | 2.23× |

验收线「`--cel` ≤2× `--fast` 中位」：1.55× 达标。`--cel` 耗时是默认 EEVEE 的 0.70×（只少 30%），但这也不是它的卖点；迭代期选它是因为色块可读。

## 四、交付物与边界

- 三联并排图：`_rigcheck/reports/shots_cel_matsuri_tripo_animated/triple_fast_eevee_cel.png`（fast / EEVEE / cel 同件同尺寸，每行带档位与中位耗时）。
- manifest 样例：`_rigcheck/reports/shots_cel_matsuri_tripo_animated/manifest.json`（4 条 entry：front/side/back/grid，`acceptance=false`、`mode=cel`、`tool_rev=4`）。
- cel 三视图：同目录 `matsuri_tripo_animated_{front,side,back,grid}.png`。
- 边界：cel 只是迭代档，不作验收口径；不得进任何验收报告引用（字段已写死，复制到别处也还是 false）。同一件换 `--cel-hair` 会改变发型分区，跨件对比只用同档。
