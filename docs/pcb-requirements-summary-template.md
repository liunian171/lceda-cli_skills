# PCB 绘制前要求概述（PCB Requirements Summary）模板

<!-- 使用：复制到 design/<project>/pcb-requirements-summary.md，先填草稿并与用户讨论。
     只有在用户明确确认后，才把 front matter 的 status 改为 confirmed、填写 confirmed_by；
     然后运行 scripts/audit/pre-design-requirements-gate.py --stage pcb --file <本文件>。
     门禁返回 ok:true 前，不得执行任何 PCB 写操作（createPcb/importChanges/板框/移动/布线/铺铜/丝印）。 -->

---
schema: lceda-pre-design-requirements/v1
stage: pcb
project: <项目名>
version: 1
date: 2026-12-24
status: draft
confirmed_by: ""
source: "<用户需求原文/对话轮次/链接>"
---

# PCB 绘制前要求概述 — <项目名>

> 这份文档是 AI 开始画 PCB 前的要求基线，不是事后记录。它记录用户确认的要求与 AI 可自主执行的范围。状态：FROZEN=用户/上游确认；AI决定（非用户确认）；OPEN=待确认。
> 提问使用 docs/pcb-kickoff-checklist.md；本文件是回答后的单一事实源。模板见 docs/pcb-requirements-summary-template.md。

## 1. 上游冻结输入
- 原理图版本/活读摘要文件、netMap 依据、器件数/网络数、DRC 基线；不允许改选型/保护/网表（或明确允许范围）。

## 2. 功能、使用场景与产品形态
- 这块板要做什么、给谁用、目标场景；产品形态（模块/开发板/扩展板）。
- 非目标/明确不做的事。

## 3. 机械、板框、安装孔与接口位置
- 板框尺寸/形状/圆角、板厚限制、安装孔数量/孔径/位置（到相邻边距离）。
- 连接器所在边/朝向/过伸、按键/LED/测试点/外壳铜柱/标准扩展板兼容性。

## 4. 层叠、工艺、装配面与阻抗
- 2层还是4层、材料、板厚、铜厚、表面处理、板厂 profile/受控阻抗要求。
- Top-only 还是双面 SMD；Bottom 是否允许器件；via-in-pad/填平/塞孔工艺是否批准。

## 5. 电源、保护、热与载流边界
- 输入电压范围、负载电流/同时供电限制、环境温度、保护方案是否冻结、载流/热预算。

## 6. 关键信号、EMC 与布线路由优先级
- USB/时钟/模拟/高速总线速率、阻抗/差分/等长/参考面/EMI 要求。
- 布线优先级顺序与关键网（USB/电源入口/电源轨/时钟/复位 → 普通 GPIO/LED/TP），允许的 waiver。

## 7. 布局对齐、GND via、丝印与位号要求
- 对齐组/排针排母/孔距/绕板边规则；GND via 要求与距离。
- 丝印字高/语言/位号可见性/接口逐脚标签/警告文字；不得后期才补丝印。

## 8. 交付、验收与 waiver 政策
- 交付范围（G4a 布局 / DRC0 / 完整 release gate / Gerber/BOM/坐标/3D/DFM/热/载流）。
- 验收门禁：layout quality、routing policy、geometry、referenceSilk、viaPlacement、release gate 等；允许的 waiver/OPEN 与停止点。

## 9. 未决问题、风险与用户确认
- 未决问题逐条：问题 / 推荐选项 / 影响 / 负责人 / 状态。
- 用户最终确认原文与日期；AI 代定项标“AI 决定（非用户确认）”。
- 本版已确认：confirmed_by 与 date 必须与 front matter 一致。
