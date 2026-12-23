# UNO R3 最小系统板 · PCB 绘制记录（2026-12-23，项目工作副本）

## 结论先说
- **已真实在副本内绘制出一块 2 层、全 Top 装配、40 网全部连通的 PCB，原生 DRC passed、0 violations。** 关掉 headless 会话、重开同一工程后再跑 DRC 仍为 `passed / totalCount 0 / violations []`；几何回读前后逐对象一致，顶层/底层 GND pour 仍为实填（94/37 个 fills）。
- **它不是可直接下单的最终板**：没有做丝印/装配位号文字，未做 3D/DFM/Gerber/钻孔/钢网/坐标导出，未做载流/热/阻抗/EMC/ESD 样机验证；低层几何风格审计也仍 FAIL（126 个 90° 直线硬拐角）。原生 DRC 0 只能证明当前规则下的连通与间距，不等于完整制板签核。详见 `skill-pcb-gap-review.md`。

## 1. 对象与边界
- 原始用户工程：`D:\666WorkSpace\LCEDA_WorkSpace\Arduino UNO R3 最小系统板 · 原理图`（UUID `06510fed…`），**只读，未写入**。
- 工作副本：`design/uno-r3-pcb/workcopy/UNO-R3-PCB/`（项目 UUID `a5ddf979…`；复制时 17 个文件 16 个 SHA-256 相等，`eprj3-intro.md` 源读取哈希为空，仅文档）。
- 设计前备份 `design/backups/uno-r3-pcb-pre-import/`；另有 pre-route、pre-pour 阶段备份（见 `design/backups/uno-r3-pcb-*`）。所有写入仅副本。
- 会话：原件 live `007a5cc5…`；工作副本首建 headless `61fb18ec…`（已关闭），验证重开 headless `83bc78cd-8a40-4a0e-a1ab-d4e2789782d0`（当前保留，仅用于回读）。

## 2. 原理图读懂（来自活工程 API，不是解析磁盘）
- 原工程 4 页 DRC 全0，`netMap` **40 网 / 177 引脚连接 / 49 个实际器件**；PCB1 为默认两层空板。
- 电源/保护：USB-C J1 VBUS→F1 SMD0805P050TF（500mA PPTC）→U5 LM66100（CE 接 VOUT）→`+5V`；J2.8 VIN（≤5.5V、约5V级）→D1 SS14→`+5V`；U3 AMS1117-3.3→`+3V3`。D2 USBLC6-2SC6 保护 USB_DP/DN。
- USB/串口：J1 USB_DP/USB_DN→D2→U2 CH340C pin5/6；CC1/CC2 各 R3/R4 5.1k 下拉；C10 VBUS_IN、C12 U3 输入、C7 U3 输出，C6 10µF+C11 100nF 为 U2 VCC，C1 为 CH_V3，C5 DTR-RESET 耦合。
- 主控：U1 ATmega328P-AU TQFP-32；Y1 16MHz+C3/C4 22pF；RESET 含 R5 10k、C13 100nF、D3 1N4148WS、SW1；LED1 PWR、LED2 D13、LED3 TX、LED4 RX（各配 R6–R9 1kΩ）；R10/R11 4.7k 为 A4/A5 上拉。
- 接口：J2 1×8 电源/复位、J3 1×6 A0–A5、J4 1×8 D0–D7、J5 1×10 D8–D13/GND/AREF/A4/A5、J6 2×3 ICSP、J7 1×4 OLED(GND/+5V/A5/A4)；TP1–TP6 分别 +5V/RESET/+3V3/D0/GND/D1。
- 上游未定/风险（照 `design/uno-improve/README.md`）：VIN 只允许5V级；+5V 是双向供电口，禁止同时 USB/VIN 外灌；未做 LDO 满载热、LMC66100/PTC/ESD 样机实测；C12 原理图经符号接网，PCB上已就近放 U3。
- 识别差异：本 UNO 工程与 skill 里 ESP32-C3 示例的电路/器件/封装/规则无关，**不能照抄** ESP32 的 WROOM 天线、EN/IO9、R1/R2 22Ω、四层等。

## 3. 实际做了什么（按 skill 的 G4a→G4b 顺序）
| 阶段 | 实际产物/动作 | 结果 |
|---|---|---|
| 上游冻结 | `schematic-brief` 活读原件+副本；`snapshot.js` 四页原件 | 副本 netMap 与原 live 逐键相等；四页 DRC0；`evidence/working-copy-schematic-brief.json` |
| 项目输入 | `pcb-design-brief.md` v0.1、`placement-plan.json`、`routing-policy.yaml` v0.1→v0.2 | 工作版决策：2层 FR4 1.6mm 1oz、Top-only、68.58×53.34mm、4×Ø3.2 NPTH；具体机械是 AI 候选、非用户确认/非 Arduino 官方图 |
| 导入 | `scripts/01-import.js`：`pcb_Document.importChanges(undefined,true)`→true、save true | 49 器件/192 焊盘（含4 NPTH后196 pads）；默认2层；无走线；`evidence/01-*`,`02-*` |
| 摆放 | `scripts/03-place.js`：1 条 Board Outline layer11(0..68.58,0..53.34)、4个 Ø3.2 NPTH、49件位置/旋转、隐藏自动属性；回读0 mismatch | `evidence/03-place-result.json`,`04-placed-geometry.json`；离线几何 pad-pad最小0.392mm、边≥0.30mm；放置后原生 DRC 仅177 NoConnection |
| 设计迭代 | R4 从(9.5,30.25)上移到(9.5,31.0)，给 USB-C breakout 留通道；更新 placement-plan | `09-move-r4-result.json`；移动后离线/回读无 pad 碰撞 |
| 布线 | 自研项目内离线两层 A* 网格路由器 `scripts/route_uno.py` + `16/17/…` 修复；未调用 `autoRouting`、未调用 `importAutoRoute*` | 最终 `final-route-plan.json`：309 规划线段+87 via（API 自动拆成实际322线段），其中 GND自己的 stitching等；全部在副本 |
| 铺铜 | `scripts/14-gnd-pour.js`→Top `GND_TOP`/Bottom `GND_BOTTOM` solid,preserveSilos=false；`17-rebuild-pour.js`每次改线后 save→rebuildAllCopperRegions→等待→保存→回读 | 最终 `getCopperRegion().pourFills` Top94/Bottom37，`PrimitivePoured` 2；见`16-*`,`17-*`、`final-geometry` |
| 重开验收 | 关闭61fb…、重开同一目录为新session83bc…；重跑 DRC+回导 | `24-drc-reopened.json`: passed/0/[]；`final-geometry-reopened.json` 与原导出 components/pads/lines/vias/pours/testPoints 全等；stackup只差API回读舍入（62.993112 vs 62.994 mil，mm均1.60） |

### 最终网络/物理读数（重开后）
- 组件 49（全部 Top）、焊盘192、连线322（Top+Bottom）、弧0、via87、铺铜2、测试点6；`line lengths mm` 见 `geometry-style-audit.json`。
- via：84个 Ø0.6/孔0.3mm + 3个 Ø0.5/孔0.3mm（A1 近 C13 1处；GND U1.5/C13.2各1处），无盲埋孔、无填平、无重复/同址/钻孔重叠（policy audit）。
- 线宽：Top 0.4mm 53段、Bottom 0.4mm 24段；0.3mm Top45/Bottom19；0.25mm Top8（时钟）；0.2mm Top126/Bottom47。每个电源/信号网均满足 v0.2 最小宽度；**这些是设计尺寸，不是实测载流能力**。
- GND：38个原网络成员全部连通（原生DRC无NoConnection）；最终19个GND过孔（含stitch）；Top/Bottom GND铺铜均solid+filled，preserveSilos=false。

## 4. 通过了什么、没通过什么
| 验收 | 结果 | 证据 |
|---|---|---|
| 原理图/副本netMap | 40网/177连接相等 | `working-copy-schematic-brief.json` |
| PCB netMap vs 原理图 | 放置后每个 net→ref.pin 集合逐键相等；布线/stitch只改铜，不改焊盘网络 | `04-placed-geometry.json` + 快速对账结果；最终 `final-geometry-reopened.json` pads[].net也一致 |
| 原生 DRC（严格） | **PASS** state=passed,totalCount0,violations=[]（含闸门放行后重开） | `24-drc-reopened.json`,`21-drc-resolved.json` 等 |
| 通用 routing policy audit | **PASS** 0 errors/0 warnings/1 info，无waiver；netRules40，DRC passed，via-in-pad0，coincidentViaGroups0，overlappingViaHoles0，bottomComponents0，pours2，stackup1.6mm，testPointsMissing[] | `routing-policy-audit-reopened.json`（policy v0.2） |
| 铜皮真填/重铺 | Top94/Bottom37 fills，2 POURED objects；重开后仍在 | `final-geometry-reopened.json` |
| 低层几何风格 (`pcb-route-geometry-audit.py`) | **FAIL：126× ROUTE_SHARP_LINE_CORNER**（全部为90°直线拐角；0弧）；仅产生DRC0，不等于圆角/45°规范通过 | `geometry-style-audit.json` |
| 丝印/装配位号/使用标识/极性 | **未完成/OPEN**：全部151个自动attribute隐藏，独立STRING=0；无1脚、脚名、RESET/BOOT/LED/PWR标、板名版本、警告印字 | final geometry strings not present |
| 3D/DFM/板厂叠层/阻抗/热/载流/EMC | **OPEN/未做**：仅EDA默认2层叠层读回；USB受控90Ω未计算；无Gerber/钻孔/BOM/坐标导出、无实测 | 本报告边界 |
| 自动生成流程可复现性 | 半自动：生成/导出/补丁多为项目内专门脚本，且路由后有多次人工补丁与 EDA API 回写；不是一键可重跑流水线 | 见下节/README |

## 5. 产物索引（均在 `design/uno-r3-pcb/`）
- `pcb-design-brief.md`：设计输入/决策/风险。`placement-plan.json`：49件坐标/rot/职责/机械。
- `routing-policy.yaml` + `.json`：项目 policy v0.2（按实际路由回写；改动记录见下）。
- `workcopy/UNO-R3-PCB/`：唯一被修改的 EDA 工程。`design/backups/uno-r3-pcb-{pre-import,pre-route,pre-pour}/`。
- `scripts/01-import.js`,`02-pcb-snapshot.js`,`03-place.js`,`04-drc.js`,`05-shot.js`,`06-apply-routes.js`,`06a-clear-routes.js`,`07-diagnose-drc.js`,`09-move-r4.js`,`12-resize-a1-via.js`,`14-gnd-pour.js`,`16-gnd-stitch.js`,`17-rebuild-pour.js`,`23-final-geometry.js`,`route_uno.py`,`gnd-stitch-plan.py` 等。
- `evidence/`：每一步封装/回读/几何/DRC/审计 JSON，最终以 `final-geometry-reopened.json`、`24-drc-reopened.json`、`routing-policy-audit-reopened.json`、`geometry-style-audit.json`为准；中间 attempts1–16 保留供追溯。
- `shots/placement-full.png`：摆放完成（仅飞线未布线）EDA canvas render；`shots/final-routed.png`：布线与铺铜后 EDA canvas render（`dmt_EditorControl.getCurrentRenderedAreaImage(tab)` 仅作可视记录，不作为网表/DRC证据；尺寸794×402）。

## 6. 关键设计迭代与可追溯说明
1. 先摆好→导入→初始DRC只报NoConnection；尝试自研A*：首批因把NC焊盘当非障碍/把圆角焊盘按bbox矩形取接入点导致DRC NoConnection+Spacing，已修正后重来；早期 attempts 不保留在工程，只留离线 JSON 记录。
2. USB-C 与R3/R4/CC、D2 的0.5mm间距扇出极紧：最终把R4上移0.75mm，R3保持；VBUS_IN 从连接器右侧绕行；USB_DP/DN 走上下层分离/短路径；仍保留 USB长度偏斜4.8mm（USB_DP21.2/DN26.0mm），v0.2 policy把FS偏好阈值放宽到5.0mm并明确非阻抗签核。
3. +5V U1左近初版围住U1.5 GND，GND无法下via；重排 U1本地+5V走线（0.4mm）并把+5V底连改到x32.5，释放U1.5 GND via；U1.3 GND via避开D4 via；C13.2 GND受C13 RESET/A1 top/底A0/+5V包围，改底A1/C13绕线并将C13 GND via放(49.57,44.42)，同时将RESET主干y44.2→43.8。
4. 铺铜后仍有18个GND SMD pad未被铺铜覆盖；加16个stitch via+短top trace，后续又发现漏洞/孤岛（via42.2,43.6；C7/U3/U1.21 GND组），最终加自via42.2,43.6底到J2.6的0.3mm GND trunk及top link；所有改动保存→重铺→重开→DRC0。
5. 以上说明：DRC0是多次真实修复后的结果，不是一次生成。skill当前缺少覆盖此类反馈迭代的通用脚本/自动rip-up。
