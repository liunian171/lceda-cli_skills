# UNO R3 最小系统板 · PCB Design Brief（项目工作版 v0.1）

> **2026-12-24 17:57 进度提示**：本文件是早期设计 brief，D-02“只用副本/原件不写”、D-03“顶面单面装配”等已被后续用户指令覆盖（直接在可见实际工程改；TP1–TP6 移 Bottom；SW1/U3/位号/丝印整改）。当前真实进度以 [`README.md`](README.md) 的 **L-193** 与 [`handoff-2026-12-24.md`](handoff-2026-12-24.md) 为准；本文件其余内容尚未逐条重写，不能当现状。

> 日期 2026-12-23 · 记录者：AI 执行/审查 · L-170 工作副本 `design/uno-r3-pcb/workcopy/UNO-R3-PCB`（`a5ddf979…`）；**L-171 经用户明确要求已写回实际工程 `D:\666WorkSpace\LCEDA_WorkSpace\Arduino UNO R3 最小系统板 · 原理图`（`06510fed…`）并重开验证**；四页原理图 DRC0/40网177连接/49器件。
>
> **执行后状态更新（2026-12-23 L-170，最终）**：已补齐45°切角（126硬角→0 error；448线/87过孔/0弧）与102条丝印（Top47功能字+Bottom55含49/49位号索引）；重新铺铜/关闭重开，原生DRC passed0，routing-policy v0.3 PASS，统一release gate带snapshot PASS、releaseReady=true、无hard failure（viaPlacement18/referenceSilk49轴对齐为advisory warnings）。丝印非制造级1:1/DFM最终确认，Gerber/钻孔/BOM/坐标/3D/热/载流/阻抗/EMC等仍OPEN，不能投板。详见 `README.md`。**L-171**：实际工程活API回读与副本 final 逐对象相等，实际 `actual-project-drc.json` passed0、`actual-project-release-gate.json` PASS/releaseReady=true五项全ok；写前备份`design/backups/uno-r3-actual-original-before-writeback/`，原理图13个sch文件哈希未变。
> 状态标记：FROZEN=已冻结输入；EST=估算/待核；OPEN=未验证；PASS 只用于有回读证据的检查。

## 0. 文档控制与证据
- 上游原理图活读：`evidence/working-copy-schematic-brief.json`（`schematic-brief/v1`，4 页 DRC 0，netMap 与原件 live 逐键相等）。
- 写入前备份：`design/backups/uno-r3-pcb-pre-import/`；工作版 `evidence/01-import-result.json`、`02-imported-geometry.json`。
- L-170 检查先在副本完成；L-171 用户要求写回实际工程后，实际工程已应用同一最终PCB并对实际工程重跑验证。原理图/封装/BOM未改。

## 1. 已确认决策 / 本次新增的工作版裁决
| ID | 决策 | 来源/状态 |
|---|---|---|
| D-01 | 不新增/更换器件，不改原理图网表；只实现现有 49 件、40 网 | FROZEN（用户“按原理图绘制 PCB”） |
| D-02 | 使用副本 `design/uno-r3-pcb/workcopy/UNO-R3-PCB/`；原件不写 | FROZEN（工作区硬约束） |
| D-03 | **顶面单面装配**，所有器件 Top；Bottom 仅布铜/走线，不放 SMD | 工作版决定（L-109 默认 Top 单面） |
| D-04 | **两层 PCB**，FR4 1.6mm 候选，1oz 铜；不沿用 ESP32-C3 的四层主版 | 工作版决定；回读默认 2 层、总厚 1.600mm；板厂叠层未签核 |
| D-05 | **板形 68.58×53.34mm** 长方形、四角 4×Ø3.2 NPTH 安装孔（H1 4.0,4.5 / H2 64.58,4.5 / H3 4.0,48.8 / H4 64.58,48.8） | 工作版机械候选，参考 UNO 外形尺寸，非官方机械图；不回写为原厂尺寸 |
| D-06 | 排母/排针按原理图 J2–J7 脚序与数量，J2/J3 顶行长边、J4/J5 底行长边；J3 转 180° 便于 A0–A5 扇出；J6 中部、J7 右侧 | 工作版决定；详见 placement-plan.json |
| D-07 | 不承诺 Arduino shield 机械/脚位兼容：J2 脚序与经典 UNO Power header 不同（J2.2/5 为 +5V、J2.3 RESET、J2.4 +3V3），需以本项目丝印/文档为准 | OPEN/风险说明 |
| D-08 | 布局版本 `placement-plan.json` v0.1；主控 U1 rot270 + 左置晶振；USB-C 在左边沿；状态 LED 左下；TP1–TP6 中下 2×3 | 工作版候选；已写入副本并回读，待完整摆放 preflight 修正 schema 后签认 |

## 2. 产品/需求摘要
- 目标：可插排线/排母扩展、USB-C 供电与 CH340C 串口下载的 ATmega328P-AU 最小系统板；用途为教学/原型/比赛内的 PCB 落地验证。
- 功能（照现有原理图）：USB-C 输入 VBUS→F1 500mA PPTC→U5 LM66100 防倒灌→+5V；VIN 仅 5V 级经 D1 SS14 到 +5V；U3 AMS1117-3.3 产生 +3V3；D2 USBLC6 ESD；U2 CH340C USB-UART；U1 ATmega328P-AU + Y1 16MHz+C3/C4；SW1 复位（R5/C13/D3）；LED1 PWR、LED2 D13、LED3 TX、LED4 RX；J2–J7 接口；TP1–TP6 测试点。
- 非目标：不改选型、不做 12V 输入、不声称通过 EMC/安规/载流/热/阻抗签核、不打样/下单。

## 3. 机械与接口
| 项 | 值 | 状态 |
|---|---|---|
| 板框 | 68.58×53.34mm 直角矩形，Board Outline layer 11 | 写入副本并回读 1 条；OPEN（机械未由用户确认） |
| 安装孔 | 4×Ø3.2mm NPTH（layer12，无网络，不镀铜） | 回读 x/y 与孔径正确；OPEN（非官方孔位） |
| USB-C | J1 贴左短边，rot270，开口朝左；anchor (4.4,32.0)mm | 布局回读；插拔/过伸/壳体干涉 OPEN |
| 排母 J2 | 1×8，水平顶行 (17.0,47.4) rot0；脚序 1 NC,2 +5V,3 RESET,4 +3V3,5 +5V,6 GND,7 GND,8 VIN | 待丝印逐脚标注 |
| 排母 J3 | 1×6，顶部 (52.5,47.4) rot180；左→右 A5,A4,A3,A2,A1,A0（脚1=A0 在最右） | 已回读；丝印须逐脚 |
| 排母 J4 | 1×8，底行 (16.0,5.4) rot0；D0..D7 左→右 | 已回读 |
| 排母 J5 | 1×10，底行 (50.0,5.4) rot0；D8,D9,D10,D11,D12,D13,GND,AREF,A4,A5 左→右 | 已回读 |
| ICSP J6 | 2×3 2.54mm，公头，(53.0,33.5) rot0；1 MISO/D12,2 +5V,3 SCK/D13,4 MOSI/D11,5 RESET,6 GND | 已回读；极性与 1 脚标识 OPEN |
| OLED J7 | 1×4 排母竖直右板边 (64.0,17.0) rot90；1 GND,2 +5V,3 A5,4 A4 | 已回读；5V 兼容 OLED 模块限制照原理图 |
| 按键 SW1 | RESET；顶右中 (50.0,41.0) rot0；pin1/3 入网，pin2/4 NC 不布铜 | 已回读；按压/手指空间 OPEN |
| LED | PWR/TX/RX/D13 四个 0603 位于左下区域 LED1–4 + R6–R9；有方向/极性标识待补 | 布局回读；丝印与可视性 OPEN |
| 测试点 TP1–TP6 | 两排 3 列：TP1 +5V / TP2 RESET / TP3 +3V3 (y=8.2)；TP4 D0 / TP5 GND / TP6 D1 (y=12.2)；x=27.4/31.6/35.8mm，每个可用焊盘 3.8×2.0mm | 回读；探针可达/盖油 OPEN |

## 4. 叠层与工艺（工作候选，非厂签）
- 回读：2 层 SIGNAL Top layerId=1、Bottom layerId=2；`getStackup()` 单位 mil，总厚 62.993112mil≈1.600mm；铜厚约 1.379mil/35µm（1oz），介质 FR4 59.449mil≈1.51mm；默认规则名为 `JLCPCB Capability(Two Layers Board)`，默认最小间距表中 track-track 约 0.102mm、track-pad 0.152mm、板边 0.30mm。
- 本板候选：2L/1.6mm/1oz/FR4，Top 贴装，Bottom 走线与 GND 铜；USB FS 90Ω 差分阻抗在通用两层默认叠层上**未受控/未计算 OPEN**。
- 不照抄 ESP32-C3 的四层/1.694mm/紧半径/天线 keepout 等专用数值。

## 5. 电源/热/保护（照上游，不改）
- 拓扑与限制见 `design/uno-improve/README.md`：USB 5V 经 F1 PTC（Ihold 0.50A/Itrip1.0A/Vmax6V）→U5→+5V；VIN 推荐5.0–5.25V、绝不超过5.5V，禁止7–12V/电池组；+5V 为双向电源口，不同时外灌（板级使用说明需保留警告）；U5 CE 接 VOUT 反灌阻断；D1 SS14 压降使 VIN 供电时 +5V 略低。
- U3 AMS1117-3.3：输入/输出电容：本原理图 C12(10µF) 为 U3 输入侧 +5V 储能，C7(10µF) 为 +3V3 输出侧滤波；布局把 C12 放 U3 上方靠近 +5V pin3，C7 靠近 U3 +3V3 pin2，回路短。满载功耗/θJA/环温未实测 OPEN。
- 保护现有/不新增：F1、D2 USBLC6、U5、D1 已在原理图；不含额外 TVS/防反接/过压保护；USB-C CC1/CC2 各有 R3/R4 5.1k（USB-C 受电端 UFP）。
- 电流假设仅 USB PTC 500mA 级；铜宽策略见 routing-policy.yaml；载流/温升/压降需实算/样机，不把 policy PASS 当实测。

## 6. 关键信号与布局意图
| 网络/对象 | 约束/意图 | 状态 |
|---|---|---|
| USB_DP/USB_DN | J1→D2 ESD→U2.5/6，短且成对；R3/R4 靠 CC 脚；U2 地近信号回路；目标尽量少换层/等长≤0.5mm | 布线前 |
| XTAL1/XTAL2 | Y1 rot270 在 U1 左侧，C3/C4靠晶振两端；短、包地/远离开关节点 | 布局已放；布线前 |
| RESET | C5 DTR 耦合靠 U2；R5/C13/D3/SW1 近 U1.29；线短、可测试 TP2 | 布局已放；布线前 |
| A0–A5/AREF | 低慢模拟；U1 rot270 使 A2–A5 顶侧、A0/A1 右侧，朝 J3；C2 靠 AREF；R10/R11 靠 J7；避免长平行数字噪声 | 布局已放；布线前 |
| D0–D13/UART/LED | D5–D12 底侧朝 J4/J5；D0–D2/RESET 顶侧；D13 右上→J6/LED2 | 布局已放；布线前 |
| +5V/+3V3/VBUS | 短宽走线/局部铜，去耦先到脚再汇流；GND 就近过孔/底铺铜 | 布线前 |

## 7. 丝印/使用引导（桩，计划）
- 功能名优先：J2 逐脚 `+5V/RESET/+3V3/+5V/G/G/VIN/NC`；J3 `A0..A5`；J4 `D0..D7`；J5 `D8 D9 D10 D11 D12 D13 G AREF A4 A5`；J6 `D12 +5V D13 D11 RESET GND`（可括注 MISO/SCK/MOSI）+ pin1 方/圆点；J7 pins1..4=`GND +5V A5/A4`，按实际网络名标（A5=SCL、A4=SDA 可括注）；USB-C 标识；SW1 `RESET`；LED `PWR/TX/RX/D13`；TP1–6 标网络名。
- 板名/版本可放 Bottom（源层天然镜像，mirror=false，从底面正读）；顶层主要功能信息焊接后可见，不压焊盘/过孔/本体或排针塑壳下。
- 注意：原理图/older文档说 SW1=RESET，SW2不存在于本 UNO 工程；不要照抄 ESP32-C3 的 BOOT/IO9/PWR等说明。本板无 BOOT 按键、无用户可切换IO9；文本只写实际功能。
- 使用警告：VIN 仅5V级≤5.5V；+5V 双向口禁止同时 USB/VIN 外灌；无受控阻抗/未做热验证（可在 Bottom说明或文档，视空间）。
- 丝印字号/线宽按板厂；计划 Top 脚名约0.8–1.0mm、位号可选；所有文字bbox/渲染/1:1 DFM人工复核 OPEN。

## 8. 验证矩阵
| ID | 检查 | 判据/工具 | 状态 |
|---|---|---|---|
| V-01 | 上游网表冻结 | 原件四页 DRC0、40网/177连接；副本netMap逐键相等 | PASS（2026-12-23） |
| V-02 | PCB导入 | 49器件、与原理图40网/177连接逐键相同（需导出核对） | 计数已回读49；逐键核对待做 |
| V-03 | 摆放几何 | 49件位置/旋转回读0 mismatch；0 pad-pad<0.15/边<0.30；无越界 | PASS（自研离线+回读快照）；skill placement preflight因schema不通用未直接通过，见报告 |
| V-04 | 原生DRC严格 | `pcb_Drc.check`+`getDrcResult` state=passed violations[] | OPEN：摆放后 failed totalCount177，全部是No Connection，无Clearance/尺寸/物理错误 |
| V-05 | 布线/铺铜 | 所有40网连通、DRC0、GND实填/POURED非空 | OPEN 未布线/未铺铜 |
| V-06 | 线宽/层/几何策略审计 | policy audit + 原厂规则 + 几何角检 | OPEN；尚缺通用EDA→geometry导出器，需要自研适配 |
| V-07 | 丝印/渲染/3D/DFM | 顶/底渲染、1:1、Pad/孔/本体净空、Gerber/钻孔/BOM/坐标 | OPEN |
| V-08 | USB阻抗/热/载流/EMC/ESD | 叠层/实算/样机 | OPEN（未做，不能签） |

## 9. 仍缺的上游/工艺输入（legacy gaps / OPEN）
- 用户尚未明确板框尺寸/孔位/外壳/USB开口方向/是否需Arduino shield机械兼容；本 Brief 的 D-05/D-06/D-07 是 AI 工作版候选，供用户确认；影响仅为机械/丝印，可在不破网表下回退。
- 板厂/铜厚/阻焊/表面处理/阻抗/拼版/钢网未拍板；当前仅 EDA 默认两层规则。
- 实际供电电流预算、环温、LDO 热阻/铜面积、USB 90Ω叠层、ESD/EMC/安规未验证。
- 无原理图变更；若需增加保护/换器件，回 R1–R3 流程，不在 PCB 偷改。

## 10. 变更日志
| 日期 | 版本 | 变更/证据 |
|---|---|---|
| 2026-12-23 | v0.1 | 建立工作副本、导入49器件、板框/孔/全套布局写入副本并回读；写 routing policy v0.1。 |
| 2026-12-23 | v0.2 执行 | 两层全布通：39非GND网 + 显式GND stitch/trunk + 双面GND pour；R4上移0.75；原生DRC passed；policy v0.2 PASS；几何风格审计 FAIL126；丝印与制造包 OPEN。 |


> **L-172 更正（最新）**：用户12类反馈成立；旧板在新 `pcb-layout-quality-audit.py` FAIL279 errors，强化gate `releaseReady=false`。上文L-170/L-171的PASS仅旧gate历史结论，已作废。目标改为58×42mm、四孔等边距、USB居中、用户字高≥1.0、位号同面就近、J6逐脚等；实际板尚未重排。
