# 开工前要求基线门禁（Pre-design Requirements Gate）

> 日期：2026-12-24 · 适用：任何会改变设计的原理图或 PCB 写操作。
> 配套：`docs/schematic-requirements-summary-template.md`、`docs/pcb-requirements-summary-template.md`、`scripts/audit/pre-design-requirements-gate.py`、`docs/pcb-kickoff-checklist.md`。

## 1. 为什么需要

L-165/L-169 的 PCB 复盘和 L-172 的 12 类布局/丝印返工说明：如果 AI 只拿到网表就开画，会静默采用 EDA 默认或自己的偏好，并把旧需求带进新布局。原理图阶段同样需要先和用户讨论**功能、实现方式、选型要求**等，再开始画。

因此要求：**先讨论并冻结要求概述 → 门禁通过 → 才允许任何写操作**。

## 2. 原理图开工前

- 文件：`design/<project>/schematic-requirements-summary.md`
- 模板：`docs/schematic-requirements-summary-template.md`
- 触发：新建工程、新增/重画功能页、改拓扑、改选型或保护方案。
- 必须包含的章节：功能与使用场景；实现方式与系统框图；选型要求与约束；接口、电气与电源边界；关键器件、封装与可制造性；保护、热、EMC/ESD 边界；验证、交付与验收；未决问题、风险与用户确认。

## 3. PCB 开工前

- 文件：`design/<project>/pcb-requirements-summary.md`
- 模板：`docs/pcb-requirements-summary-template.md`
- 触发：任何 PCB 写操作（createPcb/importChanges/板框/移动/布线/铺铜/丝印）。
- 必须包含的章节：上游冻结输入；功能、使用场景与产品形态；机械、板框、安装孔与接口位置；层叠、工艺、装配面与阻抗；电源、保护、热与载流边界；关键信号、EMC 与布线路由优先级；布局对齐、GND via、丝印与位号要求；交付、验收与 waiver 政策；未决问题、风险与用户确认。
- `docs/pcb-kickoff-checklist.md` 的 K1–K6 是提问清单；回答后必须汇总进 PCB requirements summary，再开画。

## 4. 步骤

1. 只读摸底（活原理图/网表/当前 PCB/已有文档），列“已知并冻结 / 仍需用户决定 / AI 可自主执行”。
2. 用 `ask_user_question` 一次性问真正未决项并给推荐与影响；未回复前只能只读。
3. 写 requirements summary：逐项标 FROZEN / AI 决定（非用户确认） / OPEN，填 `version/date/source`。
4. 用户明确确认后，才把 front matter 改成 `status: confirmed` 并填真实 `confirmed_by`。
5. 运行门禁并保存证据：

```bash
python scripts/audit/pre-design-requirements-gate.py --stage schematic --file design/<project>/schematic-requirements-summary.md --out design/<project>/evidence/pre-design-schematic-gate.json
python scripts/audit/pre-design-requirements-gate.py --stage pcb --file design/<project>/pcb-requirements-summary.md --out design/<project>/evidence/pre-design-pcb-gate.json
```

6. 只有 `ok:true`（exit 0）才能进行对应写操作；之后需求变更先改 summary、升 `version`、重新确认并重跑门禁。

## 5. 门禁检查什么

结构/状态检查（fail-closed）：文件存在；`schema=lceda-pre-design-requirements/v1`；`stage` 与流程一致；`project/version/date/source` 有效；`status=confirmed`；`confirmed_by` 非空；对应阶段的必需章节齐全；每节有实质内容；不得留下模板占位符。

**它不证明要求本身正确，也不替代用户确认；** 需求的正确性仍需用户/工程判断和后续实测。

## 6. 当前 UNO 项目的缺口

- `design/uno-r3-pcb/pcb-design-brief.md` 是 v0.1 历史 brief（写有两层/68.58×53.34mm 等旧决定），不是开画前的 consolidated requirements summary。
- 实际开画时没有一份先于写操作冻结的 `pcb-requirements-summary.md`；后续修改（58×42、四层、丝印等）是用户反馈驱动。
- 新增本门禁后，新工程/新改版必须先写并过门禁；存量项目如在改，也应先补齐当前版本 summary（来源引用原对话）再继续大改。

## 7. 后续生命周期门禁（2026-12-25 新增）

本门禁只覆盖“开工前”。原理图生命周期的其余阶段见 `docs/schematic-workflow.md`：

- **选型阶段**：`requirements_to_selection.py` → `selection.json`（型号/料号/封装/引脚/BOM/理由/unresolved），不是 P0 summary 的一部分；
- **原理图完成报告**：`docs/schematic-design-report-template.md` + `scripts/audit/schematic-lifecycle-gate.py --kind report`，验收后、宣称完成前必须过；
- **变更/ECO**：`docs/schematic-eco-template.md` + `schematic-lifecycle-gate.py --kind eco --mode plan|close`；PCB 已开工时 `pcb_started: true` 的 `function/topology/part/ref` 变更必须在 `affects` 含 `pcb` 并附 PCB 重验证据，不能只改原理图或只改 PCB；
- 当前 UNO R3 的 `design/uno-r3-pcb/` 也**没有** `schematic-requirements-summary.md`；如果后续要改原理图，应先补原理图 summary 并过 schematic P0。
- **PCB 生命周期**（2026-12-25 新增）：整体流程 `docs/pcb-workflow.md`；完成报告 `docs/pcb-design-report-template.md` + `scripts/audit/pcb-lifecycle-gate.py --kind report`；PCB 变更/ECO（含与原理图 ECO 联动）`docs/pcb-eco-template.md` + `--kind eco --mode plan|close`。`mechanical/stackup` 必须 `requires_kickoff: true`；`requires_schematic_change: true` 必须引用已 verified/closed 的 schematic ECO，并附 netmap/drc 证据。
