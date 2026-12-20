# 待解决流程 · 现象登记（Pending Flows）

> 作用：记录**已经暴露但未修复**的问题现象，以及每条现象引出的"待解决流程"编号。
> 约定：本文件**只登记、不修复**。修复/探究由用户主导，AI 只按用户指令推进。
> 流程条目本身写在 `docs/execution-plan.md`（E 编号），两侧用编号互指。
> 唯一来源是本文件；桌面 `LCEDA-后续流程提醒.md` 只是指针与摘要，不再维护全文。

当前工程基线（不要混）：

| 工程 | UUID | 基线 | 状态 |
|---|---|---|---|
| **USB 拓展坞原件（正式基线）** | `c963cd81…` | `after-blind-fix.json`：57 导线 / 171 段 / 20 网络 / 86 连接 / DRC 0 | **正式基线**；命名、NC、重画、盲检均在此完成（L-026~L-031） |
| USB 拓展坞验证副本（旧） | `460ca605…` | 57 导线 / 173 段 / 20 网络 / 86 连接，DRC 1 warn | 修复前基线，归档只读，不再使用 |
| UNO R3 最小系统板（新） | `50890104b60a4ad58b9ec7504028c606` | 30 器件 / 137 导线 / 38 网络 / 137 引脚连接 / 9 文本，DRC 0 | 本轮从零建成并验收 |

> 更新（2026-12-15 02:52）：原表写「副本 460ca605 为当前基线、原件未动」是 2026-12-14 的状态；用户明确指定改原件后正式基线已迁至原件（见 `AGENTS.md` 基线段）。

---

## A. 旧工程遗留（USB 拓展坞，2026-12-13 立）

### A-1 · 网络标签之间不重叠，并纠正位置 → 流程 E13
- 现状：`wire-audit.js` 查「标签悬空」「标签压异网络导线」，**没有「标签 ↔ 标签」重叠项**；现由像素盲检（`scripts/audit/blind-check.py` + `scan-overlap.sh`）补上，仍缺纯语义判据（归 E13 剩余）。
- 判据：两个标签文本框相交即重叠；`rectHit` 只覆盖「标签 vs 导线」；数据层无字符包围盒，精确判靠 `renderRegion` 像素分图层（P45/§5.4）。
- 注意：**归属靠 `parentPrimitiveId`，坐标不参与电气**（P46 实测：脱线移动 `netDiff=0`、`parent` 不变）；「挪到别的导线上就会改电气」是未实测的旧推断，已按 P46 改为「机制上不改，待单测验证」。
- 出处：`docs/log.md` L-011~L-012、`docs/cli-playbook.md` P33。

### A-2 · 元件与元件相对坐标；去耦电容的网络相关性 → 流程 E14
- 原理图坐标是图纸单位，PCB 是 mm，不可混比。
- 已实测 `sch_Document.checkComponentOverlaps()` **只查器件 AABB，不查导线/标签**。
- 去耦判据用 `netMap`：两端分别落在目标电源网与 GND；一端悬空或两端同网 = 失效，DRC 未必报。
- **2026-12-17 已收口（L-038）**：UNO R3 E14 核查全部通过——位置核查表（参考锚点 U1 中心，SCH 侧）+ 去耦归属表（C1/C6/C7/C8/C9 电源轨+GND PASS；C2/C3/C4/C5 为非去耦功能电容无悬空/同网）+ 判据全 true；产物 `design/uno-e14-report.md`。同时发现并修复 UNO 导线未落盘丢失（P54）。

### A-3 · 两器件间未命名的导线命名 → 流程 E15
- 基线本就有 7 根 `net == ''` 的线（`e922`/`e927`/`e998`/`e1019`/`e2828` 等），不是新问题。
- 命名后必须验 `netMap` 成员，不能只看网络数增加。
- `modify` 只传 `line` 会清空 net → 断线；走 `remove + add`。

**2026-12-15 已收口 7/7（L-026 → L-030/L-031）**，实际路径与原来设想不同，按「改动面从小到大」：

| 线型 | 唯一可行接口 | 备注 |
|---|---|---|
| 全直角线 | `modify({net})` | 不动几何、段数不变；比 `remove+add` 安全 |
| 含斜线段 | `remove` + `add` 直角重建 | `modify({net})` 对它**静默失败**（P40） |
| 零长线（两脚重合） | `addNetLabel({net,x,y})` | net 字段存不住（P41） |
| 电源符号定网的线 | **不改** | `3ebc2393…` 是 GND 符号经 USB2.7 到 C7.2/C6.2 的有效接地折线 |

7 根的去向：`e922→VDD33`、`e927→VDD18`、`e998→XOUT`（重建直角）、`e1019→XIN`（重画直角，L-030）、
`e2828→LED_A`（零长线用标签）、`30966c8f→GND`、`3ebc2393…` 认定有效接地折线不改；`netMap` 逐键 0。

**遗留 O-12 已闭合**：`LED_A` 标签（`align=1`）锚点移到 `(865,585)` 后像素判 CLEAR（L-031），无需移动器件。

### A-4 · 原理图绘制的前提准备（选型 / PCB 大方向）→ 流程 E16
- 已在 `docs/execution-plan.md` E16 展开；**未标准化元件的选型 → 查数据手册 → 确认原件选型**的完整步骤见本文件 **E 节**（2026-12-15 补）。

---

## B. UNO R3 从零绘制阶段新暴露（2026-12-14，本轮）

三条都是**"电气正确但不好读"**这一类：网表零差异、DRC 0，问题全在"人和下一位 AI 看不懂"。

### B-1 · 图纸标题 / 功能块标题与电路图形重合 → 流程 E19、E20

**现象**
把 9 条功能块标题写进图页后，标题文字压在器件本体、位号/值的文字带、桩线和网络名上；
第一次以为"文字太少看不见"，加了样式后能看见，但立刻变成**压图**；整页重排后仍有一半标题压着东西。

**具体出处（可复查）**

| 环节 | 证据 |
|---|---|
| 标题写入 | `scripts/build/uno-r3-text.js`（9 条 `[x,y,text]` 全部手填） |
| 首次渲染无字 | `design/shots/uno-r3-full2.png` —— 文本已写入但画面看不到 |
| 加样式后可见 | `scripts/build/uno-r3-text-style.js` → `design/shots/uno-r3-full3.png` |
| 手调 4 条坐标 | `scripts/build/uno-r3-text-move.js`（主标题、③电源、⑤复位晶振、⑦排针）→ `uno-r3-full4.png` |
| 重排后仍压 | `design/shots/uno-r3-v2.png` |
| 改为自动搜空位 | `scripts/build/uno_titles.py` + `uno-r3-titles.js` → `design/shots/uno-r3-v3.png` |

注意：`uno-r3-titles.js` 的写法是**先删旧文本再写新的**，因此中间态等于"先把标注去掉、再按新坐标补回"。
如果只看某一帧，会以为是"选择了去掉标注"。实际处置是**换位置**，不是取消标注。

**引出两个待解决流程**
1. **E19 · 如何移动"局部/整块电路"**（不是单挪一个器件）
   - 需要移动的粒度和场景：整块（如"复位 + 晶振"6 个器件 + 全部桩线）、局部（同一网络上的几个引脚）。
   - 已掌握：`sch_PrimitiveComponent.modify(id, {x, y})` 可挪单个器件本体；但**导线不会跟着走**，必须 `remove + add` 重写；
     本轮的重排就是"改坐标 + 清空整页 + 重建"，属于"整体重排"，**不是**"局部移动"。
   - 未验证：有没有框选/分组/整体平移的 API；`modify` 批量传多个 id 是否可行；一次挪动后 `netMap` 是否逐键不变。

2. **E20 · 如何检查"标题/文字"与"电路图形"是否重合**
   - 已掌握：没有"文本真实包围盒"接口，宽度只能按字数估（中文约 1 em、西文约 0.55 em），高度按字号。
   - 已实现（本次临时补的）：`scripts/build/uno_layout.py` 的 `LABEL_LABEL / LABEL_BODY / LABEL_WIRE` 三类检查，
     只覆盖**位号/值**（符号定义决定的上下各约 12 单位），**不覆盖**手工加的 `PrimitiveText`。
   - 未解决：手工文本的 x/y 是"左下角锚点"还是"中心锚点"、行高系数、多行换行规则，都没有实测；
     所以现在只能靠 `uno_titles.py` 用"估算矩形 + 搜索空位"绕开，属于**近似**而不是判定。

---

### B-2 · 只有"单引脚短桩 + 网络名"，没有元件之间的直观连线 → 流程 E21

**现象**
整页每个引脚引出一根 40 单位短桩、桩上挂网络名，靠同名合并成网络。电气正确（38 网络、137 引脚连接、零差异），
但**看不出"这个电阻接在哪颗芯片的哪个脚"**——例如 R1/R2 与 CH340 的 `UD_P`/`UD_N`、C3/C4 与 Y1 的两端、
去耦电容与 MCU 的电源脚，全部只靠"网名相同"暗示，读者要自己去找同名标签。

**具体出处**

| 环节 | 证据 |
|---|---|
| 画法决定点 | `docs/log.md` L-023 决策表第 6 步；`scripts/build/uno_gen.py` 生成的 137 根桩线 |
| 结果数据 | `design/uno-verify2.json`（`nets 38 / pinCount 137 / drc 0`） |
| 视觉证据 | `design/shots/uno-r3-schematic-final.png`、`design/shots/uno-zoom2.png` |

**引出两个待解决流程**
1. **E21-a · 单个元件电路与网络标签的移动**
   - 为什么需要：要让"R1 靠近 CH340 的 UD_P 脚"可读，必须先能把"器件 + 它的桩线 + 桩上的网名"当成一个单元挪动。
   - 已掌握：桩线 = `sch_SourcePrimitiveWire.add({ line: [[x1,y1,x2,y2]], net })`，短桩搬家的实际动作是"删旧桩 → 按新坐标 add"。
   - 未验证：网名是画在导线上的属性还是独立 `NetLabel` 图元（本轮只用了导线 `net` 字段，**没用到** `NetLabel` 类）；
     若用独立标签，移动时 `parentPrimitiveId` 才是电气归属，坐标不是（P33 / A-1）。

2. **E21-b · 同一网络标签下的电路合并**（把多根短桩并成一条直观的线）
   - 为什么需要：现在 `+5V` 有 16 个成员、`GND` 有 30 个成员，散在全页；合并成一条主干 + 分支才有"电路"的样子。
   - 已掌握：同名网络**本来就已经电气合并**（实测 `NA=[R1.2,R2.2]`），缺的只是"几何上的一条线"。
   - 硬约束（来自 P29）：**一根线挂多个网名 = 串联短接**，所以合并必须"一网一线"，不能一条线串多个网络。
   - 硬约束（来自 P30/P31）：`modify` 是"合并段"语义，拼线只能 `remove + add`；`add` 拒绝斜线，折线必须全直角。
   - 未验证：折线拐点如果恰好落在第三个引脚上 = 短路（旧工程踩过的"折点压引脚"），
     目前只有 `wire-audit.js` 的 `pins.midCross` 能事后检出，**没有"布线前避让"的能力**；总线（bus）图元是否可用也未查。

**2026-12-19 第一版 route-v1 已落 P1/P2（L-050 / L-051）**：簇内同网 ≥2 引脚改真实正交走线（单脚网留 60 桩 + 网名）；`design/uno-route-plan-v1.json`、`uno-route-apply-p{1,2,3}.js`。P1 created 18 + kept 7 → wiresAfter 16 / expected 25 / DRC 0；P2 created 11 + kept 5 → wiresAfter 13 / expected 16 / DRC 0；**P3 未执行**。随后 v6 只重排了 P1（覆盖 route-v1 的 P1）。读数：同网多次 create 并入同一 wire 图元，导线数 ≠ create 次数，对账看 netMap 逐键（38/137 0 diff）。
**仍留（不自动执行）**：E21-b 总线图元是否存在及语义未查；「拐点避让」现由离线生成器 `uno_route_layout*.py` 预检（issues 0），但异网交叉仍存在（v6 crossings 40）；v7 返工中（见 E22 第六版 / B-4）。

---

### B-3 · 文本说明与元件/网络位置混乱，标签难指向对应电路 → 流程 E22

**现象**
页面上 9 条标题 + 30 个器件 + 137 个网络名，全部靠坐标远近暗示归属。读者看到"③ 5V / 3.3V 电源"这行字，
要自己判断它管的是哪一片——因为**没有任何边界**把这一片框起来。同理"④ 排针""⑦ 去耦"都只是靠近，不是包含。

**具体出处**

| 环节 | 证据 |
|---|---|
| 现状图 | `design/shots/uno-r3-schematic-final.png`（标题是按"最近空位"自动摆的，不是按区块边界摆的） |
| 自动搜位的结果 | `design/uno-titles.json`（8 条坐标，全部由"离参考器件最近且不压东西"决定） |
| 编号与内容的偏差 | 标题编号 1..8 与实际阅读顺序不一致（④ 在右上、⑤ 在中间），因为没有分区可依 |

**引出待解决流程**
- **E22 · 用框约束元件电路的位置，并整理原理图**
  - 目标形状：每个功能块一个矩形边界 + 块标题贴在框上边 + 块内编号，导出 PDF 后仍可读。
  - 已掌握：本轮**没有使用任何矩形/图元框**，图上只有器件、导线、`PrimitiveText` 三类图元。
  - 未验证：`doc api --search` 里有没有 rect / frame / group 类图元；框是否参与 DRC、是否影响网表、是否跟随块内器件一起移动；
    "框内器件批量移动"本质上还是回到 E19。

**2026-12-18 第一版已收口（L-042 / P58）**：`sch_PrimitiveRectangle` 存在且为**纯图形注释**——8 个橙色圆角框写入后 DRC 0、网表 38 网/137 连接逐键不变；框不参与 DRC/网表。
UNO R3 按 8 个功能元件簇（核心 + 周边，30/30 器件）完成重排：两排布局，每簇一个框、标题贴框上边、编号按阅读顺序 1→8；前端接口重排（delete 旧线 → 器件 modify 吸附 10 栅格 → create 137 桩线 → Text.modify + Rectangle.create → save）。
验收：`netMap` 逐键 0 diff、DRC 0、P53 0 重合、wire-audit 全 0、重开标签页 comps 31/wires 137/rects 8/texts 9/nets 38/conns 137/DRC 0。产物 `design/uno-cluster-plan.json`、`design/uno-cluster-report.md`、`design/shots/uno-cluster-boxes.png`。
**仍留**：框/标题导出 PDF 是否保留（待 E11 一并验）；后续增删器件需重跑 `scripts/build/uno_cluster_layout.py` 并重排。
**2026-12-18 第二版（L-043 / P59）**：用户反馈框应是区分簇的区域边界而非紧包围 → 单页 8 簇改为 **3 图页**（P1 USB与串口 / P2 电源与复位指示 / P3 主控与晶振排针），框内边距 34、桩线 60、簇内更分散；137 标签全部在所属框内（距框边≥52）且不压本体。netMap 逐键 0 diff、每页 DRC 0、check-coincide 0、wire-audit 全 0、重开标签页复核一致。详见 `design/uno-multipage-report.md`。

**2026-12-18 第三版（L-044 / P59）**：用户要求优化簇位置、框扩大铺满页区、改图页名 → 框外沿统一贴 `[20,20,1150,760]`（间距 30、内边距 24、标题栏保留 `[880,20,1150,180]`）；三页名改为 `USB输入与串口` / `电源与复位指示` / `主控晶振排针` 并经重开确认（v2「P2/P3 树名不可改」结论作废）。重开 9/34/2/3、11/24/3/4、13/79/3/4，DRC 0；`netMap` 38/137 逐键 0 diff；逐页 coincide/wire-audit 全 0。详见 `design/uno-multipage-report-v3.md`。
**仍留（不自动执行）**：框/标题导出 PDF 待 E11；`AGENTS.md` / `README.md` 状态表与基线数字待用户确认后更新；P3 页名 `主控晶振排针` 与页内标题 `ATmega328P 主控 / 晶振 / 排针` 措辞是否统一由用户定。
**2026-12-18 第四版（L-045 / L-046 / P60）**：真实 GUI 截图发现 v3 压右下标题栏（实测标题栏 `x 561..1170 / y 0..190`，v3 预留方位错误）→ v4 以 `KEEP=[550,0,1170,200]` 重排：P1 c1 `[20,20,550,760]`/c2 `[580,200,1150,760]`；P2 c3 `[20,20,300,760]`/c4 `[330,20,550,760]`/c5 `[580,200,1150,760]`；P3 c6 `[20,380,270,760]`/c7 `[300,380,1150,760]`/c8 `[20,20,550,350]`。验收：重开 9/34/2/3、11/24/3/4、13/79/3/4 全 DRC 0；`netMap` 38/137 逐键 0 diff；逐页 coincide/wire-audit 全 0；真实截图 TB 内 orange/green 像素 0、框线距 TB ≥12px。详见 `design/uno-multipage-report-v4.md`。
**2026-12-18 第五版 + 明细表规范（L-047 / L-048 / P61）**：新增规范——每张电路图页隐藏明细表（P1~P3 `showTitleBlock=false`），整个原理图只留专用页 P4 `0fd386047b36706a`「项目明细表」显示明细表（`showTitleBlock=true`，页眉/说明 2 文本，页 4 共 4，DRC 0）；因此 v5 布局取消标题栏避让区，v5 生成器 `KEEP=None`，版心 `[20,20]-[1150,760]` 整幅铺满（P1 530+570 宽×740 高；P2 280+220+570×740；P3 上排 250+850×380、下排 1130×330；覆盖率 97.3/94.7/94.6%）。验收：四页关标签重开 9/34/2/3、11/24/3/4、13/79/3/4、1/0/0/2 全 DRC 0；`netMap` 38/137 逐键 0 diff；逐页 coincide/wire-audit 全 0；四页开关 false/false/false/true；真实 GUI 四张 `shots/uno-mp-v5-p{1,2,3,4}-gui.png`。详见 `design/uno-multipage-report-v5.md`；`AGENTS.md` 硬约束 13 已写入。
**仍留（不自动执行）**：框/标题导出 PDF 待 E11；`AGENTS.md`/`README.md` 旧状态表数字待用户确认是否同步；P4 明细表的绘制/审核/Part Number 字段待用户提供内容。
**2026-12-19 第六版 v6「核心元件为主体」（L-051 / L-053）**：用户要求按核心元件引脚朝向摆放周边元件（引脚朝左则所连元件放左边），布线前先考虑摆放。`uno_reflow_v6.py` → `uno-layout-v6-positions.json`（26 位号）+ `uno-mp-geom-v6-virtual.json`；`uno_route_layout_v6.py` → `uno-route-plan-v6.json`（issues 0 / crossings 40）；**只应用了 P1**（`apply-v6-p1.json`：moved 8 / wiresAfter 16 / expected 25 / **drcN 10 ONENETNAME** / save true；异常 wiresBefore 6、wiresAfterDel 1 未解释）。`_netmap_v6.txt` 38 网/137 连接 vs `after-layout5` 逐键 0 diff。目视（`shots/v6_p1_after_apply.png`）：c1 仍乱、c2 有交叉（L-049）。
**v7 进行中（未落盘，L-053）**：按用户新规范重排 P1 c2 / P2 c3~c5 / P3 c6~c8（J1 簇由用户专门指导）；电源/地用 netflag（`Ground`/`Power`）；同簇同轴直连、跨簇 stub+Name；无交叉、标签不压字；验收 DRC 0 + netMap 0 diff + 重开。当前无 v7 plan / apply 脚本；P2 仍 route-v1（13 线）、P3 仍 v5（79 线）。
**仍留（不自动执行）**：v6 的 P1 DRC 10（→ E23 / B-4）；v7 未做；框/标题导出 PDF 待 E11；`AGENTS.md`/`README.md` 旧状态表数字；P4 明细表内容。

### B-4 · 同网多次 create 致同一导线挂两个同名 Name 属性 → DRC 10 条 ONENETNAME（v6 P1）→ 流程 E23

**现象**：v6 P1 应用后 DRC 报 10 条 `warn:ONENETNAME`（`DTR、DTR`、`+5V、+5V`、`CC1、CC1`、`CC2、CC2`、`GND、GND`×2、`USB_DN、USB_DN`、`USB_DP、USB_DP`、`CH_V3、CH_V3`），全部在 P1 `1ea7c759aced6d86`；电气 netMap 未变（38/137 0 diff）。

**具体出处**

| 环节 | 证据 |
|---|---|
| DRC 明细 | `design/_drc_now.json`（02:28:31）total 10 byType warn 10，逐条 rule/raw.net/raw.primitives（`970e9a16bb8c326b` 等 10 个 primitiveId） |
| 逐 wire 属性 | `design/_state_p1_now.json`（02:08）：16 wire / 34 label；10 根 wire 各挂 2 个同名 `Name`（同父同坐标同旋转），另 6 根各 1 个；DTR kept 桩（nseg 1）两标签都在 935,385；GND 长线 nseg 43 与 15 各 2 个 |
| 机制探针 | `_probe-wirelabel.json`：w1 `create(net TESTA)` → 1 wire；w2 同网共端再 create → 同 primitiveId、line 2 段；探针后 ONENETNAME 10→11。`_probe-wirelabel2.json`：一次 create 多段 → 1 wire + 1 Name。`_probe-wirelabel3.json`：无 net create → wire.net '' 但带一个空值 Name；netflag 不自动给无 net 导线定网。`_probe-label-move.json`：挪一个 DTR 标签 935→915 成功、netMap SAME、DRC 仍 10 |
| 未查明 | ① +5V/CC1/CC2/CH_V3 在 v6 中仅 1 次 create 却也双 Name；② DTR kept 桩 nseg 1 双 Name；③ v6 P1 `wiresBefore 6` 与 `wireDel true → wiresAfterDel 1` 的异常。均**未验证** |

**引出待解决流程**：**E23 · ONENETNAME 双 Name 根因确认与消除**——查第二来源（残留 wire 合并？kept 桩重建？）；验证 `sch_PrimitiveAttribute.delete(id)`（返回非 Promise）删除多余 Name，或重建时一次 create 完整折线能否清零；判据：v7 应用后 DRC 0 且每根 wire 恰 1 个 Name。**未开始 · 不自动执行**。

---

## C. 三条共性（记录用）

| 共性 | 说明 | 归属流程 |
|---|---|---|
| 缺"分组"概念 | 器件、导线、文本三者互不认识，任何"整块"操作都要手工列出成员 | E19、E22 |
| 文本从不进几何检查 | 位号/值靠符号定义、手工标题靠估算；两者都不在 `wire-audit` / `checkComponentOverlaps` 里 | E20 |
| 电气正确 ≠ 可读 | 38 网络零差异、DRC 0，仍然"看不懂"；可读性没有判据，只有目视 | E21、E22 |

---

## D. 检查手段现状（写流程时的依据）

| 手段 | 覆盖 | 不覆盖 |
|---|---|---|
| `scripts/audit/wire-audit.js` | 导线几何、网络成员、标签悬空/压异网线 | 标签↔标签、文字↔任何东西 |
| `scripts/audit/snapshot.js` | 四件套基线（身份/电气/视觉/DRC） | 同上 |
| `sch_Document.checkComponentOverlaps()` | 器件 AABB 互压 | 导线、标签、文字 |
| `scripts/build/uno_layout.py` | 本体互压、桩线穿本体、共线短接、端点压脚、十字交叉、**位号/值的文字带** | 手工 `PrimitiveText`、网名文字真实宽度 |
| `sch_Document.renderRegion` | 出图目视（唯一可信画面） | 不能自动判定"压没压" |

---

## E. 未标准化元件的选型定型流程（待开展）→ 流程 E16

> 登记（2026-12-15）：当前仍有一批**未器件标准化**的元件（无 `Supplier Part`、参数/命名不统一、选型理由缺失），
> 后续统一走「器件选型 → 查数据手册 → 确认原件选型」的流程，不在修复轮里随手定料。

**当前范围（USB 拓展坞审计口径，随工程更新）**

| 类别 | 现状 | 出处 |
|---|---|---|
| BOM 缺料 | 17 个料位无 `Supplier Part`：13 个电容 + 3 个电阻 + LED1 | E3 审计（execution-plan §2） |
| 命名不统一 | C1/C2 值 `100nF`，其余电容 `0.1uF`（BOM 会拆两行）；Value 未标准化 | 同上 |
| 选型依据缺失 | 无「关键参数 + 为何选它 + 数据手册出处」记录 | E16 未开始 |

**流程步骤（每颗/每类未标准化元件都要走）**

1. **盘点归类**：从网表/BOM 导出无 `Supplier Part`、无封装备注、Value 不统一的料位，按功能归组（去耦电容 / 限流电阻 / LED / 接口保护等）。
2. **明确电气与功能要求**：从原理图网络与引脚名反推（如 VDD33 去耦、LED 限流），列出电压、电流、容值/阻值、精度/容差、封装、温度范围、频率等约束；有取舍或缺信息 → **先向用户提问确认**，不自行假设。
3. **查数据手册（Datasheet）**：查原厂/立创资料，记录：绝对最大额定值、推荐工作条件、关键电气参数表、引脚定义、封装尺寸、典型应用电路、温度/精度曲线；**记录来源 URL 与版本/日期**，不只写「查过」。
4. **候选比选**：在立创商城按参数筛选，比较价格、起订量、库存/交期、封装兼容性、替代料；定下 `Supplier Part`、`Manufacturer Part`、标准化 `Value`（如电容统一 `0.1uF`）与封装。
5. **用户确认选型**：给出「候选对比 + 推荐 + 成本/库存差异 + 风险」让用户拍板（成本、供货、是否坚持原设计）。
6. **落图与 BOM**：写入器件属性（`Supplier Part`/`Manufacturer Part`/`Value`），统一同值命名；重生成 BOM 确认 17 料位全部有号。
7. **回归验证**：`netMap` 逐键不变（换料不改电气连接）、DRC 条目不增、BOM 字段齐全、`renderRegion` 无新增文字压图；每步存快照。
8. **记录**：产出选型表（每项：位号、参数需求、候选、最终 `Supplier Part`、单价/起订量、数据手册出处、选型理由），并在 `docs/log.md` 记 L-xxx。

**验收标准**：全部料位有 `Supplier Part` + 关键参数 + 选型理由 + 数据手册出处；同值元件命名统一；`netMap` 逐键 0、DRC 不增；BOM 可直接导出。

**状态**：未开始 · 待用户主导（与 E16 合并推进）。

---

## F. UNO R3 P1 USB 簇 v8（2026-12-19，L-055）

### B-5 · USB 簇 v8 收口未完成：fix6 后未重渲染/未重跑 DRC、7 个 apply 脚本碎片化、草稿未清理 → 流程 E24

**现象**：v8 修改（R1→DP1、R2→DN1、R3→CC1、R4→CC2；上下 GND 分网）在 fix6 移完 R1/R2 属性文字后被用户叫停；之后只跑了 wire-audit 与 check-coincide，**没有**在 fix6 后重渲染目检、也没有重跑 DRC；写入链拆成 `uno-v8-apply-p1.js` + `fix1~fix6` 共 7 个脚本；`design/_v8_*.js/.py/.json` 与 `design/shots/_v8_*.png` 草稿仍在。

**具体出处**

| 环节 | 证据 |
|---|---|
| 写前/写后审计 | `design/uno-v8-pre-audit.json`（16/110/38/137，crossing diff 30，midCross 20）→ `design/uno-v8-after-audit.json`（24/56/39/137，crossing diff 1，midCross 3，其余 0）；`design/uno-v8-after-coincide.json`（pin 44/label 24 全 0） |
| 写入链 | `design/uno-v8-apply-p1.json`、`-fix.json`、`-fix2.json`…`-fix6.json`；fix5 `fdc31024fc6eec5c` 为最终 GND 线；fix6 `saved:true` 仅 moved 3 条属性 |
| DRC | fix4/fix5 的 JSON 里 `drcN 0`；fix6 的 JSON 无 DRC 字段 |
| 渲染 | 最后一张 `design/shots/uno-v8-p1-usb.png` 为 03:52（fix6 之前），fix6 后无新图 |
| 草稿 | `git status` 未跟踪 110 项（`design/_v8_*`、`design/_b4*.txt`、`design/shots/_v8_*.png` 等） |

**引出待解决流程**：**E24 · USB 簇 v8 收口**——① fix6 后 `renderRegion` 重渲染目检 R1/R2 文字是否还压线；② 重跑 DRC 确认 0；③ 把 7 个 apply 脚本合并成一个可复现脚本（AGENTS R2）；④ 清理 `design/_v8_*` 草稿（R4）；⑤ 更新 AGENTS/README 状态表。**未开始 · 不自动执行**。

---

## G. UNO R3 P1 USB 簇 v9（2026-12-19，L-056）

### B-6 · wire-audit labels 粗框误报（GND_U2 符号文字 vs CH_V3 线）—— 已定性为非缺陷，留作检查器改进项

**现象**：`design/uno-v9-after-audit.json` 的 `labels.diffNetRectHitCount=1`：GND_U2 符号的 `Global Net Name` 属性 (740,390) 用 ±9×±6 粗框估文字 → y384..396 碰 CH_V3 导线 y=385。实际渲染文字仅占 y387.6..392.4（离导线 2.6 单位），`design/shots/uno-v9-after-u2.png` 目检 CH_V3 与 GND 文字分开。

**出处**：`design/uno-v9-after-audit.json` labels.rows[2]（net GND, px 740, py 415, attr 740/390, rectHit 1, diff 1, elec GND）；`design/uno-v9-after-u2.png`；playbook P67「粗估文字框误报」。

**引出待解决流程**：检查器改用真实文本度量（宽≈4.5×字符数、高≈4.8，蓝字锚点左下）替代 ±9×±6 粗框 —— 归 E20（文字与图形冲突检查）产品化时一并处理。状态：未开始 · 不自动执行。

---

## H. 规范落地缺口（2026-12-19，L-057，硬约束 14/15 写入后）

### B-7 · 硬约束 14/15 的「未实测 / 无自动校验」缺口 → 流程 E26（并挂 E20）

**现象**（只登记，不修复）：

1. **netflag 四类型只有两类实测**：硬约束 15 列出 `Power / Ground / AnalogGround / ProtectGround`，但工程中只建过 `Ground`(GND) 与 `Power`(+5V)；`AnalogGround`（模拟地(A)）、`ProtectGround`（保护地(P)）、`Power` 网名 `VCC` 仅由 `doc api` 枚举确认（`ESCH_SourcePrimitiveComponentNetFlagType`），**写入返回值、rot0 几何、文字中心、删除清理均未实测**。
2. **标签对齐无自动校验**：硬约束 14 的判据 B4 `COLUMN_IRREGULAR` 只是「整齐度」提示（`blind-check.py`，按 y 间隔 >20 分连续组），且标为「整齐度，非错误」；目前没有「对齐不合格即 fail」的硬判据，也没有把存量各页标签列与「同行/同列 + 等距」逐组核对的检查脚本输出。
3. **存量页未按约束 14 重排**：已知成列的只有晶振四网标签（`x=815`, y 340/350/360/370，L-030）；其余 P1~P3 标签分布未做对齐核查（未验证）。

**出处**：`lceda-pro doc api --class-name ESCH_SourcePrimitiveComponentNetFlagType` 返回（4 值 + 朝向说明）；`docs/cli-playbook.md` P63/P67/P68 状态列；`scripts/audit/blind-check.py` B4 说明；`AGENTS.md` 硬约束 14/15；用户截图（网络标识菜单 5 项）。

**引出待解决流程**：**E26 · netflag 四类型写入补齐探针**（`execution-plan.md` §0）；对齐硬判据并入 **E20** 文字/图形检查产品化。状态：未开始 · 不自动执行。

---

## I. UNO R3 P1 USB 优化（2026-12-19，L-058）

### B-8 · 旧 `wire-audit.js` 对分支 WIRE 组的几何读数是伪值 → E27

**现象**：P1 上用「首段传 net + 后续段不传 net」方式创建了 2 个分支 WIRE 组（`3abcf0303c30916b` = VCC/C6 +5V 两连段；`ddfa5755c3de6511` = J1 GND A1B12/pin1/pin4 三段树）。`sch_PrimitiveWire.getAll().line` / `getState_Line()` 对分支组把多条 LINE 子记录链式错拼，出现虚构斜线段（如 `[330,440→390,460]`、`[380,460→390,480]`）；旧 `wire-audit.js` 基于该字段算几何，报 `pins.midCross=8`（`design/uno-usb-opt2-after-audit.json`），全落在这 2 个组。渲染 `renderRegion` 与源数据 `LINE` 记录均为正确直角走线；`scripts/audit/wire-graph-audit.js` 读源 LINE 得 midContacts 0、overlap/tJunction/endpoint/crossing 全 0（`design/uno-usb-opt2-after-graph.json`）。另有同一轮中旧 audit 的 labels 粗框误报 1 条（GND_U2/CH_V3，已登记 B-6）。

**出处**：`design/uno-usb-opt2-after-audit.json`（pins.midCross 8，wire 列表见 doc）；`design/uno-usb-opt2-after-graph.json`（wires 25/lines 34，真几何全 0）；`design/uno-usb-opt-fix2-p1.json`（fix2 同现象+DRC6）；`docs/cli-playbook.md` P69；`lceda-pro doc api --class-name SCH_PrimitiveWire`。

**引出待解决流程**：**E27 · wire-audit.js 适配分支 WIRE 组**（改为从 `sys_FileManager.getDocumentSource` 读 LINE 按 lineGroup 建图模型，保留 netMap/labels；单链页回归不退化）。在 E27 完成前，含分支组页面以 `wire-graph-audit.js` 为几何判据。**L-072 已收口**：`wire-audit.js` 已改读源 LINE；P1/P2 `midCross` 14/23→0，P3/P4 读数不变，netMap 不变，P1/P2/P4 gate PASS（P3 仅存量 B4）。状态：**已完成（L-072）**。

---

## J. 复用脚本与 USB 规范沉淀（2026-12-19，L-059）

### B-9 · 泛化复用脚本仅 dryRun 验证，写路径未落盘实测 → E28

**现象**（只登记，不修复）：

1. 本轮新增 `scripts/fix/apply-netflag-groups.js`（共享网络组写入）与 `scripts/fix/align-labels.js`（标签对齐）为通用脚本；为不改动已验收的 P1 工程，只对 P1 终态跑了 `dryRun`（只读激活页 + 读图元/源数据 + 判定），**未执行写入分支**（remove/create/createNetFlag/modify/save）。
2. `dryRun` 验证：`apply-netflag-groups.js` 9 组全判 `EXISTS` 且既有 group/flag id 全对上（`design/uno-usb-opt-reuse-groups-dryrun.json`）；`align-labels.js` 3 列 12 标签全判 `KEEP`（`design/uno-usb-opt-reuse-align-dryrun.json`）。`round-accept.py` 用 P1 既有终态产物跑出 PASS（`design/uno-usb-opt2-accept.json`），为离线汇总验证，不涉及写入。
3. 新脚本写路径复用的是 fix3（`uno-usb-opt-fix3-p1.js`）与 `move-netlabel.js` 已验证的同一 API 序列，但**脚本本体**（含预检失败分支、remove、回读校验、幂等重跑）尚未在真实改动中跑过；`round-accept.py` 的 FAIL 分支（netMap 差异、B1 stale、graph 缺 `--graph` 等）仅按代码路径存在，未构造负例实测。

**出处**：`design/uno-usb-opt-reuse-groups-dryrun.json`、`design/uno-usb-opt-reuse-align-dryrun.json`、`design/uno-usb-opt2-accept.json`；`scripts/fix/apply-netflag-groups.js`、`scripts/fix/align-labels.js`、`scripts/audit/round-accept.py`；playbook P70；`docs/usb-interface-wiring.md` §六；`docs/log.md` L-059。

**补充（L-060，2026-12-19）**：`apply-netflag-groups.js` 的写路径已在用户主导的「下壳地并入 GND」更正里首次实写验证（`remove.wires` 删 2 根 `USB_GND` 旧线 + 重建 2 组 `GND`+`Ground` rot0；输出 `design/uno-usbgnd-merge-apply-p1.json`：`ok true/errors[]/wireOk+flagPinOk true/DRC 0/save true`；后续 `round-accept.py --allow-net-diff 2` PASS）。**仍未实测**：`align-labels.js` 写路径、`round-accept.py` 的 FAIL 负例分支（netMap 非预期差异、B1 stale、缺 graph 等）、`apply-netflag-groups.js` 的预检拒绝分支；E28 保持「未开始 · 不自动执行」。

**引出待解决流程**：**E28 · 泛化复用脚本首次写路径实测**（下次新改动先用两脚本 `dryRun` 再写，落盘后跑 `snapshot/audit/graph/coincide` + `round-accept.py` + `render_page.py` 目检；有差异回写 P70）。状态：未开始 · 不自动执行（部分验证：L-060 已实写 apply 脚本）。

---

## K. P2 U3 簇重画（2026-12-19，L-061）

### B-10 · `apply-netflag-groups.js` 活页写超时 + 超时后后台继续写 → 并发冲突 → E29

**现象**（只登记，不修复）：
1. 对 P2 3 组（~17 段）调用 `apply-netflag-groups.js`（`dryRun:false`）单次 invoke 240s 预算耗尽，返回 `REQUEST_TIMEOUT invoke timed out after 239750ms ... the code may still be running in the render`（`design/uno-u3-opt-apply-p2.json` 为错误信封）；后台脚本实际继续写入了 3 根残线 + DRC 2 warn。
2. 超时后并发启动恢复脚本 `uno-u3-opt-apply-p2.js`，旧后台脚本仍在写 → +5V/GND 组被拆段叠 NAME（DRC 1 ONENETNAME）、旧锚点符号 `+5V@140,400`/`GND@120,270` 残留。
3. 根因：该脚本逐段 `create([seg])` 并逐段 sleep 校验；多组多段时总耗时超过 invoke 240s；无超时检测/重入保护。自写 `uno-u3-opt-fix2-p2.js` 改为每组一次 `create(完整 seg 数组, net)`，3 组整流程 62.8s 完成、DRC 0。

**出处**：`design/uno-u3-opt-apply-p2.json`（超时信封）、`design/uno-u3-opt-fix2-p2.json`（终态 ok true/DRC 0/save true）、`design/_tmp/u3_now2.json`/`u3_state3.json`（超时后状态探针，已清理）、`docs/cli-playbook.md` P74。

**引出待解决流程**：**E29 · 改进 `apply-netflag-groups.js`（整折线一次 create / 防重入 / 超时探测）**——① 每组一条连通树用一次 `create(segs, net)`（分支树同样一次传整组 segs）；② 写前探测残留线/符号；③ 输出耗时与残留检测，超时场景手册化（先只读探针确认再恢复）。状态：**未开始 · 不自动执行**。

---

## L. P2 其余簇与验收闸门存量问题（2026-12-19，L-061 验收暴露）

### B-11 · P2 c4/c5 未按规范重画，存量 B3 `GND@(440,420)` vs `RESET@(395,420)` 使 round-accept 唯一 FAIL → E30

**现象**：
1. P2 仅 c3（U3 簇）按硬约束 14/15/16/17 重画；c4「4 复位电路 · SW1」（SW1/R5/C5）与 c5「5 状态指示 · LED」（LED1/R6/R7/LED2）仍是旧图：导线多段乱绕、标签未成列、`RESET` 线含旧斜段/零长重复段（源 LINE 23 段）。
2. `blind-check.py` 在 P2 报 B3 `CLASH_DIFF_NET`：`GND@(440,420)`（wire `cee6097c1d6b4905`）与 `RESET@(395,420)`（wire `8821b97cf447ff22`）dx=45 < 阈值，属 c4 存量（写前快照 `pre-u3-opt.json` 即存在）；本轮 U3 重画消除了另一条 pre B3（`+3V3/+5V`），c4 这条未动 → `round-accept.py` verdict FAIL（唯一 issue），其余 15 项 PASS。

**出处**：`design/uno-u3-opt-accept.json`（issues: blind_b2_b5_zero CLASH 1）、`design/snapshots/pre-u3-opt.json`/`after-u3-opt.json`、`design/uno-u3-opt-after-audit.json`、`scripts/audit/blind-check.py` B3 规则。

**引出待解决流程**：**E30 · P2 c4/c5 按硬约束 14/15/16/17 重画并标签成列**（复位簇 SW1/R5/C5 与状态指示簇 LED1/R6/R7/LED2）——重画后 B3 CLASH 消 0、round-accept 复跑 PASS；须在 E29 完成或继续使用整折线一次 create 脚本后执行。状态：**未开始 · 不自动执行**。

---

## M. 新规范落地缺口（2026-12-19，L-062）

### B-12 · 新朝向/就近地规范与存量布局差异：横向滤波电容未重排 → E31

**现象**（只登记，不修复）：
1. L-062 新规范：滤波/去耦电容优先竖直摆放（rot90/270），电阻横向；地符号就近/同侧共享。刚改的 P2 U3 簇已按新规范（C7 竖放；U3.1 与 C7.2 各自 Ground）。
2. **存量不符**：P1 C1（rot180 横向）、C6（rot0 横向）仍为历史横向终态；P2 c4 的 C5 横向（归 E30 重画时改）；其他页（P3 等）电容朝向未核查（未验证）。本轮不追溯改已验收页。
3. 新规范地符号就近/同侧为定性原则，尚无可自动判定的「同侧」几何判据（盲检/审计只查 B3 标签重合，不检查地符号共享/距离）；仅靠渲染目检 + 人工规则。

**出处**：`AGENTS.md` §四 17/18；`docs/usb-interface-wiring.md` §三 规则 5 / §五 朝向规范 / §七；`design/uno-u3-opt3-p2.json`、`design/snapshots/after-u3-opt2.json`；`docs/log.md` L-062。

**引出待解决流程**：**E31 · 存量横向滤波电容按新朝向重排**（P1 C1/C6 等：旋成竖直并按就近/同侧补 Ground 符号与重排标签；netMap 逐键 0 diff、DRC 0、graph 0、渲染目检；P2 C5 并入 E30）；状态：**未开始 · 不自动执行**。


---

## N. 生成期断言与整簇生成器缺口（2026-12-19，L-064）

### B-13 · 生成期断言散在各脚本、整簇生成器未模板化 → E32

**现象**（只登记，不修复）：
1. 约束 19 的 9 项断言目前分散内联在各 build 脚本（`uno-u3-opt3-p2.js` 的格点/段校验、外部 `b02_build.js` 的 `seg()` 断言），没有共享 preflight 模块；新脚本容易漏项，仍会退回到「落盘后靠 `round-accept` 才发现」。
2. 约束 20 的整图/整簇生成器只有样板（`uno-u3-opt3-p2.js`、`b02_build.js`），没有统一模板/参数化；E30（P2 c4/c5 整簇重画）若仍用逐根删建增量脚本，会重演 L-061 的超时/并发风险。

**出处**：`AGENTS.md` §四 19/20；`docs/cli-playbook.md` P76/P77；`scripts/README.md` 生成器与生成期断言约定；`docs/log.md` L-064。

**引出待解决流程**：**E32 · 抽出共享生成期断言（preflight）模块并接入现有 build/fix 脚本；把整簇生成器模板化**（输入器件表/线段表/符号表/端口表/属性表 + 簇清理清单，输出 `errors[]` 与回读校验；E30 按此模板执行）；状态：**未开始 · 不自动执行**。

---

## O. 本地模式迁移新暴露（2026-12-19，L-068）

### B-14 · HALF_OFFLINE 本地项目级 DRC 多出 1 条 `ATTRMATCHCODE` warn（C6/C7）→ E34

**现象**（只登记，不修复）：
1. 本地导入后四页 `sch_Drc.check(true,false,true)` 都返回 `total=1`、`byType={warn:1}`，详细条目 `rule=ATTRMATCHCODE`，`primitives=[C6(36b1359f3c7c1c69, sheet 1ea7c759aced6d86), C7(e4964c59dd2c8054, sheet 0603b73e03590200)]`。
2. 官方 API 说明：`ATTRMATCHCODE` 属器件标准化检查（元件属性与供应商编号不匹配，warn 默认启用）。本机 P1 C6、P2 C7 的 live attrs 均见 `Device=dd558db4d8a31a26`、`Symbol=13adbb27485e7aba`、`Footprint=85f6c1cf6c9c1c46`、`Name=CL21A106KAYNNNE_C2922480`、`Supplier Part=C2922480`、`Manufacturer Part=CL21A106KAYNNNE`、`Value=10uF`，仅 `Unique ID` 分别为 `gge9`/`gge10`。导入前 `design/uno-comp-props.json` 已记录两者同 Name/同 Manufacturer Part，说明不是导入改写出来的差异；具体是哪项属性/编号不匹配、是否本地验收口径不同，未确认。
3. 旧云端按页快照 `after-usbgnd-merge.json`/`after-u3-opt2.json` 均 DRC 0；导入本地后 `netMap` 逐键、导线 ID/几何、label ID+parent、comp ID 全部与云端一致，唯独 DRC 多此 warn。

**具体出处**：`design/local-migration/drc-detail.json`、`c6c7-attrs.json`、`baseline-P{1..4}.json`、`summary.json`、`README.md`；`docs/cli-playbook.md` P79；`docs/log.md` L-068。

**L-071 进展（根因已定位，原件未改）**：C6/C7 的 `Name` 属性为字面量 `CL21A106KAYNNNE_C2922480`，同类电容 C1/C5 为 `={Value}`。在 `%TEMP%\uno-e34-probe` 副本中：单改 `Supplier Part` C2922480→C15850 仍报 `ATTRMATCHCODE`；把 C6/C7 的 `Name` 改为 `={Value}` 后 `sch_Drc.check(true,false,true)` 返回 `[]`；再把 `Supplier Part` 改回 C2922480 仍为 `[]`；`save()` true 后关闭/重开副本、激活 P1 仍 `[]`。结论：触发点是 `Name` 属性而非供应商编号。证据 `design/local-migration/e34-name-attr-probe.json`、`docs/log.md` L-071。**是否把原件 C6/C7 的 `Name` 改为 `={Value}` 仍由用户决定**，本轮未改原工程。

**引出待解决流程**：**E34 · 本地项目级 DRC `ATTRMATCHCODE`（C6/C7）定位与处置**——根因已定位（见 L-071）；**L-072 用户确认后已应用**：`scripts/fix/uno-e34-name-attr-fix.js` 把原件 C6/C7 的 `Name` 改为 `={Value}`，save true；四页 DRC 0，netMap/wires 与改前全等，P1/P2/P4 gate PASS（P3 仅存量 B4）。状态：**已完成（L-072）**。

---

## P. 本地模式 E30/E31/E32 收口（2026-12-19，L-069）

### B-15 · P1 `.esch2` 的 format validate 110 条 SCHEMA_REQUIRED（E31 前已存在）→ E35

**现象**（只登记，不修）：
1. `lceda-pro format validate` 对 P2 修改后的 `电源与复位指示.esch2` 返回 `ok:true`（warning COMPANION_MISSING CANVAS 1、info REF_UNVERIFIABLE 1）。
2. 同命令对 P1 当前 `USB输入与串口.esch2` 返回 `ok:false`: **110 条 SCHEMA_REQUIRED**（**10 个 `NO_CONNECT` ATTR** 各缺 keyVisible/valueVisible/rotation/color/fillColor/fontFamily/fontSize/underline/italic/fontWeight/align 共 11 字段；L-071 更正此前“11 个 ATTR”笔误）+ 1 warning CANVAS + 1 info REF_UNVERIFIABLE。
3. 对照 E31 前临时备份的同一文件：同样 110 条、首条 fileLine=3962、字节 752345→759425；错误数量/位置模式不变，**非 E31 写入新增**。EDA live API 可读、save true、渲染正常。
**出处**：`design/snapshots/local-{pre,after}-e31-p1.json`、`docs/log.md` L-069、E31 前备份对照（仅过程验证，收尾清理）。

**L-071 进展（根因已定位，原件未改）**：严格模式四页复测：P1 110 条 = 10 个 `NO_CONNECT` ATTR×11 字段；P3 33 条 = 3 个 `NO_CONNECT` ATTR×11 字段；P4 2 条 = 2 个 TEXT 各缺 `strikeout`；P2 0 条。四页加 `--lenient true` 均 `ok:true`（缺字段降为 warning）。证据 `design/local-migration/e35-format-validate.json`、`docs/log.md` L-071。**处置待用户决定**（归一化源文件或采用 `--lenient` 口径），本轮未改源文件。

**引出待解决流程**：**E35 · P1 `.esch2` format validate 110 条 SCHEMA_REQUIRED 根因**。**L-072 用户确认采用 `--lenient` 验收口径，不归一化源文件**；E34 修改后 strict 计数不变（P1 110/P3 33/P4 2）、四页 lenient 仍 `ok:true`。状态：**已完成（L-072）**。

---

## Q. 双主机切换后 B 机导入复核（2026-12-20，L-071）

### B-16 · P3 标签列对齐存量 B4 `COLUMN_IRREGULAR` → E36

**现象**（只登记，不修复）：B 机重新导入后四页只读复核，P1/P2/P4 `round-accept` PASS；P3 唯一 FAIL 是 blind B4：x≈930 列 `D13,+5V,AREF,GND,A0,A1,A2,A3,A4,A5,RESET,D0,D1,D2` 的 y gaps `[10,20,10,20,…]`。该问题在导入前 `design/local-migration/baseline-P3.json` 同样存在（同一列、同一 gaps），**不是本次导入回归**；`netMap`/wires 与基线全等，DRC 仍 1 warn `ATTRMATCHCODE`。

**出处**：`design/local-migration/recheck-20261220-P3.json`、`recheck-20261220-summary.json`、`docs/log.md` L-071。
**引出待解决流程**：**E36 · P3 标签列对齐（存量 B4）**——**L-075 已收口**：仅移动 4 个标签（D13/+5V→x=910，AREF/GND→x=920，其余 10 个保留 x=930 等距列），y 不变、仍在各自导线上；`after-e36-P3` DRC 0，blind B1~B5 全 0，`round-accept --max-drc 0` PASS，`netMap`/wires 与 `after-e34-P3` 全等，`renderRegion` 目检通过；未移动器件/导线。状态：**已完成（L-075）**。

---

## S. 通用簇级流水线（2026-12-20，L-075）

### B-18 · 通用流水线真实 EDA 写入与密集布线限制 → E38 后续

**现象**（只登记，不修复）：T1~T5 的通用流水线已完成离线开发与 mock EDA 测试，但 `cluster_generator.py` 生成的 apply JS 尚未在真实 `lceda-pro` 会话执行；`selection_to_wiring.py` 在密集/大簇上允许 Tier-2 无节点异网正交交叉（UNO-like 8 簇 54 crossings 记 warning，`ldo-led` 3 crossings），只保证不短路/不重叠/连通，不保证零交叉；catalog 的 package/footprint 缺证据时为 null；真实 EDA 的 `AnalogGround`/`ProtectGround` 仍未实测（E26）。
**出处**：`scripts/design/README.md`、`docs/generic-schematic-format.md` §5.4/§7.4、`examples/pipeline/*/pipeline-summary.json`、`tests/test_cluster_generator.py`（mock EDA）、L-075。
**引出后续**：E38 的真实副本 apply 验收与 E37 USB 拓展坞试点前，必须先按 `snapshot → apply → 回读 → DRC → gate` 在副本验证；不要直接把生成 JS 当已落盘结果。

---

## R. 簇→页整理方法缺口（2026-12-20，L-073）

### B-17 · 原件功能簇→多图页整理缺少通用设计要求 → E37

**现象**（只登记，不修复）：UNO R3 已通过 E22 完成多图页布局，但该经验主要是项目内的生成器/日志；对于 USB 拓展坞原件（52 器件 / 57 导线 / 20 网络 / 86 连接，单页）若要按功能簇分图页，尚缺统一的分页规则、`page-plan` 数据格式、跨页网络处理规范、标题栏/位号约束和验收清单。若直接开始拆页，容易变成一次性手工操作，且可能误改原件或引入跨页网络/位号重排问题。

**出处**：`docs/cluster-to-pages-design.md`（REQ-C2P-001）；`docs/execution-plan.md` E22/E37；`docs/cli-playbook.md` P59/P60/P61；`docs/log.md` L-073。
**引出待解决流程**：**E37 · 簇→页整理方法论与 USB 拓展坞副本试点**——先只读评估/页面规划，用户确认后再在副本执行。状态：**未开始 · 不自动执行**。

### 本轮已收口

- **B-11 / E30（P2 c4/c5）已收口**：`design/uno-c4c5-accept.json` PASS，B3=0；final snapshot `local-after-e30-p2.json`（15 wire/55 API seg/21 comp/24 label/38 net/137 conn/DRC1 warn）；图见 `design/shots/uno-e30-*`。
- **B-12 / E31（C1/C6 竖放）已收口**：`design/uno-c1c6-accept.json` PASS，blind B4=0；final snapshot `local-after-e31-p1.json`（25 wire/47 API seg/20 comp/32 label/38 net/137 conn/DRC1 warn）；图见 `design/shots/uno-e31-*`。
- **B-13 / E32（共享断言/模板）已完成**：`scripts/lib/preflight.js` + `preflight.test.cjs` PASS + composer + template。
- **B-14 / E34** L-072 已修：C6/C7 `Name`→`={Value}`，四页 DRC 0，netMap/wires 全等；证据 `e34-apply-result.json`、`after-e34-P*`。B-15/E35 采用 `--lenient` 口径。B-16/E36 L-075 已收口。

---

## T. ESP32-C3 最小系统板原理图收尾后的未验项（2026-12-20，L-076）

### B-19 · ESP32-C3 原理图已验收，但 PCB/热/EMC/制造未做 → E40

**现象/边界**（只登记，不自动修）：独立新工程 `ESP32-C3 最小系统板 · 原理图`（UUID `d800722d…`）的 4 页原理图已完成；26 个真实 LCSC 器件、25 网络/101 连接、四页 DRC 0、P1–P3 `round-accept` PASS、重开持久化与 GUI 图框/明细表策略通过。证据 `design/esp32c3-minimal/final-verification.json`、`docs/log.md` L-076。但仅验证了原理图数据与 EDA 行为：

1. 未做 PCB 布局布线、射频/天线净空、参考平面、EMC/ESD/浪涌、USB 眼图或样机上电/下载/RF/热实测；WROOM-02 天线 net keepout 仅作为后续 PCB 要求记录。
2. AMS1117-3.3 在 5V→3.3V/0.5A（模组手册写外部供电应可 0.5A）时约 0.85W 热耗散需热降额/铜皮或重新选型评估；目前只根据 1A 标称选型，不是热签核。
3. USB-C VBUS 输入未加 PTC/防倒灌，CC/DP/DM 未加 ESD/TVS；22Ω 为常用串阻取值，不是 USB 眼图通过依据。
4. 未做嘉立创 BOM/制造文件/Gerber/坐标/3D 导出与封装签核；`bom.csv` 仅真实料号映射的工程 BOM；`B-18/E38` 的通用流水线其他限制仍未逐项关闭。
5. C7=1µF（C15849）按 WROOM-02 数据手册 §9 的 EN RC 推荐更换并回读 EN/GND 正确；该 RC 实际上电时序未在样机实测。

**出处**：`design/esp32c3-minimal/README.md §5`、`design/esp32c3-minimal/final-verification.json`（`unverified`）、`docs/build-journal-esp32c3-minimal.md` 审查五问、L-076。
**引出待解决流程**：**E40 · ESP32-C3 最小系统板后续硬件/制造签核**。状态：**未开始 · 不自动执行**，等用户选定后再做 PCB/热/ESD/制造等。

---

## U. ESP32-C3 原理图用户反馈审查（2026-12-20，L-077）

### B-20 · 四类原理图可读性/器件语义缺陷 + 规范/脚本缺口 → E41

**现象（只登记，未修复）**：当前工程（与 L-076 终态一致）存在用户指出的四类问题，且上轮 DRC/netMap/gate 全部通过仍未拦住：

1. **netflag 默认方向压线**：30 个 netflag 中 12 个的符号本体与锚点处竖直来线同侧（GND 6、+3V3 4、+5V 2）；`preflight.assertSymbols` 不查来线/本体半平面，wire-audit/coincide 也不查。例 GND@(70,120) rot180、GND@(370,680) rot0、+5V@(240,150) rot0、+3V3@(230,500) rot0。
2. **内部短接按键被外部并线**：SW1/SW2 的 1–2、3–4 分别内部短接；当前 SW1/SW2 四脚全部进网，共 4 个冗余引脚连接（101 vs canonical 97），显式 NC 仅 J1.A8/B8。cluster-spec/cluster_generator 无 NC 字段，P86-1 将“离脚节点桥接”写成推荐规避，共享 preflight 无“同器件两脚直连段丢弃”检查（只在 ESP32 专用 gen 有）。
3. **可直连 flag 被加折线**：10 个单引脚+单 flag 组无谓折线：J1.B1A12/A1B12/A4B9/B4A9、U1.9/U1.19、R7.1/R10.1 的 +3V3、J2.1 +5V/J2.2 +3V3；另有 4 组由冗余并线造成的双脚组（SW1/SW2 GND、J1 上下壳 GND）。规范未定义“直连优先/折线例外”；AGENTS 15/17 只写短线+符号，P81 标签成列被误用为 flag 绕行理由。
4. **7/7 电容上下颠倒**：C1–C7 全 rot90，pin1（+5V/+3V3/EN）在 y-up 画布上低于 pin2（GND），GND 在上；库 cap pin1=(-20,0)，正确应为 rot270。根因：ESP32 gen 硬编码 90、通用 `selection_to_wiring.resolve_rotation` 默认 90 且注释写“pin1 up”与 R90 公式相反、`preflight.assertOrientations` 只查 90/270 不查网络极性。

**系统缺口**：expected-netmap 来自同一设计输入，自证循环把冗余 4 脚固化为“正确 101”；缺可读性/极性的机判和 NC/internalConnectedPins 元数据；P86-1 需要撤回/更正；文档 AGENTS 18/P81 与 generic 默认 rot90 冲突。

**出处**：`design/esp32c3-minimal/review/{REVIEW.md,findings.json,current-P*.json,current-flags.json}`、`docs/log.md` L-077、P86（待更正）。
**引出待解决流程**：**E41 · 四类问题整改 + 规范/脚本补强**（建议包 A 当前工程按簇重画到 97 连接/6 NC + B 修订 AGENTS 15/17/18/19 / generic / P86 + C 补 schema/preflight/generator/审计/测试并重建证据）。状态：**未开始 · 不自动执行**，等用户选定后再做。

### B-20 收口（2026-12-20，L-078；用户批准 E41 A/B/C 并多子代理并行）

用户回复“可以，然后多个子代理一起来提高效率”。E41 已执行并由 lead 集成验收：当前工程备份后同路径干净重建，四页真实落盘，**25 网 / 97 canonical 连接 / 6 NC / DRC 0**；`round-accept --max-drc 0 --allow-net-diff 4` 三页 PASS（diff 仅预期移除 SW 冗余 4 脚）；独立 live 审计 flagOverlap 12→0、单脚 flag 折线 0、电容极性违例 7→0、内部短接冗余 4→0；重开四页 doc/netMap/wires 全等，GUI 最终 4 页；Node preflight PASS、Python 全量 296 tests OK。规范 AGENTS/generic/P86/P87 与 preflight/schema/generator/selection_to_wiring/README 均已更新。产出见 `design/esp32c3-minimal/final-verification.json`、`evidence/e41-final/*`、README、构建日志 §6、L-078、P87。**状态：E41 已完成；B-20 收口。** 仍未做的事项保留在 B-19/E40（PCB/热/EMC/ESD/制造）。通用流水线 committed `examples/pipeline/ldo-led` 旧 rot90 派生文件未重生成（动态测试通过），作为遗留边界记 README §5。

---

## V. ESP32-C3 原理图可读性七项反馈（2026-12-20，L-079）

### B-21 · 七项可读性/布局问题与规范脚本缺口 → E42（**已整改**：L-081/E42 完成，见文末关闭记录）

**现象（只登记，未修工程）**：用户针对 C3 当前工程提出七项问题，只读复核与共享工具机判全部复现（旧规格 15 条新错误）：

1. **C1/C2/C5 字号非默认**：库符号 C2922480 自带 `fontSize:6.75`，由 `sch_SourcePrimitiveComponent.add` 继承；旧 preflight/模板不检查字号。→ ⑳`ATTR_FONT_NOT_DEFAULT`；模板 CREATE 自动归一+回读。
2. **并排电容 GND 符号偏侧且多折线**：c12 Ground@(190,550) vs C1/C3 GND 脚中点 (240,550)；g_out_gnd 四段折线，flag@(740,530) vs C2/C4 中点 (620,560)；c21 C5/C6 同排中点 (320,100) 而 flag@(260,100)。→ ⑰ `CAP_GND_FLAG_NOT_CENTERED` / `CAP_GND_NODE_DOGLEG`。
3. **U1 去耦电容 C5/C6 在芯片下方而非左侧**：U1 pin1 3V3 在左（world 280,285），C5/C6 在 y120 下方。→ ⑱ `DECOUPLING_CAP_WRONG_SIDE`。
4. **LED_USER 标签压 LED2**：P3 c33 label@(290,560) 文字框约至 x326.8，压 pin LED2.1@(320,560) 及 pin hull。→ ⑯ `LABEL_TEXT_OVERLAPS_PIN` / `_COMPONENT`。
5. **SW1/SW2 代表脚选错侧**：旧网表硬编码 pin1/pin3 入网、pin2/pin4 NC，但布线在右且按余网质心 pin2/pin4 更近；用户要求 pin1 标非网络标识（NC）、走线从 pin2 引入（GND 组同理 pin4 入网/pin3 NC）。→ ⑲ `INTERNAL_SHORT_REPRESENTATIVE_NOT_NEAREST`。
6. **SW1/SW2 相似网络布线不一致**：旧 g_en/g_io9_boot 出线方向/分支/GND 走向不统一。→ ㉑ `SWITCH_NET_APPROACH_AGAINST_NET` / `_SIDE_INCONSISTENT`。
7. **EN 标签应在右侧同 IO9**：旧 EN label@(310,510) 在节点左，IO9 label@(360,640) 在节点右。→ ㉑ `SWITCH_NET_LABEL_SIDE_INCONSISTENT`。

**已沉淀（本轮，不属 E42）**：共享 preflight ⑯~㉑、`cluster_generator.py` 的 Python 静态镜像 ⑯~⑲/㉑ 已接入（`selection_to_wiring.py` 增标签净空筛选+同排电容前置，重生成 ldo-led/simple/unroutable 示例）、`cluster-apply.src.js` 字号归一/回读与断言接入、generator 模板注释、示例重生成；AGENTS 19/22、generic v1.4、P88、L-079、执行表 §24。Node preflight PASS、Python **297 OK**；真实工程与离线 C3 规格均未改。
**出处**：`design/esp32c3-minimal/review/l079-readability-findings.json`（机判 15 条明细）、`docs/log.md` L-079、`docs/cli-playbook.md` P88。
**引出待解决流程**：**E42 · ESP32-C3 七项可读性整改（离线 gen/clusters/expected-netmap + 真实工程重建与四页验收）**。状态：**未开始 · 不自动执行**（L-079 登记时）→ **已完成（L-081/E42）**：用户批准后已就地整改真实工程并同步离线规格/审计基线，见文末关闭记录。


### B-21 关闭记录（2026-12-20 L-081 / E42 已完成）

用户批准后 E42 已执行完成（真实工程就地整改 + 离线规格/示例/审计同步）：四页 DRC 0、netMap 与 expected 逐键一致、round-accept P1–P3 PASS、wire-audit/graph/coincide 0、E41 语义审计 ok（NC 改为 SW1.1/SW1.3/SW2.1/SW2.3）、L-079 活页审计 20→**0**、渲染 `shots/e42-P{1..4}.png` 目检通过。整改前备份 `design/backups/esp32c3-pre-e42/`；终态与证据见 `design/esp32c3-minimal/README.md`、`design/esp32c3-minimal/evidence/e42-final/`、`docs/log.md` L-081、`docs/cli-playbook.md` P89。**剩余边界**：未做关闭重开独立复核（GUI 用户窗口保持打开）；PCB/热/EMC/制造不在本轮。
