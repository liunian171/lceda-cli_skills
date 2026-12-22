# UNO R3 画后问题审查与规范补强（L-115，2026-12-22）

范围：用户对 L-114 完善后的 UNO R3 原理图提出的 7 条“画完之后的问题”。本轮任务是**归类、排查、补充现有规范**；**不改原理图**（下方给出待执行的修复建议，登记 `pending-flows.md` B-27 / `execution-plan.md` E48）。

> **后续：E48 已于 L-117 全部执行完成**（用户批准后），最终 live 40 网/177 连接逐键不变、四页 DRC 0；逐项落地与证据见 [E48-remediation-report.md](E48-remediation-report.md)。本文件保留为 L-115 当时的归类/规范补强记录。

实读证据：
- 当前 live 工程只读探测：[evidence/l115-live-probe.json](evidence/l115-live-probe.json)（四页、DRC 均 0、showTitleBlock F/F/F/T；探测时未修改工程）。
- 用新增断言对 live 数据机检的结果：[evidence/l115-issue-findings.json](evidence/l115-issue-findings.json)；详细文字：[evidence/l115-issue-facts.txt](evidence/l115-issue-facts.txt)。
- 机检汇总：P1 powerNetNameLabels 1 / wireCrossesBody 2（其中 1 为 pin-hull 代理对 J1 耳的待复核项，实际关注项为 DTR×C11）/ framesOffCenter 2 / isolatedPassives 1 / nonDefaultFonts 3；P2 framesOffCenter 3 / isolatedPassives 1 / nonDefaultFonts 1；P3 powerNetNameLabels 17 / localCrystalTrees 2 / isolatedPassives 2。

## 1. 问题 → 规范类别映射

| # | 用户问题（实读现状） | 本轮归属（存量/本轮引入） | 规范类别 | 现有规范与覆盖情况 | 缺口 / 判定 |
|---|---|---|---|---|---|
| 1 | **U1 上的 +5V 没有用网络标识**：U1.4、U1.6、U1.18 的 +5V 都是可见普通 `Name` 文本（如 `+5V @530,645` / `@530,625` / `@950,535`），未接 `Power` netflag；P3 共 17 个可见 `Name` 电源/地文本（还含 U1 GND、J2/J3/J4/J5/J6 的电源脚、J2.8 VIN 等）。P1 另有 1 个 `GND` Name @355,475。 | 存量（U1.4/6、header 等基线遗留；本轮新增 C8/C9→U1.18 仍沿用 Name 文本，没有顺手清掉） | **特殊网络标识规范（netflag）** | AGENTS 15/17 已明示电源/地用 `Power`/`Ground` 符号、不得用普通 Name 替代；但只对生成器/新簇生效，UNO P3 从未被机检；`wire-audit`/graph 不判断“电源网有没有 netflag”。 | **规范已有但执行/机检缺口**：新增 `assertSpecialNetSymbols` → `POWER_NET_USES_NAME_LABEL` / `SPECIAL_NET_WRONG_FLAG_TYPE`；要求活页全量清零（不只 U1，还要覆盖同页历史遗留）。 |
| 2 | **Y1 两端和电容没有共享单一网络标签**：P3 的 XTAL1 分布在 3 个单段 WIRE 上（Y1.1 `[70,570→130,570]`、C3.1 `[75,640→135,640]`、U1.7 `[500,615→560,615]`），各有一个可见 Name；XTAL2 同样 3 段（Y1.2、C4.1、U1.8）。Y1 与 C3/C4 本地并没有导线连在一起。用户指出这些同名标签在 PCB 还会连到别处，应在晶振本地共享一棵树，再从节点引出专用分支/端口表示“还连到其他地方”，把 XTAL1/XTAL2 标签放在分支末端。 | 存量（P3 晶振簇本轮未改） | **同网局部连通 / 共享网络标签与跨区分支规范**（网络标签与连通表达，不是普通“对齐”问题） | AGENTS 14 只管标签成列；21 管多分支网络的专用 stub；16 管 WIRE 组写入；都没有要求“同簇同网多脚必须显式连成一棵树、只保留一个本地可见标签、用分支引出跨区连接”。盲检 B1~B6、wire-audit 只查标签自身位置/压线，不管同一网络被拆成几个标签桩。 | **规范缺口**：新增 `assertLocalNetSharedTree(net, localPins, groups, labels)` → `LOCAL_NET_NOT_SHARED_TREE`（本地同网引脚必须同一 WIRE 组）、`LOCAL_NET_LABEL_COUNT`（本地树仅 1 个可见 Name；跨区连接由分支/端口承担）。晶振 Y1/C3/C4 为最小必改样例。 |
| 3 | **C10 电容孤立，元件簇所属不直观**：C10@(80,690)，而它所服务的 USB 保护链 F1@(200,670)、D2@(210,550)、U5@(380,660) 在右侧/下方，C10 孤零零挂在 P1 框左上角，靠 `VBUS_IN` 全局符号远程相连；与 F1 pin hull 间隙 100 单位。 | **本轮引入**（L-114 新增 C10 时放在左上空白区） | **元件簇归属 / 就近布局规范**（功能簇完整性） | AGENTS 12 讲框边界/留白；17/22 的“就近/同侧”只约束去耦电容相对芯片电源脚；没有一条把保护/滤波/上拉等“功能从属小器件”约束到所服务器件/接口旁边。现有 preflight 无 proximity 校验。 | **规范缺口**：新增 `assertClusterProximity` → `COMPONENT_CLUSTER_TOO_FAR`（小器件 pin hull 距所服务锚点 >80 单位默认报警；阈值是启发式，需人工确认从属映射）；并补“功能元件必须与所服务对象在同一局部簇，不得成为视觉孤岛”。 |
| 4 | **同网引脚跨主要元件两侧时不要绕半圈**：U3 的 +3V3 由 WIRE `d7f18ba0488c4f3a` 7 段连接 U3.4（右 VOUT）与 U3.2（左 VOUT）：`[210,460→225,460→225,320→150,320→150,340→60,340→60,460→100,460]`，把 U3 左/下大片区域（D1、+5V 支路等）包在环里；因此 C12 很难直接并到 U3.3 VIN，本轮只能把它挪到顶部用独立 +5V/GND 符号接入。用户建议：优先直接用网络标签/标识；若环绕，只允许像 U5 的 pin3(CE)→pin6(VOUT) 那样绕引脚少的一侧（U5 的右/下侧只有 pin4/NC、pin5/ST 两个少连接脚，路径 `[340,650→320,650→320,610→485,610→485,670→420,670]`）。 | U3 +3V3 环是**存量**；C12 被迫孤立是**本轮延续存量后的结果**（C12 自身为本轮新增） | **走线拓扑 / 环绕画法规范**（同网两端跨主要元件时的布线与网络标识选择） | AGENTS 17 第一条“同网多脚优先实线树 + 共享 1 个 Power 符号”、18 的“IC→电容→电源符号”次序，实际**鼓励了**绕行闭环；没有“跨主要元件两侧同网引脚禁止绕半圈”的反向约束；preflight/audit 都没有识别这类环线。 | **规范冲突/缺口**：修订 AGENTS 17（同网多脚树优先仅限同侧/就近；两侧跨体优先各脚就近 Power/网络标识；确需环绕仅允许包围少连接的一侧并写明理由/例外，如 U5）。无自动断言（几何语义复杂，列入人工审查清单；后续可做启发式提示）。修复方向：U3.2/U3.4 各自就近 `+3V3` Power flag（C7.1 同网）替代大环，腾出 U3 左侧给 C12 直接就近接 U3.3 VIN。 |
| 5 | **框内电路应尽量处于框中心**：按实读内容 bbox 计算（容差=10% 框尺寸且≥25）：P1 c1 中心偏移 dy=+111.5（容差 74，上边距 22 vs 下边距 245）；P1 c2 dy=+90（下 280 vs 上 100）；P2 c1 dx=−30,dy=+97.5；P2 c2 dy=+157.5（下 355 vs 上 40）；P2 c3 dy=+137.5（下 405 vs 上 130）；P3 三框在容差内（c8 dx=−50≈4.4%）。 | **本轮引入为主**：原 v5 各簇在框中大致居中；本轮把 C10/C12/C13/D3 等新件放到框顶，没有把原簇整体下移/重新居中，也没有重排 P2 c3/c4/c5 | **框内构图 / 居中与留白均衡规范** | AGENTS 12 只说框是分区边界、不要紧贴，不说居中；`uno_mp_layout_v5.py` 的簇居中只是历史生成器行为，未写成硬约束/断言；本轮纯增量补丁未过该生成器。 | **规范缺口**：新增 `assertFrameCentering(points, frame)` → `FRAME_CONTENT_NOT_CENTERED`（默认水平/垂直偏移均 ≤ max(25, 10%×框宽/高)，同时记录四边边距）；要求每次 add/move 后重算该框内容 bbox 并整体平移/重排；同框多簇按整组内容居中或均匀分布，不得只把新件塞进顶端。 |
| 6a | **U2 的 DTR 走线和 C11 有重合**：DTR WIRE `c3cf82e0e0eef043` `[905,385→965,385]` 从 U2.13 向右，C11@(955,395) rot270 的两脚在 (955,415)/(955,375)，本体竖跨 y≈385..405；DTR 线横穿 C11 本体（不同网、不连接，但视觉上叠穿，易误读）。 | **本轮引入**：C11 为本轮新增，放在 DTR 既有短桩 (905→965,385) 的路径上；基线 DTR 短桩在 C6 左侧？不，C6 x1000 不与 DTR 相交；C11 插到 955 才造成重合 | **几何 / 符号避让规范**（导线不得穿越器件本体/符号） | 现有 wire-audit 覆盖 wire-wire overlap/T 接/端点/交叉、pins.midCross；check-coincide 覆盖 pin/label 重合；blind B1~B6 覆盖标签；preflight 有 `assertLabelClearance` 但**没有导线-器件本体碰撞**；DRC 0 未报。 | **规范 + 机检缺口**：新增 `assertWireBodyClearance(segs, comps)` → `WIRE_CROSSES_COMPONENT_BODY`（优先 bodyBBox，缺省 pin hull+pad=4；线段端点接该器件 pin 时视为合法连接；C11×DTR 被机检命中）。说明：pin hull 代理把 P1 J1 耳 GND 环 `[345,310→345,290]` 也报了，属代理对连接器 pin hull 过宽的待复核项，后续应传真实 symbol bodyBBox。规范：任何异网导线/同网非连接线都不得穿过或贴压器件符号本体、引脚名/位号文字；空间不足应移动器件/延长电源轨，不得压线。 |
| 6b | **C6 字体大小不是默认**：live 实测 C6 Designator `fontSize=6.75`（可见），C6 Name 已为 null；同样 C7 Designator=6.75（可见）、U2 Designator=6.75（可见）+ U2 Name=6.75（隐藏）。L-114 中我只把 C6/C7 的 Name 设为 null/可见，漏了它们的 Designator，也没重审 U2 等既有库符号。 | 存量库符号字号 + **本轮未按 ⑳ 完成全量归一**（C6 Name 记了 null，但 Designator 没改；U2/C7 未改） | **器件属性 / 默认字号规范** | AGENTS 19 ⑳、22 已有：Designator/Name `fontSize` 必须为 null（继承默认）；但该断言只在新簇 apply 模板中执行，UNO L-114 的 ad-hoc apply 脚本只改了 Name 值，没对既有器件全部属性跑 `assertDefaultFont`；post-save 也未复核。 | **执行/机检缺口（规则本身已有）**：对全页所有现存器件的 Designator/Name 跑 `assertDefaultFont` 并 fail-fast；修复要覆盖 U2（Name+Designator）、C6、C7 等，不只是 C6；后续任何“只改 Name 值/改可见性”的操作都必须同时复核同器件 Designator/Name font 以及全部同库件。 |
| 6c | **+5V 走线应更长，便于 C11、C6 右移**：当前 `+5V` 轨 WIRE `7c734d9bc2a8789c`：`[905,415→955,415]→[1000,415]→[1040,415]`，C11@x955、C6@x1000、Power +5V@1040；C11 与 DTR 冲突，需要把 C11/C6 向右挪，相应延长 U2.16→C11→C6→+5V 轨。 | 本轮新建的轨（C11 插入后仍沿旧 C6 位置 1000、flag 1040，未留够横向间距） | **去耦/电源轨布局与信号避让规范**（同 #6a 的具体落地） | AGENTS 18 “同高直连、IC/源脚→电容→电源符号次序”已说；但没说“必须先检查该横向轨/电容与同侧其他引脚（如 U2.13 DTR）净空；空间不足延长轨/调整顺序，不得把电容塞在信号 stub 上”。 | **规范缺口（与 6a 配套）**：在 23 增补“电源轨/去耦摆放前先看同侧所有信号引线与文字；电容本体与异网走线/文字保持净空；不够就向右/外延伸电源轨与旗标，不压信号线”；活页审计用 `assertWireBodyClearance` + `assertLabelClearance` + 渲染目检。修复：把 C11/C6 右移（如 C11≈1010、C6≈1085、+5V flag≈1125 或按净空实算），轨延长并重跑全部审计。 |
| 7 | **R10/R11 电路问题同 #3**：P3 R10@(880,120)、R11@(880,80)，其服务的 J7 OLED 排母在 (1020,230)（pins x1000,y215..245），两者之间没有直接连线/同簇符号，只有 A4/A5/+5V 全局标签；pin hull 间隙 R10→J7=137.9、R11→J7=168.0，均 >80；且 R10/R11 与 J7 被大片空白隔开，看起来像另一个孤立电路。 | **本轮引入**（R10/R11 为本轮新增，放在 J7 下方/右侧空白区，未与 J7 同簇摆放） | **元件簇归属 / 就近布局规范**（同 #3） | 同 #3：AGENTS 17/22 的“就近”仅覆盖去耦电容；没有针对上拉电阻/接口从属件的成簇要求；preflight 无 proximity。 | **规范缺口（同 #3）**：纳入 `assertClusterProximity`；修复方向：把 R10/R11 移到 J7 同一局部块（例如 J7 下方紧邻，共用 +5V 符号，A4/A5 标签短桩紧靠 R10/R11；或与 J7 一起重排为一个清晰 I2C OLED 簇），使三者归属一目了然。 |

## 2. 根因总结（为什么会漏掉）

1. **只在“新簇生成器”里加了断言，没有把检查扩展到 live 既有页面/整页**：L-114 的 P1–P3 是手写 apply 脚本，绕过了 `cluster-generator.src.js` 的 preflight 调用；`assertDefaultFont`、`assertDecouplingCapSide` 等没有在落盘后对全页实际器件执行，所以 U1 +5V 普通 Name、C6/C7/U2 的 6.75 字号、旧晶体标签桩都被漏掉。
2. **审计工具能力边界被当成“全部通过”**：`wire-audit` / `wire-graph-audit` / `check-coincide` / DRC 0 只覆盖导线-导线、引脚/标签重合、官方 DRC；**不检查**导线穿器件本体（DTR×C11）、网络标签与电源符号语义（Name vs netflag）、簇归属/距离、框内居中、同网是否共享一棵树。我的 L-114 报告虽然列了“未验证/未跑”，但把“wire-audit/graph/coincide 0”误当成了可读性总体通过，这是审查口径错误。
3. **布局只增量塞入，没有按“整框/整簇”重新平衡**：新增 C10/C12/C13/D3/TP/R10/R11 等放到空白处，却没在每次 add 后重新计算框内 bbox 居中、也没有把相关小件跟随主器件成簇；把“还有空白”误当“位置合适”。
4. **对已有规范 17 的执行偏向“树+共享符号”，忽略其与“不绕半圈”的冲突**：U3 +3V3 大环是基线遗留，但本轮为了躲它把 C12 放到顶部独立符号区，掩盖了根因；正确做法是按用户新反馈删除大环，用就近 netflag/标签并让 C12 能靠 U3.3。
5. **目检只看“是否出框/标签是否压线”，没有逐一扫“导线穿符号”“新增件与既有信号线关系”“字体/位号”**：DTR 线穿过 C11 本体在完整 P1 渲染中可见，但未被逐项检查；C6 Designator 6.75 需看属性而非肉眼。

## 3. 本轮已补充的规范与机检（未改原理图）

### 3.1 AGENTS.md

- 修订硬约束 17：增加“同网跨主要元件两侧不绕半圈”的优先顺序与例外（详见 AGENTS 17 新插入条目）。
- 新增硬约束 **23. 画后可读性、簇归属、构图与活页审计规范（L-115）**：把上述 7 类归为 7 个子条（特殊网络符号全页化、本地同网共享树+跨区分支、从属元件成簇就近、禁止跨体半圈环绕、框内居中、导线不得穿器件本体/信号避让、默认字号全量；以及 post-save 活页审计要求与 ㉒~㉖ 机检映射、人工审查项）。

### 3.2 `scripts/lib/preflight.js` + `scripts/lib/preflight.test.cjs`

新增并在 Node 测试中覆盖（`node scripts/lib/preflight.test.cjs` → PASS）：

| 新断言 | 规则 | 说明 / 局限 |
|---|---|---|
| `assertSpecialNetSymbols(labels, flags, opts)` | `POWER_NET_USES_NAME_LABEL`、`SPECIAL_NET_WRONG_FLAG_TYPE` | 可见普通 Name 不得承载 +5V/+3V3/GND/VIN 等特殊网；GND 类必须 Ground 类符号，电源类必须 Power；需传“导线 Name 标签”（不含 flag 自身 Name）。 |
| `assertLocalNetSharedTree(net, localPins, groups, labels)` | `LOCAL_NET_NOT_SHARED_TREE`、`LOCAL_NET_LABEL_COUNT` | 本地同网引脚必须同一 WIRE 组且恰 1 个可见 Name；跨区专用分支/端口形状仍由人工/渲染审查（晶振 XTAL1/2 为例）。 |
| `assertClusterProximity(targets, {maxGap:80})` | `COMPONENT_CLUSTER_TOO_FAR` | pin hull 间隙 >80 报警，是启发式；从属关系需调用者/审查清单明确（C10→F1/D2/U5、C12→U3、R10/R11→J7）。 |
| `assertFrameCentering(points, frame, opts)` | `FRAME_CONTENT_NOT_CENTERED` | 内容 bbox 中心偏离框中心 > max(25, 10%×相应框尺寸) 报警；多簇框按整体内容 bbox；居中后仍需看簇间留白。 |
| `assertWireBodyClearance(segs, comps, opts)` | `WIRE_CROSSES_COMPONENT_BODY` | 导线穿过器件 body/pin-hull+pad；端点接该器件 pin 的线段豁免；优先传真实 `bodyBBox`，缺省 pin hull 代理对连接器耳/壳线可能假阳性（如 P1 J1 耳环），需复核。 |
| `assertDefaultFont`（已有） | `ATTR_FONT_NOT_DEFAULT` | 现在应作为全页 post-save 审计对所有现存器件 Designator/Name 执行（live 探测已抓 U2/C6/C7）。 |
| 尚无自动断言（人工审查/后续） | — | #4 跨体半圈环绕（几何语义复杂，先把规则写进 AGENTS 17/23 + 人工审查清单）；#2 跨区分支/端口是否语义清晰；#6c 延长轨后的视觉净空；#3/#7 从属关系的人工确认；字体隐藏属性也需清零（U2 Name 6.75 虽隐藏但属规范“Designator/Name fontSize 必须 null”）。 |

### 3.3 其它文档

- `docs/cli-playbook.md` **P104**：本 7 类的活页审计清单/命令与教训（不把 wire-audit 0 当总体可读性通过）。
- `docs/pending-flows.md` **B-27 / E48**：本图 7 项待修问题与证据，状态“未开始·待用户确认/不自动改原理图”（本轮只补规范）。
- `docs/log.md` **L-115**：本轮指令、排查返回、补规范/断言测试与未改图声明。
- `docs/build-journal-uno-r3.md` **§39**：原因链与审查五问。
- `scripts/README.md`：新增 L-115 断言/测试条目。

## 4. 待修复建议（本轮未执行；建议下一步按此清单逐项改，再跑活页审计）

1. **#1 特殊网全页清账**：P3 把 U1.4/U1.6/U1.18 的 +5V（及 U1 GND 脚、J2–J6 电源脚等 17 个可见 Name 电源/地标签）改为就近 `Power`/`Ground` 符号/短树；P1 的 GND Name @355,475 同查；保持每脚单段直连优先与 netMap 等价（只改表示法，不改电气连接；注意 +5V/GND 网成员不变）。
2. **#2 晶振本地共享树**：把 Y1.1—C3.1（XTAL1）与 Y1.2—C4.1（XTAL2）分别用显式导线连成局部 WIRE 树；从树节点引出专用分支/端口（表示连到 U1.7/U1.8 及 PCB 同名处），把 XTAL1/XTAL2 可见 Name 放在分支末端；本地每网只留 1 个可见 Name；U1 侧保持自己的短桩/label。DTR/C11 等其它问题不要与本次混淆。
3. **#3/#7 从属件归簇**：C10 移到 USB 保护簇（F1/D2/U5/J1 旁）并就近接 VBUS_IN/GND；C12 在 #4 解决后靠近 U3 VIN（去掉顶部孤立符号块）；R10/R11 移到 J7 OLED 簇旁，与 J7 共享清晰局部布局（+5V 共享符号、A4/A5 标签短桩就近）。
4. **#4 去掉 U3 +3V3 大环**：把 `d7f18ba0488c4f3a` 的 7 段环线改为 U3.2/U3.4/C7.1 各自就近的 `+3V3` Power 符号（或合规的局部小树/标签，按 17 新例外）；腾出 U3 左侧后重接 C12 到 U3.3 VIN。
5. **#5 整框重排居中**：按每框内容 bbox 把整簇/整框重新平衡（P1 c1/c2、P2 c1/c2/c3 目前垂直偏移 90–158 单位）；整体平移原簇+新件，不要只挪新件；同框多簇（如 P2 三个框各自独立）分别居中，最终用 `assertFrameCentering` + 渲染目检。
6. **#6a/6c C11/C6/DTR 与 +5V 轨**：C11、C6 向右移到 DTR 短桩 (905→965,385) 之外并留 ≥pad 净空；延长 U2.16→C11.1→C6.1→`+5V` 轨与旗标（例如按净空实算让 C11 在 x≥1010、C6≥1085、+5V≥1125，或调整轨为水平+折段）；`+5V` 轨与 C6/C11 标注不可压 DTR 文字/线；重跑 wire-body、label-clearance、netMap 等价与渲染。
7. **#6b 默认字号全量归零**：对 U2（Designator+隐藏 Name）、C6 Designator、C7 Designator 以及其他任何 `fontSize != null` 的 Designator/Name 调 `modify(id,{fontSize:null})`；改后 `assertDefaultFont` 全页 0 error。
8. **活页审计闭环**：修复后用新断言在 P1–P3 实跑（`POWER_NET_USES_NAME_LABEL`/`LOCAL_NET_*`/`COMPONENT_CLUSTER_TOO_FAR`/`FRAME_CONTENT_NOT_CENTERED`/`WIRE_CROSSES_COMPONENT_BODY`/`ATTR_FONT_NOT_DEFAULT` 目标为 0 或逐项说明）+ 快照/netMap 对比 + 渲染目检。**本轮未执行以上修复，当前 live 工程仍为 L-114 状态（只读探测未写入）。**
