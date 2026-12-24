---
schema: lceda-pcb-design-report/v1
stage: pcb
project: <项目名>
version: 1
date: 2026-12-25
status: draft
requirements_summary: design/<project>/pcb-requirements-summary.md
requirements_version: 1
routing_policy: design/<project>/routing-policy.yaml
placement_plan: design/<project>/placement-plan.json
layout_spec: design/<project>/layout-quality-spec.yaml
prepared_by: "<填写：执行者/会话>"
verified_by: "<填写：独立审查者或用户确认来源>"
source: "<填写：用户需求/版本记录/对话来源>"
evidence_types: []
evidence: []
---

# PCB 设计报告 — <项目名>

> 这是 **PCB 完成后的设计说明与验收索引**，不是开工前 requirements summary。只有在 PCB 验收通过、准备宣称完成/发布候选/交制造前，才填真实证据、把 `status` 改为 `complete`，并运行 `scripts/audit/pcb-lifecycle-gate.py --kind report`。正文不得保留尖括号占位符或 TODO/TBD。

## 1. 概要、版本与交付范围
<填写：项目目标、报告/requirements/policy/placement/spec 版本、本轮交付范围（布局/布线样机/release gate/Gerber 等）、明确非目标与不能宣称的部分。>

## 2. 板框、机械、接口与装配
<填写：板框尺寸/外形/圆角/安装孔/边距、连接器所在边与朝向、按键/LED/测试点/外壳/3D 净空、装配面（Top/Bottom）与结构件冻结依据。>

## 3. 层叠、工艺与阻抗边界
<填写：实际层数/材料/板厚/铜厚/表面处理/板厂规则/叠层回读；受控阻抗/差分/参考层目标与是否签核；via-in-pad/树脂塞孔等工艺 OPEN。>

## 4. 电源、保护、热与载流
<填写：电源树与路径、线宽/铜厚/过孔/压降/载流估算、保护策略、热源/铜面积/结温假设；EST/OPEN 明示，不把估算写成实测 PASS。>

## 5. 关键信号、布线与铺铜策略
<填写：USB/差分/时钟/模拟/复位/电源保护等关键网的约束、层分配、换层/长度/间距、优先级与锁定；铺铜层/实填/孤岛/回流/缝合/热焊盘；实际关键计数。>

## 6. 布局、丝印、位号与可装配性
<填写：placementOrder/priorityClass/对齐组/等距孔/排针同轴/GND via；位号与用户丝印分类、使用面/方向/字高、背面补偿、装配后可见性/遮挡与 1:1/3D 检查。>

## 7. 验收证据与结果
<填写：实际执行命令/返回：每个阶段的原生 DRC、geometry、routing policy、layout-quality/footprint silk/viaPlacement/referenceSilk/padAxis、铺铜 rebuild/回读、render/3D/DFM；最终 release gate 的 releaseReady/failedChecks；证据列在 front matter evidence[]。>

## 8. 变更、未验证项与制造放行边界
<填写：ECO 记录（PCB ECO/原理图 ECO 引用）、OPEN/未验证（热、EMC、阻抗、载流、DFM、Gerber/BOM/坐标/3D 等）、waiver、谁批准/未批准；明确 release gate 通过不代表可下单，G6 需另批。>

## 9. 交付结论与遗留事项
<填写：本轮结论（完成/部分完成/不发布及理由）、交付文件/版本、制造包是否齐、下一阶段/剩余风险与负责人。>
