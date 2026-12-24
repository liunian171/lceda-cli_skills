# PCB 绘制前要求概述（PCB Requirements Summary）模板

<!-- 使用：复制到 design/<project>/pcb-requirements-summary.md，先填草稿并与用户讨论。
     只有在用户明确确认后，才把 front matter 的 status 改为 confirmed、填写 confirmed_by；
     然后运行 scripts/audit/pre-design-requirements-gate.py --stage pcb --file <本文件>。
     门禁返回 ok:true 前，不得执行任何 PCB 写操作（createPcb/importChanges/板框/移动/布线/铺铜/丝印）。 -->

---
schema: lceda-pre-design-requirements/v1
stage: pcb
project: Arduino UNO R3 minimal system board
version: 2
date: 2026-12-24
status: confirmed
confirmed_by: 用户（2026-12-24 对话）
source: "用户 2026-12-24 指令：TP1-TP6 放背面；SW1 挪开 J6；给 C7/C9/LED2 位号留外部空间；U3 移到约(24,12)；允许局部布局调整；直接改实际工程。"
---

# PCB 绘制前要求概述 — Arduino UNO R3 minimal system board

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
- 对齐组/排针排母/孔距/绕板边规则；GND via 要求与距离。不同 pin 数但同一行/列的排针也要列入 alignmentGroups（例如 J2 1x8 与 J3 1x6 同一顶排行，axis=y）。
- **用户交互元件清单**（排针/排母、USB、按键、LED、测试点等）。
- **丝印分类与全部必需丝印清单**：① 位号丝印：每个元件一个，方向/字号/居中或对齐规则；相邻元件位置有规律；无空间时才允许背面具名补偿。② 用户丝印：IO口、按键、LED、测试点等每个用户会使用/观察的元件必须有含义丝印，全部列出（ref/pin/text/class）。
- 用户丝印：统一方向（可与位号不同）、使用面（Top/使用面）、字高与元件尺寸匹配（如排针钻孔半径1.6mm→丝印1.6mm高）、字高上限2.2mm且字宽随字高缩放；不得与封装丝印/焊盘重合；不得后期才补丝印。

## 8. 交付、验收与 waiver 政策
- 交付范围（G4a 布局 / DRC0 / 完整 release gate / Gerber/BOM/坐标/3D/DFM/热/载流）。
- 验收门禁：layout quality、routing policy、geometry、referenceSilk、viaPlacement、release gate 等；允许的 waiver/OPEN 与停止点。

## 9. 未决问题、风险与用户确认
- 未决问题逐条：问题 / 推荐选项 / 影响 / 负责人 / 状态。
- 用户最终确认原文与日期；AI 代定项标“AI 决定（非用户确认）”。
- 本版已确认：confirmed_by 与 date 必须与 front matter 一致。

### 用户本轮已确认的整改指令（2026-12-24）
- TP1–TP6 移至背面并使用背面用户丝印。
- SW1 挪开 J6，给 ICSP 用户丝印留正面空间。
- C7/C9/LED2 位号允许放封装外侧但须对齐/居中元件。
- U3(LDO) 移至约 (24,12)，重布 +3V3/+5V/GND 并重验。
- 直接在可见实际工程会话 928429ca… 修改，写前备份、写后回读。
- 来源=用户本轮指令；非 OPEN 项。
