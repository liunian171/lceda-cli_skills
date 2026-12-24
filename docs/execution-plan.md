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
| **E24** | **USB 簇 v8 收口**（新，待用户主导） | E22 | 现象/进展：L-055——P1 J1 簇已对齐引脚、上下 GND 分网（GND 29→26、新增 USB_GND 3 脚、net 38→39、连接 137 不变）；fix5 后 DRC 0；fix6 移属性后未重渲染、未重跑 DRC；7 个 apply 脚本待合并、`design/_v8_*` 草稿待清理。待做：重渲染目检 R1/R2 文字、重跑 DRC、合并脚本、清理草稿、更新状态表 | 收口报告 + 单一 apply 脚本 | fix6 后 DRC 0、wire-audit netMap 逐键符合期望（GND −3 / USB_GND +3 / 其余 36 网不变）、check-coincide 0、renderRegion 目检无新增压线 | **未开始 · 不自动执行**（v9 轮已补：重渲染目检 R1/R2 文字、DRC 0 复跑，见 §7；合并脚本/清草稿仍未做） | `pending-flows.md` B-5 |
| **E25** | **U2(CH340C) 簇 v9：C1/C6 对齐引脚 + 独立 Ground 符号**（本轮，用户 m00753） | E19/E24 | 已做（L-056）：C1→(680,385)、C6→(1000,415)；删 3 旧线建 5 线（CH_V3/+5V/GND_U2/GND_C1/GND_C6）；3 个 Ground netflag 独立符号 + 20 单位短线；GND 短线 Name 隐藏；CH_V3/+5V 标签与 C1/C6 文字挪位；单一幂等脚本 `scripts/build/uno-v9-apply-p1.js` | `design/uno-v9-apply-p1.json`、`design/uno-v9-after-audit.json`、`design/uno-v9-after-coincide.json`、`design/shots/uno-v9-after-*.png` | wire 26 / seg 38 / comp 30 / net 39 / 连接 137；overlap/tJunction/endpoint/crossing/midCross/diffPairShort 0；DRC 0；netMap 与 pre 逐键 0 diff；coincide ok；渲染目检通过（labels 粗框误报 1 条已记非缺陷） | **已完成（执行+验收）** | L-056 / P67 / build-journal §24 |
| **E26** | **netflag 四类型写入补齐探针（VCC / AnalogGround / ProtectGround）**（新，待用户主导） | E25 | 待探究：硬约束 15 已列 4 类 `Power / Ground / AnalogGround / ProtectGround`，但工程里只实测过 `Ground`(GND) 与 `Power`(+5V)；需探针：`create('AnalogGround','AGND',x,y,0)`、`create('ProtectGround','PGND',x,y,0)`、`create('Power','VCC',x,y,0)` 是否成功、返回 `componentType/net/subPartName`、rot0 几何与文字中心、删符号清理、`Global Net Name` 是否与网表并入一致 | 探针记录（写入 playbook P68 状态列）+ 清理证实 | 四类均可建、可删；rot0 几何/文字中心实测；不残留图元、DRC 不增 | **未开始 · 不自动执行** | `pending-flows.md` B-7 |
| **E27** | **wire-audit.js 适配分支 WIRE 组**（新，待用户主导） | E21/E25 | 现象：L-058 中共享网标的 2 个分支组在 `getAll().line` 里被序列化成含虚构斜线的链 → 旧 `wire-audit.js` `pins.midCross` 报 8 条假阳性（新脚本 `wire-graph-audit.js` 读源 LINE 为 0）。**L-072 已完成**：`wire-audit.js` 的 wires 几何源改为 `sys_FileManager.getDocumentSource('active')` 的 `LINE` 记录（单段线看两端点，多 LINE 分支组段端点合法；只有线段中段压引脚计入 `midCross`）；保留 `netMap`/labels 逻辑；P1/P2 `midCross` 14/23→0，P3/P4 读数不变，netMap 不变；`round-accept` P1/P2/P4 PASS（P3 仅存量 B4） | 升级后的 `wire-audit.js` + 回归对照 | 含分支组页面 midCross=0（合法分支端点不计）；单链页读数与升级前一致；`netMap` 不变 | **已完成（L-072）** | `pending-flows.md` B-8 / L-072 / `design/local-migration/e27-summary.json` |
| **E28** | **泛化复用脚本首次写路径实测**（新，待用户主导） | E27/L-059 | 现象：`apply-netflag-groups.js` 与 `align-labels.js` 本轮仅 `dryRun` 对照 P1 终态验证（9 组全 EXISTS、12 标签全 KEEP）；其真实写入分支（删除/创建导线、createNetFlag、Attribute.modify、save）复用 fix3/既有脚本已验证的同一 API 序列，但**新脚本本体写路径尚未落盘实测**。**进展（L-060）**：`apply-netflag-groups.js` 写路径已在 P1 下壳 GND 更正首次实写验证（remove 2 线重建 2 组 `GND`+`Ground`，回读 wireOk/flagPinOk、DRC 0、save true、round-accept PASS）；`align-labels.js` 写路径与 `round-accept.py` FAIL 负例分支仍未实测。待做：下次用 `align-labels.js` 真写 + 构造 gate 负例；若出现与旧脚本行为差异，回写 playbook P70/P72 与脚本 | 首次实测 JSON + `round-accept.py` PASS + 渲染图 | 新脚本写后 group/flag/Name/netMap/DRC 与预期一致；幂等重跑全 EXISTS/KEEP；无残留 | **未开始 · 不自动执行**（部分验证：L-060 已实写 apply 脚本） | `pending-flows.md` B-9 |
| **E29** | **`apply-netflag-groups.js` 超时/并发改造：整折线一次 create**（新，待用户主导） | L-061/E28 | 现象：对 P2 3 组（~17 段）实写时逐段 create+sleep 超过 invoke 240s → REQUEST_TIMEOUT（后台仍继续写，留 3 根残线）；并发恢复脚本导致拆组叠 Name/旧锚点符号。待做：每组连通树改为**一次** `create(完成 segs 数组, net)`；写前只读探测残留线/符号；输出耗时与残留检测；超时/重入手册化（先只读探针确认再恢复） | 改造后的 apply 脚本 + 实写证据 | 3 组整折线一次 create 后 1 个 Name、无残线、DRC 0、save true、总耗时远低于 240s；重跑幂等 EXISTS | **未开始 · 不自动执行** | `pending-flows.md` B-10 / P74 |
| **E30** | **P2 c4/c5 按硬约束重画 + 标签成列（含存量 B3 GND/RESET）**（新，待用户主导） | L-061 | 现象：P2 仅 c3（U3 簇）已按 14/15/16/17 重画；c4「4 复位电路 · SW1」与 c5「5 状态指示 · LED」仍为旧图（导线乱绕、标签未成列、`8821b97cf447ff22` 源 LINE 23 段含斜段/零长重复段）；存量 B3 `CLASH_DIFF_NET`：`GND@(440,420)` vs `RESET@(395,420)`（dx=45），使 U3 轮 `round-accept.py` 唯一 FAIL。待做：按硬约束 14/15/16/17 重画两簇（**优先按约束 20 整簇生成器**：器件表→线段表→符号表→端口表→属性表 + 清理旧物 + 整折线一次 create + 生成期断言，P77/P76）；复跑验收使 B3=0、PASS | `uno-p2-c4c5-*.js` + 审计/闸门/渲染证据 | c4/c5 几何全 0、coincide ok、blind B3=0、netMap 逐键 0 diff（或显式声明预期）、round-accept PASS | **已完成（执行+验收；L-070反馈修正后PASS）** | `design/uno-feedback-p2-accept.json` PASS（0 issues）；`design/shots/uno-feedback-e30-*`；L-069/L-070/P80/P81 |
| **E31** | **存量横向滤波电容按新朝向规范重排**（新，待用户主导） | L-062 | 现象：L-062 新规范要求滤波/去耦电容竖直摆放（rot90/270，电源脚朝上、地脚朝下就近 Ground）、电阻横向；刚改的 P2 U3 簇 C7 已竖放，但 P1 C1(rot180 横向)/C6(rot0 横向) 仍为历史横向终态、其他页电容朝向未核查（P2 C5 归 E30 一并改）。同时「地符号就近/同侧共享」为定性规则，尚无自动判据。待做：P1 C1/C6 旋竖直并按就近/同侧补 Ground 符号、重排相关导线/标签；核查其余页电容朝向；评估是否给就近地/竖放补检查项 | 重排脚本 + 审计/闸门/渲染证据 + 规范检查项评估 | C1/C6 竖放后 netMap 逐键 0 diff（或显式预期）、DRC 0、graph 全 0、coincide ok、round-accept PASS、渲染无压线 | **已完成（执行+验收；L-070反馈修正后PASS）** | `design/uno-feedback-p1-accept.json` PASS（0 issues）；`design/shots/uno-feedback-e31-*`；L-069/L-070/P80/P81 |
| **E32** | **生成期断言共享 preflight 模块 + 整簇生成器模板化**（新，待用户主导） | L-064 | 现象：约束 19 的 9 项断言目前散在 `uno-u3-opt3-p2.js`、`b02_build.js` 等脚本内，无共享 preflight 模块；约束 20 的整图/整簇生成器只有样板无模板。待做：抽出共享断言模块（器件表/线段表/符号表/端口表/属性表 + 簇清理清单 → `errors[]` + 回读校验），接入现有 build/fix 脚本；把整簇生成器模板化（E30 按此执行） | `scripts/lib/preflight.js`（或等价）+ 接入改造 + 样板 | 新脚本接入断言；断言负例能触发 `errors[]` 且不落盘；E30 用模板一次通过；round-accept PASS | **已完成（preflight 库 + 接入 E30/E31 + composer + 模板，2026-12-19 L-069）** | `scripts/lib/preflight.js` + `.test.cjs` PASS；`scripts/templates/cluster-generator.src.js`；L-069 / P80 |
| **E33** | **本地模式迁移与重新基线**（2026-12-19，用户选定 P0） | E0 + L-067 | `mode=HALF_OFFLINE`；把 UNO R3 的 `.epro2` 备份导入为本地 `.eprj3` 新副本；`openProject` 回读活动树；四页重新采样并对照云端基线 | 导入时本地项目 `0fe460a7…` @ `...\UNO-R3-local\Arduino UNO R3 最小系统板 · 原理图`；用户移动后当前 `06510fed…` @ `D:\666WorkSpace\LCEDA_WorkSpace\Arduino UNO R3 最小系统板 · 原理图`（L-069）；`design/local-migration/*` | 活动树仍为 4 页；P1/P2 的 wire/label/comp ID、导线几何、label parent、netMap 与云端最新快照全等；P3/P4 netMap 一致 | **已完成（执行+验收）** | L-068 / P79 |
| **E34** | **本地项目级 DRC `ATTRMATCHCODE`（C6/C7）定位与处置**（审查登记） | E33 | L-071 已定位根因：C6/C7 的 `Name` 属性是字面量 `CL21A106KAYNNNE_C2922480`，同类 C1/C5 为 `={Value}`；临时副本实测改 `Name`→`={Value}` 后 DRC `[]`，改回 `Supplier Part=C2922480` 仍 `[]`，save/reopen 后仍 `[]`（单改 Supplier Part→C15850 不清 warn）。**L-072 已应用**：`scripts/fix/uno-e34-name-attr-fix.js` 把原件 C6/C7 的 `Name` 改为 `={Value}`，save true；四页 DRC 0；netMap/wires 与改前全等；P1/P2/P4 gate PASS（P3 仅存量 B4） | 根因报告 + 用户确认的处置方案 + 应用结果 | 本地新基线明确；若修改则记录预期属性差异，DRC 条目集不增、netMap 不变 | **已完成（L-072）** | `pending-flows.md` B-14 / L-072 / `design/local-migration/e34-apply-result.json` / `after-e34-P{1..4}.json` |
| **E35** | **P1 `.esch2` format validate 110 条 `SCHEMA_REQUIRED` 根因**（审查登记） | E31/L-069 | L-071 已定位：严格模式 P1 110 条 = **10 个 `NO_CONNECT` ATTR × 缺 11 字段**（更正此前“11 个 ATTR”笔误）；P3 另有 3 个 `NO_CONNECT` ATTR × 11 = 33 条，P4 另有 2 个 TEXT 各缺 `strikeout` = 2 条，P2 0 条；`--lenient true` 四页均 `ok:true`。属历史最小记录，不是 E31 新增；EDA 可打开/保存/渲染。**L-072 用户确认采用 `--lenient` 验收口径，不归一化源文件**；E34 修改后四页 strict 计数不变、lenient 仍全 true | 根因结论 + 用户确认的验收口径 | 不把既有 110 条误算本机写坏；若修，格式错误数下降且 netMap/DRC 无回归 | **已完成（L-072，采用 --lenient 口径）** | `pending-flows.md` B-15 / L-072 / `design/local-migration/e35-format-validate.json` |
| **E36** | **P3 标签列对齐（存量 B4 `COLUMN_IRREGULAR`）**（审查登记） | E33/L-071 | L-075 已收口：仅移动 4 个标签（D13/+5V → x=910，AREF/GND → x=920；其余 10 个保留 x=930 等距列），y 不变、仍在各自导线上；保存 true，四页 DRC 0，`netMap`/wires 全等，blind B1~B5 全 0，`round-accept --max-drc 0` PASS，`renderRegion` 目检通过。未移动器件/导线。 | 快照/审计/验收/截图 | B4=0、netMap 逐键 0 diff、coincide ok、渲染无压字 | **已完成（L-075）** | `design/local-migration/e36-summary.json`、`after-e36-P3.json`、`e36-*-P3.json`、`design/shots/uno-e36-*`；L-075 |
| **E37** | **簇→页整理方法论与 USB 拓展坞副本试点**（新，待用户主导） | E22/L-071 | 现状：USB 拓展坞原件 52 器件 / 57 导线 / 20 网络 / 86 连接，单页；UNO R3 E22 已证明多图页可行。待做：按 `docs/cluster-to-pages-design.md`（REQ-C2P-001）先只读盘点原件 → `cluster-map` / `page-plan` 草案；用户确认后在**副本**上做 2 页试点（P1 USB-C输入与主控/电源/指示，P2 下游USB口）；验收并沉淀通用生成器/案例。原件只读，E37 未开始·不自动执行 | 设计要求文档 + cluster-map/page-plan + 副本分页 + 验收证据 + 通用化 | 设计要求文档评审通过；试点 netMap 逐键 0 diff、DRC 0、graph/coincide 0、页名/标题栏/渲染/重开通过；原件未改 | **未开始 · 不自动执行** | `docs/cluster-to-pages-design.md`；L-073 |
| **E38** | **通用簇级原理图流水线（schema + 需求→选型 + 选型→布线 + 簇→页 + 簇级生成器）**（L-075） | E32/E36/E37设计 | 从 UNO R3 专用脚本抽取通用输入：`lceda-requirements-v1` → `lceda-selection-v1` → `lceda-wiring-plan-v1`（每簇 `lceda-cluster-spec-v1`）→ `lceda-cluster-to-pages-v1` → 单簇 `apply.src.js/.js`；目录 `scripts/design/`、`schemas/`、`tests/`、`examples/pipeline/`。已用 `ldo-led` 5 件/4 网全通和 `uno-like-clustered` 30 件/8 簇/84 簇内网 0 unresolved 生成验证；schema 校验 30/30（1 expected warning）。 | 7 个 schema + 校验器 + 4 阶段脚本 + 编排器 + 目录/示例/测试 | 所有测试通过；`run_pipeline.py` 可复现生成每簇 JS；真实 EDA 写入仍待副本验收（T5 仅 mock） | **已完成（离线工具链，L-075）** | `scripts/design/README.md`、`docs/generic-schematic-format.md`、`examples/pipeline/`、L-075 |
| **E39** | **ESP32-C3 最小系统板原理图（独立新工程）**（L-076） | E38 后续/用户指令 | 完整读文档 → 真实库选型/几何 → 新建独立工程 4 页 → 离线手排 9 簇（26 真实器件） → `cluster_generator.py` 生成真实 apply → 逐簇真写 → 修复实测坑 → 注释/标题栏 → 关闭重开验收。 | `projects/ESP32-C3 最小系统板 · 原理图/`；`design/esp32c3-minimal/`（README、BOM、9 簇 spec/apply、证据、8 张 PNG）；`scripts/build/esp32c3-*` + `gen_esp32c3_minimal.py`；`docs/build-journal-esp32c3-minimal.md`。 | 25 网/101 连接与离线 expected 逐键一致；4 页 DRC 0；P1–P3 gate PASS；wire/graph/coincide/blind B2–B5 0；重开 P1–P3 隐藏明细表、P4 显示；原 UNO 未改。 | **已完成（L-076）** | `design/esp32c3-minimal/final-verification.json`、`docs/log.md` L-076、P86 |
| **E40** | **ESP32-C3 最小系统板后续硬件/制造签核**（新，待用户主导） | E39 | 待做：封装/3D 与官方硬件设计指南逐项复核；PCB 布局与天线净空；5V→3.3V 热降额与实测（AMS1117 在 0.5A 约 0.85W 耗散、LDO 选型复评）；USB ESD/TVS/保险丝/浪涌与眼图；BOM/制造文件导出；样机上电时序、EN RC 实测、USB 下载、RF/热像。 | 硬件评审清单 + PCB/制造包 + 样机测试报告 | 热/EMC/ESD 和量产签核通过；本轮不自动开始 | **未开始 · 不自动执行** | `pending-flows.md` B-19；`design/esp32c3-minimal/README.md §5` |
| **E41** | **ESP32-C3 原理图四类用户反馈整改 + 规范/脚本补强**（L-077 审查 → **L-078 已完成**） | E39/L-077 | 用户反馈：① GND/+5V 网络符号默认方向导致符号压线；② SW1/SW2 四脚按键 1–2、3–4 分别内部短接，外部不要并线、未用脚可 NC；③ R7/R10 的 +3V3 端与 J1 的 VBUS/GND 可直连，需定义折线例外；④ 7 只电容全部 rot90 导致 GND 在上/正端在下（应 rot270、挂电源轨下方）。**L-078 已执行 A/B/C**：同路径干净重建并逐簇真实 apply；文档/规范修订；preflight/cluster schema/generator/模板/selection_to_wiring/测试补齐；新独立审计通过。 | 最终工程 + `design/esp32c3-minimal/README.md`、`final-verification.json`、`evidence/e41-final/*`、8 张最终 PNG；AGENTS/generic/P86/P87；`scripts/lib/preflight.js`、`cluster_generator.py`、`selection_to_wiring.py`、`scripts/audit/esp32c3_e41_*` | **已达成（L-078）**：25 网/97 canonical 连接、6 NC、四页 DRC 0、三页 gate PASS（diff 仅预期 4 脚去重）、新审计 0 违例（flag 压线/折线/电容极性/内部短接），重开四页 doc/netMap/wires 全等，GUI 4 页；296 离线测试 OK。未做 PCB/热/制造（仍 E40）。 | **已完成（L-078）** | `design/esp32c3-minimal/final-verification.json`；`evidence/e41-final/{accept-P*,e41-audit*,reopen-*}`；`docs/log.md` L-078；P87 |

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
- v7 设计（L-053，**未落盘**）：按用户新规范重排 P1 c2 / P2 c3~c5 / P3 c6~c8（J1 簇待用户专门指导）；电源网用 netflag（`Ground`/`Power`）；同簇引脚同轴直连；跨簇 stub+Name；无交叉、标签不压字；DRC 0 / netMap 0 diff / 重开验收。当前无 v7 plan/脚本。**该口头新规范已正式化为 `AGENTS.md` 硬约束 14（网络标签对齐）+ 15（特殊网络 netflag 符号，4 类型映射），见 L-057 与 §8。**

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

---

## 6. E24 进展（2026-12-19，L-055 · USB 簇 v8，执行中被叫停）

用户指定「对 UNO R3 的 USB 部分：元件与 J1 引脚对齐（R1 对应 DP1/DP2 → 对齐 DP1，其余类推）；J1 的 GND 用网络标签，上侧 GND 连起来、下侧 GND 连起来，上下两侧分开」。

- 已做（P1 `1ea7c759aced6d86` J1 簇）：R1→DP1(A6,390)、R2→DN1(A7,380)、R3→CC1(A5,410)、R4→CC2(B5,350)，rotation 180；DP2(B6)/DN2(B7)/VBUS×2 用同名 stub；GND 上侧 3 脚并入主地、下侧 3 脚（B1A12,2,3）组成新网 `USB_GND`。
- 读数：`design/uno-v8-pre-audit.json`（16 wire/110 seg/38 net/137 连接）→ `design/uno-v8-after-audit.json`（24 wire/56 seg/39 net/137 连接；GND 29→26；USB_GND=[J1.2,J1.3,J1.B1A12]；overlap/tJunction/endpoint/labels/diffPairShort 0；crossing diff 1 为 CH_V3×GND@(745,415) 无节点；pins.midCross 3 为同网 GND 线在 U2.1 的折点）；`uno-v8-after-coincide.json` 全 0。
- DRC：fix4/fix5 后 0；fix6 只移属性文字，之后**未重跑 DRC**（未验证）。
- 未做（不自动执行，归 E24）：① fix6 后重渲染目检 R1/R2 文字；② 7 个 v8 脚本合并成一个可复现 apply 脚本；③ 清理 `design/_v8_*` 草稿；④ 更新 AGENTS/README 状态表；⑤ P1 其余簇仍为 v6 状态（v8 只动 J1 簇）。
- **状态**：v8 执行已停止（用户 m00541/m00542 叫停）；E24 **未开始 · 不自动执行**。经验已回写 playbook P66。

---

## 7. E25 进展（2026-12-19，L-056 · U2 CH340C 簇 v9）

用户指定（延续 USB 部分）：C1/C6 对齐 U2 引脚；电容负端与 U2.1(GND) 用独立 Ground 网络标识，不用普通文本标签；同网标签不交叉。

- 已做：C1→(680,385)（pin1 700,385 / pin2 660,385）、C6→(1000,415)（pin1 980,415 / pin2 1020,415）、U2 不动 (860,380)；删旧线 3 根（fdc31024fc6eec5c / 18ae329a611f2022 / 4a3dcdbb702c4feb），新建 5 根（CH_V3 700..815@385、+5V 905..980@415、GND_U2 740..815@415、GND_C1 640..660@385、GND_C6 1020..1040@415）；3 个独立 Ground 符号 @(640,385)/(1040,415)/(740,415)（netflag，rot0，pin 在短线端点，与器件引脚不重合）；GND 短线 Name 隐藏（valueVisible=false）；CH_V3 Name→(704,385)、+5V Name→(930,415)、C1/C6 文字随移。
- 读数：`design/uno-v9-pre-audit.json`（wire 24 / seg 56 / comp 30 / net 39 / 连接 137）→ `design/uno-v9-after-audit.json`（wire 26 / seg 38 / comp 30 / net 39 / 连接 137）；overlap 0 / tJunction 0 / endpoint 0 / crossing diff 0 / midCross 0 / diffPairShort 0 / labels dangling 0；netMap 逐键 0 diff；check-coincide ok（pin 47 / label 29，0 重合）；DRC 0；save true。
- 残留（已知非缺陷）：labels.diffNetRectHitCount=1 是 GND_U2 文字粗框(±9×±6)碰 CH_V3 线，实际文字 y387.6..392.4 离导线 2.6，渲染目检无重叠。
- 渲染：`design/shots/uno-v9-after-u2.png`、`uno-v9-after-usb.png`、`uno-v9-after-full.png`（renderRegion）。
- 未做（不自动执行）：`design/_tmp/v9_*` 草稿清理（R4）；E24 的 v8 脚本合并与 `_v8_*` 草稿清理；README 状态表更新。
- **状态**：E25 **已完成（执行+验收）**；E24 仍 **未开始 · 不自动执行**（仅补做了重渲染与 DRC 复跑）。

---

## 8. 规范落地：硬约束 14（标签对齐）+ 15（特殊网络 netflag 符号）（2026-12-19，L-057）

**缘起**：用户提问「当前规范里有没有网络标签对齐、特殊网络标签用图中符号的规范」，核查结论是两条都没有成文（只有判据/局部记录）；用户随后指示「切到 Work 模式，把这两条补成正式条款」。

- **已写入 `AGENTS.md` §四**：
  - **硬约束 14（网络标签对齐）**：同簇/同组标签成列（同 x、y 等距 10、落 5 栅格）或成行（同 y、x 等距）；先设计首段长度，或平挪标签（零网表风险）；禁止为对齐动器件/导线；验收 = B4 `COLUMN_IRREGULAR` 0 + `wire-audit` labels + 渲染目检；存量只晶振四网实测成列（`x=815`, y 340/350/360/370），其余页未统一（未验证）。
  - **硬约束 15（特殊网络 netflag 符号）**：菜单 5 项 ↔ 4 类型——VCC(V)/+5V → `Power`、地(G) → `Ground`、模拟地(A) → `AnalogGround`、保护地(P) → `ProtectGround`；引脚→20 单位短线→独立符号 rot0；短线 `net` 写网名、自动 Name 隐藏；`Global Net Name` 逐字一致；跨页同名全局连通；验收 netMap + DRC 0 + coincide 0 + 渲染。
- **已回写 `docs/cli-playbook.md` P68**：条文表 + 佐证来源（用户截图、`doc api --class-name ESCH_SourcePrimitiveComponentNetFlagType` 的 4 个枚举值及朝向说明、P63/P67 实测）。
- **证据分级**：`Power`/`Ground` 有 P63/P67 实测；`AnalogGround`/`ProtectGround`/`Power`(VCC 网名) 仅 API 枚举确认，**写入/几何未实测** → 登记 `pending-flows.md` B-7，引出 **E26（未开始 · 不自动执行）**。
- **本轮未改工程**：只改文档（AGENTS.md、cli-playbook.md、execution-plan.md、pending-flows.md、log.md、build-journal §25），未调用任何写工程接口。

---

## 9. UNO R3 P1 USB 部分优化（2026-12-19，L-058，用户「对USB部分进行优化」）

**用户指令**：优化 USB 部分；补充要求「滤波电容 C6 还是要连到 VCC 引脚上，只是 +5V 标签共享；A1B12 和 pin1/pin4 引脚同理，共享同一个 GND 标签」。

- **范围**：仅 P1 `1ea7c759aced6d86`；写前 `design/snapshots/pre-usb-opt.json`（wire 26 / net 39 / 连接 137 / DRC 0）。
- **做了**：
  1. 特殊网络改 netflag 符号：GND 用 `Ground`、+5V 用 `Power`；删除文本 GND/+5V 桩线；20 单位短线 + 独立符号（硬约束 15）；短线自动 Name 全隐藏。
  2. C6.1—U2.16 用导线 W1+W2 直连（同组 `3abcf0303c30916b`，首段传 net、第二段不传 net），线上共享 1 个 `Power +5V` @(955,415)。
  3. J1 GND 引脚 A1B12/pin1/pin4 导线相连（同组 `ddfa5755c3de6511`，三段 create，仅首段传 net），共享 1 个 `Ground GND` rot180 @(390,480)。
  4. R3 Ground 改 rot180 @(160,410)（文字 435 不压 UD_N/USB_DP 线）；R4 GND 改 L 形线至 Ground rot0 @(140,365)（文字 340，与 +5V 分开）；B4A9 Power rot0 @(165,340)；全部坐标落 5 网格。
  5. 标签对齐：J1 左侧 x=250（USB_GND 330、CC2 350）、x=285（USB_DP/DN 370~410 等距 10）；U2 侧 x=785 补齐 CH_V3→(785,385) 成列（365/375/385/395/405）；UD_N→(125,380)、USB_GND hook→(345,300)；R4.Name→(190,333)。
- **验收读数**：`after-usb-opt2.json` wire 25 / 真实 LINE 34 / comp 18 / net 39 / 连接 137 / DRC 0；`netMap` 对 pre 逐键 0 diff；`check-coincide` ok（pin 53/label 34/0 重合）；`wire-graph-audit.js`（源 LINE）overlap/tJunction/endpoint/crossing 全 0、multiNetGroups []、pins midContacts 0（endpointContacts 43）；`blind-check` 仅 9 条 netflag Name B1 伪影（B2/B3/B4/B5=0）；`wire-audit` 几何项 0，midCross 8 全在 2 个分支组的 API 序列化伪斜线上（P69/B-8/E27）；渲染 `design/shots/uno-usb-opt-after-{full,labels,left,shell,c6}.png` 目检通过。
- **脚本**：`scripts/build/uno-usb-opt-apply-p1.js`（首轮）、`uno-usb-opt-fix2-p1.js`（失败留证：DRC6）、`uno-usb-opt-fix3-p1.js`（终态）；`scripts/audit/wire-graph-audit.js`（新，分支组真几何审计）。
- **未做（不自动执行）**：E27（把分支组真 LINE 读取并入旧 wire-audit.js）；E26（AnalogGround/ProtectGround/VCC 探针）；v8 脚本合并/草稿清理（E24）等历史项未动。
- **状态**：本轮完成（执行+验收）；E27 新增为 **未开始 · 不自动执行**。

---

## 10. 本轮操作沉淀为经验/脚本/规范（2026-12-19，L-059，用户指令「总结成经验和脚本以及规范 + USB 特化布线总结」）

**用户指令**：把上面过程中以后会重复出现的操作总结成对应的经验、脚本与规范；对 USB 元件的特化布线操作也做总结。本轮**只改文档/脚本并对活工程做只读 dryRun 验证，不改动 UNO R3 工程数据**。

- **规范（AGENTS.md §四 新增 16/17）**：
  - **16 · 导线连通组（WIRE 组）写入语义与真几何口径**：首段 `create([seg],net)`、后续并入段不传 net；T/分支拆段到端点；全部坐标 5 网格；新线不得接触既有线；分支组 `getAll().line` 为伪几何，几何验收以源 `LINE`（`wire-graph-audit.js` / `round-accept.py --graph`）为准；通用写入 `apply-netflag-groups.js`。
  - **17 · 共享网络标识**：同网多脚（电容↔VCC、连接器多 GND 脚）实线连树 + 共享 1 个 netflag；去耦/滤波电容必须导线直连目标芯片电源脚，仅线上共享符号；同网异地可各自符号靠 Global Net Name 连通；符号锚点不与器件引脚重合。
- **USB-C 16P 特化布线规范（新文档 `docs/usb-interface-wiring.md`，并列入 AGENTS §五 文档地图）**：J1 pin→net 表（DP1/DP2、DN1/DN2 同网；CC1/CC2 独立；VBUS×2；上壳 GND(pin1/4/A1B12) 与下壳 USB_GND(pin2/3/B1A12) 按设计分网；SBU NC）；电阻按脚 y 行对齐（R1/R2 22Ω、R3/R4 5.1k，rot180 pin1 朝连接器，同网第二焊盘不摆第二颗电阻）；共享符号拓扑（VCC/C6 树 `3abcf0303c30916b` + Power@955,415；J1 GND 树 `ddfa5755c3de6511` + Ground rot180@390,480；R3/R4 接地；B4A9/A4B9 各自 Power）；标签列（x=250 / x=285 / x=785，等距 10）；U2 侧配套（C1/C6/U2.1 接地、UD_P/UD_N/CH_V3/D0/D1/DTR）；7 步复用流程、坑清单、终态证据索引。
- **脚本（3 个通用复用脚本 + 证据）**：
  - `scripts/fix/apply-netflag-groups.js`：共享网络组参数化写入（树连通/5 网格/flag 锚点/引脚重合/既有线接触预检；`remove` 清理；源 LINE 回读；Name 唯一隐藏；幂等 + `dryRun`）。
  - `scripts/fix/align-labels.js`：标签成列/成行批量对齐（只改 Name 属性；`netMap` 0 diff、parent 不变、无标签重合、DRC 不增；幂等 + `dryRun`）。
  - `scripts/audit/round-accept.py`：单命令验收闸门（netMap/DRC/wire-audit/graph/coincide/blind 一次 PASS/FAIL，B1 按父级是否为现存器件分类，粗框/旧 midCross 记 WARN）。
  - **验证（只读）**：`apply-netflag-groups.js` 对 P1 终态 9 组 `dryRun` → 9/9 `EXISTS`、group/flag id 全对、0 错误（`design/uno-usb-opt-reuse-groups-dryrun.json`）；`align-labels.js` 对 P1 三列 12 标签 `dryRun` → 12/12 `KEEP`（`design/uno-usb-opt-reuse-align-dryrun.json`）；`round-accept.py` 对 P1 既有终态产物 → **PASS**（14 项检查通过、2 WARN、0 issues；`design/uno-usb-opt2-accept.json`）。
- **经验（playbook 新增 P70/P71）**：P70 三脚本用法/参数/幂等/证据/组合范式；P71 USB-C 簇特化范式汇总（指向 `docs/usb-interface-wiring.md`）。
- **未做/待用户**：新脚本**写路径**未单独落盘实测 → 登记 `pending-flows.md` B-9 → **E28（未开始 · 不自动执行）**；E27（旧 wire-audit 适配分支组）、E26（netflag 两类型探针）未动；历史 E24（v8 脚本合并/草稿）未动。
- **状态**：本轮文档/脚本沉淀完成；工程数据零改动。

---

## 11. 更正：USB 下壳地并入主地 GND + 旋转提醒（2026-12-19，L-060，用户纠错）

**用户指令**：指出 `docs/usb-interface-wiring.md` 的「下侧壳地 USB_GND 独立成网」是之前 AI 理解错了——下侧壳地依旧是 GND，和上侧壳地一样；电阻模板规则要补充「符号朝向若旋转，引脚/文字偏移随之变化」的提醒说明。

- **范围**：仅 P1 `1ea7c759aced6d86`；写前基线 `design/snapshots/pre-usbgnd-merge.json`（25 wire / 43 seg / comp 18 / label 32 / net 39 / conn 137 / DRC 0）。
- **做了**：
  1. 工具前置：CLI 默认激活页可能非目标页（直接 snapshot 采到「电源与复位指示」13 wire/11 comp）→ 给 `snapshot.js`/`wire-audit.js`/`check-coincide.js`/`wire-graph-audit.js` 加可选 `pageUuid`+`projectId` 先激活（缺省不变），随后重采 P1 正确基线。
  2. `apply-netflag-groups.js` 真实写入（E28 的 apply 写路径首次实测）：`remove.wires` 删 2 根 `USB_GND` 旧线 → 同几何重建 2 组 `GND`+`Ground` rot0：B1A12 `Ground`@(220,330)（组 `5d3a0b6a1409f338`）、pin2/pin3 钩形组 `Ground`@(345,290)（组 `9086a4f28fcb36d4`）；旧 `USB_GND` 标签随旧线删除、自动 Name 隐藏。`dryRun` 2 组 `CREATE_GROUP`、`dryRun:false` `ok true/errors[]/DRC 0/save true`（`design/uno-usbgnd-merge-apply-p1.json`）。
  3. 文档更正：`docs/usb-interface-wiring.md` 改为上下壳同属 GND（pin2/pin3/B1A12 改 Ground 符号与坐标），§二 增「规则 5 旋转提醒」，§三/§四/§六/§七/§八 同步；playbook P66 加更正注、P71 更新、新增 P72；scripts/README、本 §11、pending B-9、journal §28、log L-060。
- **验收读数**：`after-usbgnd-merge.json` P1 25 wire / 43 seg / comp 20 / label 32 / **net 38 / conn 137 / DRC 0**；netMap 仅预期差异（`GND` +J1.2/J1.3/J1.B1A12 26→29、`USB_GND` 删除、其余 37 网不变）；`check-coincide` ok（pin 55/label 36/0 重合）；`wire-graph-audit` 真几何全 0、pins 55 endpoint45 mid0、wires25/lines34；`blind-check` 仅 11 条 B1 netflag Name 伪影（B2~B5=0）；`round-accept.py --allow-net-diff 2` → **PASS**（14 PASS / 3 WARN / 0 issues；`design/uno-usbgnd-merge-accept.json`）；渲染 `design/shots/uno-usbgnd-merge-after-{top,left,full}.png` 目检无压字/压线。
- **未做（不自动执行）**：E26（AnalogGround/ProtectGround/VCC 探针）；E27（旧 wire-audit 分支组几何）；E28 剩项（`align-labels.js` 写路径、gate FAIL 负例）；E24 历史项。
- **状态**：本轮完成（执行+审查+文档回写）。

---

## 12. P2 U3 簇按规范重画 + USB 文档坐标相对化（2026-12-19，L-061）

**用户指令**：① USB 规范中的坐标要加相对坐标信息（换工程仍可用）；② 根据设计规范修改 U3 簇。

- **范围**：仅 P2 `0603b73e03590200` c3 簇「3 5V / 3.3V 电源 · U3」；写前基线 `design/snapshots/pre-u3-opt.json`（wire 13 / seg 99 / comp 11 / label 22 / net 38 / conn 137 / DRC 0）。
- **做了**：
  1. `docs/usb-interface-wiring.md` 全表坐标加相对锚点 Δ（J1 (360,380)、U2 (860,380)）：新增 §〇 换算公式/失效条件、§一~§五双格式坐标、§四 列公式、§六 流程② 锚点重算、§七 坑「换工程照抄绝对坐标」。
  2. P2 U3 簇按硬约束 14/15/16/17 重画：删旧 3 根乱绕线（+3V3/+5V/GND）→ 每组**一次 `create(完整seg数组, net)`** 建整折线 + 共享 1 个 netflag + 隐藏 Name：`+3V3` 组 `57ec1bf615bbe4ef`（7 段，Power@225,460，U3.2—C7.1—U3.4）、`+5V` 组 `2a5ac1735a4c56f0`（5 段，Power@185,400，D1.2—U3.3）、`GND` 组 `bc1a533a5161a312`（5 段，Ground@45,270，U3.1—C7.2）。
- **过程坑**：`apply-netflag-groups.js` 逐段写 3 组超时（240s REQUEST_TIMEOUT），后台仍在写；随后并发恢复脚本导致拆组/双 Name/旧锚点符号；终态用 `scripts/build/uno-u3-opt-fix2-p2.js` 清理重建（`design/uno-u3-opt-fix2-p2.json`：ok true / DRC 0 / save true）。
- **验收**：`design/snapshots/after-u3-opt.json`（wire 13 / seg 93 / comp 14 / label 22 / net 38 / conn 137 / DRC 0）；netMap 对 pre 逐键 0 diff；`design/uno-u3-opt-after-{audit,graph,coincide}.json`（几何 0 / graph 全 0+lines53+pins27 mid0 / coincide ok pin27 label16）；`blind-check` B1 3 条 netflag 伪影 + B3 1 条存量 c4 GND/RESET；`round-accept.py` → **FAIL（15 PASS / 2 WARN / 1 FAIL）**，唯一 FAIL 为 c4 存量 CLASH（非 U3 引入，登记 B-11/E30）；渲染 `design/shots/uno-u3-opt-after-{cluster3,closeup,full}.png` 无压字/压线。
- **未做（不自动执行）**：**E29**（`apply-netflag-groups.js` 改为整折线一次 create / 防重入 / 耗时控制，B-10）、**E30**（P2 c4/c5 整簇重画与标签对齐，含 B3 存量，B-11）；E26/E27/E28 保持未开始。
- **状态**：本轮完成（U3 簇执行+验收；gate 唯一 FAIL 属存量 c4，已登记未自修）。

---

## 13. VIN 符号化 + GND 就近/同侧规范 + 滤波电容竖直（2026-12-19，L-062）

**用户指令**：① `VIN` 也改成特殊电源网络标签；② 加规范：U3 左侧接 GND 引脚与右侧接 GND 引脚的 GND 符号不共享，侧重同侧共享一个 GND 符号的就近原则（如 J1 上侧/下侧 GND 符号不共享）；③ 滤波电容一般竖着摆、横着一般是电阻和其他元件；④ 完善规范和刚才的原理图。

- **规范**：`AGENTS.md` 15 补电源类（含 VIN）统一 Power 符号；17 改「共享网络标识与就近接地」（电源连树共享 1 个 Power；地类同侧/就近共享、不同侧各自独立靠 Global Net Name 连通，禁止长绕线硬串）；新增 18 元件朝向（滤波/去耦电容竖直 rot90/270，电阻/二极管横向；存量不追溯，归 E31/B-12）。`docs/usb-interface-wiring.md` §三 规则 5、§五 朝向规范、§七 坑同步。
- **原理图（P2 c3 U3 簇，`scripts/build/uno-u3-opt3-p2.js` → `design/uno-u3-opt3-p2.json`：ok true / DRC 0 / save true / totalMs 39267）**：
  - C7 `rot270` @(150,300)：pin1(150,320) 上接 +3V3、pin2(150,280) 下就近 Ground；删旧 4 线 + 旧 3 flag；建 5 组整折线组各一次 `create(segs,net)` + 5 个 netflag + 隐藏导线自动 Name：VIN Power@(110,370)（`d8e795e77b8c39c0`/`daa84324f29b543e`）、+5V Power@(185,400)（`2e881f988cd86100`/`b002c549cbe1c707`）、+3V3 Power@(225,460)（`d7f18ba0488c4f3a`/`8ba81ca545be3d7c`，7 段 U3.2—C7.1—U3.4）、GND_U3 Ground@(45,470)（`1b26b9c10a3f7fae`/`e52faa79d76f63ec`）、GND_C7 Ground@(150,260)（`bac56074a06e3c78`/`6353e3c57a0ac9e8`）。
- **验收**：`design/snapshots/after-u3-opt2.json` 14 wire / seg 86 / comp 16 / label 23 / net 38 / conn 137 / DRC 0；netMap 对 `pre-u3-opt2` 逐键 0 diff；graph 14 wires / lines 50 / 全 0 / pins 29 endpoint29 mid0；coincide ok pin29/label19；audit labels dangling0 rectHitDiff 0；blind B1 5 伪影 + B3 1 存量 c4；round-accept FAIL 仅该存量（15 PASS/2 WARN/1 FAIL；`design/uno-u3-opt2-accept.json`）；渲染 `design/shots/uno-u3-opt2-after-{closeup,cluster3,full}.png` 目检通过。
- **未做（不自动执行）**：**E31 · 存量横向滤波电容按新朝向重排**（P1 C1/C6 等，B-12；P2 C5 并入 E30）；E29/E30/E26/E27/E28 保持未开始。
- **状态**：本轮完成（规范 + U3 簇二轮写入 + 验收；gate 唯一 FAIL 为存量 c4 B3，已登记 B-11/E30）。


---

## 14. 导入开源 skill 的两个做法：生成期断言 + 整图/整簇生成器（2026-12-19，L-064，用户指令「把这两个点导入到我们的 skills 里面」）

**用户指令**：把上一轮分析出的两点导入本仓库规范：① 规范数值化并前置（生成期断言）；② 新建/重画场景用整图/整簇生成器而非增量补丁。

- **做了（仅文档/规范，无 EDA 写操作）**：
  1. `AGENTS.md` §四 新增 **19 生成期断言**（9 项最小断言集，落盘前 `errors[]` 断言、失败中止、回读校验）与 **20 整图/整簇生成器优先于增量补丁**（器件表→线段表→符号表→端口表→属性表、清理旧物、整折线一次 create、幂等可重跑；增量补丁仅限零网表小改）。
  2. `docs/cli-playbook.md` 新增 **P76**（生成期断言清单）与 **P77**（生成器 vs 增量补丁对比 + 判读要点）；`scripts/README.md` 追加「生成器与生成期断言约定」；`docs/log.md` L-064；`docs/build-journal-uno-r3.md` §31。
  3. 登记 **E32**（把生成期断言抽成共享 preflight 模块并接入现有 build/fix 脚本；B-13），E30 备注补「按约束 20 用整簇生成器执行」。
- **依据**：`experiments/openskill-unor3/scripts/b02_build.js`（`seg()` 5 栅格断言；31 器件/155 段/20 flag/61 port/62 属性一次生成，errors=[]）；本仓库 `scripts/build/uno-u3-opt3-p2.js`（删旧 4 线 → 5 组整折线一次 create，ok true/DRC 0/save true）。
- **未做（不自动执行）**：**E32**（共享断言模块抽取）；E29/E30/E31/E26/E27/E28 保持未开始。
- **状态**：本轮完成（规范导入；未动工程状态）。

---

## 15. 在线工程保存到本地（2026-12-19，L-067）

**用户指令**：在线模式下，把与本项目文件夹有关的工程保存到本地。

- 实测 `mode query` 为 ONLINE；团队 `5dfafee35c5745c38792b26fb6191e2f` 共 29 工程、7 文件夹。按文件夹成员反查确定仓库引用的 6 个工程（3 个 USB 拓展坞、2 个 UNO R3、1 个 K230D 参考），其余 23 个无关工程未导出。
- 只读调用 `sys_FileManager.getProjectFileByProjectUuid` + `sys_FileSystem.saveFileToFileSystem`，`invoke` 返回 `ok:true / savedCount:6 / failedCount:0`；无云端写操作、无活动工程改动。
- 交付：`design/cloud-backups/20261219-201640/` 下 6 个 `.epro2`（共 11,187,046 B）+ `manifest.json`（UUID/角色/字节数/SHA-256/ZIP 校验/文档类型计数）+ `README.md`。逐包 ZIP CRC 通过、标题匹配、含 `.epru`、实际字节数等于 EDA `originalBytes`。
- 方法回写：`docs/cli-playbook.md` P78；`scripts/README.md` 的 `list-projects.js`、`backup/export-cloud-projects.js`；追加 `docs/log.md` L-067。新增批量导出脚本，因其为只读下载，不涉及工程图元写操作，无 DRC/netMap 验收或 E 编号。
- 未做/边界：未导入或覆盖任何在线/活动工程；未执行云端删除/移动。PowerShell 直传 `--args` 失败仍避开，Python 参数数组实测可用（已记 P78）。
- **状态**：本轮完成（6 个在线工程已保存本地并校验）。

---

## 16. HALF_OFFLINE 本地迁移与重新基线（2026-12-19，L-068）

用户选定 P0：先完成本地模式迁移与基线，并提交 L-067 的备份改动。

- **L-067 提交**：核对 `design/cloud-backups/20261219-201640/manifest.json` 的 6 个包：ZIP `testzip() is None`、SHA-256 与大小全部与清单一致；`git diff --check` 通过后提交 `90fca10 chore(repo): 云端工程只读备份到本地并校验 (L-067)`。
- **模式**：`mode query` → `HALF_OFFLINE`；`doctor` → connected true / 4.1.128；用户窗口会话 `fbcbb0aa-…` 存活。
- **导入**：新增 `scripts/backup/import-cloud-backup-to-local.js`；先用 `sys_FileSystem.readFileFromFileSystem` 读取暂存到 `getEdaPath()\wb-backups\import-uno-r3-local.epro2` 的备份，再调用 `sys_FileManager.importProjectByProjectFile(..., 'Offline Client Local Path', folderPath)`。返回 `ok:true/sourceBytes:1365286/itemType:'Project'/uuid:'0fe460a7…'`，耗时 4104 ms。随后 `dmt_Project.openProject(localUuid)` → `opened:true`。
- **活动树**：`Board1/Schematic1` 4 页：P1 `1ea7c759aced6d86`、P2 `0603b73e03590200`、P3 `602cb164be67eaef`、P4 `0fd386047b36706a`（标题栏仅 P4=true）。另有空 PCB1 与 Panel；目录含 11 个 `.esch2`（若干旧/非活动文件），文件级校验须以活动树为准（P79）。
- **基线**：`snapshot.js` 四页输出 `design/local-migration/baseline-P{1..4}.json`；P1 25 wire/43 API seg/20 comp/32 label/38 net/137 conn；P2 14/86/16/23/38/137；P3 79/79/13/91/38/137；P4 0/0/1/0/38/137。
- **对比**：P1 对 `after-usbgnd-merge.json`、P2 对 `after-u3-opt2.json`，netMap 相等且 wire（ID/几何/net）、label（ID/text/parent）、comp ID 全等；P3/P4 netMap 也等于云端 after-u3-opt2。汇总 `design/local-migration/summary.json`。
- **新差异**：本地四页均报 1 条 `warn/ATTRMATCHCODE`：P1 C6 `36b1359f3c7c1c69` + P2 C7 `e4964c59dd2c8054`。attrs 显示两者 `Supplier Part=C2922480` / `Manufacturer Part=CL21A106KAYNNNE`；导入前属性快照也有同值，不是本轮写坏；旧云端按页 DRC 0。根因/本地 DRC 口径未确认 → B-14/E34（未开始·不自动执行）。
- **文档**：更新 AGENTS 路径/当前环境/UNO 状态、competition 运行环境、playbook P79、scripts/README 导入脚本说明、pending B-14、E 表 E33/E34 与本 §16、L-068、build-journal §32。
- **边界/副作用**：仅创建本地副本，未改云端工程/旧备份；未改图元属性、未自动修复 DRC warn；本地 PCB 仍空。导入暂存文件已删除，临时探针已清理。

## 17. 开源 skill 本地绘制可借鉴项（本轮只读调研）

- **可立即借鉴**：整簇/整页生成器（数据表 → 几何预检 → 一次 invoke → 源数据/网表/DRC/渲染回读）；生成期断言（5 栅格、正交、位号、边界等）；四阶段门禁（布局先于布线、Phase 后停等确认）；精确 MPN/LCSC 选型 + `lib_Symbol.getGeometry` 取真实引脚再排布；整页 PNG + 裁块目检；保存后重新导出再校验。
- **本地模式新增机会**：`.eprj3` 是 JSON/文本，可直接做 Git diff、离线几何评分（`epru_reader` / `route_score` 的外部思路）、文件级 `format validate`；但导入目录有非活动 `.esch2`，文件级检查先按 `.eprj3` 的 profile/活动工程树过滤。
- **需避坑**：外部 `check_sch_rules.py` 有 Y 轴符号、rotation 互补、多页只查最后一页等已实测坑（见 `experiments/openskill-unor3/LESSONS.md`）；不得整包复制或递归扫描非活动页。PCB 方向参考其分层、铺铜/回流、DRC 熔断等方法，具体量化阈值只在适配本地 `.eprj3` 后再纳入本项目规范。

---

## 18. E32 + E30 + E31 本地模式落地（2026-12-19，L-069）

用户授权按 E32 → E30 → E31 执行；E34 不自动处理。E30/E31 均在本地 HALF_OFFLINE 工程 `06510fed…` 上完成。

- **E32**：`scripts/lib/preflight.js` UMD 断言库（栅格、正交/重复/连通树、旧线冲突、引脚/标签重合、netflag 锚点、朝向、标签栅格、框内）；`node scripts/lib/preflight.test.cjs` → PASS。`scripts/lib/compose_code_file.py` 展开 `// @@include`；模板 `scripts/templates/cluster-generator.src.js`；E30/E31 `.src.js` 经 compose 成单文件 `.js`。
- **E30 P2 c4/c5**：pre `local-pre-e30-p2.json`（14 wire/86 seg/16 comp/23 label/38 net/137 conn/DRC 1 warn）；脚本删旧 9 线，移/旋 6 器件，建 10 组 20 段线 + 5 个 Power/Ground flag。after `local-after-e30-p2.json`（15/55/21/24/38/137/DRC 1 warn）；`netMap` 逐键 0 diff；graph wires15/lines35/mid0、几何全 0；`uno-c4c5-accept.json` **PASS**，0 issues（WARN：旧 midCross 伪值、B1 flag 名伪影）。截图 `design/shots/uno-e30-{p2-full,c4,c5}.png`。B3 CLASH 已消。
- **E31 P1 C1/C6**：pre `local-pre-e31-p1.json`（25/43/20/32/38/137/DRC 1 warn）；C1→(690,365) rot270，C6→(1000,415) rot270，旧 4 线 + 2 旧 GND flag → 4 组 7 段新线 + 2 GND flag，保留 Power +5V flag@(955,415)。after `local-after-e31-p1.json`（25/47/20/32/38/137/DRC 1 warn）；`netMap` 逐键 0 diff；graph wires25/lines36/mid0、几何全 0；`uno-c1c6-accept.json` **PASS**，0 issues（WARN：旧 GND 粗框、旧 midCross、B1）。截图 `design/shots/uno-e31-p1-{full,closeup}.png`。
- **过程更正**：E31 初版 C1 在 x735，渲染发现旋转后 Designator/Name 自动移到 (750,365)/(750,355)，与 UD_P/UD_N 导线区域相碰；C1 改 x690 后文字到 x705，目检通过。`CH_V3` 自动标签初位 775 破坏 U2 左列（x785，UD_N365/UD_P375/CH_V3 385/D1 395/D0 405），将 Name 平挪到 (785,385) 后 blind B4=0。E30 新 Ground 用 `createNetFlag(...,false)` 默认隐藏 Name；显式 `valueVisible:true` 后与既有地符一致，并重采最终快照。
- **路径/UUID 更正**：P0 后用户把工程从 `...\UNO-R3-local\...` 移到 `...\LCEDA_WorkSpace\...`，本地 UUID 重算为 `06510fed…`；P0 基线内容仍有效，后续快照用新 PID。见 `design/local-migration/README.md` 与 `summary.json`。
- **新增待查（E35）**：`lceda-pro format validate`：P2 源 `ok:true`（仅 warning CANVAS/info）；P1 源 `ok:false`，110 条 `SCHEMA_REQUIRED`（11 个 ATTR 各缺 11 个字段）+ 1 warning + 1 info。对 E31 前备份同样为 110 条，数量未变，EDA 可打开/保存/渲染。根因未查 → `pending-flows.md` B-15，不自动修。
- **状态**：E30/E31/E32 已完成并验收；E34（本地 DRC 1 warn ATTRMATCHCODE C6/C7）仍按基线保留、用户决定。E24/E29/E27/E28/E26/E23/E20/E21 等仍待用户。自动对比摘要 `design/local-migration/e30-e31-result.json`。

---

## 19. L-070 用户视觉反馈修正：C6 上端水平对齐/顺序 + RESET 独立标签支线

用户反馈：① 竖直电容上端一般与所连网络引脚对应的水平走线同高，减少直角；② 水平支路顺序应为元件引脚→电容→电源符号，C6 上端不应在 +5V 图标右边；③ RESET 标签应从三岔节点左侧引专用支线单独标注，便于直观看别处 RESET 连到这里。已改脚本/规范/工程并重验收。

- **E31 反馈修订**：P1 C6 中心 `(1000,415)`→`(1000,395)` rot270；pin1 `(1000,415)` 与 U2.16 `(905,415)` 同一 y 直线，新的 `C6_5V`=`[905,415→1000,415]`+`[1000,415→1040,415]`，Power `+5V@(1040,415)` 在电容右；Ground@`(1000,355)`；删除旧 `52b84e…`/`cb9f76…` 线和 `86555f…`/`c27ad1…` flag（旧 de`新增 e144784e…/1c770a58…、de932aec…/bf14fe3c…）。`uno-c1c6-feedback-apply.json` ok/save true。最终 P1 `25 wire/43 API seg/20 comp/32 label`，graph 25 wire/34 lines、全0/mid0；`uno-feedback-p1-accept.json` **PASS 0 issues**（WARN：GND粗框、旧midCross、B1 flag伪影）。E31 前版 25/47 等旧快照保留为历史。
- **E30 反馈修订**：P2 RESET 从三岔点 `(380,550)` 左引 stub 到 `(350,550)`，Name anchor `(350,550)`；SW1.1 改从 C5.2 `(420,550)→420,480→420,460`，SW1.2 从 `(420,480)→460,480→460,460`；新 8 段树，保持三岔、无 deg4。最终 P2 `15 wire/55 API seg/21 comp/24 label`，graph 15/35/全0/mid0；`uno-feedback-p2-accept.json` **PASS 0 issues**（WARN：旧midCross、B1）。E30 前版快照保留历史。
- **过程事故/更正**：首轮 9 段四岔 `Wire.create` 失败（`create failed!`），因旧 RESET 已先删，临时 live `wire14/conn133/DRC2`；立即从 `/TEMP/uno-r3-local-pre-feedback` 备份恢复并重开（c98…）。在临时副本验证四岔失败、改 8 段成功后才应用 live；最终恢复/验收 PASS。详见 L-070/P81。
- **规范/脚本回写**：AGENTS §四 18 增加竖直电容上端水平对齐与同轴顺序；新增 **21 多分支网络标签专用支线规范**（适用条件/例外/与14关系/deg4 限制）。`uno-c4c5-apply-p2.src.js`、`uno-c1c6-opt-apply-p1.src.js` 及其 compose `.js` 已更新为最终拓扑；`scripts/README`、`P81`、`design/local-migration/e30-e31-result.json` 更新。format validate 最终仍 P2 ok true、P1 110条旧SCHEMA_REQUIRED未增（E35）。
- **状态**：E30/E31 仍已完成（反馈修订后重新验收 PASS）；E34/E35 仍未开始·不自动执行；旧 `uno-c4c5-accept.json`/`uno-c1c6-accept.json` 为 L-069 历史，最终看 `uno-feedback-p*-accept.json`。

---

## 20. L-075 E36 收口 + 通用簇级原理图流水线（离线开发）

用户指令：继续完成剩余工作；把 UNO R3 专用经验抽成通用输入格式、以元件簇为单位生成，参考 `cluster-to-pages-design.md`；补齐“需求→选型”“选型→布线”两阶段；用子代理并行。复用模块库等前面的工作完成后再做。

- **E36（P3 标签列）**：只移动 4 个标签（D13/+5V x=910，AREF/GND x=920；其余 10 个保留 x=930），y 不变，仍在各自水平导线上；`save-doc.js` save true；`after-e36-P3` 79 wire/79 seg/13 comp/91 label/38 net/137 conn、DRC 0；blind B1~B5 全 0，`round-accept --max-drc 0` PASS，`netMap`/wires 与 `after-e34-P3` 全等；`renderRegion` 全页+局部目检通过。未移动器件/导线。
- **通用输入格式（T1）**：`schemas/` 新增 `requirements/selection/connections/cluster-spec/wiring-plan/page-plan/pipeline-run` 7 个 schema；`scripts/design/schema_validate.py` 纯 stdlib 校验 + 跨文件检查；`docs/generic-schematic-format.md` v1.2。关键口径：pins 是未旋转符号偏移，world=anchor+R_ccw(rotation)·pin；wires 一组一棵连通树、5 栅格、正交、无重复；电源/地用 flags；`--recursive` 支持目录递归。
- **需求→选型（T2）**：`scripts/design/catalog/parts.json` 20 个 UNO 真实料位（LCSC/name/UUID/bbox/pins 来自 `design/uno-probeD.json`；package/footprint 无证据为 null）；`requirements_to_selection.py` 15 种 function kind、确定性位号/BOM/nets/unresolved；17 测试通过。示例 `examples/requirements/uno-like.json` 24 functions → 30 components/30 BOM/38 nets/137 members/0 unresolved；C3/C4=22pF、C8/C9=100nF 与真实 UNO 一致。
- **选型→布线（T3）**：`selection_to_wiring.py` 每簇 shelf 布局 + 5 栅格正交布线、电源/地 netflag、信号标签、Tier-2 允许无节点异网交叉并记 warnings；20 测试通过。`examples/wiring/simple` 3 件 4 网全通；`ldo-led` 5 件 4 网全通；UNO-like 按 8 簇分配后 84 个簇内网全部布通、0 unresolved、54 crossings（记录为 warning）。电容旋转 90/270，电阻/二极管/LED 0/180；box margin≥20。
- **簇→页（T4）**：`cluster_to_pages.py` 按每页 2~3 簇/跨页网络最小/去耦跟随/标题栏策略生成 page-plan；`uno_to_generic.py` 把 UNO R3 现有资产抽成 8 个通用 cluster-spec（30 件、38 网/137 成员、119 树/148 段、21 flags、99 labels），`examples/uno-r3/generic/page-plan.json` 3 页；19 测试通过。
- **簇级生成器（T5）**：`cluster_generator.py` + `scripts/templates/cluster-apply.src.js` 把单个 cluster spec 生成可 review 的 `.src.js/.js`；包含 preflight 断言、一次 `Wire.create(segments, net)`、netflag、标签、save/回读/DRC、KEEP/CREATE 幂等；29 测试（含 Node mock EDA）通过。**未在真实 EDA 会话执行生成的 apply JS**，真实落盘前需副本验收。
- **编排与示例**：`scripts/design/run_pipeline.py` 串起 requirements→selection→wiring-plan→page-plan→clusters→每簇 JS；`examples/pipeline/ldo-led` 5 件/1 簇/4 网全通、生成 c1 JS；`examples/pipeline/uno-like-clustered` 30 件/8 簇/84 簇内网/3 页，8 个簇 JS 全部生成 ok。`schema_validate.py --recursive examples`：30 文件 30 PASS、0 error、1 expected warning（unroutable TRAP_NET）。
- **状态**：E36 已完成；E38 通用离线流水线完成；E37（USB 拓展坞副本试点）仍未开始；复用模块库未做（按用户要求等前面完成）。新限制登记 `pending-flows.md` B-18。

---

## 21. ESP32-C3 最小系统板原理图落地（2026-12-20，L-076 / E39）

**用户指令**：阅读当前项目全部文档，按现有经沉淀/验证的脚本设计 ESP32-C3 最小系统板原理图。

- **独立工程**：在仓库 `projects/ESP32-C3 最小系统板 · 原理图/` 新建；本地 UUID `d800722d3977ab2deb11690b483f2444353e8c166978a06f88f73b52b32c55aa`；未改 UNO R3 原件。
- **设计**：26 个真实 LCSC 器件、25 网络/101 连接、3 张电路页（USB-C供电与LDO / 主控与下载复位 / 扩展排针与指示）+ P4 项目明细表；9 个功能簇；USB-C 5V→AMS1117-3.3；ESP32-C3-WROOM-02-N4 原生 USB（IO18/IO19，22Ω）；RESET=EN、BOOT=IO9；IO2/IO8/IO9 10kΩ 上拉；EN RC 按官方手册 §9 取 10kΩ+1µF（C7=C15849）；J2 1×10/J3 1×8 扩展；SBU1/2 显式 NC。
- **实现**：`scripts/build/gen_esp32c3_minimal.py` 从真实库几何生成 9 个 `lceda-cluster-spec-v1`；`cluster_generator.py` + compose 产出真实 apply JS；逐簇真写。过程中实测并修复：EDA 丢弃同器件两脚直连段、netflag 不可 `Component.modify`、隐藏 `Global Net Name` 旧坐标使 wire-audit 报压线、隐藏 wire Name 与 Ground Name 坐标重合、删除唯一 Ground 后 wire 变空 net、标题栏策略被后续写盘重置等；新增 P86 记录。
- **验收**：四页最终 `snapshot.js` 均 `netMap` 与 `expected-netmap.json` 逐键一致（25/101）、DRC 0；P1/P2/P3 `round-accept.py --max-drc 0` 均 PASS；wire-audit/graph/coincide 全 0；关闭重开 `reopen-probe-final3.json` 证实 P1–P3 `showTitleBlock=false`、P4 `true` 且持久化；真实 GUI 截图 P1–P4 与 `renderRegion` PNG 在 `design/esp32c3-minimal/shots/`。
- **交付/边界**：见 `design/esp32c3-minimal/README.md`、`bom.csv`、`final-verification.json`、`docs/build-journal-esp32c3-minimal.md`、L-076、P86。**仅完成原理图**；PCB/天线净空、热降额（AMS1117 约 0.85W@0.5A 待核）、USB ESD/浪涌、BOM/制造导出、样机实测登记 **B-19/E40（未开始·不自动执行）**。

---

## 22. L-077 用户反馈审查：四类原理图可读性/器件语义缺陷（只登记）

用户指出 ESP32-C3 原理图四类问题，本轮只读复核全部成立，且当前工程与 L-076 终态一致（非用户改坏）：

1. **netflag 压线**：30 个 flag 中 12 个本体与锚点竖直来线同侧（GND 6、+3V3 4、+5V 2）；根因是 `preflight.assertSymbols` 只查锚点/rot 枚举，不查来线与本体半平面。
2. **按键内部短接被外部并线**：SW1/SW2 的 1–2、3–4 各自内部短接；当前四脚全入网，4 个冗余连接（101 vs 应 97），显式 NC 仅 2 个。根因是 cluster-spec/generator 无 NC 支持、共享 preflight 无内部短接语义、P86-1 的 off-pin 桥接建议遗漏更根本的“代表脚+NC”。
3. **可直连的 flag 被加折线**：10 个单引脚→单 flag 组出现无意义折线（J1 四脚、U1.9/EP、R7/R10 的 +3V3、J2 的 +5V/+3V3）；另有 4 组因冗余并线而成为双引脚。根因是规范/断言无“直连优先、折线例外”和来线方向规则。
4. **7/7 电容上下颠倒**：全部 rot90，pin1（+5V/+3V3/EN）在屏幕 y 低于 pin2（GND）；库电容 pin1=(-20,0)，应 rot270 才 pin1 朝上。根因是 ESP32 生成器硬编码 rot90、通用 `selection_to_wiring` 默认 90 且注释错误、`preflight.assertOrientations` 只查 90/270 不查网络极性。

**规范/脚本缺口**：现有 DRC/netMap/gate 全部通过仍漏四类问题，需新增“本体背向来线/电容极性/内部短接 NC/直连优先”机判；expected-netmap 自证循环应改用 canonical 连接数（97）；P86-1 待更正；共享 preflight 应纳入同器件直连段检查。建议整改包 A（当前工程按簇重画）+ B（AGENTS/generic/P86 规范）+ C（schema/preflight/generator/selection_to_wiring/审计/测试）见 `design/esp32c3-minimal/review/REVIEW.md`。本轮未改工程、生成脚本或 AGENTS；登记 **E41 / B-20（未开始·不自动执行）**，等用户选定再执行。

---

## 23. L-078 E41 整改执行结果（A/B/C 三包完成，用户已批准多子代理并行）

用户回复“可以，然后多个子代理一起来提高效率”。Lead 负责 A；`docs-rules-agent`（B）、`preflight-gen-agent`（C1）、`wiring-agent`（C2）并行完成后由 lead 集成、真实落盘与独立验收。

- **A 当前工程**：备份到 `design/backups/esp32c3-pre-e41/`；关闭旧会话后**同路径重建**，新工程 UUID 不变 `d800722d…`，四页新 UUID `01e8a8f033fb9259 / 88902fbb7c8eba23 / 394c8e9db00ce82c / 4476396133677876`。`scripts/build/gen_esp32c3_minimal.py` + 9 个 apply 重生成；最终 **26 件/25 网/97 canonical 连接/6 NC/30 flag**。全部簇真实落盘，NC 自动 `setNoConnect` 并回读 true（J1.A8/B8、SW1.2/SW1.4、SW2.2/SW2.4）；C1/C2/C5 `Name`→`={Value}` 后 DRC0；最终包括 `f_sw2_gnd@(80,660)` 向左直连（修 draft `diffNetRectHit=1`）。最终快照 P1 24/66/26/32、P2 34/74/23/45、P3 21/21/10/25、P4 0/0/1/0（wire/seg/comp/label），四页 97 连接、DRC0、netMap 与 expected 逐键全等。
- **B 规范**：AGENTS 14/15/17/18/19/21 增补可机判条款；generic v1.3、cluster-to-pages v1.1；P86-1 更正为内部短接代表脚+NC 优先，P86-7 记录 L-077 审查；P87 记录 L-078 真实验收结果与边界。
- **C 工具**：`preflight.js` 新增 flag 本体-来线、同器件直连段、电容 world-pin 极性、NC、内部短接、flag 直连/折线理由等接口并写测试；schema 增 `ncPins`/`internalConnectedPins`/`wire.note`；`cluster_generator.py`+模板支持自动 NC 落盘与 KEEP/回读，重生成 generator 示例；`selection_to_wiring.py` 电容默认 90→270（按 pin x 几何），flag 来线朝向/单脚直连，避免再生成同缺陷；`scripts/design/README.md` 同步。
- **独立验收**：`round-accept --max-drc 0 --allow-net-diff 4` 三页 PASS；实际 diffKeys=3 仅为 SW1.2/SW1.4/SW2.2/SW2.4 冗余内部脚移除。wire-audit/graph/coincide 全 0（最终 P2 `diffNetRectHit=0`）。新增 `scripts/audit/esp32c3-e41-probe.js` + `esp32c3_e41_audit.py`：**flagOverlap 12→0、单脚 flag 折线 0（21 个全部直连）、电容极性违例 7→0、内部短接冗余 4→0**；实际 NC 6 且均不在 netMap。关闭重开：四页 doc/netMap/wires 逐字节相等，showTitleBlock 仅 P4 true；`e41-audit-reopen.json` ok true。真实 GUI 四页重新采集，最终 renderRegion 四页重拍。
- **测试/状态**：`node scripts/lib/preflight.test.cjs` PASS；全量 unittest **296 OK**（PowerShell stderr 显示噪声非 Python 失败）；`final-verification.json`、`design/esp32c3-minimal/README.md`、构建日志 §6、L-078、P87 更新；E41 完成、B-20 收口；仍不做 PCB/热/EMC/制造（E40/B-19 未开始）。通用流水线 committed `examples/pipeline/ldo-led` 旧 rot90 派生文件未重生成，动态 plan 测试通过，边界已记 README §5。

---

## 24. L-079 用户 7 项可读性反馈：共享 preflight/生成器/模板与规范补强（只沉淀工具与规范；真实 C3 整改登记 E42）

**用户反馈（ESP32-C3 当前工程）**：① C1/C2 字体大小为何不是默认；② 有电容接地端的 GND 网络标识为何偏在 C1/C3 旁边并引线/折线，应放水平中间，C2/C4 同并多折线；③ U1.1 的 3V3 去耦电容应放 U1 左侧而非下方；④ LED_USER 标签与 LED2 符号部分重合；⑤ SW1/SW2 走线在右侧且 1–2/3–4 内部短接，应 1 号脚（左侧）标 NC、走线从 2 号脚（右侧）引入；⑥ SW1/SW2 网络标签相似，走线应复用同一范式；⑦ EN 标签应像 IO9 一样放走线右侧。

- **只读复核/根因**：① C1/C2/C5 同为 LCSC C2922480（CAP_10U）库符号，其 Designator/Name 带显式 `fontSize:6.75`，`sch_SourcePrimitiveComponent.add` 原样继承；C3/C4/C6/C7/U1 为 null。② c12 g_in_gnd Ground@(190,550) 而 C1/C3 GND 脚 (220/260,550)，中点 (240,550)；g_out_gnd 四段折线到尾 flag@(740,530)，C2/C4 GND 脚 (600/640,560) 中点 (620,560)；c21 C5/C6 GND 脚 (300/340,100) 中点 (320,100) 而 flag@(260,100)。③ U1@(320,250) rot0，pin1 3V3 world=(280,285) 在左，C5@(300,120)/C6@(340,120) 在芯片下方。④ P3 R6→LED2.1 中线标签 LED_USER@(290,560) 文字框约至 x=326.8，压 LED2.1@(320,560) 与 pin hull。⑤ SW 库 pin1/3 在左、pin2/4 在右，旧网表硬编码 1/3 入网、2/4 NC；按余网质心距离右侧脚更近。⑥⑦ 旧 c22 g_en 标签在左、IO9 在右，两者出线/GND 走向亦不同。
- **共享工具（本轮已改）**：`scripts/lib/preflight.js` 新增 ⑯`assertLabelClearance`、⑰`assertCapGroundRow`、⑱`assertDecouplingCapSide`、⑲`assertInternalShortRepresentative`（按同网其余成员质心曼哈顿距离）、⑳`assertDefaultFont`、㉑`assertSwitchNetStyle`；`cluster_generator.py` 的 Python 静态镜像 ⑯~⑲/㉑ 已接入 `normalize_and_validate`（⑳ 字号归一仅在真实 EDA apply 侧；`selection_to_wiring.py` 标签净空筛选+同排电容前置并重生成 ldo-led/simple/unroutable 示例）；`cluster-apply.src.js` 静态接入并在 CREATE 新增 6a 字号归一（modify fontSize:null→回读/KEEP/postSave 校验，结果写 `fontOps/fontReadback/readback.fonts`）；`cluster-generator.src.js` 模板注释同步；`examples/generator/simple-cluster.{src,}.js` 重生成。旧 C3 规格只读机判 15 条：c12 3、c21 3、c22 7、c33 2，其余 5 簇 0；证据 `design/esp32c3-minimal/review/l079-readability-findings.json`。Node preflight PASS、Python 全量 **297 OK**（含新增 C3 9 簇镜像回归）。
- **规范/文档（本轮已改）**：AGENTS 约束 19 补 ⑯~㉑、新增约束 22（标签净空/同排电容 GND 居中/去耦同侧/同族布线一致/代表脚就近）；`docs/generic-schematic-format.md` v1.4 §9；`docs/cli-playbook.md` P88；`docs/log.md` L-079；`docs/pending-flows.md` B-21。**未改**真实 C3 `.eprj3`、`scripts/build/gen_esp32c3_minimal.py`、`design/esp32c3-minimal/clusters/*.json`、`expected-netmap.json`、`final-verification.json`、`scripts/audit/esp32c3_e41_audit.py`（`EXPECTED_NC` 仍为旧 NC 集合）。
- **登记 E42**：ESP32-C3 七项可读性整改（离线生成器/clusters/expected-netmap 与审计基线同步 → 备份并副本落地 → 四页重开/DRC/gate/机判/渲染目检）；Python 静态镜像与 `selection_to_wiring` 可读性修正已在 L-079 完成，剩余是真实工程/离线 C3 规格整改。**状态：未开始 · 不自动执行**（后记：用户 2026-12-20 批准后已于 L-081 完成，见 §25）；等用户明确批准后再改工程与离线规格。另注意用户原文“C12”在 C3 无此位号，按上下文对应 c12 簇（C1/C3）；是否对 C2/C4 同样改中点已由机判覆盖。


## 25. E42 执行：ESP32-C3 七项可读性整改（L-081，已完成）

**用户批准**（2026-12-20）：“把工程整改了，备份完后直接在原工程里面改”。状态：**已完成**（仅原理图域；PCB/热/EMC/制造仍属 E40）。

- **备份**：`design/backups/esp32c3-pre-e42/`（整目录，9 文件 / 1,277,452 B，与源一致）。
- **离线**：`scripts/build/gen_esp32c3_minimal.py` 更新 c12 GND 居中 / c21 C5、C6@(120,265),(160,265) 左侧同高 / c22 SW 代表脚 2/4 + 同构 EN/IO9 树 + GND 右接 (200,560)/(200,660) / c33 标签 (270,560)；重生成 `clusters/`、`expected-netmap.json`、`apply/`（9/9 静态 preflight 0 error，JS preflight 0 error/1 既有 warning）；`scripts/build/esp32c3-annotate-pages.js` 文本同步。
- **真实工程（就地，A 机路径；GUI 会话）**：`scripts/build/esp32c3-e42-fix-p1.js`、`-p2.js`、`-p3.js`、`-fonts.js`、`-texts.js`，以及渲染目检后的精修链 `-p1-names.js`、`-p2b.js`、`-p2c.js`、`-p2d.js`、`-p2e.js`（终态为 p2e：隐藏 SW 型号文字 + GND@200 右接）。未采用：x=240 水平 GND（撞 +3V3 文字）、向下 GND（穿型号文字）。
- **验收**（`design/esp32c3-minimal/evidence/e42-final/`）：四页 DRC 0、25 网 97 连接、netMap == expected-netmap；`accept-P1..P3.json` PASS（diffKeys=3，--allow-net-diff 4）；wire-audit / graph / coincide 全 0；`e42-audit.json` ok（actualNc=J1.A8,J1.B8,SW1.1,SW1.3,SW2.1,SW2.3）；`l079-after-audit.json` 0 条；渲染 `shots/e42-P{1..4}.png` 目检；全量测试 297 OK 为 L-079 轮结果（本轮仅数据/文档改动）。
- **未做**：关闭重开独立复核（GUI 用户会话保持）；PCB/热/EMC/制造。

---

## 26. L-082 / E43 PCB 设计规范调研与规划（2026-12-20，已完成·仅文档/只读；无 EDA 写入）

**用户指令**：查看当前工程情况，接下来展开 PCB 设计规划与经验总结；联网到社区/博客找 PCB 布线规范，并参考用户指定的立创 PCB 规范、嵌入式硬件项目 Agent 启动指令与开源 `lceda-layout-skill`。

- **身份/边界**：身份 1（资料研究/方法沉淀）为主 + 只读工程审视；**不进入** PCB 写入、打样、上电/刷写；本轮不自动执行 E40/B-19。
- **现场只读**：A 机当前活动工程为 ESP32-C3 最小系统板 `dad59a99…`（4 原理图页）；`PCB1` `4945e25e…` 所有器件/焊盘/线/过孔/铺铜等图元均为 0，PCB netlist `components={}`，DRC `state=notChecked`。EDA 默认 2 层约 1.6 mm/1 oz FR4、规则名 `JLCPCB Capability(Two Layers Board)`；只是默认读回，不是已批准工艺。证据：`design/pcb-research/current-project-probe.json`、`current-rule-config.json`。
- **原理图既有基线**：E42 终态 26 器件/25 网/97 canonical 连接/6 NC/四页 DRC 0（未在本轮重测）。`bom.csv`、`expected-netmap.json`、`evidence/e42-final/` 保留。
- **调研产物**：
  - `docs/pcb-design-plan.md` v0.1：当前状态、D1–D7 待拍板、相对布局/关键网络表、P0–P5 阶段门禁、验收清单、经验总结、来源、下一步；
  - `design/pcb-research/web-general.md`：通用 PCB 规范与社区/博客踩坑，13 个已打开来源（5 社区/独立博客）；
  - `design/pcb-research/web-interface-primary.md`：ESP32-C3/USB/电源/LDO 专项一手资料核验（lead）；
  - `design/pcb-research/local-refs.md`：三份本地参考审校（G/S/D/A/N/O 编号、冲突/降级项）。
- **一手资料补核**：Espressif PCB Layout Design + Schematic Checklist；ESP32-C3-WROOM-02 & WROOM-02U Datasheet v1.7（p2/p3/p9–11/p18/p21–22/p31/p33/p37–38，模组 18×20×3.2mm；EPAD 焊接到地非必须但可优化散热/须控锡膏；USB 预留 22/33Ω 串阻+对地电容靠芯片；电源入口建议 ESD+≥10µF）；AMS1117-3.3 SOT-223 datasheet（pin2/散热片=VOUT、θJA 150℃/W、PD(max) 600mW、Tj(max) 125℃）；Richtek AN044；JLCPCB 当前能力页（受控阻抗列 4/6/8…层，未列标准 2 层 FR4）；TI SLVAF82B（ESD 二极管在连接器与控制器之间、尽量靠连接器；D+/D− 低电容；VBUS 保护工作电压≥5V）；ST AN4879（FS 也需 90Ω±15%；STM32 内部 28–44Ω 无需外串仅适用 STM32）；TI SDAA284（Sink CC1/CC2 各自 Rd）。关键：天线优先伸出底板；否则官方图两侧/前方 ≥15mm 净空+切板、壳内各向≥15mm；模组内部集成 40MHz 晶振/PCB 天线，不画底板 RF 馈线；USB FS 仍按官方 90Ω±10%/连续参考地/少换层，2 层需如实写未受控；LDO 0.5A 连续 5→3.3V≈0.85W 按 θJA 估算超 Tj(max)/PD(max)，须按实际平均负载、铜面积、环温与样机实测决定，不能仅靠铺铜口头保证。
- **经验总结**：先摆放后布线、先约束后画线；DRC 0≠签核；资料分等级/数字带条件；天线是第一硬约束；热先算最坏工况（散热铜属 VOUT 非 GND）；地回流看参考面连续性；USB FS 有规则但不套 HS/SS；保护器件不偷偷加；社区经验只作线索；阶段门+证据台账；误用模板评分/硬阈值会制造假精确。
- **状态**：E43 已完成（仅研究/规划/只读核验）；E40/B-19 的 PCB 布局布线/热/EMC/ESD/制造/样机实测仍未开始。**未做**：任何 PCB 写盘、导入、DRC、Gerber/钻孔/坐标导出、打样/SMT、上电、RF/USB/热实测；用户 D1–D7 未拍板前不进入 P0 之后的执行。

---

## 27. L-083 / E44 PCB 前置流程补全与约束移交设计（2026-12-20，流程设计完成；无 EDA 写入）

**用户反馈**：上一轮 L-082 把“板框/安装孔、2/4层、天线伸出/挖空/改外置模组、3V3 负载/环温/LDO 热、ESD/PTC”等放到 PCB 阶段问用户，暴露出前置流程缺失。用户明确：目标为 **Blue Pill 式最小系统板**；**直接做 4 层主版，同时派生 2 层**；天线方案是原理图选型/记录阶段的事（当前已选 N4 板载 PCB 天线，不在 PCB 阶段换）；3V3 负载/5V 范围/最高环温/LDO 热应在原理图前明确；当前原理图没有的保护器件**不新增、不在 PCB 阶段考虑**；先记录问题，再做 PCB 设计流程设计。

- **问题登记**：`docs/pending-flows.md` B-22（现象/用户决策/出处/→E44）。
- **新增/更新文档**：
  - `docs/pcb-design-process.md` v1.0：R0 启动/边界 → R1 需求/验收 → R2 架构/选型/预算 → R3 原理图+约束移交 → R4 PCB（G4a 布局冻结/G4b 布线）→ R5 验证/发布 → R6 样板反馈；G0–G7、角色/签认/文件约定、双叠层派生规则、Brief 模板、使用/丝印规范、当前板应用。
  - `docs/pcb-design-brief-template.md`：R3 必交的机械/叠层/天线/电源热/信号/DFM/使用丝印/验证矩阵模板。
  - `design/esp32c3-minimal/pcb-design-brief.md` v0.1：当前板补录（D-01..D-05；Blue Pill-like、4L 主+2L 派生、N4 天线锁定、本版不加保护；legacy gaps；丝印/验证计划）。
  - `docs/pcb-design-plan.md` v0.2：§3 旧 D1–D7 改为流程缺口分诊；§5 改为 R4 G4a/G4b/R5 门禁；§9 不再让用户回答前置问题。
  - `design/pcb-research/bluepill-reference.md`：Blue Pill 开源/共享参考（板框/孔/接口/丝印）。
  - `design/pcb-research/usage-silkscreen-notes.md`：三份本地参考+开源 skill 的使用/丝印/DFT 条款与缺口。
- **Blue Pill 参考要点（已核）**：STM32-base 页面标 **23×53 mm、Mounting: Breadboard**，两条 1×20 2.54 mm 排针、4 针 SWD、复位按键、BOOT0/BOOT1、PWR/PC13 LED、Micro-USB；DirtyPCBs 共享版标 **53.3×23.0 mm**（CC BY SA）；参考照片可见逐脚丝印/RESET/PC13/PWR/3.3/5V/G，未见独立螺丝孔（面包板安装为主）；STM32-base 警告 +5V 与 USB 直连、无保护、勿同时供电。本板借鉴使用形态，不承诺照抄 23×53 mm（模组 18×20×3.2 mm + 天线官方 keepout/伸出约束需先做 R2 机械可行性）。
- **丝印/使用规范结论**：本地参考资料主要覆盖 DFM/装配/DFT（不压焊盘/过孔/本体、极性/一脚、字高线宽、测试点/调试口脚序、板名版本）；缺少“用户使用引导”完整规范。本板补最小集：板名/版本、J2/J3 逐脚功能、RESET/BOOT、PWR/USER LED、电源/地、USB 方向、下载提示、**勿同时接 USB 与外接 5V** 警告；长表放背面/文档；天线 keepout 不放丝印。
- **当前状态**：E44 流程设计完成（文档/只读）；E40/B-19 的 PCB 布局/热/EMC/ESD/制造/样机仍未开始。**未做**：任何 PCB 写盘/导入/DRC、机械定稿、布局/布线、打样/SMT、上电；下一步先 R2 机械可行性/冻结 Brief，再 G4a 只摆放不布线。


---

## 28. L-084 / G4a：Blue Pill-like 机械冻结候选 + 四层图元/板框/孔/26 器件仅摆放（2026-12-20；无布线）

**用户指令**：“可以,你继续把”（承接 L-083 后的 R2 机械可行性 → G4a）。

- **写前备份**：`design/backups/esp32c3-pre-pcb-g4a/`（9 文件，内层工程目录）+ manifest（9/9 大小/哈希一致；intro 被 EDA 读锁仅长度匹配）。操作前 PCB1 312 B/空板。
- **导入**：`pcb_Document.importChanges(undefined,true)` → true, `save()` true；26 器件/25 网络；导入几何 `design/pcb-g4a/02-imported-geometry.json`。
- **G4a 落盘**：脚本 `scripts/build/esp32c3-pcb-g4a-apply.js`（最终 `ok:true,saved:true,componentCount:26,outlineCount:1,mechanicalCount:2,freePadCount:4,mismatches:0`；首次把组件焊盘当自由焊盘的错误已修正，未留多余自由焊盘）。4 层信号图元 Top/Bottom/Inner1/Inner2 启用；Board Outline 25.4×53.0 mm；Mechanical 层 18×20 模组体 + 18×6 天线区（y=53..59 mm，**过伸板顶 6 mm**）；4× M2.0 NPTH Ø2.2 mm 增配于 (2.2,4.0)/(23.2,4.0)/(2.2,36.0)/(23.2,36.0) mm；26 器件全顶面摆放（J1 底短边、J2/J3 两长边 2.54 mm 排针、SW1/SW2 近 USB 端、C5/C6 在 U1.1 左侧、R3/R4 在 U1.13/14 右侧、U2 中央等；详见 `design/pcb-g4a/03-g4a-placement-plan.json`）。
- **回读/验收（仅 G4a）**：PCB1 源文件 312 B→513,741 B（21:55:03）；`05-placed-geometry.json` 与计划 0 mismatch；`12-pcb-netmap.json` 25 网/97 连接/26 器件，与 E42 expected **逐键 diff=0**；自定义 AABB 审计：不同器件焊盘最小间距 **0.177 mm**、焊盘到板边最小 **0.385 mm**、孔到焊盘最小 **0.93 mm**（H3→J2.10），无越界/重叠；原生严格 DRC **仅 105 个 Connection Error（未连接）**、无其他 errorType（`11-drc-after-placement.json`）——这是未布线预期，**不是 DRC 0/G4a 通过**；真实截图 `design/pcb-g4a/13-g4a-gui.png`、`14-g4a-eda-crop.png`。
- **OPEN**：`getStackup()` 刚改层后为 stale 2 层；保存→关闭→重开后已是 4 层默认（total **66.680465mil≈1.694mm**，core 59.449mil FR4 + D2/D3 0.4653mil PP 各一，铜约 1.378mil×4）；`getAllPhysicalStackingConfigurations()` 仍 []、alpha 配置接口 stub（`07`–`10`、`15`）→ **B-23/E45：G4b 前在 GUI/板厂配置并回读四层物理叠层/阻抗（默认 1.694mm 不是本项目 1.6mm 候选）**；丝印位号/值仍导入默认（有重叠）→ G4b；未布线/未铺铜/未 3D/DFM/Gerber/打样；2 层派生未开始。
- **产物**：`design/pcb-g4a/README.md` 与 01–14 证据；`design/esp32c3-minimal/pcb-design-brief.md` v0.2；`docs/pcb-design-process.md` §7；`docs/pcb-design-plan.md` v0.3；`docs/pending-flows.md` B-23；`docs/log.md` L-084。**下一步**：待用户审阅 G4a → E45 物理叠层 → G4b 布线/铺铜/丝印；不自动布线/打样。

---

## 29. L-085 / E46：PCB 摆放规范 v0.1 与 preflight 缺口登记（2026-12-20；L-088 已完成，见 §30）

**用户指令**：记录之后需要优化的程序步骤与需补充的规范；先谈摆放规范：① 排针靠板边，板边与排针之间留丝印间距；② 同性质/同作用方向元件就近成簇，电源集中；③ 易用性元件（按键/OLED/指示灯）放易达易见处；④ 有距离要求的元件必须邻近（如滤波电容↔目标元件）；⑤ 器件丝印不得与其它元件焊盘重合。并问“这些规范能否在程序中体现”。

- **规范落盘**：新增 `docs/pcb-placement-rules.md` v0.1：术语口径（焊盘外缘间距/中心距/曼哈顿长度/功能簇/可及带/丝印包围盒）、5 条规则（P-01..P-05）的判据+阈值+数据来源+ERROR/WARN 分级、当前 G4a 实测基线、程序实现架构（placement-spec → pcb-preflight 纯函数 → apply 先断言后写盘）、规则表外置 YAML 示例、7 步实施顺序、6 项待确认。
- **实测基线（只读，不改布局）**：`design/pcb-g4a/16-proximity-audit.json` + `05-placed-geometry.json`。P-04 违规 7 处（C2→VOUT 6.51mm、C4→VOUT 7.33mm、C7→EN 28.65mm、R7→EN 28.52mm、R9→IO2 25.82mm、R10→IO9 18.62mm、R8→IO8 18.40mm）；P-05 未通过（丝印位号/值大量压焊盘，未清理）；P-01 WARN（J2/J3 外缘 4.23/4.33mm > 建议 3.5mm）；P-02 WARN（复位簇半径 9.19mm、复位↔LED 质心 2.21mm 交错、电源↔排针 4.73mm）；P-03 WARN（LED 10.2mm 偏内、SW2 8.80mm）。
- **结论**：G4a 只算“几何/网表基线已建立”，**不算布局合格**；PCB 侧目前**没有**与原理图 `scripts/lib/preflight.js` 对等的生成前断言（现只有 apply 计数自检 + 一次性 python 审计 + 原生 DRC；未布线时 DRC 只报 105 个未连接，对邻近度/丝印/簇紧密度无感）。
- **登记**：`docs/pending-flows.md` B-24 → **E46 · PCB preflight 断言库 + 摆放规范规则化 + placement-spec 化 + 负例回归（含按新规范重排 G4a→v2）**，状态 **未开始 · 不自动执行**。实施顺序 S1–S7 见规范 §5。
- **边界**：本轮**未改布局、未写 EDA、未动 G4a 坐标**；G4b 布线仍不启动。下一步待用户确认 §7 的 6 项参数（排针边距上限、易用性 edge_max、LED 可见性是否先 2D、距离口径、waiver 权限、丝印包围盒模型）后，再决定是否按 E46 实施。

- **v0.2 追加（L-086，用户补充 4 点后）**：`docs/pcb-placement-rules.md` 升 **v0.2**：
  - **P-01 参数化**：`silk_mode ∈ {names,none}`；`names` 下界 `字高×1.4+0.30mm`（字高1.0→1.70mm）；`none` 可贴边（丝印带=0）；**作废固定 `d_max=3.5mm`**。
  - **新增 P-01b（L2）**：面包板跨插 `|排距−15.24mm|≤0.2mm`；本板实测 **15.24mm PASS**。
  - **新增 §2.5 约束优先级 L0–L4**：L0 安全机械 > L1 电气(P-04) > L2 使用兼容(P-01b/P-03) > L3 制造可读(P-01/P-05) > L4 美观(P-02)；含裁决规则与 4 项本板裁决。**J2/J3 的 4.23/4.33mm 由 v0.1 的“必须外移”改为 L3 waiver**（保面包板排距）。
  - **三项 AI 代定**：① 距离双口径（布局期焊盘外缘 / 布线后曼哈顿，分别设阈值）；② waiver 分权（L0 禁止、**L1 只能上报用户**、L2 用户批准、L3 AI 可自决但须证据、L4 仅 WARN）；③ 丝印包围盒用 `0.6×字号×字数` 估算+渲染兜底，标 `bbox_model: estimated`。
  - 规则 YAML 升 v2（`priority_order`/`P-01b`/`waiver`/`max_edge_mm:null`）；实施顺序改 S1–S8（新增 S4 优先级裁决器）。
  - **仍待用户确认 4 项**：是否必须跨插面包板、按键可否被排针半包围、LED 可见性是否先 2D、长边两侧 `silk_mode` 是否都用 `names`。

- **v0.3 追加（L-087，用户四项确认）**：`docs/pcb-placement-rules.md` 新增 §7.2「用户已确认 C-01~C-04」+ §7.3「参数冻结表」，原“仍需确认”4 项全部关闭，规则 YAML 已回填注释。
  - **C-01** 必须跨插面包板 → `P-01b.row_pitch_mm=15.24±0.20`、`required=true`（**L2 不可破坏**），两排只能同向平移；J2/J3 实测 **15.24 PASS**。
  - **C-02** 允许按键被排针半包围 → `P-03.reach_corridor_blocked_by={component_body}`，排针不算阻挡；SW1/SW2 现状不再算违规。
  - **C-03** LED 可见性先按 2D 判 → `P-03.visibility=two_d_only`；3D/外壳开窗留 G5。
  - **C-04** 长边两侧 `silk_mode` 都用 `names` → 字高 1.0mm 下界 `1.70mm`；J2/J3 当前 4.23/4.33mm 不违规（L3 可调）；保留降字高或改单侧 `none` 的权利（改前记录）。
  - **G4a 判定更新**：P-01b PASS；P-03 半包围不再违规；**唯一 L1 阻塞为 P-04 的 7 处超限**。E46 仍 **未开始·不自动执行**；本轮未改布局/EDA。


---

## 30. L-088 / E46 实现与关闭：规则 v0.3、preflight、spec/YAML、负例、G4a-v2 实测验收（2026-12-20/21；仅 G4a 摆放，无布线）

**用户指令**：“完善一下文档,然后实现待办”。本轮修复 v0.3 文档标题/元数据并同步 G4a README/Brief/流程/计划，实现 E46 S1–S8。**E46 状态：已完成至 G4a-v2 仅摆放验收**；G4b 未启动。

- **规则/文档**：`docs/pcb-placement-rules.md` 标题改为 v0.3 并补 §4.7 实现/验收；实际 canonical `rules/pcb-placement-rules.yaml`（version 3，6 规则+L0–L4 优先级+waiver 权限+3 条 conflict policies）+ 生成 `rules/pcb-placement-rules.json`（`scripts/lib/pcb_rules_to_json.py`）。
- **S1**：`schemas/pcb-placement-spec.schema.json`；`design/pcb-g4a/placement-spec-v1.json`（G4a v1 基线）与 `placement-spec-v2.json`（26 器件/8 簇/4 交互件/17 个 P-04 关系；C-01 required true/15.24±0.20，C-04 names/1.0mm 两侧）。Python jsonschema 校验通过。
- **S2**：`scripts/lib/pcb-preflight.js` 纯函数：L0 板内/天线 keepout、P-01、P-01b、P-02、P-03(2D)、P-04（布局期焊盘外缘 AABB）、P-05（估算文字框）；`estimateTextBox`、`resolveConflicts`、`applyWaivers`。`scripts/lib/pcb-preflight.test.cjs` 负例/权限/真实 v1+v2 回归 PASS。
- **S3**：规则真正外置（之前仅文档代码块）；JSON 由 YAML 生成，`tests/test_pcb_placement_rules.py` 断言 YAML==JSON。
- **S4**：`resolveConflicts()` 输出 3 条 `decisions[]`（D-01 P-01b 胜 P-01；D-02 P-04 胜 P-02；D-03 P-05 胜 P-01），每条含优先级顺序/winner/applicable_findings/date；waiver 分权：L0 禁、L1 user_only（AI 被拒）、L2 user_required、L3 ai_allowed_with_evidence、L4 warn_only。
- **S5**：`scripts/build/esp32c3-pcb-g4a-v2-apply.src.js` + `gen_esp32c3_pcb_g4a_v2_apply.py` → `esp32c3-pcb-g4a-v2-apply.js`（内联 spec/计划快照/rules/preflight；先断言后写盘；guard 活动文档/26 件/4层/1板框/2机械/4孔；只写器件坐标旋转+隐藏可见位号+保存回读）。**未动网表/电气**。
- **S6**：`design/pcb-g4a/preflight-v1.json`：`ok:false, errors:16`（**P-04 7 L1**：C2/C4→U2.2 VOUT 6.514/7.334；C7/R7→U1.2 EN 28.654/28.517；R10→U1.8 IO9 18.619；R8→U1.7 IO8 18.398；R9→U1.16 IO2 25.823 mm；**P-05 9 L3**：8 压焊盘+1 出板）；warnings14（P-02 11 项 + P-03 SW2 8.8/LED1/LED2 10.2mm 等）；P-01b PASS 15.24；P-01 PASS 4.23/4.33≥1.70；decisions3。v1 仅历史几何/网表基线。
- **S7 G4a-v2**：写前备份 `design/backups/esp32c3-pre-pcb-g4a-v2/`（9 文件 SHA-256 manifest）；实际改动：U1 左侧 C6(1.5,51.5,180)/C5(1.5,48.9,270)/C7(1.5,46.3,180)/R7(1.5,44.9,0)/R8(1.5,41.6,0)/R10(1.5,39.9,0)；U2 右侧 C1(17.9,35.4,270)/C2(17.9,27.8,270)/C3(18.2,33.0,0)/C4(18.2,30.5,0)；R9(23.9,49.6,180)；LED1(7.6,15.2,0)/LED2(7.6,18.4,0)/R5(10.2,15.2,180)/R6(10.2,18.4,180)；SW2(17.0,9.8,180)；其余不变（板框/孔/4层/U1/J1/J2/J3/R1/R2/R3/R4/SW1）。**隐藏 26 个可见 Designator；当前 0 可见文字/0 独立丝印串**（真实使用丝印留 G4b）。
- **G4a-v2 应用回读**：`19-g4a-v2-apply-result.json` → `ok:true, stage:done, wrote:true, saved:true, preflight.ok:true, errors:0, warnings:15, mismatches:0, visibleAttrCount:0, stringCount:0, componentCount:26, outline:1, mech:2, holes:4`；`geometry-snapshot-v2-actual.json` 26 件/111 焊盘/0 texts/0 strings/4层；源文件 513,780B（2026-12-21 00:06:25）。
- **G4a-v2 实际 preflight**：`preflight-v2-actual.json` → `ok:true, errors:0, warnings:15`（全部 P-02 L4：2 簇半径 +13 簇间距；不阻断），`waived:0, decisions:3`；P-01b=15.24 PASS；P-01两侧通过；P-03 4 件均 ≤8.467mm、无走廊阻挡；17 个 P-04 全过（见规则文档 §4.7）；P-05_NO_VISIBLE_TEXT。
- **几何/电气复核**：`22-v2-geometry-audit.json`：111 焊盘，重叠0、<0.15mm 对0；最小不同器件焊盘间距 **0.182mm**（C4.1 +3V3 vs U2.3 +5V）；最小焊盘到板边 **0.343mm**（R7.1）；孔到焊盘 H1/H2 2.596、H3 1.759、H4 1.761mm；所有焊盘在板内/不在天线 keepout。`20-pcb-netmap-v2.json` 25网/97连接/26件 vs expected **逐键 diff=0**。`21-drc-after-v2.json` 严格 DRC 仅 **105 Connection Error**（111焊盘−6NC），无其他 errorType——未布线，**不是 DRC 0**。
- **截图**：`design/pcb-g4a/23-g4a-v2-gui.png`（2560×1440）、`24-g4a-v2-eda-crop.png`；目检天线区过伸、C1–C4 右、C5–C7/R7/R8/R10 左、LED/SW 下部、R3/R4/R9 右、无导入位号重叠。
- **S8 测试**：`node scripts/lib/pcb-preflight.test.cjs` PASS；`python -m unittest tests.test_pcb_placement_rules -v` 10/10 PASS（附加 P-01/P-01b/L0/P-04/P-05 负例、AI/user waiver 分权、schema、几何、网表回归）。
- **未做/保持边界**：G4b 布线/铺铜/真实丝印（脚名/板名/BOOT/USB warnings）未开始；E45/B-23 四层物理叠层（重开后默认 total≈1.694mm，core1.510mm+PP0.0118mm×2，非1.6mm候选/非板厂签核）仍 OPEN；2 层派生未开始；G5/G6 未开始。**下一步：待用户审阅 G4a-v2 → 先 E45 叠层/板厂规则 → G4b。**


## 31. 当前 PCB 实际状态与待办（2026-12-22 L-111 同步）

> 本节为当前口径，覆盖前文历史版本数字；真实工程以 EDA 回读为准。

### 31.1 实际状态

- **工程/文档**：ESP32-C3 最小系统板；原理图 4 页；Board1 / Schematic1 / PCB1；四层均 SIGNAL 图元，E45 物理叠层仍 OPEN（默认叠层≈1.694mm，非板厂签核）。
- **原理图**：`sch_Netlist` **31 器件 / 25 网 / 107 连接**；`sch_Drc` **0**；新增 D2/D3/D4/D5/D6 五只 `PESD5V0S1BL` ESD（+5V、USB_DP_IN、USB_DM_IN、CC1、CC2 各对 GND）；`design/pcb-g4a/95-sch-acceptance-after-esd.json`。**PTC 自恢复保险丝、VBUS 防倒灌/防外供阻断、USB 对地小电容预留未加入**。
- **PCB**：**31 器件 / 121 焊盘**；板框 **25.4×49.8 mm**；J2/J3 `HDR-TH_9P-P2.54-V-M` 对称中心 `(5.08/20.32, 23.89, 90)`；U1 `(12.7,42.7)`；D2–D6 当前位于 **Bottom**：D2(9.55,6.9)、D3(15.5,5.8)、D4(15.325,1.0)、D5(10.2,1.8)、D6(16.0,4.0)，rot0。
- **放置规范确认**：用户 2026-12-22 明确 **当前只在顶层（Top）单面放置元件**；D2–D6 在 Bottom 属于未纠正偏差（`rules/pcb-routing-rules.yaml` `placement_side_policy` 已记录）。
- **布线**：**76 段直线 + 48 段 90°圆弧 + 7 个过孔**（0.20mm 线宽）；两组差分对 `USB_IN_DIFF`（USB_DP_IN/USB_DM_IN）、`USB_OUT_DIFF`（USB_DP/USB_DM）；已布 USB/CC 六网及 D2–D6 保护局部支路。
- **长度**：`USB_DP_IN 59.851 mm` / `USB_DM_IN 59.847 mm`（差 **0.004 mm ≤0.254**）；`USB_DP 3.746` / `USB_DM 3.746`；`CC1 12.143` / `CC2 9.685 mm`。
- **DRC（`94-g4b-drc-after-cc-esd.json`）**：仅 **Connection Error 95 / No Connection 95**；Clearance / Safe Spacing / Physical / Differential Pair Error 均 **0**。**不是 DRC 0**。
- **布局 preflight（`62-preflight-v5-actual.json`）**：`ok:true, errors:0, warnings:25, infos:8, waived:0`；P-04 17/17 通过。
- **几何审计（`64-v5-geometry-audit.json`）**：同层焊盘重叠 0、<0.15mm 对 0；最小同层异器件焊盘间距 **0.216 mm**（J1.2 GND TH vs D6.2 GND）；最小板边 **0.302 mm**（R10.1）；H1/H2 孔净距 **1.778 mm**。
- **测试**：`python -m unittest tests.test_pcb_placement_rules` **16/16 PASS**；`node scripts/lib/pcb-preflight.test.cjs` PASS。
- **关键证据**：`design/pcb-g4a/70-g4b-usb-route-result.json`、`79-g4b-routing-final-summary.json`、`94-g4b-drc-after-cc-esd.json`、`95-sch-acceptance-after-esd.json`、`geometry-snapshot-v5-actual.json`、`62-preflight-v5-actual.json`、`64-v5-geometry-audit.json`、`placement-spec-v5.json`。

### 31.2 PCB 部分待办（未完成，不得标为完成）

1. **保护补齐（原理图一次批量）**：PTC 自恢复保险丝（VBUS 串联）、VBUS 防倒灌/防外供阻断、USB_DP_IN/USB_DM_IN 对地小电容预留；所有剩余保护一次性加入原理图，不得再分批 PCB 导入。
2. **原理图变更验收闭环**：原理图从冻结态被修改后状态重开；补完保护后需跑完整流程（改前快照/备份、网表逐键 diff、wire-audit/check-coincide、渲染目检、round-accept/等效闸门、文档状态重开→重新冻结），才能单次导入 PCB。
3. **Top 单面整改**：D2–D6 当前在 Bottom，违反用户确认的 Top-only；须全部移到 Top 并重新布线/过孔，且新增保护也只能放 Top；若空间不足需在 Top 调整中间区域布局，不得私自使用 Bottom。
4. **排针中间区域整体重排**：此前用户要求重新排布排针中间连接的位置与方向（U2/C1–C4 等）尚未执行；应结合 Top 单面保护布局一起完成。
5. **Tier2–Tier4 布线未完成**：+5V/+3V3/EN、IO0–IO10、RXD/TXD、LED_PWR/LED_USER、GND 铺铜与就近地孔；当前只完成 USB/CC 六网及 ESD 局部支路。
6. **E45/叠层**：四层图元均 SIGNAL；L2 完整 GND / L3 电源平面、物理叠层、板厂规则与阻抗未配置/未签核。
7. **最终验收未完成**：DRC 仍有 95 个未连接；需达到最终 DRC 0（或明确例外并留证）、preflight/几何审计/测试全部通过，并补真实丝印/使用警告/G5/G6 等后续项。

- 关联记录：`docs/log.md` L-100~L-111；`rules/pcb-routing-rules.yaml`（R-01~R-08 + policies）；`docs/pcb-placement-rules.md` §12/§13；`design/pcb-g4a/README.md`；`design/esp32c3-minimal/pcb-design-brief.md`（部分历史状态待同步 v0.6）。

## 32. L-116 范围纠正后实际状态（2026-12-22；覆盖 §31 的布线相关状态）

- **用户纠正**：本轮只做到原理图与元件摆放；未授权布线。L-115 期间超范围新增的布线/过孔/铺铜/板级丝印已全部删除。实际回读 `layout-final-drc.json`：直线0/圆弧0/过孔0/板级文字0/铺铜0，36 个器件全部 Top；原生 DRC 仅125条未布线 Connection Error，**不是 DRC0，不宣称布线验收通过**。
- **已完成布局**：保护原理图 36件/28网/117连接/6 NC 已验收；按键旋转移入两针中间，D2–D6 下移换位到 J1 侧；F1/D7/U2 等封装丝印冲突已消除；板高 49.8→46.8mm。详见 `docs/pcb-placement-rules.md` §14、`design/esp32c3-pcb-final/layout-final*.json`。
- **规范状态**：`rules/pcb-placement-rules.yaml` 增补 P-05b 钻孔/pad-pad 补充、P-07（功能换位）、P-08（布局收口/降高联动）；`rules/pcb-routing-rules.yaml` 增补直角机判缺口、`layer_assignment_plan_L116`、`layout_scope_policy_L116`。新增 `scripts/audit/pcb-silk-drill-audit.py`，P-04/P-05b/预检测试维持 PASS。
- **未开始/待用户重新授权**：任何新增布线（含曾拟的 Tier2–4）、铺铜、层角色/物理叠层签核、板级使用丝印、制造文件。下一步若进入布线，必须先产出逐网层分配计划，并补“无圆弧/45°倒角直角”的机判。

---

## 32. E47 / L-114：UNO R3 最小系统板原理图完善（2026-12-22，已完成原理图整改；样机/仿真/PCB 后续项未开始）

- **范围**：用户指定的 `D:\666WorkSpace\LCEDA_WorkSpace\Arduino UNO R3 最小系统板 · 原理图` 本地 `.eprj3`（用户会话 `09372a6d…`）；按“功能/安全 + 最小系统板用户操作需要”，并在用户确认下实施。**仅原理图**，未改 PCB/BOM/制造文件；原工程备份在 `design/backups/uno-r3-pre-improve-20261222/`。
- **已完成（真实 EDA 落盘、回读、验收）**：
  - 电源/保护：USB VBUS → F1 500mA PTC → U5 LM66100DCKR（CE=VOUT=+5V，always-on RCB；ST/NC/GND→GND）→ +5V；VIN（仅 5 V 级 ≤5.5 V）保留 D1 SS14 到 +5V；D2 USBLC6-2SC6 保护 VBUS_IN/USB_DP/USB_DN；C10 100nF VBUS_IN 去耦；C12 10µF +5V 输入储能（P2 上方独立符号区，未直接并 U3.3）；C7 10µF 输出保留；C11 100nF U2 VCC 去耦；C6/C7 Name→={Value} 并可见。
  - CH340C：按手册删除 R1/R2（22Ω），USB_DP/USB_DN 直连 U2.5/U2.6（UD_P/UD_N 合并）。
  - 用户操作：TX/RX 绿灯 LED3/LED4（KT-0603G）+ R8/R9 1kΩ；RESET 增加 C13 100nF→GND 与 D3 1N4148WS 钳位；SW1 内部短接 canonical（SW1.1=RESET、SW1.3=GND；SW1.2/SW1.4 显式 NC 且回读 true）；J2–J5 替换为 2.54mm 排母（J2.1 保留 NC）、J6 ICSP 保留公头排针、新增 J7 4P I2C OLED 排母（GND/+5V/SCL=A5/SDA=A4，R10/R11 4.7k 上拉到 +5V）；TP1–TP6 Keystone 5019 测试点（+5V/RESET/+3V3/D0/TX/GND/D1/RX）；P3 标题与注释、P1/P2 注释、P4 使用说明（14 texts 含原 2 条）。
  - P3 去耦整理：C8/C9/C2 竖直 rot270，非地端在上；C8.1 直连 U1.4（+5V）、C9.1 直连 U1.18（AVCC）、C2.1 直连 U1.20（AREF）；各自就近 Ground；删除旧 9 条线。
- **最终验收**：四页 DRC 0；netMap 40 网 / 177 连接（基线 38/137）；新增 RX_LED/TX_LED/VBUS_FUSED/VBUS_IN，删除 UD_P/UD_N 并合并，其余成员变化逐项在 `design/uno-improve/README.md §3` 与 `netmap-diff.json`；四页 wire-audit/graph/coincide 全 0（P1 labelRectHit=1 为基线同项）；format validate 4/4 ok:true；showTitleBlock = F/F/F/T；源文件落盘 01:58–01:59；渲染 `evidence/final-P*.png` 目检通过。证据见 `design/uno-improve/`。
- **未验证（B-26 明细）**：LM66100/PTC/USBLC6/AMS1117/复位脉宽/OLED 5V 等均未样机或仿真；未跑 round-accept（以等价逐项断言替代）；未拍真实 GUI 截图；未 PCB/BOM/制造/commit。C12 未直接并 U3.3 为准规范偏差，PCB 布局时应就近。
- **E47（未开始 · 不自动执行）**：按 `design/uno-improve/README.md §6` 与 `pending-flows.md B-26` 做后续样机/仿真/PCB 布局验证（LM66100/PTC/ESD/热/复位/OLED 兼容性/C12 靠近 U3/真实 GUI/round-accept），并评估是否把 C12 纳入后续 U3 簇重画、是否对 P1 既有 GND labelRectHit 做存量清理。
- **过程与事故**：首次 live P1 误用 scratch `projectId` 导致旧件已删、Source.add 失败未 save；磁盘哈希核对未变，通过 `resumeAfterDelete` 续建成功，随后 P2/P3/annotate 全部用 live 参数并保存；P3 title modify 的异步覆盖用独立 patch 修复并 verify-only 通过。详见 `docs/log.md` L-114、`docs/build-journal-uno-r3.md §38`、`docs/cli-playbook.md` P102/P103。

---

## 33. E48 / L-115：UNO R3 画后 7 条可读性问题 — 归类、排查与规范补强（2026-12-22；规范/断言完成，原理图整改未开始）

- **用户指令**：L-114 画完后提出 7 条（U1 +5V 无网络标识；Y1 与电容未共享单一标签、需分支表示别处同名；C10 孤立；同网跨主要元件两侧不绕半圈，U3 +3V3 反例、U5 pin3→6 绕 pin4/5 为例外，C12 因此难连；框内电路应居中；DTR 与 C11 重合、C6 字号非默认、+5V 轨应更长供 C11/C6 右移；R10/R11 同 C10 孤立），要求归类、排查及补充现有规范。本轮只读审计 + 补规范/断言，**未改原理图**。
- **完成项**：① `design/uno-improve/L115-post-drawing-review.md` 逐条映射：①特殊网络 netflag（规则 15/17，执行/全页机检缺口）；②同网本地共享树+跨区分支（规则 14/21 未覆盖，新缺口）；③⑦簇归属/就近（17/22 仅覆盖去耦，新增从属小件 gap 判据）；④走线拓扑半圈环绕（与旧 17 冲突，已修订 17，人工审查）；⑤框内居中（12 仅讲留白，新增断言；P1/P2 五框偏移 90–158 单位）；⑥a 导线不得穿器件本体（wire-audit/graph/coincide/DRC 漏检，新增断言）；⑥b 默认字号（19⑳/22 已有但未活页全量执行；U2/C6/C7 三个器件 4 个非默认 attr）；⑥c 电源轨避让缺口并入 ㉗。② `AGENTS.md` 修订硬约束 17、新增硬约束 23（㉒~㉘）。③ `scripts/lib/preflight.js` 新增导出 `assertSpecialNetSymbols`/`assertWireBodyClearance`/`assertFrameCentering`/`assertClusterProximity`/`assertLocalNetSharedTree`；`scripts/lib/preflight.test.cjs` 增测试；`node scripts/lib/preflight.test.cjs` → PASS。④ 实读 live probe + 新断言机检结果：`design/uno-improve/evidence/l115-live-probe.json`、`l115-issue-findings.json`、`l115-issue-facts.txt`：P1 powerNameLabels 1 / wireCrossesBody 2（J1 代理假阳性待复核 + C11×DTR 真项）/ framesOffCenter 2 / isolated 1 / nonDefaultFonts 3；P2 frames 3 / isolated 1 / fonts 1；P3 powerNameLabels 17 / localCrystalTrees 2 / proximity 2 / frames 0。⑤ 回写 `docs/log.md` L-115、`docs/cli-playbook.md` P104、`docs/build-journal-uno-r3.md` §39、`docs/pending-flows.md` B-27、`scripts/README.md`。
- **未完成/边界**：**原理图尚未按 7 条整改**（live 仍为 L-114 终态，40 网/177 连接、DRC 0）；E48 修复建议 8 步见 review §4 / B-27。新断言未接入 `cluster-generator.src.js`/`cluster_generator.py` 镜像；半圈环绕、分支/端口语义、从属关系、真实 bodyBBox 假阳性需人工审 + renderRegion 目检。本轮未做任何 EDA 写操作（只读 probe 未 save），未产生脏数据。
- **E48（未开始，待作）**：按 B-27 / review §4 修 7 项（U1 +5V 等 17 个特殊网 Name→netflag；晶振本地共享树+分支标签；C10/R10/R11 回簇；拆 U3 +3V3 大环使 C12 直接靠 U3.3；P1/P2 五框重居中；C11/C6 右移+延长 +5V 轨消 DTR×C11；U2/C6/C7 等字号归零），之后全页新断言 + 原有 wire-audit/graph/coincide/DRC/snapshot/netMap + 渲染验收。

---

## 34. E48 / L-117 执行关闭：UNO R3 七条画后问题整改（2026-12-22，已完成）

- **用户授权**：用户回复“可以”，按 review §4 / E48 执行。**已完成，真实 live 路径落盘并重开可见窗口验证**。
- **结果**：实际器件 49 不变（P1 15/P2 13/P3 21）；**netMap 逐键等同改动前**（40 网/177 连接，`before==after True`）；四页 DRC 0；WIRE 数 P1 41/P2 20/P3 84/P4 0；组件对象 38/29/47/1（P1 22/P2 15/P3 25 flags）。源文件 `format validate --lenient` 4/4 ok:true；mtime 21:20:24/21:21:11/21:21:53（P4 未改）。live 会话 `ad46999d-bacd-4a4b-97bc-e009bf175136` 可见窗口打开最终态（probe 38/41、29/20、47/84、1/0，DRC []）。
- **整改内容**：P1 c1/c2 整帧居中、C10 归 USB 保护簇(110,550)、C11/C6→(990,305)/(1060,305)+延长 +5V 轨至1105,325、DTR×C11消除、特殊网 Name 清理、U2/C6 字号归零；P2 c2/c3 居中、拆 U3 +3V3 环绕并三处就近 Power +3V3、C12→(50,430) 直接连入 U3.3 +5V 树并 GND(50,380)、U3.1 GND 改道(85,500)、C7 字号归零；P3 晶振 XTAL1/2 本地共享树+分支末端标签、U1 U1.4/U1.6/U1.18 +5V 与 U1.3/U1.5/U1.21 GND、J2/J5.7/J6 特殊网全部 netflag、R10/R11→(915,185)/(915,225) rot180 直连 J7+共用 +5V 旗标。详见 `design/uno-improve/E48-remediation-report.md`、`scripts/build/uno-e48-apply.js`、`evidence/e48-live-p1..p3.json`。
- **验收**：`preflight.test.cjs` PASS；新审计 `evidence/e48-issue-findings.json` 除 P1 `wireCrossesBody` 1（J1 pin-hull 代理已知假阳性）外全 0；既有四页 wire-audit/graph/coincide/DRC 全 0（P1 rectHit 1 为基线既有隐藏 GND attr 平移，数量不变）；`evidence/e48-final-P*.png` 及 zooms 目检通过；`format validate` 4/4 ok；可见窗口重开 probe `e48-visible-reopen-probe.json` 通过。
- **事故/恢复**：旧可见用户窗口长脚本 540s 超时 → 我并发 probe 导致内存跨页脏（磁盘哈希仍 17/17 与备份一致）；重开可见仍 1800s 超时；`lceda-pro stop` + 从 pre-E48 备份回滚 + live headless apply（82.1/46.9/42.0s，三次 ok/save/drc[]）成功后重开可见窗口验证；曾尝试跨路径复制 `.esch2` 失败（本地源含路径/UUID 绑定），已回滚，最终文件均由 live 自身 headless 写出。教训入 P105。
- **边界**：新断言未接入 generator 模板/Python 镜像；`assertWireBodyClearance` J1 代理误报需真实 `bodyBBox`；仅原理图，未做样机/EMC/热；未改 PCB/BOM、未 git commit。B-27 关闭，E48 完成；L-114 B-26 样机验证与其他 PCB 任务不在本轮。

---

## 35. L-118 / E49：C10/C7 同网旗标合并、Y1 晶振基准布局与规范补强（2026-12-23，已完成）

- **授权/来源**：E48 完成后用户 3 条画法反馈 + 要求补充完善规范约束以一般化得到上述走线规范。已真实 live 落盘并重开可见窗口 probe 验证（会话 `ec8bd39b-2903-4fdf-be20-a8be90cca765`）。
- **整改**：P1 C10→(110,540)，删除独立 VBUS_IN@75,570，共享 F1.1 既有 Power VBUS_IN@(150,560)：`C10.1(110,560)—Flag(150,560)—F1.1(180,560)`；C10 GND 线缩短 [110,500→110,520] 保留 Ground@110,500。P2 删除 C7 独立 +3V3@(190,350)，C7.1(150,320)—(210,320)—U3.4(210,460)—共享 Power +3V3@(240,460)；U3.2 左侧局部 +3V3@(55,460) 保留（不绕半圈）；+3V3 旗标 3→2。P3 Y1@150,570 水平；C3→(80,555) rot270（pin1@80,570 XTAL1 / pin2@80,540 GND），C4→(215,555) rot270（pin1@215,570 XTAL2 / pin2@215,540 GND），Ground@(80,500)/(215,500) 正下方；XTAL1 rail y570 [80→115→130] + 上分支[115,570→115,600] 标签@(115,600)；XTAL2 [170→195→215] +上分支[195,570→195,600] 标签@(195,600)；旧绕行/横放删除。实际器件 49 不变；组件对象 37/28/47/1；wires 40/19/84/0；四页 DRC 0；netMap 与 E48 前逐键相同（40/177）。
- **验收**：`preflight.test.cjs` PASS；`evidence/l118-issue-findings.json` 中 `specialNetSymbols/localCrystalTrees/wireCrossesBody(J1代理除外)/framesOffCenter/isolatedPassives/nonDefaultFonts/capPowerFlagSharing/crystalLayout` 全 0（仅 P1 J1 pin-hull 代理已知误报1）；既有四页 wire-audit/graph/coincide/DRC 全 0（P1 rectHit1 基线同项）；`format validate --lenient` 4/4 ok:true；渲染 `evidence/l118-final-P1..P4.png` + `l118-final-P1-c10.png`/`l118-final-P2-u3.png`/`l118-final-P3-crystal.png` 目检通过；可见 probe `evidence/l118-visible-reopen-probe.json` 37/40、28/19、47/84、1/0、DRC []。
- **规范/机检**：AGENTS 17 新增同网就近合并共享旗标（L-118）；18 新增晶振负载/模拟滤波电容也默认竖直（rot270、GND 正下方、上端水平线、存量一并整改、world pin 偏移验证）；23 新增 ㉙ 同网共享旗标、㉚ 晶振 Pierce 基准布局与平直走线；`scripts/lib/preflight.js` 新增导出 `assertCapPowerFlagSharing`、`assertCrystalLoadLayout`，`preflight.test.cjs` 增正反例测试 PASS；报告 `design/uno-improve/L118-wiring-norms-report.md`；log L-118、pending B-28 关闭、journal §41、playbook P106、scripts README 回写。
- **过程/边界**：scratch headless 验证 → 备份 E48 终态 `design/backups/uno-r3-pre-l118-20261223/`（17文件 SHA一致）→ `lceda-pro stop`/live 自身路径 headless 会话 `9b230f8f…` 三次 apply（10.7/9.0/15.9s，均 ok/save/drc[]）→ 重开可见窗口验证；无失败写/脏数据。新断言未接入 generator/Python镜像；J1 代理误报需真实 bodyBBox；仅原理图，未样机/EMC/热/SPICE、未改 PCB/BOM/未 commit。E49/B-28 完成。

## 33. L-119 元件对齐收口（2026-12-23）
- R9.x→23.95 与 R3/R4 同竖直轴；F1.y→24.35 与 D7 同水平轴；仅布局，0走线/0过孔/0铺铜/0文字不变。
- 新增 P-09/P107：显式 alignmentGroups 的铜焊盘包络中心对齐断言，已接 preflight/schema/Node/Python测试；证据 `layout-final-align*`。仍非布线阶段。


---

## 36. L-120（UNO 工作标签 L-119）：同网局部支路“标识 → 电容 → 目标引脚”顺序规范与整改（2026-12-23，已完成）

- **来源/授权**：E48/L-118 后用户追加要求完善规范，使同网局部支路中电容位于网络标识（Power/Ground 旗标或 Name 标签）与目标器件引脚之间，基准 U1 pin4 VCC，点名 Y1、F1 左侧，并要求一般化规范。已真实 live 落盘并重开可见窗口 probe 验证（会话 `df872c74-e9ec-4d52-90d5-0cf3ca302089`）。注：并行 ESP32-C3 任务占用日志 L-119/P107，本项流水记为 L-120/P108，代码/证据沿 `uno-l119`/`l119-*`。
- **规则**：局部简单支路顺序 `标识 → 电容接入脚 → 目标器件引脚`；禁止标识夹在电容与目标脚间或电容落标识外侧；同母线多电容均须位于标识与目标间；多分支 RESET 树 C13、串联耦合 C5 例外。机检 `assertCapBetweenIdentifierAndPin` → `CAP_NOT_BETWEEN_IDENTIFIER_AND_PIN` / `CAP_IDENTIFIER_OR_TARGET_MISSING`；`preflight.test.cjs` PASS。
- **整改**：P1 C10/F1 `VBUS_IN@(75,560)—C10.1(110,560)—F1.1(180,560)`；C1 `CH_V3标签(640,320)/节点(640,295)—C1.1(665,295)—U2.4(790,295)`；P2 c1 整体+30x后 `+3V3@(150,320)—C7.1(180,320)—(240,320)—U3.4(240,460)`、`+5V@(65,480)—(65,450)—C12.1(80,450)—(105,450)—U3.3(130,450)`（D1.2经105,400-215,400-215,370-200,370）、U3@190,460/D1@180,370/C7@180,300/C12@80,430；P3 `XTAL1(55,600)/节点(55,570)—C3(80,570)—Y1.1(130,570)`、`Y1.2(170,570)—C4(215,570)—XTAL2(230,600)/节点(230,570)`、`U1.18(900,535)—C9(970,535)—(1015,535/515)—+5V@(1015,515)`（C9@970,515，GND@970,465）、`U1.20(900,555)—C2.1(1050,555)—AREF(1085,555)`；C1@665,275、C2@1050,535、C8/U1.4 等正例不改。实际器件49；组件37/28/47/1；flags21/14/25；wires40/19/84/0；四页DRC0；netMap与L-118逐键相同（40/177）。
- **验收**：`evidence/l119-before-findings.json` 对旧L-118 probe 抓出capOrder 8项（P1 C1,C10;P2 C7,C12;P3 C2,C3,C4,C9）；`evidence/l119-issue-findings.json` live最终 `capOrder=0` 三页，其余新断言全0（仅P1 J1 pin-hull代理误报1）；既有四页wire-audit/graph/coincide/DRC全0（P1 rectHit1既有项）；format validate4/4 ok:true；渲染`evidence/l119-final-P1..P4.png`+`l119-final-P1-c10.png`/`l119-final-P1-c1.png`/`l119-final-P2-u3.png`/`l119-final-P3-crystal.png`/`l119-final-P3-c9c2.png`目检通过；可见probe `evidence/l119-visible-reopen-probe.json` 37/40、28/19、47/84、1/0、四页DRC[]。
- **规范/文档**：AGENTS 23新增㉛/修订㉚（晶振标签须在电容外侧）、落地条；`scripts/lib/preflight.js`新断言+`preflight.test.cjs`；报告`design/uno-improve/L119-routing-order-report.md`；log L-120、pending B-30关闭、journal §42、playbook P108、scripts README、design README 回写。
- **过程/边界**：备份`design/backups/uno-r3-pre-l119-20261223/`（17文件SHA一致）；scratch 3轮修正（C12旗标与U3.2旗标相撞→改外侧左35,480；C9 Name与+5V文叠→下移470；P2c1居中→整簇右移30）；live headless d499… P1 13.3s/P2 33.0s/P3 21.7s 均 ok/save/drc[]；重开可见并probe；无失败写/脏数据。新断言未接入generator/Python镜像；J1代理误报需真实bodyBBox；仅原理图未样机/EMC/热/SPICE；未改PCB/BOM/未commit。B-30/L-120完成。

## 34. L-120 首批受控布线（2026-12-23；等待用户确认，不继续）
- 实读差分对已存在 USB_IN_DIFF/USB_OUT_DIFF；写出逐网层计划 `layer-plan-L120.json`、新离线拐角/相切/层计划审计与5负正例测试。
- 仅实布 USB_DP/USB_DM：L1、w0.20mm、8直线6相切弧、0过孔；原生长度DP3.8323mm/DM3.6801mm差0.1523mm；两网无ConnectionError，总计125→121，仅未布线错误无Clearance/DiffPair。其他网/内层/铺铜未动；非全板DRC0。
- 本轮是局部逃逸短对，共层/相切/等长有证据，恒定耦合间距/90Ω受控阻抗未验证；等待用户确认再继续。


---

## 37. L-163 原理图现状认知规范与只读摘要脚本 schematic-brief（2026-12-23，已完成）

- **回答/问题**：怎样让 AI 更直接了解当前原理图绘制/设计现状，不直接读原理图文件？结论：主入口应为活 API 只读结构化摘要 + netMap + DRC；源 LINE 经 `getDocumentSource` 获取用于真几何；原始 `.eprj3/.esch2` 仅作备份/哈希/format validate/Git diff，不作现状唯一依据。
- **新增**：`scripts/audit/schematic-brief.js`（只读、通用、自动发现当前 Schematic 所有页并恢复原激活页；`schema:"schematic-brief/v1"`；默认摘要含 project/pageOrder/netMap/counts/components/netflags/notes/drc；`detail:true` 加源 LINE wireGroups/frames/labels/attrs）。
- **实测**：UNO 当前可见会话 `007a5cc5-0cd2-4fcf-be19-3c35effdf87f` 只读调用成功约14.0s，输出 `design/uno-improve/evidence/uno-schematic-brief-final.json`：project 0651…；P1-P4 pageOrder 正确；netMap 40网/177连接；四页 DRC0；counts P1 37/15/21/40/40、P2 28/13/14/19/19、P3 47/21/25/84/84、P4 1/0/0/0/0（components/realComponents/netflags/wires/wireGroups），与 L-119 终态一致；未写工程。
- **规范落盘**：`SKILL.md` 新增“原理图现状认知规范（先读状态，再改；不直接读 `.eprj3/.esch2` 文件）”；`AGENTS.md` 新硬约束24；`docs/cli-playbook.md` P110；`scripts/README.md` 条目；log L-163、journal §43。边界：摘要不替代 wire-audit/graph/coincide/round-accept/preflight/renderRegion；设计需求/额定值/未验证项看 design 文档/requirements/执行表；未改原理图/PCB/BOM。

## L-165 · UNO R3 PCB 首次全流程实做（2026-12-23）
- **目标/范围**：用户要求读 UNO R3 原理图、通读 skill PCB 规范后按流程绘制 PCB；只写工作副本 `design/uno-r3-pcb/workcopy/UNO-R3-PCB/`。
- **完成**：导入49件/192焊盘→outline68.58×53.34+4×Ø3.2 NPTH→49件Top-only摆放→项目policy→两层手工/自研网格A*全布通→双面GND pour实填→18处GND stitch/trunk→原生DRC 0→关闭重开复核0；policy audit PASS；完整证据/报告 `design/uno-r3-pcb/README.md`、`skill-pcb-gap-review.md`。
- **状态**：**PCB铜层布线+铺铜+DRC闭环已完成（副本）**；**未完成**：丝印/使用标识、3D/DFM/Gerber/钻孔/BOM/坐标、USB受控阻抗/热/载流/EMC/ESD、几何风格（126个90°直线硬角FAIL）。后续 E50/B-31：PCB skill 工具泛化与收尾自动化；B-32：UNO样机/制造签核。
- **方法审计**：本次未修改通用skill/rules（仅追加记录）；具体缺口/优先级见 gap review。

## 38. L-169 PCB 开画前 Kickoff 确认门（2026-12-23，已完成）
- **问题**：L-165读完skill/原理图未向用户询问板框、层叠、装配面、验收范围即自选默认并开始PCB写操作；用户指出需要完善skill。
- **产出**：`docs/pcb-kickoff-checklist.md`（K1–K6必问清单、提问模板、回答固化与正反例）；`SKILL.md` 先读第6条+PCB模式开头强制P0门；`AGENTS.md` 开场8/硬约束25/文档地图；`docs/pcb-design-process.md` G3→G4a P0门；`docs/pcb-design-brief-template.md` 强制先问；`docs/cli-playbook.md` P114；`tests/test_pcb_kickoff_gate.py` 3项契约测试OK。
- **验收/边界**：仅文档与测试变更，未调用EDA/未改工程；此门是对话级流程约束（未回复前只读可继续、PCB写操作不得执行；用户授权代定需标记AI决定非用户确认），不能替代自动布局布线工具。

## L-170 · UNO R3 PCB 副本收尾（2026-12-23）
- **已完成**：45° chamfer消除126硬角，geometry audit0；Top47+Bottom55板级丝印，49/49位号可见；重开后原生DRC passed0；统一release gate带snapshot PASS releaseReady=true五项全ok。证据 `design/uno-r3-pcb/evidence/final-geometry.json`/`final-snapshot.json`/`final-drc-reopened.json`/`release-gate-final.json`。
- **仍 OPEN**：机械/板框/层叠/装配/验收范围未按新Kickoff Gate向用户确认；本板未制造签核：Gerber/钻孔/BOM/坐标/3D/DFM/阻抗/热/载流/EMC未做，Bottom索引表未实体翻板确认。不得直接投板。

## L-171 · UNO R3 最终 PCB 写回实际工程（2026-12-23）
- 用户明确要求写回；已备份→关闭原可见会话→仅复制PCB+项目元数据→重开可见会话`8ade1ee9…`。实际活读49件/448线/87孔/2实填pours/102 strings，actual-project-drc passed0、actual-project-release-gate PASS/releaseReady=true五项全ok，与副本final逐对象相等；原理图未改。制造/热/SI/DFM仍OPEN。

## L-172 · 用户12项PCB布局/丝印反馈断言化（2026-12-23）
- 已完成：通用layout-quality audit+UNO spec+14测试；release gate增加layoutQualityChecks硬项；旧板FAIL279 errors、releaseReady=false，旧PASS作废。
- 未完成：旧实际板仍68.58×53.34、未重排/重布/重做丝印；下一步按58×42、等边孔、USB居中、默认字号、同面近位号、逐脚J6、GND独立via等重做并复验。


## L-194 · UNO R3 实际 PCB 剩余整改全部收口（2026-12-24，已完成离线验收）
- **范围**：实际工程 `D:\666WorkSpace\LCEDA_WorkSpace\Arduino UNO R3 最小系统板 · 原理图`（`06510fed…`），按用户已批准的 TP→Bottom/SW1挪开J6/C7/C9/LED2位号外部/U3约(24,12)重布/直接改实际工程，以及本轮“把剩下的做完/继续”连续执行授权。写前备份 `design/backups/uno-r3-actual-pre-l194/`（及 pre-u3/pre-silk）。
- **完成**：6+后续锐角全部倒角→geometry 0；SW1→(51.5,29.4) + RESET Inner1/GND via；U3→(24,12)，C12→(30.3,13.3) rot270、C7→(18,11) rot270，+3V3/+5V/GND重布；D1 Inner2局部绕行重连；C9→(42,15.8) rot270；R10/R11下移、R8左移至10.6、J2/J3上移0.1、LED1-4行距重排；删除旧91条丝印，写103条最终丝印（Top97/Bottom6；Bottom TP用户丝印font1.0 rot0；TP位号Top镜像补偿）。详见 `design/uno-r3-pcb/README.md` L-194、`docs/log.md` L-194。
- **实测**：49件（43Top+6Bottom）/459线/102via/4实填GND铜/103字符串；原生DRC `actual-final-drc.json` passed0；geometry0；policy PASS；layout quality PASS 0error；统一release gate PASS/releaseReady=true/failedChecks=[]；截图 `shots/actual-final-top.png`。
- **规则沉淀**：LQ15 user支持class/entry `side/directionDeg/fontSizeMm`；LQ04 bottom SMD层2纳入暴露焊盘；footprint-silk审计按raw component layer映射Top3/Bottom4并输出layer、同面比较；snapshot probe修正OVAL/ELLIPSE pad单位。`test_pcb*.py` 80项OK；文档 `docs/pcb-silk-classification-and-alignment.md` 更新。
- **OPEN**：10个具名via-in-pad需板厂塞孔/填平/SMT确认；叠层/受控阻抗/热/载流/EMC/DFM/Gerber/BOM/坐标/3D未签核；不投板/不打样。大器件位号在pin hull内通过LQ15但对装配后遮挡，若需可见另立方案。


## L-195 · L-194 手工规则→通用断言/共享脚本（2026-12-25，已完成代码与回归）
- 已落地：LQ16板级丝印出板/NPTH/边距（硬）+过孔/器件pin-hull（默认advisory，spec可升ERROR）；共享任意角倒角规划器 `scripts/fix/pcb-route-chamfer-plan.py` + `pcb-route-chamfer-plan/v1`；footprint-silk分层helper+单测。详见 `docs/log.md` L-195、`docs/pcb-layout-quality-assertions.md` LQ16、`docs/pcb-general-practices.md` §16、`scripts/README.md`。
- 实测/回归：UNO最终活读产物重跑 layout-quality → PASS 0 error +29 advisory（via20/body9）；原PASS结论不变但不隐去advisory。新增3个测试文件/项：`test_pcb_route_chamfer_plan.py` 3、`test_pcb_footprint_silk_side.py` 2、`test_pcb_silk_assertions.py` 追加LQ16 2；后续全量 `test_pcb*.py` 回归记录见日志。
- 保持OPEN：未把带UNO手工槽位的 `plan_silk_l194.py` 冒充通用排版器；真实3D/1:1/DFM/热/载流/阻抗/EMC/制造包仍需专项。未改实际PCB、未下单/打样。
