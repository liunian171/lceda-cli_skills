# 原理图整体流程（需求 → 选型 → 绘制 → 完成报告 → 变更/ECO）

> 日期：2026-12-25 · 适用范围：所有原理图新建、重画、改版，以及 PCB 已开工后的原理图变更。  
> 配套：`docs/schematic-requirements-summary-template.md`、`docs/schematic-design-report-template.md`、`docs/schematic-eco-template.md`、`scripts/audit/pre-design-requirements-gate.py`、`scripts/audit/schematic-lifecycle-gate.py`。  
> 本文规定的是**流程与证据**，不是具体绘制规范；绘制/可读性硬约束仍见 `SKILL.md`、`AGENTS.md` 与 `docs/generic-schematic-format.md`。

## 0. 一页总览

```text
0  需求/要求概述（P0，先于任何原理图写操作）
    design/<project>/schematic-requirements-summary.md
      └─ pre-design-requirements-gate.py --stage schematic  (ok:true)
1  选型阶段（requirements → selection）
    requirements.json → selection.json（型号/料号/封装/引脚/BOM/理由/未决）
      └─ schema_validate.py + 跨文件一致性；unresolved[] 不得静默丢弃
2  绘制规划（selection → wiring-plan → page-plan → cluster-spec → apply JS）
    run_pipeline.py 离线生成；每簇一个 apply JS
      └─ schema_validate.py（其中任一阶段失败不得写 EDA）
3  真实 EDA 写入与验收
    session list → 活读 schematic-brief → snapshot 基线 → 单簇 apply
      → 重新 schematic-brief + netMap 逐键 diff + DRC + wire/graph/coincide/
        round-accept/preflight + renderRegion 目检
4  原理图完成报告（完成门禁）
    design/<project>/schematic-design-report.md
      └─ schematic-lifecycle-gate.py --kind report --file <report> --root .
5  之后发生任何变更 → ECO
    design/<project>/eco/ECO-xxx.md
      └─ schematic-lifecycle-gate.py --kind eco --mode plan ...  （开工前）
      → 改上游/重生成/必要时同步 PCB → 全验收
      └─ schematic-lifecycle-gate.py --kind eco --mode close ... （关闭前）
```

**关键边界：**

- 没有 requirements summary 且 schematic gate 未通过 → 不得做任何原理图写操作；
- 没有完成报告且报告门禁未通过 → 不得声称“原理图完成/可交付”；
- 没有 ECO（或 ECO 未通过）→ 不得做型号、位号、功能/拓扑/网表类修改；PCB 已开工时更不能只改一边；
- 门禁只检查文档结构、版本、确认状态与证据路径，**不证明技术正确**。技术正确性靠 DRC/网表/审计/实测与设计审查。
- 用户本轮明确点名要求的具体修改就是用户决策：直接记入 summary/ECO（来源=用户+日期+原文摘要）并重跑门禁，不再重复征询；只有用户未提出、需要用户取舍的新选择才问。

## 1. 开工前：要求概述（P0）

`design/<project>/schematic-requirements-summary.md` 是开工前单一事实源，必须包含 8 节（功能与使用场景；实现方式与系统框图；选型要求与约束；接口、电气与电源边界；关键器件、封装与可制造性；保护、热、EMC/ESD 边界；验证、交付与验收；未决问题、风险与用户确认），并逐项标 `FROZEN` / `AI 决定（非用户确认）` / `OPEN`。

```bash
python scripts/audit/pre-design-requirements-gate.py \
  --stage schematic --file design/<project>/schematic-requirements-summary.md \
  --out design/<project>/evidence/pre-design-schematic-gate.json
```

只有 `ok:true` 才允许进入选型/画图。此门只查结构与确认状态，不证明要求正确。

## 2. 选型阶段（requirements → selection）

### 2.1 它与 P0 的区别

| 文档/阶段 | 回答的问题 | 产物 |
|---|---|---|
| requirements summary（P0） | 要做什么、给谁用、选型要求和边界是什么 | 要求基线，冻结约束 |
| selection（本阶段） | 具体用哪些型号/料号/封装，为什么，引脚与 BOM 是什么 | `selection.json` + BOM 证据 |

P0 第 3 节只写“选型要求与约束”（关键参数、必须/偏好、供应链/成本/替代料、是否允许 AI 自选）；它不直接决定最终 LCSC/MPN/BOM。

### 2.2 输入、输出与执行

输入：已冻结的 requirements（`lceda-requirements-v1`）+ 器件目录 `scripts/design/catalog/parts.json`（或显式指定的目录/料号提示）。

```bash
python scripts/design/requirements_to_selection.py \
  --requirements design/<project>/requirements.json \
  --out design/<project>/selection.json
```

输出 `lceda-selection-v1` 必须包含：

- `components[]`：`ref / partKey / lcsc / mpn / name / value / role / reason / confidence / source / functionId / package / symbol / footprint / pins[]`；
- `bom[]`：与 components 一一对应，不能有未知 ref、重复 ref、数量不符；
- `nets[]`（如果 selection 已定义）与 `unresolved[]`、`assumptions[]`；
- 所有来源要可追溯（目录路径+sha256/数据手册/已有工程证据）。

选型规则：

1. **不得编造型号/LCSC/MPN/封装/引脚**；没有已确认证据的字段写 `null` 或进入 `unresolved[]`，不得落到假值；
2. 目录匹配失败、参数不支持、未知料号 → 必须出现在 `unresolved[]`，不能静默丢功能或换一个相近型号；
3. 显式料号/hint 不匹配时也是 unresolved，不得“自动替代”；
4. 若需求约束允许 AI 自选，选型文件要保留理由/置信度/证据来源；若不允许，超范围的自选必须回到用户确认；
5. 选型完成后跑 schema 校验与跨文件检查：`requirements.id == selection.requirementsId`，BOM/components、nets 与 selection/wiring 一致；校验通过不等于技术正确，关键器件数据手册/额定值仍要核对并写证据；
6. 已冻结/待验证项标 `OPEN`，不得把“目录里有”当成“参数合格”。

### 2.3 选型完成后的检查

- 型号、封装、引脚号/顺序/方向与符号库一致；
- 电源轨/耐压/电流/精度/温度等关键约束是否被选型满足（缺证据的写 OPEN）；
- 保护/热/EMC/成本/可替代料是否符合 requirements；
- BOM 与原理图同一版本；
- 有变更时回到第 4 节的 ECO，不直接改 selection 了事。

> 当前实现的边界：`requirements_to_selection.py` 是从 UNO R3 证据抽取的确定性目录匹配器，目录只有已验证的部分器件；它不是能自动搜索/评估任意新器件的选型器。目录不足时正确结果是 unresolved + 人工/用户补证据，而不是猜。

## 3. 绘制与真实 EDA 验收（简版）

按 `SKILL.md` 原理图模式与 `docs/generic-schematic-format.md`：

1. `schema_validate.py` 校验 requirements/selection/connections/wiring-plan/page-plan/cluster-spec 的字段与跨文件一致性；
2. 写前 `lceda-pro session list`、空读 `schematic-brief.js` + `snapshot.js` 基线；
3. 单簇 apply，写前说明改动；默认副本，用户明确要求直接改实际工程时直接改并写前备份；
4. 写后重读 `schematic-brief`、逐键 diff `netMap`、`wire-audit`、`wire-graph-audit`、`check-coincide`、`round-accept`、`preflight`、`renderRegion` 目检、原生 DRC；
5. 不允许把 `invoke ok:true`、`DRC 0`、计数相等当作全部合格；
6. 回写 `docs/log.md`、`docs/pending-flows.md`、`docs/execution-plan.md`、`docs/build-journal-*.md`、`docs/cli-playbook.md`。

### 3.1 绘制过程中的合规保障（AI 如何执行）

不靠 AI 记住规则，而靠“规范可核对输入 → 写前预检 → 生成器断言 → 写后独立审计 → 失败回滚”：

1. **写前**：确认 `schematic-requirements-summary.md` 已确认识别并过 gate；`selection.json` 已通过 schema/跨文件校验（型号/LCSC/封装/引脚不编造）；本次变更（型号/位号/功能/拓扑）先建 ECO 并通过 `--mode plan`；活读 `schematic-brief` 与 `snapshot` 基线；`schema_validate.py` 校验全部文档；一次只改一簇/一个授权范围；写前备份。
2. **写中**：只能由已校验的 selection/wiring-plan/cluster-spec 生成 apply JS；生成器在落盘前断言（5 栅格、正交、连线组语义/连通、netflag 方向与单脚直连、电容极性、内部短接 canonical/NC、标签净空、默认字号、折线理由、器件/符号/文字不越界等；任一失败 `errors[]` 非空即中止，不 create/save）；整簇重生成优先，只有零网表风险的小改才允许增量补丁；不混合多个未授权修改。
3. **写后（同轮强制）**：重新 `schematic-brief` 所有页；DRC；`netMap` 逐键 diff（不能只比连接数/网络数）；`wire-audit`/`wire-graph-audit`/`check-coincide`/`round-accept`/`preflight`/`renderRegion`；多页/标题栏/重开一致性；与 pre 基线对比；任何一项失败先回滚/修正再重验，不继续下一簇、不宣称完成。
4. **收尾**：全部页面和硬项有证据才写完成报告并通过 `--kind report`；之后变更走 ECO；未验证/EST/OPEN 保留。`invoke ok:true`、DRC0、计数相同、单层审计通过均不等于完成。
5. **无法保证的部分**：工具未覆盖的电气/EMI/热/样机/制造项写 OPEN，不编造；需要人工/渲染审查的留给审查并有记录；规则缺口回写共享断言/脚本/测试，不靠口头承诺。详见 `SKILL.md` 原理图模式与 AGENTS 约束。

## 4. 原理图完成报告（强制收尾）

> 模板：`docs/schematic-design-report-template.md`；门禁：`scripts/audit/schematic-lifecycle-gate.py --kind report`。

**何时写**：原理图已完成验收并准备宣称“原理图完成/可交 PCB/可交付”之前。报告不是画前 summary，而是**事后设计说明+证据索引**。

必须覆盖（至少这些章节，章节名可由模板扩展但需包含关键词）：

1. 概要、版本与交付范围；
2. 功能架构与设计意图（电源树/信号路径/模块划分/接口）；
3. 电源、保护与热边界（实际约束、值、未验证项）；
4. 接口、引脚分配与关键网络（含 NC/保留脚/测试点）；
5. 选型与 BOM（关键料号/理由/替代料/未决）；
6. 验收证据与结果（文件路径、命令、真实读回值：netMap、DRC、审计、渲染）；
7. 变更、未验证项与上电注意；
8. 交付结论与遗留事项（明确不能声称完成的部分）。

报告 front matter 必须有：`schema: lceda-schematic-design-report/v1`、`stage: schematic`、`project`、`version`、`date`、`status: complete`、`requirements_summary`（路径）、`requirements_version`、`prepared_by`、`verified_by`、`evidence_types`（至少含 netmap、drc、render）、`evidence[]` 真实文件路径。

```bash
python scripts/audit/schematic-lifecycle-gate.py --kind report \
  --file design/<project>/schematic-design-report.md --root . \
  --out design/<project>/evidence/schematic-design-report-gate.json
```

门禁检查：front matter/schema/date/status/确认人/版本、必需章节非空、无模板占位符、evidence 列表非空且文件存在、evidence_types 覆盖 netmap/drc/render。门禁只查文档结构与证据存在，**不替代**工程审查/实测。

## 5. 变更/ECO（含 PCB 已开工）

> 模板：`docs/schematic-eco-template.md`；门禁：`scripts/audit/schematic-lifecycle-gate.py --kind eco`。

### 5.1 触发条件（任一成立必须开 ECO）

- 换元件型号/料号/值（LCSC/MPN/value/role/reason 变化）；
- 改位号（Designator/ref）或位号分配规则；
- 改电路功能/拓扑/网络成员/引脚映射/保护/电源轨；
- 改符号、封装、引脚号/方向，或与器件相关的封装/装配；
- PCB 已开始后，任何会影响网表、封装、BOM、位号、布局/布线的原理图改动；
- 用户提出“改一下这个器件/位号/功能”的具体指令（指令本身是确认，但仍须开 ECO 留痕并验证）。

不改变设计数据的纯注释/纯文档修正可走普通修订记录（不改 summary 版本），但必须明确说明 `affects` 不含 selection/schematic/pcb 并附理由。

### 5.2 分类

`change_class` 取：`function`、`topology`、`part`、`ref`、`note`（纯注释/文档）、`other`。

### 5.3 标准步骤

1. **先开 ECO（draft → approved）**：记录用户原文、变更原因、before/after、影响对象、PCB 是否已开始、版本。
2. 用户确认/用户已有明确指令 → `confirmed_by` 填真实来源（用户/上游）；AI 自主范围只能记为授权代定，不得伪装用户确认。
3. **更新要求基线**：如功能/约束/验收变了，更新 `schematic-requirements-summary.md`、升 version、重跑 schematic gate；若只是选型/位号在已冻结约束内变化，也更新 `selection.json` 的版本并保留旧版证据。`requirements_before/after` 记录实际版本。
4. **重跑离线链**：requirements → selection → wiring-plan → page-plan → cluster-spec → apply JS；不要手工只改某一步而不同步。
5. **真实 EDA 改动**：写前备份/snapshot；整簇重生成优先，增量 patch 仅限零网表风险的小改；写后回读 `netMap` 逐键 diff、DRC、审计、渲染。
6. **PCB 已开工时同步处理**（见 5.4）。
7. **更新报告/文档**：受影响的设计报告/README、BOM、policy/placement、`docs/log.md`、未验证项。
8. **验证通过后关闭 ECO**：`status: verified/closed`、`verification_result: pass`、填 `evidence_types`/`evidence[]` 真实文件，跑 `--mode close`。

```bash
# 开工前（approved / in progress）
python scripts/audit/schematic-lifecycle-gate.py --kind eco --mode plan \
  --file design/<project>/eco/ECO-001.md --root .

# 全部验证完成后关闭
python scripts/audit/schematic-lifecycle-gate.py --kind eco --mode close \
  --file design/<project>/eco/ECO-001.md --root . \
  --out design/<project>/evidence/ECO-001-close.json
```

### 5.4 PCB 已开工后的影响矩阵（重点）

PCB 是原理图的下游实现：**改原理图 ≠ 只改原理图**。此时 ECO 的 `pcb_started: true`，`function/topology/part/ref` 类变更的 `affects` 必须包含 `pcb`（门禁 `PCB_IMPACT_NOT_DECLARED` 会拒绝），并且必须做：

| 变更 | 原理图侧 | PCB 侧必须检查/处理 |
|---|---|---|
| 型号/料号/值 | selection components/BOM/role/reason；符号/引脚/封装；重新生成相关簇；netMap 差异 | 封装 footprint/pin 映射、焊盘与网络；已放置器件是否换库/换 footprint；受影响走线/过孔/铺铜；新增或变更的封装丝印/位号；BOM/坐标；全量 DRC/几何/policy/布局质量/release gate |
| 位号（Designator/ref） | selection/wiring-plan/cluster spec/生成脚本/报告/BOM | PCB 位号、丝印/装配号、坐标/BOM 一致性；若仅改装配标识不改铜但改坐标表必须验证；门禁要求 pcb 影响声明与 release gate 证据 |
| 功能/拓扑/网表 | requirements 升版、selection.nets/wiring-plan/page-plan/cluster、测试点/NC | 重新同步/导入网表或重建受影响簇；先撤/改受影响走线与扇出，检查关键网优先级；重新布线/铺铜/缝合；DRC、几何、policy、via/silk/layout-quality、release gate |
| 引脚映射/封装符号 | 引脚号/方向/封装证据、wiring/簇、渲染 | 封装焊盘网络、极性/1脚、装配方向、散热/禁布、钢网/坐标；整板重新审计 |
| 纯注释/不动物料连接 | 可只改文档/报告 | 若确认铜/网表/BOM 都不变，ECO 中写 `pcb_no_impact_reason`，affects 不含 pcb；仍需证明不是功能/型号变化 |

PCB 已开工时的最小闭环：

1. 暂停对受影响 PCB 区域的写入（避免并发）；分别备份实际原理图和 PCB；
2. 在 ECO 中把 `pcb_started: true`、`affects` 含 `pcb`、`pcb_impact` 逐项写清；
3. 先改上游/原理图并完成原理图验收；
4. 在实际 PCB 做必要同步：更新/替换器件、网表、受影响走线/孔/铺铜；按布线优先级从空/最小必要范围开始，不保留与新网表矛盾的旧铜；
5. 重新回读原理图与 PCB 的 netlist/BOM/位号一致性；跑 PCB 原生 DRC、geometry、routing policy、layout quality/release gate；
6. `evidence_types` 至少含 `netmap`、`drc`、`pcb-drc`、`pcb-release-gate`（若变更影响 PCB）；把证据路径写真实；
7. 更新 PCB 的 requirements/policy/placement/silk 文档、README、log；全部通过才 `--mode close`。

### 5.5 回滚

每个 ECO 必须写备份路径/旧版本证据与回滚方式。若 PCB 修改失败或验收不通过，先回滚受影响部分（以备份/旧 geometry/旧网表为准），不得把半同步状态留在实际工程；回滚也要记录结果与剩余差异。ECO 未关闭前不能把状态写成“已完成”。

## 6. 当前项目提示

- UNO R3 当前有 `pcb-requirements-summary.md`，但**没有 `schematic-requirements-summary.md`**；原理图若要改版/重画，按 P0 先补原理图 summary 并过门禁。
- UNO R3 当前实际 PCB 状态以 `design/uno-r3-pcb/README.md` L-193 与 `handoff-2026-12-24.md` 为准；PCB 已开工，因此今后任何原理图功能/型号/位号变更都必须按 5.4 同步 PCB，不能只改原理图或只改 PCB。

## 7. 门禁能力与边界

`schematic-lifecycle-gate.py` 检查：文档 schema/front matter、章节齐全且非空、无占位符、状态/确认来源、版本字段、evidence 文件存在、evidence_types 覆盖关键类别、PCB 已开工时的影响声明与关闭证据。它不能替代：技术正确性、数据手册核对、实际 EDA 回读/DRC/渲染、独立审查与用户最终确认。
