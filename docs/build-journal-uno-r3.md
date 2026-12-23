# 开发过程记录 · UNO R3 最小系统板原理图（2026-12-14）

> 本文件是**叙事型过程记录**：每一步写「当时在想什么 → 依据是什么 → 做了什么 → 拿到什么 → 因此下一步做什么」。
> 与 `docs/log.md` 的分工：`log.md` 是追加式流水（一次动作一行），本文件解释**因果链**。
> 一个完整任务的收尾，按 `AGENTS.md` 的「执行 → 审查」固定模式产出本文件 + `pending-flows.md` 的问题登记。
>
> **范围**：本文件只写 **UNO R3 最小系统板**这一个硬件项目。后续别的硬件设计项目另建
> `docs/build-journal-<项目>.md`（同一套结构），不要往本篇里追加；跨项目的通用方法进 `cli-playbook.md`。

---

## 0. 起点：这一轮要做什么

用户的要求只有一句：读工程文件夹的文档，然后画一张 UNO3 最小系统板的原理图，**工程名或描述里写明当前所处的 agent 操作 CLI 的阶段**，图里怎么做不作要求。

读完 `AGENTS.md` 判定：这是**身份 2（践行者）+ 新建工程**。和之前几轮的区别很关键——
之前都是"在已有工程上审计/修复"，有 `netMap` 基线可以对照；这次**从零开始，没有基线**，所以
"我怎么证明自己画对了"必须在动手前就想好，不能等画完再说。

### 由此定下的两条前置判断

| 判断 | 依据 | 后果 |
|---|---|---|
| 电气正确性只能靠"自己算一遍预期，再让网表回读比对" | 新工程无基线，`wire-audit` 的 diff 无从谈起 | 先在离线写一张"网络 → 位号.引脚"的预期表，最后逐键比 |
| 布局不能在画布上试错 | CLI 没有"看见就拖"的交互，一次渲染往返几十秒 | 先把坐标算完 + 离线做碰撞预检，再一次性写盘 |

---

## 1. 环境与会话

先 `doctor` / `mode query` / `session list` 三条确认：ONLINE 模式，1 个用户会话存活（`3dbc4918…`），客户端 4.1.128。
**会话 id 不能沿用上一轮**——headless 会话会随客户端重启消失，这一步不做，后面所有 `invoke` 都会诡异超时。

## 2. 先查签名，不凭印象

按 `AGENTS.md` 硬约束 3，所有要用的接口一律 `doc api` 查：`createProject`、`createSchematic`、`createSchematicPage`、
`lib_Device.search / batchSearchDevices / getByLcscIds`、`sch_SourcePrimitiveComponent.add`、`sch_SourcePrimitiveWire.add`、
`sch_SourcePin.getGeometry / setNoConnect`、`sch_Netlist.getNetlist`、`sch_Drc.check`、`sch_Document.renderRegion`。

建工程与图页：A4（1170×825 图纸单位），工程 `50890104b60a4ad58b9ec7504028c606`。
**这里做了一件后面会兑现的事**：`createProject` 时就把"当前阶段"写进 description——当时只是顺手，后来发现这是**唯一**能写进去的时机（见 §12）。

## 3. 器件检索：先摸清返回结构，再批量要货

第一版直接按 `wd` 搜型号，返回的对象字段名不确定（`lcsc`？`attributes`？）。为避免"猜字段名 → 拿到 undefined → 误判器件不存在"，
先打一次单条探针，把对象的 `keys` 全部打出来，才确认：
- 立创编号在 `attributes['Supplier Part']`
- 符号/封装各自带 `uuid + libraryUuid`，库 UUID 是 `0819f05c4eef4c71ace90d822a990e87`

拿到字段规律后才批量补齐 30 个器件：ATmega328P-AU（C14877）、CH340C（C84681）、AMS1117-3.3（C2891839）、
Type-C-16P（C9900216560）、SS14（C9900014631）、16MHz 晶振（C2449895）、TS-1187A 复位键（C318884）、
0603 阻容、UNO R3 排针组（8/6/8/10 + 2×3 ICSP）。

## 4. 一条死路：画布 `create` 会卡死

按直觉先试"把器件摆到画布上"的接口（`SCH_PrimitiveComponent.create`，GUI 路径）。**180 秒超时，任务被挂死。**
处置顺序很重要：
1. 先查它有没有留下副作用（`getAll` 数器件/导线）——确认空跑，没有脏数据；
2. 再换路径，而不是删了重试。于是改走 **Source 写盘路径**（`sch_SourcePrimitive*`），它直接改源数据，不经过前端渲染。

这条后来变成了 playbook 的"画布路径在 CLI 下不可用"结论，也解释了为什么这次全程没有"拖拽"动作。

## 5. 一个必须先验证的假设：同名网络会不会跨组自动合并

整个画法都押在这一条上：若"两个互不相连的导线组取同一个网络名就能并成一个网络"，我就可以
**每根引脚引一根短桩、桩上写网名**，不必在全页画长线（长线是短路的高发区）。
探针：放 2 个 10k 电阻，各引 4 根桩，同名 `NA`/`NB` 各两组 → 读网表。
结果 `NA = [R1.2, R2.2]`，**确认跨组合并成立**。这才敢把 137 根桩线全部用"一桩一网名"画。

## 6. 符号几何普查：拿到"本体有多小"这个关键数

用 `lib_Symbol.getGeometry` 把 19 类符号的本体包围盒 + 每个引脚的相对坐标与所在边全部导出。
关键发现：**电阻本体只有 20×8**、电容 21×17、开关 31 高；而位号在上方、值在下方，各占约 12 单位。
这个数直接决定了后面的间距（§9 踩的正是它的坑）。

## 7. 离线布局 + 碰撞预检（第一版）

写 `scripts/build/uno_layout.py`：坐标表 → 生成每根桩线的绝对端点 → 查六类问题
（本体互压 / 桩线穿本体 / 共线重叠 / 端点压脚 / 端点重合 / 十字交叉）。
第一版报 **0 问题**，30 器件 137 桩线 38 网络。用 `uno_gen.py` 把计划固化成 A/B/C 三段可执行脚本。

## 8. 写盘与首轮验收

| 段 | 动作 | 结果 |
|---|---|---|
| A | 30 个器件 `SourcePrimitiveComponent.add` | 30/30 成功 |
| B | 137 根带网名桩线 `SourcePrimitiveWire.add` | 137/137 |
| C | 13 个未用引脚 `setNoConnect` + 网表 + DRC | 38 网络**逐键零差异**；DRC 报 `NETOBJECTONGRID` |

DRC 这一项看着像小事，实际上是判据问题：网名画在桩线中点，桩长 30 时中点落在 5 的单数倍上，不在 10 栅格点。
**判断：改桩长，不改判据。** 统一改 40（中点落 10 的整数倍）→ 清空旧线 → 重画 → DRC 归零。

## 9. 出图 → 发现文字叠压 → 发现预检有盲区

`renderRegion` 出整页 + 两个局部。结构、连接都对，但密集区的位号和值叠在一起（最典型是电阻的 `10kΩ` 与下方电容的位号 `C5` 撞在一起）。

第一反应是"预检为什么没报"，一查：**预检的六类检查里根本没有文字**。于是补三类
`LABEL_LABEL / LABEL_BODY / LABEL_WIRE`（位号带在上、值带在下，高 12、宽 `max(40, 本体宽+20)`）。
补完立刻在同一份坐标上报出多处叠压——**这才是真问题的数量，"0 问题"是模型缺项的假象**（事后写成 playbook P38）。

注意这里没有走"逐张截图肉眼找"的路：渲染一次要十几秒，且看不出边界；补一个可计算的判据只要一次。

## 10. 整页重排：间距 30 → 46

按"本体最高 31 + 上 12 + 下 12"把同列纵向间距改成 46，重排坐标后再跑预检 → 0 问题。
过程中手误把 R7 挪到 (610,80) 脱离 LED 串，读回坐标表时发现，改回 (450,70)。

接着要清空整页重建，这里连续踩空：

| 尝试 | 结果 |
|---|---|
| `sch_PrimitiveWire.remove(base, id)` | `remove is not a function`（该类没这方法） |
| `sch_PrimitiveWire.delete(base, id)` | `false`（签名只接 `primitiveIds`，首参传了 base 对象） |
| `sch_PrimitiveWire.delete(id)` | 仍是 `false` |

不再猜，回头读**已经跑通过的那个脚本**（`uno-r3-reset-wires.js`），发现它用的是
`sch_SourcePrimitiveWire.remove({ projectId, schematicName, pageName, primitiveId })`——换成这条就一路成功。
教训写进 P35：删图元只有 Source 路径有效，且 `getAll()` 必须无参调用（传 base 会得到"器件 0、导线对"的半对假象）。

## 11. 重建并证明"只是挪了位置"

A/B/C 重跑：30 器件、137 桩线、13 NC、38 网络、DRC 0。
然后把重排前的 `netMap` 与重排后逐键 diff：**38 网络 / 137 引脚连接，逐键差异 0**。
这一步是必须的——网络数相等不等于等价，成员引脚换了也还是 38 个网络。

## 12. 标题：从"看不见"到"看得见"到"压图"到"自动避让"

1. 写 9 条 `SourcePrimitiveText` → 渲染**看不见**；
2. 不猜渲染问题，先 `getAll` 确认文本图元存在、内容正确 → 说明是样式问题；
3. 查 `sch_PrimitiveText.modify` 支持 `textColor / fontSize / bold` → 批量设色设字号 → **可见**；
4. 可见之后立刻变成"压图"（压在器件、桩线、网上）；
5. 先手调 4 条坐标（主标题、③电源、⑤复位晶振、⑦排针），缓解但只治标；
6. 重排后仍然压，于是写 `uno_titles.py`：**复用同一套矩形/线段模型**，在"本体 + 位号值带 + 桩线"之外
   按"离参考器件最近"自动搜空位 → 8 条全部 `OK` → 渲染确认 0 压。

顺便把标题脚本改成"先删旧文本再写"，这样重跑不会叠加——**这一条容易被误读成"把标注去掉了"**，
实际是"删了再按新坐标补回"，最终图上 9 条标题都在。

## 13. 描述写不进：一个当场撞到的边界

想把验收数字补进工程描述，三次尝试全部 `false`（普通文本、带换行、清空），回读始终是旧文本；
连"同名改名"也 `false`。接口无 `remarks`、无 `error`、不抛异常——纯静默失败。
判断：**不是参数问题，是这条路本身不通**，于是停止重试，结论写成 P34：
阶段信息只能在 `createProject` 那一刻写进描述（§2 顺手做的那件事，此时成了唯一承载）。

## 14. 收尾验收

| 项 | 值 | 证据 |
|---|---|---|
| 器件 / 导线 / 文本 | 30 / 137 / 9 | `design/uno-verify2.json` |
| 网络 / 引脚连接 | 38 / 137 | 同上 |
| 网表逐键比对 | 0 差异 | `uno_verify_read.py` 导出的 `netMap` |
| 原理图 DRC | 0 项 | `sch_Drc.check` |
| 画面 | 整页 + 去耦区放大 | `uno-r3-schematic-final.png`、`uno-zoom2.png` |

## 15. 切换身份：以"审查者"复核这一轮

执行完不等于结束。按固定模式退到审查位，问五个问题：

| 审查问题 | 这轮的答案 |
|---|---|
| 结论站得住吗？ | 电气站得住（逐键 diff）；可读性站不住（只靠目视，没有判据） |
| 哪些是推断没实测？ | 文本锚点语义、行高系数、"框"类图元是否存在——全部标"未验证" |
| 方法集缺什么？ | 缺"从零建图"整条线（已补 `scripts/README.md` 的 build 段 + E17/E18） |
| 产物有什么副作用？ | 画布 `create` 超时一次（已确认无脏数据）；`delete` 试错 3 次（无副作用） |
| 留了什么给人？ | 三个可读性问题 + 四个待解决流程（E19~E22） |

---

## 16. 这次的三个"读懂"问题与它们的依赖关系

三条问题的共同点：**电气全对（38 网络零差异、DRC 0），问题全在"人和下一位 AI 看不懂"。**
详细现象与出处写在 `docs/pending-flows.md` 的 B-1/B-2/B-3，这里只记链条：

| 问题 | 直接后果 | 引出的流程 | 依赖 |
|---|---|---|---|
| 标题与电路重合 | 加标题反而更乱，最后只能"自动找空位"绕开 | E20 文字↔图形冲突检查 | 独立（E22 会用到） |
| 只有"桩线 + 网名"，没有元件间连线 | 看不出 R1 接在 CH340 的哪个脚 | E21 同网络多段合并为直观连线 | 依赖 E19（先把元件挪近） |
| 文本与元件、网络位置混乱，标签指不准 | 读者靠坐标远近猜归属 | E22 用框约束并整理 | 依赖 E19（框内批量移动） |

**链条**：E19（整块移动）是另外两条的地基 → E20/E22 解决"读图" → E21 才是真正的"布线"。所以顺序不是按编号走，
而是 E19 → E20 → E22 → E21。四条的详细待探究点写在 `docs/execution-plan.md`，状态一律"未开始 · 不自动执行"。

---

## 17. 下次接手的最短路径

1. 读 `AGENTS.md` → `docs/pending-flows.md`（问题现状）→ `docs/execution-plan.md` 的 E19~E22（要探究什么）；
2. 脚本入口在 `scripts/README.md` 的 `build/` 段：`uno_layout.py`（布局+预检）→ `uno_gen.py` → A/B/C → `uno-r3-verify.js`；
3. 出图只用 `renderRegion`；验收只认 `netMap` 逐键 diff + DRC；
4. 想动 E19 的话，先解决一个问题：**移动一组图元时，导线怎么跟**——目前已知它们互不隶属，只能 remove + add 重写。

---

## 18. 多图页第三版（L-044，2026-12-18）：簇位置、框铺满、页名

**当时在想什么**：v2 把 8 簇拆到 3 页后，框仍是「紧包围 + 34 内边距」的尺寸，页面上框外留白大片；用户要求 ① 优化簇位置 ② 框尽量占满页区 ③ 改图页名。

**依据**：v2 的 `design/uno-multipage-plan.json`（框仅围住簇）、`pre-layout3` 快照（34 线/9 件，随后重开读到项目 netMap 38/137）；`modifySchematicPageName` 在 v2 被记为不可用，但本页要改名必须先重试验证（结果推翻旧结论）。

**做了什么**：
- 离线：`scripts/build/uno_mp_layout_v3.py` 以 `[20,20,1150,760]` 为框外可用区、间距 30、min_clearance 24、标题栏保留 `[880,20,1150,180]` 重排 8 簇；生成 `uno-mv3-apply-p{1,2,3}.js`。
- 落盘：逐页跑 v3 apply（前端 delete/modify/Text/Rectangle/Wire.create + save）；三页名 `USB输入与串口` / `电源与复位指示` / `主控晶振排针`。
- 验收：`mp-reopen-verify.js` 关标签重开；`snapshot.js` 取 `after-layout3` 与 `pre-layout3` 逐键比 netMap；逐页 `check-coincide` / `wire-audit`；`render-region.js` 三页 PNG。

**拿到什么**：重开 9/34/2/3、11/24/3/4、13/79/3/4，DRC 0/0/0；netMap 38/137 逐键 0 diff（对 v2 也 0）；三页 coincide/wire-audit 全 0；P3 apply 当次 `wiresAfter=0/drc 7` 是已知异步延迟，重开后 79 线/DRC 0；页名在重开后 `pageList` 生效。

**因此下一步**：本轮执行 → 审查闭环结束。审查登记（不自动执行）：PDF 导出待 E11；`AGENTS.md`/`README.md` 状态数字待用户确认；P3 页名与页内标题措辞差异待用户定。

| 审查五问 | 回答 |
|---|---|
| 结论站得住吗？ | 每条都指向具体调用与返回：reopen JSON、after-layout3 快照、三页 coincide/wire-audit、三张渲染图 |
| 哪些是推断没实测？ | P3 改名调用单次返回值未落盘（未验证）；其余均为回读/重开实测 |
| 方法集缺什么？ | 旧结论「modifySchematicPageName 只对首图页生效」错误 → 已在 playbook P59 更正并记 L-044 |
| 产物有副作用吗？ | 临时探针脚本/中间 JSON 已清理；三次 apply 的失败残留为 0（moveErr/stubErr/rectErr/textErr 均空） |
| 留了什么给人？ | 复核路径：`scripts/README.md` 新增 v3 生成器/apply 行；余留 3 条写入 `pending-flows.md` B-3 尾部与 `execution-plan.md` E22 第三版 |

---

## 19. 多图页第四版（L-045/L-046，2026-12-18）：真实截图发现压标题栏 → 重排修复

**当时在想什么**：用户问「你截不了这种图吗」并贴出真实客户端画面；此前只用 `renderRegion` 渲染图，未见过红图框与右下标题栏。用户再要求「原理图修复一下」。

**依据**：`docs/log.md` L-045 记录的真实桌面截图 `design/shots/uno-mp-v3-p3-gui.png`；由像素换算标题栏外框 `x 561..1170 / y 0..190`（y 向上）；v3 计划中 c1/c4/c5/c8 落入该区。

**做了什么**：
- 离线：新增 `scripts/build/uno_mp_layout_v4.py`（KEEP=`[550,0,1170,200]`、min_clearance 20、显式 8 框、校验增加 BODY/CLUSTER_TITLE 不进 TB），0 issues → 生成 `uno-mv4-apply-p{1,2,3}.js`。
- 落盘：逐页 apply（删旧线/框 → modify 器件 → Text.modify → Rectangle.create → Wire.create → save），全部 0 错误。
- 验收：`mp-reopen-verify` 重开；`pre-layout4`→`after-layout4` netMap 逐键；逐页 coincide/wire-audit；`mp-verify` 对象 vs 真 TB；真实 GUI 三张截图做像素检查（切页用 `activateDocument`，各图重新定位 TB）。

**拿到什么**：重开 9/34/2/3、11/24/3/4、13/79/3/4，DRC 0/0/0；netMap 38/137 逐键 0 diff；逐页审计全 0；verify 中 TB 内 wires/comps/texts=0、labels minDist ≥121；截图 TB 内 orange/green 像素=0，框线距 TB 12/12/14 px。产物见 `design/uno-multipage-report-v4.md`。

**因此下一步**：本轮执行 → 审查闭环结束；余留（不自动执行）：PDF 导出待 E11、`AGENTS.md`/`README.md` 旧数字待用户确认、P3 页名/页内标题措辞是否统一由用户定。

| 审查五问 | 回答 |
|---|---|
| 结论站得住吗？ | 每条指向落盘数据：reopen/verify/coincide/wire-audit JSON、pre/after 快照逐键 0、三张真实 GUI 截图与像素计数 |
| 哪些是推断没实测？ | 无关键推断；P2 框内边距 20 为满足 10 栅格吸附的取舍（已由生成器与 verify 校验） |
| 方法集缺什么？ | 已回写 playbook P60：renderRegion 不含图框/标题栏、activateDocument 才能切可见页、各标签页画布平移不同导致像素坐标不可跨图复用 |
| 产物有副作用吗？ | 三页 apply 报错列表全空；临时探针/裁剪图/中间渲染 JSON 已清理；仅保留产物与证据 |
| 留了什么给人？ | `docs/pending-flows.md` B-3 第四版、`docs/execution-plan.md` E22 第四版、`scripts/README.md` 登记 v4 生成器/apply；余留 3 项待用户定 |

---

## 20. 明细表规范 + 第五版布局（L-047 / L-048，2026-12-18）

**当时在想什么**：用户要求「加个规范，每个图纸的明细表都隐藏掉，然后单独给明细表分配一个图页」，并贴出 P1/P2/P3 去掉明细表后的客户端截图确认「有用，去掉了；然后你再根据之前的要求调整一下」。

**依据**：
- `docs/log.md` L-045/L-046 与 P60：`renderRegion` 不画图框/明细表，标题栏实测在右下 `[561,0,1170,190]`（y 向上），必须用真实 GUI 截图验收。
- CLI 文档：`dmt_Schematic.modifySchematicPageTitleBlock(showTitleBlock?, titleBlockData?)`（beta，只对当前激活页生效）；`createSchematicPage(schUuid)`；`getSchematicPageInfo().showTitleBlock`。
- 回读三页状态：P1/P2 `true`（`Drawing-Symbol_A4`），P3 `false` 但图框 `Sheet-Symbol_A4` 且画面仍画表（历史遗留不一致）。

**做了什么**：
- 存 `pre-tbsplit` 快照；逐页 `activateDocument` + `modifySchematicPageTitleBlock(false)` + `save()`；P3 再调一次后消失；三页回读 `showTitleBlock=false`。
- `createSchematicPage` 得 P4 `0fd386047b36706a`（默认名 `P1`）；`modifySchematicPageName` 在标签页开着时 8+ 次返回 false → 查 P59 与文档示例后改为先 `closeDocument` 关闭其标签页，改名立即成功并持久化；`showTitleBlock=true`，`sch_PrimitiveText.create` 写页眉/说明。
- 新建 `scripts/build/uno_mp_layout_v5.py`（v4 派生：`KEEP=None`，8 框显式铺满 `[20,20]-[1150,760]`，间距 30），`issues 0`；生成 `uno-mv5-apply-p{1,2,3}.js`（补 `activateDocument` + 当前页 uuid 断言）。
- 首轮 P1 apply 用旧 `uno-mp-state-v4base.json` 的过期矩形 id → `rectDel=false`，P1 残留 2 旧框 + 2 新框 = 4；由 `uno-multipage-v4-verify.json` 重建 `uno-mp-state-v5base.json`，并把当前 4 个 rect id 全列入 `DEL_RECTS` 重跑 P1 修复（`rectDel=true/rectsAfterDel=0/rectsAfter=2`）；P2/P3 用新状态一次通过。
- 把 P4 加入 `mp-verify.js` / `mp-reopen-verify.js` 的 `PAGES`；新增 `scripts/audit/gui-shot.py` 做四页真实截图。

**拿到什么**：
- 规范落地：三页 `showTitleBlock=false`，仅 P4 `true`；P4 重开复核 name=项目明细表、`@Page Name/No/Count=项目明细表/4/4`、comps 1（图框）/wires 0/rects 0/texts 2/DRC 0。
- v5 参数与结果：覆盖率 97.3/94.7/94.6%，minClear 100/20/40；P1 c2 y-90、P2 c5 y-90、P3 c8 x+300；apply moved 8/10/12、stubs 34/24/79、rects 2/3/3、texts 3/4/4、报错列表全空（P3 当次 wiresAfter=0/drcN=7 为延迟，重开 79/DRC 0）。
- 四页关闭重开：9/34/2/3、11/24/3/4、13/79/3/4、1/0/0/2，DRC 全 0，页序/页名正确；`pre-layout5`→`after-layout5` `netMap` 38 网/137 连接逐键 0 diff（对 after-layout4 也 0）；逐页 coincident/wire-audit 全 0。
- 真实截图：`shots/uno-mp-v5-p{1,2,3,4}-gui.png`；P1~P3 右下无表格、框贴版心；P4 仅明细表。
- 报告/文档：`design/uno-multipage-report-v5.md`；规范写入 `AGENTS.md` 硬约束 13；playbook P61；E22 第五版 / B-3 / `scripts/README.md`。

**因此下一步**：本轮执行→审查闭环完成；余留（不自动执行）：PDF 导出待 E11、`AGENTS.md`/`README.md` 旧状态表是否更新、P4 的绘制/审核/Part Number 字段待用户提供内容。

| 审查五问 | 回答 |
|---|---|
| 结论站得住吗？ | 每条指向落盘调用/回读：`uno-multipage-v5-reopen.json`（四页重开）、`uno-multipage-v5-p4-reopen.json`（P4 明细表字段）、`pre/after-layout5` 快照逐键 0、逐页 coincide/wire-audit JSON、`uno-mvp5-p{1..4}-open.json`、四张真实 GUI 截图 |
| 哪些推断没实测？ | 「P3 历史状态不一致源于旧 v2/v3 流程的 `Sheet-Symbol_A4`」只做了现象观察，根因未追（标注未验证）；其余（开关回读、改名条件、导入/落盘、重开）均实测 |
| 方法集缺什么？ | 已回写 playbook P61（modifySchematicPageTitleBlock 仅激活页生效；新页改名必须先关标签页；隐藏明细表后 KEEP=None；`DEL_RECTS` 必须用当前页实际 id；gui-shot.py；四页验收） |
| 产物有副作用吗？ | 首轮 P1 重复框已删除并重跑验证（最终 reopen rects 2/3/3、P4 0）；四页 apply 的 moveErr/stubErr/rectErr/textErr 全空；临时探针/中间 JSON/`_*.png` 已清理；P4 标签保持打开 |
| 留了什么给人？ | `docs/pending-flows.md` B-3 第五版、`docs/execution-plan.md` E22 第五版、`scripts/README.md` v5/p4/gui-shot 行、`AGENTS.md` 硬约束 13；余留 3 项待用户定 |


## 21. E21 第一版 route-v1：同网络从「桩+网名」改成真实正交走线（L-050，2026-12-19）

**当时在想什么**：用户提出 E21「同网络多段合并为直观连线」——现在 137 根短桩靠同名标签暗示连接，读图要来回找同名网。第一版先做「簇内同网 ≥2 引脚」改成真实折线；本簇只出现 1 个引脚的网仍保留 60 长桩+网名；跨簇仍靠网名。

**依据**：v5 布局（`uno-multipage-plan-v5.json`）+ 器件几何普查 `uno-probeD.json`；硬约束 P29/P30/P31（一网一线、modify 不可拼线、全直角）、P53（禁止引脚/标签坐标重合）。

**做了什么**：写离线布线生成器 `scripts/build/uno_route_layout.py`（框内缩 5、5 栅格、不穿本体/文字带/异网引脚、异网仅中段直线穿越、同网允许 T 接）→ `design/uno-route-plan-v1.json`；`uno_route_validate.py` 校验；`uno_route_label_plan.py` 每组留 1 个可见标签 → `design/uno-route-label-plan-v1.json`；`uno_route_apply_gen.py` 生成 `uno-route-apply-p{1,2,3}.js`。逐页应用：`design/uno-route-p1-apply.json`、`uno-route-p2-apply.json`。

**拿到什么**：
- P1：created 18 / keptCreated 7 / keptErr [] / routeErr [] / wiresBefore 16 → wireDel true → wiresAfterDel 0 → wiresAfter 16 / expected 25 / drcN 0 / save true（63924 ms）。
- P2：created 11 / keptCreated 5 / wiresBefore 24 → wireDel true → wiresAfterDel 0 → wiresAfter 13 / expected 16 / drcN 0 / save true（22948 ms）。
- P3：脚本已生成，**未执行**（仍 v5 的 79 线）。
- 读数：create 次数（25 / 16）> wiresAfter（16 / 13）——同网相连的多次 create 被 EDA 合并成一个多段 wire 图元（`wire-label-probe.json`、`_probe-wirelabel.json` 同现象）。**导线数不能按 create 次数对账，等价性看 netMap 逐键**（38 网 / 137 连接 0 diff）。

**因此下一步**：P3 未走 route-v1；随后用户要求「以核心元件为主体」重排 → v6（§22）只覆盖了 P1。

| 审查五问 | 回答 |
|---|---|
| 结论站得住吗？ | 落盘数据来自 `uno-route-p1-apply.json` / `uno-route-p2-apply.json`；DRC 0 / save true 为当次回读；netMap 0 diff 由 `_netmap_v6.txt` vs `after-layout5` 重算确认 |
| 哪些推断没实测？ | 「create 次数 > wiresAfter 因同网并入同一 wire 图元」有 `_probe-wirelabel.json` 实测支撑（同 primitiveId、line 2 段）；未逐 wire 核对 P1 的 16 根与 create 的对应关系 |
| 方法集缺什么？ | 已回写 playbook P62/P63（同网多次 create 叠加 Name；一次 create 传完整折线；netflag；属性 delete 非 Promise）；scripts/README 增 route-v1/v6 段 |
| 产物有副作用吗？ | P1/P2 报错列表全空；P1 随后被 v6 覆盖（见 §22），P2 保持 route-v1 状态；探针页已清理 |
| 留了什么给人？ | `docs/log.md` L-050；`execution-plan.md` E21 第一版；`pending-flows.md` B-2 进展；`scripts/README.md` route-v1 表；本 §21 |

## 22. v6「核心元件为主体」只应用了 P1 → 10 条 ONENETNAME；v7 返工设计中（L-051 ~ L-053，2026-12-19）

**当时在想什么**：用户要求「以核心元件为主体，其他元件的位置要放在核心元件引脚那一侧（引脚朝左，对应要连的元件就在左边）；布线前先考虑元件摆放位置」。v5 的簇内摆放是围绕簇中心，不是围绕核心元件引脚方向。先做 v6 离线重排 + 重新走线，再应用。

**依据**：v5 位置 + `uno-probeD.json`；L-049 视觉读图已启用（`read_image` 可用），可目视复核。

**做了什么**：
- `uno_reflow_v6.py`（263 行）→ `design/uno-layout-v6-positions.json`（26 位号新 x/y/rot，10 倍数）+ `design/uno-mp-geom-v6-virtual.json`。
- `uno_route_layout_v6.py` → `design/uno-route-plan-v6.json`；`uno_route_validate_v6.py` → `design/_v6_validate.txt`：**issues 0、crossings 40**（P1 c1 15 / c2 1；P2 c3 1；P3 c7 2 / c8 21）。
- `uno_route_apply_gen_v6.py` → `uno-v6-apply-p{1,2,3}.js`；**只执行了 P1**（`design/apply-v6-p1.json`）。
- 探针（P4 页，做完清理）：netflag `Ground`/`Power`、`Wire.create` 带/不带 net、同网再建、T 接、`Attribute.modify` 挪标签、`Attribute.delete`（`_probe-netflag*.json`、`_probe-wirelabel*.json`、`_probe-label-move.json`）。

**拿到什么**：
- P1 应用：moved 8 / moveErr [] / created 18 / keptCreated 7 / keptErr [] / routeErr [] / wiresBefore 6 → wireDel true → wiresAfterDel 1 → wiresAfter 16 / expected 25 / **drcN 10 全 warn:ONENETNAME** / save true（36984 ms）。
- 电气：`design/_netmap_v6.txt`（38 网 / 137 连接）vs `after-layout5.json` `netMap` **逐键 0 diff**。
- DRC 10 条全在 P1：DTR、+5V×2、CC1、CC2、GND×2、USB_DN、USB_DP、CH_V3；`raw.net` 形如 `DTR、DTR`。
- 根因定位（`_state_p1_now.json`）：P1 16 wire / 34 label；**10 根 wire 各挂 2 个同名 Name 属性**（同父同坐标同旋转），与 10 条 ONENETNAME 一一对应；其余 6 根各 1 个 Name。
- 探针：同网二次 create 并入同一 primitiveId、ONENETNAME 10→11；一次 create 多段折线 = 1 wire + 1 Name；无 net create → wire.net '' 但带空值 Name；netflag 不给无 net 导线定网；挪标签不能去重。
- 未查明（**未验证**）：+5V/CC1/CC2/CH_V3 仅 1 次 create 也双 Name；DTR kept 桩 nseg 1 双 Name；`wiresBefore 6` 与 `wiresAfterDel 1` 异常。
- 目视（L-049，`shots/v6_p1_after_apply.png`）：c1 仍乱、标签压引脚名；c2 较整齐但 C1 的 CH_V3 竖线跨 GND 横线、C6 的 GND 回线绕 U2 上方。
- 用户新规范（v7，L-053）：重排 P1 c2 / P2 c3~c5 / P3 c6~c8（J1 簇由用户专门指导）；电源/地用 netflag；同簇同轴直连；跨簇 stub+Name；无交叉、标签不压字；验收 DRC 0 + netMap 0 diff + 重开。**v7 未落盘**：只有分析脚本 `_v7_analyze.py`，无 plan/脚本；工程未再改动。

**因此下一步**：① 登记 E23 / B-4（ONENETNAME 双 Name 根因与消除，未开始 · 不自动执行）；② v7 按用户新规范推进（用户选定后再做）；③ 文档已同步到 12-19 02:40 状态。

| 审查五问 | 回答 |
|---|---|
| 结论站得住吗？ | P1 应用数据来自 `apply-v6-p1.json`；10 条 DRC 来自 `_drc_now.json`（02:28:31）；双 Name 来自 `_state_p1_now.json`（02:08）；netMap 0 diff 为脚本重算；探针结论各有 JSON 文件 |
| 哪些推断没实测？ | 双 Name 的「第二来源」未查明（+5V/CC1/CC2/CH_V3 仅 1 次 create 也双 Name；DTR kept 桩 nseg 1 双 Name）；`wiresBefore 6` 与 `wiresAfterDel 1` 异常未解释；P1 当前画面判断来自 L-049 目视（定性） |
| 方法集缺什么？ | 已回写 P62（ONENETNAME 双 Name）、P63（前端写入语义探针）、P64（视觉读图）；scripts/README 增 v6/探针表；`pending-flows.md` B-4、`execution-plan.md` E23 |
| 产物有副作用吗？ | 探针都在 P4 页做并已清理（`_cleanup-p4-netflag.json`）；P1 当前处于 v6 + DRC 10 的中间状态（未验收）；P2 route-v1（13 线 DRC 0）、P3 v5（79 线 DRC 0） |
| 留了什么给人？ | `docs/log.md` L-051~L-053；`execution-plan.md` E22 第六版 / E21 进展 / E23；`pending-flows.md` B-2/B-3 进展 + B-4；playbook P62~P64；`scripts/README.md`；本 §22 |

---

## §23 · 2026-12-19 · P1 USB 簇 v8（身份 2 执行 → 被叫停 → 身份 1/2 审查回写，L-055）

### 23.1 因果链

| 当时在想什么 | 依据 | 做了什么 | 拿到什么 | 因此下一步 |
|---|---|---|---|---|
| 用户要求：元件对齐 J1 引脚（R1→DP1/DP2 对齐 DP1，其余类推）；GND 上侧相连、下侧相连、上下分开 | 用户 m00016；`render_page.py` 渲染图 | 读 J1 脚表：DP1 A6 y390 / DN1 A7 y380 / CC1 A5 y410 / CC2 B5 y350 / DP2 B6 / DN2 B7 / VBUS A4B9+B4A9 / GND 上 1,4,A1B12、下 B1A12,2,3 | 确定 4 电阻落点与「同网第二脚用标签 stub」方案 | 先 snapshot 存基线 |
| 任何写前必须留基线 | AGENTS 核心动作 | `snapshot.js` → `design/uno-v8-pre-audit.json` | wire 16 / seg 110 / comp 30 / net 38 / 连接 137；crossing diff 30；midCross 20；其余 0 | 开始改 |
| 一次把电阻挪好、线补全 | 上面的脚表 | `uno-v8-apply-p1.js`：删 8 根旧线，R1~R4 modify 到新位（rotation 180），create 12 根新线 | 漏了 4 根 stub（DP2/DN2/VBUS×2）→ DRC 5 项 CHECKFLOATPIN | 补 stub |
| 补 stub | DRC 报的脚名 | `fix.js` create 4 根 stub | DRC 剩 4 条 ONENETNAME（DTR/+5V/CH_V3/GND 各双 Name） | 清重复 Name |
| 删重复 Name 就行 | P62 | `Attribute.delete` 单 id → false；`valueVisible=false` 不消 DRC | 删不掉 | 改为 remove + add 重建 |
| 重建该线 | P62 | `fix2/fix3` 重建 DTR/+5V/CH_V3/GND，segs 传了**扁平数组** | 回读 line 逐段反序、`getState_Line` 锯齿、wire-audit 误报 crossing | 改嵌套线段数组 |
| 用正确格式重建 | 回读 line 发现反序 | `fix4`：+5V/CH_V3/GND 以 `[[x1,y1,x2,y2],…]` 重建 | DRC 0（`drcN 0`）；GND 线在 (675..815,415) 来回折 3 次 | 修回折 |
| 回折来自共线相邻段合并反排 | 回读 line | `fix5`：GND 重建为无共线相邻段的最小链 `fdc31024fc6eec5c`（7 段），Name 移 (745,415) | DRC 0（fix5 JSON drcN 0）；wire 24 / seg 56 / net 39 / 连接 137 | 处理属性文字压线 |
| 文字跟随偏移固定，压线可算 | Designator (cx−10,cy+5)、Name (cx−10,cy−15) | `fix6`：R1.Name→(103,372)、R2.Designator→(162,364)、R2.Name→(190,364)；save true | 只改了属性位置，**之后未重渲染、未重跑 DRC** | 用户 m00541/m00542 叫停 |
| 叫停后：先把错误落成规则 | 用户要求「停止之前的任务；把反思写到 agentmd 里面，然后把工作区完整读一遍」 | AGENTS.md 末尾写 §7（七.1 错误事实 / 七.2 R1~R6 / 七.3 一句话）；通读 docs、scripts/README、.workbuddy、design 报告 | 见 §23.2 五问 | 用户 m00680「可以」→ 回写 L-055 / P66 / E24 / B-5 / 本 §23 |

### 23.2 审查五问（身份 1/2 审查段）

| 问 | 答 |
|---|---|
| 结论站得住吗？ | 落点/网络数字来自 `design/uno-v8-pre-audit.json`、`uno-v8-after-audit.json`（03:54:55，fix6 后）、`uno-v8-after-coincide.json`：24 wire / 56 seg / 39 net / 137 连接；GND 29→26、USB_GND=[J1.2,J1.3,J1.B1A12]、其余 36 网不变；overlap/tJunction/endpoint/labels/diffPairShort 0；crossing diff 1（CH_V3×GND@(745,415) 无节点）；pins.midCross 3（同网 GND 线在 U2.1 脚 (815,415) 折点）；coincide pin 44/label 24 全 0。DRC 0 来自 fix4/fix5 的 JSON（`drcN 0`） |
| 哪些是推断没实测？ | ① fix6 后**未重渲染**（最后一张 `design/shots/uno-v8-p1-usb.png` 是 fix6 前 03:52 的）→ 属性压线是否已消仅按坐标推算；② fix6 后**未重跑 DRC**（只移文字属性，不改网络，推断仍 0）；③ 「同网 stub 并入」按 netMap 成员判断，已实测 |
| 方法集缺什么？ | 已回写 playbook **P66**（segs 必须嵌套数组 / 反向 line / 重复 Name 删不掉→重建 / 共线相邻段回折→最小链 / 文字跟随偏移 / 文本度量 / 引脚对齐看 y 行 / 验收读数）；L-055 在 `docs/log.md`；`execution-plan.md` E24；`pending-flows.md` B-5；AGENTS.md §7 R1~R6 |
| 产物有副作用吗？ | 工程处于 v8 中间态（未验收收口）：P1 J1 簇已改，其余簇仍 v6；`design/_v8_*.js/.py/.json`、`design/_b4*.txt`、`design/shots/_v8_*.png` 草稿未清理（git 未跟踪 110 项）；写入链拆成 apply + fix1~fix6 共 7 个脚本（违反 R2），待合并 |
| 留了什么给人？ | `docs/log.md` L-055；`docs/cli-playbook.md` P66；`docs/execution-plan.md` E24 行 + §6 进展；`docs/pending-flows.md` B-5（§F）；`AGENTS.md` §7；本 §23。**未做（不自动执行）**：fix6 后重渲染目检、重跑 DRC、合并 7 个 apply 脚本、清理草稿、更新 AGENTS/README 状态表 → E24 未开始 |

---

## 24. 2026-12-19 UNO R3 P1 U2(CH340C) 簇 v9（L-056，E25）—— 执行段（身份 2）+ 审查段（身份 1）

### 24.1 因果链

| 当时在想什么 | 依据 | 做了什么 | 拿到什么 | 因此下一步 |
|---|---|---|---|---|
| 用户（m00753，延续 USB 部分）：C1/C6 对齐 U2 引脚；电容负端与 U2.1 用独立 Ground 符号，不用普通文本标签；同网标签不交叉 | 用户指令；`render_page.py` 渲染 U2 簇 | 读 U2 脚表：V3=pin4 (815,385)、GND=pin1 (815,415)、VCC=pin16 (815,415 右侧)；C1 pin1/pin2、C6 pin1/pin2 实测 | C1/C6 原在 U2 左下/右上但 pin 未对齐；U2.1/U2.16 线、CH_V3/+5V 旧线走向不清 | 先存基线 |
| 写前必留基线 | AGENTS 核心动作 | `snapshot.js` / wire-audit → `design/uno-v9-pre-audit.json` | wire 24 / seg 56 / comp 30 / net 39 / 连接 137 | 规划落点 |
| 电容要横放、pin 对齐 U2 脚所在行 | pin 坐标（C1 水平、rot 180，pin1 右 / pin2 左） | C1→(680,385)：pin1(700,385) 对 U2.4 y385；C6→(1000,415)：pin1(980,415) 对 U2.16 y415 | pin 对齐；中间旧线（fdc31024…/18ae329a…/4a3dcdbb…）仍按旧位置 | 删旧线建新线 |
| 接地不能用普通文本标签，也不能让 netflag pin 与器件 pin 重合（硬约束 11） | AGENTS §四.11 | 每处接地用 20 单位短线 + 独立 Ground 符号：C1.pin2→(640,385)、C6.pin2→(1040,415)、U2.1→(740,415)；`createNetFlag('Ground','GND',x,y,0,false)` | 3 个 netflag（5d4e69ec…/6c98fee6…/ffd8ea8f…），pin 落在短线端点 | 隐藏短线 Name |
| GND 短线若带可见 Name 会与符号文字重复 | P62（valueVisible 对 ONENETNAME 无效，但对单 Name 显示有效） | 3 根 GND 线 Name `valueVisible:false` | 回读 vis=False，wire.net 仍 GND，DRC 0 | 挪标签/文字 |
| 新线 Name 自动锚点在首段中点，可能压字 | 渲染图 | CH_V3.Name→(704,385)、+5V.Name→(930,415)；C1/C6 位号值文字随移 | 首次渲染 CH_V3 与 GND 文字叠成 "CH_V3GND" | 改 CH_V3 Name 到 (704,385) |
| 脚本要能复跑 | AGENTS R2 | `uno-v9-apply-p1.js` 改幂等（按 net+line 复用线、按 netflag+net+xy 复用符号、接受 24/21/26 线三态） | 重跑 create 全 'exists'，只移属性；save true，DRC 0 | 重新验收 |
| 验收 | AGENTS 五步 | wire-audit + check-coincide + netMap 逐键 diff + renderRegion | wire 26 / seg 38 / comp 30 / net 39 / 连接 137；overlap/tJunction/endpoint/crossing/midCross/diffPairShort 全 0；labels dangling 0；netMap 0 diff；coincide ok；DRC 0 | 目检渲染 |
| 粗框误报要分清 | P67 | 看 labels.rows[2] 与渲染图 | rectHit 1 是 ±9×±6 粗框碰 CH_V3 线，实际文字离线 2.6，渲染无重叠 | 记 pending B-6 / E20，不改 |

### 24.2 审查五问（身份 1）

| 问 | 答 |
|---|---|
| 结论站得住吗？ | 落点/网络数字来自 `design/uno-v9-pre-audit.json`、`uno-v9-after-audit.json`、`uno-v9-after-coincide.json`、`uno-v9-apply-p1.json`：wire 26 / seg 38 / comp 30 / net 39 / 连接 137；netMap 逐键 0 diff；DRC 0（apply JSON `drcN 0`）；check-coincide ok；渲染图 `design/shots/uno-v9-after-u2.png`、`uno-v9-after-usb.png`、`uno-v9-after-full.png` 目检通过（renderRegion）。 |
| 哪些是推断没实测？ | ① GND 文字实际范围 y387.6..392.4 由渲染像素量得（非 API 字段）；② 3 个 Ground 符号与短线、器件引脚均不重合：由坐标与 check-coincide 0 支撑；③ 「CH_V3 与 GND 文字分开」由渲染目检支撑；④ 其它页/其它簇未动（只对 P1 操作）——netMap 全页 0 diff 已覆盖。 |
| 方法集缺什么？ | 已回写 playbook **P67**（netflag 几何/文字中心/隐藏 Name/短线接地/粗框误报/幂等脚本）；L-056 在 `docs/log.md`；`execution-plan.md` E25 行 + §7；`pending-flows.md` B-6。 |
| 产物有副作用吗？ | `design/_tmp/v9_*` 草稿未清理（R4）；E24 的 v8 脚本合并/`_v8_*` 草稿清理仍未做；README 状态表未更新。工程本身：wire 24→26、seg 56→38（旧线 3 根多段被 5 根单段取代），netMap 逐键不变，DRC 0。 |
| 留了什么给人？ | L-056、P67、E25/§7、B-6、本 §24；未做项明确登记为不自动执行（草稿清理、v8 脚本合并、README 状态表）。 |

---

## 25. 2026-12-19 规范落地：网络标签对齐 + 特殊网络 netflag 符号（L-057，硬约束 14/15）

### 25.1 因果链

| 当时在想什么 | 依据 | 做了什么 | 拿到什么 | 因此下一步 |
|---|---|---|---|---|
| 用户问：当前规范里有没有「网络标签对齐」和「特殊网络标签用图中符号」（截图：VCC(V)/+5V/地(G)/模拟地(A)/保护地(P)） | 用户消息 + 截图 | 通读 AGENTS.md 硬约束 1~13、playbook P45/P52/P53/P61/P63/P67、execution-plan、pending-flows、eda-cli-map | 两条都不在硬约束里：对齐只有 B4 判据与 L-030 历史成列；netflag 只有 L-053 口头规范「电源/地用 netflag（Ground/Power）」、L-056 局部要求、P63/P67 仅 `Ground`/`Power` 实测 | 如实回答「没有成文，只有零散判据/局部记录」，列缺口 |
| 用户：切到 Work 模式，把这两条补成正式条款 | 用户指令 | 先用 `lceda-pro doc api --class-name ESCH_SourcePrimitiveComponentNetFlagType` 查类型枚举；再改 AGENTS.md、playbook、execution-plan、pending-flows、log、build-journal | 枚举 4 值 `Power/Ground/AnalogGround/ProtectGround` 与 rot0 朝向说明；5 菜单项映射完成（VCC(V)、+5V → Power；地 → Ground；模拟地 → AnalogGround；保护地 → ProtectGround） | 写入条文并标清实测/未实测 |
| 条文必须能验收、不虚构 | AGENTS 硬约束 3（不得虚构 API） | 对齐条文沿用已有判据（B4 + wire-audit labels + renderRegion），成列参数取 L-030 实测（同 x、间距 10）；netflag 条文区分已实测（Power/Ground，P63/P67）与仅枚举确认（AnalogGround/ProtectGround/VCC 网名） | 硬约束 14/15 + P68 + §8 + B-7/E26 登记 | 收尾审查 |

### 25.2 审查五问（身份 1）

| 问 | 答 |
|---|---|
| 结论站得住吗？ | 条文引用的数字/调用均有出处：对齐判据 B4（`scripts/audit/blind-check.py`）、成列样例（L-030：`x=815`, y 340/350/360/370，间距 10）；netflag 枚举（本次 `lceda-pro doc api --class-name ESCH_SourcePrimitiveComponentNetFlagType` 返回 4 值及朝向说明）；写入实测（P63/P67）；菜单项（用户截图）。条文本身的合宪性由用户指令授权（「补成正式条款」）。 |
| 哪些是推断没实测？ | ① `AnalogGround`/`ProtectGround` 的写入返回值、rot0 几何、文字中心、删除清理——仅枚举确认，**未实测**（已在硬约束 15 / P68 标「未实测」并登记 B-7/E26）；② `Power` 网名 `VCC` 未单独测；③ 约束 14 说「其余页未统一重排」是对存量未核查的保守表述（未验证）；④ 「直线坐标相等=共列」是定义，非实测。 |
| 方法集缺什么？ | 已回写 playbook **P68**（条文一/二表 + 佐证来源 + 实测状态列）；L-057 在 `docs/log.md`；`execution-plan.md` E26 行 + §8；`pending-flows.md` B-7；AGENTS.md 硬约束 14/15。 |
| 产物有副作用吗？ | 本轮仅改 Markdown（AGENTS.md、cli-playbook.md、execution-plan.md、pending-flows.md、log.md、build-journal §25），未开会话、未调用写工程接口，工程数据零改动；无临时文件产生。 |
| 留了什么给人？ | 未实测项（AnalogGround/ProtectGround/VCC）登记 B-7 → E26「未开始 · 不自动执行」；对齐硬判据缺口并入 E20；存量页未按约束 14 重排已写明「不追溯、v7 统一对齐」。 |

---

## 26. 2026-12-19 UNO R3 P1 USB 部分优化（L-058，身份 2 执行段 + 身份 1 审查段）

### 26.1 因果链

| 当时在想什么 | 依据 | 做了什么 | 拿到什么 | 因此下一步 |
|---|---|---|---|---|
| 用户「对USB部分进行优化」+ 补充「C6 仍要连到 VCC 引脚，只是 +5V 标签共享；A1B12 和 1/4 引脚同理，共享同一个 GND 标签」 | 硬约束 14/15（L-057）；14 条对齐/符号规范 | 先存写前快照 `pre-usb-opt`（wire 26 / net 39 / 137 连接 / DRC 0） | 基线确定 | 按约束 14/15 改 P1 |
| 首轮把每个 GND/+5V 脚各接一个 20 短线 + 独立符号，并整理 J1 左侧两列与 U2 侧 x=785 列 | 约束 15 写法 + 约束 14 等距 10；B2/B4 检查 | `uno-usb-opt-apply-p1.js`：删 7 旧线、建 9 短线 + 9 符号、移 10 标签、R4.Name 下移 2 | wire 28 / comp 21 / DRC 0 / save true；netMap 对 pre 0 diff | 跑验收 |
| 验收时怀疑图形冲突 | 约束 15 验收含 coincide 0 + 渲染 | check-coincide 报 GND_R4 Name 与 +5V 文字重合 (170,350)；wire-audit labels 新增 3 处 diffNetRectHits；zoomA 渲染见 R3 GND 字夹在两条线间、R4 GND/+5V 符号拥挤 | 3 个真实布局冲突，电气未变（netMap 0 diff） | 改布局 |
| 用户补充要求：C6—VCC 直连仅共享 +5V 标签；J1 的 A1B12/pin1/pin4 相连共享 GND 标签 | 用户消息 | `uno-usb-opt-fix2-p1.js`：删旧桩建直连/三脚线 + 每网保留 1 个符号；R3 转 rot180、R4 L 线+符号、B4A9 符号左移 | wire 25 / comp 18，但 **DRC 6**：ONENETNAME×2 + NETOBJECTONGRID×4；R3 线 net 空；getAll.line 出现斜线段 | 不能当作完成；查 API |
| 为什么同网多线触发 ONENETNAME / 线形乱 | `doc api --class-name SCH_PrimitiveWire`：WIRE 组连通分量 + LINE 子记录；`net` 是追加候选名；T/分支要多次 create（拆段须分次） | 读文档 + 写 `_probe_branch.js`：g1 传 net 有 1 个 Name；g2 不带 net 并入同 id 不新增 Name；g3 再传 net 变 2 个 Name；并确认源 `LINE` 记录是真几何、`getAll().line` 序列化分支组有伪斜线 | 结论：同组首段传 net，后续段不传 net；坐标 5 网格；几何审计改用源 LINE | 重建 fix3 |
| 终态重建 | 上述结论 + 探针 | `uno-usb-opt-fix3-p1.js`：按 5 网格重建 R3/R4/B4A9 单线，VCC/C6 用 W1(net)+W2(无 net) 同组共享 1 个 Power(955,415)，J1 GND 用 A(net)+B+C 同组共享 1 个 Ground(390,480)；清离网符号；隐藏 7 线 Name | wire 25 / 真实 LINE 34 / comp 18 / DRC 0 / save true；emptyNetWires []；VCC 组 `3abcf0303c30916b`、GND 组 `ddfa5755c3de6511` 各仅 1 Name | 全量复验 |
| 验收工具也需可信 | AGENTS 五步 + 新发现 line 伪值 | 新写 `audit/wire-graph-audit.js` 读源 LINE 建图审计；跑 snapshot/check-coincide/blind-check/wire-audit/renderRegion | graph：wires25/lines34/groups25，overlap/tJunction/endpoint/crossing 全 0、multiNetGroups []、pins midContacts 0；netMap 0 diff；coincide ok；blind 仅 9 条 netflag B1 伪影；旧 wire-audit midCross 8 全在 2 分支组（伪值）；渲染 5 张目检通过 | 回写文档/清理 |

### 26.2 审查五问（身份 1）

| 问 | 答 |
|---|---|
| 结论站得住吗？ | 终态数字来自 `design/uno-usb-opt-fix3-p1.json`（DRC 0/save true）、`design/snapshots/after-usb-opt2.json`（wire25/net39/conn137/DRC0）、`design/uno-usb-opt2-after-graph.json`（lines34，几何全 0）、`design/uno-usb-opt2-after-coincide.json`（ok pin53/label34）、`design/uno-usb-opt2-after-audit.json`（netMap 0 diff，midCross 8 已定位为伪值）、`design/shots/uno-usb-opt-after-*.png`（renderRegion 目检）。`netMap` 对 `pre-usb-opt` 逐键 0 diff。 |
| 哪些是推断没实测？ | ① 所有结论均有调用结果或渲染/源数据支撑，无「仅推断」项；② 旧 wire-audit 的 midCross 8 为 `getAll().line` 伪斜线所致已用源 LINE 证实（非缺陷，但旧工具口径缺口登记 B-8/E27）；③ 渲染目检为「无可见压字」的人工判断，非自动像素量化（`analyze-overlap.py` 未跑）；④ E26 未测（AnalogGround/ProtectGround/VCC）本轮未涉及。 |
| 方法集缺什么？ | 已回写 playbook **P69**（分支 WIRE 组 create 语义、真 LINE 读取、5 网格、Ground rot180 文字中心、验收口径）；`docs/log.md` L-058；`execution-plan.md` 新增 **E27** + §9；`pending-flows.md` 新增 **B-8**；`scripts/README.md` 登记 4 个新脚本。 |
| 产物有副作用吗？ | 只动 P1：wire 26→25（分支共享网合并入同组：原多根独立线并为 5 个组，真实 LINE 34），comp 12→18（9 个 netflag 替换掉原有 3 个 Ground + 新增共享组符号，最终 6×Ground+3×Power；以快照 componentCount=18 为准），netMap 39/137 不变，DRC 0，save true；失败中间态 fix2 已由 fix3 覆盖（DRC6→0、emptyNetWires []）。临时文件 `design/_tmp/usbopt*`/`_probe_*` 已按 R4 清理；未合并 v8 脚本、未动其他页。 |
| 留了什么给人？ | 新脚本 `scripts/build/uno-usb-opt-apply-p1.js`（首轮）、`uno-usb-opt-fix2-p1.js`（失败留证）、`uno-usb-opt-fix3-p1.js`（终态）、`scripts/audit/wire-graph-audit.js`；证据 JSON/截图齐备；E27（旧 wire-audit 适配分支组）与 E26 登记为「未开始 · 不自动执行」。 |

---

## 27. 2026-12-19 复用脚本/规范沉淀 + USB-C 特化布线总结（L-059，身份 1）

### 27.1 因果链

| 当时在想什么 | 依据 | 做了什么 | 拿到什么 | 因此下一步 |
|---|---|---|---|---|
| 用户：「把上面过程中以后会重复出现的操作总结成对应的经验和脚本，以及规范来达到本次的效果；对 USB 元件的特化布线操作也进行总结」 | L-055~L-058 三轮实操；`scripts/README.md`、playbook P66~P69 已记零散坑，但只有一次性 `fix2/fix3` 脚本，无参数化写入/对齐/验收闸门；USB-C 做法散在 P66/P67/P69 | 盘点可复用面：① 共享网络组写入；② 标签成列；③ 一轮验收汇总；④ USB-C 16P 簇特化布线；决定「规范条款 + 通用脚本 + 独立专项文档」三件套 | 已有证据：P1 终态 wire 25 / 真 LINE 34 / comp 18 / net 39 / 137 / DRC 0；9 个 netflag 组；3 列标签 12 个；既有审计算子齐全 | 写脚本并只读验证 |
| 共享组写入是最高频、最易踩坑（ONENETNAME/网格/伪线/符号重合） | fix3 已验证的调用序列：首段 `create([seg],net)`、后续 `create([seg])` 不传 net；源 LINE 校验；Name 隐藏；5 网格；P69 | 写 `scripts/fix/apply-netflag-groups.js`：树连通预检 + flag 锚点在段端点 + 不与引脚重合 + 不与既有线接触；`remove` 显式清理；dryRun；幂等（同线集合同网 + 同位置同朝向符号 = EXISTS） | 对 P1 终态 9 组 `dryRun`（活页只读）：`before wires25/comps18`、`summary groups9/exists9/createWire0/createFlag0`、`ok true/errors[]`、group/flag id 全对上（`design/uno-usb-opt-reuse-groups-dryrun.json`） | 写路径留 E28 首次实测 |
| 标签对齐已有单标签 `move-netlabel.js`，但逐只调用易错且无批量校验 | 硬约束 14；move-netlabel 的 parent 不变 + netMap diff 口径 | 写 `scripts/fix/align-labels.js`：columns/rows/targets 三种输入；只 `Attribute.modify`；写后验证坐标/parent/可见性 + netMap 逐键 + 可见标签无坐标重合 + DRC 不增；幂等 dryRun | 对 P1 3 列 12 标签 `dryRun`：`targets12/toMove0/keep12`、`ok true`（`design/uno-usb-opt-reuse-align-dryrun.json`） | 并入标准五步 |
| 每轮验收要跑 5 个脚本并人工比对，容易漏项或被伪值误导 | AGENTS 五步；P69 的 midCross 伪值/粗框误报/B1 伪影；blind-check 只有文本输出 | 写 `scripts/audit/round-accept.py`：读 pre/post/audit/graph/coincide，转调 blind-check，一次判 PASS/FAIL 落 JSON；B1 按「父级是否为现存器件」放行 netflag Name 伪影、陈旧残留 FAIL；粗框/旧 midCross 只记 WARN；缺 `--graph` 判 FAIL | 用 P1 既有终态产物跑通：**PASS**（14 项 PASS、2 WARN、0 issues；`design/uno-usb-opt2-accept.json`） | 作为以后收尾闸门 |
| USB 特化布线要能照做，不能只留零散坑 | 只读探针导出 P1 终态（器件脚表、9 个 netflag、真实 LINE 组、标签坐标）；L-055/L-058 设计经过 | 写独立文档 `docs/usb-interface-wiring.md`：J1 16P 脚→网络表、电阻按脚 y 行对齐、共享符号树模板、标签列、U2 侧配套、7 步复用流程、坑清单、证据索引；并作为 AGENTS 16/17 的配套规范 | 文档内所有坐标/网表与终态读数逐项来自探针/快照（J1 脚表 16 项、9 个组 line 集、3 列 y 值） | 更新 AGENTS/playbook/README/plan/pending/log |
| 规范要可判定、不空泛 | AGENTS 硬约束 1~15 体例 | AGENTS §四加 16（WIRE 组写入语义+真几何口径）、17（共享 netflag，去耦电容必须实线连 VCC）；§五加文档与三脚本行；playbook 加 P70/P71；scripts/README 加通用复用脚本章；execution-plan 加 E28/§10；pending 加 B-9；log 加 L-059 | 文档闭环完成；明确新脚本仅 dryRun（E28 未开始·不自动执行） | 清理临时文件并复核工程零改动 |

### 27.2 审查五问（身份 1）

| 问 | 答 |
|---|---|
| 结论站得住吗？ | 每条能力都有调用/产物支撑：`apply-netflag-groups.js` 的 9/9 EXISTS 及 group/flag id 来自 `design/uno-usb-opt-reuse-groups-dryrun.json`；`align-labels.js` 12/12 KEEP 来自 `design/uno-usb-opt-reuse-align-dryrun.json`；`round-accept.py` PASS 来自 `design/uno-usb-opt2-accept.json`（输入均为既有 `after-usb-opt2` 终态证据）；文档坐标/网表来自只读探针与快照（`pre-usb-opt`/`after-usb-opt2`、`uno-usb-opt2-after-{audit,coincide,graph}.json`）。 |
| 哪些是推断没实测？ | ① 两个新脚本的**真实写入分支**（remove/create/createNetFlag/modify/save）未在工程上执行，仅复用 fix3/move-netlabel 已验证调用序列 + dryRun 验证读判定；已登记 **B-9 → E28**。② `round-accept.py` 的 FAIL 负例分支（netMap 差异、stale B1、缺 graph 等）未构造负例实测（代码路径存在）。③ USB 文档中「换板不得照抄坐标、须重新核对引脚」为使用约定，非实测结论。④ E26（AnalogGround/ProtectGround/VCC）仍未测试。 |
| 方法集缺什么？ | 已回写 playbook **P70**（三脚本+标准五步）、**P71**（USB-C 特化范式）；`scripts/README.md` 增「通用复用脚本」章节；新文档 `docs/usb-interface-wiring.md`；AGENTS 硬约束 16/17 与文档地图；execution-plan E28/§10；pending B-9；log L-059；本 §27。 |
| 产物有副作用吗？ | 本轮只改文档/脚本；对活工程仅只读调用（激活 P1 + 读图元/源数据 + `sch_Drc.check` 只读），**未调用任何写接口、未 save**。dryRun 结果另存 `design/uno-usb-opt-reuse-{groups,align}-dryrun.json`、门禁报告 `design/uno-usb-opt2-accept.json`；临时探针/参数/草稿文件在 `design/_tmp/` 已按 R4 清理（`_p1_state.js`、`p1_state.json`、`groups_args.json`、`align_args.json`、`apply_groups_dryrun.json`、`align_dryrun.json`）。工程数据保持 P1 终态：wire 25 / net 39 / 137 连接 / DRC 0；全部只读 dryRun 完成后再跑 `snapshot.js`（`post-docs-verify`）与 `after-usb-opt2` 比对：`doc`/`drc`/`netMap`/`wires`/`labels`/`comps` 全等（临时 JSON 已删）。 |
| 留了什么给人？ | 通用脚本 `apply-netflag-groups.js` / `align-labels.js` / `round-accept.py`；规范 `docs/usb-interface-wiring.md` + AGENTS 16/17；P70/P71；未实测项 B-9/E28（未开始 · 不自动执行）；E26/E27/E24 历史项保持未动。 |

---

### 28. 更正：USB 下壳地并入主地 GND + 旋转提醒（2026-12-19，L-060；用户纠错，身份 2 执行 → 审查）

#### 28.1 过程因果链

| 当时在想什么 | 依据 | 做了什么 | 拿到什么 | 因此下一步 |
|---|---|---|---|---|
| 用户指出「下侧壳地独立 USB_GND」是之前 AI 理解错了，上下壳地都是 GND | 用户消息；`docs/usb-interface-wiring.md` §一/§二/§四；`docs/log.md` L-055 历史「上下 GND 分网」 | 只读导出 P1 状态：`USB_GND` 两根线 `5a96885655df089e`/`8d3cfbf5c6e0cd81`、成员 J1.2/J1.3/J1.B1A12；GND 26 脚 | 需把这 3 脚并入 GND，并用 `Ground` 符号替换文本标签（硬约束 15） | 选「保持导线几何不变，删旧线同几何按 GND+Ground 重建」的最小改动 |
| 旧标签会随旧线删除吗？新组怎么保证不叠 Name？ | P69 / `apply-netflag-groups.js` 预检与写路径（remove→首段带 net→后续不带 net→createNetFlag→隐藏 Name→回读源 LINE/DRC/save） | 写 args：remove 两旧线；两组 `net:GND`+`Ground` rot0@(220,330)/(345,290)；先 `dryRun` | dryRun：`CREATE_GROUP`×2、0 错误 | 执行真写（同时是 E28 apply 写路径首次实测） |
| 真写是否符合预期？ | `apply-netflag-groups.js` 回读 | 写后读 `design/uno-usbgnd-merge-apply-p1.json` | `ok true/errors[]/wireOk+flagPinOk true/DRC 0/save true`；wire 25、comp 20（+2 符号）、旧 `USB_GND` 标签消失 | 重采快照并跑验收 |
| 先采基线/审计时发现读数只有 13 wire / 11 comp，与 P1 不符 | 快照 wire 列表是 VIN/+3V3/RESET 等「电源与复位指示」内容 | 检查脚本无激活页逻辑；给 `snapshot.js`/`wire-audit.js`/`check-coincide.js`/`wire-graph-audit.js` 加可选 `pageUuid`+`projectId` 先激活；重采基线 | P1 基线 25/43/18/32/39/137/DRC0，与 `after-usb-opt2` netMap 0 diff | 所有采集/审计带 `pageUuid`+`projectId` |
| 改网必然改 netMap，闸门默认 0 diff 会 FAIL，怎么判对错？ | 预期变化：GND +3 脚、USB_GND 删除、net 39→38、conn 137 不变 | 跑 `wire-audit`（带 page args）、`wire-graph-audit`、`check-coincide`、`blind-check`、`round-accept.py --allow-net-diff 2` | `netMap` 仅上述差异、其余 37 网不变；graph 全 0/pins 55 endpoint45 mid0；coincide ok pin55/label36；blind B1 11 条伪影、B2~B5=0；gate PASS（14 PASS/3 WARN/0 issues） | 渲染目检后回写文档 |
| 新 Ground 符号/文字会不会压到 R4/CC2/线？ | `render_page.py` 局部+整页 | 渲染 top/left/full | `design/shots/uno-usbgnd-merge-after-{top,left,full}.png`：Ground(220,330) 文字 (220,305) 与 R4/5.1kΩ/CC2 无压；钩形组 Ground(345,290) 文字 (345,265) 下方空白；旧 USB_GND 消失 | 同步文档（更正 + 旋转提醒） |
| 用户第二个点：符号旋转后模板坐标/偏移还成立吗？ | 用户引用电阻规则 1~4 的原文；规则只写 rot180 | 在 `docs/usb-interface-wiring.md` §二 增「规则 5 旋转提醒」（rot180 模板；旋 0/90/270 或换封装时引脚朝向/对齐/文字偏移随变，须重取坐标并渲染核对）；playbook P71 同步一句 | 文档已改；未改任何器件旋转 | 记录回写 |

#### 28.2 审查五问

| 问 | 答 |
|---|---|
| 结论站得住吗？ | 全部有调用/产物：netMap 差异来自 `pre-usbgnd-merge.json` vs `after-usbgnd-merge.json`（GND 26→29、USB_GND 删除、net39→38、conn137 不变、其余 37 网不变）；写结果 `design/uno-usbgnd-merge-apply-p1.json`；真几何 `design/uno-usbgnd-merge-after-{audit,coincide,graph}.json`；门禁 `design/uno-usbgnd-merge-accept.json`（PASS，14/14）；渲染 `design/shots/uno-usbgnd-merge-after-{top,left,full}.png`。 |
| 哪些是推断没实测？ | ① `align-labels.js` 写路径、`round-accept.py` FAIL 负例、`apply-netflag-groups.js` 预检拒绝分支仍未实测（E28 剩项）。② 旋转提醒规则为说明性要求，未实际旋转符号验证（设计规则/提醒，不是实测结论）。③ E26 netflag 另两类型未测；旧 `wire-audit.js` 分支组几何仍伪值（E27 未动，以 graph 为准）。 |
| 方法集缺什么？ | 已回写：playbook P66 更正注、P71 更新、新增 P72（误建独立网并回主网 + 页上下文坑 + 旋转提醒）；`docs/usb-interface-wiring.md` 更正与规则 5；`scripts/README.md` 页参数与 apply 首次实写；execution-plan §11/E28 备注；pending B-9 补充；log L-060；本 §28。 |
| 产物有副作用吗？ | 只动 P1：删 2 根旧 USB_GND 线、建 2 组 GND 线 + 2 个 Ground 符号、隐藏自动 Name；未移动器件/网页；旧标签随线删除；DRC 0、save true。临时文件（`_tmp` 探针/参数/中间渲染）按 R4 清理，最终渲染存 `design/shots/`。 |
| 留了什么给人？ | 工程终态快照/证据/渲染；更正后规范文档与 playbook P72；待办 E26/E27/E28 均标「未开始 · 不自动执行」并注明 L-060 部分进展（apply 写路径已实写验证）。 |

---

### 29. P2 U3 簇按规范重画 + USB 文档坐标相对化（2026-12-19，L-061；身份 2 执行 → 审查）

#### 29.1 过程因果链

| 当时在想什么 | 依据 | 做了什么 | 拿到什么 | 因此下一步 |
|---|---|---|---|---|
| 用户：① USB 规范坐标换工程会不一样，要加相对坐标；② 按规范改 U3 | `docs/usb-interface-wiring.md` 只有本工程绝对坐标；P2 写前快照 wire13/seg99/comp11/net38/conn137/DRC0 | 先改文档：锚点 J1(360,380)/U2(860,380)，全部表格「绝对/(Δ)」；新增 §〇 换算公式+失效条件；§六、§七 补 | 文档双格式坐标齐备，换工程按 `新=锚点+Δ` | 改工程 |
| U3 簇（AMS1117+D1+C7）按硬约束 16/17 怎么画？ | P1 经验 P69/P70：首段 net、后续不传；源 LINE 校验；netMap 逐键 | 设计 3 组：+3V3（U3.2—C7.1—U3.4，Power@225,460）、+5V（D1.2—U3.3，Power@185,400）、GND（U3.1—C7.2，Ground@45,270）；先用 `apply-netflag-groups.js` dryRun 3 组 CREATE_GROUP | dryRun 通过 | 真写 |
| 真写遇到什么？ | 240s invoke 预算；该脚本逐段 create+sleep | 跑 `apply-netflag-groups.js` → `REQUEST_TIMEOUT`；只读探针发现后台仍在写、留下 3 根残线 | 不能算成功，且发现并发风险 | 自写整折线脚本清理重建 |
| 第一版恢复脚本 | 一次 `create(整折线, net)` 更快 | `uno-u3-opt-apply-p2.js` 运行中旧后台继续写：+5V/GND 拆组叠 NAME（DRC ONENETNAME）+旧符号 2 个 | 仍不能算成功 | 写终态 `uno-u3-opt-fix2-p2.js` |
| 终态重建 | 删 2 旧符号+2 被拆线，保留 +3V3 与 VIN stub；每组一次 create+netflag+隐藏 Name | 跑 `uno-u3-opt-fix2-p2.js` | `design/uno-u3-opt-fix2-p2.json`：ok true/DRC 0/save true；comp14、wires13 | 全量验收 |
| 验收闭环 | AGENTS 五步 | snapshot after（带 page args）→ wire-audit/graph/coincide → blind → round-accept → render 3 张 | netMap 38/137 0 diff；DRC 0；graph 全 0/mid0；coincide ok；blind B1 3 伪影 + B3 1 条存量 c4 GND/RESET；gate FAIL 仅该存量（15 PASS/2 WARN/1 FAIL）；渲染无压字 | 登记 B-10/B-11 → E29/E30，回写文档清理临时 |

#### 29.2 审查五问

| 问 | 答 |
|---|---|
| 结论站得住吗？ | 全部有产物：写前 `design/snapshots/pre-u3-opt.json`（13/99/11/22/38/137/DRC0）；终态写入 `design/uno-u3-opt-fix2-p2.json`（ok true、DRC 0、save true、compCount 14）；写后 `design/snapshots/after-u3-opt.json`（13/93/14/22/38/137/DRC0）且 netMap 逐键 0 diff；真几何 `uno-u3-opt-after-graph.json`（lines 53、pins 27/endpoint 27/mid 0、全 0）；`uno-u3-opt-after-coincide.json` ok；`uno-u3-opt-after-audit.json` 几何/短路/悬空/网表一致全 0；`design/uno-u3-opt-accept.json`（15 PASS/2 WARN/1 FAIL，FAIL 为 pre 已有的 c4 B3）；渲染 `design/shots/uno-u3-opt-after-{cluster3,closeup,full}.png` 目检通过。 |
| 哪些是推断没实测？ | ① `round-accept.py` 的 FAIL 判定为存量 c4 问题（依据 pre/post 快照同一 B3 标签 id 与坐标，未改 c4 任何图元）；② 渲染目检为人工判断；③ 未实测在 E29 改进后脚本复跑；④ E26/E27/E28 历史项未动。 |
| 方法集缺什么？ | 已回写 playbook **P73**（相对坐标写法 + 失效条件）、**P74**（整折线一次 create + 超时并发坑 + U3 簇实例）；`docs/usb-interface-wiring.md` 相对坐标改版；`docs/execution-plan.md` §12 + E29/E30；`docs/pending-flows.md` B-10/B-11；`docs/log.md` L-061；`scripts/README.md` 新脚本与超时坑。 |
| 产物有副作用吗？ | 只动 P2 c3 簇：删 3 根旧绕线 + 旧文本标签随线删除，建 3 根整折线 + 3 个 netflag；其余 10 根线（含 VIN stub）未动；未移动器件；netMap 38/137 不变；DRC 0；save true。临时超时残线与旧锚点符号已由终态脚本清除；`design/_tmp/` 本轮文件已清。 |
| 留了什么给人？ | 证据：`design/uno-u3-opt-{apply-p2,fix2-p2,after-audit,after-graph,after-coincide,accept}.json`、`design/snapshots/{pre,after}-u3-opt.json`、`design/shots/uno-u3-opt-after-*.png`；脚本 `scripts/build/uno-u3-opt-{apply,fix2}-p2.js`；待办 B-10/E29（脚本超时并发改造）、B-11/E30（P2 c4/c5 重画，含存量 B3），均未开始·不自动执行；E26/E27/E28 保持未开始。 |

---

### 30. VIN 符号化 + GND 就近/同侧规范 + 滤波电容竖直（2026-12-19，L-062；身份 2 执行 → 审查）

#### 30.1 过程因果链

| 当时在想什么 | 依据 | 做了什么 | 拿到什么 | 因此下一步 |
|---|---|---|---|---|
| 用户三连：VIN 改特殊电源标签；U3 左右侧 GND 符号不共享（同侧共享接地）；滤波电容竖放、电阻横放；完善规范与刚才的原理图 | 截图 1（VIN 文本标签在 D1.1 线上）、截图 2（J1 上/下 GND 符号分开）；现行 AGENTS 17 强调同簇同网共享 1 个 netflag，与 U3 的 C7.2/U3.1 共用一个 Ground 的长绕线矛盾 | 先修订规范：15 补电源类（含 VIN）统一 Power；17 改电源/地分开——电源连树共享 1 个 Power，地类就近/同侧共享、异侧各自独立；新增 18 滤波电容竖放 | AGENTS 15/17/18、usb-interface-wiring.md 同步 | 改原理图 U3 簇 |
| C7 怎样竖直、文字会不会动？ | 查 `SCH_PrimitiveComponent.modify`；探针先旋 C7 90/270 回读引脚与 Designator | 探针：rot90→pin1(150,280)/pin2(150,320)；rot270→pin1(150,320) 朝上、pin2(150,280) 朝下，Designator 自动到 (165,300) | 选 rot270：+3V3 朝 U3 上方、GND 朝下 | 设计 5 组整折线 |
| 重画拓扑 | U3 引脚：1 ADJ(GND)(100,470)、2 VOUT(100,460)、3 VIN(100,450)、4 VOUT(210,460)；D1：1 A(130,370)、2 K(170,370)；C7 竖放 pin1(150,320)/pin2(150,280) | 写 `uno-u3-opt3-p2.js`：删旧 4 线+3 flag → rot270 → 5 组各一次 `create(整折线, net)` → 5 netflag（VIN Power/ +5V Power/ +3V3 Power/ GND_U3 Ground/ GND_C7 Ground）→ 隐藏导线 Name → DRC/save | `design/uno-u3-opt3-p2.json` ok true/DRC0/save true/totalMs 39267；14 wire/16 comp；C7 Designator 自动 (165,300) | 全量验收 |
| 验收是否保持网表？ | AGENTS 五步；pre-u3-opt2（13/93/14/22/38/137/DRC0） | `snapshot` after + wire-audit/graph/coincide + blind + round-accept + render closeup/cluster3/full | netMap 对 pre 逐键 0 diff；graph 14/50 全 0 pins29 mid0；coincide ok pin29/label19；audit labels 5 diffNetRectHit 0；DRC 0；blind B1 5 + 存量 B3 1；gate FAIL 仅该存量（15 PASS/2 WARN/1 FAIL）；渲染目检：VIN Power、U3.1 左就近 GND、C7 竖放底部就近 GND，文字不压线 | 回写文档、登记 B-12/E31、清理临时 |

#### 30.2 审查五问

| 问 | 答 |
|---|---|
| 结论站得住吗？ | 规范：AGENTS §四 15/17/18 + usb doc 已改。执行：`design/uno-u3-opt3-p2.json`（ok true、DRC 0、save true、5 组/5 flag 回读校验、自动 Name 全隐藏、flag Name 可见坐标）；`design/snapshots/{pre,after}-u3-opt2.json`（13→14 wire、14→16 comp、net 38/conn 137 不变、DRC0、netMap 0 diff）；`uno-u3-opt2-after-graph.json`（全 0、pins 29 endpoint 29 mid 0）；审核：`coincide ok`（pin29/label19）、audit labels 5 dangling0 rectHit0；blind B1 5 伪影 + 存量 B3 1；accept FAIL 仅该存量；渲染 `design/shots/uno-u3-opt2-after-{closeup,cluster3,full}.png`。 |
| 哪些是推断没实测？ | ① 「同侧/就近」为定性规则，无自动判据（已记 B-12）；② 其他页电容朝向未逐一核查（未验证）；③ `round-accept.py` FAIL 仍为存量 c4（依据 pre/post 同坐标同 id）；④ E26/E27/E28/E29/E30 历史/在列项未动。 |
| 方法集缺什么？ | 已回写：`docs/cli-playbook.md` P75（VIN Power + 就近 GND + 电容竖放 + `modify rotation` 引脚/Designator 自动重排 + 整折线 5 组实写）；AGENTS 15/17/18；usb-interface-wiring.md 头注/§三/§五/§七；execution-plan §13 + E31；pending B-12；scripts/README 新脚本；log L-062；本 §30；memory。 |
| 产物有副作用吗？ | 只动 P2 c3 U3 簇：C7 rotation 0→270（无坐标位移）；删 4 根旧线 + 3 旧 flag；建 5 组 14 段导线 + 5 个 netflag；未移动其他器件；未改 P1/P3/P4；netMap 38/137 不变；DRC 0；save true。新 Ground 2 个（U3.1、C7.2 各一）、Power 3 个（VIN/+5V/+3V3）。 |
| 留了什么给人？ | 规范与文档；脚本 `scripts/build/uno-u3-opt3-p2.js`；证据 JSON/截图齐备；待办 E29（apply 脚本超时改造 B-10）、E30（P2 c4/c5 重画含 C5 竖放与存量 B3，B-11）、E31（存量横向滤波电容重排 B-12），均「未开始 · 不自动执行」；E26/E27/E28 保持未开始。 |


### 31. 导入开源 skill 的两个做法：生成期断言 + 整图/整簇生成器（2026-12-19，L-064；身份 1 规范沉淀，用户指令「把这两个点导入到我们的 skills 里面」）

**当时在想什么**：开源 skill 一遍画好的两个原因（见上一轮对比）本质是「把规范前置到生成期」和「整图生成而不是增量打补丁」。我们的硬约束 14~18 是事后踩坑总结，审计闸门能抓到但已多花轮次；且本轮 E29/E30 的痛点正是增量逐根写（超时、并发、拆组）——把这两条变成契约条款和脚本约定，能让后续 E30/E31 及新工程直接受益。

**依据**：`b02_build.js` 的 `seg()` 断言在 b01 生成期即报出 `off-grid seg 72,525`，b02 修正后 `errors=[]`、整页一次成型；`uno-u3-opt3-p2.js` 的整簇重建（删旧 4 线 + 5 组整折线一次 create）同样一次通过（ok true/DRC 0/save true）。

**做了什么**：`AGENTS.md` 新增硬约束 19（生成期断言 9 项最小集 + `errors[]` 中止 + 回读校验）与 20（整图/整簇生成器优先、增量仅限零网表小改、重画后 netMap 逐键等价）；`docs/cli-playbook.md` P76/P77；`scripts/README.md` 约定小节；登记 E32/B-13（共享 preflight 模块 + 整簇生成器模板化，未开始不自动执行）。

**拿到什么**：规范层已落盘（无 EDA 写操作，未动工程状态）；后续脚本可依 P76 清单内联断言、依 P77 选生成器路径。

**下一步**：等用户选定 E32（抽共享断言模块）或 E30（按整簇生成器重画 P2 c4/c5）再开工。

---

### 32. HALF_OFFLINE 本地迁移与本地基线（2026-12-19，L-068；身份 2 执行 → 审查）

#### 32.1 过程因果链

| 当时在想什么 | 依据 | 做了什么 | 拿到什么 | 因此下一步 |
|---|---|---|---|---|
| L-067 的云端备份只读，不能直接当可改工程；先确认工作树并收口 | `git status` 有 5 个修改 + 2 个未跟踪；manifest 6 包 | 复核 6/6 ZIP CRC/SHA-256/size；`git diff --check`；提交 `90fca10` | 工作树恢复干净，备份入历史 | 在本机半离线模式导入副本 |
| 怎么把 `.epro2` 变成 `.eprj3`，而不是覆盖云端工程？ | `doc api` 查 `importProjectByProjectFile`、`Offline Client Local Path`；`getEdaPath()` 在 EDA 可读范围 | 暂存备份到 `getEdaPath()\wb-backups`，写 `import-cloud-backup-to-local.js`，`importProjectByProjectFile(... folderPath)` | 返回本地 UUID `0fe460a7…`（路径 SHA-256）；未改云端；耗时 4.1s | `openProject` 并读树 |
| 导入后的活动工程真的是原来那四页吗？ | `openProject` true，`getCurrentProjectInfo` 树；目录列名发现 11 个 `.esch2` | 确认 Board1/Schematic1 4 页；记录非活动文件/空 PCB/Panel | 4 页与云端一致；目录有旧/非活动文件 | 用活动树筛文件，别递归扫目录 |
| 本地图形/网表是否等价，DRC 是否仍 0？ | 需要基线；旧云端 P1/P2 快照 | 四页 `snapshot.js`（本地 projectId）；DRC 明细 + C6/C7 attrs；对旧快照逐项比较 | P1/P2 wire/label/comp ID、几何、label parent、netMap 全等；四页 netMap 38/137；DRC 却各 1 warn `ATTRMATCHCODE` C6/C7 | 不自动改属性；登记 B-14/E34；后续验收用本地基线 |
| 之前开源 skill 在本地可借鉴什么？ | 仓库内既有 `experiments/openskill-unor3/{REPORT,LESSONS}.md`（外部 clone 现位于 `D:\开源项目\开源仓库\lceda-layout-skill`，旧 B 机路径 `D:\666Workplace\_opensource-skill\lceda-layout-skill` 已失效；L-079 期间导入） | 只读梳理：生成器、断言、四阶段门禁、选型几何、渲染目检，以及其体检脚本误报坑 | 可借鉴方法与不复制边界写入 playbook P79/§17/§32 | 本地绘制首项 E30 用生成器，E31 后续；外部 skill 不放入仓库 |

#### 32.2 审查五问

| 问 | 答 |
|---|---|
| 结论站得住吗？ | 有调用返回/文件：`design/local-migration/import-uno-r3-local.json`（`ok:true/sourceBytes:1365286/uuid:0fe460a7…/durationMs:4104`）、`open-local-project.json`（`opened:true` + 4 页树）、`baseline-P{1..4}.json`、`summary.json`、`drc-detail.json`、`c6c7-attrs.json`。 |
| 哪些是推断没实测？ | ① C6/C7 `ATTRMATCHCODE` 的根因和“本地项目级 DRC 口径不同”只是现象归纳，未验证；② 非活动 `.esch2` 的来由未查；③ 是否本地可完全替代云端写入/上传没有在本轮测试；④ 尚未修改图元。 |
| 方法集缺什么？ | 已回写 `docs/cli-playbook.md` P79（导入参数、本地 UUID、活动树/非活动文件、基线、DRC 差异）、scripts/README 导入脚本、AGENTS 环境/工程、competition 运行环境、execution-plan E33/E34+§16/17、pending B-14。 |
| 产物有副作用吗？ | 只在 `D:\666WorkSpace\LCEDA_WorkSpace\UNO-R3-local` 新建本地工程副本；没改云端、没改旧备份、没改图元/器件属性；临时暂存已在收尾删除；本地项目级 warn 保留登记不修。 |
| 留了什么给人？ | `design/local-migration/README.md`、`summary.json`、四页 baseline、import/open/DRC 证据；脚本 `scripts/backup/import-cloud-backup-to-local.js`；待用户决定 E34。 |

---

### 33. 本地 HALF_OFFLINE 执行 E32/E30/E31（2026-12-19，L-069；身份 1+2，执行 → 审查）

#### 33.1 过程因果链

| 当时在想什么 | 依据 | 做了什么 | 拿到什么 | 因此下一步 |
|---|---|---|---|---|
| 用户同意继续；先看当前工程状态 | 会话可能随窗口重启失效 | `mode query`/`session list` 发现新 sid 与路径移动；读 tree | HALF_OFFLINE, `06510fed…`, 4 页；旧 P0 路径失效 | 更新路径/UUID 文档；用当前 PID |
| 要减少失败重绘，先把断言抽出来 | 约束19 九类；E30/E31 都要 preflight | 写 `scripts/lib/preflight.js` UMD + selftest；composer 内联 prelude；模板 | `preflight.test.cjs` PASS；compose 可用；两个 src 语法 OK | E30 用整簇生成器 |
| E30 c4/c5 旧线乱且 B3 clash，如何收口 | pre snapshot、旧 wire IDs、引脚 coords | 删9旧线、移/旋6器件、建10组20段/5 flag；Ground Name 补显式可见 | 15/55/21/24/38/137 DRC1warn；netMap0；graph全0；B4 0；round-accept PASS；render通过 | 记录 E30 完成 |
| E31 C1/C6 竖放但不压线 | C1 rot180、C6 rot0、U2引脚/现有列；预过 §18 | C1 x735 rot270 → render 发现文字压 UD_P/N；最后改 x690 重接；CH_V3 Name 775→785 | 25/47/20/32/38/137；netMap0；B4 0；round PASS；render通过 | 收口；登记 format validate 新发现 |
| 本地文件的额外校验要不要信？ | format validate P1 `ok:false` 110条 | 对照 E31 前备份同量同位置=同模式；P2 ok true | 证明非本轮新增、EDA仍可读 | 登记 B-15/E35，不自动修 |
| 有哪些是未验证/待用户？ | 审查五问 | 汇总文档/证据/清理 | E34/C6C7 warn 未处理；其他待办保留 | 提交 |

#### 33.2 审查五问

| 问 | 答 |
|---|---|
| 结论站得住吗？ | E30/E31 各 pre/post snapshot、netMap diff、graph/coincide/accept PASS、render PNG；E32 preflight selftest PASS + generator preflight errors=[]；`design/local-migration/e30-e31-result.json` 汇总。 |
| 哪些是推断没实测？ | ① E34 C6/C7 标准化根因仍未查；② E35 110条 SCHEMA_REQUIRED 根因未查（仅确认非本轮新增）；③ E30/E31 的生成器只在本机当前 P1/P2 执行过，未做另一工程移植实测；④ 生成器首版+定点修正，未从零重放第二遍干净验证（源码已更新为最终目标）。 |
| 方法集缺什么？ | 已写 P80：本地 UUID 随路径变化、Ground flag Name 默认隐藏、自动 label=第一段中点需按既有列调、旋转后文字避让需目检、`format validate`预存问题。scripts README 记录 preflight/composer/generator；E30/E31/E32 状态、E35/B-15 登记。 |
| 产物有副作用吗？ | 只写本地副本 P1/P2；未动云端；P3/P4 未动；netMap 38网/137连接逐键一致；DRC仍1个本地基线warn（未增）；额外删除旧 wire/flag 及新增线均源 LINE 回读一致；临时文件清理。 |
| 留了什么给人？ | 生成器源码+compose 产物+preflight+测试+模板；pre/post快照、audit/graph/coincide/accept、局部截图、汇总 json、日志；未解决 E34/E35 已登记。 |

**33.3 重开复核**：新 headless session `180d61c5…` 从磁盘 `.eprj3` 重读 P1/P2，doc 与 final 快照相同、`netMap`/wire IDs 相等、DRC 仍各1 warn；随后关闭会话。

---

### 34. L-070 用户反馈修正：C6 水平同轴/电源在右 + RESET 标签支线（身份 2 执行 → 审查）

| 当时在想什么 | 依据 | 做了什么 | 拿到什么 | 下一步 |
|---|---|---|---|---|
| 用户指出 C6 上端比 U2.16 高且 +5V 图标在电容左; 竖直电容应上端同高且电容在中间、电源在右 | E31 当前渲染 (closeup) 与线表 | 备份；将 C6 y415→395，线 4→2段 `905→1000→1040 y415`，Power@1040，Ground@1000,355 | P1 25/43，netMap0 diff，graph全0，accept PASS，渲染水平直连且顺序正确 | 修 RESET 支线 |
| RESET Name 在 R5→汇接点竖段(380,590)，被误读成该支路专属 | 用户渲染观察; P2 当前 wire tree | 尝试从三岔点加左支线为9段四岔树 | **失败** create failed! 已删旧线→临时wire14/conn133/DRC2 | 从备份恢复，在副本实验 |
| 如何让专用支线可创建 | 备份 `%TEMP%/uno-r3-local-pre-feedback`；临时副本 | 恢复原工程重开；副本试：deg4失败；改8段新树：三岔380,550=上/右/左，SW1两臂改从C5.2下到420,480分出 | 副本create成功、netMap等pre；再应用live成功 | 重验收文档 |
| C6 与 RESET 修后是否仍电气等价、视觉合规 | pre-feedback快照，feedback gate | 跑快照/audit/graph/coincide/round-accept/render | 两页 netMap0 diff、graph全0、B2~B5=0、accept PASS；P1 seg43、P2 seg55 | 回写规范/提交 |

**审查五问**

| 问 | 答 |
|---|---|
| 结论站得住吗？ | 快照：`local-after-feedback-p1/p2.json`；接受：`uno-feedback-p1/p2-accept.json` PASS；图：`shots/uno-feedback-*`；应用：`uno-c1c6-feedback-apply.json`、`uno-c4c5-reset-stub.json`；脚本 `.src.js` 已改并 compose；selftest PASS。 |
| 哪些推断/未实测？ | `format validate` P1错误仍为旧110条，根因未查(E35)；未对新拓扑作第二次从零重放；未做跨页/全新工程通用性测试；visual为人工目检。 |
| 方法集缺什么？ | 已补 P81 + AGENTS 18/21：上端同高、源引脚→电容→电源符号顺序、多分支标签专用支线、deg4 create失败与恢复流程。 |
| 产物副作用？ | 最终 live 仅 P1 C6 局部重排、P2 RESET树重排；其它线/器件/页面未动；netMap 38/137不变；DRC仍1warn；第一次失败已从备份完全恢复。 |
| 留了什么？ | 规范、脚本、pre/post/accept、截图、成功/失败日志L-070/P81/§34；`e30-e31-result.json` final v2；临时副本清理。 |

---

### 35. L-071 双主机切换后 B 机导入复核 + E34/E35 根因（身份 1+2，只读审计 → 审查）

| 当时在想什么 | 依据 | 做了什么 | 拿到什么 | 下一步 |
|---|---|---|---|---|
| 用户切到 HALF_OFFLINE 并在 B 机重新导入工程；两台主机路径不同 | 用户说明；`mode query`/`doctor`；当前工程树 | 以本机实际路径为准，读 `getCurrentProjectInfo()`；四页只读 snapshot/graph/coincide/gate | UUID `304c5d4a…`；4 页、38 net/137 conn；P1 25/43/20/32、P2 15/55/21/24、P3 79/79/13/91、P4 0/0/1/0；与 A 机终态等价 | 登记双主机对照；记录复核 |
| 为什么 P3 gate 还有 1 个 FAIL？ | `round-accept` 对 `baseline-P3.json` 与当前 P3 的 blind 输出 | 对比 P3 导入前快照 | x≈930 列 gaps `[10,20,10,20,…]` 在基线已有，非导入回归 | 登记 B-16/E36；不自动修 |
| E34 `ATTRMATCHCODE` 到底是哪项属性？ | C6/C7 的 attrs 与 C1/C5 对比；临时副本 | 单改 Supplier Part→C15850；再改 Name→`={Value}`；改回 Supplier Part；save/reopen | 单改 Supplier Part 仍 warn；改 Name 后 DRC `[]`；save/reopen 后仍 `[]` | 根因=Name 字面量；原件是否改由用户决定 |
| E35 110 条是 11 个 ATTR 吗？ | `format validate` 问题明细 | 按 id/字段分组；四页 strict/lenient 对比 | P1=10 个 NO_CONNECT×11 字段；P3=3×11；P4=2 个 TEXT 缺 strikeout；P2=0；四页 lenient ok | 更正笔误；处置待用户决定 |
| 有没有副作用/遗留？ | 原工程只读；临时副本路径；session list | 清理 temp copy、关闭 headless；保留用户窗口 | 原工程未改；仅新增证据 JSON 与文档；无 headless 会话残留 | 提交文档/证据 |

**审查五问**

| 问 | 答 |
|---|---|
| 结论站得住吗？ | 四页复核见 `recheck-20261220-P{1..4}.json`/`summary.json`；E34 临时副本实验见 `e34-name-attr-probe.json`；E35 明细见 `e35-format-validate.json`；日志 L-071。 |
| 哪些是推断/未实测？ | P3 B4 是导入前存量，已用 baseline 对照；E34 的修复只在临时副本验证，未应用到原工程；E35 未修改源文件，仅验证 `--lenient` 口径。 |
| 方法集缺什么？ | 已补 P82：双主机 UUID、`ATTRMATCHCODE` 的 `Name` 根因、`format validate --lenient` 与最小记录根因。 |
| 产物副作用？ | 仅文档 + 新证据 JSON；原工程只读；临时副本已删；headless 已关闭；用户窗口保留。 |
| 留了什么给人？ | L-071、P82、E34/E35 状态、B-16/E36、双主机对照、E34/E35 证据 JSON 与复核快照。 |

---

### 36. L-072 应用 E34 修复 + E27 wire-audit 源 LINE（身份 2 执行 → 审查）

| 当时在想什么 | 依据 | 做了什么 | 拿到什么 | 下一步 |
|---|---|---|---|---|
| 用户确认 E34 修复、E35 `--lenient`、继续 E27 | L-071 根因与用户“可以” | 写 `scripts/fix/uno-e34-name-attr-fix.js`；用用户窗口会话激活 P1/P2 改 C6/C7 `Name`→`={Value}`；每页 save | 四页 DRC 0；netMap/wires 与改前全等；P1/P2/P4 gate `--max-drc 0` PASS；P3 仅存量 B4 | E35 口径落档；E27 改造 |
| wire-audit 为什么还报 14/23？ | E27 待办；graph 真几何 0 | 改 `wire-audit.js` 读源 LINE；先按度数过滤，发现分支端点被误当折点，后改为：单段线两端点合法、多 LINE 分支组所有段端点合法、只查线段中段 | P1 14→0、P2 23→0、P3/P4 不变；netMap 不变；gate PASS | 记录方法/证据 |
| 有没有把原工程改坏？ | pre/post snapshots、E34 apply result、source 回读 | 对比 netMap/wires，核对 `Name` 源记录，检查四页 DRC 与 gate | 只改两处 Name 属性；导线/器件/网络全等；四页 DRC 0 | 提交 |

**审查五问**

| 问 | 答 |
|---|---|
| 结论站得住吗？ | E34：`e34-apply-result.json`、`after-e34-P{1..4}.json`、四页 DRC 0、gate PASS；E27：`e27-summary.json`、`e27-wire-audit-P{1..4}.json`、gate PASS；E35：`e35-format-validate.json` lenient true。 |
| 哪些推断/未实测？ | P3 的 B4 仍是存量 E36；E27 只在当前四页回归，未做更大工程/其他工程；E35 未改源文件，仅采用 lenient 验收口径。 |
| 方法集缺什么？ | 已补 P83 与 `scripts/README` E27 更新：源 LINE、分支组段端点合法、单段线端点语义、`Name` 字面量是 `ATTRMATCHCODE` 触发点。 |
| 产物副作用？ | 原工程只改 C6/C7 `Name` 两处属性，save true；无导线/器件/网络变动；临时文件/会话清理；用户窗口保留。 |
| 留了什么？ | L-072、P83、E27/E34/E35 完成状态、E36 待办、`after-e34-*`、`e27-*` 证据与 `e34-apply-result.json`。 |

---

### 37. L-075 E36 标签收口 + 通用簇级原理图流水线（执行 → 审查）

| 当时在想什么 | 依据 | 做了什么 | 拿到什么 | 下一步 |
|---|---|---|---|---|
| P3 最后一个 gate FAIL 是 B4 标签列不齐，能否只挪标签不改几何？ | `after-e34-P3` 标签 x=930 的 y gaps `[10,20,10,20,…]`；`blind-check.py` B4 逻辑；各标签父导线均为 x900..960 水平线 | 用 `move-netlabel.js` 将 D13/+5V 移到 x=910、AREF/GND 移到 x=920，其余 10 个保持 x=930；save | 79/79/13/91/38/137、DRC 0；blind B1~B5 全 0；gate `--max-drc 0` PASS；netMap/wires 全等；render 目检通过 | 文档回写；开始通用化 |
| UNO 专用经验如何变成别的工程也能用的输入？ | `docs/cluster-to-pages-design.md`、UNO plan/cluster/route 产物、现有 preflight | 5 个子代理并行：schema、需求→选型、选型→布线、簇→页/UNO 抽取、簇级生成器；lead 做编排与验收 | 7 schema + 校验器；catalog 20 料位；需求→选型 17 tests；选型→布线 20 tests；簇→页 19 tests；生成器 29 tests；全部通过 | 端到端集成 |
| 两个阶段如何串起来并保证每簇生成？ | 各阶段 CLI/API；T3/T5 集成约束 | 写 `run_pipeline.py`；生成 `ldo-led` 与 `uno-like-clustered` 示例；修复 T3 电容朝向/box margin；补 connections/pipeline-run schema | ldo-led 5 件/1 簇/4 网全通；UNO-like 30 件/8 簇/84 簇内网/3 页/8 个 JS ok；schema 30/30 PASS（1 expected warning） | 真实副本 apply 验收、E37 试点 |
| 有没有副作用/未验证？ | 原工程只改标签；生成器只 mock | 检查 status/源数据；登记 B-18 | 原工程标签 4 个位置变更、save true；无导线/器件变动；未执行生成 JS 到真实 EDA；Tier-2 交叉 54 warning | 在副本验收前不声称已落盘 |

**审查五问**

| 问 | 答 |
|---|---|
| 结论站得住吗？ | E36：`e36-summary.json`、`after-e36-P3.json`、`e36-accept-P3.json`、`design/shots/uno-e36-*`；通用流水线：各测试退出 0、`examples/pipeline/*/pipeline-summary.json`、`schema_validate.py --recursive examples` 30/30 PASS。 |
| 哪些推断/未实测？ | `cluster_generator` 的 apply JS 未在真实 EDA 执行（仅 Node mock）；`selection_to_wiring` 密集布线允许 Tier-2 交叉；catalog 的 package/footprint 无证据为 null；E37 USB 拓展坞试点未开始。 |
| 方法集缺什么？ | 已补 P85、`scripts/design/README.md`、`docs/generic-schematic-format.md`：引脚旋转口径、每簇输入格式、选型/布线/生成边界。 |
| 产物副作用？ | 原工程仅 P3 四个标签坐标变化（save true），netMap/wires 全等、DRC 0；无导线/器件变动；生成器不接触 EDA；临时目录清理。 |
| 留了什么？ | E36 完成、E38 通用离线流水线、B-18 后续限制、E37 仍未开始、复用模块库延后；所有证据与示例入仓。 |

---

## 38. 2026-12-22 UNO R3 最小系统板原理图完善（L-114，身份 2 执行 → 身份 1/2 审查）

### 38.1 因果链

| 当时在想什么 | 依据 | 做了什么 | 拿到什么 | 下一步 |
|---|---|---|---|---|
| 最小系统板“功能/安全”和“用户操作”还缺什么？ | 实读工程：38 网/137 连接、30 实际器件、DRC 1 warn（ATTRMATCHCODE C6/C7）；原 J1 VBUS 直连 +5V，D1 仅 VIN→+5V，无 5V 稳压/PTC/ESD，无 TX/RX 灯、无 I2C 排母；CH340C 旁还有 R1/R2 22Ω | 按用户追问先把数据手册链路查清：确认无专门 eda API，但 `otherProperty.Datasheet` 可用；固化 `scripts/audit/lcsc-datasheet.py` 下载具体料号 PDF；再读 TI/UMW/PTTC/CH340C/ATmega328P/AMS1117 手册 | 明确不采用 12V→NCP1117；双 LM66100 ORing 等压可能全关→改 USB 单颗 CE=VOUT + VIN SS14；CH340C 手册建议 UD+/UD− 不串阻→删 R1/R2；料号/额定值入 `selection-and-datasheets.md` | 冻结 BOM 与预期 netMap |
| 新增电路会不会把原图弄乱/短接？ | 基线快照 P1–P3 + before 渲染；制作用户场景清单（VIN 5V 级、绿灯、RESET 增强、P3 去耦、SW1 内部短接、OLED 排母、测试点、排母接口） | 编写 P1/P2/P3 三段 apply 脚本：先删旧件/旧线，Source.add 新件，等回读引脚验证，属性设置/字体归一，树形建线（首段带 net）、建 Power/Ground flags，隐藏/定位 Name，SW1.2/4/J2.1 setNoConnect，再 save；先在 `design/_tmp/uno-probe` headless 副本反复试跑 | 试跑中抓到并修正：U5 CE 回路跨 VIN/GND 线→重排无交叉；D2 标签压 own D1/D2→外移并补 D2_GND 直线；C12 与既有 +3V3 回环/地符号相撞→改到 c3 上方独立符号区；C13 GND 压 SW1 文字→改 (530,480)；J7 注释压 J5 料号→移 (300,140)；TP Name 需单独 modify(valueVisible:false)；R10/R11 Name 不能强改；title modify 异步需重施 | 应用到 live 并全量验收 |
| 怎么保证改动可回退、逐键可解释？ | 备份/快照契约；基线引脚 137→新增器件 49 个实际器件的预期；用户要求可追溯 | 先复制整工程 + SHA-256 清单；每个脚本输出 before/after、created、attrOps、errors、drc、save；落 live 后四页 snapshot/wire-audit/graph/coincide/drc-dump、format validate、netmap-diff 断言 | 四页 DRC 0；40 网/177 连接；wire-audit/graph 全 0（P1 既有 labelRectHit 1 未新增）；format validate 4/4 ok:true；netmap-diff 仅预期新增/合并/迁移；49 实件 = P1 15/P2 13/P3 21 | 记录事故与未验证项 |
| 出现 projectId 误用怎么办？ | P1 首次 live 调用误用 scratch args（dbbd…），Source.add 报 PROJECT_NOT_FOUND，但旧线/R1/R2 已先在内存删除且未 save | 立即核 live 磁盘 P1 `.esch2` SHA-256 与备份一致；close+reopen 未清内存脏态；给 P1 脚本加 `resumeAfterDelete` 续建模式并用 live projectId 重跑；P2/P3/annotate 改用 live args | live P1 续建 save true（38 件/41 线，DRC 仅 C7 warn）；P2 保存后 DRC 0；P3 仅 title 校验失败（未 save）→独立 patch-p3-title 保存后 verify-only 通过；annotate 保存 P1/P2/P3/P4；无脏数据残留 | 把教训写进 playbook P103 与 README |
| 用户操作需要落在哪？ | 用户确认：排母为主、少量排针；OLED 要能直插；测试点随意；TX/RX 绿灯 | P3 把 J2–J5 同坐标替换为 2.54mm 排母，J6 ICSP 保留公头排针，J7 4P 排母 + R10/R11 4.7k 上拉到 +5V；TP1–TP6 六点；P1 双绿灯；P4 使用说明（供电/VIN≤5.5V/双向 +5V 口/复位/ICSP/J2-J5/J7/TP/安全边界） | 渲染目检：无文字越框/重叠；使用说明清晰；最终 evidence 图与审计已存 | 用户可据此打样/后续 PCB |

### 38.2 审查五问

| 问 | 答 |
|---|---|
| 结论站得住吗？ | 每条主张都有 live 返回：`evidence/live-p2-apply.json`（save true、DRC 0、40/163）、`live-p3-apply.json`+`live-p3-verify.json`（mode ALREADY、DRC 0、40/177、TP/J2.1 回读）、`live-annotate.json`（4 页 save true、P4 15 texts）、`live-final-P1..P4-{snap,wire-audit,graph,coincide,drc}.json`、`format-validate-summary.json`、`netmap-diff.json`/`netmap-assertions.txt`、final-P*.png。 |
| 哪些推断/未实测？ | 全部为原理图级：未做 SPICE/样机/EMC/热；PTC 实际 hold/trip 温升降额、LM66100 RCB 阈值/切换、USBLC6 残压/USB 眼图、AMS1117 在 VIN 约 5V 下的带载余量、RESET 加 100nF 后自动复位脉宽、OLED 5V 模块兼容性、C12 未直接并 U3.3（改由 +5V flag 接入）在 PCB 布局需贴近，均标未验证；未拍真实 GUI 截图（P4 明细表可见性/坐标由回读+版心布局确认）；未跑 round-accept（以等价逐项断言替代）。 |
| 方法集缺什么？ | 已回写 P102（LCSC 数据手册 SSR 链路/空链接回退/手册救命）、P103（projectId 一致性与恢复模式、Text.modify 异步覆盖、TP Name 单独隐藏、wire-audit 隐藏 Global attr 位置、静态 Name 触发 ATTRMATCHCODE）；`scripts/README.md` 增 P1–P3/annotate/lcsc-datasheet 条目；`design/uno-improve/README.md` 与 `selection-and-datasheets.md` 入仓。 |
| 产物有副作用吗？ | live 工程只改 P1–P4 四个 `.esch2` 与 `.eprj3`（01:58–01:59）；`.eprj3` 仍在；无 PCB 改动；所有写入仅改用户指定本地副本；备份/基线/前后渲染俱在；一次误用 projectId 的内存脏态已通过 resume 修复且磁盘核对无残留；临时 scratch 会话待关闭、`_probe`/`_tmp` 清理。 |
| 留了什么给人？ | `design/uno-improve/README.md`（拓扑/变更清单/验收/限制/复现）；P4 内嵌使用说明；`selection-and-datasheets.md` + PDF；`evidence/` 全部审计/回读/渲染；未验证项与未跑项明确；建议后续：样机/热/EMC/真实 GUI 截图/PCB 布局按本报告约束。 |

---

## 39. 2026-12-22 L-115 画后 7 条问题：归类、排查与规范补强（身份 1 审查，未改图）

### 39.1 因果链

| 当时在想什么 | 依据 | 做了什么 | 拿到什么 | 下一步 |
|---|---|---|---|---|
| 用户说“画完之后的问题”有 7 条，先要分清它们是哪一类规范、哪些是既有规则没执行、哪些是规范本身缺失/冲突 | 只读 live probe（`l115-live-probe.json`）逐页取 comps/wires/attrs(fontSize)/labels/source LINE；渲染/坐标实读；对照 AGENTS 12/14/15/17/18/19⑳/21/22 与 preflight 现有断言 | 不写工程，先做事实核查：U1 +5V Name 位置、XTAL1/2 各 3 个单段桩、C10/C12/R10/R11 的 pin hull gap、DTR 与 C11 相交、U3 +3V3 7 段环、P1/P2 五框 bbox 偏移、U2/C6/C7 fontSize=6.75 | 7 条全部复现且粒度到坐标：P1 powerNameLabels 1/frames 2/isolated 1/fonts 3；P2 frames 3/isolated 1/fonts 1；P3 powerNameLabels 17/crystal 2/proximity 2 | 逐条归类并找规范缺口 |
| 哪几条是“已有规范但本轮没做到”，哪几条是“规范本身缺/冲突”？ | 上一步事实 + AGENTS 原文 + preflight.js 现有函数清单；回顾 L-114 的 apply 是手写脚本，只跑 wire-audit/graph/coincide/DRC，未调用 cluster-generator preflight，也未对现存器件全量 normalize | 分类：#1 特殊网 netflag（规则 15/17 已有，执行/全页机检缺口）；#2 本地共享树（14/21 未覆盖，新缺口）；#3/#7 从属件簇归属（17/22 仅覆盖去耦，新缺口）；#4 半圈环绕（旧 17 与新反馈冲突，修订 17）；#5 框居中（12 仅讲留白，新增）；#6a 导线穿器件本体（审计空白）；#6b 默认字号（19⑳/22 已有，活页执行缺口）；#6c 电源轨避让并入 ㉗ | 每个问题标“存量/本轮引入”：U1 +5V、XTAL 桩、U3 大环是存量（本轮 C8/C9→U1.18 仍用 Name、C12 被迫孤立是延续）；C10/C11/C12 顶置/R10/R11/框偏上/DTR×C11 为本轮引入；字体是存量库字号但本轮只改 Name 漏 Designator；同时承认 L-114 报告把 wire-audit/graph/coincide 0 误当可读性总体通过 | 用可机检断言固化新规则，不能只写“注意” |
| 怎么把“注意目检”变成机检/可复核？ | 现有 preflight.js 结构/风格、preflight.test.cjs 用真实坐标做回归；旧断言 ⑳ assertDefaultFont 已有 | 在 preflight.js 新增 5 个断言并导出：assertSpecialNetSymbols、assertWireBodyClearance（先 bodyBBox 后 pin hull+4pad，端点接本器件 pin 豁免）、assertFrameCentering（max(25,10%×框尺寸)）、assertClusterProximity（gap>80 默认）、assertLocalNetSharedTree（同网本地同 WIRE 组+1 可见 Name）；在 tests 增真实样例测试；用临时 node 脚本读 probe JSON 实跑产生 findings | `node scripts/lib/preflight.test.cjs` → PASS；live 数据：C10→F1 gap100、C12→U3 gap131.5、R10/R11→J7 gap137.9/168.0 命中；DTR×C11 命中；P1 c1 dy111.5 命中；U2/C6/C7 字体 4 attr 命中；XTAL1/2 各 2 组未共享树命中；同时发现 pin-hull 代理把 P1 J1 耳环误报，记录为待复核/需 bodyBBox | 写入规范 17/23 + P104，登记待修 |
| 写进哪些规范才不会被下一位当“可选建议”？ | AGENTS 是协作契约；用户明确要求“补充现有规范”；过去 L-079 先例：断言+规范+待办+log+journal+playbook 一体 | ① 修订 AGENTS 17（同网跨主要元件两侧不绕半圈；U3 旧示例作废；U5 CE→VOUT 绕 pin4/5 例外；去耦必须直连，空间不够先拆环不得把 C12 赶到远处）；② 新增 AGENTS 23（㉒~㉘ 七类 + post-save 活页要求 + preflight 落地边界 + 未自动化项人工审查）；③ 写 P104、B-27、E48、L-115、§39、scripts/README；④ 写 `design/uno-improve/L115-post-drawing-review.md` 含逐条映射与 8 步修复建议 | 规范/断言/测试已落盘；原理图**未改**（live 仍为 L-114 终态 40 网/177 连接 DRC0）；B-27/E48 状态未开始；无 EDA 写操作/脏数据 | 等用户确认/下一步按 E48 整改并发修复后活页验收 |

### 39.2 审查五问

| 问 | 答 |
|---|---|
| 结论站得住吗？ | 7 条均有 live 只读实测数据与坐标，见 `evidence/l115-live-probe.json`、`l115-issue-facts.txt`；新增断言用 live probe 实跑的输出见 `l115-issue-findings.json`（并非推断）；Node preflight 测试 `preflight.test.cjs: PASS`；实体证据可重放：代码在 `scripts/lib/preflight.js`、测试在 `preflight.test.cjs`。 |
| 哪些是推断/未实测？ | ① `assertWireBodyClearance` 对 J1 耳环的命中是 pin-hull 代理的疑似假阳性，真实符号 bodyBBox 未取，标“待复核”，不把它当缺陷；② 半圈环绕例外、分支/端口语义、从属映射（C10→F1、C12→U3、R10/R11→J7）含人工判断；③ proximity 80、居中容差 10%/25 是规范初值，尚未在其它工程验证；④ 本轮未修复原理图、未做任何写操作、未跑修复后验收；⑤ 新断言尚未接入 generator 模板/Python 镜像，不代表自动覆盖所有生成流程。 |
| 方法集缺什么？ | 已补 P104（活页可读性审计清单/新断言/假阳性说明/修复流程）；AGENTS 17 修订、23 新增；`scripts/README.md` 待补 L-115 条目（下文）；playbook 原有 P102/P103 仍有效；可改进：后续把新断言接入实际活页审计脚本/generator 数据接口（frames/body geometry/从属映射），并区分“电气通过”与“可读性通过”的验收报告模板。 |
| 产物有副作用吗？ | 本轮只读 probe（未 save），live 工程未被修改，仍 40 网/177 连接、DRC 0；修改的文件仅规范/文档/`scripts/lib/preflight.js`/`preflight.test.cjs` 与证据 JSON；未产生 EDA 脏数据或新会话；临时脚本 `design/_tmp/lc_invoke.py`、`l115_probe.js`、`l115_run_audit.cjs` 待清理（保留 evidence）。 |
| 留了什么给人？ | `design/uno-improve/L115-post-drawing-review.md`（逐条映射+修复建议）；`AGENTS.md` 17/23；`preflight.js`/`preflight.test.cjs`；`docs/pending-flows.md` B-27（具体问题+证据+修复清单）、`docs/execution-plan.md` §33/E48（未开始）；`docs/log.md` L-115；`docs/cli-playbook.md` P104；`l115-live-probe.json`/`l115-issue-findings.json`/`l115-issue-facts.txt`；`scripts/README.md` 更新。 |

---

## 40. 2026-12-22 L-117 E48 执行：UNO R3 七条画后问题整改（执行 → 审查）

### 40.1 因果链

| 当时在想什么 | 依据 | 做了什么 | 拿到什么 | 下一步 |
|---|---|---|---|---|
| 用户说“可以”，按 E48 直接把这 7 条修好；怎么避免在 live 上试错？ | L-115 规范/预检已补，`uno-e48-apply.js` 中对每页偏移/图形语义需要反复调；备份 `design/backups/uno-r3-pre-e48-20261222` 已存 | 先复制 live 到 `design/_tmp/uno-e48-probe` headless，逐页迭代 P1/P2/P3：修 C10 压 F1 标注→移到(110,550)；修 P2 C7 +3V3 压 D1/C12 压 GND→重排 U3 左区；修 U1 左/右电源旗标压信号/交叉→多次改 x/rot/走线；修 XTAL2 穿 C4 GND→绕 x245；修 U1.18 分支穿 D13→x970；补删 J7 旧 A4/A5 stub 消除 ONENETNAME | headless 三轮后最终 live 同脚本通过；`e48-issue-findings` 除 J1 代理外全 0；四页 DRC 0；netMap 与 before 逐键相同 | 在 live 真实路径应用 |
| live 怎么落盘才不会污染用户工程？ | 首次直接对旧可见会话 `09372a6d…` 跑脚本 540s 超时；未确认结束又发 probe 切换页导致内存跨页脏，磁盘未变（哈希17/17一致）；重开可见窗口跑 1800s 仍超时 | 关闭旧会话、`lceda-pro stop` 停服务、从 pre-E48 备份完整回滚；`open --path live --headless true` 在 live 同路径应用（P1 82.1s/P2 46.9s/P3 42.0s 均 ok=True/errors=[]/drc=[]/save=True）；关闭 headless 后重开可见窗口 probe 验证 38/41、29/20、47/84、1/0、DRC [] | 最终 live 盘文件 mtime 21:20–21:21；`format validate` 4/4 ok:true；可见会话 `ad46999d…` 正常；曾跨路径拷 `.esch2` 导致页面不加载，已回滚未留痕 | 文档关闭 B-27/E48，清理临时 |
| 7 条是否真的都改了、没有用“指标通过”掩盖可读性？ | `e48-final-*` 新/旧审计 + renderRegion 图像：P1 C10/F1 文字分离、DTR 不压 C11；P2 U3/C12/+3V3 旗标清；P3 晶振树/分支标签、U1 旗标、J5/J7 上拉簇清 | 逐页渲染 full + zooms；核对 netMap 完全等同（无任何电气变更）；保留 P1 J1 pin-hull 代理误报（非 7 条问题）与 P1 基线 labelRectHit 1 的诚实边界 | live 可见窗口重开 probe 与 headless 结果一致；证据 `evidence/e48-disk-final-files.json`、`e48-final-P*.png`、`e48-final-P3-crystal.png`、`e48-final-P3-u1-left.png`、`e48-final-P2-u3.png`、`e48-visible-reopen-probe.json` | 收尾清理/报告 |
| 有哪些边界必须留给用户？ | 新断言未接入生成器模板/Python镜像；J1 代理误报；仅原理图 | 报告 `E48-remediation-report.md` §5 与 B-27 关闭记录列明；不改 PCB/BOM/不 commit | 交付物、日志、执行计划、构建日志、playbook、scripts README 全回写 | 后续样机/EMC/热、PCB 与 generator 镜像另做 |

### 40.2 审查五问

| 问 | 答 |
|---|---|
| 结论站得住吗？ | 每条均有 live 最终返回/磁盘/渲染：`evidence/e48-live-p1/p2/p3.json`（v.ok true, errors [], drc [], save true, 82.1/46.9/42.0s）；`e48-final-P{1,2,3,4}-{snap,wire-audit,graph,coincide,drc}.json`；`evidence/e48-after-probe.json` + `e48-issue-findings.json`；`e48-disk-final-files.json`（4/4 validate ok，21:20–21:21，sha256）；`e48-final-*.png`；`e48-visible-reopen-probe.json`（四页 DRC []，38/41、29/20、47/84、1/0）。 |
| 哪些推断/未实测？ | 仅原理图级；未做样机/EMC/SPICE/热（L-114 的 LM66100/PTC/ESD/AMS1117/RESET/OLED 样机验证未做）；`assertWireBodyClearance` 依赖 pin hull 近似，J1 耳环为已知假阳性（需真实 symbol bodyBBox）；新断言未接入 generator 模板/Python镜像；半圈环绕/分支语义仍人工审；未拍真实 GUI 截图；未改 PCB/BOM；未 git commit。 |
| 方法集缺什么？ | 已补 P105（同会话长 invoke 未确认时禁止并发 probe；REQUEST_TIMEOUT `UNKNOWN_OR_STILL_RUNNING` 恢复；`lceda-pro stop` + 备份回滚 + live 自身 headless apply + 重开可见验证；跨路径拷 `.esch2` 会因 path/UUID 绑定失败；居中 bbox 排除自由注释；netflag 不可 Component.modify 需删建；wire 重建顺序/方向等）；AGENTS 23㉖ 明确电路图元口径；`scripts/README.md` 增 E48 条目；报告入仓。 |
| 产物有副作用吗？ | live 最终由 live headless 会话 c739… 保存；磁盘最终与 backup 前基线差异为 3 页 `.esch2` + `.eprj3`（P4 未改）；备份 `design/backups/uno-r3-pre-e48-20261222/` 完整保留；过程中超时/内存脏/跨路径复制失败均未落盘并已回滚恢复；可见会话 `ad46999d…` 打开最终干净态；临时 scratch/探针/失败 evidence 已清理，仅留最终证据。 |
| 留了什么给人？ | `design/uno-improve/E48-remediation-report.md`（逐项改动/证据/事故/边界）；`L115-post-drawing-review.md`（归类映射）；`AGENTS.md` 17/23（㉖更新）；`scripts/lib/preflight.js` + `preflight.test.cjs`（L-115 新断言）；`scripts/build/uno-e48-apply.js`（本次脚本）；`evidence/e48-*` 完整最终证据；`docs/log.md` L-117、`pending-flows.md` B-27 关闭、`execution-plan.md` §34、`cli-playbook.md` P105、`scripts/README.md` E48 条目；B-27/E48 完成，B-26 样机与其它 PCB 任务未动。 |

---

## 41. 2026-12-23 L-118 / E49：C10/C7 合并旗标、Y1 晶振基准布局与规范一般化（执行 → 审查）

### 41.1 因果链

| 当时在想什么 | 依据 | 做了什么 | 拿到什么 | 下一步 |
|---|---|---|---|---|
| 用户 E48 后仍指出 C10 VBUS_IN / C7 +3V3 各有一个独立旗标、Y1 区绕线怪且电容横放；这三条表面是画法，实际是 E48 规范漏洞 | E48 后有 C10 flag@75,570+F1 flag@150,560 两个 VBUS_IN、C7 +3V3@190,350 独立；C3/C4 rot0 横放、XTAL1/2 树多折弯；规则17只“优先”共享、18只泛称滤波/去耦、23只要求本地树 | 先改 AGENTS 17/18/23 成可执行硬规则（L-118）：局部同网电容必须并入目标脚同树共享唯一旗标；晶振负载/模拟滤波电容默认竖直 rot270，GND 正下方，上端水平 rail；Y1 水平、电容竖直对称、短分支标签、禁绕圈；在 `preflight.js` 增 `assertCapPowerFlagSharing`、`assertCrystalLoadLayout` 并写正反测试 | `node preflight.test.cjs` PASS；规范文档/报告入仓；规则可机检、可说明“为什么” | 把规则落成图并验收 |
| 具体怎么画才符合基准且不撞已有标注/线？ | 实测 C10 上端需与 F1.1 同 y560；C7.1 可沿 x210 右上行接 U3.4（不绕 U3 半圈）；22pF C3/C4 库世界引脚偏移 ±15（不是普通 ±20），anchor555→上570/下540；Y1 pin1/2 at y570 | 写 `uno-l118-apply.js`：P1 C10→(110,540)，F1.1 旗标共用；P2 C7.1 走 (150,320)→(210,320)→(210,460)→Flag(240,460)，删除独立 C7 flag；P3 C3→(80,555) rot270、C4→(215,555) rot270，上端水平 rail y570，下脚 GND 线到 500 的 Ground flags，节点上短分支到 XTAL1@115,600/XTAL2@195,600；先在 scratch headless 迭代，修了一次引脚偏移假设（误按±20→实为±15，改 anchor555 后正确） | scratch P1/P2/P3 均 ok=True/errors=[]/drc=[]/save=True；渲染近景：C10 单旗标共享清晰、P2 C7 上行线自然与 U3.4/共享 +3V3 接通、晶振为对称竖直电容+水平 rail+GND 在下+短分支标签，无绕圈/叠字 | 在 live 同路径写并全量验收 |
| 如何安全落 live？ | E48 教训：可见窗口长 invoke/并发 probe 会脏内存；本次脚本短（10–19s/页）但应走已验证路线 | 备份 E48 终态 `design/backups/uno-r3-pre-l118-20261223/`（17文件 SHA一致）；关闭可见会话 `ad46999d…`、`lceda-pro stop` 重启；live 自身路径 headless `9b230f8f…` 跑同一脚本（P1 10.7s/P2 9.0s/P3 15.9s，均 save true、drc[]）；关闭 headless、重开可见 `ec8bd39b…` probe 37/40、28/19、47/84、1/0、DRC [] | 真实 live 落盘：P1/P2/P3 wires 40/19/84、comps37/28/47；netMap 逐键同 E48 前（40/177）；四页 DRC0；format validate4/4 ok；证据 `evidence/l118-*`、snapshots `uno-improve-after-L118-P*.json` | 文档/清理 |
| 怎么防止一般项目再犯而不只是修这张图？ | 用户追问“规范和约束怎么补充完善一般得到上面的走线规范”；此前 17/18/23 有空白 | AGENTS 17 加同网共享旗标强制条；18 加晶振负载/模拟滤波电容竖直/位置/存量整改条及 world pin 偏移提醒；23 加 ㉙/㉚ 与两条机检断言说明；报告表达“共享优先于各放旗标、默认朝向是硬规则、标准晶振几何、规范必须配机检”四原则；回写 P106、B-28 关闭、§35、log L-118、scripts README、design README | 规范/机检/测试/文档形成闭环；新审计活页全 0（仅 J1 代理误报1） | 后续接入 generator 模板/Python镜像或其它项目套用 |

### 41.2 审查五问

| 问 | 答 |
|---|---|
| 结论站得住吗？ | 有真实 live 写回：`evidence/l118-live-p1..p3.json`（ok true、errors []、drc []、save true，10.7/9.0/15.9s，projectId 0651…）；`evidence/l118-after-probe.json` + `l118-issue-findings.json`；`l118-final-P*.json`；`l118-disk-final-files.json`（4/4 validate ok，P1/P2/P3 01:03:00/09/25，sha256）；渲染 `l118-final-P1.png` 等 + 三张近景；可见 `l118-visible-reopen-probe.json` 四页 DRC[] 计数 37/40、28/19、47/84、1/0；`preflight.test.cjs` PASS。 |
| 哪些推断/未实测？ | 仅原理图，未样机/EMC/热/SPICE；新断言未接入 generator 模板/Python 镜像（仅 preflight/audit 层）；`assertWireBodyClearance` J1 pin-hull 代理仍余 1 条已知假阳性（需真实 bodyBBox）；未拍真实 GUI 截图；未改 PCB/BOM/未 commit；P2 U3.2 左侧仍保留一个局部 +3V3 flag（符合不绕半圈、就地就近）。 |
| 方法集缺什么？ | 已补 P106：局部同网去耦/负载电容必须与目标脚同树共享唯一旗标（不是“有旗标就行”）；晶振负载电容属默认竖直电容、不能保留历史横放；按 world pin 验证库符号偏移（22pF ±15 vs ±20）；晶振标准几何（水平 rail + 竖直电容 + 下方 GND + 节点短分支标签）；用 `assertCapPowerFlagSharing`/`assertCrystalLoadLayout` 自动抓旧反例。 |
| 产物有副作用吗？ | live 最终仅 P1/P2/P3 三页 `.esch2` + `.eprj3` 更新（P4 未改）；E48 终态备份 `design/backups/uno-r3-pre-l118-20261223/` 保留；netMap 逐键不变；过程中 scratch 偏差（±20误设）已在副本内修正，未影响 live；无失败写/脏数据；临时 scratch/探针/调试证据清理，仅留最终 `l118-*` 成果。 |
| 留了什么给人？ | `design/uno-improve/L118-wiring-norms-report.md`（三项改动 + 规范映射 + 证据 + 边界）；AGENTS 17/18/23 更新；`scripts/lib/preflight.js`/`preflight.test.cjs` 新断言+测试；`scripts/build/uno-l118-apply.js`；`evidence/l118-*` 最终证据；`design/snapshots/uno-improve-after-L118-P*.json`；docs/log L-118、pending B-28 关闭、execution-plan §35、journal §41、playbook P106、scripts README、design README 更新；可见窗口 `ec8bd39b…` 打开最终态。 |

---

## 42. 2026-12-23 L-120（UNO 工作标签 L-119）：同网支路“标识 → 电容 → 目标引脚”顺序规范与整改（执行 → 审查）

### 42.1 因果链

| 当时在想什么 | 依据 | 做了什么 | 拿到什么 | 下一步 |
|---|---|---|---|---|
| 用户说 U1.4 VCC 是基准，Y1 和 F1 左侧也应满足“标识—电容—目标脚中间”；这实际要求电容在标识与目标脚之间，而 L-118 只解决了共享旗标/竖直电容 | U1.4：+5V@410—C8@440—U1.4@560 正例；旧 C10：C10@110—VBUS@150—F1@180 标识夹中间；旧 Y1：C3@80—XTAL节点115—Y1@130；顺查旧 C1/C7/C12/C9/C2 也不符 | 先在 AGENTS 23 写 ㉛ 规则与例外、修订㉚标签外侧；在 preflight 增 `assertCapBetweenIdentifierAndPin`（同网图路径经过 capPin 的中间判据）并写正反测试；用旧 L-118 probe 跑新审计确认能抓出 8 项（P1 C10/C1、P2 C7/C12、P3 C3/C4/C9/C2），U1.4/U2.16/C8/C6/C11 正例通过 | `preflight.test.cjs` PASS；旧态审计 8 项 `CAP_NOT_BETWEEN_IDENTIFIER_AND_PIN`（`l119-before-findings.json`）证明规则有效 | 按顺序改 live |
| 如何把每个电容放到标识与目标之间，同时不破坏共享/竖直/居中/文字净空？ | C10/F1：VBUS_IN 需移到 C10 外侧左 75,560；Y1：XTAL 标签节点移到外侧 55,570/230,570；C7：+3V3 移到 C7 外侧左 120,320；C12：+5V 移到 C12 外侧左 35,480 经 35,450；C9：左移 C9 到970,515，+5V 移到外侧右 1015,515 rot180；C2：AREF 移到 C2 外侧右 1085,555；C1：CH_V3 移到 C1 外侧左640,320 | 写 `uno-l119-apply.js` 在 scratch headless 迭代：首版 C12 +5V 放50,480 与 U3.2 +3V3@55,460 符号相撞（放大图确认）→改经35,480/35,450 外侧左；C9 Name 986,490 与+5V文字接近→下移986,470；旗标外移后 P2c1 bbox [35..210] 中心122.5 vs160 dx=-37.5 超容差→加 `shiftClusterInFrame` 整簇右移+30（4实件/7旗标/7线/属性，自由注释不动） | scratch 三次全 ok/save/drc[]；新审计 P1/P2/P3 capOrder 0、framesOffCenter 0、其它0（仅J1代理1）；渲染 C10/C1/P2/U3/C7/C12/晶振/C9/C2 近景通过 | 对 live 应用 |
| live 如何安全落盘？ | 先前教训：备份/live 自身 headless/不并发 probe；并行会话多不能 stop 服务 | 备份 L-118 终态 `uno-r3-pre-l119-20261223`（17文件SHA一致）；live 自身 headless d499… 独立执行 P1/P2/P3（13.3/33.0/21.7s 均 ok=True/errors=[]/drc=[]/save=True）；关闭 headless 重开可见 df872c74… 并 probe | live 最终 37/40、28/19、47/84、1/0、四页DRC0；`l119-final-*` 审计/graph/coincide/DRC全0、netMap与L-118逐键相同40/177；format validate4/4；磁盘mtime 01:44:21/01:44:54/01:45:16；可见probe 37/40、28/19、47/84、1/0、四页DRC[] 与 headless 一致 | 文档关闭 B-30/L-120 |
| 规范怎么一般化、哪些留边界？ | 用户要求完善规范；旧规则只要求共享旗标与竖直，缺顺序 | AGENTS 23㉛（定义/正反例/多电容母线/例外 RESET C13 & 串联C5/机检）、㉚标签外侧修订、落地条；报告说明四原则与坑；边界：新断言未接入generator/Python镜像、J1代理、仅原理图 | 规范+机检+测试+证据闭环；旧反例可复现、新态全0 | 后续样机/EMC/PCB 等另做 |

### 42.2 审查五问

| 问 | 答 |
|---|---|
| 结论站得住吗？ | live 写回 `evidence/l119-live-p1..p3.json`（ok true/errors[]/drc[]/save true，13.3/33.0/21.7s，projectId0651…）；`l119-after-probe.json`+`l119-issue-findings.json`；`l119-final-P{1,2,3,4}-*`；`l119-disk-final-files.json`（4/4 validate ok、sha/mtime）；渲染 `l119-final-P1..P4.png`+5 zooms；可见 `l119-visible-reopen-probe.json` 四页DRC[]计数37/40、28/19、47/84、1/0；`preflight.test.cjs` PASS；旧态 `l119-before-findings.json` 抓出8项。 |
| 哪些推断/未实测？ | 仅原理图，未样机/EMC/热/SPICE；新断言未接入generator/Python镜像（仅preflight/audit层）；J1 pin-hull代理仍余1条已知假阳性需真实bodyBBox；未拍真实GUI截图；未改PCB/BOM/未commit；RESET多分支 C13 与串联耦合 C5 明确作为规则例外保留原拓扑。 |
| 方法集缺什么？ | 已补 P108：顺序判据（标识—电容—目标脚）；标量共享/竖直只是必要条件；外移标识要查异名旗标/标签碰撞（C12 +5V vs U3.2 +3V3；C9 Name vs +5V文字）；外移后按框居中重算 bbox，必要时整簇平移（P2c1 +30）；`assertCapBetweenIdentifierAndPin` 机检。 |
| 产物有副作用吗？ | live 最终 P1/P2/P3 `.esch2`+`.eprj3` 更新（P4未改）；备份`uno-r3-pre-l119-20261223`保留；netMap逐键相同40/177；scratch中揭出的碰撞/居中问题均在写live前修正；无live失败写/脏数据；临时scratch/探针/调试证据已清理，仅保留最终`l119-*`成果+旧态findings。 |
| 留了什么给人？ | `design/uno-improve/L119-routing-order-report.md`（规则、逐项坐标、验收、例外、坑）；AGENTS 23㉚/㉛+落地条；`scripts/lib/preflight.js`/`preflight.test.cjs`新断言测试；`scripts/build/uno-l119-apply.js`；`evidence/l119-*`与`design/snapshots/uno-improve-after-L119-P*.json`；docs/log L-120、pending B-30关闭、execution §36、journal §42、playbook P108、scripts README、design README；可见会话 df872c74… 打开最终态。 |

---

## 43. 2026-12-23 L-163：原理图现状认知规范与 `schematic-brief`（规范补强，无 EDA 写入）

| 问 | 答 |
|---|---|
| 用户问什么/现状缺口？ | 问当前 skill 有没有规范让 AI 用更直接方式了解原理图绘制/设计现状而不直接读文件，或读原理图才最准确。核查 SKILL.md：原理图模式只有生成→真实验收链（snapshot/wire-audit/round-accept/render），缺“先读现状”的集中规范；AGENTS 只有开场读文档/确认会话/snapshot 与零散约束；scripts 有 snapshot/wire-audit/dump-page/dump-all-pages 等，但缺一个通用、一次拿全页概要的只读入口（本轮 l118/l119 每次临时写 probe 即症状）。 |
| 结论是什么/依据？ | 直接读原始 `.eprj3/.esch2` 不是最准确直接的入口：它们是 EDA 内部序列化（path/UUID绑定、可能残留非活动 `.esch2`、导线方向/隐藏自动Name），且本轮先前已实测跨路径复制 `.esch2` 导致页面加载失败；`wire.getAll().line` 分支组是伪几何（AGENTS16），需源 LINE。设计现状=活 API 读出的 netMap（`sch_Netlist.getNetlist()`）、DRC、器件/引脚/NC/attrs、源LINE与renderRegion；需求/额定/未验证边界在design文档，不在图上。 |
| 做了什么？ | 新增只读 `scripts/audit/schematic-brief.js`：自动发现当前 Schematic 所有页、逐页激活读取、恢复原激活页；默认摘要 fields project/pageOrder/netMap/counts/components/netflags/notes/drc；detail:true 加源LINE wireGroups等。实测当前 UNO 可见会话 `007a5cc5…`：14.0s、ok:true、24KB，project0651…、4页pageOrder正确、netMap40/177、DRC0；counts P1 37/15/21/40/40、P2 28/13/14/19/19、P3 47/21/25/84/84、P4 1/0/0/0/0 与L-119终态一致；输出 `evidence/uno-schematic-brief-final.json`；未写工程。SKILL.md、AGENTS 24、playbook P110、scripts README、execution §37、log L-163 落盘。 |
| 未验证/边界？ | 仅对当前 UNO 工程实测；其他工程若有非 Schematic 页/特殊组件可能需扩充字段；brief是认知入口，不替代 wire-audit/graph/coincide/round-accept/preflight/renderRegion；未改 EDA/PCB/BOM；设计意图无法仅从图读出，需结合项目文档。旧 snapshots 只作对比，不能冒充当前状态。 |
| 留了什么？ | SKILL.md“原理图现状认知规范”；AGENTS硬约束24；playbook P110；`scripts/audit/schematic-brief.js`+scripts README；证据 `design/uno-improve/evidence/uno-schematic-brief-final.json`；log L-163/execution §37/journal §43。 |

## §44 · L-165 UNO R3 PCB 从原理图到可回读 DRC0（2026-12-23）
- **当时想法/依据**：用户要检验 skill PCB 部分并按要求画板。先读 SKILL/PCB docs与 live原理图；不修改原件，复制工作副本。
- **做了什么/拿到什么**：活API四页DRC0/40网177连接/49件；副本导入同netMap；列表底层默认2层、空PCB；按 brief/policy 摆49件/写outline+NPTH；自研两层A*路由并针对DRC反馈多轮修复（NC焊盘/圆角接入点/连接器隐藏铜、+5V/RESET/R4局部调整、18处GND stitch/trunk）；最终322线段/87过孔/双面GND fills94/37；关机重开DRC passed0、policy PASS、几何风格126硬角FAIL。
- **因果反思**：规范对“电气连通/DRC/重铺/重开证据”很有效；工具链对从零跨板则仍是手工研究型：无通用导出、schema偏ESP32、policy与几何gate不一致、丝印/DFM缺失。DRC0不是一次生成，而是显示读回+修正循环的产物。
- **下一步**：先做B-31通用工具/规范P0，再谈B-32丝印/制造/样机；本板保持副本为DRC0但不可投板，详见`design/uno-r3-pcb/README.md`与`skill-pcb-gap-review.md`。

## §45 · L-170 UNO R3 PCB 副本收尾（2026-12-23）
- **目标**：用户要求补严 release gate 后把 UNO PCB 整完。先提交 gate 补严 b4fcdb7（无snapshot默认硬FAIL、--allow-partial仅PARTIAL，10项测试OK，已推）。
- **执行**：旧板DRC0但126硬角+无丝印→离线45°切角规划/预览审计通过→backup→清旧322线写448线→rebuild→DRC passed0；丝印按实际pad/via/hole碰撞规划Top47+Bottom55→写入102 strings→referenceSilk errors0 found49/49。关闭重开最终session6d2f06d3：DRC passed0、geometry448线/87孔/2实填pours、snapshot102 strings、统一gate PASS五项ok/releaseReady=true（warning via18/轴对齐49仅advisory）。
- **审查/副作用**：原件只读未改，副本是唯一写入；备份pre-chamfer保留(.gitignore忽略)；未新增铜网表变动，切角仅缩短/新增45线，policy lengths略减仍通过；未改保护/器件。临时脚本在ignored design/_tmp，证据入`design/uno-r3-pcb/evidence`。
- **边界**：任务在系统加载新硬约束25 Kickoff Gate前已完成收尾；其要求确认的板框/孔位/层叠/装配/交付范围仍未获用户明确确认，制造/热/SI/DFM仍OPEN。下一步若出Gerber/投板应先向用户确认Kickoff项。

## §46 · L-171 将最终PCB写回实际工程（2026-12-23）
- 用户要求实际EDA工程也加上；实际原工程live PCB为0件、磁盘400字节，与副本比仅PCB与epj保存时间不同，原理图逐字节同。
- 先备份17文件至design/backups/uno-r3-actual-original-before-writeback，关闭原用户会话007a…，仅复制final PCB/epj后可见重开8ade…。实际活读geometry/snapshot与副本final逐对象相等，DRC passed0、gate PASS五项ok/releaseReady=true；PowerShell BOM曾致snapshot审计JSON读取失败，用utf-8-sig归一后重跑解决，非板问题。
- 原件备份可回滚；原理图未改。制造/热/SI/Kickoff OPEN仍在。

## §47 · L-172 12项布局/丝印反馈与断言闭环（2026-12-23）
- 用户逐项指出真实缺陷；复核旧gate只覆盖policy/geometry/via/ref存在，没有footprint silk硬门、没有默认字号/就近位号/接口标签/机械对称/目标尺寸/孔边距/GND覆盖/优先级。旧releaseReady=true过度乐观，作废。
- 新增layout-quality audit与spec，实测279 errors，全PCB相关70 tests OK；强化gate旧板FAIL layoutQualityChecks。**尚未重排实际板**，后续按58×42新规格做，不能以文档/断言完成冒充PCB整改完成。
