# UNO R3 多图页布局第三版（v3）—— 簇位置优化 / 框铺满 / 图页改名

- 工程：`Arduino UNO R3 最小系统板 · 原理图`（`50890104b60a4ad58b9ec7504028c606`，ONLINE）
- 日期：2026-12-18 ｜ 流程：E22 第三版 ｜ 日志：`docs/log.md` L-044 ｜ 上一版：`design/uno-multipage-report.md`
- 来源：用户要求 ① 优化元件簇位置 ② 扩大元件簇框使其尽量占满图页 ③ 修改图页名字

## 1. 布局参数

| 项 | v2 | v3 |
|---|---|---|
| 可用页区（框外沿范围） | 各自按 34 内边距 | 统一 `x 20~1150 / y 20~760`（页 1170×825，四边留 20） |
| 簇间距 | 82 / 102 / 50.5 | 统一 **30**（水平/垂直） |
| 框内边距（min_clearance） | 34 | **24**（最小安全间距；框贴页边） |
| 桩线长度 | 60 | 60（不变） |
| 标题栏避让区 | — | `[880, 20, 1150, 180]`（右上角保留；该区内不放框） |

## 2. 三页与图页名（重开验证）

| 页 | 图页 UUID | v3 图页名 | 页顶标题文本 | 器件 | 导线 | 框 | 文本 |
|---|---|---|---|---:|---:|---:|---:|
| P1 | `1ea7c759aced6d86` | `USB输入与串口` | `Arduino UNO R3 最小系统板 · P1  USB 输入与 CH340C 串口` | 9（含图框） | 34 | 2 | 3 |
| P2 | `0603b73e03590200` | `电源与复位指示` | `Arduino UNO R3 最小系统板 · P2  电源 / 复位 / 状态指示` | 11（含图框） | 24 | 3 | 4 |
| P3 | `602cb164be67eaef` | `主控晶振排针` | `Arduino UNO R3 最小系统板 · P3  ATmega328P 主控 / 晶振 / 排针` | 13（含图框） | 79 | 3 | 4 |

> 更正（v2 报告与 P59）：v2 记录「`modifySchematicPageName` 只对首图页生效、新建/复制页恒 false，P2/P3 树名只能显示 `USB与串口_2/_1`」已被本轮推翻——对三页分别调用改名并 `waitForReady` + 等待约 1.2~1.5s 后回读，三页均可改到目标名；关闭标签页重开后 `getCurrentSchematicAllSchematicPagesInfo` 仍是三个新名。**判据以重开后的页名为准，不以单次返回值为准。**

## 3. 簇框（扩大铺满）

| 簇 | 页面 | 成员 | 框 `[x1,y1,x2,y2]` | 宽×高 | 贴边情况 |
|---|---|---|---|---:|---|
| 1 USB-C 输入 | P1 | J1, R1~R4 | `[20, 20, 690, 760]` | 670×740 | 左/上/下贴 20，右接间距 30 到簇 2 |
| 2 CH340C USB-UART | P1 | U2, C1, C6 | `[720, 180, 1150, 760]` | 430×580 | 右贴 1150、下贴 20；下沿止于 y=180（避让右上标题栏区） |
| 3 5V / 3.3V 电源 | P2 | U3, D1, C7 | `[20, 20, 350, 760]` | 330×740 | 左/上/下贴 20 |
| 4 复位电路 | P2 | SW1, R5, C5 | `[380, 20, 610, 760]` | 230×740 | 上/下贴 20 |
| 5 状态指示 | P2 | LED1/R6, LED2/R7 | `[640, 180, 1150, 760]` | 510×580 | 右贴 1150、下贴 20；下沿止于 y=180（避让标题栏） |
| 6 16MHz 晶振 | P3 | Y1, C3, C4 | `[20, 380, 270, 760]` | 250×380 | 左贴 20、上贴 760 |
| 7 ATmega328P 主控 | P3 | U1, C2, C8, C9 | `[300, 380, 1150, 760]` | 850×380 | 右贴 1150、上贴 760 |
| 8 UNO R3 排针 | P3 | J2~J6 | `[20, 20, 870, 350]` | 850×330 | 左/下贴 20；右沿止于 x=870（避让标题栏区） |

**占满判据**：所有框外沿贴到可用页区边界 20（或相邻框间距 30）；仅右上角标题栏保留区导致 P1-2 / P2-5 的下沿、P3-8 的右沿止步。簇内器件相对居中，框内留白增大（"框是分区边界，不是紧身衣"，AGENTS 硬约束第 12 条）。

## 4. 验收证据

| 项 | 结果 | 证据文件 |
|---|---|---|
| `netMap` 逐键 diff | 38 网络 / 137 连接，`pre-layout3` → `after-layout3` **0 diff**（对 v2 `uno-multipage` 也 0 diff） | `design/snapshots/pre-layout3.json`、`design/snapshots/after-layout3.json` |
| 关标签重开持久化 | P1 9 件/34 线/2 框/3 文/DRC 0；P2 11/24/3/4/0；P3 13/79/3/4/0；页名保持 | `design/uno-multipage-v3-reopen.json` |
| 逐页 `check-coincide` | P1 44 引脚/34 标签/0 重合；P2 24/24/0；P3 82/79/0 | `design/uno-mvp3-p{1,2,3}-coincide.json` |
| 逐页 `wire-audit` | overlap / tJunction / endpoint / crossing / midCross / suspectMerge / labels.dangling / diffNetRectHit / diffPairShort / wireNetVsNetlist 全 **0** | `design/uno-mvp3-p{1,2,3}-wire-audit.json` |
| 逐页 DRC | 0 / 0 / 0 | 同上 verify / reopen |
| 源数据渲染目视 | 三页整页 PNG：框贴边占页、标题在框上方、无文字压图 | `design/shots/uno-mp-v3-p{1,2,3}.png` |

## 5. 产物与遗留

- 产物：`design/uno-multipage-plan-v3.json`、`design/uno-mv3-apply-p{1,2,3}-result.json`、`design/uno-multipage-v3-verify.json`、`design/uno-multipage-v3-reopen.json`、`design/snapshots/{pre-layout3,after-layout3}.json`、`design/shots/uno-mp-v3-p{1,2,3}.png`；脚本 `scripts/build/uno_mp_layout_v3.py`、`scripts/build/uno-mv3-apply-p{1,2,3}.js`。
- 遗留（不自动执行）：
  1. 框/标题导出 PDF 是否保留 → 待 E11 一并验；
  2. `AGENTS.md` / `README.md` 的工程状态与基线描述仍是旧数字，待用户确认后更新（协作契约不自动改）；
  3. P3 页名 `主控晶振排针` 与页内标题 `ATmega328P 主控 / 晶振 / 排针` 措辞差异：如需统一为「主控与晶振排针」，改一次 `modifySchematicPageName` 并重开验证即可。

## 9. 更正（L-045，真实 GUI 截图核对）

- `renderRegion` 不画图框/标题栏。客户端真实画面显示：**右下标题栏**（约 `x 480..1170 / y 0..200`，y 向上）才是避让区；v3 预留的「右上角 `[880,20,1150,180]`」方位错误。
- 后果：P3 底框 `c8=[20,20,870,350]` 与排针 J2–J6（含 J6=(440,100)）压进标题栏，与「Schematic1 / 图页 / 页 3 共 3」等字样重叠。见 `design/shots/uno-mp-v3-p3-gui.png`。需按右下避让区重排 P3（并复查 P1/P2）。
- **已修复**：见 `design/uno-multipage-report-v4.md`（L-046）——按真实右下标题栏 `[561,0,1170,190]` 重排三页，验收全过。
