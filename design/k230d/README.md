# 立创·庐山派 Lite-K230D-CanMV 开发板 · 原理图设计规范参考报告

> 读取对象：`立创·庐山派Lite-K230D-CanMV开发板_copy`（只读，未做任何写操作）
> 会话：`70fd9791-e76d-48e5-956e-b67f781cb662`（origin user）｜工程 uuid `c037499e554647fba12a601efb40204b`｜原理图 `主板原理图` `020839ab07e5d05e`｜16 页
> 身份：**身份 1 · 探索者**（摸清参考工程里「值得抄的规范」，不是改图）
> 数据来源：`renderRegion` 16 页渲染图（`shots/p01..p16.png`，1800×1269）+ `dump-all.json`（逐页图元）+ `netlist.json`（`SCH_Netlist.getNetlist('JLCEDA')`）+ `analysis.json` / `stats.json`（脚本汇总）
> 复现：`scripts/audit/k230d-probe1.js` → `k230d-dump.js` → `k230d_render.py --all --width 1800` → `k230d-netlist.js` → `k230d_analyze.py` → `k230d_stats.py`（见 §7）

---

## 1. 一页速览：这个工程到底有多少东西

| 指标 | 数值 | 来源 |
|---|---|---|
| 原理图 / 图页 | 1 张 / **16 页**，全部 `showTitleBlock=true` | `proj-info.json` |
| 网表器件（有 Designator） | **377**（+1 个 sheet 图框符号 = 378） | `netlist.json` → `stats.json` |
| 网表引脚总数 | **1303**，其中 **53** 个无网络（`nc=true`，即图上绿色 X） | 同上 |
| 命名网络 | **209** = 141 个描述性名 + 68 个 `$xxNxxxx` 自动名 | 同上 |
| 电源网 / 地网 | 17 个电源网；**4 个地网**（GND 372、CODEC_GND 13、HT6872_AGND 12、AGND 6 脚） | 同上 |
| 图元（全工程） | 器件 381（含 28 个 TP）· netflag 280 · netport 5 · 短接标识 20 · 导线 649 · 网络标签 357 · 文本 132 · 矩形 33 · polygon 67（全在 P01）· **总线 0** | `stats.json` |
| 不贴（BOM=False 但 PCB=True） | **22** 个；其中 12 个图上直接写 `NC` | `dump-all.json` + `netlist.json` |
| 有立创编号（Supplier Part） | 335 / 378；缺的 43 个 = 28 TP + 4 安装孔 M1~M4 + H1 调试排针 + U29 二维码位 + U1、U23 + R41/R42/R69（NC 电阻）+ C119/C120/C122/C123（NC 电容） | `stats.json` |
| 注释文本 | 132 条，字号 10 / 14 / 15 / 16 / 18 / 19 / 20 / 25 / 30 / 50 分档；紫/红/绿/灰有语义 | `analysis.json` |

---

## 2. 16 页地图（页名即功能域，一页一个主题）

| 页 | 页名 | 内容 | 最值得看的规范点 |
|---|---|---|---|
| P01 | Power Architecture Block | **整页手绘电源架构框图**（16 个橙块 + 67 条 polygon 箭头，无导线、无网络） | 首页先给全局供电拓扑；红椭圆=输入/中间母线；块内写芯片型号与电流 `MAX@5V2A`；大字写上电时序；红字「需加电容延迟上电」 |
| P02 | Power SUPPLY USB AND PIN | USB 5V 输入与排针 5V 输入/输出切换、保护 | 大字说明「USB5V_IN+ 输入」「排针5V输入，当USB不供电时打开」「排针5V输出，只要PRE_VDD_5V有电就输出」；`Iset:2A/1A/600mA` 标在设定电阻旁；`PIN5V_OUT_IN+` 用五边形 netport 表双向；预留件灰显+「仅做预留备用」 |
| P03 | Power SUPPLY 8-24V | 8–24V 宽压 → 5V（TPS54302DDCR） | 紫色粗体标题「VCC 8-24V宽电压转5V」；**左→右**：netport `8V-24V_IN+`(x=225) → 保险丝 → TVS → 电容 → U8 → L1 → 输出 flag `PRE_VDD_5V`(x=1015)；**上→下**：电源符号在顶、GND 符号朝下在底；反馈网络（R16/C11/R17/R18）在 U8 右侧折回 FB；注释「该接口最高50V@1A 需要注意」「兼容泰山派接口」「过压过流防反接保护」；绿字维护提醒「不要更新库，已修改原理图器件」 |
| P04 | Power-0V8-1V1-1V8-3V3 | 4 路 TLV62569DBVR 降压 + PMU 供电控制 | **四行完全同构的模板化布局**（VDD_5V 在左 → 输出在右，每行输出端一个 TP）；顶部 4 条反馈计算公式；蓝色矩形框圈出「PMU供电及控制主电源」子电路（U13/U14/U15）；红字「DIR=高电平 方向：A->B 1.8V电平升为5.0V」；注释解释「这里EN脚不用放电容，其他地方加电容是为了延迟供电，满足上电时序」 |
| P05 | K230D BOOT | 32.768kHz/32MHz 晶振、复位/BOOT 上拉、U1 的 SYSTEM/MMCO/USB/PMU/CODEC/ADC 电源与模拟脚 | 红字 BOOT0/BOOT1 启动表 + K230D PMU 功能长说明；引脚按功能域分格，格内红字标 `VDDIO:1.8V`；`AGND`/`CODEC_GND` 独立地符号；未用脚 A1/A16/T1/T16 打 NC 叉；注释「要靠近音频那里的 D4 E4」 |
| P06 | K230D GPIO | U1 的 GPIO BANK 符号 + 6 个去耦电容 | 按 BANK 分格、每格标 `VDDIO:1.8V / 3.3V`；左右两侧网络标签即"引脚去向表"；6×100nF 一字排开；本页无文字（信息全在符号与网络名里） |
| P07 | K230D GPIO PINOUT | 40P 排针 + ADC FPC + 复用功能批注 + 串口2/IIC2 引出 | 大字「GPIO-40」「串口2/IIC2引出」；**复用功能直接标在排针脚旁**（「摄像头0也要用」「可控制风扇转速」「可控制功放是否使能」「暂定-默认不贴0欧电阻」）；红字大字「几乎一半的引脚都有他原本的职责，使用前要评估一下」+ 长段 IIC/UART 冲突说明；红/绿/青 5×5 小方块做图例；嵌入 pinout 参考图 |
| P08 | K230D POWER | U1 的电源/地符号（60+ VSS 脚）+ 按电源轨成排的去耦电容 | 去耦电容**按轨成排**：VDD_0V8 行 C65/C66 4.7uF + C67~C78 100nF；VDD_1V1 行 C87/C88 + C89~C96；VDD_3V3/VDD_1V8 行 C101~C107；磁珠 B1/B2 隔 AVDD_0V8_PLL / VAA_DDR；右上 **4 个短接标识**把 VDD0V8_CORE/KPU/CPU/DDRCORE 与 VDD_0V8 短接成同一网（网表名 `VDD0V8_CORE`，57 脚） |
| P09 | INT_LPDDR4 | 仅 DDR_VREF 分压 | 极小页也单独立页；`VDD_1V1`(顶) → R47 240Ω → `DDR_VREF` → R48 240Ω → `GND`(底)，节点并 C108 100nF；上高下低 |
| P10 | CSI INTERFACE | DSI/CSI 差分 + 3 个摄像头 FPC + I2C 测试点 | 差分对 `_P/_N` 命名；未用/改作它用的电阻注「NC（原来是MCLK）」「NC（原来是GPIO9）」「NC（原来是GPIO30）」；**12 个短接标识**把 `I2C4_SCL→CAM2_SCL` 等改名后引到 TP19~TP26；大字「默认摄像头接口」 |
| P11 | DSI INTERFACE AND TP | 背光升压 MT9201 + DSI FPC + 触摸 FPC + 5 只 TVS | 公式注「I(led)=0.2V/R(cs) / 20mA====10Ω（小屏幕） / 111mA===1.8Ω（大屏幕）」；TP27=DSI_VCC_LED+、TP28=LCD_EN；FPC 空脚打 X |
| P12 | WIFI | WIFI 模块 + 天线匹配 + 26MHz | 大字「50欧阻抗匹配」；**RF 路径 4 段粗线（lw=5）**；大量灰显 NC 匹配件（`NC`/`NC/0Ω`/`NC/12pF`/`NC/26M`/`NC/4.7uH`）；**25 个引脚打 NC 叉**（全工程最多）；10kΩ 上拉/下拉一排 |
| P13 | DBG AUDIO KEY LED | RGB、复位/BOOT0/用户按钮、调试串口、功放 HT6872、麦克风 | 一页 5 个功能块，各配大字标题；「系统调试占用」「IO电平只支持3.3V，不得接入5V」；**PCB 约束写在图上**：「这俩磁珠LAYOUT时务必靠近芯片放置 防止高频能量在PCB板内反射」「LAYOUT时尽量靠近接口」；「1.8V IO」「1.8V的电平」；功放/麦克风用局部地 `HT6872_AGND`、`CODEC_GND`；R94/R95 0Ω 做 MIC_BIAS 来源二选一 |
| P14 | TF CARD OR SDNAND | TF 卡座 + 贴片 SD NAND 二选一 | 两个互斥方案同页并列 + **50 号大字「不可同时使用 只能选其一」**；U20 灰显；蓝色「选贴」框圈住 D12~D16 保护管；注释「预留给可能会发生剧烈震动或要求高可靠性的场景」；5 个 10kΩ 上拉一排 |
| P15 | FAN AND BEEP | 风扇 + 蜂鸣器两路低边 MOSFET 驱动 | 两路**同构**（GPIO→510Ω→Si2302→负载，10kΩ 默认上拉、续流二极管）；注释「有默认上拉，让风扇默认转动」「风扇电机也是感性负载，需要有续流二极管」；**待办直接写在图上**：「【统一一下吧，之前定做的是正端子】」；蜂鸣器参数「4kHz 2.5V~4.5V 80dB@5V,10cm」 |
| P16 | Screw Holes | 4 个安装孔、2 个单脚接地件、1 个嘉立创二维码、RK 调试排针 H1 | 机械件与调试接口也单独立页；H1 18 脚每脚标网络名（`UART3_RXDA`、`GPIO12_A`、`HT6872_OUT+`…） |

---

## 3. 逐条对照：规范清单 → 参考工程的做法 → 我们能怎么用

### 3.1 布局与流向

| 规范点 | 参考工程的实测证据 | 可借鉴点 |
|---|---|---|
| 信号从左到右 | P03：`8V-24V_IN+` netport 在 x=225，输出 flag `PRE_VDD_5V` 在 x=1015；P04 四路：输入在左、输出+TP 在右；P15：GPIO 标签在左 → 栅极电阻 → MOSFET → 负载/连接器在右 | 方向感来自**一致的输入左/输出右**，不是靠箭头 |
| 电压高上低下 | P03/P08/P09：电源符号在符号顶部或行首，GND 符号全部朝下放在底部；P09 分压 VDD_1V1 顶 → GND 底 | 电源/地符号的**朝向**本身传达电位高低（GND 符号 rot 180 会朝上，只在特殊位置用） |
| 反馈从右向左 | P03 反馈分压（R16/C11/R17/R18）位于 U8 右侧并折回 FB 脚；P04 每行 R20/R21/C17 在芯片右侧回到 FB | 把反馈网络放在"输出侧"再回送，前向路径不被横穿 |
| 同构电路模板化 | P04 四路 TLV62569 排列完全同构（每行高度一致、位号递增 U9→U12）；P15 两路驱动同构；P13 RGB 三通道同构 | 读者看第一路就懂其余几路；评审只需审一路 |
| 阵列对齐 | P08 去耦电容成排成列；P12 上拉电阻一排 6 个；P14 上拉一排 5 个；P10 I2C 上拉成对 | 同类元件成行/成列，视觉扫读成本最低 |
| 一页装多少 | 器件数 7~94 不等（P09 只有 7 个，P08 94 个）；靠"页名=功能域"控制主题，不硬压数量 | 页数 16 页对一块 SoC 板不算多；宁可拆页（P09 只放一个分压也独立成页） |

### 3.2 分组与模块化

- **一页一功能域**：16 页名 = 16 个主题（Power Architecture / Power SUPPLY ×3 / BOOT / GPIO ×2 / POWER / LPDDR4 / CSI / DSI+TP / WIFI / DBG AUDIO KEY LED / TF / FAN AND BEEP / Screw Holes）。页名本身就能当目录用。
- **大页内再分块**（不画层次图页）：P13 一页塞了 RGB、复位、BOOT0、用户按钮、调试口、功放、麦克风 7 个块，靠**大字标题 + 留白**分区；P02 靠两块各自的说明文字分区。
- **框用得克制**：33 个矩形里 16 个在 P01 框图、12 个在 P07 图例，真正「分区框」只有 P04 的 PMU 蓝框、P14 的「选贴」蓝框、P13 的 3 个框。→ 参考工程**不是到处画框**，而是标题+留白为主、框为辅。
- **复杂系统用「首页框图」**：P01 是**手绘**电源架构页（橙色色块 + polygon 箭头 + 文字），**不是层次页符号**；全工程 1 张 schematic、16 张平铺页、**无层次图页**；跨页连通全靠全局网络名。
- **去耦电容紧邻 IC 并成组**：P08 按电源轨成排（见 §2）；P06 6×100nF 一排贴在 U1 下方；P05 C52~C56 围在 U1 旁。
- **未用引脚**：53 个 pin `nc=true`（图上绿色 X）：P12 **25 个**、P05 **11 个**、P10 **9 个**、P02 3、P11 3、P07 1、P14 1。**NC 不是省略，是显式标注**。
- **互斥/可选方案同页并列 + 大字提示**：P14「TF卡座 vs 贴片TF卡」；P12 大量 `NC/…` 匹配件；P02 预留 R2/R3；P13 R94/R95 二选一。→ 把"选配"当设计信息画出来，而不是藏在 BOM 备注里。

### 3.3 标注与文档化

**（a）位号 + 值：直接写人类可读值，并把关键参数写进值里**

| 类型 | 参考工程写法（例子） |
|---|---|
| 电阻 | `R18 13.3kΩ 1% 0402`、`R16 49.9Ω 1% 0402`、`R63/R61 3.6Ω 1% 0603`、`R84 5.1kΩ 0402` |
| 电容 | `C14 100nF 0603 50V X7R`、`C2 10uF 0603 25V`、`C13 10uF 1206 50V X7R`、`C10 22uF 10V 0603 X5R` |
| 电感/磁珠 | `L1 10uH 3.2A 一体成型`、`L2 2.2uH 3A`、`L10/L11 120Ω@100MHz`、`L6 BLM15AX601SN1D` |
| 二极管 | `D3 24V截止 10.3A峰值脉冲`、`D6 DSK34`、`D19/D20 SOD-323` |
| 三极管/MOS | `Q5 Si2302 1.1V/20V/0.05Ω@2A`、`Q3 10kΩ…` |
| 晶振 | `Y1 32.768kHz`、`Y2 32MHz ±10ppm`、`Y3 NC/26M` |
| 测试点 | TP 的"值"就是网络名（TP1=USB0_N、TP3=PRE_VDD_5V、TP14=RSTN） |
| 蜂鸣器 | `BUZZER1 4kHz 2.5V~4.5V 80dB@5V,10cm` |

> 注意：参考工程**不用 `102`/`105` 数码编码**，也**不写"1K"这种省略 Ω 的写法**，而是 `510Ω`、`100nF`、`4.7uF`；精度/耐压/材质跟在值后面。

**（b）电源与地：电压写进网名，地分域**

- 17 个电源网全部带电压或来源：`VDD_3V3`(78 脚)、`VDD0V8_CORE`(57)、`VDD_5V`(28)、`PRE_VDD_5V`(28)、`VDD_1V1`(28)、`VDD_1V8`(23)、`ADC_1V8_POWER`(17)、`PIN5V_OUT_IN+`(14)、`USB5V_IN+`(11)、`8V-24V_IN+`(4)、`VDD_1V8_RTC`、`AVDD0P8_MIPI`、`AVDD1P8_MIPI`、`AVDD_0V8_PLL`、`VAA_DDR`、`DDR_VREF`、`DSI_VCC_LED+/-`。**没有任何一个笼统的 `VCC` 网络**。
- 4 个地网，符号不同、各有归属：`GND`(372 脚)、`CODEC_GND`(13 脚，音频编解码/MIC，经磁珠 **L6 BLM15AX601SN1D** 接 GND)、`AGND`(6 脚，ADC/模拟，经 **R40 0Ω** 接 GND)、`HT6872_AGND`(12 脚，功放/喇叭，经 **R93 0Ω** 接 GND)。
- 电源/地用 **netflag 符号**（280 个）而非文字标签：GND 144、VDD_3V3 35、PRE_VDD_5V 11、VDD_1V8 11、VDD_5V 10、VDD_1V8_RTC 7、HT6872_AGND 7、USB5V_IN+ 6、PIN5V_OUT_IN+ 6、VDD_0V8 6、VDD_1V1 5、AGND 5、CODEC_GND 4、ADC_1V8_POWER 3、VDD0V8_CORE/KPU/CPU/DDRCORE 各 2、VAA_DDR 2、DDR_VREF 2、AVDD_0V8_PLL 2、AVDD1P8_MIPI 2、AVDD0P8_MIPI 2、DSI_VCC_LED± 各 1。
- 5 个 **netport（五边形方向符号）**只用在"对外接口/双向母线"：`PIN5V_OUT_IN+` ×3（P02 ×2、P16 ×1）、`8V-24V_IN+` ×2（P03 ×2、P16 复用同名）。→ **netflag 表电源轨/地，netport 表跨页输入输出接口**。

**（c）图纸信息（标题栏）**

- 每页都带图框（16/16 `showTitleBlock=true`），自动字段齐全：`@Page Count=16`、`@Page No`、`@Page Name`、`@Project Name`、`@Board Name=立创·庐山派Lite-K230D-CanMV开发板`、`@Schematic Name=主板原理图`、`Version=V1.0`、`Drawed=LCKFB-YZH`、`@Create Date/@Update Date=2026-07-13`。
- `Reviewed` 与 `Part Number` 留空；**图上没有独立的"修订记录表"**，版本只靠 `Version=V1.0` 一处表达。

**（d）设计注释 132 条，按用途分 7 类**（这是参考工程最值得抄的部分）

| 类别 | 例子（原文） |
|---|---|
| ① 功能块标题（大字） | P13「系统调试占用」「RGB」；P07「GPIO-40」「串口2/IIC2引出」；P14「TF卡座」「不可同时使用 只能选其一」；P03「VCC 8-24V宽电压转5V」 |
| ② 设计意图/为什么 | P02「默认上拉为device模式」「让GPIO也能控制进入HOST模式」「这个单纯为了反向」「TYPE-C 做 OTG HOST的规范 此芯片没有cc控制器」；P15「有默认上拉，让风扇默认转动」「风扇电机也是感性负载，需要有续流二极管」；P04「这里EN脚不用放电容，其他地方加电容是为了延迟供电，满足上电时序」 |
| ③ 时序/条件/公式 | P01 上电时序长段（「VDD0P8_CORE上电必须早于VDD1P8、VDDIO3P3_0到VDDIO3P3_5的IO接口上电…」）；P04 四条反馈公式 `Vo = 0.6 * (R1+R2) / R2` 等；P11「I(led)=0.2V/R(cs) 20mA====10Ω（小屏幕） 111mA===1.8Ω（大屏幕）」；P07「ADC接口引出，最高只支持1.8V输入」；P13「IO电平只支持3.3V，不得接入5V」「1.8V的电平」「1.8V IO」 |
| ④ 布局/PCB 约束 | P13「这俩磁珠LAYOUT时务必靠近芯片放置 防止高频能量在PCB板内反射」「LAYOUT时尽量靠近接口」；P12「50欧阻抗匹配」；P05「要靠近音频那里的 D4 E4」 |
| ⑤ 调试/使用提示 | P05 BOOT0/1 启动表（SPI Nor/eMMC/SPI Nand/SD Card）；P07 排针复用冲突长段说明；P02 `Iset:2A`/`Iset:1A`/`Iset:600mA` |
| ⑥ 待办/评审意见直接落图 | P15「【统一一下吧，之前定做的是正端子】」；P03 绿字「不要更新库，已修改原理图器件」；P02「仅做预留备用」「默认不使用HOST功能」；P07「暂定-默认不贴0欧电阻」；P10「NC（原来是MCLK）」 |
| ⑦ 变更痕迹 | P10「NC（原来是GPIO30）」「NC（原来是GPIO9）」——保留原功能备注，防止后人误以为可改回 |

**颜色语义**（渲染图可见，非数据字段）：紫色粗体 = 大块/模块标题（P03、P07、P13）；红色 = 警告/强调/关键约束（P01「需加电容延迟上电」「EN」、P05 PMU 说明、P07 复用提示、P05 红字）；绿色 = 维护提醒（P03「不要更新库」）；灰色 = 不贴/NC 器件；绿色 X = NC 引脚；P07 另有红/绿/青小方块图例。

**（e）测试点：28 个，值为网络名，覆盖电源链 + 启动脚 + 总线**

| 页 | 测试点 → 网络 |
|---|---|
| P02 | TP1=USB0_N、TP2=USB5V_IN+、TP3=PRE_VDD_5V、TP4=GND、TP5=USB0_P、TP6=PIN5V_OUT_IN+ |
| P03 | TP7=8V-24V_IN+ |
| P04 | TP8=VDD_5V、TP9=VDD_0V8（实际网 VDD0V8_CORE）、TP10=VDD_1V1、TP11=VDD_3V3、TP12=VDD_1V8、TP13=ADC_1V8_POWER |
| P05 | TP14=RSTN、TP15=BOOT0、TP16=BOOT1 |
| P07 | TP17=5V（实际网 PIN5V_OUT_IN+）、TP18=GND |
| P10 | TP19=CAM2_SCL、TP20=CAM2_SDA、TP21=CAM0_SCL、TP22=CAM0_SDA、TP23=CAM1_SCL、TP24=CAM1_SDA、TP25=HDMI_CSCL、TP26=HDMI_CSDA（TP 自身值为空，靠旁侧 netport 标出） |
| P11 | TP27=DSI_VCC_LED+、TP28=LCD_EN |

> 巧思：TP19~TP26 不直接挂在 `I2C4_SCL` 上，而是经**短接标识**把 `I2C4_SCL` 改名为 `CAM2_SCL` 后引出——测试点旁边看到的就是"这根线到摄像头去"的功能名。注意 TP17 的值写 `5V` 但网表网络是 `PIN5V_OUT_IN+`（TP 显示值来自其 name，不必等于网名）——**这是个小不一致，抄的时候别学**。

### 3.4 连接与网络管理

| 规范点 | 参考工程做法（证据） |
|---|---|
| 连接点清晰 | T 接处有红色结点（渲染图 P02/P04/P08/P12/P13/P14/P15 可见）；总线数 = 0 |
| 并行信号不用总线 | 地址/数据并行组**逐根网络标签**：`TFCARD_CLK/CMD/D0~D3`、`WIFI_D0~D3/CLK/CMD/REGON`、`DSI_D0~D3_P/N`、`CSI0/1/2_Dn_P/N`、`I2C0~4_SCL/SDA`、`UART0/3_TXD/RXD`；**全工程 0 条总线** |
| 跨页连通 | 无层次页；靠全局网络名：`VDD_3V3` 出现在 11 页、`GND` 出现在 15 页（P01 框图页除外），网表里合并为单网 78 / 372 脚 |
| 描述性网络名 | 141 个描述名 = 功能前缀 + 信号：`TFCARD_*`、`WIFI_*`、`DSI_*`、`CSI*_*`、`CAM*_*`、`HDMI_*`、`USB0_*`、`UART*_*`、`I2C*_*`、`LCD_*`、`TP_*`、`BOOT0/1`、`RSTN`、`GPIOxx`、`BANKx_GPIOy`、`MIC_*`、`HP_OUT*`、`HT6872_*`、`ADC0/1/2`、`DDR_VREF`、`TYPE-C-CC1/CC2`、`32K768_XIN/XOUT`、`24M_XIN/XOUT` |
| 不强行命名 | **68 / 209（32.5%）是 `$xxNxxxx` 自动名**：全是 IC 周围的点对点短网（SW→L 节点、FB 节点、BOOT 电容、栅极、偏置、RF 匹配节点 `$12N798/$12N1847/$12N1848`）→ **"重要的网才起名，局部短网交给 EDA"** |
| 命名风格 | 全大写、无小写；无 `Net-`、无 `U1_PIN5` 式名字；单脚悬空网 **0 个**（不用的脚直接 `nc=true`，不拖一根空网） |
| 短接标识（net tie）20 个 | P08 ×4：`VDD0V8_CORE/KPU/CPU/DDRCORE` + `VDD_0V8` 并入 `VDD0V8_CORE`（网表 57 脚）；P10 ×12：`I2C4_SCL→CAM2_SCL`、`I2C4_SDA→CAM2_SDA`、`I2C0_SCL→CAM0_SCL`、`I2C0_SDA→CAM0_SDA`、`I2C1_SCL→CAM1_SCL`、`I2C1_SDA→CAM1_SDA`、`HDMI_CSCL/HDMI_CSDA` 等；P13 ×3（(110,710/735/760)，`HT6872_AGND` 区）；P04 ×1（(240,275)，PMU 区） |
| 地隔离/单点接地 | `GND` / `AGND`（R40 0Ω）/ `HT6872_AGND`（R93 0Ω）/ `CODEC_GND`（L6 磁珠）四个网络各自独立成网，再各用一颗件单点桥到 GND |
| 0Ω 电阻 9 个（8 贴 + 1 `NC/0Ω`） | R40/R93 接地桥接；R65/R66 RF 通路串联/旁路（配 L8 3nH、C121 10pF 做 50Ω 匹配）；R11 把 `GPIO21` 接到 `USB0_ID`（注释「让GPIO也能控制进入HOST模式」）；R91 把 `GPIO10` 接到功放 CTRL；R94/R95 选 `MIC_BIAS` 来源（R94 不贴） |
| 可制造性 | 22 个 BOM=False 但 PCB=True（保留焊盘不贴）；P14「选贴」框 + U20 灰显替代料；R2/R3/R10/R11/R31/R94/R97/C134/C135/U20 也是不贴，靠注释/灰显说明 |
| 料号 | 335/378 有 Supplier Part；43 个没有 = 28 测试点 + 4 安装孔（M1~M4）+ H1 调试排针 + U29 二维码位 + U1（K230D）+ U23（WIFI 模块）+ 3 个 NC 电阻（R41/R42/R69）+ 4 个 NC 电容（C119/C120/C122/C123）→ **除测试点/安装孔/结构件/NC 件/模块外全部有立创编号** |

---

## 4. 最值得抄的 12 条（按优先级）

1. **页名即目录**：一页一功能域，16 页名字直接当索引（P01~P16）。
2. **首页手绘电源架构框图 + 上电时序**：P01 把"电从哪来、到哪去、最大多少电流、谁先上电"一次讲完，后面 15 页都是细节。
3. **同构电路模板化**：P04 四路、P15 两路、P13 RGB 三路；看一路懂全部。
4. **大字标题 + 功能块说明；框用得克制**：33 个矩形里只有 5 个是真正的分区框，其余靠标题与留白。
5. **设计意图/为什么/约束/待办直接写在图上**（132 条注释，7 类，见 §3.3d）；连"待办"都落图（P15）。
6. **写数值不写形容词**：公式（P04、P11）、时序（P01）、阈值（「最高只支持1.8V输入」「不得接入5V」）、电流（`MAX@5V2A`、`Iset:2A`）、启动表（P05）。
7. **电源网带电压、地网分域、0Ω/磁珠单点桥接**：4 个地网 + R40/R93/L6；没有笼统 `VCC`。
8. **网络名 = 功能前缀_信号**；**点对点短网不强行命名**（68/209 自动名）；并行信号逐根命名而不用总线。
9. **NC 三级表达**：引脚 X（53 个）→ 器件值 `NC/…` + 灰显 + BOM 不贴（22 个）→ 互斥方案大字说明（P14）。
10. **测试点 = 网络名**：28 个 TP 覆盖每条电源轨、启动脚（RSTN/BOOT0/BOOT1）、三路摄像头与 HDMI 的 I2C；TP19~TP26 用 net tie 改功能名后引出。
11. **可配置/可调试设计**：0Ω 二选一（R94/R95）、0Ω 使能（R11、R91）、默认上拉让风扇默认转（P15）、预留件注「仅做预留备用」（P02）。
12. **PCB 约束写进原理图**：磁珠靠近芯片、接口保护靠近接口（P13）、50Ω 阻抗（P12）、靠近音频 D4/E4（P05）。

---

## 5. 与我们现有约定/规范的差异（别盲目照搬）

| 点 | 参考工程 | 我们的约定/现状 | 建议 |
|---|---|---|---|
| 图框/明细表 | 16 页全部 `showTitleBlock=true` | AGENTS §四.13：电路页隐藏图框，只留一张专用明细表页（UNO） | 两者都对：参考工程便于单页打印评审；我们便于集中管理。**抄内容不抄版式** |
| 总线 | 0 条总线，并行信号逐根标签 | 我们规范里写了「并行信号用总线」 | 参考工程的做法更省事、也便于逐网 DRC；建议我们改为"逐根命名"优先，总线仅用于 >8 根且同向的组 |
| 层次图 | 无层次页；P01 框图是手绘 polygon 装饰，不是 sheet symbol | 我们规范写了「复杂系统用层次图」 | 参考工程没给层次图先例；要层次图得自己摸索（未验证 CLI 支持） |
| `+` 后缀含义 | `8V-24V_IN+`、`PIN5V_OUT_IN+`、`DSI_VCC_LED±` 的 `+/-` 是**极性/方向**，不是差分对；差分对用 `_P/_N` | — | 命名时别把 `+` 当差分对 |
| 测试点/安装孔料号 | 28 TP + 4 安装孔无 Supplier Part | 我们 UNO 也缺 17 个料位 | 需单独立规则：TP/安装孔/NC 件是否必须有编号 |
| 图上留待办 | 「【统一一下吧…】」直接写在图上 | — | 说明这是"活文档"；正式交付前应清理或转 issue |
| 注释里的小不一致 | TP17 值写 `5V`、网表网名 `PIN5V_OUT_IN+`；P10 TP19~TP26 值留空 | — | 抄格式可以，**不要抄这种值/网名不一致**；验收仍以 netMap 为准 |
| 器件值风格 | `510Ω`、`100nF`、`4.7uF`、`100kΩ 1% 0402` | 我们常用 `1K`/`1uF` | 参考工程写法更无歧义，建议对齐（带 Ω/单位/精度/耐压） |

---

## 6. 这些规范用 lcedacli 能落到什么程度（对应 m00172 的规范清单）

> 依据：本工程只读实测 + 我们 playbook 里已实测的写接口（P58/P61/P63 等）。**标注「未验证」的是本工程/本会话没实测的**。

| 规范点 | 参考工程做法 | lcedacli 落地现状 |
|---|---|---|
| 一页一功能域、多页 | 16 页 | ✅ 已实测：`modifySchematicPageName`、新建页、`showTitleBlock`（P59/P61）；本工程 16 页全部可 `getAllSchematicPagesInfo` 读到 |
| 首页框图 | P01 手绘块+箭头 | ✅ 有图元：`sch_PrimitiveRectangle.create`（P58 实测，纯图形、不影响 netMap/DRC）、`sch_PrimitiveText.create`（实测）、polygon 存在（本工程读到 67 个；**写接口未验证**） |
| 大字标题/说明文字/公式 | 132 条文本，字号 10~50 | ✅ `sch_PrimitiveText.create(x,y,content,rot,color,fontFamily?,fontSize,bold,…)` 已实测（P58/P61）；改：`sch_PrimitiveText.modify` |
| 颜色语义（紫/红/绿/灰） | 见 §3.3 | ✅ 文本 color 可传；器件灰显/不贴：BOM 字段（`bom=false`）已在本工程读到，**写未验证** |
| 位号+值+精度/耐压 | 见 §3.3a | ✅ 器件属性/值可写（UNO 从零画了 30 器件）；本工程读到值来自 attr `Value`，显示公式 `={Value}` |
| 电源/地带电压与分域 | 280 netflag、4 地网 | ✅ `sch_PrimitiveComponent.create('Ground' 或 'Power', net, x, y, rot)` 已实测（P63）；netport 写接口**未验证**（本工程读到 5 个 netport） |
| 短接标识（net tie） | 20 个 | ⚠️ 本工程读到 20 个 `short_symbol`；CLI 写接口**未验证** |
| NC 引脚叉 | 53 个 `nc=true` | ✅ 已实测：读 `getAllPinsByPrimitiveId` 的 `noConnected`；写 `sch_SourcePin.setNoConnect({projectId,schematicName,pageName,primitiveId,pinId,noConnect})`（原件 USB2 悬空脚打 NC 后 DRC 1 warn→0，L-027） |
| NC 器件（不贴） | 22 个 BOM=False、值 `NC/…` | ⚠️ 值写 `NC/…` 没问题（Value 属性）；BOM 不贴字段的写接口**未验证** |
| 网络名/标签 | 357 标签 + 209 网 | ✅ wire 带 net、`Name` 属性、netflag 全局名都实测过（P62/P63）；注意同网多次 create 会叠加 Name 触发 ONENETNAME |
| 去耦成组/阵列 | P08 成排 | ✅ 纯布局，`Component.modify({x,y})` 已实测；器件中心须对 10 栅格（P58） |
| 测试点 | 28 个 TP | ⚠️ 放 TP 器件 = 放普通器件（UNO 已有器件创建流程）；TP 值=网络名写法可复制 |
| 图纸信息 | 图框自动字段 Version/Drawed/Page No… | ⚠️ 读得到（`getSchematicPageInfo`/`titleBlockData`）；**写**图框字段本会话未验证（UNO 的 P4 明细表页是自动字段，靠 `showTitleBlock` + 自动值） |
| 版本/变更记录 | 只有 `Version=V1.0`，无修订表 | ⚠️ 可用文本/表格手写；CLI 无专用"修订记录"对象 |
| 设计注释/布局约束 | 132 条 | ✅ 文本图元即可；建议加「注释模板」（见 §4） |
| 连接点/避免交叉 | T 接红点 | ✅ 由 EDA 渲染；验收用 `wire-audit.js` 的 overlap/tJunction/crossing 判据 |
| 总线 | 0 条 | ⚠️ 本工程没用；我们之前也没用总线写过（**未验证**） |
| 跨页连通 | 全局网络名 | ✅ 已验证（UNO 四页拆页验收：`netMap` 逐键 0 diff） |
| 层次图 | 无 | ❌ 未验证 CLI 是否支持 sheet symbol / 层次图页 |

**结论**：参考工程里 90% 的"规范"落在 **器件/导线/网络标签/netflag/文本/矩形** 这六类图元上，而这六类我们都有实测过的写接口；真正未验证的是 netport、short_symbol、BOM 不贴字段、图框字段写入、层次图这五项。→ 若要「照参考工程复刻一套规范」，先把这 5 项做探针即可。

---

## 7. 证据文件与复现

| 文件 | 内容 |
|---|---|
| `shots/p01.png … p16.png` | `renderRegion` 渲染，1800×1269（`k230d_render.py --all --width 1800`） |
| `dump-all.json` | 逐页 `getAll` 原始导出（6.7MB；**已 .gitignore，可由 `k230d-dump.js` 重建**） |
| `netlist.json` | `SCH_Netlist.getNetlist('JLCEDA')` + `'Protel2'` 原始返回 |
| `analysis.json` | 按页归一化：parts/flags/ports/shorts/labels/texts/rects/wires/stats |
| `stats.json` | 报告用汇总数字（网表统计、TP、NC 件、0Ω、地桥、逐页计数、netflag 计数） |
| `proj-info.json` | 工程/原理图/16 页元信息（含每页 titleBlockData） |
| `scripts/audit/k230d-{probe1,dump,netlist}.js`、`k230d_{render,analyze,stats}.py` | 复现脚本（全部只读；`renderRegion` 会激活页面，`openDocument` 会切换用户窗口标签页——副作用已记录在 L-054） |

**未验证/限制**：
- 所有结论来自只读调用（`getAll*`/`getNetlist`/`renderRegion`），未跑 DRC、未做任何写操作、未保存工程。
- 注释/字号/颜色来自 `analysis.json` 的 texts 字段；"T 接红点""灰显"等视觉判断来自渲染图，不是数据字段。
- 本报告不判断参考工程的电气正确性（例如 P15 风扇接插件正/反端子待办、P02 预留电阻），只记录"图上写了什么"。
