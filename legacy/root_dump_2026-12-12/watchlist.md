# Watchlist

## C5 反重复余量

- `congyu_school_v4`：C5 `0.5127`（PASS，但余量薄）。静态 as-saved；当前无 WARN/FAIL。
  - 暂不动阈值；等有真实不对称衣物/褶皱缺陷样本后，再判断 0.5127 是合理基线还是判据偏松。
  - 关注点：制服裙摆、衣褶左右不对称导致的轮廓 IoU 天生偏低。

## 朝向人工覆盖

- `koharu_tripo_refit_final_anim`：`<stem>_facing.json` 已写 `source=manual_override`、`front_dir=[0,-1,0]`。
  - 根因：网格正脸在 -Y，`ORG-toe.L` 骨向 +Y，facing 启发式把正反面判反；不是 REST 姿势问题。
  - 已按新朝向重录 REST 基线：`env_hash=484f2cbfdd0d38b6`、`pose_hash=ababb8afdb14edd9`、C3 `0.9942`、C5 `0.9023`、C2 `edge_max_px=0`。
  - 后续重渲不得覆盖 `manual_override`：`shot_turnaround` 会优先读取该 sidecar。

## 2026-12-08 baseline view signature backfill

- 12 个当前 env 的 baseline entry 已写入 `view_signature`（`front_dir+cams` 16 位 hash），旧无签名 entry 保持兼容。
- 以后若改 front axis 或机位，`get_entry` 会返回 `None` 触发 baseline miss，这是**预期保护**；不要靠删 `view_signature` 绕过，先确认新朝向再重录。
