# 台账闸漏检取证：18eda3a（2026-12-14）

结论先说：**漏检真因是 `SKIP_PRECOMMIT=1`，有留痕；不是钩子逻辑缺陷，也不是 `--only` 索引范围问题。**
但取证过程里挖出一个真正静默的后门：`UF_GATE=0` 不留任何记录。

## 1. 事实链

`18eda3a part_seg：折角+连通性结构候选（只给块，不给名）`，2026-12-14 21:33:26，3 个文件
（`part/part_seg.py`、`run.py`、`tests/test_part_seg.py`），不含 `topo_uf_sites.json`。

受管文件 `precommit_skips.log` 里有一行与它逐项对上：

```
SKIP_PRECOMMIT=1 _rigcheck part_seg：折角+连通性结构候选（只给块，不给名） 2026-12-14T21:33:40+08:00 staged=3
```

同一晚该线连续 5 次提交全部走 SKIP：

| 时间 | staged | 提交 |
|---|---|---|
| 21:25:11 | 5 | G3.1: add_region 动作 |
| 21:26:07 | 1 | run.py: partadjudicate --dry-run |
| 21:33:40 | 3 | part_seg：折角+连通性结构候选 |
| 21:56:27 | 9 | layer ontology v2 |
| 21:56:38 | 7 | layer ontology v2（再提交） |

提交时钩子版本已含台账闸：`git show 18eda3a^:.githooks/pre-commit` 第 35–57 行即该闸，
`UF_GATE` 默认 `1`（拦）。所以闸门在场、版本正确、默认开启——只是没跑到。

## 2. 三条路径实测

在 `git worktree add --detach /tmp/ufprobe 18eda3a^`（不污染主仓、不移动任何分支）里放一个探针文件
`ufprobe_test.py`，内含 `while parent[x] != x` 的 find：

| 路径 | 命令 | 结果 |
|---|---|---|
| 正常提交 | `git add` + `git commit` | **红**，commit 未创建：`× 未登记：ufprobe_test.py::probe.find:4` |
| 部分提交 | `git commit --only ufprobe_test.py` | **红**，同样未创建；HEAD 未前进 |
| 显式跳过 | `SKIP_PRECOMMIT=1 git commit` | 放行，且 `precommit_skips.log` 加一行（即 18eda3a 实际走的路径） |
| 关闸变量 | `UF_GATE=0` | 端到端未跑完（`toollint(fast)` 先拦了探针文件，因为它是未收编工具）；改为读码判定，见下 |

**索引范围这一条可以排除**：`--only` 的临时索引同样被审。这与我此前担心的"部分提交逃逸"相反，
说明 `--index` 那条 P0 修复（判词对着要提交的快照）确实是有效的。

## 3. 真正的静默后门：`UF_GATE=0`

`hooks/bypass_log.py` 的判定只有一处（第 74 行）：

```python
"skip": os.environ.get("SKIP_PRECOMMIT", "0") == "1",
```

也就是说：`SKIP_PRECOMMIT=1` 留痕，`UF_GATE=0`（以及 `PRECOMMIT_GATE=off`、`TEST_GATE=0` 之类）
**一律不留痕**。钩子里 `UF_GATE=0` 时仍会把 `× 未登记` 打到终端，但不 exit、不记账——
在滚动输出里等于没发生过。这与"显式跳过必须可审计"直接冲突。

## 4. 第二道闸（CI）现状：闸在，红没人看

`.github/workflows/ci.yml:326-336` 已有同名步骤，判词同样是 `--index`，注释写着
"本地 pre-commit 已有同一道闸（UF_GATE），但本地闸能被跳过"。

而 `18eda3a` **已推送**（`git merge-base --is-ancestor 18eda3a origin/master` 为真）。
推论：origin/master 上这一步应当是红的。所以漏检链不是"没有第二道闸"，而是
**"第二道闸红了，但没人把它当信号"**——本机没有 CI 读取通道，这条我列为待核事实，不作断言。

## 5. 已补的反向治理测试（2 例，`tests/test_uf_ledger.py`）

用最小仓（只有扫描器 + 空台账 + 一个坏文件）跑真扫描器，不依赖真仓 1918 个文件：

1. `test_index_scope_audits_staged_and_ignores_worktree`：未暂存 → 工作区红 / index 绿；
   暂存 → index 红。把"判词对着 index"这条钉死，防止将来有人为了不拦自己把 `--index` 摘掉。
2. `test_index_scope_registration_closes_the_red`：登记 notes 后必须立刻回绿。
   这一例防的是"闸门只红不放行，逼人用 SKIP"——放行路径必须真实存在且一步可达。

## 6. 建议（本轮未实施）

1. `bypass_log.py` 记录所有闸门关闭变量（至少 `UF_GATE=0`、`PRECOMMIT_GATE=off`），与 SKIP 同格式。
2. `pre-push` 加同一道 `check --index`：`SKIP_PRECOMMIT` 只管 pre-commit，管不到 push。
   （注：`.githooks/pre-push` 当前被并发线改着，`MM` 状态，本轮没动。）
3. CI 的失败要能回流：本地 `git status` 看不到远端红，需要把 CI 结论落到可读位置，
   否则"第二道闸"只是一份声明。

## 7. 我没有做的事

- 没改钩子、没改 CI、没改 `bypass_log.py`。
- 没回改 `18eda3a` 或任何历史提交。
- 没把 `part_seg` 迁到 `face_components`（按裁决只登记）。
- `nf` 越界是否运行时拒绝：未改。它需要先审全部调用点的端点来源（`vi`/`ef` 是否可能带来
  `>= nf` 或负值），改原语会让现有静默行为变成 `ValueError`，属行为变更，须单独一轮。