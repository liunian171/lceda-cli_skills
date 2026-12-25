# AGENTS.md

本文件是本工作区的**协作契约**。本仓库在两台主机间切换：本机（B 机）路径 `D:\666Workplace\LCEDA-Pro`，另一台（A 机）路径 `D:\666WorkSpace\LCEDA\lceda-cli_skills`；任何 AI 以实际 git 根目录为准，先读本文件，再读 `docs/` 下对应文档。

> **连续执行模式（用户 2026-12-22 指令；2026-12-24 校正，优先于本文件及参考 skill 的暂停条款）**：当用户已明确目标、给出整改项或批准（“可以/继续/按这个改/直接改实际工程”都算批准），AI 必须连续执行到用户要求的那一步或交付实质结果，不因“审查阶段待解决流程不自动执行”“Phase 暂停门禁”“待用户确认”“存在未验证项”或“下一步要重布/改动大”而中途停下。证据要求保留：**未验证项必须标注，但标注不等于停止**。只有遇到**当前消息未给出、且只能由用户提供的取舍/事实**、不可逆的对外副作用（下单/打样/上电等）、或用户明确叫停时才停；结果不确定、可能失败不是停止条件——先做最小可验证增量，失败回滚并报原生证据。

> **参考 skill 的 Phase 暂停门禁适用边界（用户 2026-12-22 说明）**：`lceda-layout-skill` 的“逐阶段暂停 / 等用户确认”是 AI 主导 layout 时的流程；当前阶段是在 layout 过程中排查 skills 的缺陷与不足，重点是后面的排查与规范修订，不因该门禁停下。

> **执行纪律（2026-12-24 置顶常驻；R3/R7 的适用范围以本条为准）**：
> 1. **先执行再汇报**：用户已给出整改项或批准（“可以/继续/按这个改/直接改实际工程”都算批准）时，同一轮内必须先调用工具做实质修改并回读。不得只输出“收到／接下来我会……”后结束，不得把已经知道怎么修的问题留成下一轮承诺。**以“诚实汇报未完成”结束、但本轮既无最小增量也无交接文件，同样不允许。**
> 2. **停止条件穷举**：只有①缺只有用户能给的事实或取舍；②未获批的不可逆外部副作用；③用户明确叫停；④工具真实失败且无替代路径。改动大、要重布线、结果可能失败、验收还没全跑完，都不是停止理由；上下文/预算不足按第 6 条办理；必须先做能做的第一个可验证增量。
> 3. **用户质疑是缺陷线索，不是出题**：先查活数据；AI 自己以前写进 brief/plan/标成“FROZEN”的决定不算用户确认。没有依据的旧决定直接认错并纳入本轮整改；不得临时编“靠近负载／线性 LDO 不敏感”等理由替它辩护。确实有依据的取舍要列数据，并说明本轮怎么改。
> 4. **用户点名即授权**：明确要求改当前实际工程、把某件移到背面、移动某件或给某位号腾空间，这些项已经拍板，直接执行；不得再次“重新征询”。写回项目记录时来源记“用户本轮指令（日期）”。局部整改不重走 Kickoff；只有用户没说且改变产品边界的新选择才问。用户明确要求直接改实际工程时，优先于“只在副本／原件不写”的通用条款；写前备份、写后回读，不得用副本同步冒充就地整改。
> 5. **门禁是执行前置，不是停下来的借口**：缺 summary／gate 时，先把用户已给出的决定补记并跑结构门禁，作为本轮第一步；不得一边说“尚未完成”一边停在收尾。OPEN 只用于真实未做的技术签核（热、阻抗、DFM 等），不得把用户已要求且现在就能改的项列成 OPEN。
> 6. **上下文/预算不足的紧急协议（2026-12-24 第二次复发后加）**：自评余下预算不足以完成整个 backlog 时，禁止想“全做完”或“全不做”。①缩小到**第一个硬失败的单一最小单元**（如只做 6 个锐角倒角，不把 U3 重布、丝印全排塞进同一轮）；②一条命令出摘要/产物，不回读巨型 JSON 全文；③若连一个可验证单元也放不下，**先落盘** `design/<project>/handoff-<date>.md`（已完成+证据路径、唯一下一步命令、未完成清单），再用一两句说明 handoff 位置，让新会话从文件续跑；④**只发聊天总结不落盘=违规**。上下文耗尽是可续跑的工程中断，不是任务完成，也不能继续靠用户重复“把剩下的做完”推进。

> **当前环境（2026-12-20，双主机切换，L-075）**：运行模式为 `HALF_OFFLINE`。本机（B 机）活动工程是本地 `.eprj3` 副本 `304c5d4a…`，位于 `D:\666Workplace\LCEDA_WorkSpace\Arduino UNO R3 最小系统板 · 原理图`；另一台（A 机，L-069）为 `06510fed…` @ `D:\666WorkSpace\LCEDA_WorkSpace\Arduino UNO R3 最小系统板 · 原理图`。本地 UUID 随绝对路径重算，以 `getCurrentProjectInfo().uuid` 为准；双主机对照与基线见 `design/local-migration/README.md`。通用流水线见 `scripts/design/README.md`（E38 已完成离线工具链；真实 EDA 写入未验收）。

---

## 一、这是什么

一个**参加「嘉立创EDA AI 驱动硬件开发工具生态热身赛」**（AI Agent 赛道）的工作区。
核心命题：**让 AI 真正操作 EDA 工程**（而不只是给人类写操作说明）。

因此本工作区同时承担两条任务线，对应两种身份。

---

## 二、两种身份

### 身份 1 · CLI 使用者（探索者）

> 在「当前开发 agent 操作 EDA」的场景下，作为 lceda-cli 的使用者，负责**摸清 CLI 支持哪些能力、能力之间能怎么组合**，目的是沉淀一套**经验方法集**，让后来者／其他 AI 用 CLI 开发 EDA 项目时不必重新踩坑。

产出物：`docs/cli-playbook.md`（能力矩阵、可用组合、已知坑、失败模式）。

判断标准：一条经验只有**带可复现的调用片段 + 实际返回**才算沉淀完成。转述、文档抄录、记忆推测都不算。

### 身份 2 · 践行者（实操者）

> 在「完全由 AI 实操原理图和 PCB 设计」的场景下，作为**已总结经验的践行者**，把身份 1 的方法论真正用在工程上；过程中发现方法不够用、或坑没记录全，就回头修订方法集。

产出物：`docs/execution-plan.md` 的推进、`docs/log.md` 的记录、以及对 `docs/cli-playbook.md` 的回写。

判断标准：任何一个「已完成」的结论，必须能指出**用哪次调用、拿到什么返回**支撑。仅有推断不算完成。

#### ★ 核心动作：改动后强制验收闭环

**触发条件（任一成立即必须执行，不得跳过）**

- 用户说「我改了一些导线 / 改了原理图 / 调了一下位置」→ **用户手动改过，AI 必须先审计再谈其他**
- AI 自己执行了任何 `add / remove / modify / set` 类写操作
- 打开工程时发现导线数、网络数与上次记录不一致
- 准备说「已完成」「已修复」之前

**五步动作（缺一步都不算完成）**

| 步 | 动作 | 依据 |
|---|---|---|
| ① | 跑 `scripts/audit/wire-audit.js`，把 `netMap`（网络 → `位号.引脚`）存档为基线 | 几何检查只是第一层，`netMap` 才是电气真相 |
| ② | 逐项看过 `overlap / tJunction / endpoint / crossing / pins.midCross / diffPairShort / labels` | 七类问题成因不同，不能只看总数 |
| ③ | 改动后重跑，**逐键 diff `netMap`**，而不是只比网络数 | 网络数相同也可能成员换了 |
| ④ | 判据：`diffPairShort == 0`；网络数/引脚连接数不少于基线；成员变动必须能逐条解释 | 数量相等 ≠ 等价 |
| ⑤ | 不一致就修，修完回到 ③ 再验一遍 | 修一处坏一处是常态，见 `scripts/README.md` 的闭环 |

**为什么必须做**：本轮实测中，导线几何全部正常（0 重叠、0 T 接、0 端点重合），但
`CC1` 网络把 USB 的 D+ 和 D- 并到了一起——因为一根**折线的拐点**压在了三个引脚上。
只跑几何检查会漏掉；只比网络数也会漏（20 → 18 才是线索）。

**检查层次（三层，缺一层就漏一类问题）**

| 层 | 看什么 | 它能抓到 | 它抓不到 |
|---|---|---|---|
| 几何 | 坐标、重叠、交叉、折点压引脚 | 短路、悬空、视觉错乱 | 网络名被改、引脚属性被改 |
| 网络名 | 导线 `net`、引脚 `net`、`netMap` | 同名合并、断网 | 器件值/封装错误 |
| 器件属性 | `props`、`noConnected`、BOM 字段 | NC 标识缺失、料号缺失 | 布线合理性问题 |

---

### ★ 固定模式：执行 → 审查（两段式，每个完整任务都走）

> 这是本工作区的**标准工作形态**，不是可选步骤：先以身份 2 干活，任务收尾时**换一个身份**回头审。

**为什么固定**：执行者会不自觉地被"我做完了"说服——返回码是 `ok`、画面看着像、数量对得上。审查者不认这些，
只认"能不能指出用哪次调用、拿到什么返回"。两段分开，才可能自己抓到自己的漏洞。

| 段 | 身份 | 干什么 | 允许改产物吗 |
|---|---|---|---|
| 第一段 | 践行者（身份 2） | 按 `execution-plan.md` 的 E 表 + `cli-playbook.md` 的坑干活；每个结论当场标注「调用结果」还是「推断」 | 允许（这就是干活） |
| 第二段 | 审查者 | 回答**五问**并产出三件；当前执行阶段用户发现前阶段未看出的问题时，记录问题，然后自行反过来检查当前经验沉淀/规范中的缺陷与不足，并主动向用户指出 | 允许记录问题与修订经验规范；不因审查停下 |

**审查五问（缺一问都不算审过）**

1. 结论站得住吗？每条"已完成"能不能指到具体调用 + 返回？
2. 哪些是推断而没实测？有没有标「未验证」？
3. 方法集缺什么？这次的坑回写进 `cli-playbook.md` 了吗？
4. 产物有副作用吗？超时的调用、失败的写操作有没有留下脏数据？
5. 留了什么给人？问题登记、待解决流程、失败模式有没有落到文档？

**产出的三件（固定去向）**

| 产出 | 文档 | 内容要求 |
|---|---|---|
| 过程因果链 | `docs/build-journal-<项目>.md`（当前 `-uno-r3`） | 「当时在想什么 → 依据 → 做了什么 → 拿到什么 → 因此下一步做什么」，不是动作清单；**一个硬件项目一份，不混写** |
| 问题现象 | `docs/pending-flows.md` | 现象 + **可复查的出处**（脚本/截图/日志编号）+ 引出哪个流程编号；记录后反查当前经验沉淀/规范缺陷并向用户指出 |

---

## 三、每次对话必须做的事

### 开场（收到任务后，动手前）

1. 读 `AGENTS.md`（本文件）。
2. 读 `docs/competition.md` 确认赛事约束没记错（尤其截止时间、交付要求、赛道锁定）。
3. 读 `docs/cli-playbook.md` 的「已知坑」，**不要重复踩已记录的坑**。
4. 读 `docs/execution-plan.md` 看当前进度到哪一步、上次卡在哪。
5. 判断本次任务属于身份 1 还是身份 2（也可能是两者），在回复开头说明。
6. **确认工程状态**：调 `lceda-pro session list`，确认客户端在跑、目标工程开在哪个会话；不要假设上次的 session id 还有效（headless 会话会随客户端重启消失）。
7. **读 `scripts/README.md`**：先看有没有现成脚本，不要自己现造流程；并确认 `design/snapshots/` 里最新基线是哪个 tag（**当前正式基线为 `after-blind-fix.json`**，57/171/20/86、DRC 0；`clean-baseline.json` 是更早的历史基线）。**任何写操作前先 `snapshot.js` 存基线。**
8. **本轮若要做 PCB**：在任何 PCB 写操作（创建/复制 PCB、`importChanges`、板框/孔、移动器件、布线、铺铜、丝印写入）之前，先读 `docs/pcb-kickoff-checklist.md` 并执行 Kickoff Gate：只读摸清活原理图/已有决定，然后**实际向用户发问**尚未确认的板框/安装孔/接口朝向、层叠/板厂工艺/阻抗、Top-only或双面、电源/保护/热边界、交付/验收范围、丝印/位号政策。发出问题后、用户回复前不得写 PCB；不得用 EDA 默认或 AI 偏好静默开工。详见硬约束 25。

### 过程中（每完成一个有意义的动作）

- 立刻把「指令行为 / 事件 / 结果」追加到 `docs/log.md`，**不要攒到最后补**。
- 凡是 API 调用，记录到**能复现的程度**：会话、类名、方法名、关键参数、返回的关键字段与数值。
- 出现非预期返回（空串、null、超时、ready 为 false），**先记录再排查**——这类现象比成功调用更值钱。
- 发现自己或他人先前的结论错了，立即在 `docs/log.md` 记「更正」，并回写 `docs/cli-playbook.md`。

### 收尾（回复用户前）

1. 自检：本次给出的每个结论，**依据是调用结果还是推断？** 是推断就明确标注「未验证」。
2. 更新 `docs/execution-plan.md` 的状态列。
3. 把新发现的方法或坑回写 `docs/cli-playbook.md`。
4. 清理临时文件（中间 JSON、base64 dump 等），保留截图与结论。
5. 不要留下无用的 headless 会话；不确定用户是否还要用时，先问再关。

---

## 四、硬约束（不可违反）

1. **不修改用户的原始工程**。要动就在副本上动（见 `docs/competition.md` 的工程清单）。
2. **写入类操作前必须说明要改什么**；`deleteProject`、`autoRouting` 等破坏性接口需用户明确同意。
3. **不得虚构 API 能力**。不确定就 `doc api --search` / `--class-name` 查签名，禁止凭印象调用。
4. **不得把「ok:true」当成业务成功**。`invoke` 的信封 `ok` 只代表 JS 跑完了。
5. 赛事规则以官方页面为准；本工作区文档中的规则若有冲突，以官方为准并回写更正。
6. **写操作之后必须跑验收闭环**（见身份 2 的核心动作），且验收要对比 `netMap`，不能只比数量。
7. **不得用 `modify` 做几何还原**。实测它是「合并段」语义，会残留支线、丢段。还原只能用 `remove + add`，见 `scripts/README.md`。
8. **写操作后立即回读的值不可信**。Source 接口异步生效，`modify/get` 后约需 1~2 秒；判断成功必须等待后重读，或用 `getGeometry`。
9. **「我看过截图」必须说明用的哪个接口**。`getCurrentRenderedAreaImage` 会冻结在上一次真实绘制（连截多帧字节全同），
   不能当证据；取画面一律用 `sch_Document.renderRegion`（见 playbook P23、`scripts/audit/render-region.js`）。
10. **短接与断线的判据分家**：连接总数↓ = 断线；连接总数不变而网络数↓、某网络成员暴涨 = 短接（P24）。
11. **禁止端子/标签坐标重合**：任意两个元件引脚端点、任意两个网络标签之间不得 `Δx=0 且 Δy=0`（仅共行/共列允许）。重合引脚只能用零长线，而零长线无法 `Wire.add` 重建、删后 `OVERLAPPIN` fatal；重合标签会叠字/复活。遇重合先改布局或移符号走显式导线（P53/P52），不得用空 stub 绕过。
12. **框是分区边界，不是紧身衣**：框用来把不同功能簇区分开——框内留白（内边距）与簇间留白都要足够，不要紧贴内容；单页簇多/拥挤时**拆图页**（每页 2~3 簇、一页负责一部分功能），而不是压缩框。拆页时桩线可适当加长、器件更分散；网络标签须落所属框内且不压器件本体；跨页网络标签全局同名连通，验收仍以 `netMap` 逐键 0 diff + 每页 DRC/wire-audit/check-coincide 为准（P59）。
13. **明细表规范（2026-12-18 起）：每张电路图页隐藏明细表，整个原理图只留一张专用图页承载明细表**：
   - 所有电路图页（P1~Pn）设 `showTitleBlock=false`（`modifySchematicPageTitleBlock(false)` 须先 `activateDocument` 激活该页并 `save()`）；整幅版心 `[20,20,1150,760]` 可直接铺满，**不再为标题栏留避让区**；
   - 单独建一张专用页（本例 P4「项目明细表」`0fd386047b36706a`）保持 `showTitleBlock=true`，集中展示图框明细表（自动字段 `@Page Name=项目明细表`、`@Page No=4`、`@Page Count=4`），其余页无明细表；
   - 验收必须同时核对：四页 `getSchematicPageInfo().showTitleBlock`（仅专用页 true）、关闭重开四页计数与 DRC 0、`netMap` 逐键 0 diff、**真实 GUI 截图**（`scripts/audit/gui-shot.py`；`renderRegion` 不画图框/明细表）。详见 playbook P61 与 `design/uno-multipage-report-v5.md`。
   - 新建页改名注意：新页标签页开着时 `modifySchematicPageName` 恒返回 false，须先 `closeDocument` 关闭该标签页再改名。
14. **网络标签对齐规范（2026-12-19 起）：同簇/同组的网络标签成列或成行对齐，列内等距**：
   - 成列：锚点 `x` 相同，同列连续组内 `y` 等距（默认间距 10 单位、落 5 单位栅格）；成行：同 `y`、`x` 等距；竖排还是横排由该组引脚/导线走势决定；
   - 实现顺序（风险从低到高）：**设计导线首段长度**让标签初位（= 新线首段中点，P66）落在对齐列 → 或 `Attribute.modify(id,{x,y})` / `scripts/fix/move-netlabel.js` 平挪（零网表风险）→ 重画导线后必须重读标签 id（旧 id 作废、`align` 重置，P48）；**不得为对齐移动器件/导线**；
   - 标签仍受约束 11（两标签不得坐标重合，共行/共列允许）与约束 12（落框内、不压器件本体/引脚名/文字）约束，同网标签不得交叉；
   - 验收：`blind-check.py` 的 B4 `COLUMN_IRREGULAR`（同列 x 散乱度 + y 间距不齐，按 y 间隔 >20 分连续组，P49）为 0 + `wire-audit` labels 无新增 + `renderRegion` 渲染目检；
   - 存量：晶振四网标签（`x=815`，`y=340/350/360/370`，间距 10）为已实测样例（L-030）；其余页尚未按此统一重排（未验证），v7 落盘时统一对齐，不追溯扣旧账。
   - **适用范围（2026-12-20 L-077）**：成列/成行只约束信号 Name 标签；`Power`/`Ground` 等 netflag 不参与标签列对齐，不得为了成列/成行在 flag 前加折线（见 15/17）。
15. **特殊网络用 netflag 符号规范（2026-12-19 起；2026-12-20 L-077 增补“本体背向来线 + 单脚直连优先”）：电源/地等特殊网络用 netflag 符号表达，不用普通 Name 文本标签**：
   - 类型映射（界面菜单 ↔ `ESCH_SourcePrimitiveComponentNetFlagType`，`lceda-pro doc api --class-name ESCH_SourcePrimitiveComponentNetFlagType` 查得）：电源网（菜单 VCC(V) / +5V）→ `Power`；地（地(G)）→ `Ground`；模拟地（模拟地(A)）→ `AnalogGround`；保护地（保护地(P)）→ `ProtectGround`；
   - 写法：每个接点 = 器件引脚 → **单段直线** → 符号锚点（默认 20 单位、且长度 ≥20，见下条直连规则；是否共享符号按约束 17）；符号 pin 不得与器件引脚坐标重合（约束 11）；短线 `net` 写目标网名并入网表，短线自动 Name 用 `valueVisible:false` 隐藏；符号的 `Global Net Name` 必须与目标网名逐字一致；跨页/跨簇同名 netflag 靠 `Global Net Name` 全局连通，不再补 Name 标签；**所有电源类网络（含 `VIN` 等中间电源母线，不只 VCC/+5V/+3V3）统一用 `Power` 符号**，不得用普通文本 Name 标签（L-062 实例：D1.1—`Power VIN` @(110,370)）；
   - **本体必须朝向最后一段来线的反侧（L-077 机判，不得只看默认 rot0）**：取锚点 `A=(ax,ay)` 处同 WIRE 组的最后一段来线 `P→A`（`P` 为另一端）。定义本体方向 `b`：`Power rot0` 向 +y（朝上、引脚在下）、`Power rot180` 向 −y（朝下、引脚在上）；`Ground`/`AnalogGround`/`ProtectGround` `rot0` 向 −y（朝下、引脚在上）、`rot180` 向 +y（朝上、引脚在下）。**竖直来线通过条件（本体背向来线）：`sign(ay−Py) == sign(b.y)`**，等价于 `sign(Py−ay) == −sign(b.y)`；**压线/同侧违例条件：`sign(Py−ay) == sign(b.y)`**（来线另一端 `P` 与本体在锚点同一侧，即 `sign(ay−Py) == −sign(b.y)`）。也就是：走线在锚点哪一侧，本体就必须在锚点的另一侧：
     - 来线从下往上到锚点（`Py<ay`，走线在锚点下方）→ 本体朝上：`Power rot0` / `Ground rot180`；
     - 来线从上往下到锚点（`Py>ay`，走线在锚点上方）→ 本体朝下：`Power rot180` / `Ground rot0`；
     - 多段在锚点汇接时，同组任一段都不得伸入本体半平面；`Power` 水平来线（`Py==ay`）时本体竖直朝上（`rot0`）、`Ground` 水平来线时本体竖直朝下（`rot0`），本体与来线垂直不构成同侧压线，锚点仍是符号最外端连接点；使用其他旋转须渲染目检且不得与来线同侧。反例：GND 锚点在上、线从下方上来却用 `rot0`（本体朝下压线）；Power 锚点在下、线从上方下来却用 `rot0`（本体朝上压线）。
   - **单脚—单 flag 默认单段直线（L-077 机判）**：一个 WIRE 组恰含 1 个器件引脚与 1 个 netflag 时，必须用**单段直线**：`segments.length==1`、正交、与引脚同 `x`（竖直）或同 `y`（水平）、两端点恰为引脚 world 坐标与 flag 锚点、长度 ≥20，并同时满足上条朝向（竖直直连按来向选 rot，见上；例：引脚在上、Power 锚点在下 → 线自上而下 → `Power rot180`；Ground 相反）。不得为了标签成列、躲文字或“看起来整齐”在 flag 前加折线——应先移动/旋转 flag、移动无源属性文字或改直连方向。**折线仅允许以下情形**：① 同网多脚汇树/分支/合流（≥2 个器件引脚或 ≥2 个需共母线的接点）；② 避障（器件本体、异网引脚、既有异网导线、框/页边限制，须写明障碍物）；③ 为共用 1 个电源/地符号且直连会迫使其他同网脚绕行（须按 17 就近/同侧评估，不得仅为省符号绕远线）；④ 共用母线/符号拓扑本身需要。每条折线必须在 `wires[].note` 或审查清单写明允许条件与拓扑/障碍证据；无理由折线判不合格。
   - 接口：`sch_PrimitiveComponent.create(type, net, x, y, rot)` 或 `createNetFlag(type, net, x, y, rot, visible)`；`Power`/`Ground` 已实测（P63/P67），`AnalogGround`/`ProtectGround` 仅 API 枚举确认、写入与几何**未实测**（落盘前先探针，归 E26）；
   - 验收：`netMap` 中该网成员集合正确（逐键 0 diff 或按预期迁移）、DRC 0、`check-coincide` 0、**本体-来线同侧 0 例、单脚—单 flag 无理由折线 0 例**、`renderRegion` 目检符号朝向与文字不压线（Ground rot0 文字中心 `y0−25`、rot180 `y0+25`，Power rot0 `y0+10`，P67/P69）。**DRC 0/netMap 正确不等于可读性合格**（L-077：30 个 flag 中 12 个本体与竖直来线同侧仍 DRC 0）。
16. **导线连通组（WIRE 组）写入语义与真几何口径（2026-12-19 起）**：
   - 一个 WIRE 组 = 一个物理连通树。同组多段必须按「首段 `create([seg], net)`，其余并入段 `create([seg])` **不传 net**」写入；同网再次传 net 会在同组叠加 Name → DRC `ONENETNAME`（P69）。各段须按共享端点连通顺序落盘，T 接/分支先拆段到端点；
   - 所有坐标（器件、符号、线段端点）落 **5 单位栅格**（否则 `NETOBJECTONGRID`）；新导线不得与既有导线端点接触/重叠（会被静默并入旧组叠加 Name），替换旧线用显式 `remove + create`；
   - **分支组（≥2 条 LINE）的 `getAll().line` / `getState_Line()` 是伪几何**（会拼出虚构斜线），几何验收以落盘源数据的 `LINE` 记录为准：`scripts/audit/wire-graph-audit.js`，或 `scripts/audit/round-accept.py --graph`；**E27 已于 L-072 修复**：`wire-audit.js` 也改用源 LINE（单段线看两端点，多 LINE 分支组的段端点均视为合法接线点，只有线段中段压引脚才计 `pins.midCross`），P1/P2 的 `midCross` 假阳性 14/23→0，单链页读数不变；
   - 通用写入：`scripts/fix/apply-netflag-groups.js`（幂等、`dryRun` 预检、源 LINE 回读、Name 唯一并隐藏）；验收：graph 几何全 0 + 每组 Name 恰 1 条且 `valueVisible=false` + DRC 0 + `netMap` 逐键 + `round-accept.py` PASS + 渲染目检。
17. **共享网络标识与就近接地（2026-12-19 起；2026-12-19 L-062 修订就近/同侧原则；2026-12-20 L-077 增补内部短接 canonical）**：
   - **电源类（`Power`：VCC、+5V、+3V3、VIN 等）**：同侧/就近的同网多脚优先用**实线导线连成小树 + 共享 1 个** `Power` 符号；**不得为了共享 1 个符号而绕半圈主要元件（L-115 修订）**——同网引脚跨主要元件两侧时（如 U3.2/U3.4 的 +3V3），优先各引脚组就近使用 `Power` 符号/网络标识，或只在元件一侧做局部小树，**禁止**用环绕主要元件半周的导线把两侧连成一个大环（旧“U3.2—C7.1—U3.4 连树”示例作废）；确实需要环绕时，只允许像 U5 的 CE(pin3)→VOUT(pin6) 那样只包围另一侧“连接电路很少/少引脚”的一端（如 U5 pin4/5），并在 wires[].note/审查清单写明理由并渲染确认；**去耦/滤波电容必须用导线直接连到目标芯片电源引脚**（空间不足先拆违规环绕/改就近符号，不得把电容赶到远处变成孤立符号块；例：C6.1—U2.16 直连、同组共享 1 个 `Power +5V`）；
   - **同网就近合并共享旗标（L-118 修订；E48 后反馈）**：同一局部功能簇内，若去耦/负载/滤波电容的非地端与目标器件/接口电源脚同网且在同一侧/相邻可达，**必须并入目标脚所在的同一 WIRE 树并共享该组唯一的同网 Power 旗标**，不得给电容或局部支路另放第二个同网 Power 旗标（反例：E48 的 C10 自己 `VBUS_IN@75,570` 而 F1.1 已有 `VBUS_IN@150,560`；C7.1 自己 `+3V3@190,350` 而 U3.4 已有 `+3V3@240,460`；正例：C10.1(110,560)—Flag(150,560)—F1.1(180,560) 共用 `VBUS_IN`；C7.1(150,320)—U3.4(210,460)—Flag(240,460) 共用 `+3V3`）。只有被异网引脚/导线交错阻挡（如 U1 pin3..6 的 +5V/GND 交错、J2 pin2/5 +5V 被信号脚隔开）才允许各局部组各自就近放旗标，须注明阻挡物并渲染确认。机检：`assertCapPowerFlagSharing`→`CAP_POWER_FLAG_NOT_SHARED` / `CAP_POWER_TARGET_NOT_SHARED`。
   - **地类（`Ground` / `AnalogGround` / `ProtectGround`）遵循「就近 / 同侧」原则**：**同一侧或同一就近区域**的多个 GND 接点用短实线连成小树 + 共享 1 个地符号；**不同侧或相距较远的 GND 接点不共享同一个地符号**，各自就近放独立地符号，靠 `Global Net Name`（`GND`）全局连通——不得为了「同网只放 1 个符号」用长距离绕线把不同侧的 GND 硬串成一棵树（例：J1 上侧壳地 `Ground` rot180@(390,480)、下侧壳地 `Ground` rot0@(345,290)、B1A12 `Ground` rot0@(220,330) 各自独立不共享；P2 U3 簇 U3.1 左侧 `Ground`@(45,470) 与 C7.2 `Ground`@(150,260) 不共享，L-060/L-062）；
   - 一棵小树 = 一个 WIRE 组、恰 1 个隐藏 Name；同网异地可各自独立符号（靠 `Global Net Name` 同名全局连通）；符号 pin 不得与器件引脚重合（约束 11）：引脚 → 导线 → 符号锚点落线段端点；
   - **单脚—单 flag 与共享符号（L-077 机判）**：单脚接单 flag 仍按 15 用单段直线，不得为了“共享符号”或对齐加折线；只有多脚同网树/共用母线/避障才用折线并写明理由。共用一个符号必须同时满足就近/同侧与可读，不能只因少放一个符号而绕远线；单脚组若被折线改写，先改 flag 位置/朝向而不是加拐点。
   - **内部短接引脚 canonical（L-077 机判）**：器件数据手册/实测确认的内部短接组登记在 `internalConnectedPins`（四脚轻触开关 SW1/SW2：`[["1","2"],["3","4"]]`，即 1–2、3–4 各自内部短接；引脚号与 `pins[].n` 同用字符串）。**每组只取一个代表脚入网**（SW1.1=EN、SW1.3=GND；SW2.1=IO9、SW2.3=GND），**同组余脚显式 NC**（SW1.2/SW1.4/SW2.2/SW2.4；簇规格列入 `ncPins`，落盘 `sch_SourcePin.setNoConnect` 并回读 `noConnected`）；**外部不得重复并线/桥接，同组两脚不得同时写入 `nets[]` 或同一 WIRE 组**；NC 脚不得出现在 `nets[]`/导线端点。未确认内部短接的器件不得假设；同器件引脚并非内部短接却必须外部同网时，按 playbook P86-1 的最后手段处理并写明理由。
   - 通用写入：`scripts/fix/apply-netflag-groups.js`；多组整折线写用一次 `create(完整折线 segs, net)`（P74）；验收：graph 真几何 0 + `check-coincide` 0 + DRC 0 + `netMap` 逐键 + **内部短接每组 ≤1 个入网脚、余脚 NC 回读一致、无外部并线** + 渲染目检（Ground rot0 文字 `y0−25`、rot180 文字 `y0+25`，P69；Power rot0 文字 `y0+10`）。
18. **元件朝向规范（2026-12-19 起；2026-12-20 L-077 修订电容极性机判）：滤波/去耦电容一般竖直摆放，电阻及其他元件横向摆放**：
   - **极性按实际 world pin 与网络判定，不按旋转值判定（L-077 机判）**：去耦/滤波电容（一端口接 `GND`/地类网络）必须竖直（两 world pin 同 `x`），**非地端（电源/信号侧，如 +5V/+3V3/EN）在上、GND 端在下**：`y(非地端) > y(GND端)`（本 EDA world 坐标 y 越大越靠屏幕上方）。非地端优先落在所连电源轨的水平走线上（同高直连），电容本体挂在电源轨**下方**，GND 符号在电容下方就近（`y` 更小）。**仅 `rot∈{90,270}` 不算通过**；若两脚网络对调或出现非地端在下，即极性颠倒。
   - **晶振负载/模拟滤波电容也默认竖直（L-118 明确）**：晶振负载电容（C3/C4 等）、模拟滤波电容与一般去耦/滤波电容同样默认 **竖直 rot270**，非地端（信号/电源）在上、GND 端在下；**GND 网络标识在电容正下方**，上端落在**水平信号走线**上。不得因历史布局把晶振负载电容横放；重画/审查晶振簇或任何含电容的存量簇时必须一并整改（反例：E48 后 C3/C4 仍 rot0 横放，经用户反馈 L-118 才改正）。注意库符号引脚偏移不同：本工程 22pF 晶振电容 C3/C4 为 ±15 world（anchor y=555→上脚570/下脚540），普通 100nF/10µF 为 ±20；一律按实际 world pin 验证，不照抄偏移量。
   - **本库电容方向（实测公式 `world = anchor + R_ccw(rot)·pin`；`pin1=(-20,0)`、`pin2=(20,0)`）**：`R90(-20,0)=(0,-20)` → **`rot90` 把 pin1 放到锚点下方（屏幕下方）、pin2 在上，即 GND 在上、正端在下，极性颠倒**；`R270(-20,0)=(0,+20)` → **`rot270` 才是 pin1 朝上、pin2 朝下**。故非地端是 pin1 时用 **rot270**；非地端是 pin2 时用 rot90；库符号引脚定义不同则按实际 world 坐标重算，不照抄 pin 号。
   - **翻正不能只改 rot**：保持锚点把 rot90 改 rot270 会把 pin1/pin2 接到对方网络（短路/断网）。应把本体下移 40 使非地端引脚留在原电源轨上（例：C1 锚点 `(220,610) rot90` → `(220,570) rot270`，pin1 仍为 `(220,590)` 接 +5V；pin2 到 `(220,550)`，GND 支路重画到其下方），改后 `netMap` 逐键比对。
   - 正确样例：P2 U3 簇 `C7 @(150,300) rot270`：pin1(150,320) 接 `+3V3`、pin2(150,280) 就近 `Ground`@(150,260)（L-062；pin1 y 大于 pin2 y）；C6 `@(1000,395) rot270`：pin1(1000,415) 在 +5V 轨上、pin2(1000,375)、`Ground`@(1000,355)。反例（L-077 审查实测）：ESP32-C3 新工程 C1–C7 全部 rot90，pin1(+5V/+3V3/EN) 的 y 均小于 pin2(GND)，即 GND 在上、正端在下，7/7 颠倒；旧 preflight 只查 rot 枚举所以放行。规范修订不等于工程已修复。
   - **竖直电容的上端对齐与同轴顺序（L-070 补充）**：上端（通常为 pin1、电源/信号侧）应优先落在所连网络的水平走线上，与对应的 IC/电源引脚同一水平线，水平直连，避免额外上下台阶和不必要的直角。同一水平支路上按「IC/源引脚 → 去耦电容 → 电源网络符号」次序排列，**电容在中间、电源符号在最右**；最终例：`U2.16(905,415) → C6.1(1000,415) → Power +5V@(1040,415)`，C1.1 与 U2.4 同在 `y=385`。若引脚定义不同或网络本身是分支树，以实测引脚坐标/拓扑为准，但仍应避免多余台阶与交叉。
   - 电阻、二极管等通常横向（`rotation=0/180`，如 USB 簇 R1~R4 rot180 按连接器脚行对齐）；
   - `sch_PrimitiveComponent.modify(id,{x,y,rotation})` 旋转后引脚坐标与属性文字位置随旋转变化（C7 旋 270 后 Designator 自动到 (165,300)），须按旋转后的实际引脚重取坐标并渲染目检（约束 15/17）；
   - 存量横向滤波电容已由 **E31（L-069）** 收口：P1 C1/C6 已竖放（rot270），P2 C5 随 E30 重画已竖放；后续新重排同类元件按本条执行。
19. **生成期断言（落盘前自检，2026-12-19 起；2026-12-20 L-077 增补 ⑩~⑮ 可机判条款）**：
   - 任何写操作脚本（`scripts/build/*`、`scripts/fix/*`）必须在**落盘前**用断言校验硬约束中可机判的条目，断言失败即中止（`errors[]` 非空、不 `create`、不 `save`）；不得依赖事后 `round-accept` / 审计才暴露问题（源头：开源 skill `b02_build.js` 的 `seg()` 5 栅格断言，b01 一次就报出 `off-grid seg 72,525`）；
   - 最小断言集（括号内为对应硬约束）：① **5 栅格**：器件/符号/线段端点 `x%5==0 且 y%5==0`（16，违者 `NETOBJECTONGRID`）；② **正交非零**：每段 `x1==x2 || y1==y2`、长度 >0、无重复段；③ **组语义**：每组首段带 `net`、并入段不传 `net`，一棵树恰 1 条隐藏 Name（16）；④ **冲突**：新线端点/线段不得与既有导线端点重合或接触，替换须先 `remove`（16）；⑤ **重合**：任意两引脚、任意两标签不得 `Δx=0 且 Δy=0`（11，共行/共列允许）；⑥ **符号**：netflag 类型/rot 枚举、文字偏移（`Power` rot0 文字 `y+10`、`Ground` rot0 `y−25`、rot180 `y+25`），符号 pin 不压器件引脚（15/17）；⑦ **朝向**：滤波/去耦电容竖直（两 world pin 同 `x`）、电阻/二极管横向（18，新画/重画适用）；极性见⑫；⑧ **标签成列**：同列 `x` 相同、`y` 间距 10、落 5 栅格（14）；⑨ **不越框**：器件/导线/标签落所属分区框内并留边距（12）；
   - **L-077 新增断言（同样落盘前执行，`errors[]` 非空即中止）**：
     - ⑩ **netflag 本体背向来线**（15）：对每个 flag 取锚点 `A=(ax,ay)` 处同组来线 `P→A`；竖直来线通过条件 `sign(ay−Py)==sign(bodyDir.y)`（等价 `sign(Py−ay)==−sign(bodyDir.y)`）；压线/同侧违例 `sign(Py−ay)==sign(bodyDir.y)`（`P` 与本体同侧；对应 preflight 错误 `FLAG_BODY_OVERLAPS_WIRE`），`bodyDir`：`Power rot0=+1 / rot180=−1`，`Ground`（含 Analog/Protect）`rot0=−1 / rot180=+1`；同组任一段不得伸入本体半平面；水平来线本体竖直（Power rot0/Ground rot0）不判同侧；其他旋转须有渲染目检记录。反例：GND 线自下而上入锚点却 rot0、Power 线自上而下入锚点却 rot0。
     - ⑪ **单脚—单 flag 直连**（15/17）：WIRE 组恰含 1 个器件引脚 + 1 个 netflag 时，`segments.length==1`、正交、与引脚同 `x` 或同 `y`、两端点恰为引脚 world 坐标与 flag 锚点、长度 ≥20；否则失败（无理由折线见⑭）。
     - ⑫ **电容极性按 world pin 与网络**（18）：`kind=cap`/去耦滤波电容且一端接 `GND` 类网络时，两 world pin 同 `x`（竖直），非地端 `y >` 地端 `y`，GND 符号在电容下方（`y` 更小）；非地端优先与所挂电源轨同高直连、本体在轨下方（L-070）；不得只判 `rot∈{90,270}`。本库 `pin1=(-20,0)`：非地端=pin1 时须 `rot270`（pin1 y=anchor+20），`rot90`（pin1 y=anchor−20）即极性颠倒。
     - ⑬ **内部短接 canonical + NC**（17）：器件带 `internalConnectedPins` 时每组至多一个成员出现在 `nets[]`；若该组入网，其余脚必须在 `ncPins` 且落盘后回读 `noConnected` 为真；同组两脚同网、同一 WIRE 组接触同组两脚、外部并线/桥接、或 `ncPins` 出现在 `nets[]`/导线端点 → 失败。
     - ⑭ **折线理由**（15）：任何 `segments.length>1` 的 WIRE 组须在 `wires[].note`（或簇审查清单）给出 15 的允许条件 ①~④ 之一及障碍/拓扑证据；单脚—单 flag 组无理由折线一律失败；`wires[].note` 仅写“对齐/美观/躲字”不算理由。
     - ⑮ **验收口径**（L-077）：DRC 0 + `netMap` 与 expected 一致 + `round-accept` PASS **不等于合格**；必须同时通过 ⑩~⑭ 与渲染目检（本体/文字不压线、电容非地端在上、无冗余并线）。`expected` 连接数须按 canonical 生成（内部短接余脚不计入必需连接），否则 expected 会自证错误布线。
     - **L-079 新增断言（2026-12-20，详见约束 22，共享 preflight、apply 模板与 `cluster_generator.py` Python 静态镜像均已接入）**：⑯ 标签文字近似包围盒不得压任何器件引脚、pin hull+4pad 或其它标签；⑰ 同排电容 GND 共用符号须落水平中点且组内无离排折线；⑱ 去耦电容须在芯片电源脚同侧；⑲ 内部短接代表脚须为该组距网内其余成员质心最近者；⑳ 器件 `Designator`/`Name` 的 `fontSize` 必须为 `null`（继承默认，禁止继承库符号 6.75 等非默认字号），apply CREATE 自动归一+回读，KEEP/postSave 只读校验；㉑ 同族开关网络出线方向、标签相对节点侧别、开关脚离开侧别须一致。
   - 断言失败输出可读的 `errors[]`（含坐标与规则号）；`invoke` 的 `ok:true` 不等于通过，须 `errors.length===0` 且**回读校验**（源 LINE 段数/网名/Name 数/DRC/save）一致才算落盘成功；
   - 共享断言模块已于 2026-12-19 L-069 抽出：`scripts/lib/preflight.js` + 自测 `scripts/lib/preflight.test.cjs` PASS；composer `scripts/lib/compose_code_file.py` 把 `// @@include ../lib/preflight.js` 内联到 apply 脚本；模板 `scripts/templates/cluster-generator.src.js`；E30/E31 均接入。E32 已完成。**L-077 的 ⑩~⑮ 属 2026-12-20 规范修订；共享 preflight/生成器/schema 的对应整改另行验收，落地状态以整改验收为准，未验收前不得宣称已有这些断言（旧 preflight 只查 rot 枚举，曾放行 7/7 电容颠倒与 12 个 flag 压线）。**
20. **整图/整簇生成器优先于增量补丁（2026-12-19 起）**：
   - 适用：空白页/新工程从零绘制、整簇重画（如 E30 的 P2 c4/c5）、模块实例化；不适用：只挪标签/改文字等零网表风险的小改（走 `move-netlabel.js` 一类增量脚本）；
   - 生成器形态：一份脚本内含 **器件表 → 线段表 → 符号表 → 端口表 → 属性表**，开头显式清理本簇旧物（旧线/旧符号/旧标签），整折线一次 `create(segs, net)` 落盘（约束 16），内置约束 19 断言，结尾回读校验 + DRC + `save()`；可整脚本重跑（幂等、可复现），出错整簇重来而不是逐根打补丁；
   - 实测依据：开源 skill 实验 `experiments/openskill-unor3/scripts/b02_build.js`（31 器件 / 155 段 / 20 netflag / 61 NetPort / 62 属性一次生成，`errors=[]`；v1→b02 整脚本重跑只修 1 处 off-grid，像素差 2.08%）；本仓库 `scripts/build/uno-u3-opt3-p2.js`（删旧 4 线 → 5 组整折线各一次 `create` + netflag，ok true / DRC 0 / save true）；
   - 整簇重画后仍须守电气等价：`netMap` 对写前快照逐键 0 diff（或按预期迁移）+ `round-accept.py` PASS + 渲染目检；增量补丁路径必须先 `snapshot.js` 存基线并逐键比对。
21. **多分支网络标签的专用支线（stub）规范（2026-12-19 L-070 起）**：
   - **何时适用**：同一 WIRE 连通树在一簇内有 T 接/多级分支（3 个及以上汇接端），且网络名还要直观预示“其他簇/其他页同名会连到这里”（如 RESET 连 R5.1、C5.2、SW1.1、SW1.2，并在别处连 J2.3/J6.5/U1.29；U2.13 属 DTR，经 C5.1→C5.2 耦合到 RESET）。此时不要把文本 Name 放在通往某个器件的单段主干中间——虽然电气上属于同一 WIRE 组，视觉上会被误读为那条支路/那个器件的专属网络名（旧 RESET 在 (380,590) 的 R5→汇接点竖段上就是反例）。
   - **做法**：从主节点（通常是三岔汇接点）向空白侧引一段不接器件引脚的专用短支线（stub，端点落 5 栅格、不越框边距）；Name 锚点放支线末端/支线上，parent 仍是该 WIRE 组；只保留 1 个可见 Name（其余自动 Name 隐藏），不额外增加第二个网络属性。本轮：三岔点 (380,550) 向左至 (350,550)，Name=(350,550)，与 `RESET` 同 parent、netMap 不变。
   - **例外**：纯点对点（2 脚、无分支）线段可把 Name 放中点；局部、无多分支的网络无需专用支线；Power/Ground 按约束 15 用 netflag 符号，不另放文本 Name。
   - **与约束 14 的关系**：优先兼顾成列/成行；当对齐会把标签放回多支路主干、造成语义误读时，以专用支线和分支语义优先，不强挪到错误线段。
   - **写入/验证**：一次 `create(整棵树的 segs, net)`，每个分支节点都必须是段端点。实测 `Wire.create` 对「十字四岔单节点（一个节点度 4）」会 `create failed!`；应改成两个三岔节点或把第三支路从下一节点引下（本轮 RESET 新拓扑 8 段：三岔 (380,550) 为上/右/左，C5.2 下引到 (420,480) 再分 SW1.1/SW1.2）。改动前必须有备份；失败立即恢复，不在活工程上反复删建。
   - **L-077 修订（内部短接）**：本节 RESET 同时接 SW1.1、SW1.2 的两臂分支是 UNO 历史拓扑，只作“多分支专用支线”示意；对 1–2/3–4 内部短接的四脚按键，新规范按约束 17 每组只取一个代表脚入网、同组余脚显式 NC，不得照抄该两臂并线。专用支线规则仍适用于其他多分支网络（如 RESET 的 R5/C5/J2/J6/U1 节点）。

22. **图纸可读性与同族一致性规范（2026-12-20 L-079 起，C3 七项反馈沉淀）**：
   - **标签文字框净空**：网络 Name 标签文字框不得覆盖任何器件引脚端点或器件 pin hull（按默认字号 10、字宽约 4.6×字符数、锚点左下估算；rot90/270 另目检）。8 字符级长标签禁止放在器件旁短线的中点；放不下就挪到远端/加专用空白支线，或改布局，不得靠肉眼“看着差不多”。
   - **同排电容 GND 共用符号居中**：≥2 个竖直去耦/滤波电容的 GND 脚在同一水平行且共用 1 个地符号时，地符号锚点必须落在该排 GND 脚水平中点（多电容取最左/最右脚中点），汇接导线保持同一 y 的水平直连；不得把符号偏置在排侧，也不得为凑符号加竖直/水平折线。
   - **去耦电容同侧就近**：去耦电容必须放在其供电芯片电源脚所在侧的紧邻区域（引脚在芯片左侧则电容在左侧；右侧同理），上端与电源脚/电源轨同高，不能放到芯片正下方或对侧；同侧仍须满足约束 18 的极性、上端同高与“IC/源脚 → 电容 → 电源符号”次序。若同侧空间不足，优先调整同簇布局/标签，不得把电容甩到下方。
   - **按键/多单元同族网络一致化**：共享相同拓扑的两个开关/同族网络（如 EN 与 IO9）必须复用同一布线范式：代表脚出线方向朝该网其余成员质心一侧、同族标签位于最近分支节点同一侧（例如都在右）且相对节点方向一致；不得一个标签在左一个在右、一个向下一个向左。
   - **内部短接代表脚就近**：约束 17 的“每组只取一个代表脚”同时要求选**离该网其余成员最近/布线最顺**的脚（以该网其余成员质心曼哈顿距离最小判定）；若右侧走线而左侧脚更远，应改用右侧脚入网、同组另一脚 NC，不得机械固定 pin1/pin3。
   - **L-079 生成期断言（scripts/lib/preflight.js 已实现并接入 apply 模板；`cluster_generator.py` 的 Python 静态镜像 ⑯~⑲/㉑ 已接入 `normalize_and_validate`，⑳ 字号归一只在真实 EDA apply 侧）**：⑯ `assertLabelClearance`（`LABEL_TEXT_OVERLAPS_PIN` / `LABEL_TEXT_OVERLAPS_COMPONENT` / `LABEL_TEXT_OVERLAPS_LABEL`）；⑰ `assertCapGroundRow`（`CAP_GND_FLAG_NOT_CENTERED` / `CAP_GND_NODE_DOGLEG`）；⑱ `assertDecouplingCapSide`（`DECOUPLING_CAP_WRONG_SIDE`）；⑲ `assertInternalShortRepresentative`（按其余成员质心，`INTERNAL_SHORT_REPRESENTATIVE_NOT_NEAREST`）；⑳ `assertDefaultFont`（器件 `Designator`/`Name` 的 `fontSize` 必须为 `null` 继承默认，`ATTR_FONT_NOT_DEFAULT`；apply 模板 CREATE 读到非 null 时调用 `sch_PrimitiveAttribute.modify(id,{fontSize:null})` 回读归一并写 `fontOps/fontReadback/readback.fonts`，KEEP/postSave 只读校验）；㉑ `assertSwitchNetStyle`（`SWITCH_NET_APPROACH_AGAINST_NET` / `SWITCH_NET_APPROACH_SIDE_INCONSISTENT` / `SWITCH_NET_LABEL_SIDE_INCONSISTENT`）。
   - **验收边界**：L-079 断言已离线测试（Node preflight PASS、Python 297 tests OK，含 C3 旧簇规格静态镜像回归）并给 C3 旧规格机判出全部七类问题。L-079 轮只完成断言/规范；**E42/B-21 已于 L-081 用户批准后完成真实 C3 工程就地整改**（26 件/25 网/97 连接/6 NC，四页 DRC 0、round-accept PASS、L-079 活页审计 20→0、渲染目检通过；详见 `design/esp32c3-minimal/README.md`、P89）。涉及库符号自带字号、同侧布局重排时，改后仍须 snapshot→回读→DRC→gate→渲染目检，不只看断言 0 error。

23. **画后可读性、簇归属、构图与活页审计规范（2026-12-22 L-115 起，UNO R3 七条画后反馈沉淀；2026-12-23 L-118 增补共享旗标/晶振布局；L-119 增补同网支路顺序）**：
   - **适用范围**：适用于**原理图整页（含历史存量页、手写 apply、增量补丁、生成器）**，不只新簇生成器。任何 add/remove/modify/move 落盘后，必须在**真实活页**上跑以下检查（新增 preflight 断言在 `scripts/lib/preflight.js`；测试在 `preflight.test.cjs`；未接入/未自动化的条目列入人工审查清单）。`wire-audit`/`wire-graph-audit`/`check-coincide`/DRC 0 只是必要条件，**不得当成可读性总体通过**。
   - **㉒ 特殊网络全页用 netflag（规则 15/17 的机检落地）**：所有电源/地/`VIN` 等特殊网络（至少 `+5V`、`+3V3`、`GND`、`VIN`）在**所有页面、所有既有/新增引脚**上必须用对应 `Power`/`Ground` 符号表达，**不得用可见普通 Name 文本标签**；`GND` 类必须 Ground 类 flag，电源类必须 Power flag。`assertSpecialNetSymbols(labels, flags)` → `POWER_NET_USES_NAME_LABEL` / `SPECIAL_NET_WRONG_FLAG_TYPE`；例：U1.4/U1.6/U1.18 的 +5V Name、U1 GND、P3 J2–J6 电源脚 Name 都必须清零（含存量；P1 的 GND Name @355,475 同查）。
   - **㉓ 同网局部共享树 + 跨区分支（网络标签/连通表达）**：同一功能簇内同网的多脚（尤其晶振 Y1 两端与负载电容 C3/C4）必须用**显式导线连成一棵本地 WIRE 树**，本地只保留**一个可见 Name**；需要连到簇外/其它页（或 PCB 上其它同名标签）时，从树节点引出**专用分支/端口**，把网络名放在分支末端（XTAL1/XTAL2 在分支末端）；**禁止**每个引脚各自放一个同名独立短桩标签冒充“共享网络”。`assertLocalNetSharedTree(net, localPins, groups, labels)` → `LOCAL_NET_NOT_SHARED_TREE` / `LOCAL_NET_LABEL_COUNT`；分支/端口的语义清晰度仍需渲染审查。
   - **㉔ 从属元件成簇就近（禁止视觉孤岛）**：保护/滤波/上拉等小器件（如 C10、C12、R10/R11）必须放在**它所服务的器件/接口**旁并与之处于同一局部簇（能直接看清归属）；不得放到框角/空白区靠全局网络符号远程相连而成了另一个孤岛。默认 pin hull 间隙判据 `assertClusterProximity`→`COMPONENT_CLUSTER_TOO_FAR`（启发式阈值 80 单位；从属关系由调用者/审查清单明确，如 C10→USB 保护簇 F1/D2/U5、C12→U3、R10/R11→J7）。
   - **㉕ 禁止跨主要元件半圈环绕（详见修订后的 17）**：同网引脚若在主要元件两侧，优先各脚就近 Power/网络标识或单侧局部小树，**不得绕半圈把元件围在大环里**（U3 +3V3 大环是反例）；只允许 U5 CE→VOUT 这类只包围少连接侧（pin4/5）的环绕并注明理由。此条暂无自动断言，列入人工审查清单 + 渲染目检。
   - **㉖ 框内电路居中均衡**：一个框内的电路应尽量处于框中心。计算内容 bbox 时计入**电路图元**：实际器件/保护器件的引脚与锚点、netflag、导线端点、可见信号标签（含 flag 文本）；**不计入自由说明文字/标题/注释**（L-116 明确：不能用框顶注释当“配重”让偏下的电路 bbox 看起来居中）。每次新增/移动后重算并整体重排，不得只把新件塞进框顶/框底造成电路偏心。默认容差：`|dx|≤max(25,10%×框宽)`、`|dy|≤max(25,10%×框高)`，并记录四边边距；同框多簇按电路整体居中或均匀分布。`assertFrameCentering(points, frame)`→`FRAME_CONTENT_NOT_CENTERED`（调用方只传电路点）。
   - **㉗ 导线不得穿器件本体/符号；电源轨与去耦避让**：任何导线不得穿过/贴压器件本体、符号本体或引脚名/位号文字（端点接该器件引脚属合法连接；优先使用真实 symbol `bodyBBox`，缺省用 pin hull+pad 代理，连接器耳/壳线等代理假阳性需复核）。`assertWireBodyClearance(segs, comps)`→`WIRE_CROSSES_COMPONENT_BODY`；典型反例：U2.13 DTR 线 (905,385→965,385) 穿过 C11 本体。去耦/电源轨摆放前先检查同侧所有信号引线/文字净空；空间不足应延长电源轨/旗标或移动电容（如 U2.16→C11→C6→`+5V` 轨向右延长），不得把电容压在异网信号线上。
   - **㉘ 默认字号全量归零（规则 19⑳/22 的活页落地）**：对所有现存器件（包括 U2、C6、C7 等库符号自带 6.75 的位号）的 `Designator` 与 `Name`（含隐藏 Name）`fontSize` 必须为 `null`；只改 Name 值/可见性时也要复核同器件 Designator/Name 与全页。`assertDefaultFont(attrs)`→`ATTR_FONT_NOT_DEFAULT`；在落盘后全页跑，不只新簇 CREATE。
   - **㉙ 同网就近共享同一旗标（L-118 增补）**：局部同簇同网（尤其去耦/负载电容非地端与所服务器件的电源/输出脚）必须并入同一 WIRE 树、共享该组唯一同网 Power 旗标；重复/隔离的同网旗标视为可读性缺陷。详见修订后的 17 与 `assertCapPowerFlagSharing`→`CAP_POWER_FLAG_NOT_SHARED` / `CAP_POWER_TARGET_NOT_SHARED`（需传 caps `{ref,net,pin,group}`、含 pins/flags 的 groups 与 opts.targets；旗标须在同组，组内还需含目标器件脚）。
   - **㉚ 晶振 Pierce 基准布局与平直走线（L-118 增补；L-119 顺序修订）**：Y1 水平放置；负载电容 C3/C4 **竖直 rot270**，上端信号脚与 Y1 对应脚在**同一水平 y = 顶部水平走线**上直连，下端 GND 脚直接向下接就近 Ground 旗标（锚点正下方、垂直距离≥20）；本地同网只留一个可见 `XTAL1/XTAL2` 标签，放在从水平线节点引出的**短垂直分支末端**。**L-119 起标签节点必须在电容外侧（标识侧）**：XTAL1 左外侧 `label(55,600) 节点(55,570) — C3(80,570) — Y1.1(130,570)`；XTAL2 右外侧 `Y1.2(170,570) — C4(215,570) — 标签节点(230,570)/label(230,600)`；**不得把标签分支夹在电容与 Y1 之间**（L-118 旧 XTAL1@115,600、XTAL2@195,600 反例）。**禁止**为接负载电容绕行 Y1/电容外围绕圈或做多折弯环线。机检 `assertCrystalLoadLayout`→`CRYSTAL_LOAD_CAP_NOT_VERTICAL` / `CRYSTAL_LOAD_GND_NOT_BELOW` / `CRYSTAL_LOAD_NOT_ON_HORIZONTAL_RAIL` / `CRYSTAL_LOAD_ROUTE_NOT_HORIZONTAL` / `CRYSTAL_LABEL_NOT_ON_BRANCH`（输入 `{net,y1Pin,cap:{ref,signal,gnd},gndFlag,segs,labels}`；检查 signal 在 gnd 正上方同 x、GND flag 正下方、Y1 与 cap.signal 同 y、组内 cap.signal→Y1 pin 路径段全部水平共线、标签在离开水平主干的专用分支末端；L-119 放宽为分支可挂在电容外侧的 rail 节点，顺序另由 `assertCapBetweenIdentifierAndPin` 判定）。
   - **㉛ 同网局部支路顺序：网络标识 → 电容 → 目标引脚（L-119 增补，用户 2026-12-23 反馈）**：对同一网络上的局部简单支路（去耦/负载/局部滤波电容，典型为单个电容、一个网络标识与一个目标器件引脚），若该支路上同时出现**电容**、**电源/地网络标识（Power/Ground 旗标）或网络标签（Name）**、以及**另一个需连接的器件引脚**，则一般应让**电容位于网络标识与目标器件引脚之间**：沿从标识到目标引脚的导线路径顺序为 `标识（旗标或标签） → 电容接入脚 → 目标器件引脚（如 IC 电源/输入脚、晶振脚）`。**禁止**把旗标/标签夹在电容与目标引脚之间（如旧 C10：电容110—VBUS_IN@150—F1.1@180；旧 Y1：C3@80—标签节点115—Y1.1@130；旧 C12：C12@50—旗标节点75（由185,400引来）—U3.3@100；旧 C9：U1.18@900—+5V节点970—C9@1000；旧 C2：U1.20@900—AREF@975—C2@1050；旧 C1：C1@665—CH_V3@760—U2.4@790）；也禁止把标识放在目标脚与电容之间使电容落在标识外侧。**基准正例**：U1.4 VCC：`Power +5V@(410,645) — C8.1(440,645) — U1.4(560,645)`（标识在左、电容居中、IC脚在右，同在一条水平线）；U2.16 +5V：`flag1105 — C6(1060) — C11(990) — U2.16(880)`（母线上可串多个电容，电容均在 flag 与引脚之间）。**L-119 整改后的正例**：C10/F1：`VBUS_IN@(75,560) — C10.1(110,560) — F1.1(180,560)`；Y1：`XTAL1标签(55,600)/节点(55,570) — C3(80,570) — Y1.1(130,570)`、`Y1.2(170,570) — C4(215,570) — XTAL2标签(230,600)/节点(230,570)`；C7/U3.4（P2 c1 整体 +30x 后）：`+3V3@(150,320) — C7.1(180,320) — (240,320) — U3.4(240,460)`；C12/U3.3：`+5V@(65,480) — (65,450) — C12.1(80,450) — (105,450) — U3.3(130,450)`（D1.2 支路从105,450分支：105,400—215,400—215,370—200,370，路径同样经过 C12.1；右移+30前的中间坐标见报告 §3.4–3.6）；U1.18/C9：`U1.18(900,535) — C9(970,535) — (1015,535/515) — +5V@(1015,515)`；C2/AREF：`U1.20(900,555) — C2.1(1050,555) — AREF标签(1085,555)`；C1/CH_V3：`CH_V3标签(640,320)/节点(640,295) — C1.1(665,295) — U2.4(790,295)`。**例外/边界**：多分支复杂信号网（如 RESET 树上的滤波电容 C13，有多个远端分支、无单一“另一端”）、串联耦合电容（如 C5 DTR/RESET）不强行套用单一路径顺序；但简单局部去耦/基准/晶振负载必须具备上述顺序。**机检**：`assertCapBetweenIdentifierAndPin(items)` → `CAP_NOT_BETWEEN_IDENTIFIER_AND_PIN`（或输入缺标识/目标 `CAP_IDENTIFIER_OR_TARGET_MISSING`）；输入 `{net,ref,capPin:{x,y},identifiers:[{kind:'flag'|'label',name,x,y}],targets:[{ref,pin,x,y}],segs:[[x1,y1,x2,y2],...]}`；在 segs 构成同网图（在节点处切分线段）中，要求存在一个标识节点与一个目标器件引脚节点，使 `capPin` 节点位于二者之间路径上且不等于两端；E48/L-118 旧态被该断言抓出 8 项：P1 C1,C10；P2 C7,C12；P3 C2,C3,C4,C9（`evidence/l119-before-findings.json` 保留），L-119 后全 0。
   - **L-115 断言与测试落地边界**：`assertSpecialNetSymbols`、`assertLocalNetSharedTree`、`assertClusterProximity`、`assertFrameCentering`、`assertWireBodyClearance` 已在 `scripts/lib/preflight.js` 导出并由 `scripts/lib/preflight.test.cjs` 覆盖（Node PASS）；`assertDefaultFont` 已有。以上尚未全部接入 `cluster-generator.src.js` 模板/`cluster_generator.py` 镜像；自动断言不覆盖“跨区分支/端口语义、从属关系判定、环绕例外判断、渲染净空”等，需人工审查清单 + renderRegion 目检。L-115 对 UNO R3 的 7 条问题只做归类/排查/补规范，**原理图整改登记 `pending-flows.md` B-27 / `execution-plan.md` E48，未开始**；详见 `design/uno-improve/L115-post-drawing-review.md`。
   - **L-118 增补断言落地（2026-12-23）**：`assertCapPowerFlagSharing`、`assertCrystalLoadLayout` 已在 `scripts/lib/preflight.js` 导出并由 `scripts/lib/preflight.test.cjs` 覆盖（`node scripts/lib/preflight.test.cjs` PASS）；两规则只针对局部电源电容与晶振簇，尚未接入 generator 模板/Python 镜像。L-118 对 UNO R3 的 C10/C7 旗标合并与晶振重画已完成并真实落盘：`design/uno-improve/L118-wiring-norms-report.md`、`scripts/build/uno-l118-apply.js`、`evidence/l118-*`；E48/B-27 已关闭。
   - **L-119 增补断言落地（2026-12-23）**：`assertCapBetweenIdentifierAndPin` 已在 `scripts/lib/preflight.js` 导出并由 `scripts/lib/preflight.test.cjs` 正反测试覆盖（C10/U1.4/Y1/C12 正反例；`node scripts/lib/preflight.test.cjs` PASS）；尚未接入 generator 模板/Python 镜像。L-119 对 P1 C10/C1、P2 C7/C12（并将整个 c1 电路右移 30 保持框居中）、P3 C3/C4/C9/C2 的顺序整改已完成并真实 live 落盘：`design/uno-improve/L119-routing-order-report.md`、`scripts/build/uno-l119-apply.js`、`evidence/l119-*`；`l119-issue-findings.json` capOrder 全 0，仅 P1 J1 pin-hull 代理已知假阳性 1 条。

24. **原理图现状认知规范：先读活页结构化摘要，不直接读原始原理图文件（2026-12-23 L-163）**：
   - **标准入口**：只读/改动前先运行 `lceda-pro invoke --session <sid> --timeout 180000 --code-file scripts/audit/schematic-brief.js --args '{"detail":false}' > design/<project>-schematic-brief.json`；它自动发现当前 Schematic 所有页，逐页读取并恢复原激活页，输出 `schema:"schematic-brief/v1"`：`project`、`pageOrder`、`netMap`（来自 `sch_Netlist.getNetlist()`，net → `位号.引脚`）、每页 `counts`、`components`（位号/值/name/world x,y/rot + 每脚 pinNumber/pinName/world坐标/NC）、`netflags`、`drc{total,byType,items}`、`notes`；`detail:true` 额外给 `wireGroups`（活 API `getDocumentSource('active')` 的源 LINE 真几何+Name 标签）、`frames`、`labels`。**先摘要，再决定是否打开细节；不要靠旧快照或猜当前图。**
   - **答案口径/准确度层级**：活工程 API 结构化摘要（`schematic-brief` + `netMap` + DRC）＞ 活工程源 LINE/专用审计（`wire-audit.js`、`wire-graph-audit.js`、`check-coincide.js`、`preflight.js`）＞ 已存 `design/snapshots/*.json` 历史基线（仅用于对比，不得冒充当前）＞ 直接解析原始 `.esch2`（只作备份/哈希/`format validate --lenient`/Git diff 辅助，不作现状唯一依据）。`wire.getAll().line` 对分支组是伪几何，几何结论必须用源 LINE；视觉可读性用 `renderRegion`，不能用会冻结旧帧的 `getCurrentRenderedAreaImage`；设计需求/选型理由看 `design/` 报告/requirements/执行表，不把推断当图上事实。
   - **为什么不直接读 `.eprj3/.esch2`**：原始文件是 EDA 内部序列化（本地工程含 path/UUID 绑定、目录可能残留非活动 `.esch2`、导线方向/自动隐藏 Name 等落盘表示），直接解析易把非活动文件/旧缓存/自动名当事实；跨路径复制 `.esch2` 甚至会页面加载失败（P105）。需要真实几何时经活 API `getDocumentSource` 取当前活动页源 LINE，不绕过 EDA 解析磁盘文件。
   - **写前写后**：写前 `schematic-brief` + `snapshot.js` 存基线；写后重新 `schematic-brief` + 完整验收链，逐键 diff `netMap`。摘要只解决“先看懂当前图”，不替代 wire-audit/graph/coincide/round-accept/preflight/renderRegion 目检；`invoke ok:true`/`drc.total=0`/计数一致不是完成。完整方法见 `SKILL.md`“原理图现状认知规范”与 `docs/cli-playbook.md` P110。

25. **PCB 开画前先问再做（Kickoff Gate；2026-12-23 L-165/L-169 起，P0 对话门）**：
   - 读原理图/网表只获得电气事实，不等于获授权决定板框、层叠、装配或验收。**任何 PCB 写操作之前**（`createPcb`/复制、`pcb_Document.importChanges`、板框/孔、摆放、走线、铺铜、丝印）先读 `docs/pcb-kickoff-checklist.md`，用只读 API 查活原理图摘要/netMap/DRC/封装、项目 Brief 与已有决定，并区分“已有明确来源的确认”“仍需用户决定”“AI可自主执行”。
   - **必须实际发问且等回复的项（无上游记录/授权时）**：K1 板框尺寸/形状/圆角/安装孔位置/接口边与朝向/按键LED测试点位置/外壳/面包板或扩展板兼容；K2 2层或4层/材料/板厚/铜厚/表面处理/板厂工艺/受控阻抗/Top-only或双面；K3 电源输入范围/负载电流/同时供电限制/环境温度/保护是否冻结/热与载流预算；K4 USB等关键信号的速率/阻抗/差分等长/参考面/EMI隔离；K5 本轮交付范围与验收（G4a仅布局、DRC0样机、完整 release gate、Gerber/BOM/坐标/3D/DFM等）及允许的waiver/OPEN；K6 丝印/使用警告/脚名/可见位号或隐藏补偿政策。一次问完实际未决项（≤5组为宜，每项给推荐候选+影响），可用 `ask_user_question`；已在项目文档明确 FROZEN 的不要重复问。
   - **发出提问后，在用户回复前，只读可继续，有写入 PCB 的动作一律不得执行**；不得静默采用 EDA 默认2层/默认叠层/默认规则、模板值或 AI 偏好的尺寸、孔位、装配面。用户明确回复“你来定/按推荐”才可代定，必须记录为 **AI决定（非用户确认）**并保留相应风险OPEN；回答/授权写入项目 `pcb-design-brief.md` 决策表（来源/日期）与 `docs/log.md` 后才可进入 G4a。发现新的板框/层数/叠层/保护变更，回本门补问并升 Brief 版本。
   - **与连续执行模式的关系**：该模式只免“审查式阶段暂停”；本门是向用户索取未决的产品/工艺/交付决策，不是审查暂停，不得以“按流程自动执行”“未验证不等于停止”为由跳过。L-165 反例：读完 UNO R3 原理图后未问板框/层叠/装配/验收，直接自选 2层/68.58×53.34mm/4孔/Top-only 并导入布线，虽做到DRC0但决策无用户确认、丝印/制造范围未冻结——根因是 SKILL 标准流程从 G4b 写起缺开画前提问门；L-169 已在 SKILL.md PCB 模式开头、流程文档 G3→G4a、Brief 模板加此强制门并新增 `docs/pcb-kickoff-checklist.md`。
26. **原理图生命周期门禁（2026-12-25 起，详见 `docs/schematic-workflow.md`）**：
   - 整体链路：P0 `schematic-requirements-summary.md` → 选型（`requirements_to_selection.py` → `selection.json`/BOM/理由/unresolved）→ wiring-plan/page-plan/cluster → 真实 EDA 写入与验收 → **原理图完成报告** `design/<project>/schematic-design-report.md`（`schematic-lifecycle-gate.py --kind report`）→ 之后任何变更先过 **ECO**（`--kind eco --mode plan`）并在验证后关闭（`--mode close`）。
   - 型号/料号/值、位号、功能/拓扑/网表/引脚映射/封装变更必须先建 ECO；更新 summary/selection、重跑门禁/流水线、备份与实际验收后关闭。**PCB 已开工时** `pcb_started: true`，`function/topology/part/ref` 的 `affects` 必须含 `pcb`；同步 PCB 封装/网表/走线/孔/铺铜/位号/丝印并重跑 PCB DRC/几何/policy/布局质量/release gate；`evidence_types` 至少含 `netmap/drc/pcb-drc/pcb-release-gate`。不能只改原理图或只改 PCB。
   - 门禁只查结构/版本/确认/证据存在，不替代技术正确性；不得编造型号/LCSC/MPN/封装/引脚；目录缺证据时 `unresolved/OPEN`。用户明确指令即确认，直接记入并要求真实证据，不重复征询。
27. **PCB 生命周期门禁与过程合规保障（2026-12-25 起，详见 `docs/pcb-workflow.md`）**：
   - 整体流程：P0 `pcb-requirements-summary.md` + Kickoff → G4a 布局冻结 → G4b 布线/铺铜 → release gate/专项 → PCB 完成报告（`pcb-lifecycle-gate.py --kind report`）→ PCB ECO（`--kind eco --mode plan|close`）。完成报告需 status complete、requirements/policy/plan/layout-spec 路径、9 节非空、prepared/verified、evidence_types 至少 pcb-drc/geometry/routing-policy/layout-quality/release-gate/render、evidence 文件真实存在。
   - 绘制过程：写前读 requirements/policy/spec/plan + 活读快照/几何/DRC + 预检 + 备份；一次只做一个最小目标；按优先级（placementOrder/routingOrder/criticalNets）执行，关键网锁定，不降阈值；写后同轮回读、重建铺铜、native DRC、geometry/policy/布局质量等审计并与基线 diff；失败回滚，不做半同步。DRC0/policy/geometry 单项不是整板 PASS；未知/无证据专项写 OPEN/EST；`invoke ok:true` 只代表调用完。
   - PCB ECO：任何 layout/routing/pour/silk/policy/footprint/mechanical/stackup 变更及原理图 ECO 影响 PCB 时，先过 plan；`affects` 含 pcb；机械/叠层须 `requires_kickoff:true`；涉及原理图/网表/型号/位号/封装/引脚须 `requires_schematic_change:true` + 引用已 verified/closed 的 schematic ECO + close 证据 netmap/drc；PCB close 至少 pcb-drc/geometry/release-gate，涉及布局/布线/铺铜/丝印/封装加 render。失败回滚；G6 下单/打样仍需用户另批。
   - 合规保障不靠 AI 记忆：规范写进 policy/plan/spec，用共享断言/审计 + 每轮证据；不能机检的明确 OPEN/人工审查，不把无报错当 PASS；规则缺口回写脚本/测试。没有 report gate/ECO 通过不得宣称 PCB 完成或变更完成。
---

## 五、文档地图

| 文件 | 作用 | 谁维护 |
|---|---|---|
| `README.md` | 仓库门面：有什么、标准闭环、当前状态 | 随仓库结构更新 |
| `AGENTS.md` | 本文件，协作契约 | 人工确认后修改 |
| `docs/git-workflow.md` | **commit 规范 / 分支约定 / 与 EDA 备份的定位对比** | 改流程时同步 |
| `docs/competition.md` | 赛事事实、赛道选择、工程与副本清单、交付要求 | 随赛事进展更新 |
| `docs/cli-playbook.md` | **经验方法集**：能力矩阵、组合范式、已知坑、失败模式 | 每次实测后追加 |
| `docs/eda-cli-map.md` | **EDA 概念 ↔ CLI 实体对照表**：GUI 里一个东西对应哪个接口/字段、不能据此推断什么、数量陷阱 | 每确认一组对应就补 |
| `docs/execution-plan.md` | 身份 2 的**执行表**（阶段／动作／产出／验收） | 随进度更新状态 |
| `docs/log.md` | **追加式流水**：指令行为、事件、结果 | 只追加，不改历史 |
| `docs/pcb-kickoff-checklist.md` | **PCB 开画前强制确认清单**：任何 PCB 写操作前向用户问清板框/孔、层叠/工艺/装配、电源/保护/热、交付/验收、丝印/位号；先问再做，未回应只读不写 | 2026-12-23 L-169 新增 |
| `docs/build-journal-uno-r3.md` | **过程因果链**：每步「想什么→依据→做了什么→拿到什么→下一步」，按任务分节 | 每轮「执行 → 审查」的审查段产出 |
| （后续硬件项目）`docs/build-journal-<项目>.md` | 同上格式，**一项目一份**：新项目另建，不续写本篇 | 该项目首轮绘图收尾时创建 |
| `docs/pending-flows.md` | **问题现象登记**：现象 + 可复查出处 + 引出哪个 E 编号；记录后反查当前经验沉淀/规范缺陷并向用户指出 | 审查段产出，与 `execution-plan.md` 的 E 编号互指 |
| `scripts/README.md` | **可复用操作集**：审计/修复脚本清单、调用方式、判读标准、标准闭环 | 每新增脚本就登记 |
| `docs/usb-interface-wiring.md` | **USB-C 16P 接口簇特化布线规范**：引脚→网络表、电阻按脚行对齐、共享 netflag 组、标签列、复用流程与坑（UNO R3 P1 参数为实测参考） | 新接口簇复用/调整时对照更新 |
| `docs/cluster-to-pages-design.md` | **簇→页整理（Cluster → Pages）设计要求**：把原件功能簇拆成多图页的输入输出、分页规则、page-plan、验收判据与 USB 拓展坞副本试点边界 | 2026-12-20 新增（E37 设计文档；未授权执行） |
| `docs/generic-schematic-format.md` | **通用簇级原理图流水线格式**：requirements/selection/connections/cluster-spec/wiring-plan/page-plan/pipeline-run 字段、旋转口径、跨文件校验与端到端示例 | 2026-12-20 L-075 |
| `scripts/design/README.md` | **通用流水线入口**：需求→选型→布线→簇→页→单簇 apply JS；`run_pipeline.py` 编排；离线/真实 EDA 边界 | 2026-12-20 L-075 |
| `docs/reusable-module-design.md` | **复用模块设计与 Skill 内置引导（REQ-MOD-001）**：现有复用模块要求、外部工具做法、仓库可复用资产、`guide.md`/`module.json`/可选生成器结构、与通用原理图流水线的映射及待拍板问题 | 后续设计复用模块库/Skill 时先读；设计参考，不是执行授权 |
| `scripts/fix/apply-netflag-groups.js` | 共享网络标识组通用写入（首段 net、后续无 net；5 网格；源 LINE 校验；幂等 + dryRun） | 本轮新增，写前先 dryRun |
| `scripts/fix/align-labels.js` | 网络标签成列/成行批量对齐（只挪 Name 标签；netMap 0 diff 校验；幂等 + dryRun） | 本轮新增，对齐改动专用 |
| `scripts/audit/round-accept.py` | 一轮改动离线验收闸门（netMap/DRC/wire-audit/graph/coincide/blind 一次判 PASS/FAIL） | 改动收尾必跑 |
| `scripts/audit/wire-audit.js` | 导线+标签综合审计（8 类问题一次出），改动后必跑 | 发现新检查项就补 |
| `scripts/audit/snapshot.js` | 四件套快照（netMap/导线/标签 parent/DRC），改动前必跑 | — |
| `rules/sch-rules.yaml` | **原理图规则表（机读单一事实源）**：22 条 `SCH-*`，含 severity/waiver/enforced_by/params；改规则必须与正文、脚本、双态夹具同一次提交 | 2026-12-26 L-235 |
| `docs/sch-rules.md` | **原理图规则规范（正文）**：分层执行表、编号体系、逐条参数与反例、无法机检清单、变更纪律 | 与 yaml 同步 |
| `scripts/audit/sch-frame-check.py` | **页级/框级审计**：图框原点/安全区/标题栏禁布区（点+线段）/页名/页密度，离线吃 brief | 改 SCH-SH 规则时同步 |
| `scripts/audit/dump-page-source.js` | **源记录采集**（只读）：`getDocumentSource('active')` 原文导出，供分区框/导线样式判定 | 需要 RECT 或线段样式时用 |
| `scripts/audit/sch-source-audit.py` | **源记录审计**：`SCH-BX-01~04`（分区框数量/样式/器件归属/间距）+ `SCH-WR-STYLE-01`（非默认样式导线） | 改 SCH-BX / SCH-WR-STYLE 时同步 |
| `docs/ref-intake.md` | **第三方 ref 吸收台账**：14 个 GitHub 仓库的可吸收能力、落点、许可证、状态 | 每吸收一条就更新状态 |
| `scripts/backup/` | 工程本地备份（.epro2 整包 + 按文档拆的可 diff jsonl） | — |
| `design/orig-wires.json` | 从备份解析出的**原始导线几何**（差分基线） | 换工程时重生成 |
| `design/snapshots/` | **四件套基线快照**（当前正式基线 `after-blind-fix.json` = 57 导线/171 段/20 网络/86 连接/DRC 0；`clean-baseline.json` 等为历史基线） | 每轮验收后新增，不删旧的 |
| `.workbuddy/memory/` | 跨会话记忆（自动注入） | 重要节点同步 |

---

## 六、当前状态

- 赛事阶段：**未报名**（截止 2027-02-12）
- 赛道：**AI Agent**（已定，提交后不可改）
- 选题方向：**嵌入式开发 AI 助手**（草案，见 `docs/competition.md`）
- 环境：lceda-pro 4.1.128 已装、CLI 可用、已验证读写通路
- 已完成：CLI 能力盘查、工程备份与副本、原理图/PCB 只读审计、**改动检出与修复闭环（含失败模式）**

### 四个工程的状态（不要搞混）

| 工程 | UUID | 位置 | 状态 |
|---|---|---|---|
| 原件 USB拓展坞 | `c963cd81…` | 根目录 | **正式基线工程**：用户指定修复原件，已完成命名/NC/重画/盲检；基线 `design/snapshots/after-blind-fix.json`（57 导线 / 171 段 / 20 网络 / 86 连接 / DRC 0） |
| AI测试副本 | `d458c680…` | 文件夹「USB拓展坞·AI副本」`f76c0bd8…` | 用户改线致短路，AI 手工修复未完全成功（GND 少 8 脚），**已损坏，勿作基线**；保留可追溯，可随时移回根目录 |
| 修复验证副本 | `460ca605…` | 同上文件夹 | 早期从 `.epro2` 备份重导入的验证副本（旧基线 57/173/20/86，DRC 1 warn），**已归档只读、不再作为实验对象** |
| **UNO R3 最小系统板（本地活动副本，双主机）** | A机 `06510fed…` / B机 `304c5d4a…`（来源云端 `50890104…`） | A机 `D:\666WorkSpace\LCEDA_WorkSpace\Arduino UNO R3 最小系统板 · 原理图`；B机 `D:\666Workplace\LCEDA_WorkSpace\Arduino UNO R3 最小系统板 · 原理图` | **2026-12-19 本地迁移 + E30/E31/E32 完成（L-069），L-070 反馈修正后重新验收 PASS**：4 图页、38 网络 / 137 连接；P1 25 wire/43 seg/20 comp/32 label，P2 15/55/21/24；B机 2026-12-20 重新导入与 L-070 最终快照等价（L-071）；**L-072 E34 已修（C6/C7 Name→={Value}），四页 DRC 0；E27 wire-audit 源 LINE 修复完成；L-075 E36 标签列已收口，四页 gate PASS**；只有原理图，无 PCB |

> 另有 `a42bff1b` **H750VBT拓展板**，是另一个工程，不要与 USB 拓展坞混淆。
>
> **L-079（2026-12-20）**：用户对 ESP32-C3 新工程指出 7 项可读性/布局问题（C1/C2/C5 字号非默认、并排电容 GND 偏置/折线、U1 去耦电容放错侧、LED_USER 标签压 LED2、SW1/SW2 代表脚选错侧、同族开关布线不一致、EN 与 IO9 标签侧别不一致）。共享 `scripts/lib/preflight.js` 已新增并测试 ⑯~㉑（标签净空/电容 GND 居中/去耦同侧/代表脚就近/默认字号/开关网风格），`cluster_generator.py` 的 Python 静态镜像 ⑯~⑲/㉑ 已接入并带 C3 9 簇回归（为通过新规则，`selection_to_wiring.py` 增加标签包围盒净空筛选与同排电容前置，重生成 ldo-led/simple/unroutable 示例），模板 `cluster-apply.src.js` 接字号归一+回读，`examples/generator` 已重生成；**真实 C3 工程与 `scripts/build/gen_esp32c3_minimal.py`/clusters/expected-netmap 本轮未改**，整改登记 E42/B-21（未开始·不自动执行），详见 `design/esp32c3-minimal/review/l079-readability-findings.json`、L-079、P88。**【E42 后记·L-081】** 用户 2026-12-20 批准后已就地完成真实工程整改：共地 GND 居中、C5/C6 移至 U1 左侧同高、C1/C2/C5 字号归一且值可见、LED_USER 标签左移、SW 代表脚改 2/4 并显式 NC 1/3、EN/IO9 同模板且标签在右；离线 `gen_esp32c3_minimal.py`/clusters/expected-netmap 同步；验收 `design/esp32c3-minimal/evidence/e42-final/`。

### 已验收的基线（原件=`design/snapshots/after-blind-fix.json`，2026-12-15 02:36 起 · 正式）

```
57 导线 / 171 段 / 20 网络 / 86 引脚连接
8 处异网络交叉（DP/DM 穿 VCC+5V，无节点，可接受，**用户明确不动**）
0 差分短路 / 0 标签悬空 / 0 重叠 / 0 T接 / 0 端点重合
DRC 0 项（原 1 warn：USB2/3/4 的 10 个 SHELL 悬空脚已按用户决定打 NC）
空名导线 3 根：e2865 / e2890（零长线接电源符号）、3ebc2393…（GND 符号定网的接地折线）—— net 本就该空
```

> 段数由 173 降到 171：`e1019`（XIN，5 段自交回折含 2 斜线）重画为 2 段直角（L-030）。
> **段数变化本身不是判据**（回折改直必然减段），`netMap` 逐键才是。

原 `$1N922/$1N927/$1N998/$1N1019/$1N2828` 五个自动网名已命名为
`VDD33/VDD18/XOUT/XIN/LED_A`（成员集合逐键不变，重命名归一后 `diff keys = 0`，见 L-026）。

**晶振四网标签已成列**：`VDD33 (815,340)` / `VDD18 (815,350)` / `XOUT (815,360)` / `XIN (815,370)`，
`alignMode` 全 `null`（≡3 右上），间距等 10，`analyze-overlap` 判 CLEAR；`LED_A (865,585) align=1` 亦 CLEAR。
注意 `XIN` 标签 id 在重画时被 EDA 换过（`e1027` → `65c7c770029ddc80`，P48），**按 id 引用前先重读**。

**盲检工具（不看历史基线，P49）**：`python scripts/audit/blind-check.py <snapshot>`（语义 B1~B5）+
`bash scripts/audit/scan-overlap.sh <sid> <out> 4 3` → `scan-overlap.py`（像素分块）。
全页分块残留的两个**已知非缺陷**：5 块的 `pin` 接触（标签锚点贴灰色引脚点）+ `0_0` 的 `sym 166`
（USB2/USB4 器件描述压 GND 符号、`+5V` 压符号，属器件属性，归 E20）。

**已知矛盾（用户选定的方案）**：USB2/USB3 的 `7` 脚接 GND、`5/6/8` 打 NC，
同一屏蔽壳一半接地一半声明不用；USB4 四脚全 NC。要改成「全接地」需加线（连接数会上升）。

任何改动后，这六个数里**网络数、引脚连接数不能少**，其余五项不能增。
比 `netMap` 用 `python scripts/audit/diff-nets.py <base> <after> --rename '...'`（`--rename` 的值必须单引号，`$1N` 会被 shell 展开）。

### 未做清单（截至 L-075，2026-12-20；已完成的 E30/E31/E32/E34/E35/E27/E36/E38 见执行表；结合此前回答，**用户有肯定意图时自动执行**）

> 来源：`docs/execution-plan.md` E 表（未开始项）+ `docs/pending-flows.md` B 条目 + 本轮开源 skill 对照结论（L-063/L-064）。编号与 E 表、B 条目互指，开工前先查对应条目。

**A. 工具链收尾（直接影响后续每轮效率）**

- ~~**E32** · 生成期断言共享 preflight 模块 + 整簇生成器模板化~~（**已完成 L-069**：`scripts/lib/preflight.js`、composer、`scripts/templates/cluster-generator.src.js`，E30/E31 均接入）
- **E29** · `apply-netflag-groups.js` 超时/并发改造（逐段 create → 整折线一次 create + 防重入 + 耗时控制，B-10）
- ~~**E27** · `wire-audit.js` 适配分支 WIRE 组~~（**已完成 L-072**：源 LINE 真几何，P1/P2 midCross 14/23→0，单链页读数不变，gate PASS）
- **E28** · `align-labels.js` 写路径实测 + gate FAIL 负例（B-9）
- **E26** · netflag 四类型写入补齐探针（VCC / AnalogGround / ProtectGround 写入与几何未实测，B-7）
- **E23** · ONENETNAME 根因（同一导线挂两个同名 Name，B-4）
- ~~**E34** · 本地项目级 DRC `ATTRMATCHCODE`（C6/C7，B-14）~~（**已完成 L-072**：C6/C7 的 `Name` 改为 `={Value}`，四页 DRC 0，netMap 0 diff，gate PASS）
- ~~**E35** · `format validate` 历史 `SCHEMA_REQUIRED`~~（**已完成 L-072**：采用 `--lenient` 验收口径，不改源文件；四页 lenient ok:true）
- **E20** · 文字与图形冲突检查（B-1）
- **E13** 剩余：标签重叠的纯语义判据（已测清，缺自动判据）

**B. 存量布局返工（按硬约束 14~18/20）**

- ~~**E30** · P2 c4/c5 整簇重画~~（**已完成 L-069**：15 wire/55 seg/21 comp，graph 全 0，B3 CLASH 0，`round-accept` PASS `--max-drc 1`）
- ~~**E31** · 存量横向滤波电容按新朝向重排（P1 C1/C6 等）~~（**已完成 L-069；L-070 反馈修正**：C1/C6 rot270；C6 上端与 U2.16 同高、+5V 符号在右；最终 25 wire/43 seg，B4=0，`uno-feedback-p1-accept.json` PASS `--max-drc 1`）
- **E24** · USB 簇 v8 收口（B-5）
- **E21** 剩余：同网多段合并为直观连线（P1/P2 第一版已落盘，P3 未走；E19 局部平移仅 U2 组验证）
- ~~**E36** · P3 标签列对齐（存量 B4 `COLUMN_IRREGULAR`）~~（**已完成 L-075**：4 个标签平挪，blind B1~B5 全 0、gate PASS、netMap/wires 全等）
- **E37** · 簇→页整理方法论与 USB 拓展坞副本试点（B-17；设计要求见 `docs/cluster-to-pages-design.md`，未开始 · 不自动执行）
- ~~**E38** · 通用簇级原理图流水线~~（**已完成离线工具链 L-075**：7 schema、选型/布线/簇→页/生成器、`run_pipeline.py`、示例；真实 EDA 写入未验收）

**C. 工程与赛事交付（基本未开始）**

- 根 `README.md` 已在 L-075 重写为当前 UNO R3 + 通用簇级流水线 + 安装/运行/验收说明；旧的 USB 拓展坞进度保留在 docs/log 历史中
- **Skill 封装部分完成**：L-075 已加根 `SKILL.md` 主入口 + frontmatter；仍无 `references/` 按需模块、install 脚本、原生复用模块库（按用户要求延后）
- `tests/` 已有 6 个离线测试脚本（282 unittest），但仍无 `cases/` 目录（≥3 个赛事可运行案例）、无演示视频脚本、无多模型横测记录
- **E10** BOM 补齐（17 个料位无立创编号）、**E11** 制造文件导出、**E12** 交付打包
- **E16** 未标准化元件选型定型；**E5** 网表等价性验证（PCB DRC 报 netlist mismatch 未定性）
- **E4 之后 PCB 域几乎空白**（只读审计后未推进；PCB 布板/审板能力无对等物）
- `orig-wires.json` 缺 4 根线的几何（epru `lineGroup` 只覆盖 53/57）
- 赛事阶段：**未报名**（截止 2027-02-12）

---

## 七、协作反思（2026-12-19，AI 自查 · 必须遵守）

> 缘起：UNO R3 P1 USB 簇 v8 修改（L-055）过程中，AI 没按开场第 7 条读 `scripts/README.md` 与 `scripts/audit/` 清单，
> 凭记忆现造了 20+ 个 `design/_v8_*.js/.py` 探针（而 `snapshot.js`/`dump-comp-attrs.js`/`drc-dump.js`/`pin-endpoint.js` 等早已存在），
> apply 脚本拆成 `fix1~fix6` 边试边补；用户中途三次发问「你写一堆 js 干嘛用的」，AI 仍一边回答一边继续跑审计/渲染/写文档，没有停手。
> 用户随后叫停任务，要求把反思写进本文件。

### 七.1 错误事实（不回避）

1. **开场该读的没读全**：`AGENTS.md` 由系统注入，AI 把它当成「已读」；只翻了 playbook 已知坑与 execution-plan，
   **没有读 `scripts/README.md`、没有列 `scripts/audit/` 与 `scripts/build/` 的实际清单**，凭记忆假设「只有 wire-audit.js / render_page.py」。
2. **重复造轮子**：`_v8_pins*.js`（3 个）↔ `pin-endpoint.js`；`_v8_attrpos.js`/`_v8_attrprobe.js` ↔ `dump-comp-attrs.js`；
   `_v8_lineprobe.js` ↔ `dump-wire-attrs.js`；`_v8_drc.js` ↔ `drc-dump.js`；pre-audit ↔ `snapshot.js`。
3. **apply 脚本碎片化**：`uno-v8-apply-p1.js` + `fix1~fix6` 共 7 个。根因是没先查清 `sch_PrimitiveWire.create` 的线段格式（必须嵌套数组），边试边改。
4. **用户发问时没有停**：用户问「你写一堆 js 干嘛用的」是打断信号，AI 把它当成了「边干边答」的许可，继续跑工具，直到用户连问三遍才正面回答。
5. **把催促当成了省步骤的理由**：用户说「不要光想不做，一步一步来，调用 cli 命令行」是催「别停在计划里」，不是让 AI 跳过「先查有没有现成脚本」这一步；两者被混为一谈。

### 七.2 由此新增的硬规则（每次任务适用）

- **R1 · 开场「列清单」是硬动作**：动手前必须实际 `ls scripts/audit`、`ls scripts/build`、`ls scripts/fix`、读 `scripts/README.md`，
  在回复里点名本次将复用的现成脚本（如「基线用 snapshot.js、审计用 wire-audit.js、渲染用 render_page.py」）。
  **禁止凭记忆假设某脚本不存在**；只有确认没有对应脚本时，才允许新建，并在回复中说明「现有脚本缺 X，故新建 Y」。
- **R2 · 一个任务一个 apply 脚本**：写入类脚本按「一轮改动一个文件」组织，命名 `uno-v<n>-apply-p<k>.js`；
  不得把 `fix1/fix2/…` 迭代稿留在 `scripts/build/`。若必须先试 API 行为，先跑只读/最小探针确认签名与返回格式（见 playbook），再写唯一脚本。
  写完的脚本要能一次从头复现该轮改动（幂等或自带前置检查）。
- **R3 · 用户插问 = 先停下当前工具，先回答，不等于停止任务**：任务执行中用户插问（提问、质疑、打断），先停掉当前循环并直接回答，不边答边跑；但答完是否继续看消息内容：若该消息同时含“可以／继续／按这个改／移到背面／直接改实际工程”等批准或新整改指令，**答完立即恢复并执行到位，不等下一条“指示”**；只有纯提问且未授权后续改动时才等用户决定。不得用「我先把手头这步做完再答」回避回答，也不得把“回答完”当作停止执行的理由。
- **R4 · 临时文件不落地或即时清理**：探针输出、一次性解析脚本一律放 `design/_tmp/` 或用完即删；
  不得在 `design/` 根堆 `_v8_*.py` 之类草稿。审计证据（`*-audit.json`、截图）保留。
- **R5 · 文档是给下一个 AI 的契约，不是事后补的作业**：`log.md` 每条记录要含「调用 + 返回关键字段」；
  被只读策略拦住的写操作要在回复里明确说「未落地」，不得含糊成「已更新」。
- **R6 · 承认错误要落到规则**：本文件每次被用户要求写入反思时，反思必须落到「可执行的规则」（如 R1~R5），而不是只写情绪或道歉。

### 七.3 一句话

**先读清单再动手；一个改动一个脚本；用户插问先答、批准/整改继续执行；草稿不留痕；反思要变成规则。**

- **R7（2026-12-23 L-133，用户明确）**：禁止“无病呻吟式”汇报。已经明确知道下一步要做什么时，直接调用工具执行；不得在未尝试/未产出时用大段“我需要如何搜索、我不会假称完成、当前仍无进展”占位。汇报只列已落盘/已验证结果、真实失败的原生证据及回滚、下一步正在做的单一动作；不得拿过期计数反复复述为现状。**只列“接下来将／我会”而不在本轮执行同一违规；若确实无法调用工具，必须给出具体阻塞事实与证据，不得用“复杂／风险／上下文不够”代替。**
