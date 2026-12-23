# PCB 设计规划与经验总结（ESP32-C3 最小系统板）

> 版本：v0.6（2026-12-22 L-111 同步当前31器件状态与待办；v0.5（2026-12-21；v0.4 L-088 E46/G4a-v2；v0.5 L-092 P-06密度/方向性P-05b/G4a-v3实际验收）  
> **v0.2 更正**：板框/安装孔、Blue Pill 形态、4 层/2 层、天线方案、电源/热预算、保护策略与丝印/使用引导属于 **R1 需求 / R2 系统方案 / R3 原理图约束移交**，不是 PCB 阶段再问用户。已确认：**Blue Pill-like 最小系统板；4 层主版 + 2 层派生；当前原理图 N4 板载天线锁定、本版不加 ESD/TVS/PTC**。端到端流程见 [`pcb-design-process.md`](pcb-design-process.md)，当前板补录见 [`pcb-design-brief.md`](../design/esp32c3-minimal/pcb-design-brief.md)。本文下方 §3 的旧 D1–D7 已改为“流程缺口样本/分诊”，不再作为 PCB 阶段问题清单。  
> 本轮性质：**身份 1（资料研究/方法沉淀）为主 + 只读工程审视**；不是身份 2 的 PCB 落盘、打样或上电执行。  
> 对象：当前 A 机活动工程「ESP32-C3 最小系统板 · 原理图」的 `PCB1`。  
> 结论口径：现场调用/读回写 **【实测-read】**；原厂/板厂资料写 **【资料】**；推算/工程建议写 **【EST】**；尚未取得的板框、工艺、实物数据写 **【OPEN】**。  
> 本轮**没有**修改 `.eprj3`、原理图、PCB 或参考原件，没有创建/删除工程、没有打样、没有上电。

---

## 0. 一页结论

| 问题 | 当前结论 |
|---|---|
| 当前工程到哪一步了？ | 原理图 E42 已完成：26 器件、25 网络、97 canonical 连接、6 个显式 NC、四页 DRC 0；**PCB 仍为空板**，从未同步、从未在 PCB 上跑过 DRC。【实测-read】 |
| 当前 PCB 工具状态是什么？ | EDA 默认：2 层、约 1.6 mm、外层约 1 oz、FR4；当前规则配置名 `JLCPCB Capability(Two Layers Board)`；器件/焊盘/线/过孔/铺铜/文本均为 0，`pcb_Net.getNetlist()` 的 `components` 为 `{}`，最近 DRC 为 `state=notChecked`。【实测-read】 |
| 这块板 PCB 的第一约束是什么？ | **模组天线净空与摆放**。U1 是带 PCB 天线的 `ESP32-C3-WROOM-02-N4`；乐鑫官方建议优先让天线伸出底板，不能伸出时按官方图在天线两侧及前方留 ≥15 mm 净空并切除基板，壳体内也建议各方向 ≥15 mm 净空。【资料】 |
| 2 层还是 4 层？ | **已定：4 层主版 + 2 层派生版**（用户 2026-12-20）。4 层按官方推荐层角色：L1 信号/器件、L2 完整 GND、L3 电源、L4 少量信号；2 层派生沿用同源原理图/BOM/网表，必须保底层完整 GND、少走线，独立 DRC/DFM/验收，不能当作 4 层的等价缩水版。当前 EDA 默认 2 层只是旧读回。【用户决策+资料】 |
| 最大的电气/热风险是什么？ | ① LDO 热：AMS1117 SOT-223 在 5→3.3 V、0.5 A 时约 0.85 W；所核数据手册为 θJA 150 ℃/W、PD(max) 600 mW，0.5 A 连续负载按此估算会超 125 ℃ 结温/功耗上限，必须按实际平均负载、铜面积和样机测温处理。【资料+EST】 ② USB-C 入口没有 ESD/TVS、PTC、VBUS 防倒灌；这是原理图/产品决策，不能在 PCB 里偷偷加件或当没看见。【资料：工程 README/E42】 |
| 建议的执行顺序？ | **流程改为 R0 启动/边界 → R1 需求/验收 → R2 架构/选型/预算 → R3 原理图+Brief 冻结 → R4 PCB（G4a 布局冻结、G4b 布线）→ R5 验证/发布 → R6 样板反馈**；门禁/产物见 [`pcb-design-process.md`](pcb-design-process.md)。当前旧原理图已存在：R3 的 PCB Brief 补录为 v0.1，下一步先做 R4 的 G4a 只摆放不布线。 |
| 本轮交付是什么？ | 本文（v0.2 历史规划更新）、[`pcb-design-process.md`](pcb-design-process.md)（流程 v1.0）、[`pcb-design-brief-template.md`](pcb-design-brief-template.md)、[当前板 Brief](../design/esp32c3-minimal/pcb-design-brief.md)；支撑笔记在 [`design/pcb-research/`](../design/pcb-research/)；原始只读读回在 [`current-project-probe.json`](../design/pcb-research/current-project-probe.json)、[`current-rule-config.json`](../design/pcb-research/current-rule-config.json)。 |

> **重要边界**：当前没有任何 PCB 的 PASS；PCB 相关设计、DRC、热、RF、USB 眼图/一致性、制造文件都还没有发生。下文凡“建议值”均是候选/EST，不是已验证结果。

---

## 1. 当前工程现状（只读核查）

### 1.1 活动工程与会话

- `lceda-pro session list`：客户端 V4.1.128；唯一 alive 会话是用户 GUI 会话 `544655f2-4db5-4e14-9be3-86d550623e36`（origin=`user`，非 headless）；其余会话均 `closed`。【实测-read】
- `getCurrentProjectInfo()`：活动工程 UUID `dad59a994a48f87cea7094578c647cf351858a20a64bc0af1e9ed17b89a035b4`，名称「ESP32-C3 最小系统板 · 原理图」，活动树 `Board1` 下有 `Schematic1`（4 页）与 `PCB1`（UUID `4945e25ee5f84cd8`）。【实测-read，见 `current-project-probe.json`】
- 磁盘工程：`D:\666WorkSpace\LCEDA_WorkSpace\ESP32-C3 最小系统板 · 原理图`；源 PCB 文件 `pcb/PCB1.epcb2` 仅 312 B。  
- 注意：仓库 `AGENTS.md` 顶部仍写“当前环境 B 机、活动 UNO R3”，与当前 A 机实际活动会话（ESP32-C3）不一致，这是跨主机遗留说明；**本文以实际 git 根目录、当前会话和活动工程树为准**，本轮不擅自改协作契约。【实测-read】
- 本轮开始时工作区已有 3 个与本轮无关的未提交文档改动（`docs/build-journal-uno-r3.md`、`experiments/openskill-unor3/REPORT.md`、`LESSONS.md`）；执行期间 `AGENTS.md` 与 `docs/pending-flows.md` 曾出现并发更新（E42 收尾补记，已由外部提交 `76f4715` 纳入，不是本轮所改）。本轮未改 `AGENTS.md`/那 3 个预存文件；`pending-flows.md` 仅在本轮后续 L-083 追加 B-22。

### 1.2 原理图基线（E42）

既有验收入口：[`design/esp32c3-minimal/README.md`](../design/esp32c3-minimal/README.md) 与 [`evidence/e42-final/`](../design/esp32c3-minimal/evidence/e42-final/)；HEAD 为 `5539631`（E42 整改提交）。

| 项目 | 值 | 依据 |
|---|---|---|
| 器件 | 26 个真实 LCSC 料位：U1 模组、U2 LDO、J1 USB-C 16P、J2 1×10、J3 1×8、C1–C7、R1–R10、SW1/SW2、LED1/2 | [`bom.csv`](../design/esp32c3-minimal/bom.csv)、工程 README |
| 网络/连接 | 25 网络 / 97 canonical 引脚连接 | 同上，E42 final |
| 显式 NC | 6 个：J1.A8、J1.B8、SW1.1、SW1.3、SW2.1、SW2.3 | 同上 |
| 原理图页 | P1 USB-C供电与LDO；P2 主控与下载复位；P3 扩展排针与指示；P4 项目明细表（仅 P4 显示标题栏） | 同上 |
| 原理图 DRC | 四页 `sch_Drc.check(true,false,true)` 均 `[]` | 同上 |
| 电源结构 | USB-C +5V → AMS1117-3.3 → +3V3 → U1；LDO 输入 C1/C3，输出 C2/C4，U1 侧 C5/C6 | [`expected-netmap.json`](../design/esp32c3-minimal/expected-netmap.json)、BOM |
| 关键信号 | U1.13=USB_DM、U1.14=USB_DP，经 R4/R3 22 Ω 到 J1；CC1/CC2 各 5.1 kΩ；EN=SW1.2/R7/C7；IO9=SW2.2/R10 | 同上 |
| 射频/时钟 | U1 为 ESP32-C3-WROOM-02-N4，模组内含 40 MHz 晶振、SPI Flash、PCB 天线；底板上没有外置晶振、外置 RF 馈线或独立匹配网络 | 模组数据手册 v1.7 p2/p9；BOM |

**已有读回不是本轮新测**：上述 E42 数字来自工程已有验收证据和 README；本轮新的只读调用只用于确认活动工程/PCB 现状与规则配置，没有再改或重采全套原理图审计。

### 1.3 PCB 空板读回

> **v0.4 更新**：以下仍然是 L-082 的初始空板读回（历史基线）；L-084 已导入并完成 G4a v1 仅摆放；L-088/E46 已按摆放规范 v0.3 重排为 G4a-v2（26 器件、板框、4 孔、4 层图元启用、未布线）。最新实际状态以 §5 门禁表、`design/pcb-g4a/README.md` §6 与 `docs/pcb-placement-rules.md` §4.7 为准。

只读探针脚本：本轮临时 `design/_tmp/pcb-baseline-probe.js`（已删）；结果：[`current-project-probe.json`](../design/pcb-research/current-project-probe.json)。

| 读回项 | 值 | 含义 |
|---|---|---|
| `pcb_PrimitiveComponent.getAll()` | 0 | 没有任何器件被导入/摆放 |
| `pcb_PrimitivePad/Line/Arc/Polyline/Fill/Region/Pour/Poured/Via/String/Dimension/Attribute/Image/Object` | 全 0 | 没有焊盘、走线、板框、过孔、铺铜、丝印或标注 |
| `pcb_Net.getNetlist()` | `components: {}`，version 2.0.0 | PCB 侧尚无原理图同步来的网表 |
| `pcb_Drc.getDrcResult()` | `state=notChecked`，`violations=[]` | **没有执行过 PCB DRC**；不能写成“PCB DRC 0” |
| 活动信号层 | Top Layer(1)、Bottom Layer(2) | 两层板预设 |
| 叠层读回 | total 62.993 mil ≈ 1.60 mm；铜层 1.37895 mil ≈ 0.035 mm（约 1 oz）；介质 FR4 59.4488 mil；εr=4.5 | EDA 默认 FR4 两层叠层，不是已批准的项目工艺 |
| 当前规则配置名 | `JLCPCB Capability(Two Layers Board)` | 板厂能力预设；不是项目级最终规则 |
| 规则预设示例 | Track 1 oz：min 0.127 mm / default 0.254 mm；Via：外径 min 0.50 mm / default 0.61 mm、钻孔 min 0.30 mm / default 0.305 mm；铜-铜安全间距多数约 0.152 mm、铺铜到异网约 0.254 mm、板框间距约 0.300 mm；孔到孔 0.30 mm | 只读自 [`current-rule-config.json`](../design/pcb-research/current-rule-config.json)；**没有项目级网络类/差分规则，未做板厂 DFM/下单确认** |
| 空板判定 | `emptyBoard=true` | 当前 PCB 域无几何可审；未执行会写盘的 import/sync/autoRoute |

> 当时探针打开过 PCB 标签读取数据，finally 已把活动文档恢复为探针前的 P1（`01e8a8f033fb9259`）；没有保存、修改或新增任何 EDA 数据。

### 1.4 本轮结论的证据等级

- **实测-read**：活动会话、工程树、空板计数、空网表、notChecked、默认层/叠层/规则名与规则值——来自本轮 CLI 调用与只读探针文件。
- **资料**：天线净空、模组推荐 land pattern、USB/供电/去耦布线、LDO 热阻/引脚、板厂阻抗能力——来自乐鑫/AMS/Richtek/JLCPCB 等原始资料，链接见 §8。
- **EST**：LDO 在不同负载下的结温估算、候选线宽/间距、2 层 vs 4 层取舍、布局先后建议——是计算或工程建议，未经本板实测。
- **OPEN**：板框尺寸、安装孔、连接器位置、外壳、最终层数/铜厚/阻焊、实际平均/峰值负载、是否加 ESD/PTC、RF 实测、USB 阻抗/眼图、热实测、制造文件——全部没有，见 §3。

---

## 2. 本板的 PCB 难点与设计原则

### 2.1 天线/射频是第一约束（不是最后加铺铜）

乐鑫 ESP32-C3 硬件设计指南（PCB Layout Design）：

- 模组板上设计时，优先把模组的板载 PCB 天线放到基板边之外；天线馈点尽量靠板边；不推荐把模组放在板中央再四周挖空。【资料】
- 若天线不能伸出板外：按官方图在天线两侧及天线前方各留 **≥15 mm 净空**，并切除天线两侧及下方的基板；该净空区所有层不得有铜、走线、器件或过孔。【资料】
- 天线净空区**之外**、靠近模组地焊盘的区域要铺地并打密集地过孔；设备外壳内天线各方向也建议至少 15 mm 净空；最终整机必须测吞吐与通信距离（不能只凭 DRC/仿真）。【资料】
- 指南的 RF 章节（50 Ω RF 走线、π 型匹配、同轴/天线调谐）是**裸芯片**方案；本板模组内部已集成晶振、匹配和 PCB 天线，不要在底板上再画一段 RF 馈线。**但“内部集成”不等于底板可以压天线净空**。【资料】
- 同页典型失效：电源纹波很小但 RF TX 差；TX 正常但 RX 灵敏度低；原因包括晶振/天线附近干扰、UART 穿越 RF 区、地/净空不当。DRC 0/供电正常不能排除这些。【资料】

**规划规则**：模组位置与天线方向必须先服从结构/天线，不由“走线最短”决定；先落 keepout，再放其他器件/线；任何铺铜/过孔/丝印/排针不能侵入 keepout。

### 2.2 2 层与 4 层：先做工艺决策，再写规则

依据 Espressif 官方指南：

| 方案 | 官方口径 | 对本板的影响 | 建议 |
|---|---|---|---|
| 2 层 | 可用；L1 顶层放器件/信号；L2 底层不放器件、走线尽量少、保持完整 GND 参考；电源尽量走顶层，换层只在必要时 | 当前 EDA 默认就是 2 层 1.6 mm/1 oz；成本低、手工焊简单；但地回流最怕被底层信号/通孔割裂，LDO 散热铜面积有限；JLCPCB 当前受控阻抗服务列的是 4/6/8…层，未列标准 2 层 FR4（要选需另向板厂确认） | 可作为低成本原理验证候选；必须严格保底层 GND、少打过孔、少留底层线，并接受 USB 90 Ω 未受控/需实测的残余风险 |
| 4 层 | 官方推荐：L1 顶层信号/器件；L2 完整 GND、不走信号；L3 POWER（RF/晶振下面仍有完整 GND）；L4 BOTTOM 少量信号、不放器件 | 更稳的 RF 参考面、USB 受控阻抗可做、LDO 内/外层散热铜更灵活；成本和手工更换 IC 难度上升 | 若目标是稳定的 Wi-Fi/BLE 演示板、需要受控阻抗或 LDO 热余量，先评估 4 层；最终由用户按预算拍板 |

> 当前 EDA 的 2 层/1.6 mm/1 oz 与规则名只是默认读回，不是项目选择。**主版 4 层已定（用户 2026-12-20）；具体板厚/铜厚/叠层/板厂在 R2 确认，不能静默降级；2 层为派生版，独立验收。**

### 2.3 USB-C / 原生 USB：FS 不等于“没有规则”

- 模组数据手册 v1.7 §5.2.1.5（p18）：ESP32-C3 内置 USB Serial/JTAG 是 **USB 2.0 full speed，最高 12 Mbit/s**；不支持 480 Mbit/s high speed。因此不要套 USB 3.x/HS 的眼图、AC 耦合、超严格等长；但也不能因此忽略差分对布局。【资料】
- Espressif ESP32-C3 硬件设计指南 USB 章节：在靠近芯片侧为串阻/电容预留位置；D+/D− 用差分对并平行等长走线；**差分阻抗 90 Ω ±10%**；尽量不换层，必须换层时每个换层点加一对地回流过孔；线下保持连续参考层（推荐 GND）；用地铜包围。【资料】
- 本板原理图已有 R3/R4 22 Ω 串阻（J1 → R3/R4 → U1.13/14）。乐鑫《Schematic Checklist》USB 节建议：在 D+/D− 上预留串联电阻（初值可用 **22/33 Ω**）与对地电容（初可不贴），并**靠近芯片/模组侧**；本板 R3/R4 的候选位置因此是**靠近 U1 的 IO18/IO19（pin13/14）一侧**，走线仍要整对短、对称、少换层。22 Ω 是初始值不是 SI 合格结论；是否需要额外 ESD/共模/电容另见 D5。【资料 + EST 摆位】
- **2 层 1.6 mm 不是受控 90 Ω 的自动方案**：JLCPCB 当前能力页把受控阻抗列在 4/6/8…层，未列标准 2 层；若选 2 层，只能在布局上做到短、直、对称、少过孔、连续地，并明确“未做受控阻抗/未做眼图”，样机验证 USB 下载/枚举稳定性；若要把 90 Ω ±10% 当验收项，需选 4 层并按板厂叠层/阻抗计算设定线宽间距。【资料】
- **天线净空永远优先于 USB**：USB-C、串阻、ESD、UART、排针等都要远离天线与 RF 区域；不能为了差分等长把线绕到天线附近或跨过 keepout。【资料】

### 2.4 电源/LDO：先算热，再谈铜皮

当前原理图：5 V（USB VBUS）→ U2 AMS1117-3.3 → +3V3，C1/C3 输入、C2/C4 输出；U1 侧 C5 10 µF、C6 100 nF。模组数据手册 v1.7：

- VDD33 推荐 3.0–3.6 V；外部电源需能提供至少 0.5 A（p21）；Wi‑Fi 802.11b TX 峰值 345 mA（100% duty，p22），RX 约 82–84 mA；这不是平均功耗，也不是让 LDO 长期 0.5 A 的依据。【资料】
- AMS1117-3.3 SOT-223 数据手册：pin1=ADJ/GND、**pin2=VOUT**、pin3=VIN；**SOT-223 的大散热片/散热铜与 pin2 同属 VOUT，不是 GND**（严禁把散热铜/热孔接到 GND，否则输出对地短路）。θJA(SOT-223)=150 ℃/W，PD(max)=600 mW，Tj 最大 125 ℃（p2–3/p7）。（所核为 DigiKey 来源的 AMS1117-3.3 SOT-223 10 页资料；实际 LCSC 料号的厂家/版本需再核，但 pin2=VOUT 的封装定义与热风险方向不变。）【资料】
- Richtek AN044 对 SOT-223 的通用说明：θJA 随 PCB 铜面积显著下降——标准 16 mm² 约 135 ℃/W、100 mm² 约 107 ℃/W、2500 mm² 约 50 ℃/W；这只是 SOT-223 封装级参考，不是 AMS1117 的保证值。【资料】

按 P=(5−3.3)×I 与 θJA=150 ℃/W 做的 **EST**（未含板铜改善、壳内温升、纹波/quiescent；Tc/铜面积会改变实际值）：

| 3V3 连续电流 I（假设 5 V 输入） | LDO 耗散 P | Tj 估算 @Ta=25 ℃ | Tj 估算 @Ta=40 ℃ | 判读 |
|---:|---:|---:|---:|---|
| 0.10 A | 0.17 W | 50.5 ℃ | 65.5 ℃ | 低负载，仍建议留铜与测壳温 |
| 0.20 A | 0.34 W | 76 ℃ | 91 ℃ | 处于可用区间；需看实际铜面积与外壳 |
| 0.345 A | 0.5865 W | 113 ℃ | 128 ℃ | 已接近/超过 125 ℃；0.345 A 是模组 Wi‑Fi TX **峰值**，不是连续平均 |
| 0.50 A | 0.85 W | 152.5 ℃ | 167.5 ℃ | 按该 datasheet θJA/600 mW 设定，超过 Tj(max)/PD(max)；**不能承诺 0.5 A 连续** |

**结论**：0.5 A 连续、5→3.3 V 的 AMS1117 方案在 SOT-223 上热风险高；实际会不会超取决于平均负载、发射占空比、板铜面积、环境温度、外壳。**Phase P0 必须确定实际平均/峰值电流与环境温度**；若平均电流高，优先考虑更低功耗/更高热性能的 LDO 或 buck 方案（这属于原理图/选型决策，不在 PCB 阶段偷偷换件）。否则在 2 层上通过 VOUT 铜皮/适度热设计降低热阻，并必须样机实测壳温/结温估计。【资料+EST/OPEN】

- **去耦位置**：C1/C3 紧靠 U2 的 VIN/GND；C2/C4 紧靠 U2 的 VOUT/GND；C6 100 nF 最靠近 U1.1 3V3 与地，C5 10 µF 紧邻；地端到地平面/地过孔的路径要短。电源先经电容再去芯片，线径以短粗/局部铺铜为先，不串成细长菊花链。【资料：立创规范 §4.2、Espressif §Power Supply；本板具体距离为 EST】
- **不要盲用“每个 LDO 输入/输出电容必须 ≥10 µF 钽电容”**：所核 AMS1117 数据手册 p2 写“minimum 10 µF tantalum”，p6 又写“10 µF tantalum or 50 µF aluminum electrolytic sufficient”，但 ESR/稳定性条件需看具体厂家版本；本板 C1/C2 是 10 µF 陶瓷（CL21A106KAYNNNE），是否存在 ESR 过低/稳定性风险需按实际 AMS1117 厂商手册与样机确认，PCB 阶段不应擅自改容值/材质。【OPEN】

### 2.5 地、回流与铺铜

- 2 层：底层尽量保持完整 GND，不走长线、不放器件；顶层空余可铺 GND，但关键不是“铺了多少铜”，而是模组/USB/去耦的回流路径连续、短。不要人为把本板数字地/RF 地拆成多个地网；E42 的 expected-netmap 中只有一个 `GND` 网络。【资料+既有 E42 网表】
- 4 层：L2 完整 GND；L3 电源可按 3V3 铺；RF/天线与 USB 下方不能有分割/长槽；L4 仅少量短线；天线 keepout 所有层清空。【资料】
- 地过孔：去耦电容地焊盘旁就近打孔；模组中心 EPAD/接地焊盘按数据手册 v1.7 图 11-1 的推荐 land pattern 和 3×3 中心阵列做接地/散热连接，不能只靠一根细线或一个孔；数据手册 p33 注明焊 EPAD 到载板地不是必须但可优化散热，若焊须控制锡膏量（过多会抬高模组/导致其他脚虚焊），由 PCBA 厂/钢网确认；天线净空区内不得打孔/铺铜。【资料】
- 社区/博客反复强调：高频回流走最小电感路径，地平面上的槽/孔/分割会迫使回流绕行；完整参考面比“铺更多铜”重要；也不应教条地给每根低速信号布地线。Hackaday/EEVblog 的讨论可作经验提醒，不能当本板唯一依据。【资料：社区笔记 §4；见 §8】

### 2.6 对本地三份材料的采用边界

详细出处/编号见 [`local-refs.md`](../design/pcb-research/local-refs.md)。本节是审校结论：

- **《PCB设计规范（立创EDA专业版）》**：是推荐性汇编，不是官方强制规范；文末自注“部分内容可能由 AI 生成”；适用电源板/低速板，明确不涵盖射频/高速数字。可采用的原则：先布局后布线、DRC 只是底线、去耦方向、地平面、发布检查表、接口 TVS 位置。不能直接当本板硬数值：6 mil/10 mil/20 mil、去耦 5 mm/1 mm、晶振 5–10 mm/1 mm 等；晶振条款对本板 N/A（模组已集成），“晶振 N/A”不等于“天线净空 N/A”。【资料】
- **《嵌入式硬件项目 Agent 启动指令 V1.0》**：流程模板，适合借用“输入槽/不明先问”“不可逆动作四要素人工确认门”“交付硬件包齐套”“PASS/EST/OPEN 三态”“经验归档六字段”。其示例槽位（Pi.MX8、训练、10 层/激光盲埋孔、BUDGET）**不是本板约束**；7 维评分/1.05 提升/单维 10 分否决属于训练分支且需真实基线，本板无 PCB 实测、也不对应 DDR/PCIe，**不启用评分，不填分数**。【资料】
- **`lceda-layout-skill` v0.6.0（commit `8ae2114…`）**：可借鉴 Phase 0–4 门禁、只读 Review Mode、先手册后布局、DRC 防火墙/失败即停/不口头称通过、交付检查思路；但它是作者经验+工具实现，不是行业标准。README 自评 7/8，A6 端到端复现“未达”；`route_score` 自报 `official_drc_checked: False`；`gerber_gate` 只是一致性抽查，不是全量 CAM/量产认证。**全板禁 90°、禁 T 型、回流孔 ≤1 mm、固定缝合孔，以及其 USB HS 表的 90 Ω±15% 等硬数值属于作者经验/部分规则未实现，本板只作为 P2 风格优化参考，不进入 P0 发布硬门槛。** 本板 USB 按乐鑫 ESP32-C3 的 90Ω±10% 推荐；ST 的 FS 90Ω±15% 是另一家芯片资料，数值不同，不可混用。本板无开关电源/外置晶振/裸芯片 RF 馈线/DDR/PCIe/USB3，相应章节 N/A。【资料】

---

## 3. v0.2 更正：D1–D7 是流程缺口样本，不是 PCB 阶段问题清单

> **历史说明**：v0.1 在此把 D1–D7 列为“PCB 阶段待用户拍板”。用户 2026-12-20 指出：这些属于设计开始的需求/目标功能、系统方案或原理图阶段；把它们留到 PCB 阶段再问，暴露的是前置流程缺失（B-22）。下表保留为**分诊/纠错依据**，不再要求用户在 PCB 阶段重新回答。

| 原编号 | 原问题 | 正确阶段 | 处理/当前状态 |
|---|---|---|---|
| D1 | 板框、安装孔、连接器/按键/LED/排针位置、外壳 | **R1 需求/形态 → R2 机械可行性**（R3 写入 Brief） | 目标已明确为 **Blue Pill-like**；参考 23×53 mm/面包板安装、参考照片无独立螺丝孔；本板实际板框/安装孔待 R2 机械可行性后冻结，不直接承诺同尺寸；PCB 只实现已确认的机械约束 |
| D2 | 2 层/4 层、板厚/铜厚/颜色/预算 | **R2 系统架构/工艺决策** | **已决定：4 层主版 + 2 层派生版**；两版共享原理图/网表/BOM，分别写叠层/规则/验收；板厂/板厚等仍在 R2 确认 |
| D3 | 天线伸出/挖空/改外置模组 | **R2 模组/天线选型，R3 原理图记录**；R4 只实现几何 | 本板已选 `WROOM-02-N4` 板载 PCB 天线；PCB 阶段不得改 `02U`。布局按官方 keepout 优先伸出；不能伸出则官方图两侧/前方 ≥15 mm + 切板；壳体 ≥15 mm |
| D4 | 3V3 平均/峰值、5V 范围、最高环境温度、LDO 热 | **R1 需求/环境 + R2 电源/热预算**（R3 选型/原理图） | 旧原理图前未记录 = B-22 legacy gap；当前不擅自改原理图/选型；保留热/电源风险为验证项，后续改版回 R1/R2；不再作为 PCB 阶段“问用户”的阻塞 |
| D5 | 是否加 ESD/TVS、PTC、防倒灌、受控阻抗等 | **R1 保护策略 + R2 选型 + R3 原理图** | 2026-12-22 更新：用户已批准补充保护；D2–D6 五只 PESD5V0S1BL ESD 已入原理图并导入 PCB（当前在 Bottom，需按用户确认的 Top 单面整改）；PTC/防倒灌/对地小电容预留待一次性加入原理图后单次导入；不得再分批增量 |
| D6 | 测试点、UART/BOOT、排针外接供电/量产测试 | **R1/R2 可测试性/使用场景 → R3 原理图+Brief**（R4 实现） | 现有排针已引 +5V/+3V3/GND/EN/IO9 等；R3 Brief 记录测试点/警告，R4 负责可达性；不改现有网表 |
| D7 | 目标板厂/贴片/手焊/拼版 | **R2 制造/成本决策，R3 写入 Brief** | 4L/2L 目标板厂、叠层、板厚、颜色、拼版待 R2 确认；候选 FR4 1.6 mm/1 oz；不把 EDA 默认/能力页当签核 |

**统一规则**：下游 PCB 阶段发现上游未定，登记 B 编号并回退对应阶段；不允许用“用户没给”当理由擅自填值，也不允许在 PCB 里暗改器件/保护/叠层/天线。当前板补录稿见 [`pcb-design-brief.md`](../design/esp32c3-minimal/pcb-design-brief.md)；端到端流程见 [`pcb-design-process.md`](pcb-design-process.md)。

---

## 4. 推荐布局与布线方案（在 R3 Brief 冻结后细化；v0.1 内部技术参考）

> 下文是 PCB 内部布局/布线参考；出现的旧 D 编号按 §3 映射为 R1–R3 输入，不再要求用户作为 PCB 阶段问题重答。4 层为主版；2 层派生版同源另验。

### 4.1 相对布局骨架

不预设板框尺寸或朝向；按电气流向和官方约束给出**相对位置**：

```
               板边 / 天线朝向（R3 Brief 锁定）
        ┌──────────────────────────────┐
        │  U1 模组（天线区，官方 keepout）│← 优先伸出/切边；全层无铜无走线
        │  EPAD / pin19 GND 阵列        │
        └──────────────┬───────────────┘
        C6(100nF) 最近 U1.1       C5(10µF) 紧邻
          │ 3V3 母线/局部铺铜       │
   [J1 USB-C] → C1/C3 → [U2 LDO] → C2/C4 → 3V3 → C5/C6 → U1（本版不新增保护，按现有原理图）
    靠板边        (在入口)          输入        VOUT热铜   输出
   R1/R2 CC 贴近 J1          R3/R4 22Ω 靠近 U1.13/14，D+/D− 成对短路

   SW1/SW2 靠可操作边，手指可及但不被排针挡； LED1/2 朝上可见
   J2/J3 排针靠边、脚序丝印清楚，远离天线与 USB 差分；J2/J3 通孔热焊盘按工艺

   2层：底层尽量整片 GND，少走线；4层：L2 完整 GND / L3 3V3 / L4 少量短线
```

布局顺序：

1. **结构件/连接器 J1、J2、J3、按键/LED 与 U1 模组**：先按 Brief 机械约束（Blue Pill-like）与官方天线图定位；天线区域先画 keepout。
2. **电源骨架**：J1 VBUS → C1/C3 → U2 → C2/C4 → 3V3 母线/局部铺铜 → C5/C6 → U1.1；本版不新增保护；U2 的 VOUT 铜与 GND 铜分开，别把散热铜接错地。
3. **去耦/RC/Strapping**：C6 最靠近 U1.1，C5 紧随；C7/R7 靠近 EN/SW1；R8/R9/R10 靠近各自引脚与 SW2；C1–C4 靠近 U2 对应脚。
4. **USB 串阻与保护**：R3/R4 靠 U1 的 Pin13/14 侧（Espressif Schematic Checklist 建议 22/33Ω 初始串阻靠芯片侧）；D+/D− 从 J1 到 U1 尽量成对、短、同层、无分叉；如加 ESD，先经 ESD 再进 U1。
5. **低速 GPIO/UART/LED**：排针到模组的走线短、离天线/开关噪声远；LED/限流电阻靠近 LED；所有丝印不压焊盘。
6. **地/铺铜/缝合过孔**：最后统一重建、检查孤岛/瓶颈、按需加地过孔；不靠随意铺铜替代回流。

### 4.2 关键网络布线/检查表

| 网络/对象 | 布线目标 | 验收方式 | 等级 |
|---|---|---|---|
| 天线 keepout（非网络） | 天线伸出或官方图两侧/前方 ≥15 mm 净空 + 基板切除；全层无铜/线/孔/器件；壳内各向 ≥15 mm | 层-by-层 keepout 检查 + 渲染/板厂 DFM + 结构确认 | P0 硬约束（资料） |
| U1 EPAD/GND（pin9/19） | 按数据手册图 11-1 的推荐 land pattern/3×3 中心阵列；地孔直接下地/地平面；不细线串联；EPAD 是否焊/锡膏量按 p33 与 PCBA 厂确认 | 导入后核对封装焊盘/网络 + 地孔阵列 + 连续地 + 热/手工焊评审 | P0/P1 |
| 5V/VBUS、3V3 主电源 | 短、粗、少换层；3V3 主线按官方芯片级建议起算 ≥25 mil（0.635 mm），VBUS 至少同级；局部铜/多孔按载流；LDO VOUT 铜接 VOUT 不接 GND | 线宽/铜宽/过孔截图/计算；不称“达标”直到热/压降复核 | P1（资料+EST） |
| 去耦回路 C1–C6 | 先经电容再到引脚；C6/C1/C3 高频小容最近；地端短接 GND 过孔；U2 输入/输出分开；C2/C4 靠 VOUT/GND | 摆放距离/回流环路评审 + 目检 | P1（方向为资料，数值 EST） |
| USB_DP/DM（J1↔R3/R4↔U1.13/14） | 差分对不拆散、平行等长、短线、少过孔/无分叉；连续 GND 参考；R3/R4 靠 U1；与天线/排针远；若换层成对加地回流过孔 | 对长/对距/过孔/回流/网络核对；如要求 90 Ω需 4 层或板厂受控阻抗；否则记录未受控 | P1（官方方向；阻抗 OPEN） |
| CC1/CC2、GND 外壳与 EN/IO9 | CC 5.1 kΩ 贴 J1；EN/IO9 的 R/C/SW 靠对应脚；GND 外壳与信号地按原理图同一 `GND`；按键可触达 | 布局/目检/原理图网表对照 | P1 |
| GPIO/UART（J2/J3） | 低速短直、少跨分割；UART 与 USB/天线保持距离；丝印脚序清楚；通孔焊盘与铜皮连接按手焊/波峰工艺设热焊盘 | 目检/丝印/3D + DRC | P2 |
| 地/铺铜 | 2层底层尽量整片 GND；4层 L2 完整地；不在天线 keepout 铺铜；不无故分割；去耦地孔就近；铺铜后重建并复查孤岛/瓶颈 | 铜皮连通/孤岛/回流目检 + DRC/DFM | P0/P1 |

### 4.3 不适用于本板的规则（防止误套）

> **范围说明（2026-12-23）**：下面的 N/A 只针对 ESP32-C3 最小系统板，不是通用 PCB skill 的排除项。大电流/多轨电源、分流器开尔文取样、精密模拟、开关电源热回路、双面混装与测试点等通用规则见 [`pcb-routing-policy.md`](pcb-routing-policy.md)，特定方向简报见 [`pcb-domain-guidance.md`](pcb-domain-guidance.md)。不要把本列表复制到其他项目。

- 开关电源的 SW 热回路、功率电感禁布、反馈开尔文、AC-DC 安规爬电/隔离带 —— 本板无，**N/A**。
- 外置晶振的 5–10 mm、负载电容 C0G、包地环/禁止过孔 —— 本板 U1 内含 40 MHz 晶振与匹配，**N/A**；但模组射频/天线 keepout 不是 N/A。
- 裸芯片 RF 馈线的 50 Ω CPWG、π 型匹配/0201 元件、去耦 stub —— 本板模组内置天线与匹配，**N/A**；不要额外拉射频线。
- DDR/PCIe/以太网/USB 3.x/MIPI/HDMI 的 85/90/100/120 Ω 等长/蛇形/AC 耦合规则 —— 本板无，**N/A**；ESP32-C3 USB 是 FS，但 Espressif 仍给 90 Ω±10% 推荐，不能反过来说“USB 完全不用管阻抗”。
- 6 层以上盲埋孔/树脂塞孔/BGA 扇出/高精度模拟/电机 BMS —— **N/A**。
- 启动指令的 7 维评分、1.05 倍提升、DDR≤25 mil/PCIe≤5 mil 等训练门槛 —— 无参考 PCB/实测基线，不适用。

---

## 5. 分阶段执行计划与门禁（由流程 v1.0 接续）

> **v0.2 映射**：v0.1 的 P0（需求/规则/封装）已迁移到 [`pcb-design-process.md`](pcb-design-process.md) R0–R3 与 G0–G3；当前板 R3 的 Brief 已补录 v0.1。以下保留 **PCB 内部 R4/R5 执行门**，命名为 G4a/G4b/G5/G6；全部为未来授权后才执行，当前均未开始。

### G4a · R4 布局冻结（只摆放、不布线）

- 前置：R3 Brief v0.1 已补录并冻结（Blue Pill-like、4L 主+2L 派生、N4 天线、本版不加保护）；R2 机械可行性/板框/孔位/叠层/板厂规则确认；封装/3D 核对。
- 动作：按 Brief 放结构件/连接器/U1；按电源流放 J1/U2/C1–C6；放 R/SW/LED/排针；先完成天线 keepout、孔位/排针间距/机械约束；检查 courtyard/丝印/使用标识/装配/3D；生成飞线图供评审。
- 出口：无重叠/越界/丝印压焊盘；天线 keepout 全层无铜/线/孔/器件/丝印；LDO VOUT 铜与 GND 隔离；关键去耦/R/C 位置符合官方/规则；Blue Pill-like 排针/按键/LED 可操作；**布局快照 + 3D/1:1 渲染 + 用户确认后才允许布线**。
- 反例门：不得为“先让飞线全连”把去耦丢远、把 USB 绕远或把排针放进天线净空；不得把 2L 当 4L 的自动缩水版。

### G4b · R4 布线/铺铜

- 动作顺序（每版分别做）：天线区域验收 → USB_DP/DM（含 R3/R4 22Ω；本版无新增保护）→ 去耦/电源（VBUS/5V/3V3/GND 主回路）→ EN/IO9/strapping → 低速 GPIO/UART/LED/排针 → 保留/重建 GND/铺铜与地过孔；4L 主版先冻结，2L 派生版同源独立布线。
- 出口：真实网表 26/25/97/6 NC 逐键一致、未连 0、短路 0；DRC/线宽/间距/回流/铺铜检查；各阶段增量 DRC；不把“飞线消完”当完成。

### G5 · 验证与发布候选

- 动作：两版各自 DFM、Gerber/钻孔/BOM/坐标/叠层与阻抗说明、装配图/丝印图；至少两种查看器/板厂 DFM；运行原生严格 DRC、规则归档；只把外部 `route_score`/`gerber_gate` 当补充且固定版本；独立审查；热/RF/USB 等未测项标 OPEN。
- 出口：全板 DRC 实际跑过且 0（非 notChecked）+ DFM 无致命项 + 资料齐套版本一致 + 三态表；未过则回 G4a/G4b，不在坏布局上打补丁。

### G6 · 下单/上电人工确认与 R6 样板

- **打样下单、SMT、外接上电/烧写前**按“动作+对象+成本+风险”逐次确认；不沿用上轮批准。样机测电流/电压/纹波、LDO 壳温、USB 枚举/下载、Wi‑Fi/BLE 吞吐/距离；使用引导/丝印按 1:1/实际使用验收；实测回填需求/约束/经验。

### 门禁状态表

| 阶段 | 当前状态 | 说明 |
|---|---|---|
| R0–R3 / G0–G3 | **R2 机械/天线候选已冻结；R3 Brief v0.2** | Blue Pill-like、4L 主+2L 派生、N4 天线过伸方案、本版不加保护；电源/热 legacy gaps 记录；板厂/物理叠层仍 OPEN |
| G4a 布局冻结 | **已完成候选（G4a-v3，待用户确认）** | L-084 v1→L-088 v2→L-092 v3；v3按用户P-06密度/L2b+方向性P-05b(0.15/0.20)重排：板框25.4×53、4×M2 NPTH、天线6mm过伸；实际回读preflight `ok:true,errors0,warnings18`（P-02 16+P-03 SW1 2）；P-05b方向性试算 ERROR0/WARN12/绿313（v2 23 ERROR清零）；最小焊盘间距0.399/边0.305/孔≥1.759；网表25/97/26 diff0；DRC仅105未连、无Clearance/Safe Spacing；未布线/未铺铜；导入位号隐藏，真实丝印未做；E45叠层OPEN |
| G4b 布线/铺铜 | **未开始** | 无走线/过孔/铜皮；真实使用丝印/脚名/警告待做；四层物理叠层 E45 需先配置/确认；G4a-v3：P-06/L2b密度优先，P-05b方向性试算 ERROR0/WARN12/绿313，P-04全过，preflight 0 ERROR/18 WARN（P-02 16+P-03 2），DRC仅105未连、无Clearance，网表diff0；当前候选待审阅 |
| G5 验证/发布 | **未开始** | 尚无 DRC 0（仅未布线 105 个连接错误）；无 DFM/Gerber |
| G6 下单/样板 | **未开始** | 无 Gerber/钻孔/BOM 下单包；无上电/热/RF 实测 |

---

## 6. 验收证据与检查清单（未来使用）

### 6.1 电气与网表

- [ ] PCB 器件数 26；网络 25；canonical 连接 97；与原理图 expected-netmap 逐键 0 diff。
- [ ] 6 个显式 NC（J1.A8/B8、SW1.1/1.3、SW2.1/2.3）没有被误连；U1.13/14、R3/R4、J1 D+/D− 网络关系正确。
- [ ] 没有未连网络/开路；没有把 VBUS/+5V/+3V3/GND 短接；GND 只有一个网表网络（除非用户明确批准新增地保护/网络划分，并说明原因）。
- [ ] `pcb_Drc.check`/详细检查真实执行并保存输出；不能只引用初始 `notChecked`。

### 6.2 射频/机械/装配

- [ ] 天线位于板边/伸出或按官方图切板；keepout 全层无铜/走线/过孔/器件；壳内 ≥15 mm（官方建议）已和结构确认。
- [ ] U1/U2/J1/J2/J3 封装、1 脚、极性、3D 模型与数据手册/结构图一致；板框尺寸/安装孔/连接器插拔空间满足 R3 Brief 的机械约束（Blue Pill-like）。
- [ ] 按键/LED/排针可触达可见；丝印不压焊盘/阻焊；标识/版本/极性清楚。

### 6.3 电源/热/信号

- [ ] C1–C6、R3/R4、R7–R10 靠近对应脚；C6 最近 U1.1/GND；去耦地端短回地；电流先经电容再到芯片。
- [ ] U2 pin2/散热铜是 VOUT 而非 GND；VOUT 铜面积与热设计按 Brief 的电源/热预算（R1/R2）计算并在样机实测；0.5 A 连续未验证前不得当承诺。
- [ ] USB D+/D− 成对短、对称、少换层；参考地连续；R3/R4 摆位与保护顺序已核；若宣称 90 Ω 受控，需对应 4 层叠层/板厂阻抗测试或计算报告；未做眼图/一致性时标注 OPEN。
- [ ] 2 层底层/4 层 L2 完整参考地；无长槽/分割穿越关键信号下方；关键换层有回流地孔；铺铜孤岛/瓶颈检查通过。

### 6.4 制造与版本

- [ ] Gerber/钻孔/BOM/坐标/叠层与阻抗说明齐套并与设计版本一致；至少两种查看器 + 板厂 DFM；下单前打样/SMT/上电按确认门逐次批准。
- [ ] 三态表：PASS/EST/OPEN 各有证据；没有分数自填、没有把未验证写成合格。

---

## 7. 可复用的经验总结

1. **先摆放，后布线；先约束，后画线。** 本板决定可布性的首先是天线方向、USB-C 位置、LDO/去耦位置和底层 GND，不是布线器的顺序。原理图阶段“先考虑元件摆放”的教训，在 PCB 上放大为 Phase P2 禁布线门。
2. **DRC 0 只是入场券，不是签核。** 立创规范、开源 skill、启动指令和 Espressif 失效分析一致；本项目上一轮 E42 也证明 DRC 0/netMap 正确仍可能有可读性/布局问题。PCB 还必须查回流、热、天线、阻抗、DFM、装配。
3. **资料分等级，数字带条件。** 原厂数据手册/硬件指南 > 板厂当前工艺能力 > 厂商技术文章/工程惯例 > 社区个案；同是“6 mil/20 mil/90 Ω/0.85 W”，对象、层数、铜厚、温升、载流/阻抗条件不同，不能拼成一条绝对规则。本地立创规范自注可能含 AI 生成，开源 skill 的硬数值多为【惯】且部分与实现不符，只能按本文的采用表使用。
4. **天线是布局的第一硬约束，不是 DRC 后补。** 官方图给的是模组天线两侧/前方 ≥15 mm 净空、切板或伸出，壳体也 ≥15 mm；这是物理规则，不能先放好所有器件再“避让一下”。同时模组内部已有 40 MHz 晶振/RF 匹配，别把小芯片的外置晶振和 50 Ω 馈线规则误套到底板。
5. **热要算，先看最坏工况。** 0.85 W@0.5 A 只是估算；查 AMS1117-3.3 SOT-223 手册 θJA 150 ℃/W、PD(max) 600 mW、Tj(max) 125 ℃ 后，连续 0.5 A/5 V 输入的设计并不可靠；而且散热片/ pin2 是 VOUT，不是 GND。实际能否用取决于平均负载、铜面积、环温，必须样机测温；不够时改稳压方案或负载，而不是靠“多铺铜”口头保证。
6. **地是回流路径，不是“多打几个孔”。** 高频回流走最小电感路径；完整参考面、连续地、短回流孔、正确去耦回路比大面积铜更重要。只有明确理由才分地；本板数字+RF 模组不人为拆 GND。
7. **USB FS 有规则，但不能套 HS/SS。** 官方仍推荐 90 Ω±10%、差分对、少过孔、连续参考地；但不要套 USB 3/HS 的眼图/交流耦合等。2 层 1.6 mm 通常很难按常规工艺做受控 90 Ω，且板厂受控阻抗列表未列标准 2 层；要么 4 层按板厂阻抗叠层，要么明确“短、对称、少换层、未做受控阻抗/眼图”，样机验证。
8. **保护器件不能靠 PCB 规划偷偷加。** ESD/TVS、PTC、防倒灌是原理图/产品决策；不加就如实列残余风险，加就走原理图-BOM-布局-验收全链。PCB 只能留位置/标注风险，不能在版图上变出器件。
9. **社区/博客用来发现问题，不用来“投票决定规则”。** Hackaday/EEVblog/独立工程师的踩坑（地平面槽导致回流绕行、Gerber 查看器差异、丝印 1:1 可读性、立碑/热焊盘）很有价值；但样本小、年份/工艺不同。采用前回到原厂/板厂或本板实测，不把个人清单/绝对化口号当硬标准。
10. **阶段门 + 证据台账防止“看起来完成了”。** 每次写操作前备份/快照；每阶段有 PASS/EST/OPEN；保存命令/返回/截图/规则版本；未做的项不写成“已完成”。本轮只读便得到“PCB 空板、未 DRC”的确定事实，比拍脑袋说“PCB 已差不多”有用得多。
11. **误用的来源/评分会制造假精确。** 启动指令的 Pi.MX8/10 层/盲埋/训练/7 维分数是模板示例或训练机制，不是本板输入；本板无 PCB 实测/参考完成板，不能算分或写“提升 5%”。把估算按 100 分入账、把社区经验硬阈值当硬门槛，都是本末倒置。

---

## 8. 主要来源与支撑材料

### 8.1 一手/原厂/板厂（本轮由 lead 打开或读取）

1. **Espressif — ESP32-C3 Hardware Design Guidelines, PCB Layout Design**：<https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c3/pcb-layout-design.html>（访问 2026-12-20；页面页脚 © 2023–2026，无单列发布日期）。已核：4层/2层原则、电源走线≥25/20 mil、去耦/地孔、模组天线伸出/切板+≥15 mm 净空+壳内≥15 mm、USB 90 Ω±10%/连续参考地/换层回流孔、典型 RF 失效。
2. **Espressif — ESP32-C3-WROOM-02 & WROOM-02U Datasheet v1.7**：<https://documentation.espressif.com/esp32-c3-wroom-02_datasheet_en.pdf>（访问 2026-12-20；本地临时阅读版 46 页；引用 p2、p10–11、p18、p21–22、p31、p37–38）。已核：集成 40 MHz 晶振/Flash/PCB 天线；USB FS 12 Mbit/s；VDD33 3.0–3.6 V/≥0.5 A；Wi‑Fi TX 峰值 345 mA；图 11-1 推荐 land pattern/天线区域。
3. **AMS1117-3.3 SOT-223 数据手册**（DigiKey 托管，文档页脚 `www.slkormicro.com`，10 页；2026-12-20 下载阅读）：<https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/8122/AMS11173.3SOT223.pdf>。已核 p2–3/p7：pin1=ADJ/GND、pin2=VOUT、pin3=VIN；θJA 150 ℃/W；PD(max) 600 mW；Tj -40…125 ℃；Tj=Ta+PD×θJA。**实际 LCSC C2891839 对应厂商/料号版本仍需核对**。
4. **Richtek — AN044 Understanding Thermal Characteristic of SOT-223 Package**：<https://www.richtek.com/en/design-support/application-notes/an044>（访问 2026-12-20）。已核：SOT-223 θJA 随铜面积变化（16 mm²≈135 ℃/W、100 mm²≈107 ℃/W、2500 mm²≈50 ℃/W；作者自述近似）。
5. **JLCPCB — Rigid PCB Manufacturing Capabilities**：<https://jlcpcb.com/capabilities/pcb-capabilities>（访问 2026-12-20）。已核：Layer 1–32；Controlled Impedance 列 4/6/8/10/…/32 layers；2层外铜 1/2/2.5/3.5/4.5 oz；FR-4 εr 4.5（2-layer）。实际打样以目标工厂当前报价/DFM 为最终依据。
6. **JLCPCB — Solder Mask Expansion Guide**：<https://jlcpcb.com/blog/pcb-solder-mask-expansion-guide>（2026 年文章，详见 web-general.md[S7]）；**Tombstoning Guide**：<https://jlcpcb.com/blog/pcb-tombstone>（S8）。
7. **Altium — Top 5 PCB Design Layout Guidelines**：<https://resources.altium.com/p/pcb-layout-guidelines>；**PCB Trace Width vs. Current Table**：<https://resources.altium.com/p/pcb-trace-width-vs-current-table-high-voltage-design>（厂商技术文章，后者转述 IPC-2152；未读标准原文）。
8. **Sierra Circuits/ProtoExpress — Decoupling Capacitor Placement Guidelines**：<https://www.protoexpress.com/blog/decoupling-capacitor-placement-guidelines-pcb-design/>（2025-10-07）。
9. **PCBWay — PCB Capabilities**：<https://www.pcbway.com/capabilities.html>（动态能力页，未标日期；仅作对比，非本板厂已锁定）。
10. **Espressif — Schematic Checklist（ESP32-C3）**：<https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c3/schematic-checklist.html>（访问 2026-12-20）。已核：3.3V/≥500mA、电源入口 ESD+至少 10 µF、CHIP_EN 走线尽量短/RC 10k+1µF 常用值；USB 预留 22/33Ω 串联电阻+对地电容、靠芯片。
11. **TI — ESD and Surge Protection for USB Interfaces（SLVAF82B）**：<https://www.ti.com/lit/pdf/slvaf82>（2022-08 发布，2024-01 修订）。已核 p5–6/p14：USB 保护二极管接在连接器与控制器/充电器之间、尽量靠连接器；D+/D− 低电容（<4 pF 是 TI 对 480Mbps 的推荐，FS 可放宽但建议低电容）；VBUS 保护工作电压 ≥5V。
12. **ST — AN4879 USB hardware and PCB guidelines using STM32 MCUs**：官方落地页 <https://www.st.com/content/st_com/en/technical-documents/an4879-introduction-to-usb-hardware-and-pcb-guidelines-using-stm32-mcus-stmicroelectronics.html>；正文经 <https://www.emcu.eu/wp-content/uploads/2016/11/USB-en.DM00296349.pdf> 读取（2016-08，17 页）。已核 p5/p7：FS 也需 90Ω±15% 差分/30Ω±30% 共模；ESD 靠 receptacle；STM32 内部 28–44Ω 无需外串阻**只适用于 STM32**，不能套到 ESP32-C3。
13. **TI — USB Type-C Configuration Channel (CC) Controller Selection Guide（SDAA284）**：<https://www.ti.com/lit/pdf/sdaa284>（2026-03）。已核 p4–5：Sink 的 CC1/CC2 各自有 Rd 下拉；5.1kΩ 的具体数值未从 USB-IF 正文核验（OPEN）。

### 8.2 社区/博客（来自 web-general.md 的已打开核对项）

- Hackaday（2024-03-18）：*Proper Routing Makes For Many Happy Return Paths* — <https://hackaday.com/2024/03/18/proper-routing-makes-for-many-happy-return-paths/>（回流路径/缺口的科普，含读者争议；不是标准）。
- EEVblog Forum：*Ground planes and analog ground on densely route boards*（2014–2015 老帖）— <https://www.eevblog.com/forum/eda/ground-planes-and-analog-ground-on-densely-route-boards/>；*PCB Split Power Planes*（2019）— <https://www.eevblog.com/forum/beginners/pcb-split-power-planes/>。
- Salvaged Circuitry（约 2019，项目复盘）：<https://salvagedcircuitry.com/pcb-business-card.html>（Gerber 查看器差异、丝印 1:1 可读性、天线/线圈净空经验）。
- Stratify Labs（2021-01-05，自述 work in progress）：<https://blog.stratifylabs.co/device/2021-01-05-PCB-Layout-Design-Review-Checklist/>（个人复查清单；泪滴/盖油/板边无铜等只能当经验起点）。

> 完整的 13 个已打开来源、每条的定位/证据等级/采用建议/未核实项见 [`web-general.md`](../design/pcb-research/web-general.md)；ESP32-C3/USB/LDO 专项一手资料核验见 [`web-interface-primary.md`](../design/pcb-research/web-interface-primary.md)。

### 8.3 本地参考与审校

- [`local-refs.md`](../design/pcb-research/local-refs.md)：三份用户指定材料的定位、G/S/D/A/N/O 编号、具体行号/规则号与采用边界。
- 用户提供的《PCB设计规范（立创EDA专业版）》：推荐性汇编，自注可能含 AI 生成；引用了 GB/T 4588.3-2026、IPC-2221/2222/2152/A-600 等但本轮未读标准原文。
- 用户提供的《嵌入式硬件项目 Agent 启动指令 V1.0》：流程模板；`Pi.MX8/训练/10层` 等是示例槽位。
- 开源 `lceda-layout-skill` v0.6.0，commit `8ae211422cc296a98d94315be5f0fe1424819390`（2026-12-17）：外部参考资料，不纳入本仓库；历史测试/案例不等于本板实测。

### 8.4 本轮工程证据

- [`current-project-probe.json`](../design/pcb-research/current-project-probe.json)：活动工程树、PCB 空板计数、netlist `{}`、DRC `notChecked`、叠层/层/Rule 名。
- [`current-rule-config.json`](../design/pcb-research/current-rule-config.json)：当前 JLCPCB 两层预设的完整读回。
- [`design/esp32c3-minimal/README.md`](../design/esp32c3-minimal/README.md)、[`bom.csv`](../design/esp32c3-minimal/bom.csv)、[`expected-netmap.json`](../design/esp32c3-minimal/expected-netmap.json)、`evidence/e42-final/`：原理图 E42 既有终态与验收记录（本轮未重写/重测）。

---

## 9. 下一步（v0.4：E46/G4a-v2 已验收，等确认）

- **已确认**：Blue Pill-like 形态；4 层主版 + 2 层派生版；`WROOM-02-N4` 板载天线由原理图锁定；本版不新增 ESD/TVS/PTC/防倒灌。
- **已登记的前置缺口**：电源/热等旧原理图前未记录的输入归 B-22 `legacy_gaps`，不再作为 PCB 阶段问题追问用户；后续要改电路/保护/天线/叠层，按流程 v1.0 回 R1–R3 升版本，不在 PCB 里偷改。
- **流程设计已完成**：见 [`pcb-design-process.md`](pcb-design-process.md)（R0–R6/G0–G7、双版本规则、Brief 模板、使用/丝印规范）；当前板补录见 [`pcb-design-brief.md`](../design/esp32c3-minimal/pcb-design-brief.md)。
- **已完成 G4a 候选**：`scripts/build/esp32c3-pcb-g4a-apply.js` 已落地 4 层图元、25.4×53 mm 板框、4 个 M2 NPTH、机械参考轮廓与 26 器件摆放；回读 26/25/97 网表 diff 0，DRC 仅 105 个未连接错误。证据见 [`design/pcb-g4a/README.md`](../design/pcb-g4a/README.md) 与 `13/14` 截图。
- **E46 已落地（L-088）**：规则 YAML/JSON、spec schema、纯函数 `pcb-preflight.js`、裁决/waiver、apply 先断言后写盘、G4a-v1 违规报告与 G4a-v2 实际回读验收、Node/Python 负例回归全部完成。G4a-v2 实际结果 0 ERROR、15 条仅 P-02 L4 WARN；P-04 7 项全修复；P-01b 15.24mm 保持；P-05 因隐藏导入位号空通过（真实丝印未做）。
- **下一步（等用户审阅 G4a-v2）**：先配置/确认四层物理叠层（E45/B-23：重开后默认 4 层 total≈1.694mm、core1.510mm+PP0.0118mm×2，非 1.6mm 候选/非板厂签核）与板厂规则/阻抗，再 G4b 布线/铺铜/真实丝印；2 层派生后做。未确认前不布线、不打样。

---

## 10. 本轮自检

- **结论来源**：工程空板/规则/叠层来自本轮 CLI 只读返回并落盘；原理图 26/25/97 来自既有 E42 证据（未冒充本轮重测）；官方要求来自乐鑫/Richtek/板厂原文（已核对）；本地参考的冲突/降级见 `local-refs.md`。
- **未验证/推断**：LDO 结温表均为 EST；具体线宽/间距/铜面积/摆位距离/板框孔位/叠层/热/USB 眼图/RF 实测均为 OPEN；尚未生成任何 PCB 几何/制造文件。
- **副作用**：本轮只新增研究/规划/流程文档与证据 JSON；临时 `design/_tmp` 探针/参考文献已清理；未改 EDA 工程、未改参考原件、未关用户会话。
- **给下一位**：先读 [`pcb-design-process.md`](pcb-design-process.md) 与当前板 [`pcb-design-brief.md`](../design/esp32c3-minimal/pcb-design-brief.md)，再读 §5 门禁/§8 来源；不要把 `PCB DRC state=notChecked` 写成 0，不要把 4 层主版 / 2 层派生当成同一验收，不要把 345 mA 峰值/0.5 A 供电能力写成 LDO 可长期输出。
