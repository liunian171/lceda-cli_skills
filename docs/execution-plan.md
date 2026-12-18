# 执行表（身份 2 · AI 实操原理图/PCB 开发）

> 用途：把「让 AI 真正设计和修改一块板」拆成可验收的阶段。
> **状态取值**：`未开始` / `进行中` / `待验证` / `已验收` / `阻塞`
> **验收原则**：不能只看「接口返回 ok」，必须有过得去的**回读证据**。
> 证据列填 `docs/log.md` 里的条目编号。

---

## 0. 阶段总表

| ID | 阶段 | 前置 | 关键动作 | 产出 | 验收标准 | 状态 | 证据 |
|---|---|---|---|---|---|---|---|
| E0 | 环境就绪 | — | `doctor` / `session list` / `mode query` | 版本与模式记录 | `connected:true` 且版本 ≥4.1.70 | 已验收 | L-001 |
| E1 | 工程接入与备份 | E0 | 定位原工程 → 下载 `.epro2` → 导入为副本 | 副本 UUID + 本地备份 | 副本可 open 且文档 ready | 已验收 | L-002 |
| E2 | 能力盘查 | E0 | `--help` / `doc api --search` 逐域确认签名 | `cli-playbook.md` 能力矩阵 | 每个要用到的接口都有签名记录 | 已验收 | L-003 |
| E3 | 只读审计 · 原理图 | E1 | 器件清单 / 网络表 / DRC / 截图 | 审计报告 | 器件数、网络数、引脚连接数三者自洽 | 已验收 | L-004 |
| E4 | 只读审计 · PCB | E1 | 叠层 / 板框 / 走线 / 铺铜 / DRC / 2D+3D 截图 | 审计报告 | 器件数与原理图一致 | 已验收 | L-005 |
| E5 | **网表等价性验证** | E3+E4 | 取两份网表 → `netlistComparison` → 定性 PCB 的 netlist mismatch | 差异清单或「等价」结论 | 有逐项差异或空数组，不能只凭数量相同推断 | **阻塞** | L-006 |
| E6 | 单点写操作 | E5 | 改 1 个器件值/换 1 个料号（Source API） | 改动前后的网表快照 | 改动能被回读确认 | 未开始 | — |
| E7 | 校验回归 | E6 | 跑 `scripts/audit/wire-audit.js` 存基线 → 改动 → 再跑 → `netMap` 逐键 diff → DRC | 前后两份 audit JSON | 网络数/引脚连接数不减、`diffPairShort==0`、其余检查项不增 | 已验收 | L-013 |
| **E7a** | **网络标签改动专项** | E6 | 取基线三元组 → 改标签 → 等待 → 复测 diff → **立即 DRC** | 标签快照 / `netMap` diff / DRC diff | 标签 `id` 集合不变 + `netMap` 逐键一致 + DRC 不增 | 未开始 | — |
| **E7b** | **用户手动改动审计** | E3 | 用户报告改过后：先跑 **`snapshot.js`**（3 秒定性）→ 再跑 `wire-audit.js` → `diff-snapshot.py` 三层比对 → 定位根因 → 修复 → 复验 | 问题清单 + 根因 + 修复脚本 | **网络数↓而连接数不变 = 合并类故障**（P29）；一根线挂多网名优先查 `dump-power-attr.js` | **已验收 ×3** | L-013、L-018、L-020 |
| E8 | 截图复核 | E7 | `sch_Document.renderRegion` 源数据直出 → 落盘 PNG → 目视核对（**禁用 `getCurrentRenderedAreaImage`，会冻结**，见 P23） | PNG | 画面与 `netMap` 结论一致 | **已验收** | L-018 |
| E9 | 结构性改动 | E7 | 批量改属性 / 增删器件 / 连线 | 变更记录 | 每步可回滚，DRC 可解释 | 未开始 | — |
| **E9a** | **导线路径调整** | E7 | 基线 → 若要精确还原，只能 `sch_SourcePrimitiveWire.remove` + `add`（**禁止用 `modify`**）→ 等 2 秒 → 重跑 `wire-audit.js` | 前后 audit JSON + `netMap` diff | `netMap` 逐键一致、连接数不减、`diffPairShort==0` | 已验收（范式） | L-013 |
| **E9b** | **整体回滚** | E9a | 手工改线不可靠时：`.epro2` → `importProjectByProjectFile(operation:'New Project')` → 审计 | 新工程 UUID + 基线审计 | 57 导线 / 173 段 / 20 网络 / 86 连接 | **已验收** | L-014 |
| E10 | BOM 补齐 | E3 | 为 17 个无编号料位匹配立创料号 | 完整 BOM | 全部料位有 `Supplier Part` | 未开始 | — |
| E11 | 制造文件导出 | E10 | Gerber / 坐标 / 3D / BOM | 制造包 | 文件齐全、可打开 | 未开始 | — |
| E12 | 交付打包 | 全部 | README / 验收表 / 测试案例 / 演示素材 | 仓库 | 满足赛事交付 5 项要求 | 未开始 | — |
| **E13** | **网络标签防重叠 + 位置纠正** | E7a | ① **先补「标签↔标签 / 标签↔器件 / 标签↔电源符号」重叠检查**（当前无，见 P33）→ ② `snapshot.js` 存基线 → ③ 移动标签到不重叠位置 → ④ `diff-snapshot.py` + `wire-audit.js` + DRC 复验 | 重叠清单 + 补的检查项 + 标签新位置 | 标签两两不重叠；移动后 `netMap` **逐键不变**（挪位置不得改归属，P25）；DRC 不增 | **部分完成** | L-029 / L-030 |
| **E14** | **器件相对坐标 + 网络相关性** | E3 | ① 器件坐标**分侧看**：SCH 是图纸单位、PCB 是 mm，不可混比 → ② `checkComponentOverlaps()` 只覆盖器件 AABB，不查导线/标签 → ③ 用 `netMap` 判去耦电容两端是否分别落在目标电源网与 GND | 位置核查表 + 去耦归属表 | 无器件 AABB 重叠；每个去耦电容两端分属「电源网 + GND」，无「一端悬空 / 两端同网」 | **已验收（UNO R3）** | L-038 |
| **E15** | **未命名导线命名** | E9a | ① 筛 `net == ''` 的导线（**基线本来就有 7 根**：`e922`/`e927`/`e998`/`e1019`/`e2828`/`3ebc2393…`/`30966c8f…`）→ ② 按两端实际连接的引脚定名（别按排布推，P25）→ ③ 全直角线用 `modify({net})`，含斜线才 `remove + add`，零长线用 `addNetLabel`（P40/P41）→ ④ 验 `netMap` 成员 | 命名前后对照表（`docs/log.md` L-026） | 目标「位号.引脚」落到预期网络；**不得只凭网络数增加判成功**（判据：重命名归一后 `diff keys = 0`） | **已收口 7/7** | L-026 / L-030 |
| **E16** | **原理图绘制前置准备 / 未标准化元件选型定型** | — | ① 盘点未标准化元件清单（缺 `Supplier Part` / 命名不统一 / 无选型理由）→ ② 明确电气与功能要求（缺信息先问用户）→ ③ **查数据手册**（极限值/推荐条件/关键参数/引脚/封装/典型电路，记录出处）→ ④ 立创候选比选（价/起订量/库存/交期/替代）→ ⑤ 用户确认 → ⑥ 写属性并统一命名 → ⑦ `netMap`/DRC 回归 → ⑧ 选型表入档（详见 `pending-flows.md` E 节）；并行：② PCB 大方向（板框/层数/分区/接口位置/走线优先级） | 选型表 + 需求问答清单 + PCB 方向草案 | 每个器件有 `Supplier Part` + 关键参数 + 选型理由 + 数据手册出处；同值命名统一；PCB 方向先于原理图定稿 | 未开始 | — |
| **E17** | **从零绘制一张原理图（新工程）** | E16 | ① 器件检索拿 `Supplier Part` + 库 UUID → ② `lib_Symbol.getGeometry` 普查符号几何 → ③ 离线排布 + 碰撞预检（**必须含文字带**，P38）→ ④ `sch_SourcePrimitiveComponent/Wire.add` 写盘 → ⑤ `sch_SourcePin.setNoConnect` → ⑥ `getNetlist` 逐键比对 + `sch_Drc.check` → ⑦ `renderRegion` 目视 | `design/uno-plan.json`、`uno-r3-build-a/b/c.js`、整页 PNG、`design/uno-verify*.json` | 器件/导线/网络数自洽；`netMap` 逐键零差异；DRC 0 项；重排后 `netMap` 逐键不变 | **已验收** | L-023 |
| **E18** | **功能块标题与版式美化** | E17 | ① 标题位置**自动搜空位**（`uno_titles.py` 复用矩形/线段模型）→ ② `sch_SourcePrimitiveText.add` + `sch_PrimitiveText.modify` 设色设字号 | `uno-titles.json`、`uno-r3-titles.js` | 标题不压器件本体/位号值带/导线；可重复执行不叠加 | **已验收** | L-023 |
| **E19** | **局部/整块电路移动**（待用户主导） | E17 | 待探究：① 有无框选/分组/整体平移 API（`modify` 能否批量传 id）→ ② 器件移动后桩线如何跟随（预计 `remove + add` 重写）→ ③ 移动前后 `netMap` 是否逐键不变 → ④ 网格对齐（网络名落 10 栅格点，否则 `NETOBJECTONGRID`） | 移动范式（脚本 + 判据） | 一次移动 N 个器件 + 其桩线后：`netMap` 逐键一致、连接数不减、DRC 不增 | **进行中（U2 组已验证）** | L-035 |
| **E20** | **文字与图形冲突检查**（待用户主导） | E17 | 待探究：① `PrimitiveText` 锚点语义（左下/中心）与行高系数、多行规则 → ② 用真实渲染反推文本包围盒是否可行 → ③ 把手工文本并入 `uno_layout.py` 的文字带模型 → ④ 判据产品化（压本体/压文字带/压导线三类分别报） | 文本几何模型 + 检查项 | 页内所有文本与器件本体/位号值带/导线 0 相交；且模型预测与 `renderRegion` 目视一致 | **未开始 · 不自动执行** | `pending-flows.md` B-1 |
| **E21** | **同网络多段合并为直观连线**（待用户主导） | E17 | 待探究：① 一网一线的折线规划（全直角，禁斜线 P31）→ ② 拐点避让引脚（`pins.midCross` 事后能查，缺事前避让）→ ③ 主干+分支的画法与 `netMap` 等价性 → ④ 总线（bus）图元是否存在及语义 → ⑤ 合并前后 `netMap` 逐键 diff | 布线范式 + 合并前后对照 | 合并后 `netMap` 逐键不变、`diffPairShort==0`、`pins.midCross==0`、网络数不减 | **进行中（第一版 route-v1：P1/P2 已落盘 DRC 0，P3 未走；v6 仅 P1 且 DRC 10 ONENETNAME，v7 返工设计中——见 L-050 / L-051 / L-053）** | `pending-flows.md` B-2 |
| **E22** | **框约束与原理图整理**（用户已选定） | E19+E20 | ① `sch_PrimitiveRectangle` 存在（纯图形，不进 netMap/DRC）→ ② 8 个功能元件簇（核心 + 周边）重排 + 每簇一框、标题贴框上边、编号按阅读顺序 1→8 → ③ 云端重排用前端 delete/modify/create + 器件中心吸附 10 栅格（P58）→ ④ 验收：netMap 逐键 0 diff、DRC 0、P53/wire-audit 全 0、重开标签页 rects 8/texts 9/wires 137 | `design/uno-cluster-plan.json`、`design/uno-cluster-report.md`、`design/shots/uno-cluster-boxes.png`、`scripts/build/uno_cluster_layout.py`、`uno-cluster-apply-{a,b,c}.js` | 每簇有独立框且互不重叠；标题贴框上边不压图；编号顺序与阅读顺序一致；成员/桩线/标签全在框内；导出 PDF 可读（待 E11 一并验） | **已验收（第五版：明细表隐藏并集中到 P4「项目明细表」+ 三张电路页整页铺满（KEEP 取消）+ 真截图核验；第四版：按真实右下标题栏 `[561,0,1170,190]` 重排三页避让 + 真截图核验；第三版：3 图页 8 框铺满页区 + 页名已改；第二版：3 图页 8 簇 + 长桩线 + 标签位置；第一版单页 8 框已被替换；第六版 v6「核心元件为主体」仅 P1 已应用且 DRC 10 warn ONENETNAME，待返工）** | L-042 / L-043 / L-044 / L-046 / L-047 / L-048 / P58 / P59 / P60 / P61 |
| **E23** | **ONENETNAME：同一导线挂两个同名 Name 属性**（新，待用户主导） | E21 | 现象：v6 P1 有 10 根 wire 各挂 2 个同名 Name 属性 → DRC 10 warn ONENETNAME（`DTR、DTR` 等）。已探明：一次 create 多段折线 = 1 wire + 1 Name；同网二次 create 并入同一 primitiveId 且 ONENETNAME +1；挪标签无效。待查：+5V/CC1/CC2/CH_V3 仅 1 次 create 也双 Name 的第二来源；删 Name 属性（`sch_PrimitiveAttribute.delete(id)`，非 Promise）或重建时一次 create 能否清零 | 双 Name 根因结论 + 消除手法 | v7 应用后 DRC 0、每根 wire 恰 1 个 Name 属性 | **未开始 · 不自动执行** | `pending-flows.md` B-4 |

> E16 是 E13~E15 的**上游**（选型不定就没有原理图可审），但编号按用户列举顺序排；实际投入可先做 E16。

**E19 进展（2026-12-17，L-035）**：用户授权试验，已用 `scripts/fix/move-cluster.js` 将 U2 局部整体
（`U2 e2654` + `VCC+5V`/`+5V` 两个电源符号 `e2719`/`e2733` + 两根导线 `e2730`/`e2744` + 两个隐藏网络标签）
按 `dx=+400, dy=0` 整体平移到图页右框外（包围盒 x 820~920 → 1220~1320，> A4 宽 1170）：
- 器件 `update`（引脚/属性联动）→ 导线 `remove + add`（新 id `1bf57a…`/`bddae8…`）→ 标签 `updateNetLabel` 复原锚点/旋转/可见性
- 相对位置：`oldBbox + (400,0) == afterBbox`（精确）；`netMap` 脚本内 diff `[]`、连接 86 不变
- 新增 5 条 `OBJECTOUTSIDESHEET` warn（1 U2 + 2 符号 + 2 导线），为页外必然
- 注意：`getFunctionGroups` / `transformFunctionGroup` 存在，但分组是算法派生、无建组接口，U2 组只含 `e2654`，**不适用于任意局部集群**；实际可靠路径是 `move-cluster.js` 的显式清单平移
- 暴露的坑：导线删旧重建后 EDA 自动重建的 Name 标签会把 `valueVisible=false` 变回 `true`（隐藏网名冒出）→ 必须用前端 `sch_PrimitiveAttribute.modify(id,{valueVisible:false})` 复原

**E19 进展续（2026-12-17，L-036）**：在 U2 组已移页外的基础上，做 **LED_A 簇 ↔ U2 簇互换**验证：
- U2 簇移回 LED 原位 `(825~925,585)`（dx=-395,dy=-50），LED 簇移到 U2 原页外位 `(1220~1325,635)`（dx=+395,dy=+50）；`after-swap` 与 `pre-swap` 的 `netMap` 逐键 0（20 网/86 连接）、导线 57/段 177；
- DRC 7 条全为 `OBJECTOUTSIDESHEET`（LED 簇在页外）；另清掉 `e1019` 残留 `e1027` XIN 标签（`removeNetLabel`，`ONENETNAME` 归零）；
- **硬限制**：零长导线 `e2865`/`e2890` 不能 `add` 重建（`WIRE_GEOMETRY_INVALID`），`modify` 不落库；删除后两脚重合不连通并出 `OVERLAPPIN` fatal → 以 5 单位 stub 替代才恢复；`move-cluster.js` 已加 preflight `ZERO_LENGTH_WIRE` 阻断，并可选 `anchor`+`target` 参考锚点（原实现无参考坐标，仅 dx/dy）
- 遗留（已于 L-037 处理）：~~两处零长线变 5 单位 stub~~ → 已删 stub，改为「电源符号外移 10 + 显式 net 导线（+5V/GND）并隐藏自动 Name 标签」；XIN 双标签已再删并 `save()` 固化。`after-led-cleanup.json` 对 `after-swap.json` `netMap` 逐键相同（20 网/86 连接），DRC 7 条全为页外 `OBJECTOUTSIDESHEET`。参考坐标 `anchor`+`target` 已正式化（成对校验、支持 `[x,y]`、返回 `anchorInfo.relative`/`anchorCheck`、脚本收尾 `save()`）。
- 当前工程状态：U2 簇在页内原 LED 位 `(825~925,585)`；LED 簇在页外原 U2 位 `(1220~1325,635)`（要复位或保持待用户定）

**E19/L-041 收尾（2026-12-18）**：两簇复位 + P53 两处引脚重合修复改用**前端接口**重做并固化（`sch_PrimitiveWire.create/delete`、`sch_PrimitiveAttribute.modify`、`sch_SourcePrimitiveComponent.update`；ONLINE 工程 Source 写不落盘，见 P57）。
终态 `design/snapshots/after-p53-fix.json`：57 导线 / 179 段 / 52 器件 / 78 标签 / 20 网 / 86 连接 / DRC 0；`netMap` 对 `after-blind-fix` 逐键 0 diff；`check-coincide` ok（132 引脚 / 82 标签 / 0 重合）；汇总 `design/restore-result.json`。
UNO R3 137 导线改用 `scripts/build/uno-r3-fe-rebuild.js`（前端 `create`）重建并新会话复核（`scripts/audit/verify-uno-fresh.js` → wires 137 / nets 38 / conns 137 / DRC 0）。

**E14 进展（2026-12-17，L-038）**：UNO R3（`50890104…`）E14 核查完成并验收：
- 分侧：SCH 图纸单位 30 器件（参考锚点 U1 中心 (760,470)，相对坐标见报告）；PCB1 存在但 `pcb_PrimitiveComponent.getAll()`=0（空板未同步），PCB mm 侧 N/A；
- 重叠：`checkComponentOverlaps()` checked=30 / overlaps=[] / unchecked=[]；`wire-audit.js` 各项 0；`check-coincide.js` 引脚/标签坐标重合 0（P53）；DRC 0；
- 去耦：C1(CH_V3/GND)、C6(+5V/GND)、C7(+3V3/GND)、C8(+5V/GND)、C9(+5V/GND) 全部「电源轨 + GND」PASS；C2(AREF/GND)、C3/C4(XTAL1/2+GND)、C5(DTR/RESET) 为非去耦功能电容，均无悬空/同网；
- 产物：`design/uno-e14-report.md` / `.json`、`design/uno-e14-data.json`、`design/uno-coincide.json`、`design/uno-wire-audit.json`，脚本 `scripts/audit/e14-report.js` + `e14_summarize.py`；
- 附带发现并修复：UNO 磁盘持久化无导线（build-b/c 未 `save()`）→ 重跑 build-b → `save-doc.js` → build-c → save，`getDocumentSource` 确认 WIRE=137/LINE=137，`netMap` 对 `uno-verify2.json` 逐键 0（详见 L-038 / P54）。

**E22 进展（2026-12-18，L-043 · 第二版）**：用户纠正「框是区分簇的区域边界，不是紧包围；单页 8 框必占满图页」→ 拆为 **3 图页**（P1 USB与串口 `1ea7c759aced6d86`、P2 电源/复位/状态指示 `0603b73e03590200`、P3 主控/晶振/排针 `602cb164be67eaef`，页序已 reorder）：每页 2~3 簇，桩线 40→60、框内边距 14→34、簇内间距加大、簇 5 改两列；
- 机制：`createSchematicPage` 不可改名/`copySchematicPage` 整页复制但**副本位号全局重排**（按初始 (x,y) 反查并在 `modify` 改回原位号）→ 前端逐页 delete 旧线/框/标题/无关器件 → modify 移保留件 → Text.modify/Rectangle.create/Wire.create 重建 → save；30 位号唯一、值一致。
- 验收：每页 DRC 0（comps 9/11/13 含图框、wires 34/24/79、rects 2/3/3、texts 3/4/4）；项目 netMap 38 网/137 连接逐键 **0 diff**（含重开后）；每页 check-coincide 0、wire-audit 全 0；137 标签锚点=线中点、全部在框内（距框边最小 52）、0 压本体；关标签重开复核一致；渲染 `uno-mp-p{1,2,3}.png`。
- 产物：`design/uno-multipage-report.md`、`design/uno-multipage-plan.json`、`design/uno-multipage-*.json`、`design/snapshots/uno-multipage*.json`、`scripts/build/uno_multipage_layout.py`、`scripts/build/uno-mp-apply-p{1,2,3}.js`、`scripts/audit/mp-verify.js`、`scripts/audit/mp-reopen-verify.js`；playbook P59。
- 仍留：页面树名 P2/P3 受 rename API 限制显示为 `USB与串口_2/_1`（页内标题兜底）；框/标题导出 PDF 待 E11。

**E22 进展（2026-12-18，L-044 · 第三版）**：用户要求优化簇位置 / 扩大框占满页区 / 改图页名——
- 参数：框外沿可用区 `[20,20,1150,760]`、簇间距统一 30、`min_clearance` 24、桩线 60、标题栏保留 `[880,20,1150,180]`；8 框外沿贴 20 或彼此隔 30（P1-2 / P2-5 底边、P3-8 右边因标题栏保留区止步）。
- 应用：`scripts/build/uno_mp_layout_v3.py` → `design/uno-multipage-plan-v3.json` → `scripts/build/uno-mv3-apply-p{1,2,3}.js`（前端 delete/modify/create + save）；页名改为 P1 `USB输入与串口` / P2 `电源与复位指示` / P3 `主控晶振排针`。
- 验收：关标签重开（`mp-reopen-verify.js`）P1 9/34/2/3、P2 11/24/3/4、P3 13/79/3/4，DRC 0/0/0，页名为新名；`netMap` 38 网/137 连接逐键 **0 diff**（pre-layout3 vs after-layout3，对 v2 也 0）；每页 `check-coincide` 0、`wire-audit` 全 0；渲染 `design/shots/uno-mp-v3-p{1,2,3}.png`。
- 更正：v2「改不了 P2/P3 树名」结论作废——分别调用 `modifySchematicPageName` 并等待重读，三页名均生效并经重开确认。
- 产物：`design/uno-multipage-report-v3.md`、`design/uno-multipage-plan-v3.json`、`design/uno-multipage-v3-verify.json` / `-reopen.json`、`design/snapshots/{pre-layout3,after-layout3}.json`；脚本 `scripts/build/uno_mp_layout_v3.py`、`scripts/build/uno-mv3-apply-p{1,2,3}.js`。
- 仍留：框/标题导出 PDF 待 E11；`AGENTS.md` / `README.md` 状态表待人工确认后更新。

**E22 进展（2026-12-18，L-047 / L-048 · 第五版 + 明细表规范）**：用户要求「加个规范：每个图纸的明细表都隐藏掉，单独给明细表分配一个图页」，随后「根据之前的要求调整一下」——
- 规范（已写入 `AGENTS.md` 硬约束 13）：P1~P3 `showTitleBlock=false`（逐页 `activateDocument` + `modifySchematicPageTitleBlock(false)` + `save()`；P3 历史残留 `Sheet-Symbol_A4` 再调一次后与其它页一致）；新建专用页 P4 `0fd386047b36706a`「项目明细表」保持 `showTitleBlock=true`，写入页眉/说明两条文本；关标签重开复核 `@Page Name=项目明细表 / @Page No=4 / @Page Count=4`、comps 1（A4 图框）/wires 0/rects 0/texts 2/DRC 0。新页改名须**先关闭其标签页**（开着时 `modifySchematicPageName` 恒 false）。
- v5 布局：`scripts/build/uno_mp_layout_v5.py` 取消标题栏避让（`KEEP=None`），版心 `[20,20]-[1150,760]` 铺满：P1 530×740 + 570×740；P2 280×740 + 220×740 + 570×740；P3 250×380 + 850×380 + 1130×330；`issues 0`、覆盖率 97.3/94.7/94.6%；P1 c2 下移 90、P2 c5 下移 90、P3 c8 右移 300 居中。
- 踩坑：v5 首次使用旧 `uno-mp-state-v4base.json`（矩形 id 已过期）致 P1 `rectDel=false` 出现 4 框；重建 `uno-mp-state-v5base.json` 并把当前 4 个矩形全列入 `DEL_RECTS` 重跑后 `rectDel=true / rectsAfter=2`。
- 验收：`mp-reopen-verify.js`（已纳入 P4）重开四页 → 9/34/2/3、11/24/3/4、13/79/3/4、1/0/0/2 全 DRC 0；`pre-layout5`→`after-layout5` `netMap` 38 网/137 连接**逐键 0 diff**（对 `after-layout4` 也 0）；逐页 coincide/wire-audit 全 0；四页开关 `false/false/false/true`；真实 GUI 四张 `design/shots/uno-mp-v5-p{1,2,3,4}-gui.png`（P1~P3 无明细表、框贴版心边；P4 仅明细表）。
- 产物：`design/uno-multipage-report-v5.md`、`uno-multipage-plan-v5.json`、`uno-multipage-v5-{verify,reopen,p4-reopen}.json`、`uno-mvp5-p{1,2,3}-{coincide,wire-audit}.json`、`snapshots/{pre-tbsplit,pre-layout5,after-layout5}.json`、`shots/uno-mp-v5-p{1,2,3,4}-gui.png`；脚本 `uno_mp_layout_v5.py`、`uno-mv5-apply-p{1,2,3}.js`、`uno-p4-detail.js`、`audit/gui-shot.py`；playbook P61 / journal §20。
- 仍留：框/标题导出 PDF 待 E11；`AGENTS.md`/`README.md` 旧状态表是否更新；P4 的绘制/审核/Part Number 待用户提供内容。

**E21 进展（2026-12-19，L-050 · 第一版 route-v1，仅 P1/P2）**：用户要求「同网络多段合并为直观连线」→ 簇内同网 ≥2 引脚改真实正交走线，单脚网保留 60 长桩 + 网名。
- 生成：`scripts/build/uno_route_layout.py` → `design/uno-route-plan-v1.json`；`uno_route_validate.py`；`uno_route_label_plan.py` → `design/uno-route-label-plan-v1.json`；`uno_route_apply_gen.py` → `scripts/build/uno-route-apply-p{1,2,3}.js`。
- 应用：P1 `design/uno-route-p1-apply.json`（created 18 / keptCreated 7 / wiresAfter 16 / expected 25 / drcN 0 / save true）；P2 `design/uno-route-p2-apply.json`（created 11 / keptCreated 5 / wiresAfter 13 / expected 16 / drcN 0 / save true）；**P3 未执行**（仍 v5 79 线）。报错列表全空。
- 读数：create 次数 > wiresAfter，因同网多次 create 并入同一 wire 图元；对账看 netMap 不看线数。route-v1 的 P1 随后被 v6 覆盖（L-051）。

**E22 进展（2026-12-19，L-051 / L-053 · 第六版 v6「核心元件为主体」，仅 P1 已应用，v7 进行中）**：
- 用户要求「以核心元件为主体，其他元件放在核心元件引脚所朝的那一侧；布线前先考虑元件摆放」。`uno_reflow_v6.py` 生成 `design/uno-layout-v6-positions.json`（26 位号）+ `uno-mp-geom-v6-virtual.json`；`uno_route_layout_v6.py` → `design/uno-route-plan-v6.json`；`_v6_validate.txt`：issues 0 / crossings 40；`uno_route_apply_gen_v6.py` → `uno-v6-apply-p{1,2,3}.js`。
- 仅 P1 应用（`design/apply-v6-p1.json`）：moved 8 / created 18 / keptCreated 7 / wiresBefore 6 → wiresAfterDel 1 → wiresAfter 16 / expected 25 / **drcN 10 全 warn:ONENETNAME** / save true。异常：wiresBefore 6 ≠ 上次 16；wireDel true 但 wiresAfterDel 1（未解释，未验证）。
- 电气：`_netmap_v6.txt`（38 网/137 连接）vs `after-layout5.json` `netMap` 逐键 **0 diff**。
- 问题：P1 10 根 wire 各挂 2 个同名 Name 属性 → 10 条 ONENETNAME（见 E23 / B-4）；目视 c1 仍乱、c2 有交叉（L-049）。
- v7 设计（L-053，**未落盘**）：按用户新规范重排 P1 c2 / P2 c3~c5 / P3 c6~c8（J1 簇待用户专门指导）；电源网用 netflag（Ground/Power）；同簇引脚同轴直连；跨簇 stub+Name；无交叉、标签不压字；DRC 0 / netMap 0 diff / 重开验收。当前无 v7 plan/脚本。

**E22 进展（2026-12-18，L-042）**：UNO R3 按功能元件簇整理完成第一版——
- 8 簇（30/30 器件）：1 USB-C 输入(J1+R1..R4) / 2 CH340C(U2+C1,C6) / 3 5V/3.3V电源(U3+D1,C7) / 4 复位电路(SW1+R5,C5) / 5 状态指示(LED1,LED2+R6,R7) / 6 16MHz晶振(Y1+C3,C4) / 7 ATmega328P-AU主控(U1+C2,C8,C9) / 8 UNO R3 排针(J2..J6)；
- 两排布置、8 个橙色圆角框（`sch_PrimitiveRectangle.create`）、8 个标题贴框上边、编号按阅读顺序；
- 执行：前端 delete 旧导线 → 器件 modify 吸附 10 栅格 → create 137 桩线 → Text.modify + Rectangle.create → save（全程 `ONLINE` 前端接口，P57/P58）；
- 验收：`netMap` 38 键/137 连接逐键 0 diff、DRC 0、`check-coincide` 0、`wire-audit` 全 0、重开标签页 comps 31/wires 137/rects 8/texts 9/DRC 0；渲染 `design/shots/uno-cluster-boxes.png`；报告 `design/uno-cluster-report.md`；
- 遗留：框/标题导出 PDF 可读性待 E11 验证。

**E13 进展（2026-12-15）**：① 的重叠检查已**产品化到像素层**——`design/analyze-overlap.py`
（纯 stdlib，渲染图按固定配色分离 text/sym/wire/fill，判 `CLEAR / EDGE / OVERLAP` + `intrusionRatio`）。
**盲检已闭环（P49 / L-031）**：`scripts/audit/blind-check.py`（语义自洽 B1~B5，不依赖历史快照）+
`scripts/audit/scan-overlap.sh` + `scan-overlap.py`（全页 4×3 分块像素定位）。
实测抓到并修掉 3 类：`XOUT` rotation=90（全页唯一）、四标签列散、`LED_A` 压 LED 三角；
修后 `netMap` 逐键 0、DRC 0、`1_3`/`2_3` 块 CLEAR。基线定为 `after-blind-fix.json`。
**仍缺**：`pin` 接触（锚点贴引脚灰点）判为正常形态已文档化，但未写进自动分级白名单；
`0_0` 的器件描述压 GND 符号归 E20。

---

## 1. 当前焦点：E5 为什么阻塞

**事实**：
- PCB `DRC` 报 `error=1`，规则 `Import Changes`，类型 `Netlist Error`，描述 `PCB and schematic netlist does not match`
- 原理图/PCB 独立统计：器件 **25 / 25**、网络 **20 / 20** —— 数量一致

**已尝试**：
1. 在 PCB 会话里切到原理图文档再读网表 → 返回空串（踩 P1，会话文档上下文问题）
2. 补 `waitForAllDocsConsistent()` → 仍空串
3. 改用两个会话分别导出网表 → 会话随客户端重启失效（踩 P3）

**下一步（按优先级）**：
- **首选**：在已打开副本的窗口里，`openDocument(PCB)` 后依次取 `sch_Netlist.getNetlist()`（先切原理图文档、用**原理图为主**的会话）与 `pcb_Net.getNetlist()`（PCB 会话），各自落盘，再用 `sys_Tool.netlistComparison` 比对 —— 需要两份数据在同一会话内传入，用 `--code-file` 嵌入
- **备选**：在 GUI 里点「更新 PCB」（写操作，需用户同意），看该 error 是否消失
- **兜底**：在**原工程**跑一次 DRC，看原工程是否也报同一条 —— 能区分「原件问题」与「导入副本导致的假报警」

**判定口径**：只有拿到差异清单（哪怕是空数组）才算验证完成；数量相同不能作为等价证据。

---

## 2. 待办中的已知缺陷（来自 E3/E4 审计）

| 项 | 现象 | 性质 | 处置 |
|---|---|---|---|
| BOM 缺料 | 13 C + 3 R + LED1 无 `Supplier Part`（17 个料位） | 真实缺陷 | E10 |
| 命名不一致 | C1/C2 = `100nF`，其余电容 = `0.1uF` | 真实缺陷（BOM 会拆两行） | E10 统一 |
| SHELL 标识不一致 | `noConnected` 实测：**USB5 四个 SHELL 脚全为 `true`（打了 NC 叉）**，USB2/3/4 全为 `false`。USB2/USB3 的 pin7 接 GND，USB4 未接 | **已定性，原「漏画」判断作废**：DRC 报的 10 个悬空脚是**标识缺失**，不是接错线 | **已处置（2026-12-15，L-027）**：用户选「全部打 NC」→ USB2/3/4 的 5/6/8（含 USB4.7）全打 NC，DRC **0 项**，`netMap` 逐键不变。遗留矛盾：USB2/3 同壳一半接地一半 NC（用户已知） |
| 安装孔 | 4 个孔用 Via 图元实现，可能被判金属化孔 | 待确认 NPTH | 打样前与板厂对齐 |
| 丝印溢出 | 一张 20×19.95mm 图片算中心 x=0.6mm，算出左溢 9.4mm，但截图看不出 | 数据与画面矛盾，疑坐标系约定问题 | 目视复核后忽略或修正 |

---

## 3. 网络标签改动的判定规范（E7a 的判据）

> 需求：改完器件上的网络标签，必须确认「标签所在的**逻辑位置**」没被顺带改掉、挂在该网络上的元件没变，并在改动后**立即 DRC**。

### 3.1 「逻辑位置」到底指什么

不是坐标。分三层，三层都要过，但优先级不同：

| 层 | 看什么 | 对应 CLI | 证明什么 | 权重 |
|---|---|---|---|---|
| L1 身份 | 图元 `primitiveId` 集合 | `sch_PrimitiveAttribute.getAll()` | 标签没被删了重建 | 中 |
| L2 **电气** | `net` → `[位号.引脚]` 映射 | `sch_Netlist.getNetlist()` 的 `pinInfoMap` | **挂在该网络上的元件真的没变** | **最高（唯一硬证据）** |
| L3 视觉 | 锚点到最近导线的距离 = 0 | `sch_PrimitiveWire.getAll()` 的 `Line` | 摆放没飘，出图正常 | 低 |

**关键认知**：网表里**没有 `nets` 对象**（顶层只有 `components / designRule / differentialPair / netClass / ...`，其中 `netClass` 在本板是空 `{}`）。
所以「标签挂在哪个网络」只能通过 `pinInfoMap[pin].net` 聚合出来，**网表本身不记录任何标签**。

### 3.2 两类标签的机制相反，不能套同一套判据

| | netFlag（+5V / GND 符号） | netLabel（导线上的命名） |
|---|---|---|
| 电气依据 | `Global Net Name` **字符串**，全局匹配 | **归属靠 `parentPrimitiveId`**（指向导线图元 id），`net` 字段是网络名；坐标不参与归属 `[实测 P46]` |
| 改坐标会怎样 | **不影响连接**（实测：1 个 GND 符号悬空 68 单位，GND 仍 27 脚全通） | **不影响连接**（实测：脱线移动 5 单位，`netDiff=0`、`parent` 不变、20 网/86 连接不变）`[实测 P46，2026-12-15]` |
| 改动后要验 | L2 即可，L3 仅用于出图 | L2（`netMap` 逐键）+ L1（标签 id 集合，重画导线会被重建 P48）；L3 只用于出图，压图用像素法判 |

> **更正（2026-12-15）**：本表原写 netLabel「坐标落在导线上 + net 字段」「改坐标可能丢网络名（未实测）」——这是 2026-12-13 建立时的未验证假设；原件实测已推翻，详见 `cli-playbook.md` P46 / `eda-cli-map.md` §1。

### 3.3 「改完立即 DRC」的正确姿势

```js
await eda.sch_SourceDocument.waitForPersistReady();    // 等磁盘
await eda.sch_Document.waitForAllDocsConsistent();      // 等画布 ← 少了这步 DRC 读到旧的
const drc = await eda.sch_Drc.check(true, false, true); // 参数顺序千万别错
```

- 必须用 **`check(true, false, true)`** 拿数组；只拿布尔的 `check(true,false,false)` 在 `strict=true` 下把 warning 也算不通过，看不出是新问题还是旧问题
- 比对方式是**条目集合 diff**，不是看总数：本板基线是 0 error / 1 warn（`CHECKFLOATPIN`，USB2/3/4 共 10 个悬空脚），改动后应仍是这 1 条
- DRC **不报**「符号悬空」「标签悬空」「命名不一致」这三类问题 → 它们只能靠 L3 和 BOM 检查发现

### 3.4 不通过时的处置

`netMap` 出现任何差异 → 立即回滚，不要继续后续步骤。回滚依据是第一步落盘的 `netMap` 基线快照，逐键恢复引脚归属。

---

## 3.5 三层检查与「落点危险度」（E7 / E7b 的判据补充）

### 三层，缺一层漏一类

| 层 | 手段 | 抓得到 | 抓不到 |
|---|---|---|---|
| 几何 | `wire-audit.js` 的重叠/T接/端点/交叉/折点压引脚 | 短路、悬空、视觉错乱 | 网络名被改、引脚属性被改 |
| 网络名 | 导线 `net`、引脚 `net`、`netMap` | 同名合并、断网、网络被吞 | 器件值/封装错误 |
| 器件属性 | `props`、`noConnected`、BOM 字段 | NC 缺失、料号缺失 | 布线合理性 |

### 导线落点分三种，危险度从低到高完全不同

| 落点情形 | 电气后果 | 危险度 |
|---|---|---|
| 线与线**交叉** | **不连通**（无节点），仅视觉问题 | 低（但埋隐患：日后误加节点即短路） |
| 线与**标签**文字重合 | 无电气后果，只影响可读性 | 低（且标签无包围盒，只能按字号估算） |
| 线**端点**落引脚 | 正常接线 | — |
| **线折点落引脚** | **该引脚被并入本网络** | **高，最隐蔽** |

第三、四行是同一件事的两面：`add` 文档写「导线从连接点上穿过不会连通」，但**折线拐点本身就是某段的端点**，
所以会连通。实测：一根 DP 线被画成蛇形，拐点依次压住 `USB1.A5(CC1)`、`A6(DP1)`、`A7(DN1)`，
结果 `CC1` 网络同时含 D+ 与 D- —— 差分对短路，USB 完全不能工作。

### 关于 `netMap` 的硬判据

同一网络内**同时出现以下成对引脚名，必然是短路，无例外**：

- `DP* / D+` 与 `DN* / DM* / D-`（USB 差分对）
- `CC1` 与 `CC2`（Type-C 配置通道）

已固化为 `wire-audit.js` 的 `diffPairShort`，判据不依赖任何几何。

---

## 4. 脚本与环节的对应（脚本插在哪）

| 环节 | 必跑脚本 | 何时跑 | 输出怎么用 |
|---|---|---|---|
| E3/E4 只读审计 | `audit/wire-audit.js` | 首次接触工程时 | 存档为**基线**，后续所有 diff 都对着它 |
| **E7b 用户改过之后** | `audit/wire-audit.js` | 用户一说「我改了」就跑 | 与基线比 → 出问题清单 |
| E7 自己的改动之后 | 同上一份，跑两次 | 改前 / 改后 | `netMap` 逐键 diff |
| E9a 需要改线 | `fix/rebuild-wires.js` 或手写 `remove+add` | 确认要动几何时 | 跑完立刻回跑审计 |
| E9b 改坏了 | `importProjectByProjectFile` 重导入 | 手工修复不收敛时 | 审计应等于基线六个数 |

**脚本使用方式、输出字段含义、判读标准** → 见 `scripts/README.md`。

---

## 5. 记录规范

- 每完成一个动作，立即在 `docs/log.md` 追加一条，编号 `L-xxx`，包含：**指令行为 / 事件 / 结果 / 证据**
- 任何「已验收」必须有对应 log 条目；没有证据的结论一律标 `待验证`
- 发现先前结论错误，在 log 里记「更正」并回写 `cli-playbook.md`
- **统一记录格式：「CLI 要看的东西 → 实际含义 → 我能据此断言什么」**。只写「读到了 X」不算记录，必须写清 X 代表什么、以及它**不能**代表什么
