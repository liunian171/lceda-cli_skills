---
name: lceda-cluster-pipeline
description: 用嘉立创EDA专业版 CLI/API 进行可核验的硬件工程开发。覆盖原理图簇级流水线（需求→选型→布线→簇→页→单簇 apply），以及 PCB 摆放/路由策略、铺铜与地平面、过孔、测试点、原生 DRC 和证据闭环。
---

# 嘉立创EDA 工程开发 Skill

两种工作模式，共用“先证据、后写入、再回读验收”的硬边界：

- **原理图模式**：需求 → 选型 → 跳线规划 → 功能簇 → 图页 → 单簇 apply。见下方。
- **PCB 模式**：摆放到冻结 → 网络类/路由策略 → 关键网/电源/地 → 重铺/回读 → 审计与专项复核。见“PCB 模式”一节。

## 执行优先（2026-12-24；解决“只解释/只承诺，不直接改”）

1. **用户已要求/已批准，就执行**：用户点名“TP 放背面／移动 U3／挪开 SW1／给位号腾空间／直接改实际工程”，或回复“可以、继续、按这个改”，都视为已确认需求。同一轮先调用工具做实质修改并回读；**不得以“收到，接下来我会……”结束，也不得把已知怎么修的事留到下一轮；只输出“诚实汇报尚未完成”但本轮没有最小增量/交接文件，同样不允许。**
2. **停止条件只有四类**：缺只有用户能给的取舍/事实；未获批的不可逆外部副作用（下单、打样、上电等）；用户明确叫停；工具真实失败且无替代。**改动大、要重布、结果可能失败、验收还没全跑完，都不是停下的理由**；先做最小可验证增量，失败就回滚并报告原生证据。上下文/预算不足按第 6 条办理。
3. **用户质疑是缺陷报告**：先查活数据。AI 自己以前写进 brief/plan/并标成“FROZEN/已确认”的决定**不等于用户确认**；没有依据就承认是此前失误，纳入本轮整改。不得临时编“靠近负载／线性 LDO 不敏感”等理由辩护；有依据的取舍要列数据并说明怎么改。不得用“若你要求，我可以重排”把已经点名的问题变成可选建议。
4. **用户点名即授权**：局部整改直接做，不重走 Kickoff、不再次“重新征询”。记录时来源写“用户本轮指令（日期）”。用户明确要求直接改实际工程时，优先于“只在副本／原件不写”的通用条款；写前备份、写后回读。新建/改 summary 是执行的第一个动作，不是等待的借口。
5. **证据边界只限制“宣称”**：验收未全绿不得说“已完成”，但可以也必须先做并回读；**完成本轮最小增量或落盘交接后，才可报告真实中间状态——“诚实”不是不作为的替代品。** OPEN 只用于技术签核未做（热、阻抗、DFM 等），不用于用户已要求且现在可改的项。与 `AGENTS.md` 顶部「执行纪律」冲突时以更严的执行要求为准；外部 `lceda-layout-skill` 的“每 Phase 必须暂停”不适用于用户已授权的局部整改，只采用其工程规则。
6. **上下文/预算不足的紧急协议（2026-12-24 第二次复发后加）**：如果自评余下预算不足以完成整个 backlog，**禁止“全做完”或“全不做”二选一**。先把目标缩到**第一个硬失败的单一最小单元**（例如只倒角 6 个锐角，不把 U3 重布、SW1、丝印全排塞进同一轮）；用一条命令产出摘要/产物，不把巨型 JSON 全文读进上下文。若连一个可验证单元都放不下，**先落盘** `design/<project>/handoff-<date>.md`（已完成与证据路径、唯一下一步命令、未完成清单），再用一两句告诉用户 handoff 位置，让**新会话/续跑**从文件继续。**只发聊天总结而不落盘=违规**；上下文耗尽是可续跑的工程中断，不是任务完成，也不靠用户反复“把剩下的做完”推进。

## 先读
## 开工前要求基线门禁（P0，原理图与 PCB 都适用）

**任何会改变设计的写操作之前**，必须先与用户讨论并冻结一份 requirements summary；它是回答“做什么、为什么这样实现、选型边界、验收”的单一事实源，不是事后说明。没有它不得开画。**边界（2026-12-24）**：用户本轮已经点名要求执行的局部整改（移件、换面、位号、丝印、局部重布）本身就是已确认需求；直接把这些指令记入 summary（来源=用户、日期、原话摘要）并重跑结构门禁即可，不得把已拍板项重新问用户：

- **原理图写操作之前**（新建工程、增加/重画功能页、改拓扑/选型/保护）：`design/<project>/schematic-requirements-summary.md`（模板 `docs/schematic-requirements-summary-template.md`）。必须写清：功能与使用场景、实现方式与系统框图、选型要求与约束、接口/电气/电源边界、关键器件/封装、保护/热/EMC、验证/交付/验收、未决问题与用户确认。
- **PCB 写操作之前**：`design/<project>/pcb-requirements-summary.md`（模板 `docs/pcb-requirements-summary-template.md`），覆盖上游冻结输入、产品形态、机械/板框/安装孔/接口位置、层叠/工艺/装配/阻抗、电源保护热载流、关键信号/EMC/路由优先级、布局对齐/GND via/丝印位号、交付验收 waiver、未决问题确认。`docs/pcb-kickoff-checklist.md` 的 K1–K6 回答必须汇总到这份文档后才能开画。
- **步骤**：①只读摸底；②列已知/未决/AI可自主三类；③用 `ask_user_question` 一次性问真正未决项并给推荐/影响；④回答写入 summary，逐项标 FROZEN / AI决定（非用户确认）/ OPEN，填 `version/date/source`；⑤用户明确确认后，把 front matter 的 `status: confirmed` 与 `confirmed_by` 填上真正确认人；⑥跑门禁：

  ```bash
  python scripts/audit/pre-design-requirements-gate.py --stage schematic --file design/<project>/schematic-requirements-summary.md --out <evidence>.json
  python scripts/audit/pre-design-requirements-gate.py --stage pcb --file design/<project>/pcb-requirements-summary.md --out <evidence>.json
  ```

  只有 `ok:true`（exit 0）才能进入写操作。draft / 缺章节 / 空章节 / 无 confirmed_by / stage 不符一律 FAIL。
- **需求变化**：改尺寸/层数/装配/丝印/电源/选型等，先更新 summary、升 version、重跑门禁。**（2026-12-24 边界）** 若变化是用户本轮明确指令提出的，用户回复本身就是确认：直接记入 summary（来源=用户、日期、原话摘要）并重跑结构门禁，**不得再次征询同一项、不得以“用户未回复”停下**；只有超出用户指令范围、需用户取舍的新选择才征询。不得在布线中暗改。
- **文档边界**：门禁只验证文档结构与已确认声明，不证明设计正确；Kickoff Checklist 是提问清单，requirements summary 是冻结后的单一事实源，design brief/policy/placement-plan 引用其版本。



1. `AGENTS.md`：协作契约与硬约束。
2. `docs/generic-schematic-format.md`：7 个 schema、引脚旋转口径、跨文件校验。
3. `docs/cluster-to-pages-design.md`：簇→页设计规则。
4. `scripts/design/README.md`：阶段入口与离线/真实 EDA 边界。
5. **做 PCB 时加读**：`docs/pcb-routing-policy.md`、`docs/pcb-domain-guidance.md`、`docs/pcb-silkscreen-and-via-layout.md`、`docs/pcb-placement-rules.md`、`docs/pcb-design-process.md`；当前项目自己的 policy/placement-spec/layer-plan/证据索引。
6. **任何 PCB 写操作前必读**：`docs/pcb-kickoff-checklist.md`（开画前确认卡）；未完成其中的必问项，不得创建/导入/摆放/布线。
7. **开工前要求基线与门禁**：`docs/schematic-requirements-summary-template.md`、`docs/pcb-requirements-summary-template.md`、`scripts/audit/pre-design-requirements-gate.py`；开画前见下节「开工前要求基线门禁」。
8. **丝印分类与对齐（LQ15）**：`docs/pcb-silk-classification-and-alignment.md`；要求概述阶段先列用户交互元件与全部必需丝印，布局阶段按 `silk.classification` 同阶段定稿（LQ13）。
9. **原理图整体流程（2026-12-25）**：`docs/schematic-workflow.md`（P0 要求概述 → 选型阶段 → 绘制 → 完成报告 → 变更/ECO）。
10. **原理图完成报告与 ECO 模板**：`docs/schematic-design-report-template.md`、`docs/schematic-eco-template.md`；对应门禁 `scripts/audit/schematic-lifecycle-gate.py`。
11. **PCB 整体流程（2026-12-25）**：`docs/pcb-workflow.md`（P0 → G4a → G4b → release gate → 完成报告 → ECO；含「绘制过程中的合规保障」）。
12. **PCB 完成报告与 ECO 模板**：`docs/pcb-design-report-template.md`、`docs/pcb-eco-template.md`；对应门禁 `scripts/audit/pcb-lifecycle-gate.py`。

## 原理图模式

**任何原理图写操作之前**（建页/放器件/改值/连线/网络标签/apply）必须先完成上节「开工前要求基线门禁」的 `schematic-requirements-summary.md`，并通过 `pre-design-requirements-gate.py --stage schematic`（ok:true）。之后才进入本流水线。

```bash
python scripts/design/run_pipeline.py \
  --requirements examples/pipeline/ldo-led/requirements.json \
  --out-dir <out-dir>
```

输出：`selection.json`、`wiring-plan.json`、`page-plan.json`、`clusters/<id>.json`、`clusters/<id>.src.js`、`clusters/<id>.js`、`pipeline-summary.json`。字段与示例见 `docs/generic-schematic-format.md`。

### 选型阶段（requirements → selection；P0 之后、绘制之前）

P0 的 `schematic-requirements-summary.md` 只冻结**选型要求与约束**，不产出最终型号/BOM。选型是独立阶段：

```bash
python scripts/design/requirements_to_selection.py \
  --requirements design/<project>/requirements.json \
  --out design/<project>/selection.json
```

产物 `selection.json`（`lceda-selection-v1`）必须含每器件 `ref/partKey/lcsc/mpn/value/role/reason/confidence/source/package/symbol/footprint/pins[]`、BOM、nets（如有）、`unresolved[]`、`assumptions[]`；并跑 `schema_validate.py` 校验跨文件一致（requirementsId、BOM、nets、wiring）。

- **不得编造型号/LCSC/MPN/封装/引脚**；缺证据写 `null` 或列入 `unresolved[]`，不得静默丢功能/换相近型号；
- 当前目录是 UNO R3 证据抽取的确定性目录（`scripts/design/catalog/parts.json`），不是任意器件搜索器；目录不足时正确输出是 unresolved + 补证据，不是猜；
- 选型约束变化回到 P0 summary/ECO；选型完成后才能进入 wiring-plan/cluster 生成。详见 `docs/schematic-workflow.md` §2。

### 原理图完成报告（强制收尾，2026-12-25）

原理图完成验收、准备宣称“原理图完成/可交 PCB”之前，必须写 `design/<project>/schematic-design-report.md`（模板 `docs/schematic-design-report-template.md`）。它**不是开工前要求概述**，而是事后设计说明+验收索引：功能架构与设计意图、电源/保护/热、接口/引脚/关键网、选型/BOM、实际验收证据、变更/未验证/上电注意、交付结论。

```bash
python scripts/audit/schematic-lifecycle-gate.py --kind report \
  --file design/<project>/schematic-design-report.md --root . \
  --out design/<project>/evidence/schematic-design-report-gate.json
```

门禁要求 `status: complete`、requirements 版本/路径、prepared_by/verified_by、必需章节非空、`evidence_types` 至少含 `netmap/drc/render`、`evidence[]` 文件真实存在。没有报告且门禁未过，不得说“原理图完成”。门禁只查文档/证据存在，不替代技术审查。

### 变更/ECO（型号、位号、功能/拓扑；PCB 已开工时必须同步 PCB）

任何型号/料号/值、位号、功能/拓扑/网表/引脚映射/封装变更，先建 `design/<project>/eco/ECO-xxx.md`（模板 `docs/schematic-eco-template.md`）并过 gate，再改工程：

```bash
# 改前：approved / in_progress
python scripts/audit/schematic-lifecycle-gate.py --kind eco --mode plan \
  --file design/<project>/eco/ECO-001.md --root .
# 验证完：status verified/closed + verification_result pass + 真实证据
python scripts/audit/schematic-lifecycle-gate.py --kind eco --mode close \
  --file design/<project>/eco/ECO-001.md --root . \
  --out design/<project>/evidence/ECO-001-close.json
```

流程：ECO（原因/用户原文/before-after/影响/版本/回滚）→ 更新 summary/selection 并重跑门禁/流水线 → 重新生成受影响簇 → 写前后备份 + `netMap` 逐键/DRC/审计/渲染 → 更新报告/文档 → 验证 pass 后关闭 ECO；`requirements_after` 不得小于 before。**PCB 已开工时**：ECO 必须 `pcb_started: true`，`function/topology/part/ref` 类 `affects` 必须含 `pcb`（否则门禁 `PCB_IMPACT_NOT_DECLARED`）。同步 PCB 的封装/焊盘/引脚/网表/位号/受影响走线/过孔/铺铜/丝印/坐标与 BOM，重跑 PCB DRC/几何/policy/布局质量/release gate，`evidence_types` 至少含 `netmap/drc/pcb-drc/pcb-release-gate`；不能只改原理图或只改 PCB。详见 `docs/schematic-workflow.md` §4–5。

### 原理图现状认知规范（先读状态，再改；不直接读 `.eprj3/.esch2` 文件）

**结论：了解当前原理图，第一手依据应是活工程 API 产出的结构化摘要，不是直接读原始原理图文件；但“会话/工程身份、源 LINE 真几何、磁盘哈希、写后验收”仍必须用各自专用接口。** 只读或改动前先做一次“原理图现状摘要”，不要先靠猜、靠旧快照或靠肉眼翻源文件。

1. **标准入口（只读，一次拿全页）**：
   ```bash
   lceda-pro session list   # 先确认目标工程在哪个 alive session；同工程只读串行
   lceda-pro invoke --session <sid> --timeout 180000 \
     --code-file scripts/audit/schematic-brief.js --args '{"detail":false}' \
     > design/<project>-schematic-brief.json
   ```
   `schematic-brief.js` 自动发现当前 Schematic 的所有页，逐页只读打开/激活并恢复原激活页；输出 `schema:"schematic-brief/v1"`：`project`、`pageOrder`、`netMap`（来自 `sch_Netlist.getNetlist()` 的网表真相：net → `位号.引脚`）、每页 `counts`、`components`（位号/已解析显示值 `value`（`Value` 属性或 `={Value}`/`={Manufacturer Part}` 模板解析，如 C7=10uF、U3=AMS1117-3.3、Y1=16MHz）/name/`mpn`/`description`/x,y,rot + 每脚 pinNumber/pinName/world坐标/NC）、`netflags`、`drc{total,byType,items}`、`notes`（自由注释，可反映设计意图）；`detail:true` 额外给 `wireGroups`（源 LINE 真几何+各组 Name 标签）、`frames`、`labels` 等。
2. **按问题选层，别把摘要当唯一真相**：
   | 想了解 | 首选接口/脚本 | 说明 |
   |---|---|---|
   | 当前有哪些页/器件/值/引脚名/NC/图框/注释 | `schematic-brief.js`（活 API） | 一次调用即可概览；页面顺序、页名、标题栏开关都带出；实读 U3=AMS1117-3.3、Y1=16MHz、C10=100nF、C7=10uF |
   | 电气连接/网络成员（设计真相） | `schematic-brief.js` 的 `netMap`；细验用 `scripts/audit/snapshot.js` | 以 `netMap` 逐键为准，不只比网络数 |
   | 导线的真实几何（尤其分支/T接组） | 活 API `sys_FileManager.getDocumentSource('active')` 的源 `LINE` 记录（`schematic-brief.js --args '{"detail":true}'` 或 `wire-audit.js`/`wire-graph-audit.js`） | `wire.getAll().line` 对多 LINE 分支组是伪几何，不可用于几何结论 |
   | 设计规则/几何问题 | `wire-audit.js` / `wire-graph-audit.js` / `check-coincide.js` / `drc-dump.js` / `scripts/lib/preflight.js` | 只读审计；写完仍必须重跑并对比基线 |
   | 视觉可读性（文字压线/重叠/方向） | `scripts/audit/render-region.js`（`sch_Document.renderRegion`） | 不能用 `getCurrentRenderedAreaImage`（会冻结旧帧）；render 不画图框/明细表 |
   | 设计需求/为什么这样选型 | 项目 `design/` 报告、requirements、AGENTS/execution-plan/pending-flows | 原理图只编码“怎么连”，需求/额定值/未验证边界在文档；不要把推断当图上有的事实 |
3. **不推荐直接读 `.eprj3/.esch2` 作为认知入口**：原始文件是 EDA 内部序列化（本地工程含路径/UUID 绑定；目录可能残留非活动 `.esch2`；导线方向/属性/隐藏 Name 等是落盘表示），直接读容易把非活动文件、旧缓存、线方向或自动名当设计事实；跨路径复制 `.esch2` 还会导致页面加载失败（P105）。原始文件只用于：备份/整目录哈希、`format validate --lenient`、Git diff、离线归档；需要源 LINE 时优先经活 API `getDocumentSource` 取当前活动页，而不是绕过 EDA 直接解析。
4. **准确度顺序（本 skill 约定）**：活工程 API 结构化摘要（`schematic-brief` + `netMap` + DRC）＞ 活工程源 LINE / 专用审计脚本 ＞ 已存 `design/snapshots/*.json` 历史基线（只用于对比，不能冒充当前状态）＞ 直接解析原始 `.esch2`（仅离线/备份辅助，不作现状唯一依据）。**任何写操作前先 `schematic-brief` + `snapshot.js` 存基线；写后重新 `schematic-brief` + 验收链，逐键 diff `netMap`。**
5. **摘要不能代替验收**：`drc.total=0` / 摘要计数一致只是第一层；写后仍需 AGENTS 的 wire-audit/graph/coincide/round-accept/preflight/renderRegion 目检；不要把 `invoke` 的 `ok:true` 当业务成功。

### 生成后必须做的真实 EDA 验收

1. 只在**副本**上执行；写前说明改动并 `snapshot.js` 存基线。
2. 用 `lceda-pro invoke --session <sid> --code-file <clusters/id.js>` 执行单簇 apply。
3. 回读 `netMap`（逐键 diff）、`wire-audit.js`、`wire-graph-audit.js`、`check-coincide.js`、`round-accept.py`、`renderRegion`。
4. 将结果追加到 `docs/log.md`，未验证项登记 `docs/pending-flows.md`，状态回写 `docs/execution-plan.md`。

### 原理图绘制过程中的合规保障（2026-12-25）

AI 不靠“记住规范”，而是把规范变成**可核对输入 + 写前断言 + 写后独立审计 + 失败回滚**：

1. **写前**：确认 `schematic-requirements-summary.md` 已过 gate；选型 `selection.json` 已校验（不编造型号/LCSC/封装）；变更先过 schematic ECO plan；活读 `schematic-brief`/`snapshot` 基线；`schema_validate.py`/clustering 离线预检；一次只改一簇/授权范围，写前备份。
2. **写中**：只用经校验的 selection/wiring-plan/cluster 生成 apply JS；生成器带落盘前断言（5 栅格、导线组语义、连通关系、netflag 方向、电容极性、内部短接/NC、标签净空、字号默认等；任一项失败即中止，不落盘）；整簇重生成优先，增量 patch 只限零网表风险小改；一次只 apply 一个簇/范围，不顺手混改其他功能。
3. **写后**：重新 `schematic-brief` 所有页 + `netMap` 逐键 diff；DRC、wire-audit、wire-graph-audit、check-coincide、round-accept、preflight、renderRegion 目检；多页/标题栏/重开核对；与 pre 基线比对。任一项失败 → 回滚/修正，不继续下一簇，不宣称完成。
4. **全流程收尾**：全部页面/硬项通过 → 写 `schematic-design-report.md` 过 `--kind report`；之后任何变更按 `schematic-eco`（含 PCB 已开工影响）；未验证/EST/OPEN 保留，不能把 `ok:true`/DRC0/计数相同当全部合格。
5. **不能保证的部分**：工具检查不出的电气/EMI/热/样机/制造项写 OPEN，不编造；规范不能替代证据；无法机检的需人工/渲染审查并留记录。详见 `docs/schematic-workflow.md` §3/§4。

## PCB 模式

### 开画前强制确认（Kickoff Gate；先问再做，P0）

**触发条件：任何 PCB 写操作之前**——包括 `createPcb`/复制、`pcb_Document.importChanges`、画板框/孔、`pcb_PrimitiveComponent.modify` 摆放、走线、铺铜、丝印写入；只读读取原理图/网表/当前 PCB 不算写操作。
**适用边界（2026-12-24）**：本门用于新开板、或产品边界尚未拍板时。**已经开工的局部整改**（用户点名移某件、TP 换背面、挪开 SW1、位号/丝印调整、局部重布）是用户已授权的执行项，直接做并回读，不重走本问答，不再要求“确认后继续”；只有用户未提及、且会改板框/层数/叠层/供电边界/保护方案的新选择才回到本门。用户已回复“可以/继续/按这个改”后的下一动作必须是工具调用，不是再写一份计划或承诺。

1. **先只读摸底**：读 `docs/pcb-kickoff-checklist.md`；用活 API 读原理图摘要/netMap/DRC/封装，并查项目已有 Brief/对话决定。只知电气连接≠获授权决定怎么做板。
2. **先列“开画前确认卡”**：分成「已有明确来源的已确认事实」「仍需用户决定」「AI 可自主执行」三类。只有第一类可由上游证据直接填；第二类必须实际向用户发问（可用 `ask_user_question`），不能只在回答里提一句或写进文档后继续画。
3. **若以下项目没有上游明确记录/用户授权，就必须问**：
   - **K1 机械/形态**：板框尺寸/外形/圆角、安装孔数量与位置、板厚限制、连接器所在边/朝向/过伸、按键/LED/测试点位置、外壳/铜柱、是否需要兼容标准扩展板或面包板（“像 UNO”≠官方 UNO 兼容）。
   - **K2 层叠/工艺/装配**：2层还是4层、材料/板厚/铜厚/表面处理/板厂 rule profile、是否要求受控阻抗（如 USB 90Ω）、Top-only 还是双面、Bottom是否可放SMD。EDA默认2层/默认叠层不是用户确认。
   - **K3 电源/保护/热**：输入电压范围、负载电流/同时供电限制、环境温度/热预算、现保护方案是否冻结不改、大电流路径/测试点。PCB阶段不得自行加减保护或换器件。
   - **K4 关键信号/EMI**：USB/时钟/模拟/高速总线的速率、受控阻抗/差分/等长/参考面要求、开关/RF/隔离/EMI限制；未知时明确按低速通用规则并把专项记 OPEN。
   - **K5 交付/验收**：只做 G4a 摆放、DRC0 布线样机，还是完整 release gate+制造包；是否要 Gerber/钻孔/BOM/坐标/3D/丝印图/DFM/热/载流；允许哪些 waiver/OPEN；本轮停止点。
   - **K6 丝印/位号**：板名版本、脚名、极性、1脚、接口/按键/LED/测试点、供电/下载警告、文字语言；位号默认可见还是批准隐藏并给装配图/BOM/坐标补偿。**必须同时列：用户交互元件清单、位号丝印/用户丝印两类、全部必加丝印（IO口/按键/LED/测试点等）、用户丝印统一方向（可与位号不同）、各类字高与元件尺寸匹配、字高上限2.2mm、用户丝印使用面、无空间时是否允许背面补偿（具名）；见 `docs/pcb-silk-classification-and-alignment.md`。**
4. **提问格式**：先报已确认事实与证据，再将真正未决项一次问完（建议≤5组，每项给至少一个推荐候选、理由和影响，例如“1A 2B … 其余按推荐”）。不要重复问上游已明确的事，也不要逐项审问；但不能因想保持连续执行而省略用户决策。
5. **未回复前的行为**：**只读可继续，任何 PCB 写操作一律不得执行**，不要静默采用 EDA 默认/AI 偏好/模板值。用户明确说“你来定/按推荐”才可代定；必须记为 **AI决定（非用户确认）**，并保留相应风险 OPEN。
6. **回答后固化**：将每项写入项目 `pcb-requirements-summary.md`（冻结后的单一事实源；D-xx，来源=用户/上游/AI决定+日期），必要时更新 `pcb-design-brief.md`、policy/placement-plan 依据并追加 `docs/log.md`；然后运行 `python scripts/audit/pre-design-requirements-gate.py --stage pcb --file design/<project>/pcb-requirements-summary.md` 必须 ok:true，才能开始 G4a。布线中若出现需改板框/层数/叠层/装配面/保护的**新选择**（用户未提出、需其拍板的）才回本门补问并升 requirements summary 版本；用户本轮点名的装配面/丝印/移件整改按上条直接记入并执行。

本清单与 `docs/pcb-design-process.md` 的 R0–R3/G0–G3、`docs/pcb-design-brief-template.md` 配套；连续执行模式只免审查式阶段暂停，**不免用户决策项**。依据案例见 `docs/pcb-kickoff-checklist.md` §6（L-165：读完原理图后未问板框/叠层/装配/验收就开画，是流程缺陷）。

### PCB 绘制过程中的合规保障（2026-12-25）

AI 在绘制过程中不靠“看起来对”，而是靠以下强制闭环；完整定义见 `docs/pcb-workflow.md` §5：

1. **写前把规范变成输入**：项目 `pcb-requirements-summary.md` 过 gate、policy/placement-plan/layout-spec/silk-plan 已落盘且版本明确；活读快照/几何/DRC；预检拟改对象是否在授权范围、是否触碰关键网/已锁定项、是否需 ECO 或回 G4a；写前备份。缺 summary/gate、规则缺项、状态不明 → 不写。
2. **一次只做一个最小目标**：一网/一簇/一组丝印/一次铺铜，不在同一轮混多个未授权变更；写脚本内置断言（栅格/宽度/层/网表/禁止改项），按 `placementOrder/priorityClass`、`routingOrder/routingPriorityClass`、criticalNets 优先；关键网先布通/锁定，受阻先 rip-up 低优先级占位，不降间距/线宽绕过。
3. **每次写入后同轮回读**：保存 → 必要时 `rebuildAllCopperRegions` → 等待 → 重读 lines/vias/pours/components/strings，铺铜 fills 非空；native DRC `passed` + violations 空；按阶段跑 geometry/routing policy/layout-quality/footprint-silk/viaPlacement/referenceSilk/padAxis；与基线/期望逐 key diff。任一失败 → 回滚到上一已验证快照，不继续叠加未验证改动。
4. **阶段门禁**：布局阶段过 placement preflight + LQ 系列 + 丝印/封装 audit 后再进 G4b；布线/铺铜收尾跑完整 `pcb-release-gate.py`（必须带 geometry/policy/snapshot/layout-spec/placement-plan/pcb-file，缺项 hard FAIL；`--allow-partial` 只是 PARTIAL）。DRC0/policy0/geometry0 单项不是整板 PASS；热/载流/阻抗/EMI/DFM/3D/制造包未验写 OPEN，G6 下单/打样需用户另批。
5. **不能机检的要说清**：缺证据/未知阈值/工具冲突按更严项处理并登记；不能挑有利结果或把“无报错”当 PASS；`invoke ok:true` 只代表调用跑完。规则缺失/反复返工 → 回写共享断言/脚本/测试，不只口头承诺。

### PCB 完成报告（强制收尾，2026-12-25）

PCB 达到验收候选、宣称完成/交 PCB 制造包前，必须写 `design/<project>/pcb-design-report.md`（模板 `docs/pcb-design-report-template.md`），说明板框/机械/接口/装配、层叠工艺/阻抗边界、电源/保护/热/载流、关键信号/布线/铺铜、布局/丝印/可装配性、验收证据、变更/OPEN/制造放行边界、交付结论。运行：

```bash
python scripts/audit/pcb-lifecycle-gate.py --kind report \
  --file design/<project>/pcb-design-report.md --root . \
  --out design/<project>/evidence/pcb-design-report-gate.json
```

门禁要求 `status: complete`、requirements 版本/路径、routing_policy/placement_plan/layout_spec 路径存在、prepared_by/verified_by/source、9 节非空无占位符、`evidence_types` 至少含 `pcb-drc/geometry/routing-policy/layout-quality/release-gate/render`、`evidence[]` 真实存在。它只查文档结构/证据存在，不替代 release gate、原生 DRC 或制造签核。

### PCB 变更/ECO（含原理图 ECO 联动，2026-12-25）

PCB 已开工后，任何 layout/routing/pour/silk/policy/footprint/mechanical/stackup 变更，或原理图 ECO 声明影响 PCB，必须先建 `design/<project>/pcb-eco/PCB-ECO-xxx.md`（模板 `docs/pcb-eco-template.md`）并过 gate：

```bash
# 改前
python scripts/audit/pcb-lifecycle-gate.py --kind eco --mode plan \
  --file design/<project>/pcb-eco/PCB-ECO-001.md --root .
# 验证完成、status verified/closed + verification_result pass + 真实证据后
python scripts/audit/pcb-lifecycle-gate.py --kind eco --mode close \
  --file design/<project>/pcb-eco/PCB-ECO-001.md --root . \
  --out design/<project>/evidence/PCB-ECO-001-close.json
```

要求：`affects` 含 `pcb`（`other` 例外需理由）；changes 涉及机械/叠层必须 `requires_kickoff: true` 并重走 Kickoff/P0；涉及原理图/网表/型号/位号/封装/引脚时必须 `requires_schematic_change: true` + `schematic_eco` 指向的 schematic ECO 文件存在且 close 前已 verified/closed；close 还要求真实 evidence，至少 `pcb-drc/geometry/release-gate`，涉及 placement/routing/pour/silk/footprint 时加 `render`，跨域变更加 `netmap/drc`。流程：备份 → 改 → 回读/重建铺铜 → 全套 PCB 验收 → 更新报告/证据 → 关闭 ECO；失败回滚。仍遵循“用户点名局部整改直接执行、不重复请示”。

### 先分清规则层次

| 层 | 文件 | 用法 |
|---|---|---|
| 稳定通用规则/模板 | `docs/pcb-routing-policy.md`、`rules/pcb-routing-policy.yaml`、`schemas/pcb-routing-policy.schema.json` | 复制模板到**项目 policy**，按本板电流/叠层/板厂填写；不要把模板数值当普适真理 |
| 通用离线审计 | `scripts/audit/pcb-routing-policy-audit.py` | 读项目几何+policy；查网络类宽度/层/过孔上限、宽度相关圆弧、长斜线、铺铜/多网分割平面、地缝合、via-in-pad、重复/近同址过孔与钻孔重叠、蛇形/等长组、teardrops 统计、单双面、测试点、叠层、DRC 门 |
| 低层几何审计 | `scripts/audit/pcb-route-geometry-audit.py` | 查纯直线硬角/相切等；默认是 ESP32-C3 紧凑档，其他板用 `--arc-r-min-mm/--arc-r-max-mm/--max-long-diagonal-mm` 或新 policy |
| 摆放规则 | `docs/pcb-placement-rules.md`、`rules/pcb-placement-rules.yaml`、`scripts/lib/pcb-preflight.js` | 先摆对再布线；消费 placement-spec + geometry-snapshot |
| 通用工程实践（跨板可复用） | `docs/pcb-general-practices.md` | 层分配/参考面、非关键网最短+换层、过孔相切优先、铺铜默认参数与实填回读、丝印位号与近轴焊盘对齐、并发/回滚闭环；数值以项目 policy 为准 |
| 项目历史/战术规则 | `rules/pcb-routing-rules.yaml`、`design/esp32c3-pcb-final/*` | ESP32-C3 的实测记录/轮次状态，不是通用模板；状态以最新回读为准 |
| 特定方向简报 | `docs/pcb-domain-guidance.md` | 大电流、精密模拟/开尔文、开关电源热回路、RF/高速差分、ESD/EMC、双面/热/DFT 的检查表与 OPEN 边界 |

### 标准流程（G4b → G5 前）

1. **先冻结上游**：原理图网表/DRC、器件封装、板框/机械、装配面计划（Top-only 或双面）、叠层/板厂工艺/阻抗策略、已确认的改动范围。上游缺口回退登记，不在 PCB 偷偷改选型/保护。
2. **写项目路由 policy**：从 `rules/pcb-routing-policy.yaml` 复制，明确网络类别/关键网、层角色、参考平面、允许宽度/铺铜/过孔、圆弧与斜线带宽、测试点、waiver 规则。模板 `nets:{}` 故意 fail-closed；不填项目计划不能签核。
3. **布线/铺铜按优先级**：关键高速/时钟/模拟 → 保护/电源入口 → 电源轨/大电流 → 普通信号 → GND 平面/铺铜/缝合/热过孔 → 丝印/DFT。每次只改授权范围；项目需要连续推进时按用户授权边界执行并记录。
4. **写后真回读**：保存→关闭/重开或等待持久化→回读源几何/铜皮/焊盘/DRC；修改后**重铺铜并回读 `POURED`/copper region 非空**。`invoke ok:true`、只有 `POUR` 边框、空 `POURED:[]`、`state:notChecked` 都不是完成。
5. **通用离线审计**：
   ```bash
   python scripts/audit/pcb-routing-policy-audit.py \
     --geometry <project-routing-geometry.json> \
     --policy <project-routing-policy.yaml> \
     --out <routing-policy-audit.json>
   ```
   输入几何字段/单位/回读口径见 `docs/pcb-routing-policy.md` §4。脚本退出码 0 只对应 JSON `ok:true`；还要读 `errors/warnings/waived/checks`。显式泪滴用 `teardrops[]`；蛇形/等长小弧标 `arcRole:"serpentine"` 并用 `length_tuning.groups` 查实际铜长极差，不套普通弯曲半径；重复/近同址过孔由 `via_integrity` 检出。
6. **专项与原生 DRC**：按 `docs/pcb-domain-guidance.md` 对当前板涉及的专项列 PASS/EST/OPEN；真实执行 `pcb_Drc.check(true,false,true)` + `getDrcResult()`；最终必须 `passed` 且 violations 空。中间可显式 `allow_connection_errors:true` 仅接纳未布连接，不能用于最终签核。
7. **整板验收**：摆放 preflight、网络/连通回读、policy audit（含线宽/圆弧/铜皮/层/过孔/TP/装配/叠层/DRC）、原生 DRC、铜箔 fill/孤岛/铜颈人工或专项、渲染/3D/丝印/可测试性/板厂 DFM；全部硬项有证据才 PASS。不要用 DRC0 代替载流/热/SI/EMI/天线/DFM。
8. **收尾记录**：证据 JSON/截图/命令/哈希；未验证项写 OPEN；经验回写文档；临时副本/探针清掉，原工程不动。

### 关键硬边界

- **通用 ≠ 某板实测**：每块板的数值由需求/器件手册/叠层/板厂/电流/信号类别决定；示例只作 fixture。不要把 `PWR_30A` 类名当 30 A 合格证。
- **旧规则不要照抄**：旧 `pcb-routing-rules.yaml` 的固定半径/斜线/层角色/Top-only 等含 ESP32-C3 项目决策；新项目先写自己的 policy。
- **GND/铺铜是完成态的一部分**：仅线/弧/孔全连不等于板完成；平面/铺铜必须实填、回读、重铺后验证。当前新审计只证明在场/实填，不证明每条回流连续/载流足够。
- **盘中孔**：默认按普通无填平通孔处理并报风险；`filled`/`restricted` 需要板厂工艺证据/原因，DRC0 不能证明 SMT 不漏锡。
- **叠层/DFM/专项**：回读总厚量级异常（如 mil/mm 错）要报错；板厂叠层、Gerber、钻孔、阻焊、钢网、热/EMI/SI 等仍是独立签核项，未验证写 OPEN。
- **参考板/导入板不是签核样板**：先同哈希副本只读取证、详细 DRC + 原理图/PCB netlist 对比、记录版本/失败；可学布局/布线模式，不可直接抄网络映射/宣称DRC0。梁山派副本即实测 DRC failed16（近同址重复过孔/平面间距/netlist mismatch）。
- **生成器/写入边界**：`cluster_generator` 的真实 EDA 写入尚未实测；原理图/PCB 任何写操作前备份/快照并写入授权对象（默认副本；**用户明确要求直接改实际工程时就是该工程**，写前备份、写后就地回读），写后按对应验收链回读。新离线审计不直接写 EDA，也不替代原生 DRC。
- 复用模块库暂未实现；设计参考 `docs/reusable-module-design.md`。

## 快速示例与测试

```bash
# 通用 policy 审计的合成 PASS 夹具
python scripts/audit/pcb-routing-policy-audit.py \
  --geometry examples/pcb-routing/smoke-geometry.json \
  --policy examples/pcb-routing/smoke-policy.yaml \
  --out examples/pcb-routing/smoke-audit.json

# 本次新增单测（20 例）
python -m unittest tests.test_pcb_routing_policy

# 既有原理图/摆放/路由回归
python -m unittest discover -s tests -p "test_*.py"
```

电源分析仪实例见 `examples/pcb-routing/policy-example.yaml` 与 `design/power-analyzer-pcb-review/REPORT.md`：展示“原生 DRC passed 但 policy FAIL（via-in-pad/叠层/异常弧等）”。梁山派实例见 `examples/pcb-routing/policy-liangshan-example.yaml` 与 `design/liangshan-pi-pcb-review/REPORT.md`：展示密集 QFP+SDRAM 双面布局、四层平面、蛇形等长弧/teardrops、零盘中孔，也暴露导入副本的原生 DRC 失败的重复过孔/平面间隔/netlist mismatch——参考板不是自动签核样板。


### 通用 PCB 实板实践入口（由四层板实测提炼，跨板复用）

- 通用规则：`docs/pcb-general-practices.md`（LAYER/ROUTE/VIA/POUR/SILK/ALIGN/CHANGE 规则与参数化边界）；布局/丝印质量硬断言与根因见 `docs/pcb-layout-quality-assertions.md`。
- 项目证据册（只作实例，不作通用阈值）：`docs/pcb-actual-routing-lessons-L120-L150.md`。
- 关键 API 口径：铺铜默认参数即可，**先 save 再 rebuild**；必须回读实际 poured/fills 非空，且实填≠网络连通（还需就近同网过孔/线并原生 DRC 0）。
- 关键丝印口径：Bottom 层天然镜像，源文字 mirror 设置按 EDA 实测（不能想当然）；Top 放装配后可见的引脚名/重要信息，Bottom 放标题版本/背面位号；板级文字常在 snapshot `strings[]` 而非 `texts[]`。
- 关键机检：完整 release `PASS` 必须同时带 `--snapshot <snapshot.json>` 与 `--layout-spec <spec.yaml> --placement-plan <plan.json> --pcb-file <PCB1.epcb2>`（或预计算 `--footprint-silk-report`）。gate 统一运行 policy+低层几何（含硬角）+viaPlacement/referenceSilk/padAxisAdvisory+layoutQualityChecks；输出 `releaseReady` 只有全部执行且通过才 true。缺 snapshot→硬FAIL `snapshotChecks`；缺 layout-spec→硬FAIL `layoutQualityChecks`；`--allow-partial` 仅开发 `PARTIAL, releaseReady=false`，绝不可当发布通过。**DRC0/geometry0/referenceSilk0 不等于丝印/布局可用**：`pcb-layout-quality-audit.py` 必查封装丝印↔他件焊盘/silk、文字墨迹bbox碰撞、默认字高≥1.0mm、逐脚接口标签、同面近位号、对称/目标尺寸/对齐组/等边孔距/GND每pad直达via/placementOrder+priorityClass；旧板实测279 errors。说明见 `docs/pcb-layout-quality-assertions.md`。


### L-179 布局/布线/修复优先级硬规则（用户2026-12-24明确要求）
- **初始摆放、初次布线、任何修复/重布/rip-up都必须按优先级执行**，不是只给候选排序或只写文档。摆放先用 `placementOrder/priorityClass`（mechanical_io → power_protection → core_mcu → clock → decoupling → indicator → interface_pullup → testpoint）；布线必须先最高优先关键网，再普通网。
- **USB/差分/关键接口/电源保护路径优先**：先把路径上阻碍它的低优先级网走线/过孔全部删除或移走，把 USB_DP/USB_DN（及必要 CC/VBUS）合法布通并固定，再按优先级布其他网；不得先让低优先级 GPIO/LED/测试点占住关键出口，再让 USB 在残骸里绕。修复同理：先 rip-up 低优先级占位者，不是降低间距/线宽或把关键网留最后。
- 布线计划必须记录 `routingOrder`/`routingPriorityClass`，关键网成功后锁定其线段/过孔；后续网失败时不得删除或穿越关键网，只能让低优先级网改道/换层。每轮修复后回读最终线序与优先级并报告是否遵循。
- 本轮教训：lead在 r2 上先保留38网、把USB_DP当最后1网补，是**本末倒置**；即使把USB放进随机顺序也未保证它最先且不受低优先级占位影响。正确做法是从空走线开始，USB-first，关键网锁定后依次布其余网。


### L-183 布局/丝印/优先级断言（用户2026-12-24要求）
- 通用断言入口 `pcb-layout-quality-audit.py`，已全部接入 release gate 的 `layoutQualityChecks`：LQ08 元件对齐组（任意 refs/axis/tol，铜焊盘包络中心）、LQ10 螺丝孔到相邻两边等距、LQ11 同 pin 数排针排母同轴、LQ12 摆放 placementOrder/priorityClass 不逆序、LQ14 routingOrder/routingPriorityClass 类别按序单调（类别非法/重复顺序即 FAIL）且 criticalNets 必须早于非关键网、LQ13 丝印与元件布置同阶段（workflow.silkCoDesignRequired + plan.workflow.silkCoDesign.stage/plan 引用）。
- 丝印必须在布置阶段一起设计并过 LQ01–LQ05；不得布线后才补。具体映射/错误码见 `docs/pcb-layout-quality-assertions.md` §6。


### L-194 通用断言与脚本沉淀（2026-12-24/25）
- **LQ16 板级丝印几何净空** 已并入通用 `scripts/audit/pcb-layout-quality-audit.py`：出板 `LQ16_BOARD_SILK_OUTSIDE_BOARD`、NPTH 重叠 `LQ16_BOARD_SILK_OVER_NPTH_HOLE`、opt-in 板边距 `LQ16_BOARD_SILK_TOO_CLOSE_TO_BOARD_EDGE`（UNO 0.10mm）为硬 ERROR；过孔 `LQ16_BOARD_SILK_OVER_VIA` 与同面器件 pin-hull/本体 `LQ16_BOARD_SILK_INSIDE_COMPONENT_BODY` 默认 WARNING，spec `silk.clearance.forbidViaOverlap/forbidComponentBodyOverlap: true` 可升 ERROR。UNO 现状为 0 ERROR +29 advisory（已由用户确认“当前可以”），新项目应优先 strict。仍不替代真实3D/1:1/DFM。
- **LQ15 user 分组覆盖**：class/entry 支持 `side/directionDeg/fontSizeMm`；Bottom TP用户组可1.0mm横排，Top组保持90°，TP位号在 `backsideAllowedRefs` 具名做Top镜像补偿。Bottom SMD层2参与LQ04。`pcb-footprint-silk-audit.py` 用 `actual_silk_layer/pad_exposed_on_side` 将库内嵌layerId3映射真实Top3/Bottom4并同面比较。
- **共享任意角倒角规划器**：`scripts/fix/pcb-route-chamfer-plan.py <geometry> <geometry-audit> <out-plan> [cap_mm]`（schema `pcb-route-chamfer-plan/v1`），支持90°/锐角、纯离线生成 replaced+added 计划；apply后必须重跑 geometry/DRC/re-pour。UNO `60-chamfer-plan.py` 已改为薄包装。旧 `24-chamfer-geometry.py` 的90°硬编码不再是通用入口。
- **工具缺口保持诚实**：本轮 `plan_silk_l194.py` 仍是带UNO手工槽位约束的项目脚本，不是通用自动排版器；§12其余制造/仿真/3D/导出缺口仍OPEN。测试：`test_pcb_route_chamfer_plan.py`、`test_pcb_footprint_silk_side.py`、`test_pcb_silk_assertions.py`（新增LQ16正反例）。
