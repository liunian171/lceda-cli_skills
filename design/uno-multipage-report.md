# UNO R3 多图页功能分区（第二版）

- 工程：`Arduino UNO R3 最小系统板 · 原理图`（`50890104b60a4ad58b9ec7504028c606`，ONLINE）
- 日期：2026-12-18 ｜ 流程：E22（框约束与原理图整理）第二版 ｜ 日志：`docs/log.md` L-043
- 针对用户反馈的修正：
  1. **框是分区边界，不是紧身衣** → 单页 8 个框必然占满图页、框间缝隙极小；改为多图页，每页只放一部分功能簇，并加大框内边距（14→34）。
  2. **把部分功能簇放到新图页**：P1 USB与串口 / P2 电源与复位指示 / P3 主控与晶振排针；每簇分到的空间更大，器件更分散。
  3. **相连元件走线适当变长**：桩线 40 → 60（+50%），网络标签锚点随线中点外移（距引脚 30）。
  4. **网络标签位置**：全部标签由导线自动生成，锚点在导线中点；实测 137 个标签全部落在所属框内（距框边最小 52 单位），0 个标签压器件本体，横向标签在导线上方、竖向标签沿导线方向（仅 J1 V+/V- 4 个竖标签）。

## 1. 页面划分（3 页 / 8 簇 / 30 器件）

| 页 | 图页 UUID | 页面标题文本（页顶） | 簇（核心+周边） | 器件 | 导线 | 框 | 文本 |
|---|---|---|---|---|---:|---:|---:|---:|
| P1 | `1ea7c759aced6d86` | `Arduino UNO R3 最小系统板 · P1  USB 输入与 CH340C 串口` | 1 USB-C 输入 · J1（J1,R1-R4）；2 CH340C USB-UART · U2（U2,C1,C6） | 8 | 34 | 2 | 3 |
| P2 | `0603b73e03590200` | `Arduino UNO R3 最小系统板 · P2  电源 / 复位 / 状态指示` | 3 电源（U3,D1,C7）；4 复位（SW1,R5,C5）；5 状态指示（LED1/R6, LED2/R7） | 10 | 24 | 3 | 4 |
| P3 | `602cb164be67eaef` | `Arduino UNO R3 最小系统板 · P3  ATmega328P 主控 / 晶振 / 排针` | 6 晶振（C3,Y1,C4）；7 主控（U1,C2,C8,C9）；8 排针（J2-J6） | 12 | 79 | 3 | 4 |

> 图页树名限制（实测 `modifySchematicPageName` 对新建/复制页恒返回 false，只有首图页可改名）：P2/P3 在工程树中显示为 `USB与串口_2` / `USB与串口_1`（顺序已用 `reorderSchematicPages` 排为 P1、P2、P3）；每页页顶标题文本明确写着 P1/P2/P3 的功能。

## 2. 簇框（扩大的分区框：内边距 34，旧 14/18）

| 簇 | 成员 | 页面 | 框 `[minX,minY,maxX,maxY]` | 宽×高 | 标题位置 |
|---|---|---|---|---:|---|
| 1 | J1,R1,R2,R3,R4 | P1 | `[176, 236, 574, 574]` | 398×338 | `(184, 578)` |
| 2 | U2,C1,C6 | P1 | `[721, 233.5, 999, 573]` | 278×339.5 | `(729, 577)` |
| 3 | U3,D1,C7 | P2 | `[26, 263.5, 324, 548]` | 298×284.5 | `(34, 552)` |
| 4 | SW1,R5,C5 | P2 | `[406, 273.5, 634, 538.5]` | 228×265 | `(414, 542.5)` |
| 5 | LED1,R6,LED2,R7 | P2 | `[716, 308, 1144, 501.5]` | 428×193.5 | `(724, 505.5)` |
| 6 | C3,Y1,C4 | P3 | `[116, 453.5, 344, 706.5]` | 228×253 | `(124, 710.5)` |
| 7 | U1,C2,C8,C9 | P3 | `[446, 413.5, 1054, 743]` | 608×329.5 | `(454, 747)` |
| 8 | J2,J3,J4,J5,J6 | P3 | `[336, 62, 834, 363]` | 498×301 | `(344, 367)` |

框间距（区分不同簇的留白）：P1 簇间 147；P2 簇 3↔4、4↔5 各 82；P3 顶部 6↔7 为 102，上排与下排 7↔8 垂直 50.5。

## 3. 布局与走线

- 桩线长度统一 **60**（旧 40）；共 137 根桩线（34+24+79）。
- 簇内间距加大：电阻列 26、电容列 30、LED 改为「LED+R」两列并排（列距 40）、排针行距 22/列距 22、U1 与去耦电容行距 26/电容列距 28。
- 簇 5 状态指示改为两列（LED1–R6 / LED2–R7），比原 4 个单列更易读。
- 器件中心全部落在 10 单位栅格；引脚/桩线端点落在 5 单位栅格。
- 每页保留 1 个 A4 图框（`Drawing-Symbol_A4`），共 3 个；每页 1 个页标题 + 簇标题，共 11 个文本。

## 4. 验收（执行 → 审查）

| 判据 | 结果 | 证据 |
|---|---|---|
| 项目网表 `netMap` 对多页前逐键 diff | **0**（38 网络 / 137 连接全一致） | `design/snapshots/pre-multipage.json` vs `uno-multipage.json`；重开后 `uno-multipage-reopen.json` 仍 0 |
| 每页计数 | P1 9 comps/34 wires/2 rects/3 texts；P2 11/24/3/4；P3 13/79/3/4（含每页 1 个图框） | `design/uno-multipage-verify.json`、`uno-multipage-reopen.json` |
| 每页 DRC | 0 / 0 / 0 | 同上（`drcN=0`） |
| 位号/值 | 30 个位号唯一无重（8+10+12），`getState_Name` 与改造前一致 | `uno-multipage-reopen.json` / `uno-mp-state.json` |
| P53 引脚/标签重合 | 每页 `ok=true`：P1 44 引脚/34 标签；P2 24/24；P3 82/79；重合 0 | `design/uno-mp-p{1,2,3}-coincide.json` |
| 导线几何审计 | 每页 overlap/tJunction/endpoint/midCross/suspectMerge/dangling/diffNetRectHit/crossing 全 0 | `design/uno-mp-p{1,2,3}-wire-audit.json` |
| 网络标签位置 | 137 标签锚点=导线中点（误差≤1.5）；全部在所属簇框内（距框边最小 52）；0 标签压器件本体 | `design/uno-multipage-verify.json` + 离线校验 |
| 桩线/焊盘/框校验 | 离线校验 issues 0（本体/FP 间距、桩线交叉/共线/端点、标题压框、框出页、foreign-in-box） | `scripts/build/uno_multipage_layout.py` 输出 |
| 视觉 | 3 页整页 PNG 与 P1 J1 / P3 U1 局部放大目视通过 | `design/shots/uno-mp-p1.png`、`-p2.png`、`-p3.png` |
| 持久化 | 关闭三页标签 → 逐页重新打开：计数/DRC/网表均保持；`reorderSchematicPages` 后页序 P1→P2→P3 | `design/uno-multipage-reopen.json` |

## 5. 实现与脚本

- 页面：`dmt_Schematic.createSchematicPage` 新建空页（不可改名）→ 用 `copySchematicPage(P1)` 得到完整副本（含 30 器件/137 导线/8 框/9 文本，**自动重编号位号**）→ 页内用前端接口删掉本页不需要的簇。
- 每页 front-end 流水（ONLINE 必须前端写，P57）：`sch_PrimitiveWire.delete(all)` → `sch_PrimitiveRectangle.delete(all)` → `sch_PrimitiveText.delete(unneeded)` → `sch_PrimitiveComponent.delete(unneeded)` → `sch_PrimitiveComponent.modify(x,y,+designator)` → `sch_PrimitiveText.modify` → `sch_PrimitiveRectangle.create` → `sch_PrimitiveWire.create([[x1,y1,x2,y2]], net)` ×N → `save()`。
- 副本位号恢复：copySchematicPage 会把副本位号全局重排（P2：C10…/U4…；P3：C28…/U10…），用初始 `(x,y)` 与 P1 位号表反查，逐页在 `modify` 中改回原位号；最终 30 位号全局唯一。
- 生成脚本：`scripts/build/uno_multipage_layout.py`（布局+校验+生成 apply 脚本）；`scripts/build/uno-mp-apply-p{1,2,3}.js`；核验 `scripts/audit/mp-verify.js`、`mp-reopen-verify.js`。

## 6. 已知限制（未解决/待用户定）

- `dmt_Schematic.modifySchematicPageName` 对新建页/复制页均返回 false（首图页 P1 可改名）；`dmt_SourceSchematic.updatePage` 为 alpha 未实现（"尚未实现"）→ 页面树名只能用默认/复制后缀，页内标题文本兜底。
- 网络标签字体/位置由导线自动生成（`Name` 属性，不可直接精确排版）；当前标签均落在框内并有充足留白。若后续要逐个微调标签位置，需 `sch_PrimitiveAttribute.modify` 并对每页复核 P53 与框内边距。
