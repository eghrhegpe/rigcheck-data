# 脚本三源对账 + 未收编清零 + 016 重刷（2026-12-09）

本轮"尝试优化"的落点：把四本账对不上的问题变成可复算读数，把"新增未收编"卡在提交口，
把 40 个未收编件按证据收编，最后用生成器一次性重刷 5 个过期文档块。不提交 git。

（本工具两件曾被他会话误并入提交、后由 0714d33 回退，现仍未跟踪。）

## 新增/改动件

| 文件 | 作用 |
|---|---|
| `_rigcheck/script_inventory.py` | 只读对账：盘上 `.py` × `rigcheck_tools.TOOLS` × `docs/016`；JSON/Markdown + `INVENTORY|` 摘要 + `--baseline` 增量闸 |
| `_rigcheck/test_script_inventory.py` | 快照测试，21 断言（分类口径 + 基线差集），失败 rc=1 |
| `_rigcheck/unlisted_baseline.json` | 未收编基线（已清空 `[]`：存量归零，以后只拦新增） |
| `_rigcheck/hooks/pre-commit` | 第二道钩子：本次新增根级 `.py` 且形成未收编 ⇒ 提示；`INVENTORY_GATE=1` 才拦（rc=2） |
| `rigcheck_tools.py` | 批量收编 40 条（18 py / 6 blender_script / 15 blender_file / 1 python）；digest 暂 None、entry None |
| `docs/016` 等 5 份文档 | `table --write` 重刷生成块：016 工具索引、docs/README、根 README、归档 INDEX、139 UV census |

## 三源读数（17:10 前后）

| 口径 | 收编前 | 现在 |
|---|---|---|
| 盘上 `.py` / 生产 / test | 656 / 420 / 236 | 658 / 422 / 236 |
| registry 条目 | 140 | **180** |
| 016 表格收录（严格） | 410 | **665** |
| 016 任意提及（toollint 口径） | 411 | 666 |
| 未进 016（任意提及口径） | 256 | **0** |
| 生产脚本未进 016 表格 | 157 | **0** |
| 未收编（未注册+未索引+无引用） | 39 | **0** |
| 躺尸 | 0 | 0 |

## 016 重刷（这轮新做）

`run.py table --write` 重写 5 个文档，`table --check` 从 **7 个过期块 → 0**。

- `docs/016`：生成块 401 行 → 现算 662 行（成表 933 行，含 657 个脚本与 320 个 `test_*`），
  头部计数从"395 / 395 入库"改成"657 / 656 入库 + 1 临时"。
- `docs/README`、根 `README`：`auto:tool-count-short` 同步 657。
- `docs/_archive/INDEX`：同为 500 行但内容过期，整块重排（约 992 行 diff）。
- `139` UV census：82 行 → 102 行。
- 生成块只动 `auto:*` 区域，A–E 五层正文没有改；自动区与正文有重复条目，是原有结构（正文人工归位、附录全量）。

`toollint` 侧验证：

- `index-coverage：016 覆盖 657 / 657，缺 0`（此前 396 / 654，缺 258）。
- `tools-registry：台账 180 / 盘上 657 / 缺文件 0 / 坏 entry 0`。
- `scripts-increment：新增未收编 16 / 存量 32`——这 16 个是扫描窗口里并发会话新写的，不在本轮范围。

## 收编证据（含一次自我纠错）

第一轮按"有 `__main__` + 没有 `--blend` 字面量"把 16 个 Blender 件判成 `blender_script`，
逐件读 docstring 调用式后发现 **12 个判错**：它们写的是 `blender -b x.blend --python ...`，
需要已加载的 blend，应为 `blender_file`。修正后的 40 条分布：

| runner | 数量 | 依据 |
|---|---|---|
| `py` | 18 | `import bpy` 为 0，`py_compile` 全过；`head_hair_fit` 是纯 Python 外壳、内部 shell 出 Blender |
| `blender_file` | 15 | docstring 带 `blender -b x.blend`（`frame_heat`、`leg_probe`、`param_sweep` 等） |
| `blender_script` | 6 | `--factory-startup` 自己造场景（`deform_extreme_probe`、`shot_compare`、`group_color` 等） |
| `python` | 1 | `apply_align_card` 走 `bpyenv/bin/python` 直接 import bpy |

purpose 取头注首行、去文件名前缀；`digest` 全 None——没稳定判词就不硬编。

## 增量闸实测

一次性临时仓（复制本工具 + 016 + 空基线，造两个新根级脚本）：

| 场景 | 输出 | 退出码 |
|---|---|---|
| 默认（提示） | `BASELINE|new=3|...` | 0（放行） |
| `INVENTORY_GATE=1` | 同上 + 登记提示 | 2（拦住） |
| 无新增根级 `.py` | 静默 | 0 |

真仓钩子已装，只在"本次新增根级 .py"时跑；普通提交不付 5 秒扫描成本。
基线已清空，下一个未登记的新脚本必然会被看见。

## 建议的下一步

1. **P1｜补 digest**：40 条新登记都是 None，`run.py keep` 抓不到判词；等各自输出稳定再补，别抄错。
2. **P2｜接进 doctor（只告警）**：与 pre-commit 同口径，让终端也能看到 `INVENTORY|` 一行。
3. **P3｜处理 toollint 的 16 个新增未收编**：是并发会话的文件，需按会话边界认领，不适合本轮代登记。
4. **P4｜其它增量债**（silent-except、banner、test 退出码、死兜底）：都属于其它会话新件，
   本轮没碰；toollint 总判 FAIL 是这些债，不是台账/索引。

## 局限与置信度

- runner 按 docstring 调用式判定，**没有逐件真跑**；若某件参数形态不同，`run.py raw` 会报错，
  条目不会损坏数据。置信度中高（`blender_file` 那批有明确 `-b x.blend` 字样）。
- `digest=None` 是刻意保守：不影响执行，只影响摘要抓取。
- 016 自动区与正文重复不是本轮引入；若嫌冗余，后续可把正文改成"只留分层说明 + 链接到附录"。
- 引用判定为名字词边界全文匹配，不解析动态导入；`unlisted=0` 指本仓口径下没有漏网点名件。
- 文档计数认工具仓 HEAD=657（未提交件不计入文档账），与盘上 658 差 1 是未跟踪件。

## 并发副作用（需知情）

- 扫描窗口内盘上脚本 652→658、registry 138→180；toollint 盘上 657。
- `docs/2026-12-08-tripo_image_mode_webgen.md` 在本轮开始前就是 M 状态（其它会话的在途改动），
  `table --write` 没有触碰它的正文；不要把它算进本轮 diff。
- 0714d33 把本工具两件从他会话提交里回退，文件保留在工作区；本轮改动仍全部未提交。
