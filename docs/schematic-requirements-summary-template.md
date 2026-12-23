# 原理图绘制前要求概述（Schematic Requirements Summary）模板

<!-- 使用：复制到 design/<project>/schematic-requirements-summary.md，先填草稿并与用户讨论。
     只有在用户明确确认后，才把 front matter 的 status 改为 confirmed、填写 confirmed_by；
     然后运行 scripts/audit/pre-design-requirements-gate.py --stage schematic --file <本文件>。
     门禁返回 ok:true 前，不得执行任何原理图写操作（建页/放器件/改值/连线/网络标签/apply）。 -->

---
schema: lceda-pre-design-requirements/v1
stage: schematic
project: <项目名>
version: 1
date: 2026-12-24
status: draft
confirmed_by: ""
source: "<用户需求原文/对话轮次/链接>"
---

# 原理图绘制前要求概述 — <项目名>

> 这份文档是 AI 开始画原理图前的要求基线，不是画完后的说明。它回答：要做什么、给谁用、怎么实现、选型约束、边界与验收标准。状态：FROZEN=用户/上游确认；AI=AI 提议/代定（必须写明依据）；OPEN=待用户决定。

## 1. 功能与使用场景
- 产品要做什么、主要用户/场景、必须实现的功能列表（F-01, F-02 …）。
- 非目标/明确不做的功能。

## 2. 实现方式与系统框图
- 系统架构、功能模块划分、主要信号/电源路径。
- 关键接口方案（USB/串口/显示/传感器…），方案取舍与理由。

## 3. 选型要求与约束
- 关键器件类型、精度/速度/电流/电压/温漂/封装等硬约束（必须项 vs 偏好项）。
- 供应链/成本/可替代料/禁用料/库存要求。
- 是否允许 AI 自选型号；允许的范围与禁止的范围。

## 4. 接口、电气与电源边界
- 输入电压范围、输出电源轨与电流、外接设备/负载、逻辑电平、3.3V/5V 混合边界。
- 可用接口/引脚数/连接器形式；对用户可见的接插件与测试点。

## 5. 关键器件、封装与可制造性
- 指定或建议的关键器件型号/封装（QFN/SOIC/0402/插件…），焊接/装配约束。
- 需要保留的 NC/内部短接/调试接口；BOM 字段要求。

## 6. 保护、热、EMC/ESD 边界
- 电源保护（保险丝/防反接/过压/ESD）、热预算/环境温度、关键网络的 EMC/ESD 要求。
- 未确认的专项（阻抗、认证、热、载流）标 OPEN，不得暗示已通过。

## 7. 验证、交付与验收
- 本轮要交付到哪一步（原理图、网表、PCB 布局、DRC、Gerber/BOM…），验收标准（wire-audit/graph/coincide/round-accept/render 目检等）。
- 允许的 waiver/OPEN 与停止点。

## 8. 未决问题、风险与用户确认
- 未决问题逐条列出：问题 / 推荐选项 / 影响 / 负责人 / 状态。
- 用户最终确认的原文与日期；AI 代定的项目必须写明“AI 决定（非用户确认）”。
- 本版已确认：confirmed_by 与 date 必须与 front matter 一致。
