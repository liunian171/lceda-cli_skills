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
- **分组覆盖（L-194）**：`user.classes.<cls>` 或单条 entry 可覆盖 `side`（top/bottom）、`directionDeg`、`fontSizeMm`；未覆盖时继承 `user.side/directionDeg`。同组内仍统一方向/字号/面；例如 UNO top 排针/按键/USB 90°、LED 1.0mm 90°，Bottom TP1–6 为 0°、1.0mm。

## 3. 元件位号丝印规则（LQ15 reference）

- 每个元件一个同面可见位号（LQ05 仍生效：`REF_SILK_MISSING/WRONG_SIDE/TOO_FAR`）。
- 有空间时：位号文字包围盒中心必须位于元件中心 x 线或 y 线上（|dx| 或 |dy| ≤ `alignmentTolMm`，默认0.12mm）→ 否则 `LQ15_REFERENCE_SILK_NOT_ALIGNED_OR_CENTERED`。两个轴都不对齐即 FAIL。
- 相邻元件/成组元件：所有位号必须同方向（reference class directionDeg，UNO=0）且同字号（1.0mm），并各自对齐/居中；成组位置规律由对齐断言+同向同字号联合判断。
- 无空间时：只允许 spec 的 `backsideAllowedRefs` 具名元件放到背面，且背面文字中心必须投影到对应元件中心（容差同；允许直接 y 对齐或 `y_top = boardHeight − y_bottom` 镜像投影）→ 否则 `LQ15_REFERENCE_BACKSIDE_NOT_AT_COMPONENT`；未具名背面 → LQ05 wrong side。UNO L-194 具名者为 TP1–TP6（Bottom 元件位号放 Top y=40.0 镜像补偿；Bottom 2.6mm 夹缝只够 User 丝印）。
- 同方向 → `LQ15_REFERENCE_SILK_DIRECTION_INCONSISTENT`；字号不符 → `LQ15_REFERENCE_SILK_FONT_SIZE_MISMATCH`。

## 4. 用户丝印规则（LQ15 user）

- 必须在各自类的使用面（默认 `user.side=top`，可由 class/entry `side` 覆盖），只出现在该面；否则 `LQ15_USER_SILK_WRONG_SIDE`。
- 每个用户丝印组同方向（默认 `user.directionDeg`，UNO top=90°竖排；bottom TP class=0°横排），可与位号方向不同 → 不一致 `LQ15_USER_SILK_DIRECTION_INCONSISTENT`；不同 class 可有各自方向。
- 字高按类别匹配元件特征：`silk.classification.user.classes` 给每个类的 `fontSizeMm` 与理由。UNO 最终：排针/排母 1.6mm（钻孔半径 1.6mm）、LED 指示 1.0mm（0603 级器件可读下限）、按键 1.6mm、USB 1.6mm、**Bottom TP 测试点 1.0mm（项目下限；Bottom TP 焊盘上沿 y=3.0 至 J4/J5 通孔下沿 y=5.6 仅 2.6mm 夹缝，1.6mm 字高会压焊盘）**。字号不符 → `LQ15_USER_SILK_FONT_SIZE_MISMATCH`。
- 每条必须有 `ref`（有 pin 的填 pin），就近目标（距焊盘/元件 ≤ `functionalLabelMaxDistanceMm`）=3.0mm → `LQ15_USER_SILK_NOT_NEAR_TARGET`；缺失 `LQ15_USER_SILK_MISSING`。
- 文字包围盒中心必须对齐/居中到对应焊盘（有 pin）或元件（无 pin）中心 x 或 y 轴（容差 `alignmentTolMm`/`user.alignmentTolMm`=0.12mm）→ `LQ15_USER_SILK_NOT_ALIGNED_OR_CENTERED`。

## 5. 通用丝印规则

- **文字不得与元器件封装丝印笔画重合**：与 `pcb-footprint-silk-audit.py` 输出的 `silkSegments`（ref/prim/a/b/w）逐条比，文字 ink bbox 与描边（宽/2）相交 → `LQ15_SILK_TEXT_OVERLAPS_FOOTPRINT_SILK`。
- **字高上限 2.2mm**：任何顶层/底层板级字符串 fontSize>2.2 → `LQ15_SILK_FONT_ABOVE_MAX`（下限仍 LQ02 ≥1.0mm）。字宽由 EDA 随字号缩放（stroke 字体按字号等比）；审计 text_bbox 使用同一字号模型。
- 与焊盘/其它文字重合仍由 LQ04 管；与封装丝印重合为新 LQ15 管。

## 6. UNO 实测与最终落地

- L-188 旧态：`top_header_row_j2_j3` → J2 中心 y=35.499 vs J3=35.799（差 0.30）；旧 candidate10 91 条丝印在新 LQ15 下大量 FAIL（refs 不居中、方向/字号不符、缺 LED/SW1/TP/USB 等）；旧 PASS 作废。
- **L-194 最终**（2026-12-25 00:00，实际工程活读）：J2/J3 同排 y35.6；原生 DRC 0；`actual-final-layout-quality.json` **PASS / errors=0**（含 LQ04 bottom SMD pad、LQ08、LQ13、LQ14、LQ15 全部）；103 条板级字符串 = Top 97（43 top refs + 6 top mirrored TP refs + 48 top user）+ Bottom 6（TP user，font1.0 rot0）。C7/C9/LED2 位号均在封装外侧且对齐居中；LED1–LED4 位号/用户丝印全部在封装外槽位。统一 release gate PASS/releaseReady=true。
- 为丝印槽位所作的局部布局调整（R10/R11 下移、R8 左移、J2/J3 上移 0.1、LED 行距调整）与全部证据见 `design/uno-r3-pcb/README.md` L-194。

## 7. 代码与入口

- 断言实现：`scripts/audit/pcb-layout-quality-audit.py` 的 `# 15+` 块；spec：`design/uno-r3-pcb/layout-quality-spec.yaml` 的 `silk.classification` / `silk.alignmentTolMm` / `silk.maxFontMm` / `silk.interactionComponents`。
- L-194 补充：`pcb-footprint-silk-audit.py` 把内嵌库丝印 layerId=3 按 raw COMPONENT.layerId 映射到实际 Top3/Bottom4，输出 `silkSegments[].layer`；仅与同面焊盘/丝印比。`pcb-layout-quality-audit.py` 的 LQ04 bottom 暴露焊盘改为 layer2+12，LQ15 footprint silk 也按 `seg.layer == string.layer` 比较。
- 单测：`tests/test_pcb_silk_assertions.py`（8项，新增 bottom TP class + top mirrored backside ref、bottom SMD pad overlap）与 `tests/test_pcb_layout_quality_audit.py`（17项）；`test_pcb*.py` 80项全 OK。


## 8. LQ16 通用几何净空（L-194 追加）
- 板级字符串除 LQ04/15 外还检查：出板（`LQ16_BOARD_SILK_OUTSIDE_BOARD`，硬）、NPTH 孔（`LQ16_BOARD_SILK_OVER_NPTH_HOLE`，硬）、可选板边距（`minBoardMarginMm`，硬）、过孔（`LQ16_BOARD_SILK_OVER_VIA`，默认警告，`forbidViaOverlap:true` 升错误）、同面器件 pin-hull/本体（`LQ16_BOARD_SILK_INSIDE_COMPONENT_BODY`，默认警告，`forbidComponentBodyOverlap:true` 升错误）。UNO 明确把 via/body 保持 advisory（当前20+9条），与用户“当前可以”的已验收状态一致；新项目建议 strict true。
