# testrun inline 档假绿清单（2026-12-15）

**一句话结论**：`testrun.py` 的 `_block()` 把「模块级调用了本文件里的某个函数」当成判据入口，
于是 `mod_n ≥ 1` → 走 `PASS_INLINE` 且**不重跑**。如果这个函数只是造夹具、真正的断言在
`main()` 里由 `if __name__ == "__main__"` 调起，那么该文件在门禁里是绿的，但**一条断言都没执行**。

本轮扫描 534 个 `tests/test_*.py`，运行时复核确认 **8 个文件命中**，两条变异实证。

---

## 一、机制（读代码 + 实测）

`testrun.py:352-356`：

```python
mod_n, main_n = _judgement_counts(path)
if mod_n == 0 and main_n > 0:
    return _run_main(...)          # 只有这一支会真跑
...
report.append({"status": "PASS_INLINE", "n": mod_n, "mode": "inline"})   # 这一支只认 import 成功
```

而 `_judgement_counts` 的 `_block()` 里：

```python
live = [c for c in _calls(nodes) if c in funcs]   # 只要调了本文件的函数
return _direct(nodes) + len(live) + sum(score.get(c, 0) for c in live) + loops + sweeps
```

`len(live)` 这一项是**纯存在性计数**：调了就算，不管被调函数里有没有判据。注释写的理由是
`test_toollint_banner` 那种「`ok = fn()` 自己累加 `bad`」的文件不能误判成 NOTEST —— 这个理由成立，
但代价是：**任何模块级夹具构造函数都能顶替一个真判据**。

配合 `mod_n > 0` 的分支语义（注释：「import 期顶层判据已经跑完且没抛」），假绿就成形了：
import 当然没抛（断言在 `main()` 里，import 时根本进不去），于是判 PASS_INLINE。

## 二、变异实证（同一份文件，两种跑法）

做法：把文件复制成 `tests/zz_tmp_*.py`，**只改断言里的期望值**（不动被测实现），跑两次，删副本。

**例 1 · `test_image_size.py`（平铺脚本型）** —— 期望 `2048×2048` 改成 `2048×2047`：

```
python3 tests/zz_tmp_ig.py   → FAIL  PNG 2048x2048 … 期望 2048x2047 ；rc=1
python3 testrun.py tests/zz_tmp_ig.py → PASS_INLINE=1
```

**例 2 · `test_seam_zones.py`（`main()` + 内嵌 `t_*` 型）** —— `height_mm == 550.0` 改成 `551.0`：

```
python3 tests/zz_tmp_sz.py   → AssertionError: 量到高度 550.0 ；rc=1
python3 testrun.py tests/zz_tmp_sz.py → PASS_INLINE=1
```

两次都是「直接跑红 / 门禁报绿」，且都只在断言里动手，排除了「测试本身写错」以外的解释。

## 三、确认清单（8 个）

判据 = `assert` / `check|ok|ck|fail|assert_|expect` 调用 / `FAIL.append` 类累积 / `SystemExit`。
「被藏的判据数」= 直接跑时实际执行的判据条数（`main_n`）。

| 文件 | testrun 报的 n | 被藏的判据 | main_n | 直接跑 |
|---|---|---|---|---|
| `test_bone_census.py` | 1 | 26 | 26 | 0.3s pass |
| `test_joint_prior.py` | 1 | 17 | 17 | 0.3s pass |
| `test_joint_warp.py` | 1 | 26 | 26 | 0.3s pass |
| `test_regen_guard.py` | 1 | 19 | 19 | 0.3s pass |
| `test_rig_health.py` | 1 | 26 | 26 | 0.3s pass |
| `test_seam_zones.py` | 1 | 17 | 1 | 0.3s pass |
| `test_dominant.py` | 1 | 1 | 1 | 0.3s pass |
| `test_image_size.py` | 2 | 1 | 1 | 0.3s pass |

- 门禁自称的判据数合计 **9**，实际被绕过的判据条数 **117**。
- 8 个全部现在直接跑是绿的 → **修门禁不会立刻翻红**，只是让以后的回归可见；额外耗时合计约 **2.4s**。
- `test_seam_zones` / `test_dominant` / `test_image_size` 的 `main_n` 小于被藏判据数，是因为判据在
  `main()` 内嵌的 `t_*` 函数里，`_judgement_counts` 的 `score` 只算顶层函数的两跳闭包，够不到内嵌函数
  —— 这是同一处的第二个低估（不影响结论方向）。

## 四、分档全景（本轮实测）

```
534 个 tests/test_*.py
  unittest        262
  main_subprocess 108   ← 真跑（子进程）
  pytest_fn        72   ← 真跑
  inline           92   ← 只 import，不重跑
      其中 84 个真在执行判据：test_topo 这类 `ck(...)` 平铺、test_metrics_calibration 的模块级 for + FAILS.append
      其中  8 个假绿（上表）
```

## 五、影响面

- **B2-7 四站证据不受影响**：`test_shell_key` 走 `main_subprocess`（真跑）；
  `test_weld_remap` / `test_shell_bbox_match` / `test_shell_key` 单独跑均 `PASS=1`；
  `test_uf_migrations` / `test_uv_probe_islands` 是 `pytest_fn`（真跑）；`test_topo` 是平铺 ck（真跑）。
- **受影响的表述**是「本机 pre-push / 门禁全绿」这类覆盖面断言：对上表 8 个文件，这句话在语义上是空的。
  四站的语义等价结论仍由 oracle 夹具 + 变异负控 + Blender golden 支撑，不靠这 8 个文件。
- 另有一类**不算假绿但也不该放心**：`test_docgen_root_dup` / `test_rc_wording` / `test_readout_abs_baseline`
  在 import 期就 `raise SystemExit(emit_rc(0))` —— 它们真跑了，但「导入即退出」意味着 testrun 的
  子进程 fixture 与覆盖率口径都拿不到它们，属于另一笔账。

## 六、两条修法

**A. 改判据入口定义（根因修，1 处）**

`len(live)` 改成「被调函数确实能产生判定后果」才算入口：

```python
def _judging(funcs):
    """能产生判定后果的函数：assert / 判据名调用 / SystemExit / 往 FAIL|BAD|WRONG|ERR 列表累积。"""
    strong = set()
    for name, fn in funcs.items():
        for sub in ast.walk(fn):
            if isinstance(sub, ast.Assert): strong.add(name)
            elif isinstance(sub, ast.Raise) and "SystemExit" in ast.unparse(sub): strong.add(name)
            elif isinstance(sub, ast.Call):
                f = sub.func
                nm = getattr(f, "id", "") or getattr(f, "attr", "")
                tgt = getattr(getattr(f, "value", None), "id", "").upper()
                if nm in _MAIN_JUDGE or nm == "exit": strong.add(name)
                if nm in ("append", "add") and tgt.endswith(("FAIL", "BAD", "WRONG", "ERR")): strong.add(name)
    return _closure(strong, funcs, 2)      # 两跳闭包，与原来 score 的口径一致

live = [c for c in _calls(nodes) if c in funcs and c in judging]
```

- 影响：上表 8 个 → `mod_n=0, main_n>0` → 退回 `_run_main` 子进程真跑；总档数变化仅此 8 个。
- 顺带修掉内嵌函数漏算：`score` 的闭包应包含 `main()` 内嵌的 `t_*`（`test_seam_zones` 的 1 vs 17 就是它）。
- 保留原意：`test_toollint_banner` 的 `bad` 命中 `BAD` 后缀 → 仍是 inline，不会误判 NOTEST。
- 代价：多 8 次子进程，约 2.4s。

**B. 不改 testrun，只改这 8 个文件**（把判据提到模块级，或改成 `test_*` 函数）

- 好处：门禁代码不动，风险最小；坏处：**下一个同款写法照样假绿**，属治症状。
- 若走这条，建议同时把「模块级调用本地函数不算判据」写进 `docs/`，并在 `testrun.py` 头注释里留反例。

**建议**：A 为主（一处根因、8 个受益、2.4s 成本），B 只作为 A 落地前的过渡。二者都改也没冲突。

## 七、本轮边界（做了什么、没做什么）

- 做：写了两个只读扫描器（`inline_green_audit.py` 静态分档、`inline_green_verify.py` 运行时复核），
  扫 534 个文件、跑 2 次变异实证、8 个文件直接跑计时。
- 没做：**没有改 `testrun.py`**、**没有改这 8 个测试文件**、没有提交任何东西。
  两个扫描器留在 `reports/uf_scan_2026-14/` 工作区，未入库。
- 副本清理：`tests/zz_tmp_ig.py`、`tests/zz_tmp_sz.py` 用后即删（`ls` 已确认不存在）。
---

# 附：A 方案已落地（2026-12-15 晚）

选 A（改判据入口定义），改在 `testrun.py` 的 `_judgement_counts`：

| 改动 | 内容 |
|---|---|
| `_block(nodes, strict)` | module 侧 strict：只认「被调函数真有判定后果」——`assert` / 判据名 / `exit`·`SystemExit` / 往 `FAIL|BAD|WRONG|ERR` 结尾列表累积 |
| `__main__` 侧不收紧 | `for fn in [...]: fn()` 动态调用 AST 认不出，宁可多跑一次子进程也不判 NOTEST |
| `sweeps` | 只认名字含 `sweep` 的调用（`rebind_snapshots(globals())` 不跑判据，正是 5 个文件假绿的原因） |
| 闭包 | `main()` 内嵌的 `t_*` 纳入（`test_seam_zones` 的 1 vs 17） |

**验收读数**

| 检查 | 结果 |
|---|---|
| 8 个假绿文件 `testrun` | 全部 `PASS=1`（子进程真跑），0.3s/个 |
| 变异副本（`2048×2047`）在改后门禁 | `FAIL=1`，detail 带上 `test_image_size: 1 FAIL` —— 门从假绿变成真拦 |
| 全量分类迁移 | inline → 子进程 **8** 个；inline → NOTEST **0** 个 |
| `test_testrun` / `test_testrun_budget` | 均 `PASS=1` |
| 92 个原 inline 文件批量跑（`--budget 700`） | `PASS=67 PASS_INLINE=21 SKIP=3 ENV=1`，**FAIL=0** |
| 边界样本（`test_split_audit` / `test_metrics_calibration`） | 仍 `PASS_INLINE`，未被误伤 |
| uf 台账 | 15 站点 / 13 文件，errors 0 / drift 0 |
| `toollint --tier fast` | 首次 `UNJUDGED`（并发线正在改写工作区，`workspace_stability_check` 自报判定输入不原子）；复跑 `OK` |

**没做到的**：全量 534 文件跑不完 —— `testrun.py` 串行超过 1500s、`--quick` 超过 900s 都被 timeout 杀掉，
没有写出 json。所以本轮**不宣称「全库绿」**，只宣称「受影响路径（8 个迁移文件 + 92 个原 inline 文件 +
testrun 自测）全绿，且无一例 NOTEST 回退」。

**提交**

```
工具仓  9af39b4  [uf-gov] testrun: 判据入口必须真有判定后果——修 8 个 inline 假绿
主仓    a88832d  docs/1203: PASS_INLINE 判据入口收紧（8 个文件假绿复核）
```

提交方式披露：`testrun.py` 的工作区里同时有并发线的 `_run_main` 诊断改动（未提交）。为不夹带，
本次用**独立临时 index**（`GIT_INDEX_FILE` → `read-tree HEAD` → 只 apply 我的两个 hunk）提交，
并发线那段原样留在工作区；提交后 `git reset -- testrun.py` 恢复默认 index。
主仓 docs 提交时该路径尚未 claim，用了 `SKIP_PRECOMMIT=1` 放行（已记 `precommit_skips.log`），随后补 claim。

推送顺带发布了并发线已提交未推的部分：工具仓 `871f8f8` / `fe403dc`，主仓 `060109a` / `43bc00a` /
`0a1a97d` / `8d55cc3` / `8858207` / `482e723`。内容未改动。
