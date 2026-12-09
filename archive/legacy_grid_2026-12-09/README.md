# legacy `_grid.png` 归档（2026-12-09）

这里存放 12 件生产资产的三视图 `_grid.png`，以及对应 `manifest.json` 归档前的副本
`manifest_before_grid_retire.json`。原始 raw manifest 已删除 `_grid.png` 条目。

退役原因：`_grid` 是 3 视图缩略图，和四视图 `contact_sheet.png` 构成两套视觉真相；
`pathwarn` 已改为 contact → front，旧 viewer 也改为 contact/front。恢复时把文件放回
`reports/shots/<asset>/` 并恢复 raw manifest 条目即可；不要只放图不补清单。
