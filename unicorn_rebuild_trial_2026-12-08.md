# 独角兽 p2 低模重建试跑：卡在 ARP AI，不是路径/面数（2026-12-08）

> 一句话：战舰 p2 低模 45,824 tri 从 FBX 起跑，`fbx_to_obj`、ARP 三视图都过；`smart_joints` 停在缺 `AutoRigPro/AI` 包（本机没有，docs/1012 同结论）。直接拿 FBX 自带的 41 骨充交付也不行——GLB gate `TWIST_FED ×3`（主骨 0 权重、twist 子骨干 7–23%）。
> 服役：证据
> 来源：2026-12-08 用户「从 obj 开始生成 … 试试看」
> 状态：试跑到 S3/ARP 卡点；未产生交付件，未改 asset.json

## 一、跑了什么（战舰少女-独角兽）

源：`生成源（tripo3d-p2）/动作源/独角兽-带动作贴图-41骨.fbx`（27,957 v / 45,824 tri / 41 骨 / angry_01）。

| 步 | 结果 |
|---|---|
| `fbx_to_obj.py` → `rest.obj` | v=27,957 / f=45,824 / tri=45,824 / vt=33,117，尺寸 1.0m，332 连通块，重合顶点 0 |
| `s3gate rest.obj` | **BLOCKED**：`WELD_STUCK`（332 块，0.1mm 焊后仍 332）；`UV_GATE` 771 岛（>200）；`JOINT_LOOPS` 全局 quad 0%；`TRI_BUDGET` 45,824 过 pc 80k；`FACE_BONE_RATIO` @150 骨=305 顺 |
| `smart_render.py --yaw 180` | 三视图 256² + bbox 正常 |
| `smart_joints.py` | **停**：缺 `~\Documents\AutoRigPro\AI/info.dat`（ARP AI 包不在本机；docs/1012 已记） |

## 二、绕过 ARP 的「直接用 FBX 41 骨」为什么不行

把 FBX 原样导 GLB（41 骨 + angry_01），`run.py gate` 结果：

- `TWIST_FED ×3`：upperarm / thigh / calf 主骨自身 0.0%，同族 twist 子骨吃 7.36% / 22.8% / 17.46% → 整条肢体刚性平移、铰链无权重过渡。
- `EMPTY_CHAIN`：hip 整族 0 权重。

结论：Tripo FBX 的 41 骨权重是「twist 代偿」结构，不能直接当交付件；必须重绑（Rigify 73 骨）或至少重分权重。

## 三、碧蓝航线-独角兽的额外缺口

- 低模源齐：`贴图生成（4Kpbr）/独角兽-幸福乐章3-v1.obj` 52,052 tri（交付 51,239）。
- **没有 FBX / zip 动作源**：资产目录下 0 个 `.fbx` / `.zip`。历史交付的 angry_01 来源不在盘。
- 因此碧蓝要重建，只有两条：静态件（`--bind-intent static`）或程序化动作（`walkgen`），不能按 121 原样复现。

## 四、结论与估工

- 卡点不是面数（45.8k / 52k 都过 8 万），不是路径（FBX/OBJ 都在），是 **ARP AI 推理包**。
- 原样复现（Rigify 73 骨 + angry_01）需要 Windows + ARP AI 环境，docs/118 给的量级是「一个下午/件」。
- 本机可做的替代：手工 metarig 摆位（无 AI 反解）→ heat → Rigify；或直接修正 41 骨权重把 twist 并回主骨。两条都要单独立项验证，不能算「补件」顺手做。
