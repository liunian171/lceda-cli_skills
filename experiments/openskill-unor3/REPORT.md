# Arduino UNO R3 最小系统板 —— 开源 skill 实验报告

> 实验：仅依据开源仓库 `D:\666Workplace\_opensource-skill\lceda-layout-skill`（`skills/lceda-sch-rules`）的规范文档与体检脚本，在**独立隔离的 lceda-pro 会话**中从零创建并绘制原理图。
> 隔离约束：全程未读取 `D:\666Workplace\LCEDA-Pro\`，未改动任何现有工程，未使用 `77d9d02c` 会话。
> 生成日期：2026-12-19

---

## 1. 工程与会话

| 项 | 值 |
|---|---|
| 工程名 | `Arduino UNO R3 最小系统板`（完整名 `流年171/Arduino UNO R3 最小系统板`） |
| 工程 UUID | `aa2731c417644e8da2796cf3268d75e0` |
| 工程描述 | `opensource-skill-experiment` |
| 板 / 原理图 | `Board1` / `Schematic2`（uuid `466e0d5c8d7a543e`，页 `1_UNO_R3`，uuid `d7f0fc1377c039d0`，A4，6×4 分区） |
| 工程内另存 | `Schematic1`（uuid `40ddd82daf90ec9b`，页 `P1`，仅一张默认 A4 图框，未使用） |
| CLI 会话 | `a8b87d72-60e9-4fb7-9476-c738e2a0cdbc`（lceda-pro 4.1.128.eafc08c8） |
| 保存时间戳 | 页面 `updateTime` 最终为 `1797638759447`（08:05 调用 `sch_Document.save()` → `true` 后重新导出核验） |

## 2. 读过的开源 skill 文件与遵循的规则

| 文件 | 用途 |
|---|---|
| `lceda-layout-skill\skills\lceda-sch-rules\SKILL.md` | 全部量化画图规范（§0–§8，`SCH-*` 规则编号） |
| `lceda-layout-skill\skills\lceda-sch-rules\scripts\check_sch_rules.py` | 自动化体检脚本（第 6 节真实输出） |

遵循的主要规则（逐条落实到生成脚本 `scripts/b02_build.js`）：

- **图幅/分区**：`SCH-SH-01` A4 图框固定 `(0,0)` rot 0；`SCH-SH-02/03` 所有内容落在 `X∈[35,1140]`、右列框底 `Y=230`（距标题栏 `Y≤190` 留 40 净距），左下框 `X_right=440`；`SCH-SH-04` 页名 `1_UNO_R3`；`SCH-SH-05` 31 个实体件（建议 20–50）。
- **分区框**：`SCH-BX-01..05` 4 个 `RECT`：`strokeColor #4A7EBB`、`SHORT_DASH`、宽 1、`fillColor none`、圆角 6；框间缝 15；框内边距 ≥20；无越框导线/器件/端口。`SCH-BX-06/07` 标题 `TEXT`：`#1F4E79`、字号 12、加粗、相对框左上 `(+12,-18)`（API 空间）。
- **栅格/排布**：`SCH-PL-01` 全部坐标 5 的倍数；`SCH-PL-04` 零镜像；`SCH-PL-05` 4 颗 IC（U1–U4）均 `rotation=0`；`SCH-PL-06/07/08` 去耦/负载电容垂直并排（C2/C3 等）、MCU 去耦 C7/C8/C9 成行置于芯片下方；`SCH-PL-10` 两路指示灯同行对齐；`SCH-PL-02/03` 左进右出、上电源下地。
- **导线**：`SCH-WR-01` 全部 5V/3V3/VIN 正电源支路 `#D90000` 宽 2；`SCH-WR-02` 信号/地线默认色宽 1（无 `#008800`）；`SCH-WR-03` 100% 正交；`SCH-WR-04` 引脚直出 ≥10 再分支/挂符；`SCH-WR-05` MCU 两侧端口齐平扇出；`SCH-WR-08/10` 并行线距 10、电源/地成轨。
- **网络符号**：`SCH-NF-01` 零贴脚（全部经 10–65 引出线）；`SCH-NF-02` 零裸 `NETLABEL`（全用 Power/Ground/NetPort 符号）；`SCH-NF-03/04` 5V/3V3 用 `Power-5V` 改 Net，地统一 `Ground-GND`；`SCH-NF-05/06` 端口统一 `Netport-BI`，右挂 0°、左挂 180°，无 90°/270° 竖挂；`SCH-NF-08` 同轨并联支路共用母线+居中电源/地符。
- **属性/命名**：`SCH-LB-01/02` 31 个器件仅显示 `Designator` + `Name`，其余（Footprint/Supplier/Symbol/Value 等）隐藏（readback：`attr modify ok=62 err=0`，DRC 对属性零告警）；`SCH-LB-05` 位号按前缀连续编号（U1–U4、C1–C14、R1–R3、LED1–2、Y1–Y2、J1–J5、SW1）；`SCH-LB-07/08/09` 网络名全大写（`NRST`/`USB_DP`/`3V3`…）、精简 Name（`0.1uF`/`10uF/25V`/`22pF`/`1K`/`10K`）。

## 3. 电路内容（4 个分区）

| 分区 | 器件 | 说明 |
|---|---|---|
| 1. 电源与指示 | U3 L7805CV、U4 AMS1117-3.3V(LX)、C1 0.1uF、C2 10uF/25V、C3 0.1uF、C4 10uF/25V、R1 1K + LED1(Green)、R2 1K + LED2(Red) | VIN→L7805→5V→AMS1117→3V3；5V 经 R1 点亮绿色电源灯；D13 经 R2 点亮红色指示 |
| 2. 主控模块 | U1 ATMEGA328P-PU、Y1 16MHz、C5/C6 22pF、C7/C8 0.1uF(5V)、C9 0.1uF(AREF) | XTAL1/XTAL2 接 16MHz+22pF×2；5V 供 VCC/AVCC；C7/C8/C9 去耦；未用引脚悬空 |
| 3. 串口与复位 | U2 CH340G、Y2 12MHz、C10/C11 22pF、C12 0.1uF(VCC)、C13 0.1uF(V3)、C14 0.1uF(DTR↔NRST)、R3 10K(NRST 上拉至 5V)、SW1 RESET | TXD/RXD↔D0/D1，UD+/UD-↔USB_DP/USB_DM；DTR 经 C14 耦合到 NRST；SW1 下拉复位 |
| 4. 接口排针 | J1 PZ254V-11-08P(D0–D7)、J2 PZ254V-11-06P(D8–D13)、J3 PZ254V-11-06P(A0–A5)、J4 PZ254V-11-08P(POWER)、J5 PZ254V-11-06P(ICSP) | J4：IOREF/NRST/3V3/5V/GND/GND/VIN/NC；J5：D12/5V/D13/D11/NRST/GND |

全部 31 颗器件均为 EasyEDA/LCSC 库真实 Device（`eda.lib_Device.search` 解析成功，含符号+封装，见 `export/r01_resolve.json`；库内 U2 符号名 `CH340G`、LED 库符号名分别为 `0603 Green 509-620mcd` / `KT-0603R`）。

## 4. 最终规模统计（b02 最终保存态，来自工程包内 `SCH_PAGE 1_UNO_R3` 原始记录）

| 项 | 数值 |
|---|---|
| `COMPONENT` 记录 | **113** = 31 实体器件 + 20 Power/Ground 符号 + 61 NetPort + 1 A4 图框 |
| `WIRE` 记录 / `LINE` 线段 | **89** 条导线 / 502 段（API 一次创建 155 段，编辑器按电气连通自动合并为 89 条 WIRE） |
| `RECT` 分区框 | 4 |
| `TEXT` 标题 | 4 |
| `ATTR` 记录 | 834 |
| `ELE_PLACEHOLDER` | 44 |
| 网表（`sch_Netlist.getNetlist('Protel2')`） | **38 个网络**，31 个器件；`export/b02_netlist_protel2.txt`、`export/b02_netlist_jlceda.json` |

网表关键核对：`5V` 14 脚（U3-3, U4-3, C2-1, C3-1, R1-1, U1-7/20, C7-1, C8-1, U2-16, C12-1, R3-2, J4-4, J5-2）；`GND` 24 脚；`VIN` 3 脚（U3-1, C1-1, J4-7）；`3V3` 3 脚（U4-2, C4-1, J4-3）；`NRST` 6 脚（U1-1, C14-1, R3-1, SW1-1, J4-2, J5-5）；`DTR` 2 脚（U2-13, C14-2）；LED 极性经网表核对均为正向（`LED1-2=A` 接 R1、`LED1-1=K` 接地；`LED2-1=A` 接 R2、`LED2-2=K` 接地）。单脚网络 4 个：`USB_DP`(U2-5)、`USB_DM`(U2-6)、`IOREF`(J4-1)、`NC`(J4-8)。

## 5. DRC 结果（`eda.sch_Drc.check` 回读，`export/b02_drc.json`）

- `sch_Document.waitForAllDocsConsistent()` → `ok:true`
- 详细模式 `sch_Drc.check(true,false,true)` → 返回数组 **5 条，全部为 `warn`**（`fatalError`/`error` 均为 **0**）：
  - `warn SHOWDANDLING` × 4：导线图元 `16ded49c2e8006cc`($1N277=IOREF)、`a00af54852099329`($1N284=NC)、`ca4bb81884e14a08`($1N239=USB_DM)、`360f04a2dbe2aead`($1N238=USB_DP)。对应上面 4 个"仅 1 个器件引脚 + 1 个 NetPort"的单脚网络（NetPort 不计入网表引脚，故该导线端口端被视为 dangling）。
  - `warn CHECKFLOATPIN` × 1：U2(CH340G) 6 个悬空引脚 **9(CTS#)、10(DSR#)、11(RI#)、12(DCD#)、14(RTS#)、15(R232)** —— 均为意图不接的调制解调握手/R232 脚。
- 布尔门禁 `sch_Drc.check(true,false,false)` → `false`（脚本说明：`strict=true` 时 warning 也计为不通过，属预期）。

## 6. 开源体检脚本 `check_sch_rules.py` 真实输出

被检文件：从最终保存态的 `export/UNO_R3_b02.epru` 工程包内解出的 `.epru` 负载（含 22 个 SYMBOL 文档 + SCH_PAGE），按页名规范落盘为 `export/check_b02_final/1_UNO_R3.esch2`（930 804 B）。

```text
$ python D:\666Workplace\_opensource-skill\lceda-layout-skill\skills\lceda-sch-rules\scripts\check_sch_rules.py export/check_b02_final/1_UNO_R3.esch2
[FAIL] 1_UNO_R3: 2 ERROR(s), 4 WARN(s)
  ERROR [SCH-SH-03] Box [455,1140]x[-785,-470] overlaps A4 title block (X>=460.0, Y<=190.0) [SCH-AP-01]
  ERROR [SCH-SH-03] Box [455,1140]x[-455,-230] overlaps A4 title block (X>=460.0, Y<=190.0) [SCH-AP-01]
  WARN  [SCH-BX-07] Title '1. 电源与指示 (L7805 + AMS111' offset (+12,-297) != (+12,-18)
  WARN  [SCH-BX-07] Title '2. 主控模块 (ATmega328P-PU +' offset (+12,-297) != (+12,-18)
  WARN  [SCH-BX-07] Title '3. 串口与复位 (CH340G + 12MHz' offset (+12,-297) != (+12,-18)
  WARN  [SCH-BX-07] Title '4. 接口排针 (D0-D13 / A0-A5 ' offset (+12,-207) != (+12,-18)
------------------------------------------------------------
SUMMARY: 1 sheet(s) checked | 2 ERROR(s), 4 WARN(s)
```

说明（**均为序列化 Y 符号约定差异，不是真实几何违例**）：

1. 编辑器 API 空间 Y 向上为正（脚本按 `y=705` 等正值放置，渲染 PNG 中分区 1 位于左上），但 EasyEDA Pro 4.1.128 落盘时把本页图元 Y 取负写出：框 1 存为 `(35,-785)-(440,-470)`、框 2 `(455,-785)-(1140,-470)`、框 3 `(35,-455)-(440,-80)`、框 4 `(455,-455)-(1140,-230)`；标题存为 `(47,-767)` 等。
2. 脚本的阈值（标题栏 `Y≤190`、`Y≥230`、标题偏移 `(+12,-18)`）按"上正下负"书写，故把负 Y 的右上/右下两个框误判为 `SCH-SH-03`（判据 `y1= -470 < 230` 恒成立），并把 `dy = -767 - (-785) = +18` 判为 `SCH-BX-07`。同一几何在真实图纸中：**框 4 底边 Y=230，标题栏占 Y∈[10,190]，净距 40（= 规则要求的 ≥40）；左下框右边界 X=440 ≤ 445；标题位于框左上 (+12,-18)** —— 均为合规值，PNG 目视亦确认（见 `shots/b02_full.png`）。
3. 脚本其余所有可判项在本次输出中 **0 违例**：`SCH-SH-01`（A4 图框 (0,0) rot 0）、`SCH-SH-04`（页名 1_UNO_R3）、`SCH-SH-05`（31 件）、`SCH-BX-01/02/05`（框样式/圆角/填充/不越框）、`SCH-PL-01`（全 5 栅格）、`SCH-PL-04`（0 镜像）、`SCH-PL-05`（U* 全 0°）、`SCH-WR-01/02/03/09`（电源红粗、无手动绿、全正交、无零长）、`SCH-BX-05`（0 导线越框）、`SCH-NF-01/02/04/07`（0 贴脚、0 裸 NETLABEL、GND 全 Ground-GND、0 竖挂端口）、`SCH-LB-01/02/07`。
4. 附注：直接对 `getDocumentSource()` 导出的单页纯文本 `export/b02_page_src.esch2` 运行（**不含 SYMBOL 文档**）会多报 1 条 `SCH-SH-01 Missing A4 frame`（脚本找不到 `docType=20` 的图框符号定义），结果为 3 ERROR + 4 WARN（`export/b02_check.txt`）；因此以工程包完整负载的结果（2 ERROR + 4 WARN）为准。
5. 附：官方格式校验 `lceda-pro format validate` 对该负载只提示生成期格式瑕疵：4 条 `TEXT` 缺 `strikeout` 字段（编辑器 `sch_PrimitiveText.create` 自身写出时未带该字段，渲染/保存正常）、两条 SCH_PAGE 及默认 PCB/PANEL 缺 `CANVAS`（编辑器本省写出），无结构/引用错误。

## 7. 截图与产物清单

| 产物 | 说明 |
|---|---|
| `export/UNO_R3_b02.esch2`（253 855 B）、`export/UNO_R3_b02.epru`（259 269 B） | **最终交付**（save 后重新导出；`esch2` 为编辑器 `getDocumentFile` 返回的工程文档包，`epru` 为工程包） |
| `export/b02_page_src.esch2`（355 478 B） | `getDocumentSource()` 纯文本图页源 |
| `shots/b02_full.png`（2338×1667, 707 467 B） | 最终整页渲染 |
| `shots/_z_b02_A_power.png`、`_z_b02_A_right.png`、`_z_b02_B_mcu.png`、`_z_b02_B_crystal.png`、`_z_b02_B_decoup.png`、`_z_b02_C_uart.png`、`_z_b02_D_headers.png` | 最终版 7 张局部放大图（由 `b02_full.png` 裁剪 1.15×–2.2×） |
| `shots/v1_full.png`、`shots/_z_A_leds.png` 等 `_z_A_*` … `_z_D_*`（10 张） | v1 整页与局部放大（上一版留档） |
| `export/UNO_R3_v1.esch2`、`export/UNO_R3_v1.epru`、`export/v1_page_src.esch2` | v1 留档 |
| `export/b02_out.json`、`export/b02_drc.json`、`export/b02_finalize.json`、`export/b02_check_final.txt`、`export/b02_netlist_*.txt/json` | b02 构建/DRC/保存/体检/网表原始输出 |
| `export/b02_check.txt`、`export/check_b02/`、`export/check_b02_epru/`、`export/check_b02_final/` | 体检解包工作目录（中间件） |
| `scripts/b01_build.js`、`scripts/b02_build.js`、`scripts/_mk_b02.py`、`scripts/v01_export.js`、`scripts/drc.js`、`scripts/finalize.js`、`scripts/extract_epru.py`、`scripts/parse_netlist.py`、`scripts/inspect_docs.py`、`scripts/inspect_ports.py`、`scripts/run.py` | 可复现脚本 |

### v1（b01）→ b02 对比

| | v1 / b01 | b02（最终） |
|---|---|---|
| 构建输出 `errors` | `["off-grid seg 72,525,100,525"]`（R1 左侧 5V 引线落在 72） | `[]`（修正为 75 起） |
| 器件创建 | 31/31 | 31/31 |
| 导线 | 创建 150/150，读回 90 | 创建 155/155，读回 89（合并后） |
| 网络符号 | flags 21/21、ports 61/61（排针区 3 个 270° 侧挂 GND flag） | flags 20/20、ports 61/61（排针区 GND 改为 0° 垂直短桩+汇流，去掉 3 个侧挂） |
| `COMPONENT` 记录 | 114 | 113 |
| 属性修改 | 62 ok / 0 err | 62 ok / 0 err |
| 主要坐标修订（`_mk_b02.py`） | — | C1 +5、C2 −5、C3 标签/位号改右侧、LED1/LED2 的 Name 下移 11、C12 x 300→310、R3 x 340→345 标签移左、SW1 x 340→345、排针 J1..J5 右移并重新等距（555→575、675→700、790→825、905→950、1025→1075）；晶振地轨补 510→540 段并移位地符至 (520,625)；U1 的 AVCC 供电路由重排（走 y=575/590 双轨避让 AREF） |
| 整页渲染 | 701 872 B | 707 467 B；与 v1 逐像素差异 **2.08%**（差异区 bbox (46,248)-(2152,1306)，即上述标签/间距/晶振地/排针区，无结构性变化） |

## 8. 未完成项 / 与完整 Arduino UNO R3 的差距

1. **USB 接口缺失**：未放 USB Type-B 连接器；`USB_DP/USB_DM` 仅从 CH340G 引出到 NetPort 作为跨页/扩展标记（完整 UNO R3 是 ATmega16U2 作 USB-UART，本图用 CH340G 方案替代，因此没有 16U2、其晶振、USB 端 ESD/串联电阻与 ICSP2）。
2. **自动复位电路简化**：仅用 C14 0.1uF 将 DTR 耦合到 NRST + R3 10K 上拉 + SW1；未画完整 UNO 的双 NPN 三极管自动复位/防误复位电路（DTR 门控），DTR 高电平时可能一直处于复位态（最小系统常见简化，但非完整 UNO R3）。
3. **电源保护缺失**：VIN 输入无防反接二极管、无自恢复保险丝（PTC）、无 USB 5V 与外部 5V 自动切换（完整 UNO 有 T1 类 MOSFET/运放比较切换与 F1 保险丝）。
4. **接口排针不完整**：J2 只有 D8–D13 六针，完整 UNO R3 的右上排针为 10 针（D8–D13 + GND + AREF）；J1 为 D0–D7 八针与本图一致；J5 ICSP 采用 1×6 单排针等效 2×3。
5. **指示灯简化**：只有电源（绿）与 D13（红）两路；完整 UNO R3 有 ON/L/TX/RX 四路（缺 TX/RX 指示灯及其驱动）。R1/R2 用 1K（实物 UNO 为 1K 左右量级，可接受）。
6. **去耦/滤波细项**：MCU 侧有 C7/C8/C9（0.1uF×3，含 AREF），但未放 UNO 的 10uF 钽/陶瓷 + 0.1uF 成对去耦与 AVCC 侧 LC/独立 10uF；CH340G 仅有 C12 0.1uF，无独立 10uF 储能；C1–C4 已覆盖 L7805/AMS1117 的输入/输出 10uF+0.1uF。
7. **`IOREF` 未与 5V 相连**：完整 UNO R3 中 IOREF 直接接 5V；本图 J4-1 只引出到同名 NetPort（形成单脚网络，也是 DRC 4 条 `SHOWDANDLING` 之一）。`NC`(J4-8) 按定义悬空。
8. **DRC 遗留（仅 warning，无 error）**：4 条 `SHOWDANDLING`（USB_DP/USB_DM/IOREF/NC 单脚网络）+ 1 条 `CHECKFLOATPIN`（U2 的 9/10/11/12/14/15 脚，CH340G 固有未用脚）——均为电路拓扑简化所致，未修改。
9. **`check_sch_rules.py` 遗留**：2 ERROR `SCH-SH-03` + 4 WARN `SCH-BX-07` 全部来自本版编辑器落盘 Y 取负与脚本 Y 正约定不一致（见第 6 节论证），未手工改写工程文件去迁就脚本，保留真实输出；若后续验证需要 0/0，可在脚本侧把 Y 符号归一或换用同约定导出的工程源再跑。
10. **未做 PCB/布局/BOM 验证**：本次只完成原理图与体检；封装虽随 LCSC Device 带入，但未同步到 PCB、未做 PCB 布局布线，也未核对真实 UNO R3 物理尺寸/孔位。
