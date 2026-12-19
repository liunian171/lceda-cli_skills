# 本地模式迁移与基线（2026-12-19，L-068）

当前客户端运行模式：`HALF_OFFLINE`（CLI `mode query` 实测）。
主工程从只读备份导入为**新的本地 `.eprj3` 副本**，没有改云端工程，也没有覆盖任何旧备份。

## 导入来源与结果

| 项 | 值 |
|---|---|
| 来源备份 | `design/cloud-backups/20261219-201640/50890104__Arduino UNO R3 最小系统板 · 原理图.epro2`（1,365,286 B） |
| 原云端工程 UUID | `50890104b60a4ad58b9ec7504028c606`（仅作来源标识） |
| 新本地工程 UUID（当前） | `06510fed4095edb453cb41b70b00c1d1f09f67e935ab59a5028c7c84fcdfd881`（当前路径的本地 SHA-256；P0 后目录被移动） |
| 本地工程目录（当前） | `D:\666WorkSpace\LCEDA_WorkSpace\Arduino UNO R3 最小系统板 · 原理图` |
| 本地工程索引 | 同目录 `Arduino UNO R3 最小系统板 · 原理图.eprj3` |
| 导入接口 | `sys_FileManager.importProjectByProjectFile(file, 'EasyEDA Pro', {importOption:'ImportDocument'}, {operation:'Offline Client Local Path', folderPath})` |
| 脚本 | `scripts/backup/import-cloud-backup-to-local.js`（新建副本，不覆盖同名工程） |

> **路径更正（L-069）**：P0 导入时目录在 `...\LCEDA_WorkSpace\UNO-R3-local\...`，本地 UUID 为 `0fe460a7…`；随后用户把工程移动到 `LCEDA_WorkSpace` 根下，客户端按新路径重算本地 UUID 为 `06510fed…`。活动树 4 页与原内容一致，P0 基线/P1/P2 精确等价结果仍成立；后续快照均使用新 UUID。`summary.json` 的 `previousLocalProject` 保留旧值。

## 双主机路径对照（2026-12-20，L-071）

同一工程内容在两台主机上路径不同，本地 UUID 随绝对路径重算；任何脚本都以 `getCurrentProjectInfo().uuid` 为准，不沿用另一台主机的 UUID。

| 主机 | 仓库/技能目录 | 活动工程目录 | 本地工程 UUID |
|---|---|---|---|
| A机（L-069 所在） | `D:\666WorkSpace\LCEDA\lceda-cli_skills` | `D:\666WorkSpace\LCEDA_WorkSpace\Arduino UNO R3 最小系统板 · 原理图` | `06510fed4095edb453cb41b70b00c1d1f09f67e935ab59a5028c7c84fcdfd881` |
| B机（本机，2026-12-20 重新导入） | `D:\666Workplace\LCEDA-Pro` | `D:\666Workplace\LCEDA_WorkSpace\Arduino UNO R3 最小系统板 · 原理图` | `304c5d4aff553340c5483845890e78f1d9e7ce593c81d9499d9a44c6ebd35e6f` |

B机 2026-12-20 只读复核：四页快照与 A机最终快照 `design/snapshots/local-after-feedback-p1.json` / `local-after-feedback-p2.json`、`design/local-migration/baseline-P3.json` / `baseline-P4.json` 等价（`netMap`/wires 全等；labels/comps 按 id 集合相等；P1 数组顺序差异为 `getAll()` 顺序）；四页 DRC 仍各 1 warn `ATTRMATCHCODE`；P3 B4 `COLUMN_IRREGULAR` 为 A机基线已有（非导入回归）。复核证据见 `design/local-migration/recheck-20261220-*` 与 `docs/log.md` L-071。

导入前只为读取备份把 `.epro2` 暂存到 EDA 可访问目录（`getEdaPath()\wb-backups\`）；导入后已删除暂存件。

## 活动工程树

`Board1`（`c8e41e34fb8970bd`）下 `Schematic1`（`eb8c348139fa9967`）有 4 个活动图页，另有空 PCB1 `fe8c60b4ce2be218` 与 Panel `5d031bf1b4a5fc95 主控与晶振排针`：

| 页 | UUID | 名称 | showTitleBlock |
|---|---|---|---|
| P1 | `1ea7c759aced6d86` | USB输入与串口 | false |
| P2 | `0603b73e03590200` | 电源与复位指示 | false |
| P3 | `602cb164be67eaef` | 主控晶振排针 | false |
| P4 | `0fd386047b36706a` | 项目明细表 | true |

**导入目录的注意点**：磁盘上存在 11 个 `.esch2` / 2 个 `.ecfg`（含 `MAIN_USB_1/_2`、`P1/P2/P3` 及 `_1/_2` 等不在活动树内的文件）。活动工程树只有上述 4 页；批量体检或脚本不得直接扫描整个目录，否则会把非活动文件算进去。以工程树及 `.eprj3` 索引为准。

## 本地基线

`design/local-migration/baseline-P1.json` ~ `baseline-P4.json` 为 `scripts/audit/snapshot.js` 的 `value`，均用本地工程 UUID + 页 UUID 采集：

| 页 | 导线 | 段(API值) | 器件 | Label | 网络 | 连接 | DRC |
|---|---:|---:|---:|---:|---:|---:|---|
| P1 | 25 | 43 | 20 | 32 | 38 | 137 | 1 warn |
| P2 | 14 | 86 | 16 | 23 | 38 | 137 | 1 warn |
| P3 | 79 | 79 | 13 | 91 | 38 | 137 | 1 warn |
| P4 | 0 | 0 | 1 | 0 | 38 | 137 | 1 warn |

- P1/P2/P3/P4 的 `netMap` 逐键一致：38 网 / 137 连接。
- 用导入前的云端快照对比：P1 ↔ `design/snapshots/after-usbgnd-merge.json`（导线 ID/几何/网络/label id+parent/器件 id 全部一致）；P2 ↔ `design/snapshots/after-u3-opt2.json`（同上全部一致）；P3 的 `netMap` 与云端旧快照一致。
- 自动对比明细见 `summary.json`。

## 本地 DRC 的已知差异（L-072 已修复）

导入后 4 个页面的 `sch_Drc.check(true,false,true)` 均返回 **1 条 `warn: ATTRMATCHCODE`**，涉及：

- P1 `C6`（`36b1359f3c7c1c69`）
- P2 `C7`（`e4964c59dd2c8054`）

官方说明：`ATTRMATCHCODE` 属器件标准化检查（元件属性与供应商编号不匹配，warn，默认启用）。导入前后元器件属性记录都显示两颗均为 `Supplier Part=C2922480` / `Manufacturer Part=CL21A106KAYNNNE`，不是导入过程改值；旧云端**按页**快照 DRC=0，而本地 DRC 报的是跨页项目级结果。L-071 在临时副本定位到触发点是 C6/C7 的 `Name` 属性字面量 `CL21A106KAYNNNE_C2922480`（同类 C1/C5 为 `={Value}`）；L-072 应用 `scripts/fix/uno-e34-name-attr-fix.js` 把两处 `Name` 改为 `={Value}`，save true，四页 `sch_Drc.check(true,false,true)` 均返回 `[]`，`netMap`/wires 与改前全等。证据 `e34-apply-result.json`、`after-e34-P{1..4}.json`。

> 本地验收阈值：新改动应对着本地基线做**条目集合 diff**，不能直接拿云端“每页 0 warn”当本地基线。L-072 后当前四页 DRC 0；历史 P0 基线（1 warn）仍保留在 `baseline-P*.json` 作对照。

> **L-070 最终基线 / L-072 现状**：P1 25 wire/43 seg/20 comp/32 label，P2 15/55/21/24，P3 79/79/13/91，P4 0/0/1/0；均 38 net/137 conn；L-072 后四页 DRC 0。`e35-format-validate.json` 记录 E35 采用 `--lenient` 验收口径（不改源文件）。
