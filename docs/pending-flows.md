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
