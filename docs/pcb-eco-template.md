---
schema: lceda-pcb-eco/v1
id: PCB-ECO-<编号>
project: <项目名>
date: 2026-12-25
status: draft
change_class: layout
requested_by: "<填写：用户/上游/审查者>"
confirmed_by: ""
source: "<填写：用户原文/审批来源>"
requirements_before: 1
requirements_after: 1
affects: []
requires_kickoff: false
requires_schematic_change: false
schematic_eco: ""
evidence_types: []
evidence: []
verification_result: ""
---

# PCB 变更单（PCB ECO）— <项目名> — <PCB-ECO 编号>

> 用于 PCB 生命周期内（layout/routing/pour/silk/policy/footprint/mechanical/stackup/other）的改动，以及原理图 ECO 对 PCB 的联动。先过 `scripts/audit/pcb-lifecycle-gate.py --kind eco --mode plan` 再改；验证完填真实证据、把 status 改为 verified/closed、verification_result 改为 pass，再 `--mode close`。`change_class` ∈ layout/routing/pour/silk/policy/footprint/mechanical/stackup/other；正文不得保留尖括号占位符或 TODO/TBD。

## 1. 变更原因与用户原文
<填写：为什么改、用户原话/日期/来源；用户明确指令、上游变更还是 AI 授权范围内决定；不要把 AI 自己旧决定冒充用户确认。>

## 2. 变更前后差异
<填写：修改前/后的布局/走线/铺铜/丝印/位号/封装/策略/机械/叠层具体差异；对象、坐标/网络/层、旧/新文件版本与可核对证据。>

## 3. 影响分析
<填写：受影响器件/网络/层/过孔/铺铜/铜颈/热/载流/阻抗/EMI/装配/测试点/优先级；DFM/3D/制造影响；对关键网/已锁定项/其他并发改动的影响。>

## 4. 回流/授权与版本
<填写：属于用户已点名局部整改，还是需要回 G4a/P0/Kickoff/原理图 ECO；requirements/policy/placement/layout-spec/silk-plan before/after 版本；是否需要更新 summary/报告。>

## 5. 执行与回滚步骤
<填写：写前备份路径/快照；执行脚本/调用顺序；单网/单区域最小改动；失败时如何回滚到上一已验证快照并验证旧状态仍 DRC0/铺铜正常。>

## 6. 验证计划与判据
<填写：写后要保存/rebuild pours/回读；原生 DRC、geometry、routing policy、layout quality/footprint silk/viaPlacement/referenceSilk/padAxis、铺铜实填/孤岛/铜颈、render/3D/DFM；增量与整板判据。>

## 7. 原理图/上游联动
<填写：是否涉及原理图/网表/网表成员/型号/位号/封装/引脚 → 引用原理图 ECO（`schematic_eco` 路径）并先完成上游；若无需原理图变更，写明为什么（如纯布线/丝印/局部布局不动物料/网表）。>

## 8. 未验证项与关闭条件
<填写：仍未验证/OPEN/waiver、热/EMC/阻抗/DFM 等；哪些证据必须齐、由谁确认、何时可 verified/closed。>

## 9. 验证证据与关闭记录
<填写：最终 evidence_types/evidence[] 真实文件路径；关键返回数值（DRC violations、releaseReady/failedChecks、fill 等）；是否回滚；关闭结论与遗留。>
