# PCB 整体流程（P0 → G4a → G4b → 验收 → 完成报告 → 变更/ECO）

> 日期：2026-12-25 · 适用范围：新 PCB、改版，以及布局/布线/铺铜/丝印/叠层/机械已开始后的变更。  
> 配套：`docs/pcb-design-process.md`（R0–R6 角色与 G0–G7 门禁）、`docs/pcb-kickoff-checklist.md`、`docs/pcb-requirements-summary-template.md`、`docs/pcb-design-report-template.md`、`docs/pcb-eco-template.md`、`docs/generic-schematic-format.md`、`docs/pcb-general-practices.md`、`docs/pcb-layout-quality-assertions.md`、`docs/pcb-silk-classification-and-alignment.md`。  
> 本文是**流程总览与执行约束**；具体数值/绘制规则仍以项目 policy/spec 与对应规范为准。

## 0. 一页总览

```text
P0 开工前：pcb-requirements-summary.md + pre-design-requirements-gate --stage pcb
      + Kickoff K1–K6（真正未决项问用户，回答固化进 summary）
        ↓
G4a 布局：
  冻结上游（原理图/网表/封装/结构/装配/叠层/工艺/阻抗/交付）
  写项目 policy / placement plan / layout-quality spec / silk plan
  按优先级摆件 + 丝印/装配同阶段 design；布局检查、DRC、preflight/Q 清单
  布局快照 + 用户/评审确认 → 冻结（G4a）
        ↓
G4b 布线/铺铜：
  关键网/保护/电源优先、规则内换层、rip-up 低优先级占位、关键网锁定
  write → save → rebuild pours → readback → audits → native DRC
  每轮小闭环；坏布局回 G4a，不在错误布局上硬绕
        ↓
整板验收：
  统一 release gate（policy + geometry + via/silk/axis/布局质量 + snapshot）
  + 原生 DRC + 实填铺铜/铜颈/回流 + render/3D/可测试性 + 专项 PASS/EST/OPEN
        ↓
G5 发布候选 → PCB 完成报告（pcb-lifecycle-gate --kind report）→ G6 下单/打样/上电另批
        ↓
之后任何变更：PCB ECO（pcb-lifecycle-gate --kind eco --mode plan）
  → 实施/回读/验证 → close；涉及原理图/网表/型号/位号时先走 schematic ECO 并同步 PCB
```

**核心原则：** 先冻结要求和边界，再按优先级实现；每次写入都成对做“写前基线 + 写后回读 + 独立审计”；失败回滚到已验证基线；最终 release/gate 只认真实证据，不认 `ok:true`、口头“看起来可以”或 DRC0 单项。

## 1. 开工前：P0 要求概述 + Kickoff

### 1.1 `pcb-requirements-summary.md`（P0）

文件：`design/<project>/pcb-requirements-summary.md`，front matter `schema: lceda-pre-design-requirements/v1`、`stage: pcb`、`status: confirmed`、`confirmed_by` 非空、`version/date/source` 有效。必须含 9 节：上游冻结输入；功能/场景/产品形态；机械/板框/安装孔/接口位置；层叠/工艺/装配面/阻抗；电源/保护/热/载流；关键信号/EMC/路由优先级；布局对齐/GND via/丝印/位号；交付/验收/waiver；未决问题/风险/确认。逐项标 `FROZEN`（用户/上游确认）、`AI决定（非用户确认）`、`OPEN`。

```bash
python scripts/audit/pre-design-requirements-gate.py \
  --stage pcb --file design/<project>/pcb-requirements-summary.md \
  --out design/<project>/evidence/pre-design-pcb-gate.json
```

`ok:true` 只是结构/确认状态通过，不证明技术正确；`ok:false` 不得写 PCB。需求变化 → 更新 summary、升 version、重跑门禁；用户本轮明确点名的整改即用户确认，直接记入并执行，不再重复征询；只有超出指令、需要用户拍板的取舍才问。

### 1.2 Kickoff K1–K6

读 `docs/pcb-kickoff-checklist.md`，实际向用户询问缺少上游依据的 K1–K6（机械、层叠/工艺/装配、电源/保护/热、关键信号/EMC、交付/验收、丝印/位号政策），回答写入 summary/Brief/log。开画后用户点名的局部整改（移件/换面/丝印/局部重布）是已授权项，不重走 Kickoff；只有改变产品边界的用户未提出新选择才补问。

### 1.3 上游冻结

冻结：原理图网表/DRC、器件/封装、板框/机械、装配面、叠层/板厂工艺/阻抗、保护方案、交付范围。PCB 阶段不得偷偷改原理图选型/保护/天线/叠层。上游缺口回退登记并可回 R1–R3，写在 `docs/pending-flows.md` / `docs/log.md`。

## 2. 项目规则与设计输入（在写之前先落盘）

- **routing policy**：从 `rules/pcb-routing-policy.yaml` 复制为项目 policy，填 `nets`/classes/layers/min widths/clearance/via/pour/ground stitching/测试点/waiver 等；模板 `nets:{}` 故意 fail-closed，不填就不签。
- **placement plan / layout-quality spec**：每件 `placementOrder` + `priorityClass`、对齐组、孔距、排针同轴、GND via、丝印分类/面/方向/字号、`workflow.silkCoDesign.plan`、routingOrder/routingPriorityClass、criticalNets。
- **silk plan**：位号丝印、用户丝印逐项、使用面/方向/字高、背面补偿具名；印刷/封装丝印各层真实面。
- **domain guidance**：USB/时钟/模拟/高速/电源/RF/热等专项按 `docs/pcb-domain-guidance.md` 列 PASS/EST/OPEN；当前板不适用的写 N/A 并给依据，不套模板。
- **版本与证据**：policy/plan/spec/silk 文档有版本和来源；所有后续审计读它们，不能凭记忆写隐含阈值。

## 3. G4a 布局（先摆对，再布线）

1. 只读读活原理图摘要/netMap/DRC/封装与现有 PCB 快照；先 `session list` 确认目标会话；
2. 按优先级放置：mechanical_io → power_protection → core_mcu → clock → decoupling → indicator → interface_pullup → testpoint；先结构/接口、再电源/主控、再去耦/外围、最后测试点；初始摆放与修复一致；
3. 丝印在布局阶段同步设计（LQ13），用户交互元件和必加丝印都列全；不得布线后才补；
4. 布局后用快照/几何跑：placement preflight、LQ08 对齐、LQ10 等距孔、LQ11 同轴排针、LQ12 优先级、LQ15 丝印分类/对齐/字高/背面/封装避让、footprint silk audit、原生 DRC（未布线允许连接错误但不允许间距/间隙类，按 policy）；
5. 布局快照+机械/3D/keepout/DRC 结果+用户或评审确认 → G4a 冻结；之后布局修改按 §8 ECO 记录，不得偷偷移动已冻结结构件。

## 4. G4b 布线/铺铜（按优先级、每轮回读）

1. **路由优先级**：关键 USB/差分/时钟/模拟/电源保护入口先布通并锁定；受阻时先 rip-up/移动低优先级占位走线，不得让关键网在残骸中绕；后续网不得删除/穿越已锁定关键网；修复/重布同样适用。记录 `routingOrder/routingPriorityClass`，LQ14 检查类别单调与关键网最前。
2. **布线规则**：按项目 policy 的层角色、参考面、宽度/间距/过孔/圆弧/斜线/长度/差分/铺铜豁免；不自行降低阈值；遇器件阻挡优先微调非结构件、换层/改道、拆小簇，不硬绕丑线。
3. **写入脚本**：优先受控生成器/幂等 apply；写前断言目标许可、网格/宽度/层/网络成员/无意外改动；写前备份/快照；不要用 `modify` 做几何还原。
4. **写入后固定闭环**：save → 需要时 `rebuildAllCopperRegions` → 等持久化 → 重读 lines/vias/pours/components/strings → 重铺并确认 `POURED`/fills 非空 → 原生 DRC `passed` + violations 空 → policy/geometry/布局质量审计 → 与基线/期望逐键 diff。任一项失败：回滚到上一已验证快照，不继续下一网/下一步。
5. **铺铜**：实填不等于连通，GND/电源回流要按 via/铜颈/孤岛/热焊盘专项复核；`POUR` 边框/空 fills/`state:notChecked` 不是完成。
6. **阶段性审计**：每轮布线后至少 native DRC + geometry + policy（增量）；G4b 收尾前跑完整 release suite。
7. **坏布局回 G4a**：若根因在 placement/丝印/封装/优先级，回布局修正并更新对应 plan/证据，不在有缺陷布局上硬布。

## 5. 绘制过程中 AI 如何保证符合规范（核心）

**不能仅靠“AI 记住规范”，而要把规范变成输入、可执行检查和写后证据；AI 只能声明经证据证明的范围。**

### 5.1 写前：把规范变成可核对的约束

- 必读项目 `pcb-requirements-summary.md`、policy、placement plan、layout spec、silk plan、domain guidance，先总结本轮授权范围/硬约束/不可做项；
- 用活 API/快照确认当前状态（会话/UUID/geometry/DRC/铺铜/字符串）；
- 对拟做操作先做离线预检：目标网络/器件、所需图层/宽度/间距/过孔、是否触碰关键网/已锁定项、是否违反优先级、是否需要 ECO/回 G4a；
- 每次写前备份/快照到可回滚目录；写前未通过（缺 summary/gate、policy 缺项、状态不明）→ 不写。

### 5.2 写中：小步、固定顺序、不混多目标

- 一次只做一个明确目标（一网/一簇/一组标注/一次铺铜），不在同一轮里混多个未经许可的变更；
- 由可复现脚本写；写入前断言、按优先级执行；关键网先布通/锁定再其他网；
- 每次写入后立即做写后回读，不能继续叠加未验证的改动；失败回滚后再试，不保留半成品。

### 5.3 写后：按阶段强制检查（不是只看 DRC0）

| 阶段 | 每次写后必查（机器可判/证据） | 整合验收 |
|---|---|---|
| 摆件/封装/布局 | 快照/几何 diff；LQ04/05/06/07/08/10/11/12/13/15/16 按项目 spec；footprint-silk；placement preflight；原生 DRC 无新间距类 | G4a 布局快照 + 机械/3D/keepout + 用户/评审确认 |
| 布线 | native DRC passed/violations[]；policy audit；geometry audit；线宽/间距/层/过孔/长度/差分/优先级；未连=0（G4b end）；基线/期望 regress check | G4b 收尾：完整 release gate |
| 铺铜 | rebuild 后 pour fills 非空；GND 连接/孤岛/铜颈；via-in-pad/热过孔；DRC 仍 passed；实填与连通分别验证 | release gate + 铜箔专项 |
| 丝印/装配 | LQ01–LQ05、LQ15/16、referenceSilk、padAxis、footprint silk、1:1/render/3D；使用/警告/脚名/极性 | 完整 PCB 设计报告与 release gate |
| 整板收尾 | 统一 release gate（policy+geometry+viaPlacement+referenceSilk+padAxis+layoutQualityChecks+snapshot）+ native DRC + 铺铜/回流/热/EMI/DFM/3D/可测试性专项 | 全部硬项有证据才 `releaseReady:true`；未做写 OPEN |

### 5.4 统一 release gate 是唯一“整板通过”口径

```bash
python scripts/audit/pcb-release-gate.py \
  --geometry <geometry.json> --policy <project-policy.yaml> \
  --snapshot <snapshot.json> --layout-spec <spec.yaml> \
  --placement-plan <placement-plan.json> --pcb-file <PCB1.epcb2> \
  --out <release-gate.json>
```

- 必须读得到所有参数；缺 snapshot/layout-spec 等是硬 FAIL；`--allow-partial` 只能 `PARTIAL, releaseReady=false`，不是发布；
- 不要用单独 policy PASS、geometry0、referenceSilk0 或 `DRC0` 代替整板验收；
- 未验证的专项（阻抗、热、载流、EMI、天线、DFM、3D、Gerber、BOM/坐标）写 OPEN/EST；DRC0 不证明制造/载流/热合格；
- AI 不得自行批准 G6（下单/打样/SMT/外接上电）；需用户逐次确认（动作+对象+成本+风险）。

### 5.5 不能“保证”的部分要明说

- 工具/规则不能证明真实热、EMI、机械/3D、制造工艺；只输出 PASS/EST/OPEN 与证据范围；
- 缺证据/未知阈值/板厂能力 → 不编造，登记 OPEN/回退用户/板厂确认；不能把“没有报错”当 PASS；
- 同网/几何/审计工具间若结论冲突（如 policy PASS vs geometry FAIL），按更严项处理并登记，不能挑有利结果；
- 任何脚本返回 `ok:true` 只代表调用完成，必须看 errors/warnings/判据和重新回读。

### 5.6 把规范落地成脚本/断言，不靠口头提醒

- 每个项目把关键要求写进 policy/spec/plan（可读、可 diff、可机检）；
- 优先用共享审计/断言（routing policy audit、geometry audit、layout-quality、footprint-silk、viaPlacement、release gate、chamfer 等）；项目专用脚本要注明不是通用自动工具；
- 每次写入保留 pre/post geometry/snapshot、DRC、audit、render、备份路径；日志逐项写真实返回；
- 发现重复返工/漏洞 → 回写共享规范/脚本/测试，而不是只口头承诺；
- 对不确定或工具无法检查的事项，先标 OPEN 并停止宣称 PASS，必要时问用户，不擅自放宽。

## 6. 完整验收与发布

- **硬项**：原生 DRC、routing policy、低层 geometry、snapshot、layout-quality、footprint silk、viaPlacement、referenceSilk、padAxis、铺铜实填/孤岛/铜颈（人工/专项）、可测试性、丝印 1:1/3D；全部证据齐才 PASS。
- **专项**：USB/差分/阻抗/等长、热/载流/压降、EMC/ESD/天线、DFM/钢网/阻焊/装配、Gerber/钻孔/BOM/坐标/3D 等不能用 DRC0 代替，未验证写 OPEN/EST。
- **G5 发布候选** = 独立审查通过 + 硬项证据；**G6** = 下单/打样/SMT/外接上电逐次用户批准（动作+对象+成本+风险）；**G7** = 样板实测/反馈/结项。
- **PCB 完成报告**（强制）：`docs/pcb-design-report-template.md` → `design/<project>/pcb-design-report.md`；覆盖板框/机械/接口、层叠工艺、电源/热、关键信号/布线/铺铜、布局/丝印/可装配、验收证据、变更/OPEN/制造放行边界、交付结论；运行 `pcb-lifecycle-gate.py --kind report`。

```bash
python scripts/audit/pcb-lifecycle-gate.py --kind report \
  --file design/<project>/pcb-design-report.md --root . \
  --out design/<project>/evidence/pcb-design-report-gate.json
```

报告不是 EDA 技术签核本身；gate 只查结构/版本/证据存在，技术正确性仍靠 release gate + native DRC + 实测/审查。

## 7. 记录

- `docs/log.md`：每步调用/返回/结论/备份/证据；失败与回滚；
- `docs/pending-flows.md`：未验证/失败/待用户/上游缺口；
- `docs/execution-plan.md`：状态；
- `docs/build-journal-*.md`、`docs/cli-playbook.md`、`scripts/README.md`；
- 项目 `README.md`、requirements/policy/placement/layout-spec/silk-plan/report/evidence 版本；
- 不把历史 README/PASS 当现状；以最新回读与报告版本为准。

## 8. PCB 变更/ECO（含原理图联动）

**何时开 ECO**：用户/审查要求改变布局、走线/拓扑、铺铜、优先级/策略、丝印、封装、机械/板框、叠层/工艺，或任何会影响网表/封装/BOM/位号的修改；以及原理图 ECO 声明影响 PCB 时。

模板：`docs/pcb-eco-template.md`；门禁：`scripts/audit/pcb-lifecycle-gate.py --kind eco`。

```bash
# 改前
python scripts/audit/pcb-lifecycle-gate.py --kind eco --mode plan \
  --file design/<project>/pcb-eco/PCB-ECO-001.md --root .
# 完成并回读后
python scripts/audit/pcb-lifecycle-gate.py --kind eco --mode close \
  --file design/<project>/pcb-eco/PCB-ECO-001.md --root . \
  --out design/<project>/evidence/PCB-ECO-001-close.json
```

流程：记录原因/用户原文/类型（layout/routing/pour/silk/policy/footprint/mechanical/stackup/other）/before-after/影响；判断是局部整改（用户已授权，直接做）还是需回 G4a/P0 或 schematic ECO；备份 → 改 → 回读 → 按 §5 审计 → 更新报告/证据 → 验证 pass 后 close。机械/板框/叠层/工艺变化必须 `kickoff_recheck: true`，重走 Kickoff/P0 summary（需要时）；涉及原理图/网表/型号/位号时 `requires_schematic_change: true` 且 `schematic_eco: ECO-xxx.md` 必须存在且关闭，PCB ECO close 时证据至少含 `netmap/drc/pcb-drc/pcb-release-gate`（跨域变更）；纯 PCB 局部变更至少 `pcb-drc/geometry/release-gate`。

**PCB 已开始后的原则：** 先冻结受影响区域、别并发改；先改上游/原理图，再同步 PCB；不得只改原理图或只改 PCB。PCB 同步后必须重新跑 native DRC、geometry、policy、layout-quality、release gate，不能只凭 `DIFF` 或旧 PASS。失败回滚到旧备份，Half-applied 状态不得留实际工程。

## 9. 当前边界与待补

- 本流程配套的 `pcb-design-report-template.md`、`pcb-eco-template.md`、`pcb-lifecycle-gate.py` 已加入；它们只做文档结构/证据存在/关联文件检查，不是热/EMI/制造签核，也不替代实际 EDA 回读与 release gate。
- `docs/pcb-design-process.md` 仍含 ESP32-C3 Blue Pill 的项目实例内容；新项目以本文 + 项目 requirements/policy/spec 为主，避免照抄旧数值。
- `G4a`/G6 的用户确认仍是对话级流程（无独立自动签核脚本）；`release gate` 是当前最强机器门禁。
