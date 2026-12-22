# Arduino UNO R3 最小系统板原理图完善（2026-12-22，L-114）

对象：`D:\666WorkSpace\LCEDA_WorkSpace\Arduino UNO R3 最小系统板 · 原理图`（A 机本地 `.eprj3`，project UUID `06510fed4095edb453cb41b70b00c1d1f09f67e935ab59a5028c7c84fcdfd881`，用户会话 `09372a6d-9b60-4414-a202-cfa9d1139861`）。
本次用户要求：基于最小系统板，从**功能与安全**、**用户操作需要**两个出发点修改完善原理图；随后确认了 VIN 仅 5 V 级、TX/RX 绿灯、RESET 增强、P3 去耦整理、SW1 内部短接清理、增加 I2C OLED 排母、可加测试点、接口默认排母（少数排针）等要求。

## 1. 结果摘要

| 项 | 修改前 | 修改后 |
|---|---:|---:|
| 图页 | 4 | 4 |
| 实际器件 | 30（P1 8 / P2 10 / P3 12） | 49（P1 15 / P2 13 / P3 21） |
| 原理图网络 | 38 | 40 |
| 引脚连接（netMap 总数） | 137 | 177 |
| DRC | 1 warn（ATTRMATCHCODE C6/C7） | **0** |
| 导线/标签重合、重叠、T 接、端点重合、异网络交叉、折点压脚、差分短路 | 均 0 | 均 0 |
| P1 wire-audit label rect hit | 1（既有 GND@740,390 压 CH_V3 导线，未变） | 1（同一既有项，无新增） |
| 四页 `format validate --lenient` | — | 4/4 `ok:true` |
| 备份 | — | `design/backups/uno-r3-pre-improve-20261222/`（整工程副本 + SHA-256 清单） |

现在四页明细表开关仍为：P1 false、P2 false、P3 false、P4 true。各页 DRC 0。

证据主目录：[design/uno-improve/evidence](evidence)；修改前后渲染：[design/uno-improve/shots](shots)（before-P1/P2/P3/P4）与 [evidence/final-P1.png](evidence/final-P1.png)、[final-P2.png](evidence/final-P2.png)、[final-P3.png](evidence/final-P3.png)、[final-P3-c8.png](evidence/final-P3-c8.png)、[final-P4.png](evidence/final-P4.png)。
选型与数据手册核对：[selection-and-datasheets.md](selection-and-datasheets.md)，PDF 存于 [datasheets](datasheets) 与 [datasheets/lcsc](datasheets/lcsc)。

## 2. 按出发点逐项说明

### A. 供电与安全

**最终拓扑（VIN 仅 5 V 级，不做 12 V 稳压）：**

```text
USB-C J1 VBUS(A4B9/B4A9) ──► F1 SMD0805P050TF (500mA/6V PTC) ──► U5 LM66100DCKR ──► +5V
                                  │ VBUS_IN                          ▲ VIN(1)  VOUT(6)
                                  ├─ C10 100nF → GND                │ CE(3) 接 VOUT(+5V) = always-on RCB
                                  └─ D2 USBLC6-2SC6 ESD            │ ST(5)、NC(4)、GND(2) → GND
J2.8 VIN(外部 5V 级, ≤5.5V) ─► D1 SS14 (A=VIN, K=+5V) ─────────────────────────────────► +5V
U3 AMS1117-3.3：+5V → +3V3；C12 10uF 加在 +5V 输入侧，C7 10uF 保留输出侧
```

- **F1 500 mA PTC（C438897）** 串在 USB VBUS 与系统之间；数据手册 p2：Ihold 0.50 A、Itrip 1.00 A、Vmax 6 V、Imax 100 A、R 0.150–0.850 Ω。是粗过流保护，不是精确限流 eFuse。
- **D2 USBLC6-2SC6（C2687116）**：5 V 工作电压、±30 kV 接触/空气 ESD、Ipp 6 A(8/20 µs)（UMW 手册 p1–p3）；pin1+pin6 接 `USB_DP`，pin3+pin4 接 `USB_DN`，pin5 接 `VBUS_IN`，pin2 接 GND。
- **U5 LM66100DCKR（C717054）**：TI SLVSEZ8A p3：pin1 VIN、2 GND、3 CE、4 N/C、5 ST、6 VOUT；1.5–5.5 V、Imax 1.5 A、RON 79 mΩ typ@5 V。本设计 **CE 接 VOUT（+5V）**，按 §8.3.2 为 always-on reverse current blocking；当外部 VIN 抬高 +5V 至高于 USB VIN 约阈值时关断，阻止外部电源向 USB 倒灌。ST 不用时接 GND（p3）。
  - **为什么不采用最初提的两颗 LM66100 交叉 ORing**：TI 手册 §9.2.2.1 明示两路输入长时间相等时两颗都可能完全关断；USB 5 V 与 VIN≈5 V 正是该场景。因此 VIN 路保留 D1 SS14（本身阻断反向输入和 +5V 向 VIN 倒灌），USB 路用单颗 LM66100（CE=VOUT）。VIN 供电时 +5V 轨约等于 VIN−VF(SS14)（约 4.6–4.9 V，随负载），在 ATmega328P 16 MHz 的 4.5–5.5 V 范围内但余量偏小；重载 3.3 V 或需满 5.0 V 时建议用 USB 供电或保证 VIN≈5.25 V。**这是原理图级推算，未做样机验证。**
- **VIN 规格**：仅 5 V 级外部稳压电源，推荐 5.0–5.25 V、绝对不超过 5.5 V；**禁止 7–12 V / 电池组**。原工程 VIN 就是 D1(SS14, A=VIN, K=+5V) 到 +5V，此方向保留。
- **CH340C USB 数据线直连**：数据手册 p2/p3 建议 UD+/UD− 不额外串接电阻、直接连 USB 总线；故**删除 R1/R2（22 Ω）**，`USB_DP` 直连 **U2.5(D+)**、`USB_DN` 直连 **U2.6(D−)**；原网络 `UD_P/UD_N` 合并进 `USB_DP/USB_DN`。
- **CH340C VCC 去耦**：手册 p2/p3 要求 VCC 外接 0.1 µF；保留 C6 10 µF，新增 C11 100 nF 并接在 U2.16→+5V 轨上；C1 100 nF 仍在 CH_V3（V3 pin4）到 GND。
- **C12 10 µF**：作为 U3 输入 +5V 轨储能，放在 P2 电源簇上方空白区，经独立 `+5V`/`GND` 符号接入全局 +5V/GND。**未直接并到 U3.3 引线**：现有 +3V3 回环线包围了 U3 左侧走线区（见 `docs/build-journal-uno-r3.md` 本轮记录）；若后续 PCB 布局，应把 C12 紧靠 U3 VIN 与地。
- **C7 Name 属性修复**：由长料号字面量改为 `={Value}` 且可见；C6 同改；二者 DRC `ATTRMATCHCODE` 清零。

### B. 用户操作需要

- **TX/RX 绿色状态灯**：LED3（TX，+5V→R8 1kΩ→LED 阳极→阴极→`D0`），LED4（RX，+5V→R9 1kΩ→LED→`D1`）；低电平点亮。LED 为 KT-0603G（C12624），限流电阻 1 kΩ（C21190）。`D0`=CH340 TXD 即 MCU RXD（Arduino 串口 RX），`D1`=CH340 RXD 即 MCU TXD（Arduino 串口 TX），所以 LED3=TX 发（USB→MCU 方向）接 `D0`，LED4=RX 收接 `D1`；详见 P1 文字说明。
- **RESET 增强**：新增 C13 100 nF（RESET→GND）与 D3 1N4148WS（跨 R5：阳极 A=RESET@400,710；阴极 K=+5V@440,710，外接 +5V flag）。SW1 内部短接 canonical：只取 **SW1.1=RESET**、**SW1.3=GND**；**SW1.2/SW1.4 显式 NC** 且回读 `noConnected:true`；不再外部并线。
- **P3 去耦整理**：C8 100 nF 竖直（U1.4 VCC 左侧直接同高到 y645）；C9 100 nF 竖直（U1.18 AVCC 右侧直接同高到 y535）；C2 100 nF 竖直（U1.20 AREF 右侧直接同高到 y555）；三颗非地端在上、GND 端在下，就近 Ground 符号；删除旧横向桩线/旧线。C3/C4 晶振负载电容保持原位。
- **排母/排针（用户要求：接口默认排母，少数更推荐排针保留排针）**：
  - J2（1×8 排母）、J3（1×6 排母）、J4（1×8 排母）、J5（1×10 排母）替换原排针；脚位/坐标/网络与原来一致；**J2.1 保留 NC**（原工程 J2.1 就是 NC，新排母已回读 noConnected true）。
  - J6（2×3 ICSP，型号 PZ254V-12-06P-RD）保留**排针**公头（编程器直插）；引脚序：1 MISO(D12)、2 +5V、3 SCK(D13)、4 MOSI(D11)、5 RESET、6 GND。
  - 料号：J2/J4 = `PM2.54-1x8PZZ-H8.5`（C54876730，SHOU HAN）；J3 = `PM2.54-1x6PZZ-H8.5`（C54876728）；J5 = `PM2.54-1X10P-H85`（C42431852，JXTCONN）；均 2.54 mm 直插排母。
- **I2C OLED 排母 J7**：`PM2.54-1x4PZZ-H8.5`（C54876726）4P 排母，位于 P3 右侧；pin1 GND、pin2 +5V、pin3 SCL=`A5`、pin4 SDA=`A4`。R10/R11（0603WAF4701T5E，C23162，4.7 kΩ）从 A4/A5 上拉到 +5V，共用 1 个 +5V Power flag。OLED 模块须支持 5 V 供电（常见 0.96"/1.3" 4-pin SSD1306 模块多数支持 3.3–5 V；纯 3.3 V 模块请自行确认/改接 +3V3）。
- **测试点 TP1–TP6**：Keystone `5019`（C238131，SMD 紧凑测试点）：TP1 +5V、TP2 RESET、TP3 +3V3、TP4 D0/TX、TP5 GND、TP6 D1/RX；全部在 P3 左侧空白区排成 2×3 阵列。
- **文字/使用说明**：P1 增加 USB 保护链注释和 TX/RX 绿灯注释；P2 增加 C12/C7 说明；P3 标题改为“8 UNO R3 接口 · J2-J5/J7 排母 · J6 ICSP 排针”，并加 TP/ICSP/J7 OLED 注释；**P4 增加“使用说明 (User Guide)”+ 12 条要点**（供电/VIN 5 V 级/双向 +5V 口/指示灯/下载复位/编程/J2–J5 引脚/J7 OLED/测试点/安全边界/接口形式/未验证声明）。

## 3. 电气变更核对（基线 → 终态）

基线 38 网/137 连接 → 终态 **40 网/177 连接**。machine diff 见 [evidence/netmap-diff.json](evidence/netmap-diff.json)，断言通过记录见 [evidence/netmap-assertions.txt](evidence/netmap-assertions.txt)。

- 新增网络：`VBUS_IN`（J1.A4B9,B4A9、F1.1、D2.5、C10.1）、`VBUS_FUSED`（F1.2、U5.1）、`TX_LED`（LED3.2、R8.2）、`RX_LED`（LED4.2、R9.2）。
- 删除网络：`UD_P`（并入 USB_DP）、`UD_N`（并入 USB_DN）。
- `USB_DP`：J1.A6,J1.B6,U2.5,D2.1,D2.6；`USB_DN`：J1.A7,J1.B7,U2.6,D2.3,D2.4。
- `+5V`：移除 J1.A4B9/B4A9（改为 VBUS_IN）；新增 C11.1,C12.1,D3.1,J7.2,R10.2,R11.2,R8.1,R9.1,TP1.1,U5.3(CE),U5.6(VOUT)。
- `GND`：新增 C10.2,C11.2,C12.2,C13.2,D2.2,J7.1,TP5.1,U5.2,U5.4,U5.5；移除 SW1.4（NC）；SW1.3 保留。
- `RESET`：新增 C13.1,D3.2,TP2.1；移除 SW1.2（NC）；SW1.1/C5.2/R5.1 保留。
- `D0` 新增 LED3.1(阴极),TP4.1；`D1` 新增 LED4.1,TP6.1；`A4` 新增 J7.4,R10.1；`A5` 新增 J7.3,R11.1；`+3V3` 新增 TP3.1。
- 所有其他网络成员不变；原 R1/R2 四个引脚移除、SW1.2/SW1.4 移除、J1.A4B9/B4A9 与 U2.5/U2.6 按上述迁移；其余全部基线引脚仍在原网络。`VIN` 仍为 D1.1、J2.8；`AREF` 仍为 C2.1、J5.8、U1.20。

## 4. 验收证据（均为真实 EDA 调用/落盘回读）

- **备份**：`design/backups/uno-r3-pre-improve-20261222/`（17 文件，逐文件 SHA-256 清单 `manifest.json`）。
- **最终快照/审计**（live 会话 `09372a6d…`，`evidence/live-final-P*-{snap,wire-audit,graph,coincide,drc}.json`）：
  - 4 页 DRC 全 0（`drc-dump.js` total 0，byType {}）；snapshot 报告 netCount 40 / connCount 177；P4 无电路对象。
  - `wire-audit.js`（源 LINE 几何）：四页 overlap same/diff 0/0、tJunction diff 0、endpoint diff 0、pins.midCross 0、crossing diff/same 0、labels dangling 0、diffPairShort 0；P1 `labelRectHitCount=1` 为基线同项（GND@740,390 隐藏 attribute 与 CH_V3 既有 hit），P2/P3/P4 为 0。
  - `wire-graph-audit.js`：四页 multiNetGroups []、nonOrthogonal []、overlap same/diff 0/0、tJunction same/diff 0/0、endpoint []、crossing same/diff 0/0、pins.midContacts 0。
  - `check-coincide.js`：P1 88 pin/63 label、P2 44/33、P3 105/98、P4 0/0，pin/label coincidence 均 []。
  - `snapshot.js`/dump：P1/P2/P3 `showTitleBlock=false`，P4 `showTitleBlock=true`；P1 41 导线、P2 19、P3 89、P4 0。
  - 修改后落盘文件：`sch/Schematic1/{USB输入与串口,电源与复位指示,主控晶振排针,项目明细表}.esch2` 时间 2026-12-22 01:58–01:59，大小 1004464/799596/1131913/89379 bytes；`lceda-pro format validate --lenient true` 四文件全部 `ok:true`（[evidence/format-validate-summary.json](evidence/format-validate-summary.json)）。
- **最终 netMap 断言**：`evidence/netmap-assertions.txt`（PASS）；diff 机器可读结果 `evidence/netmap-diff.json`。
- **渲染**：`renderRegion`（当前源数据，非冻结视口）：before-P1/P2/P3/P4 与 final-P1/P2/P3/P3-c8/P4 均在 [shots](shots) / [evidence](evidence)；目检确认：P1 USB 保护链、D2 ESD、TX/RX 绿灯及注释清晰且不出框；P2 C12/C13/D3/GND 不压 SW1 标注；P3 C8/C9/C2 竖直在上供电/AREF、下接地，测试点/排母/OLED/J7 注释/ICSP 注释不重叠；P4 使用说明在左上大块空白区，不进入明细表区域（明细表真实 GUI 截图本轮未另拍；仅通过坐标与 showTitleBlock 回读确认）。
- **落盘前后基线与试跑**：`design/snapshots/uno-improve-before-P1..P3.json`；改造先在 `design/_tmp/uno-probe` 副本 headless 会话试跑多轮（标题/排母/去耦），终态验证后再落 live；临时副本会话已关闭清理（保留结论于本轮 log）。

## 5. 复现/脚本

| 脚本 | 作用 |
|---|---|
| `scripts/audit/lcsc-datasheet.py` | 由 LCSC 料号（经 EDA `lib_Device.getByLcscIds` 的 `otherProperty.Datasheet`）或数据手册页 URL 下载 PDF + `index.json`；空链接例外记录并提示回退原厂 |
| `scripts/build/uno-v10-apply-p1.js` | P1：删 R1/R2 与旧 +5V/VBUS 桩线，加 F1/U5/D2/C10/C11/LED3/LED4/R8/R9，重接 USB_DP/DN、VBUS 保护链、TX/RX 灯、C6 属性修复；含 `resumeAfterDelete` 恢复模式 |
| `scripts/build/uno-v10-apply-p2.js` | P2：加 C12/C13/D3，重建 RESET 树与 SW1 地线，SW1.2/4 NC，C7/C12/C13 属性修复 |
| `scripts/build/uno-v10-apply-p3.js` | P3：替换 J2–J5 为排母，加 J7/R10/R11/TP1–6，移动并重接 C8/C9/C2，更新标题与注释 |
| `scripts/build/uno-v10-annotate.js` | P1/P2/P4 注释（零网表）+ P3 OLED 注释位置修正；幂等 |
| `design/uno-improve/evidence/live-*-apply*.json` | 每次写入真实回读、netMap、DRC、save 结果 |

**注意（教训）**：调用 `lceda-pro invoke --session` 时 `--args` 里的 `projectId` 必须与当前会话/目标工程一致；本轮曾误把 scratch 副本的 projectId 传给 live 会话，导致 P1 旧线/R1/R2 先在内存被删而组件创建报 `PROJECT_NOT_FOUND`。核实磁盘未变（P1 `.esch2` SHA-256 与备份一致）后，用脚本的 `resumeAfterDelete` 模式在 live 续建并 save 成功，未留下脏数据。详见 log L-114 与 playbook P102。

## 6. 未验证 / 后续（不宣称）

1. 仅原理图级：未做 SPICE/瞬态仿真、未打样/上电；LM66100 实际反向阻断阈值/切换、PTC 动作电流与温升降额、USBLC6 残压、USB 眼图、AMS1117 带载与热、RESET 100 nF 后自动复位脉宽/可靠性、OLED 模块 5 V 兼容性均待样机实测。
2. PTC 是粗过流保护，非精确限流；VIN 仍是未受控 5 V 输入（≤5.5 V），过压/反接 7–12 V 会损坏；+5V 引脚是双向电源口，禁止与 USB/VIN 同时外灌。
3. C12 的 +5V/GND 以独立符号接入全局网络，未直接并到 U3.3 引线；PCB 布局时必须把它放到 U3 VIN 紧邻；其余去耦 PCB 摆放约束见前文。
4. P1 既有 `GND` 名称（隐藏 attr @740,390）与 CH_V3 导线的 wire-audit labelRectHit 为基线存量，未新增；可见文字位置未改。
5. 本轮未跑 `round-accept.py`（它需要以基线 expected 处理预期网络增删；本轮用等价的 snapshot/wire-audit/graph/coincide/drc-dump/netMap 逐项断言 + format validate 代替）；未拍真实 GUI 截图；未更新 PCB/BOM 导出、未提交 git。

## 7. L-115 画后反馈（规范已补，原理图待整改）

用户对 L-114 终态提出 7 条可读性反馈（U1 +5V 未用 netflag；Y1/C3/C4 未共享本地单一标签并需分支表示别处连接；C10 孤立；U3 +3V3 跨体半圈环绕；框内未居中；DTR×C11、C6/C7/U2 字体非默认、+5V 轨过短；R10/R11 孤立）。逐条归类、实读证据、规范缺口、机器断言与修复建议见 [L115-post-drawing-review.md](L115-post-drawing-review.md)；L-115 轮只读 live 并补充 `AGENTS.md` 17/23、`scripts/lib/preflight.js` 新断言及测试、P104/B-27/E48/L-115/§39 文档。

**E48 已完成（2026-12-22 L-117）**：7 条均已整改并真实 live 落盘/重开可见窗口验证，实际器件 49、**netMap 与改动前逐键相同（40 网/177 连接）**、四页 DRC 0、P1/P2/P3 wire 41/20/84；new assertion 仅剩 P1 J1 pin-hull 代理已知误报 1；详见 [E48-remediation-report.md](E48-remediation-report.md) 与 [evidence/e48-final-P1.png](evidence/e48-final-P1.png)…[e48-final-P4.png](evidence/e48-final-P4.png)。因此本 README §1 的 L-114 描述为历史记录，最终态以 E48 报告为准。

**L-118 已完成（2026-12-23）**：在 E48 基础上按用户反馈合并 C10 的 VBUS_IN 旗标（与 F1.1 共用 Power VBUS_IN@150,560）、合并 C7 的 +3V3（与 U3.4 共用 Power +3V3@240,460）、重画 Y1 晶振为“水平 Y1 + 竖直 C3/C4 rot270 + 顶部水平 rail y570 + 电容正下方 GND + 节点短分支 XTAL 标签”；并补强 AGENTS 17/18/23、新增 preflight `assertCapPowerFlagSharing`/`assertCrystalLoadLayout`。最终 live 实际器件 49、netMap 与 E48 前逐键相同（40/177）、四页 DRC 0、P1/P2/P3 wire 40/19/84；详见 [L118-wiring-norms-report.md](L118-wiring-norms-report.md) 与 [evidence/l118-final-P1-c10.png](evidence/l118-final-P1-c10.png)、[l118-final-P2-u3.png](evidence/l118-final-P2-u3.png)、[l118-final-P3-crystal.png](evidence/l118-final-P3-crystal.png)。

**L-119/L-120 已完成（2026-12-23，UNO 工作标签 L-119；流水号让位于并行 ESP32-C3 L-119）**：按“同网局部支路顺序 网络标识 → 电容 → 目标器件引脚”整改 F1 左侧 C10（`VBUS_IN@75,560 — C10@110,560 — F1.1@180,560`）、Y1（XTAL1 标签在电容左外侧、XTAL2 在右外侧）、C1/C7/C12/C9/C2 共 8 处，并把 P2 c1 整簇右移 +30 保持居中；新增 preflight `assertCapBetweenIdentifierAndPin` 与测试、AGENTS 23㉛/㉚修订。最终 live 实际器件 49、netMap 与 L-118 前逐键相同（40/177）、四页 DRC 0；旧 L-118 态被新断言抓出 8 项，新态 capOrder 全 0（仅 P1 J1 pin-hull 已知代理误报 1）。详见 [L119-routing-order-report.md](L119-routing-order-report.md) 与 [l119-final-P1-c10.png](evidence/l119-final-P1-c10.png)、[l119-final-P1-c1.png](evidence/l119-final-P1-c1.png)、[l119-final-P2-u3.png](evidence/l119-final-P2-u3.png)、[l119-final-P3-crystal.png](evidence/l119-final-P3-crystal.png)、[l119-final-P3-c9c2.png](evidence/l119-final-P3-c9c2.png)。
