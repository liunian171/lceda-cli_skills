# PCB 布局/丝印可制造性断言（L-172，UNO R3 用户反馈）

> 触发：用户指出已交付 UNO R3 PCB 的 12 类问题，并要求每项用断言明确查出、查明 skill 为何未生效。
> 实现：`scripts/audit/pcb-layout-quality-audit.py`（FAIL 非零） + `design/uno-r3-pcb/layout-quality-spec.yaml` + `tests/test_pcb_layout_quality_audit.py`；已接入 `pcb-release-gate.py` 的 `layoutQualityChecks` 硬项。
> 旧板实测：`design/uno-r3-pcb/evidence/layout-quality-old-fail.json` = FAIL 279 errors；`release-gate-old-with-layout-quality.json` = FAIL failedChecks=[layoutQualityChecks]。**旧板尚未重排，不得再称 releaseReady。**

## 1. 总根因
1. **规范写了但没有硬门禁**：P-05b 封装丝印↔焊盘/丝印已有 `pcb-footprint-silk-audit.py`，但脚本永远 return0、无 ok 字段，也不在 release gate；我只跑了 referenceSilk 的“每个 ref 有字符串”就宣称丝印通过。
2. **referenceSilk 口径太弱**：`--min-mm 0.45`、任意层、只查 ref 存在；没有“同贴装面、距本体≤3mm、用户丝印≥默认1.0mm、接口逐脚标签”检查。我把全部 ref 做成 Bottom 索引表是规避了缺位号，不是可用装配丝印。
3. **几何摆放自检只算焊盘净空**：我检查 pad↔pad/hole/via，却没把封装自带丝印、丝印↔丝印、文字墨迹框纳入布局/布线前约束；也没有量化的文字 bbox 模型与碰撞断言。
4. **缺产品级布局约束**：板目标尺寸、孔到两相邻边等距、边缘接口中心线对称、同数排针同轴、声明对齐组、每 GND SMD pad 独立就近 via、放置顺序/优先级均未成为输入或断言；旧计划只有坐标，无 placementOrder/priorityClass。
5. **验收叙事过度乐观**：releaseReady=true 只代表旧 gate 覆盖的离线项；它不能推出布局/丝印可制造。本次把新项设为 releaseReady 的必要条件，旧板立即 FAIL。

## 2. 逐项问题 → 断言代码
| # | 用户问题 | 断言（新 audit / gate） | 旧板实测 | 规范缺口/修正 |
|---|---|---|---|---|
|1|C8 焊盘在晶振/他件丝印内，丝印压焊盘焊接冲突|`LQ01_FOREIGN_SILK_OVERLAPS_PAD` / `LQ01_FOREIGN_SILK_TOO_CLOSE_TO_PAD`（foreign silk ink↔pad <0.15mm）|3 overlap+27 too-close；含 Y1→C8.1 gap0.0596、C8→U1.4 -0.012、U3→C12.1 -0.0762|P-05b 已有；原脚本不参与 gate、不失败。现 gate 自动跑 footprint-silk-audit并硬判。|
|2|用户需读的丝印/IO 字体太小|`LQ02_SILK_FONT_BELOW_DEFAULT`（font<项目默认floor=1.0mm，层3/4所有board STRING）|101/102条低于1.0：49 refs0.7201、38 labels0.8001、12 labels0.7、2 notes0.65；仅标题1.1001|原 reference audit默认0.45且只查refs。项目spec silk.minFontMm=1.0；功能标签按默认可读性，不再用极小字硬塞。|
|3|J6 IO 没有上层丝印|`LQ03_TOP_FUNCTIONAL_LABEL_MISSING` / `LQ03_FUNCTIONAL_LABEL_NOT_NEAR_PIN`（spec逐ref/pin/text，top，墨迹距对应pad≤3mm）|J6六脚全部无近旁top字：最近的同名文本距pad22.3–43.7mm|原审计没有接口pin标签覆盖模型。现 spec.functionalLabels 列J2–J7逐脚；缺/不近即ERROR。|
|4|C12 与 U3 丝印干涉|`LQ04_SILK_SILK_OVERLAP` / `LQ04_SILK_SILK_TOO_CLOSE`（foreign footprint silk ink↔silk <0.15mm）|14 overlaps+5 gap<0.15；C12↔U3 -0.1524，另有LED/R6–9、TP邻对、C8/Y1、C2/C9、F1/U5、C10/R3、C11/C6|原P-05b已能报，但没进gate。现按owner pair硬判；另增board STRING墨迹↔pad、STRING↔STRING碰撞。|
|5|位号全放背面且不对应焊盘|`LQ05_REFERENCE_WRONG_SIDE` / `LQ05_REFERENCE_MISSING` / `LQ05_REFERENCE_TOO_FAR`（同贴装面、墨迹距本体pads≤3mm）|46 refs only wrong side(bottom)；3个top D1/D2/D3只是被同名IO标签误配且距本体27–56mm|原 referenceSilk只查任意层有字符串，被我用于Bottom索引表。现要求同面就近；隐藏补偿waiver不能冒充可见近位号。|
|6|USB等元件缺对称、未居中|`LQ06_SYMMETRY_DEVIATION`（声明refs中心相对板中心线偏差≤tol）|J1 y=32 vs board center26.67偏差+5.33mm；J7 y=17偏差−9.67mm|原无 symmetryGroups 输入/断言。UNO spec声明J1/J7对板水平中心线；新板J1/J7均需y=21。|
|7|板不够紧凑，目标58×42mm|`LQ07_BOARD_WIDTH_NOT_TARGET` / `LQ07_BOARD_HEIGHT_NOT_TARGET` / `LQ07_BOARD_AREA_EXCEEDS_TARGET`|旧68.58×53.34=3658mm²，目标58×42=2436mm²；超1222mm²(+50.2%)，宽高均不合|原plan无目标包络。spec.boardTarget 58×42±0.05；后续布局必须按目标重排，不是只改outline。|
|8|C10 应与 R3/R4 一起左右居中|`LQ08_ALIGNMENT_GROUP_MISALIGNED`（铜焊盘union AABB中心，声明axis+tol）|R3=9.501,R4=9.501,C10=10.499，spread0.998mm>0.05|原pad-axis只WARN近轴候选，无项目声明对齐组。spec.alignmentGroups usb_cc_cluster [R3,R4,C10] axis=x。|
|9|GND pads应各自就近打via，不必pad间串线|`LQ09_GND_PAD_NO_DIRECT_VIA`（每SMD GND pad能直接到≤2.5mm同网via，路径不得先经另一SMD pad）|14个pad无独立直达via：C2.2,C4.2,C9.2,C10.2,C11.2,J1.B1A12,LED1.1,LED2.2,R3.2,TP5.1,U1.3,U5.2,U5.4,U5.5；15个有直达|原viaPlacement只查已存在via是否贴pad，不保证每pad覆盖，我用了pad串线+远端trunk。现规范优先每pad就近fanout via；审计按GND track graph直达性。|
|10|四角安装孔到相邻两边直线距离应相等|`LQ10_MOUNTING_HOLE_EDGE_DISTANCE_UNEQUAL`（|min(x,W-x)-min(y,H-y)|≤0.05mm）|H1/H2: dx4.0 vs dy4.5；H3/H4: dx4.0 vs dy4.54，四孔全FAIL|原无断言。新板候选四孔(3.2,3.2),(54.8,3.2),(3.2,38.8),(54.8,38.8)两边均3.2。|
|11|J2/J4同数排针丝印/中心不对齐|`LQ11_EQUIVALENT_HEADERS_MISALIGNED` / `LQ11_HEADER_GROUP_NOT_EQUIVALENT`（同pin数，声明轴中心差≤tol）|J2 x=17.050,J4 x=16.050，差1.001mm；均8pin|原无“同数排针同轴”组断言。spec.headerAlignmentGroups [J2,J4] axis=x。|
|12|摆放有没有按顺序/优先级|`LQ12_PLACEMENT_PRIORITY_MISSING` / `LQ12_PLACEMENT_ORDER_DUPLICATE` / `LQ12_PLACEMENT_ORDER_NOT_CONTIGUOUS` / `LQ12_PRIORITY_ORDER_INVERSION` / `LQ12_PLACEMENT_PLAN_*`|旧plan49件全无placementOrder/priorityClass→49 missing|原规则有抽象priority_order但plan无机器字段。现spec.classes=mechanical_io→power_protection→core_mcu→clock→decoupling→indicator→interface_pullup→testpoint；要求每件正整数唯一连续order、class单调不逆序。它保证过程可审计，不声称数学最优。|

## 3. 程序化丝印范围/空间
- 新增 `text_bbox(s)`：按当前实测 mm fontSize、lineWidth、字符数、alignMode、rotation 估出保守墨迹包围盒（advance≈0.62×font、高≈1.05×font+stroke，90°旋转交换宽高），用于 STRING↔焊盘、STRING↔STRING 距离；输出bBox到错误detail。它不是EDA官方bbox，最终仍需1:1渲染/板厂DFM；但对可读默认字号与常规无衬线字体足够做布局净空门禁。
- 封装自带丝印用已有 `pcb-footprint-silk-audit.py` 从`.epcb2` FOOTPRINT内层POLY变换到世界mm，真实笔画宽度/圆弧近似；新gate在给`--pcb-file`时自动生成`*.footprint-silk.json`，新审计消费并硬判。
- 后续重排必须在放置元件前同时检查：外封装丝印↔他件pad/silk、板级文字墨迹↔pad/文字、孔/via、同面参考位号近本体、默认字号与功能标签；发现无丝印空间应移动元件而不是缩字/把位号丢背面。

## 4. 门禁新契约
```bash
python scripts/audit/pcb-release-gate.py --geometry <geometry.json> --policy <policy.yaml> \
  --snapshot <snapshot.json> --placement-plan <plan.json> --layout-spec <spec.yaml> \
  --pcb-file <PCB1.epcb2> --out <gate.json>
```
- 完整 `releaseReady=true` 必须同时 `snapshotChecks=RAN` 且 `layoutQualityChecks=RAN` 且全项 ok。
- 只传 snapshot 不传 layout-spec：`FAIL failedChecks=[layoutQualityChecks]`；只传 layout-spec 缺snapshot/plan/pcb：FAIL。`--allow-partial` 仅开发，`verdict=PARTIAL, releaseReady=false`，missingChecks含layoutQualityChecks。
- `layoutQualityChecks` 是独立硬项，不替代原生DRC/geometry/policy，也不被它们的PASS抵消。

## 5. 测试与旧板证据
- `tests/test_pcb_layout_quality_audit.py`：14 tests，baseline PASS + 每项 #1–#12 的失败码（含文本bbox碰撞）；`tests/test_pcb_release_gate.py`：5 tests，验证缺layout spec硬FAIL、snapshot+layout可full PASS。
- 旧板实际 `layout-quality-old-fail.json` 279 errors（各代码计数见上表/文件）；`release-gate-old-with-layout-quality.json` 明确 `releaseReady=false, failedChecks=[layoutQualityChecks]`。
- **旧板还没有按新规范重排/重布**：本文件是断言与门禁修复，不是板子修复完成声明。后续要按58×42目标重排并重新DRC/全gate。


## 6. L-183 通用断言总表（用户2026-12-24要求）
- **元件对齐**：`LQ08_ALIGNMENT_GROUP_MISALIGNED` / `LQ08_ALIGNMENT_COMPONENT_MISSING`，spec.alignmentGroups 任意 refs/axis(x|y)/toleranceMm，按铜焊盘 union AABB 中心测量，不含硬编码位号；`LQ11_EQUIVALENT_HEADERS_MISALIGNED` / `LQ11_HEADER_GROUP_NOT_EQUIVALENT` 专查同 pin 数排针/排母组；`pcb-pad-axis-alignment-audit.py` 仍作同向近轴候选 WARN。
- **螺丝孔等距**：`LQ10_MOUNTING_HOLE_EDGE_DISTANCE_UNEQUAL`，对所有 plan.holes 计算到最近竖边/横边的直线距离，|dx-dy|>tolerance 即 ERROR；通用任意板框/孔数。
- **排针排母对齐**：`LQ11_*` 校验组内 pin 数相同（否则 NOT_EQUIVALENT），同 pin 数组内铜焊盘包络中心在声明 axis 的 spread≤tolerance，否则 MISALIGNED；UNO 用 [J2,J4] axis=x。
- **布局/布线优先级门禁**：摆放 `LQ12_PLACEMENT_PRIORITY_MISSING/ORDER_DUPLICATE/NOT_CONTIGUOUS/PRIORITY_ORDER_INVERSION`（每件 placementOrder 正整数唯一连续 + priorityClass 不逆序）；布线 `LQ14_ROUTING_PRIORITY_MISSING` / `LQ14_ROUTING_ORDER_DUPLICATE` / `LQ14_ROUTING_PRIORITY_CLASS_INVALID` / `LQ14_ROUTING_PRIORITY_MISSING_CRITICAL_NETS` / `LQ14_ROUTING_PRIORITY_INVERSION`（plan.routingOrder + routingPriorityClass；spec.routingPriority.classes 内类别按序单调，且 criticalNets 必须先于任何非关键网）。
- **丝印与元件布置同阶段**：`LQ13_SILK_PLACEMENT_NOT_CODESIGNED`（spec.workflow.silkCoDesignRequired=true 时，plan.workflow.silkCoDesign.stage 必须是 placement/placement_stage/co_design 且有非空 silk plan 引用）；同时 LQ01–LQ05 的封装丝印/文字 bbox/默认字号/功能标签/近位号在布局门禁即判，不能等布线后补丝印。
- **门禁**：以上均在 `pcb-layout-quality-audit.py` 内，`pcb-release-gate.py` 的 `layoutQualityChecks` 硬项统一执行；单测 `tests/test_pcb_layout_quality_audit.py` 17项通过。UNO spec 已启用 workflow.silkCoDesignRequired、routingPriority.required 与 classes；实际 r2 plan 已补真实 routingOrder/routingPriorityClass（39网），但类别顺序仍报 LQ14_ROUTING_PRIORITY_INVERSION 22（USB-first 不等于全类单调），丝印同阶段方案仍缺，故报 LQ13 1，需整改后才算按新规范完成。
