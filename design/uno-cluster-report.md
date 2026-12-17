> **注**：本文件记录 E22 第一版（单页 8 簇 8 框）。2026-12-18 用户反馈后已改为多图页第二版，见 `design/uno-multipage-report.md`（3 图页 / 框为分区边界 / 桩线 60 / 框内边距 34 / 标签位置复核）。

# UNO R3 元件簇整理与分框报告

- 工程：`Arduino UNO R3 最小系统板 · 原理图`（`50890104b60a4ad58b9ec7504028c606`，ONLINE）
- 时间：2026-12-18 ｜ 流程：E22（框约束与原理图整理）｜ 日志：`docs/log.md` L-042
- 产物：`design/uno-cluster-plan.json`（布局/框/坐标）、`design/shots/uno-cluster-boxes.png`（整页渲染）、本报告
- 脚本：`scripts/build/uno_cluster_layout.py`（离线排布+校验+生成 apply 脚本）、`scripts/build/uno-cluster-apply-{a,b,c}.js`（写入）

## 1. 分区规则与簇定义

规则：每个**功能元件簇** = 1 个核心元件（IC / 接口 / 开关 / 晶振 / LED）及其功能相关的周边元件（去耦、限流、上下拉、匹配、保护等）；
每簇一个橙色圆角矩形框，框标题贴框上边（左上角，编号按阅读顺序 1→8：先上排左→右，再下排左→右）。

| # | 簇名（框标题） | 核心元件 | 周边元件（角色） | 成员数 | 框 `[minX,minY,maxX,maxY]` |
|---|---|---|---|---:|---|
| 1 | `1  USB-C 输入 · J1` | J1 (Type-C-16P) | R1/R2（USB_DP/DN 22Ω 串阻）、R3/R4（CC1/CC2 5.1k 下拉） | 5 | `[26, 496, 304, 754]` |
| 2 | `2  CH340C USB-UART · U2` | U2 (CH340C) | C1（CH_V3 内部 LDO 去耦 100nF）、C6（+5V VCC 去耦 10uF） | 3 | `[331, 493.5, 529, 753]` |
| 3 | `3  5V / 3.3V 电源 · U3` | U3 (AMS1117-3.3) | D1（VIN→+5V SS14 二极管）、C7（+3V3 输出滤波 10uF） | 3 | `[566, 543.5, 784, 748]` |
| 4 | `4  复位电路 · SW1` | SW1（复位按键） | R5（RESET 10k 上拉）、C5（DTR→RESET 100nF 自动复位耦合） | 3 | `[816, 563.5, 964, 748.5]` |
| 5 | `5  状态指示 · LED` | LED1（PWR 绿）、LED2（D13 黄） | R6（PWR 1k 限流）、R7（D13 1k 限流） | 4 | `[996, 508, 1144, 756.5]` |
| 6 | `6  16MHz 晶振 Y1` | Y1 (16MHz) | C3/C4（XTAL1/XTAL2 22pF 匹配电容） | 3 | `[26, 233.5, 174, 416.5]` |
| 7 | `7  ATmega328P-AU 主控 U1` | U1 (ATmega328P-AU) | C2（AREF 100nF 去耦）、C8/C9（+5V 100nF 去耦） | 4 | `[256, 133.5, 704, 413]` |
| 8 | `8  UNO R3 排针 · J2-J6` | J2/J3/J4/J5/J6（接口接插件组） | —（接口簇本身全为连接器） | 5 | `[796, 172, 1144, 413]` |

覆盖核对：5+3+3+3+4+3+4+5 = **30/30 器件**（含 1 个图框共 31 个 component 对象），无遗漏、无重复。

归属说明：
- R1/R2 物理上在 J1 与 U2 之间，按“USB 输入信号调理”归簇 1；其另一端 `UD_P/UD_N` 接 U2。
- C5 跨 `DTR`（U2.13）与 `RESET`，按“复位网络”归簇 4（自动复位耦合电容）。
- 原独立标题“7 MCU 去耦”按“核心 + 周边”规则并入簇 7（C2/C8/C9 为 U1 周边）；C1/C6 归 CH340C、C7 归电源。
- 原“6 复位 / 16MHz 晶振”拆为 2 个独立功能簇（簇 4 复位电路、簇 6 16MHz 晶振），各有一个核心元件。
- 排针簇无单一 IC，核心视为接口连接器组（J2–J6）。

## 2. 布局与框

- 画布：A4 1170×825（图纸单位 10 mil）；两排布置，框间距：上排 33.5、下排 87（右端对齐到 1144，左起 26）。
- 框：`sch_PrimitiveRectangle.create(topLeftX, topLeftY, width, height, cornerRadius=6, rotation=0, color='#FFA500', fillColor='none', lineWidth=2, lineType=null, fillStyle=null)`，共 8 个，id：
  `4e81a8c9a6e7f43f`、`2c50b740ee026dfb`、`edd81bf6b42a6561`、`0a2467da03545961`、`56976f16627caa6b`、`b3258fdfb50b8f99`、`c96a3834910a51d6`、`03214dbe58a7db96`。
- 标题：更新原有 8 个 `PrimitiveText`（字号 14 / 橙色 `#FFA500` / 加粗 / 左下对齐），贴在各自框上边 `y = boxTop + 3~4.5`、`x = boxLeft + 8`。
- 全部器件中心对齐到 10 单位栅格（引脚/桩线端点落在 5 单位栅格，与原工程一致）。
- 生成前离线校验 0 问题：本体间距、位号/值文字带（上下各 14）与 footprint 互不重叠、137 根桩线不出框（端点距框边最小 14）、不穿异器件本体、无共线重叠/交叉/端点重合、P53 引脚与标签坐标 0 重合、无其他簇成员落入框内、框两两不重叠、标题不压本体/框/主标题。

## 3. 写入步骤（前端接口，ONLINE 工程按 P57 必须前端写）

| 步 | 动作 | 结果 |
|---|---|---|
| A | `sch_PrimitiveWire.delete(ids)` 删 136 根旧导线（1 根此前测试已删）+ `sch_PrimitiveComponent.modify` 移动 30 器件 | moved 30，moveErrors 0，wireAfterDel 0 |
| B | `sch_PrimitiveWire.create([[x1,y1,x2,y2]], net)` 重建 137 根桩线（标签由导线自动生成） | created 137 / wireAfter 137 / DRC 0 |
| C | `sch_PrimitiveText.modify` 改 8 个簇标题 + `sch_PrimitiveRectangle.create` 建 8 个框 | texts 8 ok / rects 8 / DRC 0 |
| — | `sch_Document.save()` | true |

踩坑记录：
- 首次布局按居中计算产生 `.5` 坐标 → 器件落在半格上（离线排版不知），DRC 报 48 条 `NETOBJECTONGRID`；全部中心吸附 10 单位后消失（→ P58）。
- apply-b 初版把 STUBS 当对象读 `s.x1`（实际是数组）→ 137 次 `create failed!`；改解构后一次成功。

## 4. 验收结果（执行 → 审查）

| 判据 | 结果 | 证据 |
|---|---|---|
| `netMap` 逐键 diff（vs 整理前 `pre-boxes`） | **0**（38 键 / 137 连接全一致） | `design/snapshots/pre-boxes.json` vs `design/snapshots/uno-after-cluster-boxes.json` |
| 计数 | 137 导线 / 31 component / 164 attr / 38 网络 / 137 连接 / DRC 0 | `uno-after-cluster-boxes.json` |
| P53 引脚/标签坐标重合 | 0（150 引脚 / 137 标签；共轴 552+60） | `design/uno-after-cluster-coincide.json` |
| wire-audit | overlap / tJunction / endpoint / midCross / suspectMerge / crossing / labels dangling / diffNetRectHit 全 0 | `design/uno-after-cluster-wire-audit.json` |
| 框/标题落盘（重开标签页） | comps 31 / wires 137 / **rects 8 / texts 9** / nets 38 / conns 137 / DRC 0 | `design/uno-cluster-reopen-verify.json` |
| 框内归属（几何） | 8 框 min stub 边距 = 14；137 网络标签锚点全部落在所属框内；无外来器件 | 布局校验（issues 0） |
| 视觉 | 8 框 + 8 标题 + 器件/桩线/网名全在框内，无压图 | `design/shots/uno-cluster-boxes.png` |

## 5. 遗留 / 未验证

- 框为图形注释图元，未测试导出 PDF 后框/标题是否保留（属 E11/E22 剩余项）；当前未引入 DRC 警告、不参与网表（DRC 0、netMap 0 diff）。
- 新 headless 会话复核因 P2（同工程第二窗口 ready 骗人/文档 ready 超时/数据为空）无法读取同工程；本轮以**用户窗口 closeDocument + openDocument 重开标签页**完成持久化验收（`design/uno-cluster-reopen-verify.json`）。
