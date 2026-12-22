# ESP32-C3 / USB / LDO 专项一手资料核验（lead，2026-12-20）

> 用途：为 [`docs/pcb-design-plan.md`](../../docs/pcb-design-plan.md) 提供可直接追溯的原厂/板厂依据。  
> 方法：`web_fetch` 打开 Espressif 官方页面；下载 Espressif WROOM-02 数据手册 PDF、AMS1117-3.3 SOT-223 数据手册 PDF、Richtek AN044 页面并本地抽取/目检关键页；`web_fetch` 打开 JLCPCB 能力页。  
> 状态：**lead 亲自核验的一手资料笔记**；不是设计已完成、不是打样签核。以主文档引用的本文件为准。  
> 口径：`[官方]` = 芯片/模组原厂文档；`[板厂]` = 工厂公开能力页；`[EST]` = 本报告推算；`[OPEN]` = 未取得/待用户决定。

## 1. 来源清单与读取范围

| 编号 | 来源 | 定位/版本 | URL | 核验范围 |
|---|---|---|---|---|
| E1 | Espressif — ESP32-C3 Hardware Design Guidelines, **PCB Layout Design** | 页面页脚 © 2023–2026；无单列发布日期；访问 2026-12-20 | <https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c3/pcb-layout-design.html> | 通读 General Principles、Power Supply（4/2 层）、Crystal、RF、Flash、UART、Module Positioning、USB、Typical Layout Problems；下载并查看官方 keepout/模组摆放/2 层电源示意图 |
| E2 | Espressif — **ESP32-C3-WROOM-02 & WROOM-02U Datasheet v1.7** | 46 页 PDF；本地临时阅读版；访问 2026-12-20 | <https://documentation.espressif.com/esp32-c3-wroom-02_datasheet_en.pdf> | p2、p9–11、p18、p21–22、p24、p31、p33、p37–38；渲染查看 p37 图 11-1 推荐 land pattern |
| E3 | AMS1117-3.3 **SOT-223** 数据手册（DigiKey 托管；页脚 `www.slkormicro.com`；10 页） | 下载阅读 2026-12-20；实际 LCSC C2891839 对应厂商/版本待与 BOM 核实 | <https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/8122/AMS11173.3SOT223.pdf> | p2–4、p6–8：pin description、θJA/PD/Tj、电容/稳定性说明、热公式、封装外形；渲染查看 p3 pinout |
| E4 | Richtek — **AN044 Understanding Thermal Characteristic of SOT-223 Package** | 访问 2026-12-20；文章为封装级通用说明，非 AMS 保证 | <https://www.richtek.com/en/design-support/application-notes/an044> | 读取 θJA 与铜面积关系（16 mm²≈135 ℃/W、100 mm²≈107 ℃/W、2500 mm²≈50 ℃/W）及作者“近似/联系原厂”的边界 |
| E5 | JLCPCB — **Rigid PCB Manufacturing Capabilities** | 动态页面，访问 2026-12-20；具体以报价/DFM 为准 | <https://jlcpcb.com/capabilities/pcb-capabilities> | 读到层数、受控阻抗层数、铜厚、FR-4 εr（2 层 4.5）、最大尺寸等前半页；后段被截断 |
| E6 | Espressif — **Schematic Checklist（ESP32-C3）** | 页面页脚 © 2023–2026；访问 2026-12-20；与 PCB Layout 同套指南 | <https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c3/schematic-checklist.html> | 通读电源入口、CHIP_EN、GPIO、USB 等；已核 3.3V/≥500mA、入口 ESD+10µF、USB 预留串阻初值 22/33Ω+对地电容、靠芯片；EN 走线尽量短 |
| E7 | TI — **ESD and Surge Protection for USB Interfaces, SLVAF82B** | 2022-08 发布、2024-01 修订，19 页；访问 2026-12-20 | <https://www.ti.com/lit/pdf/slvaf82> | 已核 p3–6、p12–15 的 USB 2.0/Type-C 防护：二极管在连接器与控制器/充电器之间，尽量靠连接器；D+/D− 低电容推荐（<4pF 为 USB2.0 480Mbps 语境）；VBUS 器件工作电压≥5V |
| E8 | ST — **AN4879 USB hardware and PCB guidelines using STM32 MCUs**（DocID029355 Rev 1） | 2016-08，17 页；官方落地页 <https://www.st.com/content/st_com/en/technical-documents/an4879-introduction-to-usb-hardware-and-pcb-guidelines-using-stm32-mcus-stmicroelectronics.html>；正文经 emcu.eu 镜像阅读 | <https://www.emcu.eu/wp-content/uploads/2016/11/USB-en.DM00296349.pdf> | 已核 p5/p7：FS 也需 90Ω±15% 差分与 30Ω±30% 共模；ESD 器件尽量靠 receptacle；STM32 FS 内部 28–44Ω 无需外串阻（**只适用于 STM32，不能套 ESP32-C3**） |
| E9 | TI — **USB Type-C Configuration Channel (CC) Controller Selection Guide, SDAA284** | 2026-03，12 页；访问 2026-12-20 | <https://www.ti.com/lit/pdf/sdaa284> | 已核 p4–5：Sink 的 CC1/CC2 各自有 Rd 下拉；正文未 OCR 到 5.1kΩ 数值，具体数值未由本文件核验 |

> 本地临时 PDF/图片只用于本轮页/图定位，未提交进仓库；上方 URL 可复查。AMS 数据手册为 DigiKey 托管的第三方厂商版本，不能替代实际 LCSC 料号原厂手册；若实际厂商数值不同，以实际 datasheet 更新，但 SOT-223 pin2=VOUT/热风险方向需重新核对。

## 2. 结论速览（与本板直接相关）

1. **官方推荐 4 层，2 层也可用但条件严格**：4 层 L1 TOP 信号/器件、L2 GND、L3 POWER（RF/晶振下面仍完整 GND）、L4 BOTTOM 少量信号、底层不放器件；2 层 L1 顶层器件/信号，L2 底层不放器件、尽量少走线、必须给芯片/RF/晶振完整 GND 参考。2 层电源尽量走顶层、只在必要时换层（E1 General Principles / Power Supply / Two-Layer）。
2. **模组天线放置是首要约束**：优先把模组 PCB 天线放到基板外、馈点靠近板边；不推荐把模组放板中央再四周挖空。若天线无法伸出：沿官方 keepout 图，在天线**两侧及前方各留 ≥15 mm 净空并切除基板**；净空区所有层无铜/走线/器件/过孔；净空**之外**、靠近模组地焊盘处铺地与密集地过孔。壳体内建议天线各方向至少 15 mm 净空；整机最终测吞吐和通信距离（E1 Module Positioning / RF）。
3. **模组内部已有 RF 部分**：WROOM-02 集成 40 MHz 晶振、SPI Flash、PCB 天线（E2 p2/p9）；E1 的 RF 50 Ω 馈线/π 型匹配/0201 调谐/天线 stub 是裸芯片方案，本板不画外置 RF 馈线；**但底板天线 keepout 与 VDD33 去耦/接地仍必须做**。
4. **供电/去耦**：VDD33 推荐 3.0–3.6 V；外部电源需能提供 ≥0.5 A（E2 p21）；E1 的 ESP32-C3 芯片级布线建议：主 3.3V 走线不小于 25 mil、VDD3P3 不小于 20 mil、其他电源建议 10 mil；主电源换层至少 2 个过孔；去耦靠近电源脚，GND 过孔靠近电容地焊盘；芯片底部地焊盘至少 9 个地过孔（本板以模组图 11-1 的 land pattern/中心阵列为实际执行依据，见 E2 p37）。模组 Wi‑Fi 802.11b TX 峰值 345 mA（100% duty，E2 p22），RX 约 82–84 mA；这是峰值/测试条件，不是连续平均。
5. **USB**：ESP32-C3 内置 USB Serial/JTAG 为 USB 2.0 **Full Speed，最高 12 Mbit/s**，不支持 480 Mbit/s HS（E2 p18）。E1/E6 明确建议：预留串联电阻（初值 **22/33 Ω**）和对地电容（初不贴），并**靠近芯片/模组侧**；D+/D− 差分对、平行等长；**差分阻抗 90 Ω ±10%**；尽量不换层，必要换层时每个换层点加一对地回流过孔；线下连续参考层（推荐 GND）；用地铜包围。不要套 USB3/HS 的 AC 耦合/超严格眼图，但也不能写“FS 完全不管阻抗”。ST AN4879 对 STM32 FS 也给 90Ω±15% 与 30Ω±30% 共模；但 STM32 内部 28–44Ω 无需外串阻只适用于 STM32，不能套到 ESP32-C3。
6. **USB-C 16P 与 22 Ω/5.1 kΩ**：原理图已有 CC1/CC2 各 5.1 kΩ 下拉、D+/D− 各 22 Ω 串阻（R3/R4 → U1.13/14），这是原理图当前事实（BOM/expected-netmap）。**E6 明确建议预留 22/33 Ω 串联电阻并靠近芯片/模组侧**，所以 R3/R4 靠 U1 的 Pin13/14 一侧有官方依据；22 Ω 是初始可选值之一，不是“已经 SI 验证合格”。TI SDAA284 确认 Sink 的 CC1/CC2 各自独立 Rd 下拉；5.1 kΩ 具体数值未从 USB-IF 规范正文核验（`OPEN`，属原理图/选型复核项）。
7. **LDO 热风险需先拍板**：AMS1117-3.3 SOT-223：pin1=ADJ/GND、pin2=VOUT、pin3=VIN；大散热片/散热铜属 VOUT（不是 GND，接错会短路）。θJA=150 ℃/W、PD(max)=600 mW、Tj 最大 125 ℃（E3 p2–3/p7）。在 5→3.3 V、0.5 A 时 P=0.85 W；按 θJA=150 估算 ΔT=127.5 ℃，@25 ℃ Tj≈152.5 ℃、@40 ℃≈167.5 ℃；已超 Tj(max)/PD(max)（`[EST]`，未含板铜改善）。(E4) 说明 SOT-223 θJA 随铜面积可显著下降（16 mm²≈135、100 mm²≈107、2500 mm²≈50 ℃/W），但这是封装级近似，不等于本板实际。**0.5 A 连续不能承诺；需按实际平均/峰值负载、铜面积、环境温度和实测决定，或评估换 LDO/buck。**
8. **ESD/保护是 OPEN 决策**：E1/E6 建议电源入口加 ESD 保护二极管+至少 10 µF；E7 对 USB 2.0/Type-C 说明保护二极管接在**连接器与控制器/充电器之间，尽量靠近连接器**；D+/D− 推荐低电容（`<4 pF` 是 TI 对 480Mbps 语境的推荐，FS 12Mbps 可放宽但仍建议低电容），VBUS 保护器件工作电压 ≥5V（E7 p5–6/p14）。当前原理图没有 ESD/TVS、PTC、防倒灌器件（工程 README §5）；是否加/加什么需用户决策。不能把“应在接口放 TVS”直接落成 PCB 器件；如加，工程上的顺序是**连接器 → TVS（靠近连接器）→ 22Ω 串阻（靠近模组）→ 模组**（E6+E7 的组合推论，不是单份原文逐字规定），并补过流保护/外壳地策略决策。

## 3. 官方原文要点与适用性表

| 主题 | 原文要点/定位 | 证据等级 | 对本板的采用/验证 |
|---|---|---|---|
| 4 层叠层 | E1 General Principles：“It is recommended to use a four-layer PCB design: L1 TOP signal traces/components; L2 GND no signal; L3 POWER; L4 BOTTOM few signals, not recommended components” | `[官方]` 推荐 | 若 D2 选 4 层，按此叠层；L2 不布线；L4 尽量短/少；天线 keepout 全层 |
| 2 层叠层 | E1 Two-Layer：“Do not place any components on this layer and keep traces to a minimum. Please make sure there is a complete GND plane for the chip, RF, and crystal.” | `[官方]` 可用方案 | 若 D2 选 2 层：底层尽量整片 GND、无器件、少走线；换层仅必要；电源走顶层 |
| 电源线宽/过孔 | E1 Power Supply：主 3.3V 主线 ≥25 mil、VDD3P3 ≥20 mil、其他电源建议 10 mil；主电源线换层至少 2 个过孔；地焊盘/去耦地孔靠近；模组/芯片 EPAD 按原厂图接地/钢网 | `[官方]` 芯片级参考（模块按实际 land pattern） | 3V3/VBUS 主线按 ≥25 mil 起算，最终按载流/压降/铜厚；不把数值当成 LDO 热已通过 |
| keepout/摆位 | E1 Module Positioning：天线优先伸出底板；若不能，官方图两侧及前方 ≥15 mm 净空 + 切除基板；壳内各向 ≥15 mm；不要放中央四边挖空 | `[官方]` | 先落 keepout；全层/壳内均需检查；最终 RF 吞吐/距离实测 |
| 模组 land pattern | E2 p37 图 11-1：模块 18 脚+中心 3×3 焊盘/导热过孔阵列；天线区域位于模块一端（天线区约 18×6 mm，p37 图）；E2 p3 表1-1 外形 18.0×20.0×3.2 mm；E2 p33 注：焊 EPAD 到载板地**不是必须**但可优化热性能，如焊须控制锡膏量，过多会抬高模组/导致其他脚虚焊 | `[官方]` 推荐；具体以 p37 图尺寸和 p33 注释为准 | 导入后核对 18 脚+中心 pin19/EPAD；中心阵列接地/导热按图；是否焊 EPAD 及钢网锡膏量按 p33/PCBA 厂确认；不要仅一个地孔；不要因为“非必须”就忽略热评估 |
| 模组内部晶振 | E2 p2：Integrated Components on Module: 40 MHz crystal oscillator / SPI flash；p9 block diagram | `[官方]` 事实 | 底板上不额外放晶振/负载电容；E1 Crystal 节（裸芯片外置晶振）不套用；但不在模组/天线附近走高频线 |
| RF 馈线/匹配 | E1 RF：50 Ω、CLC/π 匹配、0201 靠近芯片、stub；适用裸芯片/模组引出的 RF 端口，不适用于本板已集成天线的 WROOM-02 | `[官方]` 对象不同 | 本板不画 RF 馈线；只执行 keepout、地/供电/去耦；不因为“模组内部集成”跳过 keepout |
| USB 速率 | E2 p18：“USB 2.0 full speed compliant, ... up to 12 Mbit/s ... does not support 480 Mbit/s high-speed” | `[官方]` 事实 | 不套 HS/SS 的眼图/AC 耦合；但按 E1 USB 的差分/参考地/串阻摆位 |
| USB 布局 | E1 USB：靠近芯片侧预留串阻/电容；差分对、平行等长；90 Ω±10%；尽量不换层，换层成对加回流地孔；连续参考层，推荐 GND；地铜包围 | `[官方]` 指南（推荐/须结合叠层） | 候选：D+/D− 短、成对、同层、少过孔；R3/R4 靠 U1 侧（官方“near chip side”）；2 层需标明未受控，或 4 层按板厂阻抗叠层 |
| USB 保护 | E1/E6：电源入口建议 ESD+10µF；E7：USB 二极管在连接器与控制器/充电器之间，尽量靠连接器；D+/D− 低电容；VBUS 器件工作电压 ≥5V；USB-IF 规范正文/具体 TVS 型号未核 | `[官方/厂商应用笔记]` 原则；具体选型 `[OPEN]` | D5 用户决策是否加、加什么；如加，连接器入口先经低电容 TVS/ESD，再经靠近模组的 22Ω 串阻；短地回流；过流保护/外壳地策略另定 |
| LDO 引脚/热 | E3 p2–3：SOT-223 pin1=ADJ/GND、pin2=VOUT、pin3=VIN；θJA=150 ℃/W、PD(max)=600 mW、Tj(max)=125 ℃；p7 Tj=Ta+PD×θJA；大散热片/铜属 VOUT | `[官方]`（该 PDF 来源） | 散热铜/热孔接 VOUT 不接 GND；0.5 A 连续 0.85 W 不可承诺；实际厂商/铜面积/环温/样机实测 OPEN |
| LDO 铜面积 | E4：SOT-223 θJA 随铜面积下降（约 135→107→50 ℃/W for 16/100/2500 mm²）；文章声明是近似 | `[厂商应用笔记]` 封装级 | 用于说明热管理需铜面积/热设计，不把它当 AMS1117 或本板实测；需目标厂商/板厂数据 |
| 2 层受控阻抗 | E5 JLCPCB capabilities：Controlled Impedance 列 4/6/8/10/…/32 layers；2-layer FR4 未列在受控阻抗行 | `[板厂]` 能力页 | 若 90 Ω±10% 要写进验收，选 4 层并核对叠层/阻抗；2 层需向板厂另行确认，不得假设已受控 |
| 标准原文 | E1/E3/E4/E5 均非 IPC 标准全文；未付费读取 IPC-2152/2221/A-600/GB/T 原文 | `[OPEN]` | 本文只引原厂/板厂原文与二手来源；不声称符合某标准条款 |

## 4. 热估算（EST）展开

假设 5 V 标称输入、忽略 quiescent/开关纹波，U2 压差 1.7 V，`P=(5−3.3)×I`，取 E3 θJA=150 ℃/W：

| I (A) | P (W) | Tj@25 ℃ | Tj@40 ℃ | 说明 |
|---:|---:|---:|---:|---|
| 0.10 | 0.170 | 50.5 | 65.5 | 低连续负载；仍留铜/测壳温 |
| 0.20 | 0.340 | 76.0 | 91.0 | 可评估；依赖实际铜面积/环境 |
| 0.345 | 0.5865 | 112.975 | 127.975 | 模组 Wi‑Fi 802.11b TX 峰值 345 mA，@40 ℃ 已超 125 ℃（按该 θJA）；实际平均发射占空比可能更低，但发射时局部热需评估 |
| 0.50 | 0.850 | 152.5 | 167.5 | 超过 Tj(max)/PD(max)，**不能承诺连续** |

注意：

- 该表是“标准 datasheet θJA”的保守/基准推算，不是本板实测；铜面积增大、风道/外壳会改变。实际 PCB 热设计需用目标厂商热阻/铜面积曲线与样机测温；0.85 W 大于 E3 PD(max) 600 mW，且 θJA 150 与 16 mm² 铜基准相关，不可只写“多铺铜即可”。
- E2 p21 的 0.5 A 是“外部电源需能提供”的能力要求，不是“LDO 应长期输出 0.5 A”的承诺。E2 p22 峰值 345 mA 也非平均功耗。
- SOT-223 大焊盘/散热片为 VOUT（E3 p3 pinout）；任何“散热过孔”若接到内/底层 GND 会把 VOUT 短路到 GND。若要用热过孔，必须接 VOUT 铜岛，或在换方案后重新设计。**不要照抄网上“把散热焊盘打过孔到大面积 GND”的说法。**

## 5. 社区/独立文章可补充的经验（详见 web-general.md）

- Hackaday 2024：地平面有缺口时高频回流会绕行，环路变大；完整参考面比“多铺铜”重要。<https://hackaday.com/2024/03/18/proper-routing-makes-for-many-happy-return-paths/>
- EEVblog 2014–2015：2 层板的地平面/分割应谨慎；焊盘内过孔一般避免，但 QFN/LGA 散热/高频有例外（老帖工艺数字需重新确认）。<https://www.eevblog.com/forum/eda/ground-planes-and-analog-ground-on-densely-route-boards/>
- EEVblog 2019：分割的电源平面也会改变高频回流路径；参考平面完整性不只对 GND 有意义。<https://www.eevblog.com/forum/beginners/pcb-split-power-planes/>
- Salvaged Circuitry（约 2019）：同一 Gerber 在不同查看器可能显示不同，交付前用多个查看器+板厂 DFM；丝印要按 1:1 检查；线圈/天线附近铜会影响性能。<https://salvagedcircuitry.com/pcb-business-card.html>
- Stratify Labs 2021（个人 WIP 清单）：泪滴/过孔盖油/板边无铜等是经验项，不是统一硬标准；用于提醒检查项。<https://blog.stratifylabs.co/device/2021-01-05-PCB-Layout-Design-Review-Checklist/>

## 6. 未核实/待确认（与本专项相关）

1. **实际 LCSC C2891839 数据手册版本**：本轮读的是 DigiKey 托管的 AMS1117-3.3 SOT-223 版本（Slkor 页脚）；实际厂家/ESR 要求/热阻可能不同，需按采购料号核原厂文档。
2. **USB-C 入口保护选择**：是否加 ESD/TVS/PTC/防倒灌、具体器件与摆位；当前原理图没有，未授权改图。
3. **USB 90 Ω 实现路径**：若 D2 选 2 层，标准 FR4 受控阻抗未在 JLCPCB 当前能力列表；是否向板厂另确认/改 4 层/接受未受控+实测；R3/R4 摆位和 22 Ω 值未做信号完整性/眼图验证。
4. **LDO 实际平均/峰值负载、5 V 输入范围、最高环境/壳内温度、铜面积**：均未测；`0.85 W@0.5 A` 只是估算，不是热签核。
5. **RF/天线**：官方建议的吞吐/距离实测、外壳材料/净空、最终天线方向均未做；PCB 尚未开始。
6. **标准原文/板厂最终工艺**：IPC/GB 标准未读原文；JLCPCB 能力页是动态厂商自报，不是本板订单回执/DFM 结果。

## 7. 给规划文档的 8 条落地建议

1. 用 E1/E2 的官方 keepout 图先做模组摆放/天线朝向，再决定其他器件；不要把泛 ESP32/其他模组数值直接套到 WROOM-02。
2. D2 先选 2 或 4 层并明确阻抗策略：2 层严格保底层 GND、少线；要 90 Ω 受控优先 4 层+板厂阻抗叠层。
3. 把 U2 的 pin2/散热片=VOUT 写进检查表；任何热过孔/铺铜标 VOUT；热设计前先定实际平均负载，0.5 A 连续不能承诺。
4. 去耦按官方“靠近电源脚 + 地孔近电容地焊盘”落到 C1–C6；C6 100 nF 最近 U1.1；U1 中心 EPAD/3×3 阵列按图 11-1。
5. USB 22 Ω 串阻靠 U1 的 Pin13/14 侧预留（官方 22/33Ω 初始值、靠芯片）；D+/D− 成对短/对称/少换层；2 层写“未受控/待样机”；不做“USB 合规”口头声明。
6. ESD/TVS/PTC 缺失单列为 D5，提交用户决定；不加就写残余风险与测试计划；加就走原理图→BOM→布局全链。
7. 不把裸芯片 RF 50 Ω/晶振/DC-DC/DDR 规则套到本板；同时不因“模组集成”跳过天线净空、模组供电/接地。
8. 一切未实测/未取原厂/板厂确认的数值只写 `[EST]/[OPEN]`，不写成 PASS；验收以 DRC/DFM/热/RF/USB 实测证据为准。
