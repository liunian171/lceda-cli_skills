# 便携电源质量分析仪 PCB 布线复盘与当前 skill 的 PCB 缺口

> 日期：2026-12-23  
> 对象工程：`D:\666WorkSpace\LCEDA_WorkSpace\便携电源质量分析仪`  
> 对照仓库：`D:\666WorkSpace\LCEDA\lceda-cli_skills` 的当前工作树  
> 结论口径：**【实测-read】**＝目标源文件解析或同哈希副本的 `lceda-pro` 回读；**【推断/EST】**＝由几何/命名推得的工程解释；**【OPEN】**＝本次未验证。

## 0. 先说结论

- 目标是一块**已完整布线、可原生 DRC 通过**的四层混信号、双面贴装板：162 个器件、526 个焊盘、1037 条直线、621 段圆弧、335 个过孔、16 个 POUR、81 条板级字符串。把原工程复制到同哈希副本，用 lceda-pro 4.1.128 执行 `pcb_Drc.check(true,false,true)` 得 `[]`，`getDrcResult()` 为 `state=passed,totalCount=0,failedItems=0`。【实测-read】
- **最值得学的不是“线画得整齐”，而是分区与物理实现配套**：双面功能分工；L2（Inner1）整层 GND 参考面；Inner2 作信号/电源混合布线层；大电流网用双层局部实心铺铜；模拟测量信号只走 Top、短且少换层；网路宽度、弯曲半径、过孔阵列按电流/功能分级。
- 当前 skill 的 PCB 部分已经有**较强的摆放规则**和一套 USB/圆角几何审计，但距目标这种板仍需补的主要是：**铺铜/地平面/过孔的生成与验收、电流驱动的网络类、精密模拟与开尔文式取样规则、按信号类别/线宽分层的弯曲与斜线策略、统一的路由验收闸门、以及过时状态与入口文档的一致性**。
- 目标工程也有**不能盲目照搬的点**：自定义规则下的 DRC 0 不等于 DFM/SI/热签核；叠层回读总厚明显异常；大量过孔落在 SMD 焊盘内；存在 12 条 >3.5 mm 的 45° 长斜线。详见 §5。

---

## 1. 工程与文档盘点

工程目录共 10 个文件：

| 类别 | 文件 | 说明 |
|---|---|---|
| 说明文档 | `eprj3-intro.md` | 工程内唯一的 Markdown 文档，121 行；说明 `.eprj3` 文件夹化格式、JSON 行记录与用 `lceda-pro doc format` 核验 |
| 工程索引 | `便携电源质量分析仪.eprj3` | 工程名、owner、四张原理图页的映射；内嵌 README 是嘉立创开源模板，未填写实质内容 |
| 原理图 | `模组与电源`、`接口`、`输入测量`、`输出测量`、`问题`（删除记录） | 四张有效页；页面文字给了功能分区名称（输入测量含“测量IC/去耦/NTC/电流分流/REF偏置/I²C上拉/电压分压/电流通道RC”） |
| PCB | `pcb/PCB1.epcb2` | 4.65 MB；前部是内嵌符号/封装库，约 8177 行起为实际 `docType:"PCB"` 块（6167 条记录） |
| 面板 | `panel/Panel1.epan2` | 仅有 DOCHEAD/META/CANVAS 的面板配置，无额外布线信息 |

**没有发现其他设计说明或布线笔记。** 以下布线结论来自实际 PCB 记录，而不是来自不存在的文档。

### 1.1 副本原生回读（不改原件）

- 副本 PCB 文件 SHA-256 与原文件一致：`e6f4c932dd8078618734ed144c9ea3b3620702095d6a27c56bac3bdea1b7110d`。
- 用独立 headless 会话打开副本，读取后在副本上跑 DRC；**未打开、未保存、未修改原始工程**。
- API 回读：`Component 162 / Pad 526 / Line 1037 / Arc 621 / Via 335 / Pour 16 / Polyline 11 / Fill 6 / Region 1 / String 81`；`ruleName="自定义配置"`。原始源文件 `LINE` 记录 1042 条，其中少量零长/退化段不被 API 计入。
- DRC：`pcb_Drc.check(true,false,true)` 返回 `[]`；`getDrcResult` 为 `passed`、`totalCount=0`、`failedItems=0`。**这是工程自带自定义规则下的结果，不是 JLCPCB/嘉立创 DFM、阻抗、热或安规签核。**

---

## 2. 目标工程的布线特点（实测）

### 2.1 叠层与层职责：整层 GND + 混合信号内层

原生 `getStackup()` 显示四层铜箔：`Top Layer(1) / Inner1(15) / Inner2(16) / Bottom Layer(2)`，其中 `Inner1` 类型是 `PLANE`。源码在 `LAYER_FILL,15` 中存了覆盖全板的 `GND` 大铜面（含避让/开孔多边形）；**Inner1 是专用地平面，不是普通走线层**。

| 图层 | 线数 / 使用网络数 / 线直段总长 | 线宽范围（mil → mm） | 角色（观察） |
|---|---:|---|---|
| Top(1) | 588 / 83 / 1215.8 mm | 9.84–27.56 → 0.25–0.70 mm，主力 10 mil | 器件主面；短互连、模拟前端、局部电源铜、部分跨区信号 |
| Inner1(15) | 无 LINE；`LAYER_FILL` GND 整层 | — | **GND 参考/回流平面** |
| Inner2(16) | 208 / 17 / 832.1 mm | 10–19.685 → 0.254–0.50 mm | 不是纯电源层：走 3V3/3V3A/3V3B、I2C、UART、SWD、EN、LCD_RST、TP_INT、KEY、ENC_SW、USB_VBUS 等 17 个网；有 3V3A 局部铺铜 |
| Bottom(2) | 246 / 46 / 800.6 mm | 9.84–39.37 → 0.25–1.00 mm，含 15 段 1.0 mm | 长线/低速总线、底层功率器件与 1.0 mm 大电流线、Bottom 丝印/测试点 |

还有 621 段 `ARC`（Top 299、Bottom 171、Inner2 151；全部 `arcType:"DOT"`），总弧长按半径×夹角估算约 473 mm；其中 529 段的两端都与同网同层直线端点相接，说明它们主要是**走线圆角过渡**而非孤立装饰。

**要点**：

- 这是“**L1 信号/器件 + L2 完整 GND + L3 信号/电源混用 + L4 底层长线与功率**”的方案；它不符合当前 skill 草稿中“L3 必须是电源平面”的单一路径，但原生 DRC 通过，说明层角色应由项目叠层/回流/布线目标决定，而不是固定模板。
- 地网只有一个 `GND` 网络（119 个焊盘），没有拆分 AGND/DGND；模拟区靠 **GND 整层 + 局部模拟电源/去耦 + 区域布局** 处理，而不是切地。
- GND 还同时在 Top、Inner2、Bottom 做了 3 个多边形铺铜，并配合 177/335 个 GND 过孔，说明“地”是**整层平面 + 多层铜 + 缝合过孔**共同完成，不是用几十根细地线连通。

### 2.2 双面功能分区与双通道对称

器件按层：**Top 135 件、Bottom 27 件**。Bottom 并非零散摆放，而是有明显功能：

- 高电流/接口相关：`J1–J6` 全部 6 个 XT60/XT30 电源连接器、`R1–R4` 分流电阻、`F1/F2` 保险丝、`JP2/JP4` 三针量程选择跳线；
- 人机/调试：`SW1/SW2` 按键、`ENC1` 编码器、`D_led/D_pwr` 指示灯、`J12` 屏幕 FPC、`TP2–TP6` 测试点；
- 1 个底层去耦 `C_vddgpio`。

Top 则集中模拟/数字 IC 与大部分小信号阻容：输入/输出测量 IC `U2/U3`（INA282）、`U4/U5`（ADS1115）、主控模组 `U1`（BK7258）、USB 串口 `U8`（CH340K）、LDO/降压 `U9/U6`、功放 `U10`、SD/TFT 连接器等。【实测器件位号、层与网络；用途由器件型号与网络名识别】

板框 100×90 mm（圆角 3 mm）。物理上**左侧 B 通道/右侧 A 通道**形成近似镜像的两个模拟前端簇：右上是 `R1/R3 + U2 + U4`，左上是 `R2/R4 + U3 + U5`；两路分别有同名带 `_B` 后缀的阻容和独立的 `REF_A/REF_B`、`VIN_SENSE/VOUT_SENSE` 等。布局是大分区对称 + 局部为走线/净空微调，**不是严格等坐标镜像**。

**要点**：当前 skill 的“默认 Top 单面”在 ESP32-C3 项目是用户确认的项目决策，但对本目标不成立。对于大电流/面板交互/显示 FPC 等板，Bottom 被有意用作功能面；通用规则应要求记录 `assembly_side_plan`、对双面回流/装配成本/可测性作检查，而不是把 Top-only 当默认真理。

### 2.3 大电流走“网络类 + 双层局部实心铜皮”，不是单靠细线

工程自带的自定义 `RULE_SELECTOR` 显示：

- `PWR_30A`（默认线宽 212.6 mil≈5.4 mm，`SAFE=copperThickness2oz`）赋给：`PWR_IN`、`A_HI`、`A_LO`、`A_LO_OUT`、`B_HI`、`B_LO`、`B_LO_OUT`、`VOUT_IN`；
- `PWR_5A`（默认 19.685 mil=0.5 mm）赋给：`3V3`、`3V3A`、`U9_OUT`、`VIN_RAW`；
- `SENSE`（10 mil）赋给 `VOUT_SENSE`；`SIG`（10 mil）为默认信号档。

真正落盘时，4 个大电流入口/分流网采用**顶/底双层 SOLID 铺铜**（POUR1–POUR9 共 9 块，局部矩形、圆角 1 mm 或 0.5 mm，`keepIsland:false`）：

| 网络 | 顶/底铺铜（源 POUR 名） | 尺寸（约 mm，宽×高） |
|---|---|---|
| `PWR_IN`（J1.2→Q1/R1/R3/U2.8） | POUR8 Top + POUR9 Bottom | 5.24×7.01 / 5.24×8.81 |
| `A_HI`（R1.2→JP2/J2） | POUR5 Top + POUR4 Bottom | 5.24×7.01 / 5.24×8.51 |
| `B_HI`（R2.2→JP4/J5） | POUR7 Top + POUR3 Bottom | 5.04×5.71 / 5.04×8.21 |
| `VOUT_IN`（J4.2→R2/R4/U3.8） | POUR6 Top + POUR1/2 Bottom | 5.24×6.51 / 5.24×8.41、1.61×5.57 |

同时有 15 段 **1.0 mm** 的 Bottom 功率线（例如 `A_LO` 的 18.24 mm/5.04 mm 段、`B_LO` 的 28.29 mm 段、`PWR_IN` 的 1.0 mm 短竖段）；其余功率连接用 0.5/0.7 mm 线 + 铺铜，普通信号为 0.254 mm。大电流网伴随成组过孔：`PWR_IN` 7、`A_HI` 5、`VOUT_IN` 5、`B_HI` 3；全部过孔为常规通孔（外径 24.016 mil≈0.610 mm、孔径 12.008 mil≈0.305 mm，`viaType:NORMAL`）。

R1/R3 分别是 `PWR_IN→A_HI`（1 mΩ 2512）与 `PWR_IN→A_LO`（0.1 Ω）；R2/R4 是左路同样的一对。`JP2/JP4` 中心脚接 INA282 的 IN−，两侧接 HI/LO 两个分流节点，形成**低阻/高阻两档量程选择**。【网络连通为实测；档位用途由网络/器件阻值与型号推断】

**要点**：当前 skill 若只检查“线段宽度”，会看不到这里载流主要靠**铺铜有效宽度**。需要把铺铜、铜颈、跨层过孔组、网络类一起纳入功率路径检查；“PWR_30A”只是工程命名/意图，**本次没有做温升/载流/实测，不能宣称实际能过 30 A**。

### 2.4 精密模拟前端的做法

原理图与 PCB 网络对应关系：

- 两个 INA282（`U2/U3`）：IN+ 接 `PWR_IN`/`VOUT_IN`，IN− 接 `IIN_N`/`IOUT_N`（由 JP2/JP4 选分流器节点）；`REF_A/REF_B` 由 3V3A 经电阻分压建立，并各有本地电容 `C_ref/C_ref_B`；输出 `IIN_RAW/IOUT_RAW` 经 `R_o/R_o_B` + `C_o/C_o_B` 到 ADC。
- 两个 ADS1115（`U4/U5`）：`IIN_SENSE/VIN_SENSE/NTC_TAP` 与 `IOUT_SENSE/VOUT_SENSE` 分别进模拟输入；RC 滤波 `R_o` 等紧邻 ADC 放置，`IIN_SENSE` 只用约 3.5 mm 线、`IOUT_SENSE` 2.7 mm、`VIN_SENSE` 5.6 mm、`VOUT_SENSE` 8.7 mm（均为直线段统计，不含弧）。
- 模拟电源：`FB1` 串在 `3V3→3V3A`，`3V3A` 供 U2/U3/U4/U5 与 REF 分压/上拉，网络有 19 个焊盘、13 个过孔、0.5 mm 为主的内层线；Top 上 `C_a1/C_a2/C_a_in/C_ref` 与 `_B` 对应件贴近模拟 IC。数码 3V3 与模拟 3V3A 是两个网络，仅在 FB1 处汇合。另有 `F4` 把 3V3 引成 `3V3B` 去 J10/J13 外部接口。
- **低电平测量网优先留在 Top**：`IIN_RAW/IIN_SENSE/IOUT_RAW/IOUT_SENSE/VIN_DIV/VIN_SENSE/VOUT_DIV/VOUT_SENSE/NTC_RAW/REF_A/REF_B` 共 11 个网**全部只在 Top、0 个过孔**；`IIN_N/IOUT_N` 因要从 Bottom 的分流器/跳线跨到 Top 的 INA282，各有 1 个过孔（`NTC_TAP` 2 个）。`3V3A` 的配电主要在内层，但敏感信号本身不跟着换层。
- **开尔文式取样的几何证据**：`IIN_N` 是只接 `JP2.2`(Bottom 91.201,68.2) 与 `U2.1`(Top 79.299,72.106) 的高阻独立网，走 0.3 mm/0.254 mm 细线并经 single via 到 INA IN−；而主电流 `PWR_IN` 从 U2.8 焊盘位置的过孔到 R3.1 是 Bottom 1.0 mm 粗线并有铺铜。说明设计有意识把**采样线与功率铜分开**。`U2.8` 仍是 `PWR_IN` 网络且其焊盘处有 via 接功率通路；是否每一端都严格落在分流电阻焊盘内侧的 Kelvin 点，静态几何不能完全证明，归 **OPEN/人工核对**。

**要点**：当前 skill 把“高精度模拟、开尔文、开关电源热回路”明确写在 N/A 清单里，这是对本目标最直接的缺口：这块板的主要价值恰好在这些内容。

### 2.5 圆角随线宽放大（约 3W），不是固定小半径

对 621 段 ARC 按 `r = chord / (2 sin(|θ|/2))` 统计（单位 mm）：

| 线宽 | 弧数 | 常见半径（众数） | 中位半径 | 观察 |
|---:|---:|---:|---:|---|
| 0.250 | 19 | 0.750（12 段） | 0.750 | 约 3W |
| 0.254 | 458 | 0.762（247 段） | 0.762 | 约 3W，绝大多数信号圆角 |
| 0.300 | 37 | 0.900（7 段） | 0.900 | 约 3W |
| 0.400 | 9 | 0.770（4 段） | 0.900 | 混有紧空间例外 |
| 0.500 | 83 | 1.500（47 段） | 1.500 | 约 3W |
| 0.700 | 4 | 2.100（3 段） | 2.100 | 约 3W |
| 1.000 | 11 | 3.000（2 段） | 2.540 | 约 2.5–3W |

角度分布显示 45° 弧 548 段、90° 弧 46 段、其他 27 段；也就是说它主要用**圆滑的 45° 斜切过渡**（常见为两个 45° 弧 + 中间短斜线构成拐弯），不是只用单个 90° 弧。表格中位数附近大量重复值支持“**半径≈3×线宽**”的工程约定（0.254→0.762、0.5→1.5、0.7→2.1），并有少数 <0.5 mm 的紧凑例外。

另有两种与当前审计冲突的客观事实：

1. 当前 `pcb-route-geometry-audit.py` 把全部 ARC 统一限制在 **0.15–0.5 mm**；目标有 0.254 mm 信号线 458 段弧、半径中位 0.762 mm，按现规则会被大量报 `ROUTE_ARC_RADIUS_OUT_OF_RANGE`。目标不是“高速必须 ≥3W 的将来愿望”，而是**普通信号和功率已经按宽度统一放大半径**。
2. 目标有 **408 条 45°/135° 方向直线**，其中 **12 条长度 >3.5 mm**，最长 `LCD_CLK` 13.32 mm（Top），`I2C_SCL/SDA` Inner2 8.87/8.72/8.14/5.53 mm，`VOUT_SENSE` 7.05 mm，`A_HI` 5.14 mm 等。现审计的 `ROUTE_LONG_NON_ORTHOGONAL` 对所有网络一律 >3.5 mm 报错，会把这些全判违规。

**要点**：目标表达的是**按网络类别/线宽分层的走线风格**：低速/中速信号允许较长 45°+圆角；功率线弯得更大更圆；USB 才使用更严格的差分短路径/等长。当前 skill 把为 ESP32-C3 USB 制定的紧半径、禁长斜线推广到“所有网络/所有层”，存在**规则过拟合与不可移植**。建议将弯曲策略改成可配置的“宽度/风险分级”，而不是放松所有线或强迫所有板照抄 r=0.30。

### 2.6 差分、长总线和测试点

- 目标实际在 EDA 建立了差分对 `DP1`（API 回读 `positiveNet=USB_D-, negativeNet=USB_D+`，极性命名由工程自身设置），对应 J9 USB-C→U8 CH340K 的 USB D+/D−。API `getNetLength`：`USB_D+ 15.3178 mm`、`USB_D- 15.3002 mm`，差 **0.0175 mm**，在常见 0.254 mm 容差内。实际 D− 全在 Top、0 via；D+ 用 Top+Bottom、2 via，说明**长度匹配不等于每根线换层次数对称**；没有阻抗/回流/眼图数据，不能据此称 SI 合格。
- 长数字总线主要走 Bottom/Inner2：`I2C_SCL/SDA` 各约 157 mm、7/6 via，连接 U1 与 U4/U5 及 J12/J13；SD/显示/编码器等也大量 Bottom 长线。说明目标优先把 Top 留给器件、模拟和局部连接，低速总线走内/底层；但长 I2C 与长斜线对高速/强干扰环境未必是最优，需按风险类分别判。
- 有实际测试点：`TP1` 在 Top 靠板边，网络 `VIN_RAW`；`TP2–TP6` 在 Bottom 下边一排，分别为 `3V3`、`CEN`、`GND`、`SWD_CLK`、`SWD_IO`（对应源网络）。网络/坐标实测；可达性只按位置判断，未做夹具/探针实测。

### 2.7 过孔与 GND 缝合

- 335 个过孔全部 `viaType:"NORMAL"`；`GND` 过孔 **177 个（52.8%）**，其次 `3V3` 15、`3V3A` 13、`CEN 7`、`SD_3V3 7`、`I2C_SCL 7`、`I2C_SDA 6` 等。GND 过孔与 3 层 GND 铜、去耦地端/器件地焊盘密集相连，是回流/散热网络的一部分。
- **值得警惕的现象**：以实际回读焊盘几何近似，**94/335 个过孔中心落在 SMD 焊盘框内**（且都与所落焊盘同网；其中 GND 43、电源网 24，其余 27 个落在一般信号网络焊盘内，如 U8.1 USB_D+、U1.24/25/27、U1.30/31/32、U10.5/6、U2.1 IIN_N 等）。代表例：U2.8 `PWR_IN` 焊盘 (84.501,72.106) 与 via(84.500,72.100) 几乎同点；U2.1、U3.8、U6.2、U8.1/7 等也有。**这是用近似矩形焊盘外框的几何统计，不是 EDA DRC 违规报告；是否采用树脂塞孔/盖油/电镀填平工艺未知。** 普通未填充 via-in-pad 在 SMT 回流时有漏锡/虚焊风险；目标 DRC 通过不代表该工艺已被板厂确认。

---

## 3. 当前 skill 的 PCB 部分现状

| 位置 | 已有内容 | 局限 |
|---|---|---|
| `SKILL.md` | 仅描述“簇级原理图流水线”；先读列表全是原理图文档 | **没有 PCB 模式入口/何时使用**；调用者可能不知道 PCB 文档存在 |
| `README.md` | 截至 L-075：活动 UNO “只有原理图，无 PCB”、未完成“PCB/BOM/制造文件…” | 仓库工作树实际已有 ESP32-C3 PCB 布线到 L-142；入口状态已过时 |
| `docs/pcb-design-process.md` | R0–R6/G0–G7 流程、双版本、Brief、DFM/丝印/测试点原则 | 主要仍是流程/模板；“关键网络、铺铜、板厂 DFM”等是叙述性要求，没有对应到可运行检查 |
| `docs/pcb-design-plan.md` | ESP32-C3 的天线/RF、USB、LDO 热、层叠/参考地/去耦原则、关键网络表 | 已多次标注历史；很多门禁状态仍写“G4b 未开始”；内容针对 ESP32-C3 数字板，N/A 清单排除了高精度模拟/开尔文/SMPS |
| `rules/pcb-placement-rules.yaml` / `pcb-preflight.js` | P-01..P-09 的板内/天线禁布、排针边距、邻近、丝印/钻孔、对齐、密度、waiver 等；Node 单测 | **仅摆放**：消费 `components/pads/texts`，没有走线、铺铜、过孔、层类型、网络类等输入 |
| `rules/pcb-routing-rules.yaml` | 优先级；DP、圆弧/45°、短直连例外、via 限制、焊盘对齐、ESD/层角色/布局-布线边界等文字规则；R-01..R-08 历史缺陷 | 混合了“通用规则/本项目决策/某轮状态/历史日志”；`status` 仍写 `major_usb_pairs_routed_L-121_waiting_user_confirmation`，与当前 L-142 进度不一致；多为文字，缺机判 |
| `scripts/audit/pcb-route-geometry-audit.py` | 读 lines/arcs/vias + 可选 layer plan；查直线硬角、>3.5 mm 斜线、固定半径[0.15,0.5]、相切、层许可/过孔上限、内层单网 | **不读 POUR/POURED/LAYER_FILL/焊盘/网络类/线宽约束**；没有回流、电源完整性、模拟、DFA/DFT、via-in-pad；规则参数硬编码 |
| `design/esp32c3-pcb-final/` 当前记录 | 到 L-142：152 直线/69 弧/31 孔、几何审计 ok；但仅 52 条未布线 ConnectionError，无铺铜/GND 平面/板级丝印，DRC 还不是 0 | **自身还处于布线中段**；没有用真实落盘验证过 GND 平面/电源铺铜、热过孔、缝合阵列、最终整板验收 |

**小结**：skill 已经在“摆放规范 + USB 圆角/等长/层计划”方面走在前面，但当前的 PCB 能力仍是**以 ESP32-C3 为样本的局部数字板布线试作**，不是面向含大电流、精密模拟、开关电源、多轨电源、显示/SD、双面混装的完整板级方法。

---

## 4. 建议补入 skill 的缺口（按优先级）

| 优先级 | 缺口 | 目标工程给出的证据 | 当前 skill 现状 | 建议补法 |
|---|---|---|---|---|
| P0 | **GND 平面/铺铜/重铺/回流验收缺失** | Inner1 整层 GND（LAYER_FILL）；12 个非空 POURED/16 个 POUR；177 GND vias；DRC0 | 仅 lines/arcs/vias 审计；ESP32-C3 自身 0 铺铜；文档只说“用地平面/铺铜” | 建 `pcb-power-ground` 规则/脚本：读取 `pcb_PrimitivePour`/`Poured`/`Layer`/`LayerFill`；检查层型 PLANE 与 GND 分配、POUR 实填非空、孤岛/死铜、反焊盘/槽、去耦地端到地孔/平面路径；保存→关闭→重开→重铺→DRC→铜区域回读；把 POURED 非空率和 GND 平面存在性列为 G4b/G5 硬门 |
| P0 | **电流驱动的网络类与大电流物理实现** | `PWR_30A/PWR_5A/SENSE/SIG`；大电流网双层局部铺铜 5–6 mm 宽；15 段 1.0 mm 线；成组 3–7 孔；2 oz 安全间距 | 只有零散线宽建议（USB .2、部分电源 .3/.4/.5）；没有 netclass schema、铺铜、载流校核；几何审计不查宽度 | `pcb-routing-spec` 增加 `netClasses[]`：角色/电流假设/允许宽度/铺铜允许与最小铜颈/跨层孔径与数量/间距等级/温升依据；审计“线宽+弧+铺铜有效颈宽+过孔组”，不以单段 track 宽度代载流；对开关电源加 SW 节点/热回路/反馈取样专属规则；输出载流/温升为 **EST/OPEN**，实测前不宣称电流达标 |
| P0 | **精密模拟/混合信号与开尔文取样完全空白** | INA282+ADS1115+REF_RC+FB1 3V3A；11 个低电平测量网 Top-only/0 via；IIN_N 独立细线进 IN−，主电流走粗线/铺铜 | `pcb-design-plan.md` 明写“高精度模拟/开尔文/SMPS = N/A”；无模拟/取样 rules/checks | 增加 `mixedSignal` 规则：模拟小信号网白名单/黑名单（允许层、最大过孔数、长度预算、与数字/开关节点间距）；分流电阻 IN± 独立 sense 路径、接点必须在焊盘 Kelvin 点；REF/ADC 去耦和 RC 贴合 pin、滤波前后网络与器件清单；模拟电源过滤/分区；对“严格 Kelvin/实测噪声/精度”分别标 PASS/EST/OPEN，不靠 DRC0 代替 |
| P0 | **规则参数硬编码、过拟合 USB 板** | 621 弧半径随线宽约 3W（0.254→0.762、0.5→1.5、1.0→~2.54–3 mm）；45°圆弧对+斜线为主；12 条 >3.5 mm 斜线仍 DRC0 | `rmin=.15,rmax=.5,short_direct_max=3.5` 固定，对所有网络同标准；实际 ESP32-C3 板为 0.20 mm USB 调优到 .15–.32 后推广 | 改为 `bendPolicy`/`routeStyle` 按 netclass/线宽/风险：`preferredRadius≈3×width`、给出绝对制造下限及紧凑例外；支持 45°弧对+斜段的圆角；对高速差分/时钟保持严格相切/短路径，对普通低速允许长 45°/圆角；用本次目标板的半径表做回归 fixture；不要把所有板的线都强行改成同一种 |
| P0 | **PCB 布线验收闸门不完整** | 目标原生 DRC passed + 空 violations + 完整铜/平面/丝印；skill 自身还在 52 条未布 | 只有几何审计(部分风格) + 独立 DRC 调用；无统一 `pcb-round-accept`，没有把网表/连通/层利用率/铜皮/回读/重开/丝印/DFM 合成一个 verdict | 复制原理图 `round-accept` 思路建立 PCB gate：副本哈希→备份→写→重开回读；输出 netname/pin connectivity、DRC 分类计数（必需允许未布白名单）、layer utilization+reference continuity、copper pour/stitch、geometry、preflight、render/manual；`ok:true` 只作运输层，PASS 需所有硬项；G4b 未铺铜/GND 未实现前不得写“完成” |
| P1 | **过孔规则自相矛盾/缺机检** | 94/335 via 中心落在 SMD 焊盘框且同网；包括 U2/U3/U6/U8/U1/U10 的 GND/电源/部分信号 | `rules/pcb-routing-rules.yaml via_in_pad: prohibited` 但是文字；几何审计没有检查；当前 ESP32-C3 也未验证 via-in-pad 负例 | 二选一并落地：默认禁止普通 via-in-pad 并要求可机检；或支持 `viaInPadPolicy`：只允许声明网络/封装（如 QFN 散热盘阵列）+ 板厂能力与工艺证据（树脂塞孔/电镀填平/盖油）；把 U2.8 这类“单个信号/功率焊盘内过孔”列为 WARN/需确认；用本目标板做对照说明 DRC0 不能发现 SMT 漏锡风险 |
| P1 | **双面板/器件面策略被具体项目锁死** | 135 Top/27 Bottom；Bottom 集中全部电源接口、分流器、保险丝、跳线、部分人机/测试点 | `placement_side_policy.default=single_sided_top_only` 写在 routing rules 中；源于 ESP32-C3 用户决定，不像通用规则 | 拆成项目级 `assemblySidePolicy`；PCB 开始前显式记录 Top-only 或双面及理由（大电流/热/交互/FPC）；双面时检查 Bottom 器件与插件装配、二次回流、通孔/板边可达、Bottom 丝印镜像；不以 Top-only 为默认扣分 |
| P1 | **测试点/可测试性没有落地规则** | TP1=VIN_RAW Top；TP2–TP6=3V3/CEN/GND/SWD_CLK/SWD_IO Bottom 靠边 | 文档有“关键网络预留测试点”原则，无 schema/断言/脚本 | 增加 `testPoints` 清单：每关键电源轨/地/reset/SWD/主要通信至少一个可触点；记录所在层、坐标、网络、探针可达净空、是否在排针/高器件遮挡；生成 DFT 覆盖表，G5 逐项签核 |
| P1 | **内层“只用单网”检查过粗** | Inner2 17 网、跨区 I2C/UART/3V3 等；L2 专用地；Top 有快速时钟线和模拟线 | `ROUTE_INNER_LAYER_SINGLE_NET` 只判 inner 是否 1 个网，不查参考面连续/返回路径/跨分割/关键线换层回流孔 | 扩展为 `referencePath` 检查：逐条关键网（差分/时钟/模拟/≥边沿速率阈值）追踪所在层相邻参考层，报告穿越平面槽/开孔/反焊盘集中区、换层处地回流孔≤阈值、关键线下方铜覆盖率；Inner layer 用作信号/电源时要求给出参考层与回流证据，而非仅“>=2 网” |
| P2 | **文档/状态漂移** | 目标只有一个格式说明，其余靠实际数据核对；当前 skill 的 README/plan/routing yaml 状态远慢于 log | `SKILL.md` 无 PCB；README 说无 PCB；routing yaml status 停在 L-121；plan G4b 未开始；log 到 L-142；工作树大量未提交 PCB 改动 | 把“稳定规则”和“项目状态/历史证据”分文件；由脚本从最新验收 JSON 生成状态片段；在 `SKILL.md` 明确两模式（原理图/PCB）及先读清单、硬门；更新前跑文档/状态一致性测试，避免 agent 按过期状态重复旧坑 |
| P2 | **叠层/DFM 签核不是自动通过项** | 目标 API 回读总厚 6.966 mil、单层铜/介质为 0.472/0.984 mil 量级，明显可疑；DRC 规则名“自定义配置”非板厂 profile | 已有 E45/B-23 叠层 OPEN 与板厂规则未签核历史，但仍无表单/校验脚本；经常只强调“4层已启用” | 固定 `stackupGate`：读取并核对总厚/铜厚/介质/εr/层型/板材与目标板厂工艺；异常量级即 ERROR；物理叠层未签核时不允许把 DRC0 写成可制造；Gerber/钻孔/DFM/阻焊桥等仍在 G5 |

### 4.1 建议的最小数据模型（只给草案）

```yaml
routing_policy_version: 1
net_classes:
  power_high_current:
    nets: [PWR_IN, A_HI, A_LO, A_LO_OUT, B_HI, B_LO, B_LO_OUT, VOUT_IN]
    current_assumption_a: null          # 必须由需求/估算填，不能凭类名
    widths_mm: { default: 5.4, min_neck: TBD }
    copper: { pour_required: true, layer_pairs: [[1,2]], via_array_min: TBD }
    dfm_safe_class: copperThickness2oz
  power_5v_3v3:
    nets: [3V3, 3V3A, U9_OUT, VIN_RAW]
    widths_mm: { default: 0.5 }
  analog_sense:
    nets: [IIN_RAW, IIN_SENSE, IOUT_RAW, IOUT_SENSE, VIN_SENSE, VOUT_SENSE, REF_A, REF_B]
    preferred_layers: [1]
    max_vias: 0
    reference_layer: 15
    length_budget_mm: TBD
  low_speed_bus:
    allow_long_45_degree: true
  usb_fs_diff:
    pairs: [{name: DP1, positive: USB_D+, negative: USB_D-}]
    length_tolerance_mm: 0.254
bend_policy:
  preferred_radius_over_width: 3.0
  allowed_styles: [tangent_arc, arc_pair_45_plus_straight, equal_leg_45_chamfer]
  tight_exception: { max_usage: explicit_waiver_only }
via_policy:
  default: no_unfilled_via_in_pad
  assembly_side_plan: required
test_points:
  required_nets: [VIN_RAW, 3V3, GND, CEN, SWD_CLK, SWD_IO]
signoff:
  native_drc_must_be_executed: true
  physical_stackup_must_be_verified: true
```

> 目标工程的数值只作**样例/回归 fixture**；实际阈值需按板厂能力、铜厚、温升、电流假设、信号类别得出。不要把 `PWR_30A` 的名字反过来当 threshold。

---

## 5. 目标工程不能直接当“签核样板”的地方

1. **叠层回读量级异常**：`getStackup().totalThickness = 6.966`、`unit=mil`（约 0.177 mm），单层铜/FR4 为 0.472/0.984（同一 API 单位）；原始 `LAYER_PHYS` 同时给出 4 层铜、3 层介质。无论根因是数据导入/单位问题还是异常叠层，都不能把它当实际可制造的 4 层板叠层；打样前必须在 EDA GUI/目标板厂重新配置并回读。
2. **DRC0 ≠ DFM/信号完整性**：规则名 `自定义配置`，未见 JLC 官方能力 profile；没有 Gerber/钻孔/阻焊桥/钢网检查、阻抗报告、热像/压降测量。本文仅验证到原生 DRC 通过。
3. **94 个 via-in-pad 需要工艺确认**：没有发现 `viaType` 为盲埋/树脂塞孔/填铜的标记；全部 NORMAL 通孔。若目标确实用了普通喷锡/沉金且不塞孔，SMT 可能有漏锡/焊点空洞；如板厂有填平/塞孔工艺，应把它显式记入规则和工艺证据。**不应因 DRC0 就删掉 skill 的 via-in-pad 禁令；也不应因旧禁令就拒绝研究这块板，正确做法是升级为工艺受控策略。**
4. **长 45° 斜线和长 I2C**：目标通过这些线且 DRC0，但低速/数字控制信号能过 DRC 不等于对所有速率/EMI 环境都合适；例如 13.32 mm 的 `LCD_CLK` 斜线、157 mm 的 I2C 应作为“需按速率/拓扑定量”的案例，而非通用高速规则。
5. **单端 USB 换层不对称**：`USB_D+` 有 2 个过孔、`USB_D-` 没有，仅长度匹配到 0.0175 mm。若用于全速短链路可能可用；若升级高速/受控阻抗，应按当前 skill 的差分/参考层/回流孔规则重新评估。目标是“长度匹配用例”，不是“差分 SI 通过证明”。
6. **大电流能力未测**：PWR_30A 只是 `RULE_SELECTOR` 中的网络类标签；没有温升实测、铜厚有效值、压降或 30 A 负载证据。skill 应把“网类意图”与“可验证的载流结论”分开，避免抄成“这块板能走 30A”。

---

## 6. 复现与产物

- `analyze_target.py` → `evidence.json`：读取原 `.epcb2`，输出层/网络/线宽/弧半径/铺铜/过孔统计；原件只读。
- `probe_target.js` / `probe-output.json`：在**同哈希副本**上通过 lceda-pro 4.1.128 只读 API 回读计数、叠层、差分对、网络长度与原生 DRC；没有调用 save/modify/create API。
- `probe_pads.js` / `pads-output.json`：副本上回读实际焊盘坐标/网络/外形（仅用于统计与自绘概览）。
- `render_board.py` / `renders/`：由源数据绘制的只读概览（层/铺铜/焊盘/过孔），**不是 EDA 官方截图，不作为制造或验收图**。
- 副本工作目录 `workcopy/` 是临时副本，结束前关闭会话并删除；原工程哈希保持不变。

### 6.1 主要证据索引

| 结论 | 证据 |
|---|---|
| 文档只有格式说明 | `eprj3-intro.md`；工程目录清单 10 个文件 |
| 原生 DRC passed | `probe-output.json` 的 `value.pcb.drcResult` / `value.drc=[]`；原始工程与副本 SHA-256 一致 |
| 4 层、Inner1 GND 平面 | 源 `LAYER_PHYS`/`LAYER`/`LAYER_FILL,15`；API `getStackup`；`evidence.json.copper` |
| 线宽/弧半径/长斜线 | `evidence.json.copper.line_by_layer`、`arc_radius_by_track_width_mm`、`long_diagonals_gt_3_5mm` |
| 电源网络类、双层铺铜 | 源 `RULE_SELECTOR`/`RULE “TRACK PWR_*”`、`POUR1..16`；`evidence.json.pours` |
| 模拟 Top-only、Kelvin 式 IIN_N | `evidence.json.nets`、`analog_top_only_no_via`；源 `LINE` 明细、`pads-output.json` 焊盘坐标 |
| 双面分工 | `evidence.json.components`；源 `COMPONENT.layerId` |
| via-in-pad 几何 | `evidence.json.via.centers_in_approx_smd_pad_boxes`；`pads-output.json` 与源 `VIA` |

---

## 7. 后续 skill 落地（2026-12-23 更新）

依据本报告，已在 skill 中新增/更新：

- 通用规范 `docs/pcb-routing-policy.md`：项目 policy、宽度相关弯曲、功率铺铜/参考面/缝合、过孔（含盘中孔工艺分级）、单双面、测试点、DRC/叠层门与证据边界；`docs/pcb-domain-guidance.md` 给大电流、精密模拟/开尔文、SMPS、RF/高速、ESD/EMC、双面/热/DFT 简报。
- `rules/pcb-routing-policy.yaml` + `schemas/pcb-routing-policy.schema.json` + `examples/pcb-routing/policy-example.yaml`：稳定模板、schema、worked example；旧 `rules/pcb-routing-rules.yaml` 标注为 ESP32-C3 项目历史/战术规则。
- `scripts/audit/pcb-routing-policy-audit.py` 与 `tests/test_pcb_routing_policy.py`（本轮当时 17 例；后续梁山派复盘补到 20 例）：参数化离线机检，不把旧固定 [0.15,0.5] mm / 3.5 mm 当通用规则；旧几何审计保留默认兼容并新增阈值覆盖参数。
- 本目录 `export_policy_geometry.py` → `target-geometry.json`（真实工程转 mm 几何）；示例 policy 审计得到 `policy-audit-example.json`：**原生 DRC passed，但示例严格策略 FAIL 99 项**（94 via-in-pad、1 叠层异常、1 LCD_CLK 斜线、3 个异常弧项），证明 DRC0 与策略审计需并列；示例策略故意采用项目示例阈值，不是通用默认。

运行方式和最新边界见 `docs/pcb-routing-policy.md` 与 `scripts/README.md` 的“PCB 路由通用策略与审计”节。
