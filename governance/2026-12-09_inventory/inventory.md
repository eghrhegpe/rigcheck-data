# 脚本三源对账（script_inventory）

| 口径 | 数量 |
|---|---|
| 盘上 .py | 652 |
| 生产脚本（非 test） | 417 |
| test_* | 235 |
| registry 条目 | 138（有 run.py 子命令 43） |
| docs/016 表格收录（严格） | 410 |
| docs/016 任意提及（toollint 口径） | 411 |
| 未被 016 任意提及（全部脚本） | 256 |

| 状态 | 数量 |
|---|---|
| entry | 42 |
| orphan_candidate | 40 |
| referenced | 335 |

## 差集

- **not_in_docs**：157　_bpy_piece、align_workbench、apply_align_card、arm_mirror_fix、asset_contract、asset_index、assetrules、backfill_shot_manifest、baseline_readings、baseline_store、bind_contract、bind_priority、bind_remap、blame_pick、bone_align_audit、bone_geom_audit、breadth_ab、breadth_manifest、build_head_crop、build_head_crop_shells、cache_drift、cel_shader、chain_gap、check_path_literals、classify_shots、clayqa、compact_glb、composite_verdict、content_energy_probe、defect_inv
- **not_in_registry**：284　_bpy_piece、action_probe、add_island_bones、align_workbench、anim_defect_export、anim_prep、anim_render、anim_rot_probe、animlib_apply、animlib_export、animlib_extract、apply_align_card、archive、arm_mirror_fix、arp_graft、arp_headless_patch、arp_trial、asset_index、asset_rig_frame、assetrules、attach_mat、attribute_deform、backfill_shot_manifest、baseline_readings、baseline_store、bend_probe、bind_contract、bind_remap、bl_bridge、blame_pick
- **orphan_candidates**：40　align_workbench、apply_align_card、arm_mirror_fix、baseline_readings、bone_align_audit、bone_geom_audit、check_path_literals、compact_glb、deform_extreme_probe、dual_evidence_audit、edge_metrics、enrich_shot_manifest、frame_heat、group_color、hair_attr、head_align_apply、head_align_report、head_align_search、head_align_viz、head_hair_fit、leg_probe、loc_budget、manifest_check、mirror_band、neck_ramp、param_sweep、part_zone_rebind、pis_probe、proof_marks、repack_export
- **dormant**：0　

## 文件族（生产脚本，前 15）

| 族 | 数量 |
|---|---|
| uv | 12 |
| glb | 11 |
| part | 11 |
| shot | 11 |
| weight | 10 |
| pose | 9 |
| anim | 8 |
| bind | 7 |
| head | 7 |
| mesh | 7 |
| rig | 7 |
| bone | 6 |
| shell | 6 |
| split | 6 |
| tripo | 5 |
