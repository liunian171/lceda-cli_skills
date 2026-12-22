# UNO R3 最小系统板完善 · 选型与数据手册核对记录

日期：2026-12-22 ｜ 对象：`D:\666WorkSpace\LCEDA_WorkSpace\Arduino UNO R3 最小系统板 · 原理图`（本地 `.eprj3`，本机 session `09372a6d-9b60-4414-a202-cfa9d1139861`）
状态：**选型/数据手册核对阶段**；本文件只记录已读到的数据手册事实与设计取舍，写入工程与验收结果见后续 log/验收文件。

## 1. 数据手册查询链路（实测）

1. `lceda-pro doc api --search datasheet` / `--search 数据手册` → **0 个公开 eda API**；CLI 也没有 datasheet 子命令。
2. `eda.lib_Device.getByLcscIds('C2687116')` 返回对象里 `otherProperty` 是对象，其中 `Datasheet` 为立创数据手册页 URL。
3. 立创数据手册页的 `<script id="__NEXT_DATA__">` 内含 `productRecord.pdfFileDetailVO.fileUrl`（优先，可配 `urlSign`）或 `fileTypeVOList[].detailVOList[].fileUrl`；真实 PDF 在 `https://atta.szlcsc.com<fileUrl>`。必须带浏览器 UA/Referer（默认 urllib UA 被 405）。
4. 已固化 `scripts/audit/lcsc-datasheet.py`：`--lcsc`（需 `--session`，经 EDA 取链接）或 `--url`，输出 PDF + `index.json`。
5. **空链接例外**：`C717054 LM66100DCKR`、`C9900014631 SS14` 的 `otherProperty.Datasheet` 为空 → 回退原厂资料（LM66100 用 TI `SLVSEZ8A` Rev.A 2019-06；见 `datasheets/LM66100_TI.pdf`）。不要臆造立创 PDF 链接。
6. 备注：以上是公开网页 SSR 数据解析，不是官方稳定 JSON API；页面改版/料号下架时脚本会报错，此时回退原厂/手工下载。

## 2. 最终取舍（按用户 2026-12-22 确认）

- **VIN 仅 5 V 级外部输入（约 5 V，最高 5.5 V），不考虑 7–12 V** → 原先倾向的 NCP1117-5.0 5 V 稳压器**不采用**；这样也避免了 12 V 线性热问题。
- **USB 路径**：J1 VBUS → F1 PTC（500 mA）→ U5 LM66100 理想二极管 → `+5V`。U5 的 `CE` 接 `VOUT`（即 `+5V`），按 TI 数据手册 §8.3.2 实现 always-on reverse current blocking：当 VIN（USB）低于 VOUT 超过阈值时关断，阻止外部 VIN 向 USB 倒灌。`GND`/`ST`/`NC` 接 GND（ST 悬空时手册要求接 GND；NC 允许接 GND）。
- **VIN 路径**：J2.8 `VIN` → D1 SS14（A=VIN，K=`+5V`）→ `+5V`。D1 原本就是该方向，保留；SS14 同时阻断反向输入与 +5V 向 VIN 倒灌。VIN 供电时 `+5V ≈ VIN − VF(SS14)`（约 4.6–4.9 V，随负载变化），在 ATmega328P 16 MHz 的 4.5–5.5 V 范围内但余量较小。
- **不采用两颗 LM66100 交叉 CE 的 ORing 拓扑**：TI 数据手册 §9.2.1/§9.2.2.1 写明双理想二极管 ORing 用 CE 互接对方电源，且**两路输入长时间相等时可能两个都完全关断**；§9.2.2 的连续输出改法要用 ST 上拉。我们的 USB 5 V 与 VIN≈5 V 正属于易等压场景，故改为“USB 单 LM66100（CE=VOUT）+ VIN SS14 肖特基”的稳健组合。
- **USB ESD**：D2 USBLC6-2SC6（SOT-23-6，5 V 工作电压；p1 pinning）：pin5 `VBUS_IN`，pin2 GND，pin1+pin6 接 `USB_DP`（I/O1），pin3+pin4 接 `USB_DN`（I/O2）。连接器侧并联在 VBUS/D+/D− 上；C10 100 nF 就近 VBUS_IN 对地去耦。
- **CH340C 直连**：手册 p2/p3 明示“UD+ 和 UD- 引脚建议不要额外串接电阻 / 直接连到 USB 总线”；故删除原 R1/R2（22 Ω），`USB_DP/USB_DN` 直连 U2.5/U2.6。原 `UD_P/UD_N` 两个网络合并进 `USB_DP/USB_DN`。
- **CH340C VCC 去耦**：手册 p2/p3 要求 VCC 外接 0.1 µF 退耦；现有 C6=10 µF 保留，另增 C11=100 nF 靠近 U2.16；V3 的 C1=100 nF 保留。
- **TX/RX 指示灯**：绿色 KT-0603G（与现有 LED1 同料号），TX 用 D0/CH340 TXD，RX 用 D1/CH340 RXD；均为 +5V→1 kΩ→LED→信号脚（低电平点亮）。两个中间网络 `TX_LED`/`RX_LED` 的自动 Name 隐藏。
- **RESET 增强**：新增 C13=100 nF 从 RESET 到 GND；新增 D3 1N4148WS 跨 R5（A=RESET，K=+5V）钳位 DTR 上升沿的正向过冲。SW1 用内部短接代表脚 SW1.1=RESET、SW1.3=GND，SW1.2/SW1.4 显式 NC（按 L-077 canonical）。
- **P3 去耦整理**：C8（100 nF，U1 VCC）改竖直并直接接到 U1.4；C9（100 nF，U1 AVCC）改竖直并直接接到 U1.18；C2（100 nF，AREF）改竖直并直接接到 U1.20；各自地端就近 Ground。原 +5V/GND 临时桩线删除。C3/C4 为晶振负载电容，不按电源去耦处理，保持原位。
- **接口形式（用户要求：排母为主，少数更推荐排针的用排针）**：
  - J2 1×8、J3 1×6、J4 1×8、J5 1×10 由原排针替换为 2.54 mm 直插**排母**（SHOU HAN PM2.54-1x?PZZ-H8.5 / JXTCONN 1×10），同脚位同坐标；
  - J6 2×3 ICSP 保留/采用**排针**（原 PZ254V-12-06P-RD，公头，供编程器连接）；
  - J7 4P **排母**给 I2C OLED，2.54 mm，直插；建议模块支持 5 V 供电；pin1 GND、pin2 `+5V`、pin3 `SCL(A5)`、pin4 `SDA(A4)`；R10/R11 4.7 kΩ 上拉到 +5V。
- **测试点**：新增 6 个 SMD 测试点 TP1~TP6：`+5V`、`RESET`、`+3V3`、`D0(TX)`、`GND`、`D1(RX)`（位号/网络映射详见最终网表）；不新增排针式扩展口。
- **DRC**：当前基线 1 条 warn `ATTRMATCHCODE` 指向 C6/C7（Name 为长料号字符串）；C6/C7 的 `Name` 统一改回 `={Value}`（同 E34 配方）以清零 DRC。

## 3. 新增/改动物料清单（核心）

| 位号 | 功能 | 制造商料号 | LCSC | 封装 | 关键事实与出处 |
|---|---|---|---|---|---|
| F1 | USB VBUS 自恢复保险丝 | SMD0805P050TF（PTTC） | C438897 | F0805 | 数据手册 Rev.J p2：Ihold 0.50 A、Itrip 1.00 A、Vmax 6 V、Imax 100 A、Rmin 0.150 Ω/R1max 0.850 Ω；保持电流随温度降额，实际动作待样机验证。6 V 额定适用于 5 V USB VBUS。 |
| D2 | USB ESD 保护 | USBLC6-2SC6（UMW） | C2687116 | SOT-23-6 | 数据手册 Nov.2024 p1/p2/p3：5 V 工作电压；IEC61000-4-2 ±30 kV（空气/接触）；Ipp 6 A(8/20 µs)；pin1/6 I/O1、pin3/4 I/O2、pin2 GND、pin5 VBUS。 |
| U5 | USB 理想二极管/防倒灌 | LM66100DCKR（TI） | C717054 | SC-70-6 | TI SLVSEZ8A p1/p3/p4/p9/p10-13：1.5–5.5 V、Imax 1.5 A、RON 79 mΩ typ @5 V；pin1 VIN、2 GND、3 CE、4 N/C、5 ST、6 VOUT；CE 接 VOUT 为 always-on RCB；ST 不用接 GND；推荐 VIN 输入电容约 1 µF 起，大负载另加 bulk。 |
| D3 | RESET 正过冲钳位 | 1N4148WS（GOODWORK） | C909968 | SOD-323 | 立创页面标注 100 V/150 mA；开关二极管，用于 DTR 上升沿耦合时把 RESET 正向尖峰钳到 +5V+Vf；数据手册见 `datasheets/lcsc/C909968_1N4148WS.pdf`。 |
| C10 | VBUS_IN 去耦 | CL10B104KB8NNNC | C1591 | 0603 | 复用现有 100 nF 料号；靠近 D2/J1 放置（PCB 阶段）。 |
| C11 | U2 VCC 高频去耦 | CL10B104KB8NNNC | C1591 | 0603 | CH340C 手册要求 VCC 外接 0.1 µF；与 C6 10 µF 并联。 |
| C12 | U3 输入大电容 | CL21A106KAYNNNE | C2922480 | 0805 | 复用现有 10 µF；新增于 U3 +5V 输入；耐压/材质沿用现有料号（待按实装 ESR/稳定性验证）。 |
| C13 | RESET 滤波 | CL10B104KB8NNNC | C1591 | 0603 | 100 nF，RESET→GND。 |
| LED3/LED4 | TX/RX 指示 | KT-0603G（KENTO） | C12624 | 0603 | 绿色；与现有 LED1 同料号。 |
| R8/R9 | LED 限流 | 0603WAF1001T5E | C21190 | 0603 | 1 kΩ（与现有 R6/R7 同料号）；低电平点亮约 (5−Vf)/1k≈3 mA 量级。 |
| R10/R11 | I2C 上拉 | 0603WAF4701T5E（UNI-ROYAL） | C23162 | R0603 | 4.7 kΩ；SDA(A4)、SCL(A5) 上拉到 +5V；若 OLED 模块已有上拉则并联，仍满足 I2C 灌电流。 |
| J7 | I2C OLED 排母 | PM2.54-1x4PZZ-H8.5（SHOU HAN） | C54876726 | HDR-TH 1×4 2.54 F | 直插排母；引脚 1~4 坐标与现有 1×N 排针同距。 |
| J2/J4 | 1×8 排母 | PM2.54-1x8PZZ-H8.5（SHOU HAN） | C54876730 | HDR-TH 1×8 2.54 F | 替换原 1×8 排针，pin1 在 y+35 与现有坐标一致。 |
| J3 | 1×6 排母 | PM2.54-1x6PZZ-H8.5（SHOU HAN） | C54876728 | HDR-TH 1×6 2.54 F | 替换原 1×6 排针。 |
| J5 | 1×10 排母 | PM2.54-1X10P-H85（JXTCONN） | C42431852 | HDR-TH 1×10 2.54 F | 替换原 1×10 排针；与 SHOU HAN 不同厂但同为 2.54 直插排母。 |
| TP1~TP6 | 测试点 | 5019（Keystone） | C238131 | CONN-SMD_5019 | SMD 测试点；位号/网络见布局与最终网表。 |
| D1 | VIN 防反接/ORing | SS14 | C9900014631 | SMA | 复用现有；A=pin1=VIN，K=pin2=+5V（现有方向保留）；立创 Datasheet 字段为空，沿用既有料号。 |

### 删除/替换的物料与依据

- **R1、R2（22 Ω，C23345）删除**：CH340C 数据手册 p2/p3 建议 UD+/UD− 不额外串接电阻、直接接 USB 总线；删除后 USB_DP/USB_DN 直连 U2.5/U2.6，同时减少 2 个料位和串联失配。
- **J2/J3/J4/J5 原排针器件删除并替换为排母**（电气脚位/网络不变，仅器件料号/封装/名称变化）。
- **不新增**：NCP1117ST50T3G（已下载资料备用，因 VIN 仅 5 V 级且不需要降压/升压，不采用）；第二颗 LM66100（等压 ORing 风险，不用）；C13（3V3 额外 100 nF，C7 10 µF 已保留，未加）。

## 4. 待样机/后续验证（未验证，不宣称）

- 以上为**原理图级**校核：未做 SPICE/瞬态仿真，也未打样测试。
- LM66100 在 USB 5 V 下的倒灌阻断、静态/动态切换与热；PTC 实际动作电流/时间与温升降额；USBLC6 对 ESD 的实际残压；USB 眼图/信号完整性；AMS1117-3.3 在 +5V 仅约 4.6–4.9 V（VIN 供电）时的带载余量与热；RESET 增加 100 nF 后自动复位脉宽/可靠性；OLED 模块 5 V 兼容性；均需后续样机或仿真确认。
- PTC 是粗粒度过流保护，不等同于精确限流 eFuse；VIN 仍为非受控外部 5 V 输入，请勿接 7–12 V 或反接超限；+5V 引脚属于双向电源口，严禁与 USB/VIN 同时外灌（标准 UNO 同款注意事项）。
- PCB 布局尚未做：D2/F1 靠 J1、C11 靠 U2.16、C8/C9/C2 靠 U1 对应引脚、C12 靠 U3、OLED 排母 5 V 走线等均为后续布局约束。
