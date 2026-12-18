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
