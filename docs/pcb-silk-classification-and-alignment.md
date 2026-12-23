# PCB 丝印分类、对齐与字号断言（LQ15）

> 2026-12-24 用户反馈：J2/J3 一直没对齐；需补丝印与元件/焊盘对齐或居中；按用户交互元件分类丝印；位号/用户丝印的字号、方向、正反面、距离与封装丝印避让规则要可机判。

## 1. 与既有流程的关系（先看这里）

| 之前流程步骤 | 与本轮丝印断言的关系 |
|---|---|
| 开工前要求基线门禁 / `pcb-kickoff-checklist.md` K6 | 在写 PCB 前就把“用户交互元件清单 + 丝印分类 + 全部必加丝印 + 字号/方向/正反面政策”写进 `pcb-requirements-summary.md` §7；本文件是这些要求的机判实现。 |
| PCB 布局阶段 LQ13（丝印与布置同阶段） | 丝印与摆放一起定：布局时就要给丝印留空间、定锚点，不允许布线后才补；`workflow.silkCoDesign.stage=placement` 仍为硬项。 |
| 摆放优先级 LQ12 / placementOrder | 邻近元件密集（排针 J2/J3 等）时，先定摆放和丝印槽位；无空间才允许背面补偿（须在 spec 具名 `backsideAllowedRefs`）。 |
| 元件对齐 LQ08 / 排针 LQ11 | LQ11 只比“同 pin 数”排针；**不同 pin 数的同一板边排针行**（J2 1x8 vs J3 1x6）必须用 `alignmentGroups` 行组（axis=y）另行约束；本轮 UNO 加 `top_header_row_j2_j3`、`bottom_header_row_j4_j5`，J2/J3 实测 0.30mm 偏差被抓出。 |
| 丝印 LQ01–LQ05 | 保留：封装丝印/焊盘间距、板级文字避碰、最小字高、功能标签存在/就近、位号同面/距离。本轮新增 LQ15 是其上层的分类与对齐规则。 |
| via-in-pad / routing policy 等 | 不相关；丝印规则不改变 routing policy / 电气验收，只是 layout-quality 硬门禁更完整。 |

## 2. 分类（必须在 requirements summary 列出）

- **用户交互元件** `silk.interactionComponents`：J1 USB、J2–J7 排针/排母、LED1–LED4、SW1、TP1–TP6（UNO）。
- **元件位号丝印**（reference class）：每个元件必须有一个可见位号；spec 存 `silk.classification.reference`。
- **用户丝印**（user-facing class）：用户操作/观察所需的含义丝印，spec 存 `silk.classification.user.entries`（每条 ref / pin? / text / cls）。必须列出全部要加的用户丝印；若某个用户交互元件没有被任何条目覆盖 → `LQ15_INTERACTION_COMPONENT_NO_USER_SILK`。
- 没有分类的板级字符串 → `LQ15_SILK_STRING_UNCLASSIFIED`。

## 3. 元件位号丝印规则（LQ15 reference）

- 每个元件一个同面可见位号（LQ05 仍生效：`REF_SILK_MISSING/WRONG_SIDE/TOO_FAR`）。
- 有空间时：位号文字包围盒中心必须位于元件中心 x 线或 y 线上（|dx| 或 |dy| ≤ `alignmentTolMm`，默认0.12mm）→ 否则 `LQ15_REFERENCE_SILK_NOT_ALIGNED_OR_CENTERED`。两个轴都不对齐即 FAIL。
- 相邻元件/成组元件：所有位号必须同方向（reference class directionDeg，UNO=0）且同字号（1.0mm），并各自对齐/居中；成组位置规律由对齐断言+同向同字号联合判断。
- 无空间时：只允许 spec 的 `backsideAllowedRefs` 具名元件放到背面，且背面文字中心必须投影到对应元件中心（容差同）→ 否则 `LQ15_REFERENCE_BACKSIDE_NOT_AT_COMPONENT`；未具名背面 → LQ05 wrong side。
- 同方向 → `LQ15_REFERENCE_SILK_DIRECTION_INCONSISTENT`；字号不符 → `LQ15_REFERENCE_SILK_FONT_SIZE_MISMATCH`。

## 4. 用户丝印规则（LQ15 user）

- 必须在“使用面”（`user.side=top`），只出现在该面；否则 `LQ15_USER_SILK_WRONG_SIDE`。
- 全部用户丝印 U 同方向（`user.directionDeg`，UNO=90°竖排），可与位号方向不同 → 不一致 `LQ15_USER_SILK_DIRECTION_INCONSISTENT`。
- 字高按类别匹配元件特征：`silk.classification.user.classes` 给每个类的 `fontSizeMm` 与理由。UNO：排针/排母 1.6mm（钻孔半径 1.6mm）、LED 指示 1.0mm（0603 级器件可读下限）、按键 1.6mm、测试点 1.6mm、USB 1.6mm。字号不符 → `LQ15_USER_SILK_FONT_SIZE_MISMATCH`。
- 每条必须有 `ref`（有 pin 的填 pin），就近目标（距焊盘/元件 ≤ `functionalLabelMaxDistanceMm`）=3.0mm → `LQ15_USER_SILK_NOT_NEAR_TARGET`；缺失 `LQ15_USER_SILK_MISSING`。
- 文字包围盒中心必须对齐/居中到对应焊盘（有 pin）或元件（无 pin）中心 x 或 y 轴（容差 `alignmentTolMm`/`user.alignmentTolMm`=0.12mm）→ `LQ15_USER_SILK_NOT_ALIGNED_OR_CENTERED`。

## 5. 通用丝印规则

- **文字不得与元器件封装丝印笔画重合**：与 `pcb-footprint-silk-audit.py` 输出的 `silkSegments`（ref/prim/a/b/w）逐条比，文字 ink bbox 与描边（宽/2）相交 → `LQ15_SILK_TEXT_OVERLAPS_FOOTPRINT_SILK`。
- **字高上限 2.2mm**：任何顶层/底层板级字符串 fontSize>2.2 → `LQ15_SILK_FONT_ABOVE_MAX`（下限仍 LQ02 ≥1.0mm）。字宽由 EDA 随字号缩放（stroke 字体按字号等比）；审计 text_bbox 使用同一字号模型。
- 与焊盘/其它文字重合仍由 LQ04 管；与封装丝印重合为新 LQ15 管。

## 6. UNO 当前实测（L-188）

- 新增 UNO spec：`top_header_row_j2_j3` alignmentGroup → **LQ08 抓到 J2 中心 y=35.499 vs J3 y=35.799，差 0.30mm；仍 FAIL，需修复板（J3 上移 0.30mm 并重验走线/DRC）。**
- 旧 candidate10 的 91 条丝印是在旧“只避焊盘/文本”规划下放的；新 LQ15 实测大量 FAIL：`LQ15_REFERENCE_SILK_NOT_ALIGNED_OR_CENTERED` 46、`LQ15_SILK_TEXT_OVERLAPS_FOOTPRINT_SILK` 84、`LQ15_USER_SILK_DIRECTION_INCONSISTENT` 47、`LQ15_USER_SILK_FONT_SIZE_MISMATCH` 46、`LQ15_USER_SILK_MISSING` 7、`LQ15_USER_SILK_NOT_ALIGNED_OR_CENTERED` 47、`LQ15_USER_SILK_NOT_NEAR_TARGET` 5、LQ08 1。**旧 candidate10 的 PASS 结论在更严断言下作废，不能称最终通过。**
- 需按新规则重排丝印：位号居中/对齐元件、用户丝印旋转90°/字号1.6mm、避开封装丝印、补齐 LED/SW1/TP/USB 用户丝印、并把 J3 移到与 J2 同排。

## 7. 代码与入口

- 断言实现：`scripts/audit/pcb-layout-quality-audit.py` 的 `# 15+` 块；spec：`design/uno-r3-pcb/layout-quality-spec.yaml` 的 `silk.classification` / `silk.alignmentTolMm` / `silk.maxFontMm` / `silk.interactionComponents`。
- 单测：`tests/test_pcb_silk_assertions.py`（6项，覆盖 LQ15 reference/user/font/limit/footprint-silk 避让/interaction coverage/无序字符串 + mixed header row LQ08）与 `tests/test_pcb_layout_quality_audit.py`（17项）。
