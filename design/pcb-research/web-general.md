# 通用 PCB 布局布线规范与踩坑研究（ESP32-C3 最小系统板打样前）

> 研究对象：ESP32-C3 最小系统板（USB-C 供电、LDO、Wi-Fi/BLE 模组、低速 IO 排针）的**打样前 PCB 设计规划**。  
> 研究日期：2026-12-20（Asia/Shanghai）。方法：`web_search` 检索 + `web_fetch` 打开原文核对；只做只读联网研究，不调用 EDA、不修改工程。  
> 说明：本文是**设计规划输入**，不是 IPC 标准原文、不是板厂 DFM 签核，也不替代模组 datasheet 与所选板厂的最新规则。文中的数字均标注了来源与适用前提，请勿把不同证据等级混成“绝对标准”。

---

## 1) 一页结论（对当前板最重要的 10 条）

1. **先定板厂与叠层，再把规则写进 DRC。** 以所选板厂**当前** DFM/工艺能力为边界：PCBWay 标准能力自报最小线宽/间距 4mil（0.1mm）、最小钻孔 0.15mm、最小孔环 0.15mm（6mil）[S5]；JLCPCB 自报阻焊坝按油墨与铜厚给出 0.10mm 或 0.13mm 的焊盘间距门槛[S7]。能力极限不是设计目标——Altium 建议对照可靠性等级后“select the more conservative design layout limits”[S2]。本板建议普通低速信号 8–10mil、最小不低于 6mil；3.3V 主电源 ≥25mil（见 §3.2–§3.3）。
2. **布局顺序：机械/接口 → 模组/天线 → 电源入口与 LDO → 去耦 → 低速 IO。** 先锁定 USB-C、模组天线、排针等有结构约束的件，再放 LDO、去耦和其余小件；大件/模组尽量居中或靠近相关接口，减少飞线交叉与换层[S2]。
3. **天线是这块模组板的第一约束。** 优先让模组 PCB 天线伸出底板外，或让天线馈点尽量靠近板边；若不能伸出，天线两侧及下方挖空/禁铺铜、禁走线；成品外壳内各方向建议至少 15mm 净空；天线净空区**之外**、靠近模组地焊盘处铺地并打密集地过孔[S1 §Module Positioning]。USB-C、LDO、排针、UART 等远离天线[S1 §RF]。
4. **地：完整地平面优先，不随意分割。** 2 层板底层尽量保持连续 GND；模组、射频、晶振下方不要有断口；信号不跨分割，关键信号换层时旁边加回流地过孔[S1][S2][S9][S10][S11]。只有明确知道分割理由并分析过回流路径时才分割模拟/数字地；本板（数字 + Wi-Fi/BLE 模组 + LDO）不需要分割地。
5. **电源与去耦：先粗短，再谈细节。** 主 3.3V 走线 ≥25mil、其他电源建议 10mil（Espressif 芯片级参考设计）；USB VBUS → ESD → LDO → 模组 VBAT/3V3 的路径短而宽，不要菊花链[S1][S2]。10µF Bulk + 0.1µF/1µF 高频电容靠近模组电源脚，地过孔紧贴电容地焊盘以缩短回流[S1][S4]。LDO 输入/输出电容按 datasheet 靠近对应引脚；若模组底部有 EPAD/散热焊盘，按原厂建议做方形网格钢网 + 间隙地过孔并大面积接地[S1]。
6. **过孔：关键网络少换层、短而多；普通 SMD 焊盘内尽量不打孔。** USB 差分换层时在每个换层点成对加地回流过孔；RF 走线不打孔；晶振时钟线不打孔[S1]。焊盘内过孔一般避免（吸锡/焊接良率），QFN/LGA 散热/高频是例外，可用 ≤8mil 小孔或填充/塞孔/盖帽工艺[S10][S4]。
7. **可制造性：阻焊桥、丝印、热焊盘、立碑都要按工艺判断。** 细间距 USB-C/模组焊盘要查阻焊坝（绿油约 0.10mm 或 PCBWay 绿油 3mil 级别）[S7][S6]；丝印最小宽 0.15mm、高 0.8mm 且不压焊盘[S5]；通孔大铜面在波峰/手工焊时考虑热焊盘，SMD 回流焊通常不需要为立碑加；0201/0402/0603 最易立碑，需平衡焊盘/钢网/回流[S2][S8]。
8. **泪滴、过孔盖油、板边 1mm 无铜等属于工程经验项，不是硬标准。** Stratify Labs 的 MCU 板复查清单列了“Add teardrops”“Tent all vias”“Leave 1mm of no copper on edges of board”[S13]；Salvaged Circuitry 从某板厂得到 0.4mm 边到线、0.3mm 最小孔的经验值[S12]。这些应作为保守起点并与板厂确认，不宜写成绝对规则。
9. **“飞线全连 / DRC 0”只是入场券，不是完成。** DRC 只检查你编码进去的规则。Espressif 列出的典型失效包括：发包时电压纹波很小但 RF TX 差（晶振布局/干扰引起）、TX 正常但 RX 灵敏度低（天线受外部耦合、晶振谐波、UART 穿越 RF）[S1 §Typical Layout Problems]。Altium 也建议 ERC/DRC 无错后逐网对照原理图检查[S2]。
10. **最终验收清单：** ① 原理图/网表逐网对照；② 地平面连续性与回流路径目检；③ 天线净空与模组位置；④ 电源回路与去耦地过孔；⑤ USB 差分与回流地过孔（若使用原生 USB）；⑥ 丝印可读、极性/1 脚、版本/日期；⑦ 3D 干涉与封装核对；⑧ Gerber/钻孔在至少两种查看器及板厂 DFM 中复核；⑨ 实板 RF 吞吐/距离测试[S1][S2][S12][S13]。

### 1.1 本板建议起始约束速查（工程建议，非规范原文；落地前按模组 datasheet 与目标板厂确认）

| 项目 | 建议起始值 | 依据/备注 |
|---|---|---|
| 叠层 | 2 层优先打样；若 RF 性能/布线密度需要再上 4 层（L1 信号 / L2 GND / L3 电源 / L4 少量信号） | [S1] 推荐 4 层但明确 2 层也可用；2 层必须保完整 GND 参考 |
| 低速 IO/普通信号 | 8–10mil 线宽；最小 6mil；间距 ≥6mil，尽量 8mil | [S2] 10mil 常用；[S12] 6mil 是低成本经验；[S5] 4mil 是板厂极限而非目标 |
| 电源 | 3.3V 主线 ≥25mil；VBUS ≥25mil；其他电源 ≥10mil；换层至少 2 个过孔 | [S1 §Power Supply]；具体按实际电流与温升复核 |
| 过孔 | 信号 0.3mm 钻孔 / 焊盘 0.6–0.7mm；电源 0.4mm 钻孔 / 焊盘 0.8mm 或双孔并联 | [S5] 最小钻孔 0.15mm、最小孔环 0.15mm；上述尺寸为按孔环推算的工程建议，待板厂确认 |
| 板边净空 | 铜到板边 ≥1mm（保守） | [S13] 个人清单；[S12] 某板厂 0.4mm 是 V-cut 经验值；以板厂为准 |
| 阻焊/丝印 | 优先绿色阻焊；丝印字高 ≥0.8mm、线宽 ≥0.15mm；位号不压焊盘 | [S5][S7]；黑/白/哑光油墨阻焊坝能力更弱 |
| 天线净空 | 按模组 datasheet 的 keepout；净空区所有层无铜、无走线、无器件；外壳内建议 ≥15mm 净空 | [S1 §Module Positioning]；最终以模组官方集成指南/datasheet 为准 |
| 去耦 | 模组电源脚旁 10µF + 0.1µF（或按 datasheet）；地过孔紧贴电容地焊盘 | [S1][S4] |

---

## 2) 来源清单

> 共 **13 个可打开页面**，来自 **9 个机构/站点**；其中社区/独立博客 **5 个页面**（S9–S13，覆盖 Hackaday、EEVblog、Salvaged Circuitry、Stratify Labs），官方/厂商/技术文章 **8 个页面**（S1–S8）。  
> 类型说明：“官方”指原厂设计指南；“厂商能力”指板厂自报工艺能力；“厂商技术文章/博客”指 Altium、Sierra Circuits、JLCPCB 等的技术内容（不是标准原文）；“社区/博客”指论坛、独立工程师博客或工程清单。

| 编号 | 标题 / 机构 / 作者 | 日期（可核情况） | URL | 来源类型 |
|---|---|---|---|---|
| S1 | [PCB Layout Design — ESP32-C3 Hardware Design Guidelines](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c3/pcb-layout-design.html) / Espressif Systems | 页面页脚 © 2023–2026；未单列发布日期 | [docs.espressif.com/.../pcb-layout-design.html](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c3/pcb-layout-design.html) | 官方（原厂硬件设计指南） |
| S2 | [Top 5 PCB Design Layout Guidelines You Need to Know](https://resources.altium.com/p/pcb-layout-guidelines) / Zachariah Peterson, Altium Resources | Created: February 21, 2017；Updated: December 1, 2025 | [resources.altium.com/p/pcb-layout-guidelines](https://resources.altium.com/p/pcb-layout-guidelines) | 厂商技术文章/博客 |
| S3 | [PCB Trace Width vs. Current Table for High Power Designs](https://resources.altium.com/p/pcb-trace-width-vs-current-table-high-voltage-design) / Zachariah Peterson, Altium Resources | Created: December 1, 2019；Updated: June 27, 2025 | [resources.altium.com/p/pcb-trace-width-vs-current-table-high-voltage-design](https://resources.altium.com/p/pcb-trace-width-vs-current-table-high-voltage-design) | 厂商技术文章（转述 IPC-2152） |
| S4 | [Decoupling Capacitor Placement Guidelines Every PCB Designer Should Know](https://www.protoexpress.com/blog/decoupling-capacitor-placement-guidelines-pcb-design/) / Mohamed Faheemuddin；Reviewed by Abhishek Chari, Sierra Circuits | October 7, 2025 | [protoexpress.com/blog/decoupling-capacitor-placement-guidelines-pcb-design/](https://www.protoexpress.com/blog/decoupling-capacitor-placement-guidelines-pcb-design/) | 厂商技术文章 |
| S5 | [PCB Capabilities](https://www.pcbway.com/capabilities.html) / PCBWay | 页面未标日期（动态能力页） | [pcbway.com/capabilities.html](https://www.pcbway.com/capabilities.html) | 厂商能力页（自报） |
| S6 | [Advanced High-quality PCB Capabilities](https://www.pcbway.com/advanced-pcb-capabilities.html) / PCBWay | 页面未标日期；表头路线图为 2016 / 2017 / 2018，可能为历史页面 | [pcbway.com/advanced-pcb-capabilities.html](https://www.pcbway.com/advanced-pcb-capabilities.html) | 厂商能力页（自报，高阶工艺） |
| S7 | [Avoid PCB Assembly Failures: Mastering Solder Mask Expansion Rules and Best Practices](https://jlcpcb.com/blog/pcb-solder-mask-expansion-guide) / JLCPCB | Published: Feb 11, 2026；Updated: Nov 17, 2026 | [jlcpcb.com/blog/pcb-solder-mask-expansion-guide](https://jlcpcb.com/blog/pcb-solder-mask-expansion-guide) | 厂商技术博客 |
| S8 | [What Is Tombstoning? A Practical Guide to Causes, Reflow Risks, Prevention, and Rework](https://jlcpcb.com/blog/pcb-tombstone) / JLCPCB | Published: Apr 07, 2026；Updated: Nov 21, 2026 | [jlcpcb.com/blog/pcb-tombstone](https://jlcpcb.com/blog/pcb-tombstone) | 厂商技术博客 |
| S9 | [Proper Routing Makes For Many Happy Return Paths](https://hackaday.com/2024/03/18/proper-routing-makes-for-many-happy-return-paths/) / Dan Maloney, Hackaday（转述 Kristof Mulier 的文章，并含读者评论） | March 18, 2024 | [hackaday.com/2024/03/18/proper-routing-makes-for-many-happy-return-paths/](https://hackaday.com/2024/03/18/proper-routing-makes-for-many-happy-return-paths/) | 社区/技术博客（含评论区争议） |
| S10 | [Ground planes and analog ground on densely route boards...](https://www.eevblog.com/forum/eda/ground-planes-and-analog-ground-on-densely-route-boards/) / EEVblog Forum，主题发起人 mb300sd 等 | 2014-12-26 至 2015-01-06（老帖） | [eevblog.com/forum/eda/ground-planes-and-analog-ground-on-densely-route-boards/](https://www.eevblog.com/forum/eda/ground-planes-and-analog-ground-on-densely-route-boards/) | 社区论坛（多位工程师回复） |
| S11 | [PCB Split Power Planes](https://www.eevblog.com/forum/beginners/pcb-split-power-planes/) / EEVblog Forum，Melon 提问，chagli 回复 | 2019-11-07 / 2019-11-09 | [eevblog.com/forum/beginners/pcb-split-power-planes/](https://www.eevblog.com/forum/beginners/pcb-split-power-planes/) | 社区论坛（仅 1 条回复） |
| S12 | [PCB Business Card](https://salvagedcircuitry.com/pcb-business-card.html) / Anthony Kouttron, Salvaged Circuitry | 页面未标日期；文中提及 KiCad 5.0、照片文件名含 2019-10-24，推断约 2019 年，未核实 | [salvagedcircuitry.com/pcb-business-card.html](https://salvagedcircuitry.com/pcb-business-card.html) | 独立硬件工程师博客（项目复盘） |
| S13 | [PCB Layout Review Checklist](https://blog.stratifylabs.co/device/2021-01-05-PCB-Layout-Design-Review-Checklist/) / Stratify Labs | Posted on 2021-01-05；作者自述“Warning. This is a work in progress.” | [blog.stratifylabs.co/device/2021-01-05-PCB-Layout-Design-Review-Checklist/](https://blog.stratifylabs.co/device/2021-01-05-PCB-Layout-Design-Review-Checklist/) | 独立工程博客 / 个人复查清单 |

### 证据等级定义（后文表格使用）

| 证据等级 | 含义 | 使用方式 |
|---|---|---|
| 官方规范 / 原厂设计指南 | 芯片/模组原厂发布的硬件设计指南，针对其器件；不是 IPC 标准 | 作为本板最高优先级技术依据，但仍以模组 datasheet 为准 |
| 厂商能力（自报） | 板厂公开的能力页/技术博客，未独立验证；随层数、铜厚、油墨、工艺变化 | 作为“可制造边界”和询价/DFM 输入，不当作设计目标 |
| 厂商技术文章 | Altium、Sierra Circuits 等工程技术文章，含原理解释与营销内容；可能转述 IPC 标准 | 用于理解规则来源；引用标准数值时标明“转述，未读标准原文” |
| 工程经验 | 独立工程师/团队的公开清单或项目复盘；可复用但非统计结论 | 作为保守起点、检查项；需按本板工艺确认 |
| 社区个案 | 论坛/评论区个人经验或观点；样本小，可能有分歧 | 用于发现问题与反例；不单独作为硬规则 |

---

## 3) 主题规则表

### 3.0 推荐工作流（由多源归纳，非任一原文逐字规定）

| 步骤 | 做什么 | 主要依据 | 本板落点 |
|---|---|---|---|
| 1. 规则先行 | 向板厂索取当前能力/叠层/阻抗规则；对照可靠性等级取更保守值，写入 DRC | [S2] §#1；[S5]–[S7] | 锁定 2 层或 4 层、铜厚、阻焊颜色、线宽/间距/过孔/阻焊桥规则 |
| 2. 元件摆放 | 先放结构件/连接器 → 大 IC/模组 → 其余；按功能分组，减少飞线交叉与换层 | [S2] §#2、§#4；[S13] | USB-C 靠板边、模组天线靠板边/伸出、排针靠板边、LDO 靠 USB 与模组电源脚 |
| 3. 关键回路 | 先看电源输入→ESD→LDO→去耦→模组；USB 差分；天线/晶振等敏感区 | [S1] §Power Supply/§USB/§RF/§Crystal；[S4] | 先画 VBUS/3.3V/GND 回路，再放去耦电容；天线区先定 keepout |
| 4. 参考面与扇孔 | 定叠层与地平面；关键地焊盘/EPAD 打孔；关键信号少换层 | [S1] §General Principles/§Power Supply；[S2] §#3 | 2 层：底层完整 GND；4 层：L2 完整 GND；模组 EPAD 地过孔阵列；USB 换层加回流地过孔 |
| 5. 关键网络 | 电源加宽；USB 差分/RF 按阻抗；时钟/UART 短且远离干扰 | [S1] §USB/§RF/§UART；[S3] | 3.3V 主线 ≥25mil；USB 若用 D+/D- 按 90Ω±10%；低速 IO 8–10mil |
| 6. 电源/地铺铜 | 铺铜前先确认回流；大铜面连接按焊接工艺决定热焊盘；不切碎地 | [S1] §Power Supply；[S2] §#3、§#4 | 底层 GND 不被长线切碎；排针通孔地脚按需热焊盘；去耦地焊盘优先短回流 |
| 7. 清理与可装配 | 丝印可读、极性/1 脚、版本；3D 干涉；泪滴可选；封装核对 | [S12]；[S13] | 位号字高 ≥0.8mm；导出 3D 检查 USB-C/模组/排针；核对封装与 datasheet |
| 8. 验证与交付 | DRC/ERC 逐网复核 → 多查看器 Gerber → 板厂 DFM → 实板 RF/功能测试 | [S2] §#5；[S1] §Typical Layout Problems；[S12] | 不只跑 DRC 0；按 §1.10 清单逐项留证 |

### 3.1 流程与验证类规则

| 规则/数字 | 来源编号 + 定位 | 适用范围与前提 | 证据等级 | 对当前板如何采用/验证 |
|---|---|---|---|---|
| 先向板厂确认能力，对照可靠性标准后取更保守的设计规则 | [S2] §#1（“select the more conservative design layout limits”） | 新板开始布局前；需同时考虑 Class 2/3 等可靠性要求 | 厂商技术文章 / 工程建议 | 向目标板厂确认 2 层/4 层、1oz 铜、绿油、最小线宽/间距/过孔/阻焊桥；写入 DRC 后按最保守值执行 |
| 摆放顺序：必须固定的结构件/连接器 → 大 IC/模组 → 其余；SMD 尽量同面；通过旋转/分组减少飞线交叉 | [S2] §#2、§#4 | 通用布局；与结构、装配成本、返修相关 | 厂商技术文章 / 工程经验 | 先锁 USB-C、模组、排针；LDO 靠近 USB 与模组电源脚；去耦围绕模组电源脚；模拟/射频与数字分区摆放但保持完整地 |
| 飞线全连/DRC 0 不等于完成；ERC/DRC 后逐网对照原理图检查 | [S2] §#5（“check the routing of every signal ... one wire at a time”）；[S1] §Typical Layout Problems | DRC 只验证已编码约束；不验证回流、RF、热、DFM、装配 | 厂商技术文章 + 原厂失效分析 | 验收必须加：逐网对照、地平面目检、天线净空、3D、Gerber/DFM；详见 §1.10 |
| 铺铜/地平面不是自动回流路径；高频回流趋向信号线下方最小电感路径，槽、孔、断口会迫使绕行、增大环路 | [S9] 正文 + 评论；[S13] 清单（“Minimize breaks in ground plane ... No traces on ground plane breaks”） | 高速/射频/时钟敏感；低频回流更偏向电阻最小路径 | 社区技术博客 / 工程经验（含读者争议） | 2 层板底层连续地；信号不跨分割；关键信号换层加地回流过孔；不盲目“手动布所有回流”（见 §5） |
| 不要一刀切“模拟地/数字地必须分开”；现代混合信号板优先完整地平面，按功能分区摆放 | [S2] §#4（“not a valid design choice in modern board designs”）；[S10] 回复 #2、#7 | 混合信号；例外是确有明确理由并经回流分析的分割 | 厂商技术文章 + 社区经验 | 本板只有数字/RF 模组与 LDO，不分割地；未来若加模拟传感器，先做回流分析再决定 |
| 板边净空、过孔盖油、泪滴等经验值需按产品/工艺确认 | [S12]；[S13] | 低层数、低成本打样；与板厂工艺、拼版方式、装配方式强相关 | 独立博客 / 工程清单 | 板边 1mm 无铜作为保守起点；泪滴可选；过孔盖油/塞孔按板厂与散热/测试需要决定 |

### 3.2 板厂能力与可制造数字（线宽、间距、过孔、板边、阻焊桥、丝印）

| 规则/数字 | 来源编号 + 定位 | 适用范围与前提 | 证据等级 | 对当前板如何采用/验证 |
|---|---|---|---|---|
| 标准最小线宽 4mil/0.1mm；最小间距 4mil/0.1mm；最小钻孔 0.15mm；最小孔环 0.15mm（6mil） | [S5] 标准能力表（“Min manufacturable trace is 4mil(0.1mm)”；“Min width for Annular Ring is 0.15mm(6mil)”） | PCBWay 标准 PCB，自报；受层数、铜厚、工艺影响 | 厂商能力（自报） | 不按极限设计。本板普通信号 8–10mil、最小 6mil；电源 20–25mil。若用 0.3mm 钻孔，按 0.15mm 最小孔环推算焊盘直径至少 0.6mm，实际建议 0.6–0.7mm 并向板厂确认 |
| 焊盘到线（pad-to-trace）净距：所读板厂页只给统一最小铜间距，未单列 pad-to-trace 数值 | [S5] 标准能力表；[S7] 阻焊扩展/阻焊坝 | 最小铜间距通常适用于不同网络的所有铜特征；阻焊桥另有规则 | 厂商能力（自报）/ 待确认 | 暂按“不同网络铜间距 ≥6mil”统一约束（含焊盘到线）；下单前用板厂 DFM 确认是否有单独的焊盘到线/孔到线规则 |
| 丝印最小线宽 0.15mm；最小字高 0.8mm；宽高比约 1:5 | [S5] 标准能力表（“Characters of less than 0.15mm wide ...”；“less than 0.8mm high ...”） | 丝印字符可识别性；与油墨/工艺有关 | 厂商能力（自报） | 位号字高 ≥0.8mm、线宽 ≥0.15mm；不压焊盘/过孔；USB-C、模组密集区可用引出标注；空白处放版本/日期 |
| 阻焊扩展：标准 SMD 焊盘每边 0.05–0.075mm；LDI 多层可 1:1（0mm）；阻焊坝：焊盘间距 ≥0.10mm（标准油墨）或 ≥0.13mm（黑/白/哑光油墨，1oz 铜） | [S7] Key Takeaways（“Keep pad spacing ≥ 0.10 mm (standard inks) or ≥ 0.13 mm (black, white, or matte inks, 1 oz copper)”） | JLCPCB 自家工艺；随油墨、铜厚、层数变化；原文为 vendor blog | 厂商能力 / 技术博客（自报） | 本板优先绿色阻焊；USB-C（0.5mm pitch）与模组细间距焊盘必须跑 DFM 查阻焊桥；不用黑/白/哑光油墨，除非确认 ≥0.13mm 门槛 |
| 先进能力：最小线宽可到 2–3mil；孔环 3mil；IC 焊盘间距 8mil 才能保阻焊桥；绿油最小阻焊桥 3mil、黑油 4mil | [S6] 2016–2018 路线图表（“Min. distance between the IC pads can keep SM bridge” 8mil；“Min. SM bridge for green soldermask” 3mil；“Min. SM bridge for black soldermask” 4mil） | PCBWay 先进/高阶能力，不是标准 2 层板；页面无日期，可能过时 | 厂商能力（自报，历史页面） | 不用于本板普通打样；仅用于理解“能力极限”与“阻焊桥”是两回事：IC 焊盘间距要求（8mil）与最小阻焊桥宽度（3/4mil）不是同一指标；本板走标准工艺并 DFM 验证 |
| 板边净空：某板厂 V-cut 边到线 0.4mm；铣边需 2mm 间距；Stratify 清单建议板边 1mm 无铜 | [S12]（“For one board house, they specify 0.4mm from edge to trace.”）；[S13]（“Leave 1mm of no copper on edges of board”） | 不同板厂/拼版方式不同；非统一标准 | 独立博客 / 工程经验 | 本板单片打样建议铜到板边 ≥1mm（保守）；若拼版/V-cut，按板厂拼版规则确认；USB-C 外壳/排针靠边按机械图 |
| 拼版：铣边最小间距 1.6mm；V-score 间距 0；Salvaged Circuitry 说铣边需 2mm 间距 | [S5] 标准能力表；[S12] | 不同板厂规则不同；[S5] 自报，[S12] 经验 | 厂商能力 + 工程经验 | 本板若只打样单片，不需要拼版；若拼版，以板厂规则为准，不把 1.6mm 或 2mm 当绝对标准 |
| 丝印重叠/封装重叠会造成误读；用 3D 渲染按实际比例检查可读性 | [S12] | 任何带丝印的板；小尺寸/密集板尤其重要 | 独立博客经验 | 用 3D 查看器检查位号、极性、1 脚；导出前逐层检查丝印是否压焊盘/被焊盘截断 |
| Gerber 在不同查看器可能显示不同；交付前用多查看器 + 板厂 DFM 交叉验证 | [S12]（某板厂在线查看器把圆弧走线显示为自交，其他查看器正常） | 交付前；某板厂工具显示问题，不代表文件一定错，但说明单一工具不足 | 独立博客个案 | 导出后用至少两种查看器 + 板厂 DFM；逐层开启检查（钻孔/阻焊/铜层/板框）；本板虽简单也要做 |

### 3.3 线宽与载流（区分 IPC 公式/厂商能力/工程经验）

| 规则/数字 | 来源编号 + 定位 | 适用范围与前提 | 证据等级 | 对当前板如何采用/验证 |
|---|---|---|---|---|
| IPC-2152 示例表（1oz 铜、FR4、10°C 温升）：1A→10mil；2A→30mil；3A→50mil；4A→80mil；5A→110mil；6A→150mil；7A→180mil；8A→220mil；9A→260mil；10A→300mil | [S3] 表格 “Example IPC-2152 Table: 1 oz./sq. ft. Copper/10 °C Temperature Rise” | FR4、1oz、10°C 温升；文章称 IPC-2152 是 sizing 的推荐起点；nomograph 示例明确为内层，外层不同；铜厚/基材/环境会变 | 厂商技术文章转述 IPC-2152（未读标准原文） | 本板电流小（USB 5V/LDO 3.3V、模组峰值），不按 10A 表设计；若未来改大电流（加热/电机），按实际电流、铜厚、温升用 IPC-2152 计算并留余量 |
| 典型目标温升 10–20°C；IPC-2221 与 IPC-2152 都存在，不要混用 | [S3] 正文（“A typical operational goal is to keep the conductor temperature rise in your board within 10-20 °C.”；“Note that the graph shown below is defined for internal traces only.”） | 载流设计；文章称 IPC-2152 更推荐作为起点；IPC-2221 曲线仍被许多计算器使用 | 厂商技术文章（标准为二手） | 若使用在线计算器，记录用的是 IPC-2152 还是 IPC-2221、铜厚、允许温升、内/外层；本板低功耗优先短粗，不依赖计算器极限值 |
| 低电流信号 10mil 是常用经验值；>0.3A 可能需要更宽；100mil 可带 5–10A（粗略经验） | [S2] §#3（“100 mils is fine for 5 to 10 A”；“more than 0.3 A may need to be wider”） | 低电流数字/模拟信号；大电流说法是粗略经验，与 [S3] 的 IPC-2152 表有冲突（见 §5） | 厂商技术文章 / 工程经验值 | 本板低速 IO 8–10mil；3.3V 主线 ≥25mil、其他电源 ≥10mil（[S1]）；不采用“100mil=5–10A”作为本板依据 |
| 主电源 ≥25mil；VDD3P3 ≥20mil；其他电源建议 10mil；主电源换层至少 2 个过孔 | [S1] §Power Supply（“The width of the main power traces should be no less than 25 mil. The width of VDD3P3 power traces should be no less than 20 mil. The recommended width of other power traces is 10 mil.”；“There should be at least two vias if the main power traces need to cross layers.”） | ESP32-C3 芯片级参考设计（4 层为主）；模块底板可借鉴，但以模组 datasheet 为准 | 原厂官方设计指南 | 本板 3.3V 主线取 ≥25mil；LDO 到模组 VBAT/3V3 短而宽；USB VBUS 取 ≥25mil；电源换层用 ≥2 个过孔或按载流计算 |
| 2 层板：顶层走信号/元件，底层尽量只作完整 GND 参考、少走线；电源尽量走顶层、尽量少换到底层。4 层推荐 L1 信号 / L2 GND / L3 电源 / L4 少量信号 | [S1] §General Principles / §Two-Layer PCB Design（“ensure to provide a continuous reference ground for the chip, RF, and crystal oscillator”；“Vias to the bottom layer should only be used when absolutely necessary.”） | ESP32-C3 芯片级参考；4 层优先；2 层可用但需完整 GND 参考 | 原厂官方设计指南 | 本板若 2 层：顶层走电源/信号，底层尽量完整 GND；模组/天线区按净空。若 4 层：按 L1/L2 GND/L3 电源/L4 信号；最终按成本与 RF 需求定 |
| 铜厚、线宽、过孔共同决定载流；过孔载流需另算 | [S3]；[S1] | 大电流/电源换层；本报告未读 IPC-2152 过孔部分 | 厂商技术文章 / 官方指南 | 本板电源过孔用 ≥2 个并联；具体过孔载流用板厂/在线工具复核（未验证） |

### 3.4 地、去耦、过孔与关键网络

| 规则/数字 | 来源编号 + 定位 | 适用范围与前提 | 证据等级 | 对当前板如何采用/验证 |
|---|---|---|---|---|
| 完整 GND；不在 GND 上开槽；信号不跨分割 | [S2] §#4；[S1] §General Principles；[S13] 清单 | 通用；高速/射频/时钟更敏感；分割仅在明确理由时 | 厂商技术文章 + 官方指南 + 工程经验 | 本板底层 GND 尽量完整；若顶层铺 GND，避免被走线切碎；不在模组下方/天线区随意开槽 |
| 去耦电容尽量靠近 IC 电源脚，最小化回路电感；小容量高频电容近 IC，大容量 Bulk 近电源入口 | [S4] 正文（“Capacitors should be placed as close as possible to IC power pins, with minimal loop inductance”；“Prioritize smaller packages (0201, 0402) for low-power ICs to minimize inductance.”） | 通用 PDN 设计；具体容值/数量按 IC datasheet；高速/高电流更敏感 | 厂商技术文章 | 模组电源脚旁放 10µF + 0.1µF（或按模组 datasheet）；LDO 输入/输出按 datasheet；不把电容放到板子另一端 |
| 电容地焊盘旁加地过孔，缩短回流路径 | [S1] §Power Supply（“Ground vias should be added close to the capacitor’s ground pad to ensure a short return path.”） | ESP32-C3 官方布局建议；通用 | 原厂官方设计指南 | 每个去耦电容地端就近打地过孔（至少 1 个，空间允许 2 个）；与底层 GND 短接 |
| 芯片底部地焊盘至少 9 个地过孔；地焊盘/周围器件地焊盘直接连铜皮而非细走线 | [S1] §Power Supply（“The ground pad at the bottom of the chip should be connected to the ground plane through at least nine ground vias.”；“...make full contact with the ground copper pour rather than being connected via traces.”） | ESP32-C3 芯片级；模组 EPAD 按模组 datasheet/参考设计 | 原厂官方设计指南 | 若模组底部有 EPAD/多地焊盘，按 datasheet 布置地过孔阵列并直接接大面积地铜；不要用细线“串”地 |
| 模组 EPAD：方形网格钢网开孔，间隙盖锡膏，间隙中打地过孔，减少漏锡/焊接问题；EPAD 用宽线/大面积铜接地 | [S1] §Power Supply（EPAD paragraph） | 模组底部 EPAD 焊接；具体按模组 datasheet 与 PCBA 厂钢网建议 | 原厂官方设计指南 | 若模组有 EPAD，按此做网格钢网 + 地过孔；若模组无 EPAD 则跳过；与 PCBA 厂确认钢网开口 |
| 小封装电感低（0201/0402）但立碑风险更高；需权衡 | [S4]；[S8] Key Takeaways | 高频去耦 vs 装配良率；板厂/PCBA 工艺能力 | 厂商技术文章 + 厂商博客 | 本板优先 0402/0603（手工可焊）；射频匹配 0201 只在模组参考设计明确要求时用；不为“电感小”盲目选 0201 |
| 焊盘内过孔一般避免（吸锡/良率）；QFN/LGA 散热/高频例外；≤8mil 小孔或填充/塞孔/盖帽可按需使用 | [S10] 回复 #8–#12（“Vias 8 mil or under are generally considered small enough not to be likely to wick solder.”；“generally recommended against, but has important exceptions.”）；[S4]（via-in-pad for BGA decoupling） | 通孔/回流/手工焊工艺不同；现代填充/塞孔工艺可改变结论；需问板厂 | 社区经验 + 厂商技术文章 | 本板普通 SMD 焊盘不打孔；去耦地过孔放在焊盘旁；若用 EPAD，按 [S1] 网格地过孔；需要盘中孔时先确认板厂支持塞孔/盖帽 |
| USB 差分 90Ω±10%，并行等长，尽量少换层；换层成对加地回流过孔；连续参考层（推荐 GND）；地铜包围 | [S1] §USB（“Maintain a differential pair impedance of 90 Ω with a tolerance of ±10%.”；“If vias are necessary, add a pair of ground return vias at each transition point.”） | 使用 ESP32-C3 原生 USB 数据线时；若 USB-C 仅取电则无需差分线 | 原厂官方设计指南 | 先确认原理图是否使用 USB D+/D-；若使用，按 90Ω 差分规则并在连接器入口按参考设计放 ESD/串阻；若只取电，VBUS/GND/CC 走粗短 |
| RF 走线 50Ω、同宽不分支、外层无过孔、135°或圆弧、周围密集地过孔、邻层完整地、不在 RF 下方走线 | [S1] §RF | 芯片级 RF 引脚到天线；若用模组且天线已集成，则 RF 匹配在模组内，底板重点是天线净空 | 原厂官方设计指南 | 本板用模组：不布 RF 走线，直接按 [S1] 模组天线净空规则；若用芯片级方案，按 RF 节执行 |
| 晶振：时钟输入/输出线不打孔；晶振周围地铜包围、远离干扰；不在晶振下方走高频数字线 | [S1] §Crystal | 芯片级外置晶振；模组内部晶振不适用 | 原厂官方设计指南 | 本板用模组：跳过外置晶振布线；但仍避免在模组下方/天线附近走高频线 |
| UART/低速 IO：U0TXD 串阻靠近芯片并远离晶振；UART 顶层走线尽量短，地铜 + 地过孔包围；低速 IO 远离天线 | [S1] §UART / §RF | ESP32-C3 芯片级 UART；本板排针引出低速 IO 可借鉴 | 原厂官方设计指南 | 排针走线 8–10mil，远离天线与 USB 差分；若引 UART，串阻靠近模组、远离天线；低速 IO 不要求阻抗/等长 |
| 2 层板顶层/底层走线尽量正交；4 层以上用参考平面隔开信号层 | [S2] §#3（2 层板“horizontal ... one side ... vertically on the opposite side”） | 2 层板无完整参考层时减少平行长距离耦合；4 层及以上优先参考平面 | 厂商技术文章 / 工程经验 | 本板 2 层时顶层/底层走线方向尽量正交，底层少走长线，保持地连续；不要为“好看”在底层长距离平行走线 |

### 3.5 热焊盘、立碑、泪滴、丝印与可装配

| 规则/数字 | 来源编号 + 定位 | 适用范围与前提 | 证据等级 | 对当前板如何采用/验证 |
|---|---|---|---|---|
| 热焊盘（thermal relief）：通孔焊盘直接连大铜面会散热过快，波峰焊/手工焊可能冷焊；热焊盘可减缓散热；SMD 回流焊立碑风险较低；手工焊膏 + 热风枪可能需要热焊盘 | [S2] §#3 “Thermal Relief Connections to Planes” / “What About Thermals on Copper Pours?”（“This advice is often overgeneralized.”） | 与焊接工艺、铜面大小有关；不是所有过孔/焊盘都要加；Altium 建议请板厂评审 | 厂商技术文章 / 工程经验 | 本板排针/通孔地脚若连大铜面，考虑热焊盘（十字连接）；去耦电容地焊盘优先短回流，是否热焊盘按焊接方式定；请板厂/PCBA 厂确认 |
| 立碑：小两端器件回流时一端翘起；根因是两端润湿力不平衡（焊盘温度、锡膏量、焊盘几何、热容差异）；0201/0402/0603 风险最高；预防靠对称焊盘、等锡膏、优化回流 | [S8] Key Takeaways（“Unequal solder wetting forces act on the two terminals, often due to differences in pad temperature, solder-paste volume, pad geometry, or thermal mass.”）；[S2] | SMT 回流焊；手焊/波峰焊机制不同；具体按 PCBA 厂工艺 | 厂商技术博客（转述行业知识） | 本板优先 0603/0805；若用 0402，检查两焊盘连接铜面积/热容是否对称；按 PCBA 厂钢网/回流建议；手工焊注意热焊盘 |
| 泪滴：加在走线与焊盘/过孔连接处，可缓解钻孔偏移/机械应力；属可选 DFM 增强，不是所有板厂强制 | [S13] 清单（“Add teardrops”） | 低密度板收益有限；高密度板可能挤占间距；若加，需重新 DRC | 工程经验（个人清单） | 本板可选：空间足够时可在排针/连接器焊盘加小泪滴；加后重新跑间距/阻焊桥检查；不把加泪滴当必做项 |
| 丝印：最小宽 0.15mm、高 0.8mm；位号清晰、极性/1 脚标识、版本/日期；不压焊盘/过孔；重叠会导致误读 | [S5]；[S12]；[S13] | 可制造性 + 可装配/可维修；不同板厂能力略有差异 | 厂商能力 + 独立博客经验 | 位号字高 ≥0.8mm；USB-C/模组密集区可引出标注；板面空白处放版本/日期；3D 检查可读性 |
| 封装核对：新封装尺寸/引脚顺序对照 datasheet；导出 3D 模型检查机械干涉；连接器靠板边 | [S13] 清单（“Review new footprint sizes and pinout against the datasheet”；“Export 3D model and check for interferences”）；[S12] | 首板打样前必做；3D 模型可能不含精确机械公差 | 工程经验 | 本板核对 USB-C、LDO、模组、排针封装；导出 3D 检查 USB-C 插头/外壳、排针间距、模组天线方向；与结构件/外壳确认 |
| 拼版/分板：V-cut 与铣边对板边净空要求不同；分板应力可能损伤靠近板边的陶瓷电容 | [S5]；[S12] | 量产/拼版；本板单片打样可跳过 | 厂商能力 + 工程经验 | 若只打样单片，不拼版；若拼版，V-cut 边到铜 ≥0.4mm 只是某板厂数字，需确认；靠近板边的 MLCC 尽量旋转/远离分板线 |

---

## 4) 社区踩坑案例（现象 → 根因 → 可复用教训）

> 以下 S9–S13 为社区/独立博客案例；另附 Espressif 原厂典型失效分析，因为它与本板（模组/RF）最直接相关，但它属于官方失效分析，不是社区帖。

### 案例 A（原厂典型失效，非社区）：电源纹波很小但 RF TX 差 / TX 正常但 RX 灵敏度低

- **现象：** ESP32-C3 发包时电压纹波很小，但 RF TX 性能差；或 TX 正常但 RX 灵敏度低[S1 §Typical Layout Problems]。
- **根因：** 前者被 Espressif 归因为晶振布局不当——晶振质量/频偏、晶振被高速输入输出或其他高频线干扰、晶振下方走 SDIO/UART 等；后者是天线受外部耦合，如晶振谐波耦合到天线、UART 的 TX/RX 穿越 RF 走线、板上高频干扰源多[S1 §Typical Layout Problems]。
- **可复用教训：** DRC 0、电源纹波正常都不代表 RF 正常；晶振/天线区域要完整地、净空、远离高速线与连接器；最终必须做实板吞吐/通信距离测试[S1]。

### 案例 B（Hackaday 2024）：以为“有地平面回流自然解决”，结果回流绕行

- **现象：** 很多人认为 PCB 有地平面层，回流信号就会自动走好；实际高频回流会绕开地平面上的过孔、隔离槽等缺口，环路面积变大，带来 EMI/易受扰问题[S9]。
- **根因：** 低频回流倾向于走电阻最小（最短）路径；高频回流倾向于走最小电感路径，通常就在信号线正下方。缺口迫使回流绕行，环路变大[S9]。
- **可复用教训：** 保持参考面完整、关键信号不跨分割、换层加回流地过孔；Kristof Mulier 提出的“Route all your signal return paths”是帮助设计者显式思考回流的方法，但评论区多位工程师反对教条化（如 Mike：“Pure nonsense!!!”；Garth：“Copper pours are usually no solution at all, and are sometimes even counterproductive.”）[S9 评论]。对本板：低速 IO 不必逐根布回流，但模组/USB/晶振区域必须保地完整。

### 案例 C（EEVblog 2014 老帖）：2 层 STM32F4 + Ethernet 板，密集布线下的地分割与焊盘内过孔

- **现象：** 爱好者在 2 层板上布 STM32F4 + DP83848 Ethernet，想在密集走线中做模拟/数字地分离，觉得几乎做不到；同时被指出 SMD 焊盘内有 vias[S10 主题与回复 #8]。
- **根因：** 对分地目的和回流路径理解不足；焊盘内过孔在回流焊时会吸锡、影响良率[S10 回复 #2、#7、#8、#12]。
- **可复用教训：**
  - Sebastian：“I would recommend that you don't split it, unless you know what you are doing”；tggzzz：“Usually non-split is best.”，分割只在懂原因和后果时使用[S10]。
  - Rerouter：地平面断口只有在“没有信号跨过、且断口两侧没有大电流”时才可能没事，否则断口变成天线[S10 回复 #13]。
  - T3sl4co1l：焊盘内过孔一般避免，但 QFN/LGA 散热/高频有重要例外；8mil 以下小孔或填充/塞孔/盖帽可降低吸锡风险[S10 回复 #10、#12]。
  - **时效提示：** 这是 2014–2015 年老帖，具体工艺数字（如 8mil）需按当前板厂重新确认；原则仍有参考价值。

### 案例 D（EEVblog 2019）：分割电源平面为什么会影响回流

- **现象：** 提问者认为返回电流走 GND，所以分割电源平面不应影响信号；实际上高频噪声回流会使用信号正下方的参考平面（无论该层是 GND 还是电源），在 RF 可通过去耦电容换层；若该电源层被分割，回流被迫绕到更远的层，电感更大、辐射更强[S11]。
- **根因：** 只把“地”当回流，而忽略了信号相邻的参考平面；高速回流走最小电感路径，参考平面被割裂就会绕行[S11]。
- **可复用教训：** 高速信号必须保证相邻参考平面完整（不论该层是 GND 还是电源）；不要跨分割；换层导致参考面变化时加地回流过孔[S11][S1]。本板 2 层时底层 GND 不切割；若做 4 层，L2 GND 保持完整，L3 电源层也不要在关键信号下方割裂。

### 案例 E（Salvaged Circuitry，约 2019）：Gerber 查看器差异、丝印可读性、天线/线圈净空

- **现象 1：** 板厂在线 Gerber 查看器显示圆弧走线在随机位置自交；作者自己的两个 Gerber 查看器都正常。若直接下单 150 片，可能收到带半圆形错误走线的板[S12]。
  - **根因：** 不同 Gerber 渲染器解析/显示差异；单一工具验证不足。
  - **教训：** 导出后用多个查看器 + 板厂 DFM 交叉验证；逐层开启检查（钻孔/阻焊/铜层/板框）；作者还建议“sit on it”20–30 分钟后再复查[S12]。
- **现象 2：** 丝印重叠/位号难读，会让人把两个位号当成一个；实际尺寸下字太小无法辨认[S12]。
  - **根因：** 只在放大画布看，忽略 1:1 可读性；封装/丝印重叠。
  - **教训：** 用 3D 渲染器按实际比例检查；丝印清晰、位号不重叠、不压焊盘[S12][S13]。
- **现象 3：** NFC 线圈下方/附近的铜会影响磁通/电感，需要把内层铜拉回（keepout）以保持天线性能[S12]。
  - **根因：** 金属铜靠近线圈/天线会改变电磁环境、涡流损耗。
  - **教训：** 天线/线圈下方和周围禁铺铜、禁走线；与 ESP32-C3 模组 PCB 天线 keepout 同理，必须按模组官方尺寸执行[S1][S12]。

### 案例 F（JLCPCB 2026 + Altium 2025）：0402 回流立碑与热焊盘的工艺差异

- **现象：** 0402 电阻/电容回流后一端翘起、立碑，造成开路；0201/0402/0603 风险最高[S8]。
- **根因：** 两端焊盘温度、锡膏量、焊盘几何、热容不同，润湿力不平衡[S8]。
- **可复用教训：**
  - SMT 回流：优先对称焊盘、等锡膏量、优化回流曲线；本板若无 0201 需求，优先 0603/0805，降低立碑风险[S8]。
  - 通孔波峰焊/手工焊：大铜面连接的通孔焊盘可能需要热焊盘来减缓散热，避免冷焊；但 Altium 提醒“所有过孔都加热焊盘”是过度泛化，取决于铜面大小与工艺，SMD 回流焊通常不需要为立碑加热焊盘[S2]。
  - 去耦电容地焊盘：电气上希望短回流，不要为了“好焊”牺牲回流路径；是否热焊盘由焊接方式与板厂/PCBA 厂确认[S1][S2]。

---

## 5) 不建议照搬的“绝对化说法”与冲突点

| 绝对化说法 | 出处/语境 | 为什么不绝对 / 冲突点 | 本板采用 |
|---|---|---|---|
| “飞线全连、DRC 0 就完成了” | 常见误区；[S2] §#5、[S1] §Typical Layout Problems、[S12]、[S13] | DRC 只检查已编码约束；RF 失配、晶振干扰、回流环路、立碑、丝印不可读、Gerber 显示差异都可能 DRC 0；原厂失效案例显示电压纹波小但 RF TX 差 | DRC 0 只是门槛；按 §1.10 清单逐项复核 + 实板 RF 测试 |
| “模拟地/数字地必须分开” | [S2] §#4 称这种老做法“not a valid design choice in modern board designs”；[S10] 回复 #2/#6/#7 也有争论 | 现代混合信号板优先完整地平面、分区摆放；分割只在明确知道理由和回流后果时使用；Bassman59 甚至说建议分离地的 datasheet “are obsolete”，但 tggzzz 提醒确有少数合理分割场景 | 本板不分割地；若未来加模拟传感器，先做回流分析再决定 |
| “铺铜/铺地越多越好，铺了就有回流” | [S9] 正文与评论；[S1] §Power Supply；[S13] | Hackaday 读者 Garth：“Copper pours are usually no solution at all, and are sometimes even counterproductive.”；关键在于参考面完整与回流路径，而不是铜面积；Espressif 要求地焊盘直接连铜皮而非细线 | 用完整 GND 平面 + 短回流过孔；不靠“大面积铺铜”代替回流设计 |
| “所有过孔/通孔焊盘都加热焊盘” | [S2] §#3 “This advice is often overgeneralized.” | 取决于铜面大小与焊接工艺；通孔波峰焊/手工焊可能需要，SMD 回流焊通常不需要；某些接地过孔不加散热焊盘反而利于导热 | 排针通孔地脚按焊接方式决定；去耦地焊盘优先短回流；请板厂/PCBA 厂确认 |
| “过孔一律不能放在焊盘里” | [S10] 回复 #8–#12；[S4]；[S1] | 一般避免吸锡/良率风险，但 QFN/LGA 散热、高频去耦、BGA 扇出有例外；≤8mil 小孔或填充/塞孔/盖帽可按需使用；Espressif 还建议 EPAD 间隙打地过孔 | 普通 SMD 焊盘不打孔；EPAD 按原厂网格地过孔；需要盘中孔时先确认板厂塞孔/盖帽能力 |
| “线宽/间距按板厂极限做最省空间” | [S2] §#1；[S5]–[S7]；[S12] | 板厂能力是边界不是目标；Altium 建议取更保守值；不同油墨/铜厚/层数的阻焊坝门槛不同（0.10mm vs 0.13mm）；低成本经验是 6mil 起 | 普通信号 8–10mil、最小 6mil；电源 20–25mil；不把 4mil 当设计目标 |
| “100mil 能带 5–10A” | [S2] §#3 vs [S3] 表格 | [S2] 是粗略经验；[S3] 的 IPC-2152 示例（1oz、10°C、FR4）显示 5A 需约 110mil、10A 需约 300mil；且温升目标、铜厚、内/外层都会变；两者不能混用 | 本板电流远低于此，不引用该经验；若改大电流，用 IPC-2152 按实际条件计算 |
| “IPC-2152 给出唯一线宽答案” | [S3] | [S3] 只给 1oz/10°C/FR4 示例表；nomograph 示例明确为内层；外层不同；IPC-2221 曲线仍被广泛使用；文章本身也说要结合铜厚/基材/温升 | 记录计算器类型与假设；本板低功耗优先短粗，不抠极限；大电流另行核算 |
| “所有信号都要布回流 / 所有换层都要地过孔” | [S9] 正文与评论；[S13] 清单 | “Route all your signal return paths”是教学/高阶方法，评论区工程师强烈反对教条化；Stratify 也只是把“Add ground via near signal via stubs”列为清单项，并非所有低速信号都必需 | 本板低速 IO 不必逐根布回流；模组/USB/晶振/关键换层信号按需加地回流过孔；保持 GND 完整 |
| “泪滴必加、过孔全盖油、板边必须 1mm” | [S13] 个人清单；[S12] | Stratify 自述“work in progress”，是个人 MCU 板复查清单；Salvaged Circuitry 从某板厂得到 0.4mm 边到线、0.3mm 最小孔，与 1mm 不一致；不同板厂/拼版方式规则不同；泪滴是可选 DFM 增强 | 1mm 板边无铜作为保守起点；泪滴可选；过孔盖油/塞孔按板厂与测试/散热需要定；不写成硬标准 |
| “0201/0402 越小越好” | [S4] vs [S8]；[S1] §Power Supply/§RF | 小封装寄生电感低，适合高频去耦；但 0201/0402/0603 立碑风险最高；Espressif 推荐 0201 是在芯片级 RF 匹配/滤波特定场景，不是所有底板都适用 | 本板模组底板优先 0402/0603（手工可焊）；只有模组参考设计明确要求时才用 0201 |
| “黑色/哑光阻焊与绿色一样好做” | [S7]；[S6] | JLCPCB 给的标准油墨焊盘间距门槛 0.10mm，黑/白/哑光 0.13mm；PCBWay 先进表绿油最小阻焊桥 3mil、黑油 4mil；不同油墨工艺窗口不同 | 本板优先绿色阻焊；若必须黑色/哑光，按 ≥0.13mm 门槛重新 DFM |
| “老帖/老博客的工艺数字可直接套用” | [S10]（2014–2015）；[S12]（约 2019）；[S6]（2016–2018 路线图） | 工艺能力逐年变化；老帖价值在原理/踩坑思路，具体数字（如 8mil 盘中孔、0.4mm 边距、3mil 阻焊桥）需按当前板厂重新确认 | 引用时标明年份/页面日期；本板数字以 2025–2026 板厂页与当前 DFM 为准 |

---

## 6) 检索/核验说明

### 6.1 检索与打开方式

- 使用 `web_search` 找候选来源，再用 `web_fetch` 逐个打开原文核对；**未仅凭搜索摘要写规则**。搜索服务在本次会话中出现过短暂 HTTP 502，重试后成功；这不影响来源本身可访问性。
- 直接引用均为短句，保留原文英文；其余为中文转述。来源均为英文页面。
- 研究日期：2026-12-20；页面日期按抓取时页面显示记录，可能随站点更新变化。

### 6.2 只读到部分内容/摘要的项

| 来源 | 读取范围 | 说明 |
|---|---|---|
| S1 | 全文（PCB Layout Design 页面） | 已读 General Principles、Power Supply、Crystal、RF、Flash、UART、Module Positioning、USB、Typical Layout Problems；未读 Espressif 其他章节（Schematic Checklist 等）与模组 datasheet |
| S2 | 正文主体 | 页面侧栏/营销/相关文章链接未计入证据；正文 5 大节已读 |
| S3 | 正文主体 | 已读 IPC-2152 表格与说明；未读 IPC-2152/IPC-2221 标准原文 |
| S4 | 部分（抓取截断） | 已读 decoupling 概念、选型、部分 placement 策略；后续具体布局/过孔细节被截断未读；本文只引用已读到的“靠近电源脚、最小化回路电感、小封装低电感、Bulk 近入口”等内容 |
| S5 | 标准能力表已读 | 页面后续 Advanced/其他 tab 被截断；只引用已显示的标准表数字 |
| S6 | 路线图表已读 | 表头为 2016/2017/2018，页面无更新日期；只作为高阶能力/历史参考，不作为当前标准工艺依据 |
| S7 | Key Takeaways + 开头部分已读 | 后续章节截断；只引用 Key Takeaways 与开头已核对的扩展/阻焊坝数字 |
| S8 | Key Takeaways + 开头部分已读 | 后续“How Pad Design Causes...”等细节被截断；只引用已核对的定义、根因、最高风险、预防要点 |
| S9 | 正文 + 评论区已读 | Hackaday 是转述 Kristof Mulier 的文章；未打开 Medium 原文/可能 paywall 的链接；评论区为读者个人观点，非同行评审 |
| S10 | 全帖已读 | 2014–2015 老帖；回复者身份为论坛用户（有自述职业背景，但未独立核实）；“8mil”等工艺数字需按现代板厂重新确认 |
| S11 | 全帖已读 | 仅 1 条回复，属社区教学性回答；引用 Henry W. Ott 的书但未读原书 |
| S12 | 全文主体已读（页面部分省略字节） | 项目复盘；未标日期，推断约 2019；Gerber 查看器差异是单个个案，不代表所有板厂查看器 |
| S13 | 全文已读 | 作者自述“work in progress”，是个人 MCU 板复查清单；其中 EMC 段注明引自 Hott Consultants 的 pcb_guide.pdf，本报告未打开该 PDF 核对，按二手引用对待 |

### 6.3 访问失败/未采用项（不进入正式来源清单）

- **Reddit r/PrintedCircuitBoard “Splitting ground plane?”**（[搜索结果链接](https://www.reddit.com/r/PrintedCircuitBoard/comments/16z3mt1/splitting_ground_plane/)）：`web_fetch` 尝试 www.reddit.com 与 old.reddit.com 均连接被重置（ECONNRESET），未读到正文；仅在搜索摘要中见到标题/片段，**未作为证据引用**。
- **Aivon 博客 “Should You Add Teardrops on a PCB? ...”**：`web_fetch` 只返回导航/页头，正文未读到；未作为来源或证据引用。
- **JLCPCB Q&A “minimum width and spacing”**（`https://jlcpcb.com/help/answers/detail/775-minimum%20width%20and%20spacing`）：只读到提问，未读到回答正文；未采用其中数字。
- **Altium 旧猜路径** `https://resources.altium.com/p/pcb-layout-design-guidelines` 返回 404；**Sierra Circuits 猜路径** `https://www.protoexpress.com/blog/pcb-design-guidelines/` 落到博客索引；均未作为来源。
- **Hacker News、其他 Reddit 帖**：本次未取得可打开的原文，未纳入；已用 EEVblog、Hackaday、独立博客满足社区/博客来源要求。
- 首次抓取 Hackaday/EEVblog/Reddit 时出现连接超时/重置；Hackaday、EEVblog 重试后成功，Reddit 仍失败。

### 6.4 未核实/待确认项

1. **IPC-2152 / IPC-2221 / IPC-A-610 标准原文未访问**（通常付费/受版权保护）；本文所有 IPC 数值均来自 Altium 技术文章的转述，证据等级标为“厂商技术文章转述”，不等同于标准原文。S8 提到 IPC-A-610 但本文未引用其条款。
2. **所选板厂未确定**：本文同时引用 PCBWay 与 JLCPCB 的自报能力做对比，二者不是同一工厂、同一工艺；本板实际打样前必须以**目标板厂当前 DFM 规则/报价页面**为准，并跑其在线 DFM。本文没有做板厂 DFM 工具实测。
3. **焊盘到线（pad-to-trace）单独数值未从所读来源取得**：所读板厂页只给统一最小铜间距；本报告按统一铜间距暂定，需向板厂确认是否有单独的 pad-to-trace/孔到线规则。
4. **板边净空无统一官方数值**：只有独立博客经验值（0.4mm、1mm）与拼版规则；需按目标板厂确认。
5. **模组具体型号/datasheet 未在本次研究中读取**：本文关于天线净空、EPAD、去耦、供电走线的建议以 Espressif 公开的 ESP32-C3 硬件设计指南为基础；实际模组（如某型号）的官方集成指南/datasheet 可能给出更具体或不同的 keepout/焊盘/钢网要求，落地前必须再核对。
6. **日期不明项**：S5（PCBWay 标准能力页）无日期；S6（PCBWay 高级能力页）仅知路线图列 2016–2018；S12（Salvaged Circuitry）无日期，约 2019 为推断；S1 页脚 © 2023–2026，无单列发布日期。
7. **个别引用为二手**：S9 是 Hackaday 对 Kristof Mulier 文章的转述（未读 Medium 原文）；S13 的 EMC 段引自 Hott Consultants（未读 PDF）；S11 回复引用 Henry Ott 的书（未读原书）。这些仅作为社区/工程经验，不作为官方规范。
8. **本文未做任何 EDA 调用、未打开/修改工程文件、未跑 DRC/DFM**；“本板建议起始值”均为基于来源的工程规划建议，需在 PCB 设计阶段验证。

---

## 链接定义（供正文引用）

[S1]: https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c3/pcb-layout-design.html
[S2]: https://resources.altium.com/p/pcb-layout-guidelines
[S3]: https://resources.altium.com/p/pcb-trace-width-vs-current-table-high-voltage-design
[S4]: https://www.protoexpress.com/blog/decoupling-capacitor-placement-guidelines-pcb-design/
[S5]: https://www.pcbway.com/capabilities.html
[S6]: https://www.pcbway.com/advanced-pcb-capabilities.html
[S7]: https://jlcpcb.com/blog/pcb-solder-mask-expansion-guide
[S8]: https://jlcpcb.com/blog/pcb-tombstone
[S9]: https://hackaday.com/2024/03/18/proper-routing-makes-for-many-happy-return-paths/
[S10]: https://www.eevblog.com/forum/eda/ground-planes-and-analog-ground-on-densely-route-boards/
[S11]: https://www.eevblog.com/forum/beginners/pcb-split-power-planes/
[S12]: https://salvagedcircuitry.com/pcb-business-card.html
[S13]: https://blog.stratifylabs.co/device/2021-01-05-PCB-Layout-Design-Review-Checklist/
