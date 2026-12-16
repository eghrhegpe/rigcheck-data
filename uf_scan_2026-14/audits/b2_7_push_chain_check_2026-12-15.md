# B2-7 推送链路核对（只读，2026-12-15）

未推送、未改代码、未清锁、未重置、未覆盖并发改动。本文只记录核对结果与受阻原因。

## 0. 两个结论

1. **`pre-push` 本身状态是干净的**（不再是我上次看到的 `MM`），钩子内容可读、执行路径可跑；
   它现在会**红**，但红的是并发线在途的 `critique_path_fix.py` 未登记，不是 B2-7 的产物。
2. **推送计划被一次仓库状态变更打乱**：`master` 已被指到 `origin/master`，我三个提交
   （`2ed8ba8` / `605a439` / `d20631a`）**不再是分支祖先**；内容本身没丢（commit 对象 / index /
   工作区三处 blob 逐位相同）。所以"先推工具仓再走 PR"这一步必须换路径，不能在当前 HEAD 上推。

## 1. `pre-push` 核对

### 1.1 状态与归属

| 项 | 读数 |
|---|---|
| `git status .githooks/` | **空**（我上次记录的 `MM` 已消失） |
| `git diff HEAD -- .githooks/pre-push .github/workflows/ci.yml` | 空 |
| 最后一次改动 | `d5e8b79 2026-12-15 geometry: 第二轮 level 1 · 纯几何合同闸` |
| `core.hooksPath` | `.githooks` |
| 文件属性 | `-rwxr-xr-x`（可执行） |
| `hook_integrity_check.py` | pre-commit / pre-push 均 exists+executable → **PASS** |

结论：`MM` 是并发线的一次在途修改，已经被他们自己提交（`d5e8b79`）收编；现在暂存区与工作区一致，
不存在"半成品钩子"。**当前没有任何我的改动混在里面**，也不需要我恢复什么。

### 1.2 它实际跑什么（不是"脚本里有没有这句话"，是执行路径）

| 顺序 | 实际命令 | 缺文件时 |
|---|---|---|
| 1 | `RIGCHECK_HOOK_NONCE` 探针打印（在 SKIP 判断**之前**，给 `--prove` 用） | — |
| 2 | `SKIP_PREPUSH=1` → `hooks/bypass_log.py prepush` 记一笔后 `exit 0` | 仅当 bypass_log 存在才记 |
| 3 | `geom_contract.py --check`（失败 → exit 1） | 跳过 |
| 4 | `dep_contract.py --check --root <工具仓>`（失败 → exit 1） | 跳过 |
| 5 | `toollint.py --tier fast`（rc≠0 → exit 1，提示 `SKIP_PREPUSH=1` 留痕） | 跳过 |
| 6 | `run.py pkgcheck`（失败 → exit 1） | 跳过 |

**关键：`pre-push` 里没有并查集台账闸**。台账闸在 `pre-commit`（`--uf-ledger check --index`，
`UF_GATE` 默认 1 → 阻断）与 CI。也就是说：谁用 `SKIP_PRECOMMIT=1` 绕过提交闸，推送时**不会再被拦一次**，
只剩 CI 这一道。这条要写进结论，免得把"pre-push 过了"当成"台账验过了"。

### 1.3 实测三个前置闸（只读）

```
geom_contract  --check : geom-contract 夹具自检 7/7          ✅
dep_contract   --check : 0 通过 / 5 LEGACY / 0 失败          ✅（LEGACY 是白名单命中）
toollint --tier fast   : FAIL —— × index：1008 个脚本 / 未挂 1（critique_path_fix…）
                              × index-coverage：覆盖 1007 / 1008
```

`toollint` 的红来自 `critique_path_fix.py`（并发线今天新加、已 staged 但未登记进工具索引），
与 B2-7 无关。**这同时证明闸是活的**：新脚本不登记就红。`pkgcheck` 没跑（会碰打包产物，本轮只读）。

## 2. 仓库状态变更（本次核对的最重要发现）

### 2.1 事实

```
HEAD              a97c1f5   （= 当时的 origin/master，比现在的 origin 又落后 1）
origin/master     b641dc6
reflog HEAD@{0}   a97c1f5   （空消息）
reflog HEAD@{1}   cc8fc3c   ← 我们上次看到的旧 tip（含全部 14 条未推提交）
HEAD 在 origin？   是         我的三条在 origin？  否（全部不是）
```

`reflog HEAD@{1}=cc8fc3c` 说明：分支被指到了 `origin/master`，把我们那条线（**我的 3 条 + 并发线的 11 条**）
整体从分支上摘下来了。不是我的操作，也没有 `rebase/merge/index.lock` 残留。

### 2.2 内容有没有丢：没有

六个文件在 **commit / index / 工作区三处 blob 逐位相同**：

| 文件 | commit(d20631a) | worktree | index |
|---|---|---|---|
| `weld_remap.py` | 3f3662f2 | 同 | 同 |
| `shell/shell_key.py` | 87a3e014 | 同 | 同 |
| `shell/shell_bbox_match.py` | 966b27db | 同 | 同 |
| `shell/shell_groups.py` | 456d2c5f | 同 | 同 |
| `tests/test_uf_migrations.py` | a7cf7a3b | 同 | 同 |
| `topo_uf_sites.json` | 80dbce09 | 同 | 同 |

三个提交对象也都在（`git cat-file -t` → commit）。所以现在是"分支历史丢了、内容还在"，
可恢复，且不需要动工作区。

### 2.3 为什么不能按原计划推

| 原计划 | 现在的问题 |
|---|---|
| `push d20631a` 或推 master | `d20631a` 的祖先链里有并发线 11 条未推提交 → **会把别人的工作一起发布** |
| 推当前 master | 当前 master 里根本没有我的三条，推了等于没推 |
| `reset --hard cc8fc3c` 恢复 | 会把并发线刚对齐的 `origin/master` 重新甩开，还可能与他们已推的提交重复 → **等于用我的同步动作破坏他们的状态** |

结论：必须换路径——**在独立 worktree 里把三条提交重放到 `origin/master` 之上，推一个新分支开 PR**，
不碰当前工作区、不动 master。

## 3. 建议的下一步（待你批）

```
# 1) 独立 worktree，不碰当前树
git worktree add /tmp/b27-ufgov -b b2-7-uf-gov origin/master
# 2) 重放三条（顺序：2ed8ba8 → 605a439 → d20631a），冲突只可能在 topo_uf_sites.json / docs 生成块
git -C /tmp/b27-ufgov cherry-pick 2ed8ba8 605a439 d20631a
# 3) 在该 worktree 里跑 gate（testrun 10 件 + uf-ledger check）后推分支
git -C /tmp/b27-ufgov push origin b2-7-uf-gov      # 不推 master
# 4) 开 PR（需要 gh 授权；当前 gh 未授权 = 阻塞点，需人工或用网页）
```

三个判断请确认：

1. **是否用 cherry-pick 重放**（保留三条独立提交与原始 SHA 记录），还是压成一条 PR 提交？
2. **是否等我先与并发线对齐**（他们的 11 条同样被摘下来了，`cc8fc3c` 仍是可恢复点）——
   如果他们打算自己恢复这条线，我的重放可能与之冲突，最好错开。
3. `critique_path_fix` 未登记会让 `toollint --tier fast` 红，PR 的必需检查大概率因此红。
   这是他们的在途件，我**不**替他们登记。

## 4. 这轮坚守的三条

- 算法迁移完成这件事不因远端未同步而撤销：本地三真源仍一致（台账 16/14、文档同数、源码无内联 UF）。
- 远端同步前，仍然**不能**说"主仓文档与工具仓实现已一致"；而且现在连"工具仓分支里有这三条提交"也不成立了。
- 本机 `cleanroom_audit` 的并发文件问题与干净 CI 的结果继续分开登记。

## 5. 最终处置：改走直推 master（P0 已修）

裁决变更：`gh` 未授权、云电脑浏览器也未登录 GitHub，PR 需要平台身份而 deploy key 只能做 git 传输。
用户决定不登录、不建 PR，**直接推 master**。

### 5.1 执行链

| 步 | 动作 | 结果 |
|---|---|---|
| 1 | `git worktree add /tmp/b27-ufgov -b b2-7-uf-gov origin/master`（`b641dc6`） | 干净检出 |
| 2 | `cherry-pick 2ed8ba8 605a439 d20631a` | **零冲突**，六件 blob 与验收版本逐位相同 |
| 3 | 通过后 master 又前进到 `442f82d` | 重新 `rebase origin/master`，三条重放成 `286000e` / `518b5ac` / `e404680` |
| 4 | `testrun` 十件 | **PASS=10**（含 rebase 后复跑） |
| 5 | `dupfunc_scan --uf-ledger check --index` | **16 站点 / 14 文件，错误 0 / 漂移 0** |
| 6 | `docs/016` 补 `shell/shell_groups.py` 一行 | 见 §5.3（**未提交**） |
| 7 | `push origin HEAD:master`，pre-push 全跑 | `geom_contract` / `dep_contract` / `toollint(fast)`（1010 脚本 / 未挂 0）/ `pkgcheck` 全绿 → `442f82d..e404680` |

### 5.2 远端取证（回读，不是"应该")

```
refs/heads/master            = e4046805d9aaaac86fe7c011db6b7b911d4fee42
shell/shell_groups.py        存在
topo_uf_sites.json           sites 16 / files 14
286000e / 518b5ac / e404680  均为 origin/master 的祖先
```

六件 blob 与本地验收版本逐位一致：`weld_remap.py` 3f3662f2、`shell_key.py` 87a3e014、
`shell_bbox_match.py` 966b27db、`shell_groups.py` 456d2c5f、`test_uf_migrations.py` a7cf7a3b、
`topo_uf_sites.json` 80dbce09。

跨仓漂移因此收口：远端主仓 docs 声称的 16/14 与三站迁移，现在在远端工具仓**真的成立**。

### 5.3 一个没落地的尾巴：`docs/016` 那一行

`docs/016` 的附录是**生成块**，生成器读的是 `root/_rigcheck` 的 **HEAD**（`registry.tracked_rels`
= `git ls-tree -r HEAD`）。本机 `_rigcheck` 的 HEAD 仍是 `442f82d`，比远端少这三条提交，
所以：

- 手工把 `shell_groups.py` 那一行补进 016 → `toollint/index` 与 `table --check` 才绿（推送时就是靠它过的闸）；
- 但 `git commit` 这一行会被 pre-commit 的 `table-check` 判成"多余行"（现算里没有），
  所以**没有提交**，只留在工作区。

拉齐后一条命令收尾：

```
git -C _rigcheck pull --ff-only          # 442f82d → e404680
python _rigcheck/run.py table --write    # 016 生成块重算（行内容以此为准）
git add docs/016-tool_index_2026-11-29.md && git commit --only docs/016-...
```

### 5.4 仍未核验

- **CI run 结果读不到**：无 token、无登录态，`gh api` / Actions 页面都进不去。
  所以"CI 已验证"这句话仍然不能写；能写的只有"本地同一套闸在推送时全绿"。
- 本地 `_rigcheck` 落后远端一次 push（见 §5.3 第一条），其余并发线 staged 文件未被触碰。
- 临时分支 `b2-7-uf-gov` 已删除（三条已在 master，分支冗余）；worktree 已移除，`git worktree list` 只剩主树。