---
schema: lceda-schematic-eco/v1
id: ECO-<编号>
project: <项目名>
date: 2026-12-25
status: draft
change_class: part
requested_by: "<填写：用户/上游/审查者>"
confirmed_by: ""
source: "<填写：用户原文或审批来源>"
pcb_started: false
requirements_before: 1
requirements_after: 1
affects: []
evidence_types: []
evidence: []
verification_result: ""
---

# 原理图变更单（ECO）— <项目名> — <ECO 编号>

> 用于元件型号/料号/位号/功能/拓扑/网表变更；**PCB 已开工时也包括 PCB 侧影响**。先填本单并通过 `--kind eco --mode plan` 再改工程；验证完后填真实证据并通过 `--mode close`。`status` 流程：draft → approved → in_progress → verified/closed；`change_class` ∈ function/topology/part/ref/note/other。正文不得保留尖括号占位符或 TODO/TBD。

## 1. 变更原因与用户原文
<填写：为什么改、用户原话/日期/来源；是用户明确指令、上游决定还是 AI 在授权范围内代定；不要把 AI 自己的旧决定写成用户确认。>

## 2. 变更前后差异
<填写：修改前/后的型号、LCSC/MPN、值、位号、引脚映射、功能/拓扑或网表差异；旧版本与新版本标识；给出可核对的 before/after。>

## 3. 影响分析
<填写：受影响 requirements/selection/BOM/符号/封装/引脚/网表/wiring-plan/page-plan/cluster/原理图；未受影响项的证据；风险与兼容性。>

## 4. 回流路径与版本
<填写：从哪一阶段回流（requirements/selection/wiring-plan/cluster 或 PCB 实现）；各文档版本 before/after；新版本的需求/选择/报告如何关联；哪些旧证据作废。>

## 5. 执行与回滚步骤
<填写：写前备份路径/快照；执行的脚本/调用与顺序；只做局部还是整簇重生成；失败时如何回滚（旧备份/旧 geometry/旧网表/旧 selection）及回滚验证。>

## 6. 验证计划与判据
<填写：写前/写后要跑的 netMap 逐键 diff、原生 DRC、wire/graph/coincide/round-accept/preflight、renderRegion、schema_validate 等；判据与预期差异；写后证据将放哪里。>

## 7. PCB 影响与处理
<填写：`pcb_started: true` 时逐项写受影响封装/焊盘/引脚/网络/位号/布局/走线/过孔/铺铜/丝印/坐标/BOM；PCB 同步与重验计划。若 PCB 未开始，写“PCB 未开始，仅原理图阶段”；若确认不影响 PCB（如纯注释），写 `pcb_no_impact_reason` 与证据。>

## 8. 未验证项与关闭条件
<填写：仍未验证/OPEN/waiver；哪些条件必须满足才能将 status 改为 verified/closed、verification_result 改为 pass；确认人/关闭日期。>

## 9. 验证证据与关闭记录
<填写：最终 evidence_types 与 evidence[] 文件；关键返回数值；是否回滚；关闭结论与遗留。仅在证据真实可打开时填。>
