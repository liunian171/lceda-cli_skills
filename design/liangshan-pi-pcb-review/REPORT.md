# 立创·梁山派开发板 PCB 复盘与 skill 补充

> 日期：2026-12-23  
> 目标工程：`D:\666WorkSpace\LCEDA_WorkSpace\立创·梁山派开发板`（用户新导入）  
> 取证方式：源文件只读解析 + **同哈希副本**的 lceda-pro 4.1.128 只读 API + 离线策略审计。  
> 结论口径：**【实测-read】**＝本次回读/源记录；**【推断】**＝由几何/丝印/型号推得，需原厂图纸/时序确认；**【OPEN】**＝未验证。

## 0. 先说结论

- 这是一块**高密度、四层、双面放置的 GD32F450 + SDRAM 开发板**：板框约 45×70 mm、85 个器件（Top 65 / Bottom 20）、2438 条直线、164 段圆弧、**1138 条独立 TEARDROP**、429 个过孔、9 个多边形铺铜；层叠回读总厚 62.994 mil≈**1.600 mm**，是物理量级正常的四层叠层。【实测-read】
- **最值得学的设计模式**：
  1. 典型 **Top/Bottom 信号 + Inner1 整层 GND + Inner2 分割电源/地平面** 四层方案；
  2. **SDRAM U2 放底层、几乎正对顶层 LQFP144 MCU U1** 的上下叠放，缩短并行存储互连，同时把 7 颗 100nF 去耦放到 MCU 背面投影内；
  3. **零 via-in-pad**（中心落 SMD 焊盘框 0/429）：高度密集的 QFP+TSOP 仍可用周边 dog-bone/过孔扇出，无需把盘中孔作为默认借口；
  4. **显式 TEARDROP** 1138 条，作为独立制造铜处理，不当作 ARC/弯曲弧；
  5. **EXMC/PE1 蛇形小弧**：164 段 ARC 全部集中在 12 个存储相关网，半径多为 0.127mm、±90° 交替小弧，总弧长约 38mm，明显是等长/延时调节用途（推断），不能按普通圆角半径规则误杀。
- **必须保留的警告**：这份导入副本在当前工具/规则下原生详细 DRC **failed 16 项**——1 个 Inner2 AGND↔5V 分割平面安全间距（9.9 mil < 10 mil）、14 个 Hole-to-Hole（对应 10 组近同址重复过孔，2 组三重 + 8 组双重，多出 12 个 via）、1 个 `Import Changes / Netlist Error`（原理图与 PCB 网表不一致）；且 API 无显式差分对对象。**它是布局布线风格参考，不是开箱即签核样板**；导入参考板必须先取证、再借鉴模式。

---

## 1. 工程与文档盘点

工程目录 6 个文件：

| 文件 | 说明 |
|---|---|
| `eprj3-intro.md` | 唯一的 Markdown 文档；与便携电源分析仪的 intro SHA-256 相同（`562c143f…`），仍是 `.eprj3` 格式说明，无本板电路/布线设计说明 |
| `立创·梁山派开发板.eprj3` | 工程索引；项目内嵌 README 仅有官方/资料链接与描述图；2 张原理图页 `core`、`interface`；1 个 PCB |
| `sch/Schematic/core.esch2` | 核心页；有 51 条 TEXT 注释（BOOT 设置、SDRAM、RGB565 8080 并口、TF 卡、FLASH、LED、DAPLINK、电源、TypeC、晶振等） |
| `sch/Schematic/interface.esch2` | 接口页；仅少量对象，文字“左边/右边” |
| `sch/Schematic/Schematic.ecfg` | 原理图配置 |
| `pcb/PCB.epcb2` | 5.30 MB；第 7499 行起为实际 `docType:"PCB"` 块（8276 条记录）；前部为内嵌封装库 |

原理图元件映射（实测属性）给出：`U1=GD32F450ZGT6`（LCSC Part Name，LQFP144），`U2=W9825G6KH-6I`（Manufacturer Part，SDRAM，底层），`X1=32.768kHz`、`X2=25MHz`、`L1=2.2uH`，另有 SPI Flash `U3`、USB Type-C `USB1`、DAPLINK `CN1`、TF `CARD1`、两个 40P 0.5mm FPC（`FPC1/FPC2`）、`P1/P2` 排针等。

---

## 2. 只读回读与原生 DRC

原件与副本 `pcb/PCB.epcb2` SHA-256 一致：`d3da81d3ee4032f2cee90a29abdca13b786a03046e0eaafc80da0d5229585317`（完整值见 `evidence.json.sourceSha256`）。用独立 headless 会话打开副本查询，未改原工程。

API 回读：`Component 85 / Pad 593 / Line 2438 / Arc 164 / Via 429 / Pour 9 / Polyline 222 / Fill 4 / Region 53 / String 101 / Dimension 7 / Attribute 287`；`getAllDifferentialPairs()` 返回 `[]`；`getStackup().totalThickness=62.994` mil。

原生 `pcb_Drc.check(true,false,true)` 详细结果：`getDrcResult.state="failed"`、`totalCount=16`：

| 类别 | 数量 | 证据 |
|---|---:|---|
| `Plane_innerPlane` / Safe Spacing | 1 | Inner2(层16) AGND 平面域 e5041 与 5V 平面域 e5040 最小 0.994mm≈9.9mil < 10mil |
| `otherClearance` / Hole to Hole | 14 | 全部 layer12 孔间；对应 via 中心近同址重复，见 §3.4 |
| `Import Changes` / Netlist Error | 1 | `PCB and schematic netlist does not match`（具体差异未由本探针展开，归 OPEN） |

> 这不一定是“官方板制造失败”的结论：工程来自旧年份、以当前 4.1.128 重新导入后重跑 DRC 可能触发新规则/旧网表漂移。无论根因如何，**当前导入副本不能写 DRC0，也不能直接当已验收样板**；应结合原厂 Gerber/最新工程版本/网表复核，而不是静默忽略或盲改。

---

## 3. 梁山派 PCB 的实测特点

### 3.1 板框/叠层/层职责

- 板框：圆角矩形，X 80.391..125.391mm（宽约 45.0mm）、Y 5.055..75.047mm（高约 69.992mm），圆角半径 150mil=3.81mm；四角有定位/安装孔 H1–H4（顶层）。
- 叠层（源 `LAYER_PHYS` + API `getStackup`）：Top 1.378mil / PP 18.898mil / Inner1 1.378mil / FR4 18.898mil / Inner2 1.378mil / PP 18.898mil / Bottom 1.378mil + 阻焊等；总 62.994 mil≈**1.600mm**。铜厚 1.378mil=0.035mm=1oz；这是正常量级，和电源分析仪的异常回读形成正反例。
- 内层类型：Inner1 id15 `PLANE` 名称 `GND`；Inner2 id16 `PLANE` 名称 `3V3`。
  - `LAYER_FILL,15`：29 个填充多边形项，net 全部为 `GND`。
  - `LAYER_FILL,16`：18 个多边形项：`3V3`4、`5V`8、`5V_DAP`1、`AGND`5——说明 **Inner2 虽名为 3V3，实际是分裂的多电源/地平面层**，不是单网整层；层名不能当实际唯一网络。
- 走线层：所有 `LINE`/`ARC` 只在 **Top/Bottom**（Top 1407 线/133 网；Bottom 1031 线/101 网）；无内层信号线。TOP 宽度分布：6mil 1056 条、5.5mil 27、8mil 29、10mil 248、15mil 12、20mil 27、25mil 8；Bottom：6mil 797、5.5mil 76、10mil 128、15mil 3、20mil 27。主力信号 6mil=0.1524mm；粗线 20/25mil 用于电源/地局部。
- 铺铜：9 个 `POUR`，全部 `POURED` 非空（Top 8 个、Bottom 1 个）：
  - GND：POUR11、POUR8、POUR3、POUR_GND(Bottom)；
  - 5V_DAP：POUR2、POUR_5VDAP；3V3：POUR4；5V：POUR_5V；`$1N98537`：POUR1（局部输出/电源网，具体功能 OPEN）。
  - 各 POUR 的已填 fragment 数为 8/3/19/7/9/10/112/59/5：GND Top POUR3 112、Bottom GND 59、Top 3V3 19、Top 5V 10 等；说明这些多边形与内层平面互补，密布过孔/开窗后形成大量铜岛/花焊盘。
- 53 个 `REGION`：多数为 `PROHIBIT:COPPER`（Top29、Bottom22）；另有 layer15 一个圆形 `PROHIBIT:PLANE`、layer16 一个 `COPPER/FILL/PLANE` 禁布——限制铺铜/走线避开特定区域/开孔，而不是普通走线。

**与电源分析仪对照**：电源分析仪是 L1 信号 + L2 GND + **L3 信号/电源混用** + L4 信号/功率；梁山派是 L1/L4 信号 + L2 GND + **L3 多网分割电源平面**。两种都能在原生 DRC/物理上成立（各有自己问题），所以 skill 应保留 `planeNetsByLayer`/`required_planes` 多网同层建模，而不是把“内层只能地或只能电源”写死。

### 3.2 双面高密度：SDRAM 在 MCU 背面，去耦电容在 MCU 下方

- Top 65 件：U1 GD32F450ZGT6 LQFP144、晶振 X1/X2、RGB/8080 FPC1/FPC2、USB1、TypeC/电源部分、5个LED、3个按键、DAPLINK CN1、排针 P1/P2、多数阻容等。
- Bottom 20 件：`U2`(W9825G6KH SDRAM)、`U3`(SPI Flash)、`C12–C18` 7 颗 100nF、`C23` 100nF、`CARD1` TF卡座、`D7/D8` ESD、`R3–R8/R11` 上下拉/串联、`R3–R7/R11` 等。
- **U1/U2 上下重叠**：U1 中心约(102.91,40.89)mm、Bottom U2 中心约(102.82,40.61)mm；用实际焊盘 bbox，U1 为 x91.41..114.41 / y29.39..52.40，U2 为 x96.28..109.36 / y29.96..51.26，X/Y 投影重叠约 13.08×21.30mm。U1 Top、U2 Bottom，中间隔着板子；这是有意用正反面缩短并行 SDRAM 互连、节省面积。【布局实测；是否满足热/装配/信号完整性另算】
- **Bottom 去耦在 U1 背面**：C12/C13/C14/C15/C16/C17/C18 的中心全部落在 U1 焊盘 bbox 投影内，距 U1 中心约 7.4–12.7mm；这些电容多数 3V3/GND 去耦，随 MCU/SDRAM 分布在底面。它们不是“孤岛”，而是贴近电源/地引脚、通过过孔连到平面与 MCU 的去耦网络（具体每颗对应哪个电源脚/回路需人工/电源完整性分析）。【实测位置/网络；有效性 OPEN】
- 高密度双面布局的优点：极短 MCU↔SDRAM 互连、双面利用、去耦靠近芯片；需权衡：双面回流/二次回流、背面大件/芯片与TF卡座焊接、装配/返修、热耦合、过孔扇出/测试可达性。

### 3.3 QFP+TSOP 扇出：429 个过孔、无盘中孔、混合小孔

- 429 个 via 全部 `viaType:NORMAL` 通孔；尺寸统计（源 mil→mm）：
  - 18/8 mil（外径0.4572/hole0.2032mm）：291 个；
  - 24/12 mil（0.6096/0.3048mm）：76 个；
  - 17.717/7.874 mil（约0.4500/0.2000mm）：59 个；
  - 20/10 mil（0.508/0.254mm）：2 个；
  - 17.717/8 mil：1 个。
  大部分使用比旧 ESP32-C3/JLC 常用 24/12mil 更小的 18/8mil 级过孔，说明**过孔尺寸是板厂能力/年代/工艺的函数**，通用 skill 不应硬编码 0.5/0.3mm 下限；需按项目 fab DFM 确认。
- **via-in-pad 检查：用实际回读焊盘 AABB（mil→mm）近似，429 个过孔中 0 个中心落在 SMD 焊盘框内（0/429）**；所有过孔围绕 QFP/TSOP 焊盘外侧/内侧线路的 dog-bone 式连接，密集扇出并不需要把过孔打在焊盘里。这为电源分析仪 94 个盘中孔提供反例，也支持“默认禁止未填充 via-in-pad，例外需工艺证据”的通用策略。
- 过孔网络：GND 193、3V3 36、5V_DAP 16、5V 7、LED3 4、AGND 4、A3V3 4、PC2 3 等；过孔密集在电源/地去耦与信号换层。
- **重要缺陷：10 组近同址重复过孔**。以 0.005mm 容差，`PC2` 三重、`EXMC_A0` 三重、其余8组双重（LCD_DE、EXMC_A3/A2/A1/A4/D11/D1/PE1）；总过孔429、唯一中心418、多出12个。对应原生 DRC 14条 Hole-to-Hole（2×C(3,2)+8×C(2,2)=14），位置/网络逐项吻合。说明导入工程可能带有历史重复 via，必须机检去重；不是“多打几个孔更稳”。

### 3.4 存储总线等长弧、普通弯角风格与泪滴

- **蛇形等长弧**：164 段 `ARC` 全部集中在 12 网：
  - Top（124段）：EXMC_A2 18、EXMC_A3 16、EXMC_A1 16、EXMC_D0 16、EXMC_D1 16、PE1 12、EXMC_A0 8、EXMC_D14 8、EXMC_D6 7、EXMC_D15 7；
  - Bottom（40段）：EXMC_A4 20、EXMC_A5 20。
  - 所有弧宽 6mil（0.1524mm）；角度仅 +90°（81）/ -90°（83）；半径仅约0.127mm（130段，5mil）、0.254mm（19段）、0.190/0.191mm（15段）；总弧长约 **38.0mm**。
  - 例：`EXMC_A2` 的弧在 x≈104.398→102.112mm、y≈33.75–34.26mm 之间连续左右 U 形弯，半径0.127mm；是典型蛇形线/延时调节，不是普通走线圆角。`EXMC_D0/D1` 等也在 MCU/SDRAM 投影区内部或外围打弯。
  - 计入真实弧长后的有效长度（线+弧）：
    - EXMC_A0=16.005、A1=15.699、A2=15.404、A3=15.425、A4=15.002、A5=14.721mm → A0..A5 spread **1.284mm**。其它 EXMC_A6–A12 约19–37mm，数据 D0=26.19/D1=25.08/D6=33.82/D14=27.88/D15=26.90mm 等并不全部相等；PE1=16.58mm（含弧4.79mm）。
    - 说明有**局部等长/延时调节意图**，但没有原厂时序/约束文档，不能确认哪些网应成组、目标值/容差、是否满足 SDRAM 时序。本次在示例 policy 中只把几何上明显同族的 A0–A5 作为推断组，容差1.5mm（待确认），输出 `ROUTE_LENGTH_GROUP_OK` 只代表几何极差，不是时序签核。【推断+OPEN】
- 普通布线与弧的区别：梁山派除蛇形弧外不使用大半径圆角；主要是横竖/45°/少量其他角度直线。直线走向：Top H397/V393/45°573/其他斜44；Bottom H238/V299/45°460/其他斜34；**98 条斜线长度 >3.5mm**（最长 A3V3 13.35mm、LED4 10.59、LED3 10.18等）。旧 `pcb-route-geometry-audit.py` 的紧档会大量误报；必须按网络类别/弧角色区分。
- **显式 TEARDROP**：源 `TEARDROP` 记录 **1138** 条：Top 755 / Bottom 383；覆盖 132 个网络、不同 refs 1706 个（refs 是引用实例，不是器件数）；典型路径是焊盘/过孔连接的楔形铜。它是**独立制造铜类型**，不是 ARC，不应参与弯曲半径或等长长度。若用旧式只读 lines/arcs 几何，完全看不到这批 DFM 铜。
- 差分对：API `getAllDifferentialPairs()` 为 []，无显式差分对；USB1 数据脚在 PCB 中被标为 LCD_R4/R5，网表也不匹配。因此本板**不作为 USB/差分/SI 布局范例**；只参考其密度/平面/存储布线/泪滴等模式。

### 3.5 连线逻辑：同一个网络怎么长，不同网络怎么共处

> 证据：`analyze_wiring_logic.py` → `wiring-logic.json`。同网拓扑是把线段/弧**端点**按层聚为节点、通过焊盘外框（同网）与过孔铜径连接层1/2后成图（0.03mm端点簇、0.28mm过孔半径近似）；异网间距是**同层直段 LINE 对**的铜边到铜边距离（中心线距离减半线宽之和），不含弧/泪滴/焊盘/过孔/铜皮。拓扑/间距是近似分析，不替代 EDA 连接性/DRC。含蛇形弧的个别网（如EXMC_A0）图可能因相邻小弧过近产生伪分支/伪环，不据此下结论。

**同一个网络（同网）的走线规律**

1. **简单信号以“点到点或主干+短分支”为主，不刻意绕成星形/网格。**
   - 133个含焊盘的网中，约122个的端点/弧/过孔图只形成1个含走线的连通簇；多数是点对点或单主干链。
   - `EXMC_D0`：单连通树，45节点/44边/cycles=0，1个度3分叉，3个终点 `U1.85`、`U2.2`、`FPC1.13`，2个过孔——从MCU出来一支到SDRAM、一支到FPC/排针复用节点；不是两段互不相关的线。
   - `EXMC_D2`：单树，4个终点 `U1.114/U2.5/FPC1.15/P2.3`，2个度3分叉（19边/20节点），共享主干后分别喂给SDRAM与FPC/排针；`EXMC_D3` 同类。
   - `RESET`：单树26节点25边，2个度3分叉，6个焊盘 `U1.25/P2.33/R19.1/C30.1/SW3.3/SW3.4`——复位网络把主控、排针、RC复位、按键作为一棵树的不同终端/抽头。`BOOT0` 是5焊盘单链/带抽头（0分叉、1个via）而非把每颗电阻/排针各自全连一遍。
   - 结论：**同一网络的每段铜必须构成一个连通树/受控多端拓扑**；器件分支在节点处T接，不是“每个器件单独拉一条直线回源”。分支点通常落在焊盘/过孔/已有走线端点，分叉角度多为45°/90°/圆滑；本板信号树绝大多数无闭合环。多端总线（EXMC共享到SDRAM与FPC/P排针）是特意复用的共享总线，是否允许长stub/需要拓扑/端接须按SI评估，不能只凭连通。

2. **电源/地不走“一棵长树”，而是“许多局部簇 + 平面/铺铜/过孔缝合”。**
   - 3V3：63个焊盘，近似图分成约43个节点簇（其中38个含短走线）；典型局部对是 `C25.2↔U1.62`、`C21.1↔U1.72`、`C26.2↔U1.39`、`C19.1↔U1.131`、`C7.1↔U1.121`、`C22.2↔U1.52`、`C13.2↔U2.49`：每个去耦电容先与它服务的电源脚形成很短的点对点/分支，然后经via/过孔/内层3V3平面等与全局网相连。
   - GND：98个焊盘，近似176个含走线局部簇（大量仅几段甚至单焊盘），另有193个GND过孔与3层地铜；`C26.1↔U1.38`、`C7.2↔U1.120` 等类同。GND/3V3的全局连通靠平面/铺铜汇合，不是把几十个脚串成单个长链。H拓扑图里出现多个“小岛”并不自动是开路——需连同via/pour/plane判断；所以“净连通/DRC连接性”与“同网局部树形”、“去耦回路质量”是不同层次。
   - 这支持同网规则：局部功率/去耦尽量短、直接、单点分支到平面；不要为了少via把去耦拉成一长串，亦不要因物理上是多岛就误报断网（要验证平面/铺铜连接）。

3. **跨层/端接：同网内换层由过孔承担，信号多在Top/Bottom之间换一次；分支/延时弧复用同一网。**
   - EXMC 32个网共用62个过孔，多数数据/地址网1–3个via（例如D0/D1各2、D2/D3各2、D11 3等），既作Top→Bottom的SDRAM互连，也作到FPC/排针的分支点；GND193、3V3 36等与平面/去耦相关。
   - 蛇形弧不是另一网，而是同一网铜链上的延时段：`EXMC_A0–A5/D0/D1/D6/D14/D15/PE1`；同一网允许在主干中插入圆滑小弧，不能将弧误认为独立网络/泪滴。当前策略用 `arcRole:"serpentine"`+`length_tuning` 验实际铜长。
   - 同一网的分支可以含器件焊盘/测试排针/保护/RC多个终端；应逐端核对（本板LCD_R4/R5、BOOT0等即多pad）。注意本副本网表不匹配，不要从LCD_R4/R5的“含USB1焊盘”推真实USB连接。

**不同网络（异网）的走线关系**

1. **同层异网：严格保持规则间距，不交叉、不借用对方铜。**
   - 近似直段铜边-铜边间距：**最小约0.15239mm≈6mil**；<0.1524mm的直段对=0；<=0.1524mm约13对（计算精度边界），<=0.20mm有160对（3219对<=0.5mm）。即高密总线大量贴到规则最小值，但未压到更小；此统计不含弧/焊盘/过孔/铜皮，不能替代DRC，不过原生DRC没有报走线Clearance（只有平面间隔等16项）。
   - 最近距离全是同层并行总线相邻网：Bottom `LCD_R4/LCD_R5` 线宽0.1397mm、边距0.1524mm（中心距≈0.292mm）；Top `EXMC_D2/D3` 线宽0.1524mm、边距0.1524mm（中心距≈0.305mm）；还有 `EXMC_D0/D15`、`LCD_G3/G7`、`PE5/PE6` 等贴线。**并行总线可统一pitch紧排，但6mil间距只是规则底限，不等于SI/串扰合格**；长并行段/高速边沿需按3W/串扰/参考层/包地评估，不能把它当所有网络的默认间距。
   - 同层异网直段无交叉（最小边距>0）；布线遇到阻挡用**换层**而非压线。异网焊盘/过孔/平面仍由DRC/铺铜隔离；原理图网络名/属性不同也绝不能靠重合铜或叠孔“连起来”。

2. **异网跨层：Top/Bottom可自由交错，靠内层完整/分割平面隔离并承担回流。**
   - 本板全部信号只在Top/Bottom；直段统计得到约**1600个Top-Bottom异网交叉点、1272对不同网络**（只算直段几何相交，不含弧/焊盘/过孔/铜皮）。例如 `LCD_R5` 在Top会穿过底部不同网走线，`GND`局部线/Bottom也会被Top穿越——这些**不是短路**，因为两层之间还有Inner1/Inner2平面。两层异网不需要绕到“同层完全不交”；只要各自换层via正确、未被平面隔离问题破坏。
   - 代价是：异网跨层耦合/串扰、回流路径改变、分割平面跨越（本板Inner2是分割电源/地）、过孔stub/回流孔；因此“可以交叉”不等于“可以随便平行+不做参考”。关键网应优先同层相邻完整参考并少via，避开平面分割；本板原生DRC平面间隔/网表问题也提示内层并非自动安全。

3. **异网与同网的分界规则**
   - **同网**允许/需要：多点T分支、树枝合并、从电源/地平面多点馈入、同一链上蛇形延时、合适处换层、teardrop增强；不允许：无意的孤立铜/漏连、重复via/重叠drill、用未验证的飞线当完成、把不同角色接到同网（网表错）。
   - **异网**必须：同层≥clearance并尽量给长并行/高压/敏感网更多间距；同层不交叉（用via换层）；不同层可交叉但保持参考连续性/足够地回流；独立网络/焊盘/铺铜不通过重叠短路（DRC）；平面分割域保持间距。
   - **同样的线宽/间距并非全部相同**：梁山派信号6mil/间距6mil、局部电源20/25mil；电源分析仪模拟信号Top-only/0via、强电流铺铜等，都是按网络角色给不同拓扑/铜宽/间距。这正对应 skill 的 `classes/nets/length_tuning/via_integrity/pour/reference` 策略，而不是一张固定布线模板。

---

## 4. 对新 skill 的增量结论

### 4.1 值得补充/已经补入通用层的内容

1. **蛇形/等长弧是第一类独立几何角色**：不能把所有 `ARC` 都当普通拐角弯曲半径检查，也不能把蛇形弧的 5mil 小半径按旧 0.15mm 下限误杀。新增 `arcRole:"serpentine"` 契约与 `length_tuning.groups`（真实铜长含弧、组内极差/缺失检查），并把它与时序/阻抗验证边界分开。旧低层几何审计已注明默认紧档非通用；对新板需用 policy/role 分类或覆盖阈值。
2. **TEARDROP 是一等统计对象**：EasyEDA 源有独立 `TEARDROP`；新几何契约 `teardrops[]` 与审计 `checks.teardrops` 已加。不能让适配器把 TEARDROP 当 ARC/丢失；不能把它计入等长长度；是否添加/重生成留作 DFM 决策。
3. **过孔完整性机检**：新增 `via_integrity`、`ROUTE_COINCIDENT_VIA_GROUP`/`ROUTE_COINCIDENT_VIA_DIFFERENT_NETS`/`ROUTE_VIA_HOLE_OVERLAP`。梁山派真实抓出10组近同址重复孔、多出12孔，与原生DRC14 Hole-to-Hole精确对应。补足了此前只看 via-in-pad/数量，不看重复/叠孔的缺口。
4. **分割平面层不能只按层名/单网**：新增 `planeNetsByLayer` 输出与多网 `required_planes` 示例；文档明确同层多网电源平面合法但要查区域间距（梁山派 AGND↔5V 9.9mil<10mil 的原生 DRC 是实证）。`stackup` 量级/厚度正常1.600mm与电源分析仪异常0.177mm形成正反例。
5. **过孔尺寸/盘中孔的对照政策**：梁山派 0/429 盘中孔、以0.45/0.20mm级小通孔完成高密度 QFP+SDRAM，反驳“高密必须盘中孔”；同时其小孔尺寸与电源分析仪0.61/0.305mm不同，说明 via 尺寸必须板厂/项目化，policy 不硬编码。
6. **双面高密度布局模式**：补入 domain guidance：存储/MCU 正反面重叠、背面去耦、二次回流/装配/热是专项评审项；`assembly.plan:double_sided` 示例从实际65/20回读。不能因双面看起来省面积就忽略制造/热/可测性。
7. **导入参考板完整性**：文档新增“先取证再借鉴”：同哈希副本→原生DRC→网表对比→版本/失败记录；参考板只提供模式，不自动等于正确/可制造。梁山派演示了 DRC failed16 但几何上仍有很多可学之处，不能二选一（既不能盲抄也不能因失败不学习）。
8. **测试/示例**：`examples/pcb-routing/policy-liangshan-example.yaml` + `design/liangshan-pi-pcb-review/{export_policy_geometry.py,analyze_target.py,target-geometry.json,evidence.json,policy-audit-example.json,REPORT.md}`。新审计在该例：`FAIL 11` = DRC_VIOLATIONS 1（原生16项）+ 近同址过孔组10；`ROUTE_LENGTH_GROUP_OK`1（A0–A5示例组）；`viaInPad=0/429`、`teardrops=1138`、`serpentine` role生效、原生DRC failed如实输出；**没有 waive 任何违规**。
9. **连线逻辑补入通用规范**：`docs/pcb-routing-policy.md` §5.8 新增“同网拓扑/异网共处”规则：点对点/主干树/多点共享总线/电源地平面分布式局部簇的分类；T分支在设计节点、同网不造无法解释的环、去耦先近目标脚再平面、异网同层保持clearance不交叉、异网跨层可交错但须参考/回流/串扰、并行pitch贴规则底限并非SI合格。配套 `analyze_wiring_logic.py`→`wiring-logic.json`（近似端点图/直段间距）；明确这些拓扑质量不能靠当前离线统计或DRC0自动判定。

### 4.2 仍不应自动化/仍是 OPEN 的专项

- 蛇形等长的正确分组/目标延时/传播速度/串扰/阻抗/长度补偿模型需 GD32 EXMC 与 SDRAM 数据手册+叠层仿真/样机；本次仅几何长与组内极差。
- 四层实心/分割平面的**区域间距/热/载流**、关键网参考面连续性、跨分割处回流路径不能仅靠本审计 PASS；梁山派本身重跑 DRC 就抓出平面间隔。
- 双面 MCU/SDRAM 叠放的热耦合、返修、二次回流/焊膏/钢网、测试可达性未实测。
- USB/D+/D-/网表映射异常及 Netlist Error 的根因未定位（需要原厂原版工程/原理图网表/PCB同步复核）；不要用本副本的 USB1 网络名/引脚判断真实电路连接。
- 1138 个 TEARDROP 的覆铜质量/面积/与焊盘的DFM关系、小过孔0.2mm孔的板厂能力/成本/可靠性需板厂确认。

---

## 5. 证据索引与复现

- `probe-output.json`、`pads-output.json`：副本只读 API 回读；`probe-output.json` 中 `value.pcb.drcResult` 为16项原始violations，`value.drc` 为 detailed 分组。
- `analyze_target.py` → `evidence.json`：板框/叠层/层填/器件面/线宽/弧/泪滴/过孔重复/DRC/策略示例的结构化汇总。
- `analyze_wiring_logic.py` → `wiring-logic.json`：同网端点/焊盘/过孔图的拓扑（示例EXMC_D0/D2/RESET/BOOT0、3V3/GND局部簇）、异网同层直段间距分布/最近实例、Top-Bottom异网直段交点数；近似统计，非DRC。
- 丝印/过孔位置专项：[`SILK-VIA-REPORT.md`](SILK-VIA-REPORT.md)、`silk-via-evidence.json`、`analyze_silk_vias.py`；通用规则沉淀到 `docs/pcb-silkscreen-and-via-layout.md`。
- `export_policy_geometry.py` → `target-geometry.json`：mm 通用几何；164 ARC标`roleBasis`，1138 TEARDROP独立；LAYER_FILL按层/net/多边形项保留；原生DRC违规传入。
- `render_board.py` → `renders/`：自制只读概览（Top/Bottom/合成、全景与 U1/U2近景），**非EDA截图**，仅用于定位扇出/蛇形/上下叠放；Pad/线为源数据+API焊盘，不作为签核图。
- `policy-audit-example.json`：用 `examples/pcb-routing/policy-liangshan-example.yaml` 跑出的策略审计示例结果；目标有真实DRC违规，示例故意不能PASS。
- 复现命令：
  ```bash
  python design/liangshan-pi-pcb-review/export_policy_geometry.py
  python scripts/audit/pcb-routing-policy-audit.py \
    --geometry design/liangshan-pi-pcb-review/target-geometry.json \
    --policy examples/pcb-routing/policy-liangshan-example.yaml \
    --out design/liangshan-pi-pcb-review/policy-audit-example.json
  python design/liangshan-pi-pcb-review/analyze_target.py
  ```
- 原件未被修改；副本 headless session 已关闭、`workcopy/` 临时目录已删除（收尾后）。原工程哈希与副本哈希一致。

### 5.1 与上一轮通用 skill 的关系

上一轮 `docs/pcb-routing-policy.md` 已建立网络类/铺铜/参考面/过孔/测试点/DRC门；本轮**只增补梁山派暴露的增量**，不推翻原设计：

- 保持 “板子差异→policy 数值不同”：电源分析仪的层角色、半径≈3W、via-in-pad等不做普适化；梁山派也不把0.1524mm线宽/0.2mm孔/小蛇形弧半径当通用默认。
- 新字段/代码均有测试（`tests/test_pcb_routing_policy.py` 20例通过；与摆放、旧几何总计42例通过；全量339例仍为2例既有无关失败）。
- 目标/原件/副本未修改任何 EDA 设计；脚本仅离线只读证据/分析。
