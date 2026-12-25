---
schema: lceda-schematic-design-report/v1
stage: schematic
project: <项目名>
version: 1
date: 2026-12-25
status: draft
requirements_summary: design/<project>/schematic-requirements-summary.md
requirements_version: 1
prepared_by: "<填写：执行者/会话>"
verified_by: "<填写：独立审查者或用户确认来源>"
source: "<填写：用户需求/版本记录/对话来源>"
# evidence_types 必填四类：netmap / drc / render / rules
# rules = schematic-page-rules-audit/v1 或 lceda-sch-frame-check/v1 的 JSON，且门禁会校验 ok=true、error 级违规为 0
evidence_types: []
evidence: []
---

# 原理图设计报告 — <项目名>

> 这是**原理图完成后的设计说明与验收索引**，不是开工前要求概述。只有在真实 EDA 验收通过后把 `status` 改为 `complete` 并跑 `scripts/audit/schematic-lifecycle-gate.py --kind report`。正文中不要保留尖括号占位符或 TODO/TBD。

## 1. 概要、版本与交付范围
<填写：项目目标、报告版本、对应 requirements 版本、本轮交付到哪一步（原理图/网表/BOM/为 PCB 提供的冻结输入）、明确非目标。>

## 2. 功能架构与设计意图
<填写：系统框图/模块划分、主要信号链与电源树、关键接口方案与取舍、复位/时钟/启动/调试等设计意图。>

## 3. 电源、保护与热边界
<填写：各电源轨来源/电压/电流预算、去耦/保护策略、热/载流/EMC/ESD 的约束与未验证项；不得把 EST 写成 PASS。>

## 4. 接口、引脚分配与关键网络
<填写：连接器/排针/测试点/NC/保留脚；关键网络（USB、时钟、复位、模拟等）的约束、引脚分配与跨页连接；对引脚资源冲突的核对。>

## 5. 选型与 BOM
<填写：关键料号/MPN/LCSC/值/封装及选型理由；替代料/禁用料/未决选型；BOM 与 selection 的版本和引用；明确哪些来自已确认证据。>

## 6. 验收证据与结果
<填写：实际执行的命令/调用与真实返回：snapshot 基线、schematic-brief、netMap 逐键 diff、原生 DRC、wire-audit/wire-graph-audit/check-coincide/round-accept/preflight、renderRegion 目检、重开/多页/标题栏检查等；证据文件列在 front matter evidence[]。>

## 7. 变更、未验证项与上电注意
<填写：ECO 记录（如有）、已知限制/OPEN/未验证项/waiver、上电/下载/焊接/装配注意事项，以及不能声称完成的部分。>

## 8. 交付结论与遗留事项
<填写：本轮结论（完成/部分完成/不交付及理由）、交付文件清单/版本、下一阶段（交 PCB）的冻结输入与仍需用户/上游决定的事项。>
