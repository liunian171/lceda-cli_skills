# 第三方 ref 吸收台账

> 用途：登记 `ref/` 下 14 个第三方仓库中**值得吸收的能力**，以及每条能力落到本仓库哪个文件、当前状态、许可证约束。
> ref 位置：`d:\666WorkSpace\LCEDA_WorkSpace\H750驱动板\ref\`（`--depth 1` 浅克隆，已被 `.gitignore` 排除，不随本仓库推送；换机器需重新 clone）
> 建立日期：2026-12-26
> 吸收原则：**取规则表与断言器，弃流程叙事**。规则正文一律中文重写并标注 `source`，不拷贝第三方原文与脚本。

---

## 0 状态图例

| 状态 | 含义 |
|---|---|
| 待定 | 已登记，未排期 |
| 进行 | 已在做，已有产出文件 |
| 已吸收 | 五件套齐全（正文 + yaml + 断言器 + 双态夹具 + 门禁接线），单测绿 |
| 不吸收 | 与本仓库纪律冲突或无执行价值，已在 §5 注明理由 |

---

## 1 现状基线（先看清已有什么，避免重复造）

原理图侧**不是没有规则**，而是规则散落在脚本 docstring 里、没有单一事实源。已存在：

| 已有件 | 位置 | 现状 |
|---|---|---|
| 落盘后几何审计 13 条 | `scripts/audit/schematic-page-rules-audit.py` | 有稳定 ID：`GRID_OFF_5` / `SEG_ZERO` / `SEG_DIAG` / `CAP_NOT_VERTICAL` / `CAP_POLARITY_INVERTED` / `SINGLE_PIN_FLAG_FOLDED|_DIAG|_SHORT` / `FLAG_BODY_OVERLAPS_WIRE` / `LABEL_OVER_PIN` / `CAP_GND_FLAG_NOT_SHARED|NOT_CENTERED` / `DECOUPLING_CAP_TOO_FAR` / `WIRE_CROSSES_BODY` / `LOCAL_NET_NOT_SHARED_TREE` / `POWER_NET_USES_NAME_LABEL`；输入 `schematic-brief.json`；退出码 0/1；`--strict` 把 warn 当 error |
| 生成期断言 | `scripts/lib/preflight.js` + `preflight.test.cjs` | 输入簇规格，写前拦截 |
| 生命周期门禁 | `scripts/audit/schematic-lifecycle-gate.py` | 收尾判定 |
| PCB 侧规则五件套 | `docs/pcb-placement-rules.md` + `rules/pcb-placement-rules.yaml` + `scripts/lib/pcb_rules_to_json.py` + `preflight.js` + `tests/test_pcb_placement_rules.py` | **完整闭环** |

真正的缺口（本次吸收要补的，共 4 项）：

1. **无 `rules/sch-rules.yaml` 单一事实源**：13 条编号只活在 Python docstring 与 AGENTS.md 正文里，机器无法遍历、无法统计违规数趋势。
2. **无 `docs/sch-rules.md` 正文**：反例与“为什么”没有独立载体，规则改了难追溯。
3. **无 waiver 权限分级**：PCB 侧有 `waiver_permissions: none/user_only/user_required/ai_allowed_with_evidence/warn_only`，原理图侧没有，导致哪条能放宽全靠临场判断。
4. **覆盖面只到“几何”**：缺图框/标题栏禁布区、分区框与标题规范、排布节距、线色线宽语义、属性可见性（对 `ATTRMATCHCODE`）、可制造性（测试点/闲置脚/版本追溯）。

因此本次不是“从零建规则层”，而是**把已有 13 条规则收编成 yaml + 正文，再用 ref 的规则补 4 类空白**。

---

## 2 优先级总表

| P | ref | 许可证 | 核心可吸收能力 | 目标落点 | 状态 |
|---|---|---|---|---|---|
| P0 | （本项目自身） | — | 现有 16 条审计规则收编为机读表 | `rules/sch-rules.yaml` + `docs/sch-rules.md` | 已吸收 |
| P0 | lceda-layout-skill | **无 LICENSE** | SCH-* 原理图量化规则（图框/禁布区/分区框/栅格/节距/线色线宽/符号朝向） | 补进 `docs/sch-rules.md` + `rules/sch-rules.yaml` | 进行 |
| P0 | lceda-pitfall-guard | MIT | 44 条硬坑规则库；netlist 断言输入契约；干净/缺陷双态夹具做法 | 并入 `sch-rules.yaml` 与 `preflight.js`；`tests/fixtures/sch_rules/` | 待定 |
| P0 | assertboard | MIT | 140 类断言目录（`assertion-catalog-140.md`）、PASS/FAIL/UNVERIFIABLE 三态 | 能力对照表，只补差集 | 待定 |
| P1 | lceda-agent-toolbox | MIT | 规则表 `drc_rules.default.yaml` + 离线 `--validate` 干跑 + 硬底线钳位 + 三态退出码 | `rules/` 校验机制、`scripts/audit/` 退出码约定 | 待定 |
| P1 | Iceda-schematic-check-skill | Apache-2.0 | `rules.json` 11 类可制造/可维修检查项（测试点、地网络、防反接、版本追溯） | `sch-rules.yaml` 新增 `SCH-MFG-*` 命名空间 | 待定 |
| P1 | eprj3-doctor | MIT | `examples/declarative-acceptance/` 声明式验收写法 | waiver / 断言表达参考 | 待定 |
| P1 | eda-diff-mcp | **无 LICENSE** | 器件级/网络级/叠层级 diff 输出字段，高风险变更分类 | 增强 `scripts/audit/diff-nets.py` 报告字段 | 待定 |
| P2 | boardproof-agent | Apache-2.0 | L1–L8 分层签核模型、`--profile` 降额档位 | `pcb-release-gate.py` 分层参考 | 待定 |
| P2 | pinpact | Apache-2.0 | 引脚契约规则与案例（软硬件引脚一致性） | 后续固件联调阶段 | 待定 |
| P2 | chip2lib | MIT | 每芯片 `rules/<型号>.md + .yaml` 双文件建库范式 | 选型/建库阶段，DRV8874、AON7403 可直接套 | 待定 |
| P2 | agent-eda-flow | MIT | `vendor/easyeda-eprj3`、`vendor/easyeda-format` 两个官方 skill 副本 | 对照现有 CLI 用法 | 待定 |
| P2 | easyboard | Apache-2.0 | `skills/easyboard-schematic` 的 skill 组织方式 | 仅参考组织方式 | 待定 |
| P2 | jlc-bom-pilot | MIT | 立创现货驱动的缺货平替与 BOM 降本 | `scripts/sourcing/` 参考 | 待定 |
| P2 | JLCEDA-SIPI | **无 LICENSE** | SI/差分通道检查项 | 暂不吸收 | 不吸收 |

---

## 3 逐条明细

### 3.1 lceda-layout-skill（P0，无 LICENSE）

可吸收资产：

| 文件 | 内容 | 处理方式 |
|---|---|---|
| `<ref>/lceda-layout-skill/skills/lceda-sch-rules/SKILL.md` | 6 个命名空间 `SCH-SH/BX/PL/WR/NF/LB` 的量化参数表（图框 1169×827、标题栏禁布区 `X∈[460,1160] Y∈[10,190]`、分区框 `#4A7EBB` SHORT_DASH、电源线 `#D90000` 宽 2、栅格 5/10、并联节距 35–45） | **全部中文重写**进 `docs/sch-rules.md`，不改数值，`source` 标注灵感来源 |
| 同上 `scripts/check_sch_rules.py` | 对 `.esch2` 做离线体检 | **不拷贝**。能力合并进已有的 `scripts/audit/schematic-page-rules-audit.py`（同为吃 brief 的落盘后审计），不新建并行审计器；其读 `.esch2` 的做法违反 SKILL.md L133 |
| `<ref>/lceda-layout-skill/references/motor_bms.md`、`power_topologies.md` | 电机驱动/电源拓扑的工程规则 | 重写为 `docs/domain-motor-drive.md` 供 H750 驱动板复用 |
| `<ref>/lceda-layout-skill/cases/case1_dual_foc_6layer/expected/*_layout_criteria.json` | 按器件型号量化的布局判据（drv8313 / tps54302） | 借鉴**判据格式**，为 DRV8874 自建一份 |

实施顺序：先 `SCH-SH/BX/PL`（几何，解 P1 页 18 处几何错误）→ 再 `SCH-NF/LB`（悬空引脚/贴脚挂符）→ 再 `SCH-WR`（正交、最小直出 10、T 型优先、跨区必须 NetPort）。

许可证约束：仓库无 LICENSE 文件，默认保留全部版权。**只允许重写表达与数值参数，不得复制原文段落或脚本代码**。

### 3.2 lceda-pitfall-guard（P0，MIT）

| 文件 | 内容 | 处理方式 |
|---|---|---|
| `<ref>/lceda-pitfall-guard/references/pitfalls.md` | 44 条硬坑，A 网络旗标 / B 引脚器件 / C 文本排版 / D 网表核对 / E PCB 坐标 / F 布线 / G 覆铜安装孔 / H Gerber / I 工程流程 | A–D 并入 `sch-rules.yaml`；E–H 对照现有 `preflight.js` 与 pcb 规则补差集；I 改写进 SKILL.md 的执行纪律 |
| `<ref>/lceda-pitfall-guard/references/netlist-format.md` | 三个断言器的 JSON 输入契约 | 借鉴字段命名，保持与本仓库 `schematic-brief.json` 的 `netMap` 兼容，不另立格式 |
| `<ref>/lceda-pitfall-guard/tests/fixtures/case*/`（clean / dirty 成对） | 6 项双态夹具与 `run_all.py` | 直接采用**该测试结构**，新建 `tests/fixtures/sch_rules/{clean,defect}/` |

必须吸收的两条硬规则：
1. **期望表来自数据手册 + 立创商城，不能从网表反推**（同源比对会假通过）。
2. **每轮改板违规数必须单调下降，上升即回滚本轮改动**。

### 3.3 assertboard（P0，MIT）

| 文件 | 内容 | 处理方式 |
|---|---|---|
| `<ref>/assertboard/skill/assertboard/references/assertion-catalog-140.md` | 140 类电气断言目录 | 做**能力对照表**：逐条标注「本仓库已覆盖 / 部分覆盖 / 缺」，只对“缺”排期，不整套引入 |
| 同仓库 README「现行基线」表 | PASS / FAIL / UNVERIFIABLE + 投板结论 NO_GO + 可判定率 | 三态语义并入报告模板：本仓库现有 `OPEN` 与 `UNVERIFIABLE` 对齐，`ok:true` 不得替代 |

价值点：这是唯一给出“断言目录 + 缺陷态案例 + 可判定率”三项同现的仓库，适合当**覆盖面标尺**，不适合当代码来源。

### 3.4 lceda-agent-toolbox（P1，MIT）

| 文件 | 内容 | 处理方式 |
|---|---|---|
| `<ref>/lceda-agent-toolbox/rules/drc_rules.default.yaml` | 规则表 + 5 向硬底线钳位（`RULE_FLOOR_CLAMPED`）+ `--strict-config` 退码 12 | 吸收「规则草案离线 `--validate` 干跑」与「硬底线不可被用户规则放宽」两个机制，接入现有 `scripts/lib/pcb_rules_to_json.py` 旁路 |
| `<ref>/lceda-agent-toolbox/scripts/drc_rules_engine.py` | 规则解析与钳位 | 只读参考实现，代码自行编写 |
| `<ref>/lceda-agent-toolbox/skills/04-datasheet-pin/SKILL.md` | 手册查引脚流程 | 建库阶段参考 |

### 3.5 Iceda-schematic-check-skill（P1，Apache-2.0）

`<ref>/Iceda-schematic-check-skill/rules.json` 提供 11 类检查项，其中 4 类本仓库尚无对应规则：维修测试点、电源隔离点、闲置引脚标记、版本变更记录。建议在 `sch-rules.yaml` 开 `SCH-MFG-*` 命名空间承接，`check_type: guidance` 的条目按 warning 处理，不阻断。

### 3.6 eprj3-doctor（P1，MIT）

`<ref>/eprj3-doctor/examples/declarative-acceptance/` 把设计意图写成可执行断言，配语义基线做改版回归。用途单一：**参考断言的书写格式**（如何把“这个网必须有 2 个去耦电容”写成可判定语句），不引入其 180 MB 的工程体系。

### 3.7 eda-diff-mcp（P1，无 LICENSE）

`diff_projects` 输出器件增删改 / 网络变化 / 层变化 / 属性变更四类，`check_high_risk` 标记电源网络断裂、去耦删除、关键器件消失。用途：给现有 `scripts/audit/diff-nets.py` **补报告字段与风险分级**，使其能直接产出 ECO 报告。无 LICENSE，只看字段设计，不引用实现。

### 3.8 boardproof-agent（P2，Apache-2.0）

L1 ERC/DRC → L2 ngspice → L3 降额 → L4 爬电 → L5 I²R → L6 变异自证 → L8 追溯证书 的分层模型，配 `--profile desktop|strict`。对 H750 驱动板的大电流回路有用的是 **L5 走线 I²R** 与 **L4 爬电**，建议在 `pcb-release-gate.py` 增加这两层时参考其判据阈值。

### 3.9 pinpact（P2，Apache-2.0）

`rules/` + `cases/` 做软硬件引脚一致性核对（引脚脱钩、strapping 误用）。本仓库当前止于硬件；等 H750 固件侧开工时再吸收。

### 3.10 chip2lib（P2，MIT）

`rules/<型号>.md + <型号>.yaml` 双文件范式（2n7002、ams1117-3.3、stm32f103 等 10 余款已在库）。对本项目直接可用的是该**格式**：为 DRV8874、AON7403、SS12D07VG6 各写一份 md+yaml，把手册引脚、耐压、限值固定下来，避免再次出现“复用别板器件未核对参数”的问题。

### 3.11 agent-eda-flow（P2，MIT）

内部 `vendor/easyeda-eprj3/SKILL.md`、`vendor/easyeda-format/SKILL.md` 是官方 skill 的副本，可作本仓库 CLI 用法的**交叉校验源**。其主 skill 的六阶段流程与 `pinmux-check` / `sch-audit --require-panel` 命令仅作思路参考。

### 3.12 easyboard（P2，Apache-2.0）

`skills/` 下 schematic / layout / route 三分离的组织方式可参考；其“一句话出整板”的主线与本仓库验收优先原则冲突，不吸收。

### 3.13 jlc-bom-pilot（P2，MIT）

`skills/jlc-bom-pilot/SKILL.md` 处理缺货平替与 BOM 降本。归入选型阶段（`scripts/sourcing/`），优先级低于规则层。

### 3.14 JLCEDA-SIPI（不吸收）

无 LICENSE、无 SKILL.md，仅 README + `TARGET_ACCEPTANCE.md` 与 src 骨架，无可执行校验器。SI 需求后续另找来源。

---

## 4 吸收执行标准（五件套）

每吸收一条能力，必须同时产出以下五项，缺一不算“已吸收”：

| # | 产出 | 约束 |
|---|---|---|
| 1 | `docs/sch-rules.md`（或并入现有正文） | 每条带稳定 ID，格式 `SCH-<组>-<两位序号>`；含量化参数与反例 |
| 2 | `rules/sch-rules.yaml` | 沿用现有 `version / kind / priority_order / waiver_permissions` 字段；每条带 `source`（ref 名 + 规则 ID）与 `severity` |
| 3 | 扩展 `scripts/audit/schematic-page-rules-audit.py` | 不新建并行审计器；新增规则以独立函数 + 规则 ID 常量接入，输入仍只吃 `schematic-brief.json`（含 `detail:true` 的 `wireGroups`），不解析 `.esch2`；输出 JSON + 人类可读摘要 |
| 4 | `tests/fixtures/sch_rules/{clean,defect}/` + `tests/test_sch_rules_audit.py` | 每条断言必有干净/缺陷一对夹具，缺陷夹具必须真的被检出；同时补 13 条存量规则的夹具（当前无） |
| 5 | 门禁接线 | 挂到现有 `scripts/audit/schematic-lifecycle-gate.py`，不新增流程分支 |

命名空间规划：

| 命名空间 | 覆盖 | 来源 |
|---|---|---|
| `SCH-SH` | 页、图框、安全区、标题栏禁布区 | lceda-layout-skill |
| `SCH-BX` | 分区框、模块标题 | lceda-layout-skill |
| `SCH-PL` | 栅格、流向、器件排布节距 | lceda-layout-skill |
| `SCH-WR` | 导线正交、最小直出、节点、跨区 | lceda-layout-skill + pitfall-guard |
| `SCH-NF` | 网络符号、端口、地符号、旗标 | lceda-layout-skill + pitfall-guard A 组 |
| `SCH-LB` | 标签内容与净空 | lceda-layout-skill |
| `SCH-AT` | 属性可见性与匹配码 | 本项目自建（对 ATTRMATCHCODE） |
| `SCH-MFG` | 可制造/可维修（测试点、隔离点、闲置脚、版本追溯） | Iceda-schematic-check-skill |

---

## 5 明确不吸收（及理由）

| 内容 | 来源 | 理由 |
|---|---|---|
| “每 Phase 必须暂停等用户确认” | lceda-layout-skill | 与 SKILL.md L19 执行纪律冲突，已决议只采用其工程规则 |
| “一句话需求 → 整板”主线 | easyboard / agent-eda-flow / 各 wishboard 类 | 与本仓库“先证据后写入、验收不过不算完成”冲突 |
| 直接拷贝第三方脚本 | 全部 | 三个仓库无 LICENSE；其余即便 MIT/Apache 也统一走重写，避免混入外部风格与依赖 |
| 180 MB 级工程体系（eprj3-doctor、easyboard 全套） | eprj3-doctor / easyboard | 只取单点能力，不引入其运行框架 |
| 自带自动布局/自动布线推荐 | 多数全流程仓库 | 本仓库已有明确路由策略，不引入外部策略 |

---

## 6 许可证登记

| ref | 许可证 | 可否改写 | 可否拷代码 |
|---|---|---|---|
| lceda-layout-skill | 无 LICENSE | 需谨慎（仅重写表达） | 否 |
| eda-diff-mcp | 无 LICENSE | 仅看字段设计 | 否 |
| JLCEDA-SIPI | 无 LICENSE | 不使用 | 否 |
| lceda-pitfall-guard | MIT | 可 | 建议仍重写 |
| assertboard | MIT | 可 | 建议仍重写 |
| lceda-agent-toolbox | MIT | 可 | 建议仍重写 |
| eprj3-doctor | MIT | 可 | 建议仍重写 |
| chip2lib | MIT | 可 | 建议仍重写 |
| agent-eda-flow | MIT | 可 | 建议仍重写 |
| jlc-bom-pilot | MIT | 可 | 建议仍重写 |
| Iceda-schematic-check-skill | Apache-2.0 | 可，需保留 NOTICE | 需保留版权声明 |
| boardproof-agent | Apache-2.0 | 可，需保留 NOTICE | 需保留版权声明 |
| easyboard | Apache-2.0 | 可，需保留 NOTICE | 需保留版权声明 |
| pinpact | Apache-2.0 | 可，需保留 NOTICE | 需保留版权声明 |

统一策略：**一律中文重写正文，`source` 字段标注 ref 名与规则 ID**；不 import 第三方代码、不复制其脚本文件。

---

## 7 变更记录

| 日期 | 动作 | 结果 |
|---|---|---|
| 2026-12-26 | 建立台账，登记 14 个 ref 与优先级 | 13 条待吸收，1 条不吸收 |
| 2026-12-26 | 补 §1 现状基线：发现已有 `schematic-page-rules-audit.py` 13 条规则，修正原“原理图侧无规则层”的判断 | 缺口重定义为 4 项：无 yaml 事实源、无正文、无 waiver 分级、覆盖面只到几何 |
| 2026-12-26 | 收编 `SCH-SH-01~06` 为可执行资产：`scripts/audit/sch-frame-check.py` + `tests/fixtures/sch_frame/{clean,defect}.json` + `tests/test_sch_frame_check.py`（19 例） | lceda-layout-skill 状态 → 进行（仅 SCH-SH 子集，SCH-BX 因 brief 无 RECT 图元暂不可机检） |
| 2026-12-26 | 建立规则单一事实源：`rules/sch-rules.yaml`（22 条）+ `docs/sch-rules.md`（正文）+ `tests/test_sch_rules_table.py`（14 例交叉校验） | 自查发现既有脚本实为 **16 个**独立 ID 而非 13（docstring 把 `SINGLE_PIN_FLAG_*` 与 `CAP_GND_FLAG_*` 分行合并计数）；13→16 已在两处修正 |
