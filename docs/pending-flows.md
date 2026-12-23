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

---

## VI. PCB 前置流程缺口（2026-12-20，L-083 用户反馈）

### B-22 · 把需求/原理图阶段的问题后置到 PCB 阶段：前置流程与约束移交缺失 → E44

**现象**：L-082 的 PCB 规划把“板框/安装孔、2层或4层、天线伸出/挖空/改外置模组、3V3 负载与环温/LDO 热、ESD/PTC/防倒灌”等作为 PCB 阶段的 D1–D7 问题再问用户。用户指出：

- 板框、安装孔、连接器/按键/LED/排针布局关系到**设计开始的要求与目标功能方向**，不只是 PCB 局部；本板目标是 **Blue Pill 式最小系统板**。
- **主方案已定为四层板，同时可派生二层板**（不是继续在 2/4 层之间二选一）。
- **天线方案（模组自带 PCB 天线 / 伸出或挖空 / 改外置天线模组）是原理图选型阶段的事**：本板已选 `ESP32-C3-WROOM-02-N4`（板载 PCB 天线）；若要改外置天线需在原理图阶段改选 `02U`，不能在 PCB 阶段偷偷换。原理图应记录此约束。
- **3V3 平均/峰值电流、5V 输入范围、最高环境温度、LDO 热评估**是画原理图前应明确的输入；保护器件（ESD/TVS、PTC、防倒灌）也应在原理图前决定，**当前原理图没有就不在 PCB 阶段另加/再考虑**。
- 这说明缺失的不是 PCB 内几条布线规则，而是 **需求/系统方案/原理图→PCB 的输入与约束移交链**：上游未定/未记录，下游问错问题或只能反推。

**出处**：用户 2026-12-20 对话（本条）；`docs/pcb-design-plan.md` v0.1 §3 D1–D7（旧问题清单，待 v0.2 修正）；`design/pcb-research/web-interface-primary.md`（天线/电源/热的一手依据）。

**已确认的更正/决策**：

1. 当前原理图保留既有设计：**不新增 ESD/TVS、PTC、防倒灌**；相关保护仅作为历史/后续改版输入，不列入本轮 PCB 执行待办。
2. 当前板主叠层为 **4 层**；2 层作为同源派生验证/备选（需要单独规则、铺地和验收，不能假定与 4 层等价）。
3. 目标形态为 **Blue Pill 式最小系统板**（小尺寸、可插面包板/双排针、USB 短边、复位/BOOT 可操作、LED/电源/引脚标识清楚）；具体板框/孔位由开源参考 + 本板模组/天线净空复核后冻结，不直接照抄 STM32 电路。
4. 天线选型已由原理图锁定为 `WROOM-02-N4` 板载 PCB 天线；PCB 只实现其官方 keepout/摆放（优先伸出；否则按官方图两侧/前方净空+切板），不得用“改外置天线模组”作为 PCB 阶段的替代方案。

**引出待解决流程**：**E44 · PCB 前置流程与约束移交设计（需求→系统方案→原理图→PCB→验收；Blue Pill 形态、四层主版+两层派生）**。状态：**已完成（L-083，仅流程/文档设计，不写 PCB，不自动执行布局/打样）**。已交付：`docs/pcb-design-process.md` v1.0、`docs/pcb-design-brief-template.md`、`design/esp32c3-minimal/pcb-design-brief.md` v0.1、Blue Pill 参考与使用/丝印审校笔记；`docs/pcb-design-plan.md` 升 v0.2。登记见 `docs/execution-plan.md` §27。


---

## VII. G4a 后发现（2026-12-20，L-084）

### B-23 · 四层 PCB 默认叠层总厚≈1.694 mm、核心/PP 组合非项目 1.6 mm 候选 / 物理叠层配置 API 为 stub → E45

**现象（含 L-084 更正）**：`pcb_Layer.setTheNumberOfCopperLayers(4)` 返回 true，`getAllLayers()` 已见 Top/Bottom/Inner1(15)/Inner2(16) 四个启用信号层。刚改层后立即读 `getStackup()` 仍是旧 2 层模板（Top/Dielectric1/Bottom，总 62.993 mil）——**这是 stale 读回，不是四层不存在**；保存→关闭 PCB 标签→重新打开后，`getStackup()` 返回四层默认数据：Top/Inner1/Inner2/Bottom 各约 1.378–1.379 mil（≈0.035 mm）；Dielectric1 FR4 59.449 mil（≈1.510 mm）；Dielectric2/3 PP 各 0.4653 mil（≈0.0118 mm）；**总厚 66.680465 mil≈1.694 mm**。`getAllPhysicalStackingConfigurations()` 仍为 []，`getCurrentPhysicalStackingConfiguration*` 返回 undefined，`overwriteCurrentPhysicalStackingConfiguration`/`savePhysicalStackingConfiguration` 运行时为 stub（false/[]）。见 `design/pcb-g4a/15-reopen-stackup-probe.json`。
**影响**：四层图元/四层默认叠层已可回读，但默认总厚≈1.694 mm、1.510 mm core + 0.0118 mm PP 组合**不符合本项目候选 1.6 mm/标准板厂叠层**；不能把“4 层启用/默认叠层可读”写成“板厂叠层/阻抗已签核”。在 G4b 布线/阻抗/制板前，必须在 EDA GUI 或板厂 4 层叠层配置中选定并回读（板厚/铜厚/介质/阻抗），未获参数前不编造介质厚度。
**出处**：`design/pcb-g4a/07-stackup-probe.json`、`08-physical-stackup-probe.json`、`09-physical-stackup-runtime.json`、`10-stackup-api-shape.json`、`15-reopen-stackup-probe.json`；L-084。
**处理**：登记 **E45 · 四层物理叠层/阻抗叠层配置与回读（G4b 前置；未开始 · 不自动执行）**；优先在 EDA GUI/板厂当前 4 层工艺叠层核对。G4a 已完成候选（仅摆放），不等同 E45 完成。

---

## VIII. PCB 摆放规范与 preflight 缺口（2026-12-20，L-085）

### B-24 · PCB 侧无 preflight 断言；现有 G4a 布局不满足 5 条摆放规范 → E46

**现象**：
1. **PCB 没有与原理图对等的断言程序**。`scripts/lib/preflight.js`（22 组断言）只服务原理图；PCB 侧只有 `esp32c3-pcb-g4a-apply.js` 的计数/回读自检与一次性 python 几何审计，**都不会在写盘前判“布局不合理”**。原生 `pcb_Drc.check` 在未布线时只报 105 个“未连接”，对邻近度/丝印/簇紧密度完全无感。
2. **用户新增 5 条摆放规范**（`docs/pcb-placement-rules.md` v0.1）：
   - P-01 排针靠板边，板边与排针之间留丝印带；
   - P-02 同性质/同作用方向元件就近成簇，电源部分集中；
   - P-03 用户可接触元件（按键/OLED/指示灯）放易达、易见处；
   - P-04 有距离要求的元件必须邻近（如滤波电容↔目标元件）；
   - P-05 器件丝印不得与其它元件焊盘位置重合（用户 2026-12-20 补充）。
3. **用已落盘 G4a 几何实测，当前布局不满足**（`design/pcb-g4a/16-proximity-audit.json`）：
   - **P-04 违规 7 处（ERROR 级）**：C2 10µF→U2.2(VOUT) **6.51mm**、C4 100nF→U2.2 **7.33mm**（阈值 5/2mm）；C7 1µF→U1.2(EN) **28.65mm**、R7 10k→U1.2 **28.52mm**；R9→U1.16(IO2) **25.82mm**、R10→U1.8(IO9) **18.62mm**、R8→U1.7(IO8) **18.40mm**。通过项：C6→U1.1 1.08、C3→U2.3 0.48、C1→U2.3 2.29、C5→U1.1 4.29、R3/R4→U1.14/13 1.09/0.90、R1/R2→J1 CC 4.79/4.32、R5/R6→LED 0.40/0.39。
   - **P-05 未通过**：G4a 未整理丝印，导入的位号/值大量压在本器件与邻件焊盘上并互相重叠（`design/pcb-g4a/14-g4a-eda-crop.png` 可见）。
   - **P-01 WARN**：J2/J3 焊盘外缘距板边 **4.23/4.33mm**，超出建议 `d_max=3.5mm`；若留 1.5mm 丝印带 + 0.3mm 铜边，中心线应外移到 x≈3.2/22.2。
   - **P-02 WARN**：复位/BOOT 簇半径 **9.19mm**（>8mm）；复位簇↔指示 LED 簇质心仅 **2.21mm**（交错）；电源簇↔排针 **4.73mm**（挤压通道）。
   - **P-03 WARN**：LED1/LED2 距最近板边 **10.2mm**（偏内，易被排针/杜邦线遮挡）；SW2 **8.80mm** 略超 `edge_max≈8.5mm`；SW1 8.00mm 在边界且左侧即 J2 走廊。

**根因**：G4a 是按“功能分组从左到右排”的手工坐标摆的，**没有以“到目标脚距离/簇紧凑度/可达性”为求解目标**；且 PCB 缺少 spec→断言→apply 的中间层，坐标只存在于一次性脚本里，无法复现、无法回归。

**出处**：`docs/pcb-placement-rules.md` v0.1（规则表/判据/阈值/实现方案）、`design/pcb-g4a/16-proximity-audit.json`（实测距离）、`design/pcb-g4a/05-placed-geometry.json`（回读几何）、`design/pcb-g4a/14-g4a-eda-crop.png`（丝印现状）、L-084/L-085。

**影响**：G4a 只能算“几何/网表基线已建立”，**不能算“布局合格”**；在进入 G4b 布线前，应先补 preflight 并按规范修正布局（或逐条 waiver），否则会把可读性/电气邻近缺陷带进布线，代价更高。

**引出待解决流程**：**E46 · PCB preflight 断言库 + 摆放规范规则化 + placement-spec 化 + 负例回归（含按新规范重排 G4a→v2）**。状态：**未开始 · 不自动执行**。实施顺序见 `docs/pcb-placement-rules.md` §5（S1 spec → S2 断言 → S3 规则表 → S4 apply 读 spec → S5 跑当前快照 → S6 修布局 → S7 负例入 gate）。

### B-24 补充记录（2026-12-20 L-086）：P-01 参数化 + 面包板约束 + 约束优先级 + 三项决定

**用户补充**：
1. 排针距板边最短可与板边重合（该侧**不放引脚丝印**时）；若要放丝印，距离**取决于丝印字体大小**；不放丝印时取决于“使用时离板边多远合适/边上有什么元件”。
2. 排针间距必须考虑**插面包板**。
3. 排针放置约束之间**有优先级**，需要处理。
4. “距离口径/waiver/丝印包围盒”三项授权 AI 决定。

**已更新**：`docs/pcb-placement-rules.md` 升至 v0.2：

- **P-01 参数化**：`silk_mode ∈ {names, none}`；`names` 时下界 = `字高×1.4 + 0.30mm`（本板字高 1.0 → 1.70mm）；`none` 时可贴边（丝印带=0）。**删除 v0.1 的固定 `d_max=3.5mm`**。
- **新增 P-01b 面包板跨插约束（L2）**：`|排距 − 15.24| ≤ 0.2mm`；本板 J2/J3 实测排距 **15.24mm，PASS**。
- **新增 §2.5 约束优先级**：L0 安全机械 > L1 电气（P-04）> L2 使用兼容（P-01b、P-03）> L3 制造可读（P-01、P-05）> L4 美观（P-02）；含 5 条裁决规则 + 本板 4 项具体裁决 + `decisions[]` 留证要求。
- **P-01 与 P-01b 的冲突裁决**：保 15.24 排距优先；J2/J3 当前 4.23/4.33mm 记为 **L3 waiver**，不再要求外移（v0.1 结论作废）。
- **三项决定（AI 代定）**：
  1. **距离口径**：接受双口径——布局期“焊盘外缘间距”、布线后“曼哈顿长度”，分别设阈值；布局期通过 ≠ 布线后通过。
  2. **waiver 权限**：按优先级分权——L0 绝不允许；**L1 只能上报用户**（AI 不得自豁免）；L2 需用户批准；L3 AI 可自行但须理由+渲染证据；L4 仅 WARN。
  3. **丝印包围盒**：接受 `0.6×fontSize×字数`（中文 1.0 倍）估算 + 渲染目检兜底，但必须标 `bbox_model: estimated`；有 EDA 真实 bbox 时优先。
- **规则 YAML 升 v2**：含 `priority_order`、`P-01b`、`waiver` 权限、`max_edge_mm: null`、`bbox_model`。
- **实施顺序改为 S1–S8**：新增 S4 优先级裁决器；S7 收敛条件改为“L0–L2 ERROR=0；L3 可 waiver；L1 需用户决策”。

**仍需用户确认**：① 是否声明“必须跨插标准面包板”（决定 P-01b 是否 L2 不可破坏）；② 按键是否允许被排针半包围；③ LED 可见性是否先按 2D 判；④ 长边两侧 `silk_mode` 是否都用 `names`（决定 J2/J3 最终边距）。

### B-24 参数冻结（2026-12-20 L-087）：四项用户确认 C-01~C-04

用户逐条确认后，`docs/pcb-placement-rules.md` 新增 **§7.2 用户已确认（C-01~C-04）** 与 **§7.3 参数冻结表**，并回填到规则 YAML：

| 编号 | 确认内容 | 冻结值/影响 |
|---|---|---|
| **C-01** | 前提就是会插面包板 → 必须跨插 | `P-01b.row_pitch_mm=15.24`、`tolerance=0.20`、`required=true`，**L2 不可破坏**；两排只能同向平移；J2/J3 实测 15.24 → PASS |
| **C-02** | 允许按键被排针半包围 | `P-03.reach_corridor_blocked_by={component_body}`，排针不算阻挡；SW1/SW2 现状不再算违规 |
| **C-03** | LED 可见性先按 2D 判 | `P-03.visibility=two_d_only`；3D 高度/外壳开窗留 G5 |
| **C-04** | 长边两侧 `silk_mode` 都用 `names` | `mode_per_side={left:names,right:names}`；字高 1.0 → 下界 1.70 mm；J2/J3 当前 4.23/4.33 mm 不违规（仅通道偏窄，L3 可调）；保留降字高（0.8→1.42 mm）或改单侧 `none` 的权利，改前须记录 |

**C-04 理由（留档）**：Blue Pill 的核心体验是“排针外侧逐脚标名”，插线不用翻文档；4.23 mm 只浪费约 2.5 mm 通道，而 `none` 省 3.9 mm 却牺牲最直观易用性。若 v2 通道不够，优先降字高，再考虑单侧 `none`。

**当前 G4a 判定更新**：P-01b **PASS**；P-03 不再因“半包围”判违规（LED 2D 可见性仍需在 v2 复核）；P-01 仍为 L3 可调（非违规）；**唯一 L1 阻塞仍是 P-04 的 7 处超限**。


### B-24 关闭记录（2026-12-20/21 L-088）：E46 已落地，G4a-v2 preflight 0 ERROR

**状态**：**E46 已完成至 G4a-v2 仅摆放验收**；G4b/G5 未开始。B-24 的“PCB 无 preflight、布局不合规”已关闭。

- **实现产物**：`rules/pcb-placement-rules.yaml`（canonical v3）+ `rules/pcb-placement-rules.json`；`schemas/pcb-placement-spec.schema.json`；`design/pcb-g4a/placement-spec-v1.json`/`-v2.json`；`scripts/lib/pcb-preflight.js`（L0 机械+P-01/P-01b/P-02/P-03(2D)/P-04/P-05+`resolveConflicts`+waiver 分权）；`scripts/lib/pcb_plan_snapshot.py`；`scripts/lib/pcb-preflight.test.cjs`；`tests/test_pcb_placement_rules.py`；`scripts/build/esp32c3-pcb-g4a-v2-apply.src.js` + 生成器 `gen_esp32c3_pcb_g4a_v2_apply.py` → `esp32c3-pcb-g4a-v2-apply.js`（内联 spec/计划快照/rules/preflight，**先断言后写盘**）。
- **G4a-v1 基线**：`design/pcb-g4a/preflight-v1.json`：`ok:false, errors:16`（P-04 7 L1 + P-05 9 L3：8 压焊盘 +1 出板）；P-02 14 WARN；P-03 3 WARN（SW2/LED1/LED2）；P-01b PASS 15.24mm；P-01 PASS 4.23/4.33mm≥1.70；decisions 3。
- **G4a-v2 重排**：写前整工程备份 `design/backups/esp32c3-pre-pcb-g4a-v2/`（9 文件，SHA-256 manifest）；唯一 apply `scripts/build/esp32c3-pcb-g4a-v2-apply.js` 返回 `ok:true,stage:done,wrote:true,saved:true,preflight.ok:true,errors:0,mismatches:0,visibleAttrCount:0,stringCount:0,componentCount:26,outline:1,mech:2,holes:4`；源文件 513,780B（2026-12-21 00:06:25）。
- **实际回读验收**：`design/pcb-g4a/preflight-v2-actual.json` → `ok:true, errors:0, warnings:15`，全部 P-02 L4（2 簇半径 +13 簇间距；不阻断），`waived:0, decisions:3`。17 个 P-04 全过（C6 0.351/2、C5 1.11/5、C3 0.723/2、C1 3.886/5、C4 0.533/2、C2 0.276/5、C7 3.172/5、R7 4.579/5、R10 0.638/5、R8 0.471/5、R9 0.293/5、R3 1.089/3、R4 0.895/3、R1 4.794/5、R2 4.317/5、R5 0.293/3、R6 0.293/3 mm）。P-01b=15.24mm；P-03 4 交互件均 ≤8.467mm、无走廊阻挡；P-05 `P05_NO_VISIBLE_TEXT`（26 个可见 Designator 已隐藏；当前 0 独立丝印串；真实使用丝印是 G4b）。
- **实际几何/电气**：`22-v2-geometry-audit.json`：26 件/111 焊盘；焊盘重叠0、<0.15mm对0；不同器件最小焊盘间距 **0.182mm**（C4.1 +3V3 vs U2.3 +5V）；焊盘到板边最小 **0.343mm**（R7.1）；孔净距 H1/H2 2.596、H3 1.759、H4 1.761mm。`20-pcb-netmap-v2.json` 25网/97连接/26件 vs expected **逐键 diff=0**。`21-drc-after-v2.json` 原生严格 DRC 仅 **105 个 Connection Error**（111焊盘−6 NC），无其他 errorType；未布线，**不是 DRC 0**。
- **测试**：`node scripts/lib/pcb-preflight.test.cjs` PASS；`python -m unittest tests.test_pcb_placement_rules -v` 10/10 PASS。截图 `design/pcb-g4a/23-g4a-v2-gui.png`、`24-g4a-v2-eda-crop.png`。
- **仍未做/未自动做**：G4b 布线/铺铜/真实丝印（含板名、逐脚名、按键/LED、BOOT 表、USB/排针+5V 禁同时供电警告）；E45/B-23 物理叠层（默认≈1.694mm，非1.6mm/非板厂签核）；2 层派生；G5/G6。**待用户审阅 G4a-v2 后再定 G4b。**


### B-25 · G4b PCB 当前未完成项（2026-12-22 L-111 同步；未关闭）

- **实际状态**：原理图31器件/25网/107连接、sch_Drc 0；PCB 31器件/121焊盘；76直线+48圆弧+7过孔；D2–D6 在 Bottom；DRC仅95未连接，无Clearance/Safe Spacing/Physical/Differential Pair Error；preflight ok/0err/25warn；几何最小同层间距0.216mm；测试16/16 PASS。证据：`design/pcb-g4a/79-g4b-routing-final-summary.json`、`94-g4b-drc-after-cc-esd.json`、`95-sch-acceptance-after-esd.json`、`62-preflight-v5-actual.json`、`64-v5-geometry-audit.json`。
- **待办1 · 保护未补齐**：PTC 自恢复保险丝、VBUS 防倒灌/防外供阻断、USB 对地小电容预留尚未加；按 `protection_batch_policy` 必须一次性全部加入原理图后再单次 PCB 导入。
- **待办2 · 原理图验收生命周期未闭环**：D2–D6 在已冻结原理图上分两轮加入，未重跑完整原理图验收流程；需按 `schematic_change_lifecycle` 补做并重新冻结。
- **待办3 · 单面偏差**：用户确认当前只在 Top 单面放置元件；D2–D6 当前在 Bottom 属未纠正偏差；须移到 Top 单面并重新布线，新增保护也只能放 Top。
- **待办4 · 排针中间重排**：用户要求的排针中间连接位置/方向重排尚未执行（U2/C1–C4 等）。
- **待办5 · Tier2–4 布线**：+5V/+3V3/EN、IO0–IO10、RXD/TXD、LED_PWR/LED_USER、GND 未完成；GND 仍需铺铜+就近地孔。
- **待办6 · E45物理叠层**：四层均 SIGNAL，L2地/L3电源、板厚/PP/铜厚/板厂规则/阻抗 OPEN。
- **待办7 · 最终验收**：DRC 95未连接，非DRC0；需最终DRC0、preflight/几何/测试全部通过并补真实丝印/使用警告/G5/G6。
- **规范关联**：R-06 原理图生命周期、R-07 保护批量、R-08 单/双面默认；`rules/pcb-routing-rules.yaml`、`docs/pcb-placement-rules.md` §13。

### B-28 · L-116 布局/布线规范缺口（2026-12-22；实现缺口登记）

- **B-28a 封装丝印与钻孔审计未接入摆放门禁**：用户指出的 F1↔J2 钻孔/丝印、D7↔U2 丝印，现有 `pcb-preflight` 与 P-05b trial 都未阻断；旧 trial 只比 pad/silk。已补规则 P-05b addendum 与 `scripts/audit/pcb-silk-drill-audit.py`，仍需把 P-05b/钻孔审计纳入正式摆放门禁。证据：`layout-before-silk-audit.json`（7 对丝印互压、3 对 silk→pad overlap）、`layout-before-silk-drill.json`（F1 e9↔J2.5 0.149<0.15 ERROR）；`layout-final-*` 已清零。
- **B-28b 直角拐角禁令无机判**：`corners.prohibit_90_degree_corner_without_arc_or_45_chamfer` 已存在，但无脚本读取 `copper-geometry.json` 检测直线-直线硬直角；本次 AI 也违反。记入 `pcb-routing-rules.yaml corners.enforcement_L116`，待新增 corner audit（全层所有网络、弧与直线相切/45°倒角）。当前走线已清空，不冒称通过。
- **B-28c 层分配计划缺失**：`layer_assignment_plan_L116` 已写入路由规则（逐网主层/换层/参考平面、禁止单网占整层、布线后层利用率报告）；尚无 schema/生成器/验收脚本。当前四层均未布线。
- **B-28d 阶段边界**：`layout_scope_policy_L116` 已写入；布局态可删不可增；高优先走线预布仅限用户点名。后续若进入布线须用户重新授权。


### B-26 · UNO R3 最小系统板完善后的样机/仿真/后续项（2026-12-22 L-114；未关闭）→ E47

- **已完成范围与证据**：`design/uno-improve/README.md`、`evidence/live-final-P1..P4-{snap,wire-audit,graph,coincide,drc}.json`、`evidence/netmap-diff.json`、`netmap-assertions.txt`、`format-validate-summary.json`；四页 DRC 0、40 网/177 连接、49 实际器件；P1–P3 showTitleBlock=false、P4=true。
- **未验证/待样机或仿真（不得宣称已通过）**：
  1. LM66100（U5）CE=VOUT 方案的实际反向倒灌阻断/切换阈值与瞬态响应；两颗双理想二极管交叉 ORing 的等压关断风险仅按 TI 手册分析规避，未实测。
  2. F1 SMD0805P050TF 实际保持/动作电流、动作时间与温度降额；C438897 数据手册冷态值不等于整机实测。
  3. D2 USBLC6-2SC6 ESD/浪涌残压、USB 信号完整性/眼图（本板 USB 全速，未做 90Ω 受控阻抗评估）。
  4. AMS1117-3.3 在 VIN 供电时 +5V≈4.6–4.9 V 下的带载余量与热（SOT-223）；VIN 仅 5 V 级（≤5.5 V，禁止 7–12 V/电池组），VIN 非受控输入；+5V 引脚为双向电源口，禁止与 USB/VIN 同时外灌。
  5. RESET 增加 C13 100 nF 后 DTR 自动复位脉宽/可靠性；D3 钳位实际残压。
  6. J7 I2C OLED 排母 5 V 供电与常见 4-pin 模块兼容性（纯 3.3 V 模块需另确认）；4.7 kΩ 上拉与模块自带上拉并联后的总线容限/波形。
  7. C12 10 µF 目前在 P2 顶部经独立 +5V/GND 符号接入（未直接并到 U3.3 引线）；PCB 布局时应靠近 U3 VIN/GND，并复核 AMS1117 稳定性/ESR。
- **原理图遗留/未做项**：
  - P1 `GND` 隐藏/可见标签 @740,390 与既有 CH_V3 导线的 wire-audit `labelRectHit=1` 为基线存量（未新增，未改可见位置）；
  - 本轮未跑 `round-accept.py`（因预期网络增删及工具对 expected 的约束，改用等价 snapshot/wire-audit/graph/coincide/drc-dump + netMap 断言 + format validate）；未拍真实 GUI 截图核透明细表区域（P4 文字 y≥396，在既有标题栏 y<190 之外，仅坐标推算与 showTitleBlock 回读）；
  - 未做 PCB 布局/BOM 导出/制造文件；未 git commit。
- **本轮新发现的规范/方法缺陷（已回写）**：
  - 无专门数据手册 API；`otherProperty.Datasheet` + 立创 SSR `__NEXT_DATA__` 可下载 PDF，空链接需回退原厂 → `docs/cli-playbook.md` P102、`scripts/audit/lcsc-datasheet.py`；
  - `--args projectId` 与当前 session 工程不一致会读 live 页却用错工程 ID 写，造成“旧线已删、新件建不出”的内存脏态；必须核对 projectId、先查磁盘哈希、用脚本 resumeAfterDelete 续建 → P103；
  - `Text.modify({content})` 不带 x/y 无效；紧接 Text.create 时可能被旧值覆盖，需等待并复核/重施；TP Name 隐藏需单独 modify(valueVisible:false)；wire-audit 的 labelRectHit 使用隐藏 Global Net Name attr 坐标 → P103；
  - 既有规范 L-077 硬约束 17 写“去耦电容必须导线直连芯片电源脚”，本轮 C12 因既有 +3V3 回环包围 U3 左侧而改独立符号区（已注明未完全符合，PCB 就近）；C8/C9/C2 已做到竖直且直连 U1 对应脚；属“规范/存量布局冲突”实例，留待后续 PCB 布局前统一。


### B-27 · UNO R3 画后 7 条可读性/构图问题：规范已补，原理图待整改（2026-12-22 L-115；未关闭）→ E48

- **用户 7 条反馈与审查证据**：`design/uno-improve/L115-post-drawing-review.md`（逐条映射 类别/现有规范/缺口/本轮或存量来源/修复建议）；只读 live probe `design/uno-improve/evidence/l115-live-probe.json`；用新断言机检 `design/uno-improve/evidence/l115-issue-findings.json`、纯文字 `l115-issue-facts.txt`。本轮只读未改原理图（live 仍为 L-114 终态，四页 DRC 0、40 网/177 连接）。
- **具体问题（file/坐标级）**：
  1. **U1 +5V 等特殊网无 netflag**：U1.4/U1.6/U1.18 的 +5V 为可见普通 Name（@530,645/@530,625/@950,535）；P3 共 17 个可见 Name 电源/地标签（U1 GND、J2–J6 电源脚、J2.8 VIN 等），P1 另有 GND Name@355,475。存量遗留 + 本轮 C8/C9→U1.18 沿用 Name。规则 15/17/23㉒已有，缺全页语义机检与执行；新增 `assertSpecialNetSymbols`。
  2. **晶振未共享单一本地网络**：XTAL1 被拆成 3 个单段 WIRE 各自 Name（Y1.1 `[70,570→130,570]`、C3.1 `[75,640→135,640]`、U1.7 `[500,615→560,615]`）；XTAL2 同（Y1.2/C4.1/U1.8）。需 Y1.1–C3.1 / Y1.2–C4.1 本地显式连树、本地仅 1 个可见 XTAL 标签，并从节点引出专用分支/端口表示连到 U1.7/8 及其他 PCB 同名处，标签在分支末端。存量未改；新增 `assertLocalNetSharedTree`。
  3. **C10 孤立**：C10@(80,690) 远离所服务 USB 保护簇 F1@(200,670)/D2@(210,550)/U5@(380,660)，距 F1 pin hull gap=100 单位（阈值 80）。本轮摆放造成。类别 簇归属/就近布局（规则 17/22 仅覆盖去耦电容对芯片，缺从属小件）。新增 `assertClusterProximity`。
  4. **U3 +3V3 同网两侧绕半圈**：WIRE `d7f18ba0488c4f3a` 7 段 `[210,460→225,460→225,320→150,320→150,340→60,340→60,460→100,460]` 把 U3 左/下大片区域（D1、+5V 等）包在环内；C12 因此无法就近接 U3.3 VIN，本轮被迫移到 P2 顶部独立符号块（C12@80,620 与 U3 gap=131.5）。存量环 + 本轮延续；规则 17 旧文偏向树+共享符号，已按 L-115 修订（两侧跨主要元件不绕半圈，优先就近 Power/标识；仅 U5 CE→VOUT 绕 pin4/5 少连接侧为例外）。半圈环绕暂无自动断言，人工审。
  5. **框内未居中**：新断言/内容 bbox 实测 P1 c1 dy=+111.5（容差 74；上边距 22/下 245）、P1 c2 +90；P2 c1 dx−30/dy+97.5、c2 +157.5（下 355/上 40）、c3 +137.5（下 405/上 130）；P3 三框在容差内。主要为本轮把新件放到框顶/顶部后未整体重排居中；规则 12 只讲留白，新增 `assertFrameCentering`。
  6. **DTR×C11、字体、+5V 轨短**：a) DTR WIRE `c3cf82e0e0eef043` `[905,385→965,385]` 横穿 C11@(955,395) rot270 本体（pins 955,415/375，hull+4pad=[951..959,371..419]）；本轮 C11 放在 DTR 桩上；wire-audit/graph/coincide/DRC 均未检出，新增 `assertWireBodyClearance`→`WIRE_CROSSES_COMPONENT_BODY`（C11×DTR 实中；pin-hull 代理另把 P1 J1 耳环 `[345,310→345,290]` 报为待复核假阳性，需 bodyBBox）。b) 字体：C6 Designator=6.75（可见）为存量库字号但本轮只改了 Name fontSize=null，漏 Designator；另 C7 Designator=6.75、U2 Designator=6.75、U2 Name=6.75（隐藏）。规则 19⑳/22 已有，缺全页 post-save 执行；新增用既有 `assertDefaultFont` 对全页所有 Designator/Name 跑。c) `+5V` 轨 WIRE `7c734d9bc2a8789c` `[905,415→955,415]→1000→1040` 过短，需延长并把 C11/C6 右移避开 DTR，规则缺口并入 23㉗。
  7. **R10/R11 同 3**：R10@(880,120)、R11@(880,80) 远离所服务 J7 OLED 排母@(1020,230)（pins x1000,y215..245），gap=137.9/168.0 >80，无同簇近邻感；本轮新增摆放造成；同属簇归属/就近布局，用 `assertClusterProximity`。
- **本轮已补规范/机检**：`AGENTS.md` 修订 17 + 新增 23（㉒~㉘ 七类）；`scripts/lib/preflight.js` 新增 `assertSpecialNetSymbols`/`assertWireBodyClearance`/`assertFrameCentering`/`assertClusterProximity`/`assertLocalNetSharedTree` 并导出，`scripts/lib/preflight.test.cjs` 增测试；`node scripts/lib/preflight.test.cjs` PASS；`docs/cli-playbook.md` P104；`docs/log.md` L-115；`docs/build-journal-uno-r3.md` §39；`docs/execution-plan.md` §33/E48；`design/uno-improve/L115-post-drawing-review.md`。
- **待办（E48，未开始，不在 L-115 改图）**：按 review §4 修复：① P3 全页（含存量 U1/U1 GND/J2–J6 电源脚等 17 个）特殊网改 netflag，P1 GND Name@355,475 复核；② Y1/C3/C4 本地共享树 + 分支末端 XTAL 标签（U1 侧保留自身 stub）；③ C10 回 USB 保护簇、R10/R11 回 J7 簇；④ 拆 U3 +3V3 大环改用就近 +3V3 Power/标识，腾出位置让 C12 直接靠 U3.3 VIN；⑤ P1/P2 五个框整体重新居中（含原簇与新件）；⑥ C11/C6 右移并延长 +5V 轨、消除 DTR×C11 及文字碰撞；⑦ 全页字号归零（U2/C6/C7 等）；⑧ 落盘后新断言全页跑 + snapshot/netMap 对比 + wire-audit/graph/coincide/DRC + renderRegion 目检。规范落地边界：新断言尚未接入 generator 模板/Python 镜像；跨区分支语义、环绕例外、从属映射、真实 bbox 假阳性需人工审查。

### B-27 关闭记录（2026-12-22 L-117 / E48 已完成）

- E48 已在 live 真实落盘并重开可见窗口验证：实际器件 49 不变，netMap 逐键等同改动前（40 网/177 连接，`bn==fn True`），四页 DRC 0，P1/P2/P3 wire 41/20/84（P4 0），源文件 `format validate --lenient` 4/4 ok:true；`evidence/e48-final-*`、`scripts/build/uno-e48-apply.js`、`design/uno-improve/E48-remediation-report.md`。
- 7 条均已处理：①+5V/GND 等特殊网全页 Name→netflag（P3 17 个可见特殊网 Name 清零，P1 7 个隐藏 ops）；②晶振 Y1/C3/C4 本地共享树 + 分支末端 XTAL1@(65,600)/XTAL2@(65,485)，U1 侧保留自身 stub；③C10→(110,550) 近 F1/D2、C12→(50,430) 近 U3 VIN、R10/R11→(915,185)/(915,225) 绕转180直连 J7并共用 +5V@(850,205)；④删除 U3 +3V3 七段环绕，U3.2/U3.4/C7.1 各就近 Power +3V3，C12 直接连入 U3.3 +5V 树；⑤P1 c1/c2、P2 c2/c3 整帧重居中；P2 c1 按电路图元口径原位在容差内；新审计 framesOffCenter 0（P1/P2/P3）；⑥C11→(990,305)、C6→(1060,305)、+5V 轨延长至1105,325，DTR×C11 不再命中；U2/C6/C7 等字号全量归零（nonDefaultFonts 0）；⑦同③。
- 验收：新断言 `e48-issue-findings.json` 除 P1 `wireCrossesBody` 1（J1 pin-hull 代理已知假阳性，需真实 bodyBBox，非用户 7 条内问题）外全 0；既有 wire-audit/graph/coincide/DRC 全 0（P1 rectHit 1 为基线既有隐藏 GND attr，随帧平移，数量不变）；网表逐键相同；渲染 `e48-final-P1..P4.png` + zooms 目检通过；可见窗口 probe `e48-visible-reopen-probe.json` 四页 DRC []。当前可见会话 `ad46999d-bacd-4a4b-97bc-e009bf175136`。
- **保留的后续事项（非 B-27 阻塞）**：新断言尚未接入 `cluster-generator.src.js`/`cluster_generator.py` 镜像；`assertWireBodyClearance` 需真实 symbol `bodyBBox` 才能消 J1 代理误报；仅原理图，未做样机/EMC/SPICE/热、未改 PCB/BOM/未 git commit；L-114 B-26 的 LM66100/PTC/ESD/AMS1117/RESET/OLED 样机验证仍未做。E48 过程事故与恢复（可见窗口长脚本超时、不要并发 probe、停服务重启 + live headless 成功、禁止跨路径复制 `.esch2`）见 log L-117 / playbook P105。

### B-28 · L-118 画法规范缺口：局部电容重复旗标 / 晶振负载电容未竖直与绕线（2026-12-23；已整改+规范已补，已关闭）

- **现象来源**：E48 后用户反馈（1）C10 自己一个 VBUS_IN flag、F1.1 已有 VBUS_IN；（2）C7 自己一个 +3V3 flag、U3 已有 +3V3；（3）C3/C4 横放、Y1 绕线弯弯绕绕，违反“电容默认竖直、下方 GND、上端水平走线”。
- **已整改**：`scripts/build/uno-l118-apply.js`；P1 C10→(110,540)，C10.1(110,560)—Flag VBUS_IN(150,560)—F1.1(180,560) 共用一个旗标；P2 C7.1(150,320)—(210,320)—U3.4(210,460)—Flag +3V3(240,460) 共用，旧 C7 flag 删除，U3.2 左侧局部 flag 保留；P3 C3→(80,555) rot270、C4→(215,555) rot270（±15件引脚→上570/下540），上端同一水平 rail y570 与 Y1.1/Y1.2 直连，GND@(80,500)/(215,500) 正下方，XTAL1/XTAL2 标签在节点向上短分支@(115,600)/(195,600) 末端，旧绕行删除。最终 49 实际器件不变；P1/P2/P3 wires 40/19/84（原41/20/84）；四页 DRC 0；netMap 与 E48 逐键相同（40/177）。
- **已补规范/机检**：AGENTS 17（L-118 同网就近合并共享旗标）、18（晶振负载/模拟滤波电容默认竖直 rot270、GND 正下方、上端水平线、存量一并整改）、23 ㉙ 同网共享旗标/㉚ 晶振 Pierce 基准布局；`scripts/lib/preflight.js` 新增 `assertCapPowerFlagSharing`（`CAP_POWER_FLAG_NOT_SHARED`/`CAP_POWER_TARGET_NOT_SHARED`）与 `assertCrystalLoadLayout`（`CRYSTAL_LOAD_CAP_NOT_VERTICAL`/`CRYSTAL_LOAD_GND_NOT_BELOW`/`CRYSTAL_LOAD_NOT_ON_HORIZONTAL_RAIL`/`CRYSTAL_LOAD_ROUTE_NOT_HORIZONTAL`/`CRYSTAL_LABEL_NOT_ON_BRANCH`），`preflight.test.cjs` 正反测试 PASS。
- **证据**：`design/uno-improve/L118-wiring-norms-report.md`、`evidence/l118-live-p1..p3.json`、`evidence/l118-after-probe.json`、`evidence/l118-issue-findings.json`、`evidence/l118-final-P{1,2,3,4}-{snap,wire-audit,graph,coincide,drc}.json`、`evidence/l118-final-P1-c10.png`/`l118-final-P2-u3.png`/`l118-final-P3-crystal.png`、`evidence/l118-disk-final-files.json`、`evidence/l118-visible-reopen-probe.json`、`design/snapshots/uno-improve-after-L118-P*.json`。可见会话 `ec8bd39b-2903-4fdf-be20-a8be90cca765`。
- **保留边界**：新断言未接入 generator 模板/Python 镜像；P1 J1 pin-hull 代理误报 1（需真实 bodyBBox）；仅原理图，未做样机/EMC/热/SPICE；未改 PCB/BOM/未 commit。B-28 关闭（整改与规范均已落地）。

- **B-28e · 元件中心轴对齐已有经验但缺一般化断言（L-119 已补）**：旧 P100/R-04 仅覆盖相连焊盘消折弯；新增 P-09/P107、schema alignmentGroups、pcb-preflight 的 componentAlignmentCenter/assertComponentAxisAlignment 与正反例测试。仅验证显式声明组；未自动推断所有可对齐关系。证据 `layout-final-align*`、`placement-spec-v7-align.json`。


### B-30 · 同网局部电容支路顺序缺陷：标识夹在电容与目标脚之间（2026-12-23 L-120 / UNO L-119；已整改+规范已补，已关闭）

- **用户现象**：要求同一网络走线上若同时出现电容、电源/GND 旗标或网络标签、以及另一个需连接器件的一端，则电容应接在标识与另一端之间；举 U1.4 VCC 为基准，指出 Y1 与 F1 左侧不符合。审计旧 L-118 live 态又发现同类 8 处：P1 C10（VBUS_IN夹在C10与F1.1间）、C1（CH_V3夹在C1与U2.4间）；P2 C7（+3V3在U3.4外侧导致C7落外侧）、C12（+5V节点夹在C12与U3.3间）；P3 C3/C4（XTAL标签夹在电容与Y1间）、C9（+5V节点夹在U1.18与C9间）、C2（AREF夹在U1.20与C2间）。
- **已整改**：`scripts/build/uno-l119-apply.js`；P1 `VBUS_IN@(75,560)—C10.1(110,560)—F1.1(180,560)`；`CH_V3标签(640,320)节点(640,295)—C1.1(665,295)—U2.4(790,295)`；P2 c1 整体右移+30后 `+3V3@(150,320)—C7.1(180,320)—(240,320)—U3.4(240,460)`、`+5V@(65,480)—(65,450)—C12.1(80,450)—(105,450)—U3.3(130,450)`；P3 `XTAL1(55,600)/节点(55,570)—C3(80,570)—Y1.1(130,570)`、`Y1.2(170,570)—C4(215,570)—XTAL2(230,600)/节点(230,570)`、`U1.18(900,535)—C9(970,535)—(1015,535/515)—+5V@(1015,515)`、`U1.20(900,555)—C2.1(1050,555)—AREF(1085,555)`。实际器件49不变、组件37/28/47/1、wires40/19/84/0、netMap 逐键同 L-118（40/177）、四页 DRC0。
- **已补规范/机检**：AGENTS 23 新增 ㉛（顺序规则/正反例/例外/机检）、㉚ 修订晶振标签须在电容外侧；`scripts/lib/preflight.js` 新增导出 `assertCapBetweenIdentifierAndPin(items)` → `CAP_NOT_BETWEEN_IDENTIFIER_AND_PIN` / `CAP_IDENTIFIER_OR_TARGET_MISSING`；`assertCrystalLoadLayout` 的标签分支检查放宽到电容外侧 rail 节点；`preflight.test.cjs` 增 L-119 测试组 PASS。旧 L-118 live probe 新审计 `evidence/l119-before-findings.json` 抓出 capOrder 8 项；整改后 `evidence/l119-issue-findings.json` 三页 capOrder/其它新断言全 0（仅 P1 J1 代理误报1）。
- **证据**：`design/uno-improve/L119-routing-order-report.md`、`evidence/l119-live-p1..p3.json`、`evidence/l119-after-probe.json`、`evidence/l119-issue-findings.json`、`evidence/l119-before-findings.json`、`evidence/l119-final-P{1,2,3,4}-{snap,wire-audit,graph,coincide,drc}.json`、`evidence/l119-final-P*.png`+zooms、`evidence/l119-disk-final-files.json`、`evidence/l119-visible-reopen-probe.json`、`design/snapshots/uno-improve-after-L119-P*.json`。可见窗口 `df872c74-e9ec-4d52-90d5-0cf3ca302089`。
- **保留边界**：断言未接入 generator/Python镜像；J1 pin-hull 代理误报1；仅原理图未样机/EMC/热/SPICE；未改 PCB/BOM/未commit；RESET多分支 C13/串联 C5 属规则例外。B-30 关闭。

- **B-29 · 布线障碍数据缺口（L-123实测）**：J1的Slot Region不包含在pad AABB/普通几何审计中，Top 0.40mm线从连接器SMD下穿会触发Track↔Slot Region 3项Clearance；USB_VBUS试布已全部回滚，无残留。须将连接器槽区/孔禁入轮廓加入离线障碍模型再重试。证据 `post-route-L123-drc.json`、`post-route-L123-usb-vbus-rollback.json`。


### B-31 · UNO R3 PCB 实做暴露的 skill PCB 通用工具链缺口（2026-12-23 L-165；OPEN）→ E50
- 现象：`schemas/pcb-placement-spec.schema.json` / `scripts/lib/pcb-preflight.js` 强依赖ESP32 `antenna`/`breadboard15.24`/`headers.left|right`，UNO顶/底排母不能如实填写；`pcb-snapshot-probe.js`硬编码ESP32 UUID/板框且OVAL/ELLIPSE单位注释与当次API实测不一致；无通用EDA→routing-geometry导出器（本轮项目内自写），policy PASS仍可几何角审计FAIL126，SKILL.md preserveSilos摘要与实测文档冲突；缺通用丝印/stitch/DRC解析/重放runner。
- 证据：`design/uno-r3-pcb/skill-pcb-gap-review.md`、`evidence/routing-policy-audit-reopened.json`、`geometry-style-audit.json`、`final-route-plan.json`。

### B-32 · UNO R3 副本PCB待收尾/签核（2026-12-23 L-165；OPEN）→ E50
- 已 `24-drc-reopened.json` passed0（49件/40网/322线/87孔/2实填GND pour）；**未做**：丝印（151 attrs hidden、STRING0）、报警/使用标识/逐脚名/板名版本、3D/DFM、Gerber/钻孔/BOM/坐标、USB受控阻抗（DP21.2/DN26.0 skew4.8mm）、LDO热/载流/EMC/ESD实测；机械尺寸为AI候选未确认。**不可宣称可投板。**

### B-33 · PCB 开画前缺少强制用户确认门（L-165 根因；L-169 已补规范，已关闭）
- **现象/证据**：L-165 读 skill 与原理图后未问用户即选择2层/外形68.58×53.34/4孔/Top-only并进入PCB写操作；用户明确反馈“没有触发要绘制pcb前的相关提问”。
- **整改**：新增 `docs/pcb-kickoff-checklist.md`；SKILL先读第6条+PCB模式开头“开画前强制确认（Kickoff Gate；先问再做，P0）”；AGENTS开场8+硬约束25；流程文档G3→G4a P0门；Brief模板强制；P114；3项契约测试 OK。硬规则：任何PCB写操作前，板框/孔/接口、层叠/工艺/装配、电源/保护/热、关键信号、交付/验收、丝印/位号若无上游记录或用户授权必须先实际提问，未回复前只读不写；用户授权代定记AI决定非用户确认。
- **残余边界**：目前只能靠指令+文档测试约束，不是工具强制；后续可把brief决策来源字段纳入自动前置门（OPEN）。

### B-32 更新（2026-12-23 L-170）
- **离线收尾已完成**：chamfer后 geometry audit0；native DRC reopened passed0；routing-policy v0.3 PASS；`release-gate-final.json` PASS/releaseReady=true（policy/geometry/viaPlacement/referenceSilk/padAxis五项ok；advisory warnings via18/轴对齐49）。49/49板级位号可见（Bottom索引表），Top功能字47条。
- **仍 OPEN / 避免夸大**：按 L-169 新 Kickoff Gate，板框尺寸/孔位/层叠/装配/交付范围未获用户明确确认；未出制造包/Gerber/钻孔/BOM/坐标/3D/DFM；未做热/载流/受控阻抗/EMI/ESD实测；Bottom索引表未实体翻板逐字确认。`releaseReady=true`只是统一离线gate字段，不等于可投板。

### B-32 再次更新（L-171）
- 已写回实际EDA工程（仅PCB+元数据，sch未改），实际工程实际重读DRC passed0、统一gate PASS/releaseReady=true。备份 `uno-r3-actual-original-before-writeback`。边界仍：机械/层叠/交付Kickoff未确认，制造包/DFM/热/阻抗/EMC未做；实际可见会话8ade1ee9…保留。

### B-33 · UNO PCB 12项布局/丝印缺陷与工具缺口（L-172，OPEN）
- 用户反馈旧板C8/Y1/U3/C12丝印冲突、小字、缺J6、位号背面、不对称、超尺寸、GND via串线、孔不等距、排针不对齐、优先级未记录；新layout-quality audit实测279 errors、强化gate releaseReady=false。旧板尚未重排。
- 证据：`design/uno-r3-pcb/evidence/layout-quality-old-fail.json`、`release-gate-old-with-layout-quality.json`；规范：`docs/pcb-layout-quality-assertions.md`。
