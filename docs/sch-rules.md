# 原理图规则规范（SCH-*）

> 机读规则表：[`rules/sch-rules.yaml`](../rules/sch-rules.yaml)（单一事实源）
> 本文件是**正文**：说明每条规则为什么存在、量化参数、反例、豁免权限。
> 两者必须同步修改；`tests/test_sch_rules_table.py` 会交叉校验本文件提到的规则 ID 与两个审计脚本内置的 ID 完全一致。
>
> 版本：v1（2026-12-26）｜覆盖 22 条规则｜坐标系：`0.01 inch`，Y 轴向上为正，图框 `1170 × 825`（实测，非 ref 的 1169×827）

---

## 0 规则分层与执行位置

原理图的规则分三层执行，缺一层就会出现"写的时候没错、落盘之后错"或反之：

| 层 | 执行者 | 时机 | 输入 | 本文件覆盖 |
|---|---|---|---|---|
| 生成期断言 | `scripts/lib/preflight.js` | 写前，未落盘即中止 | 簇规格 `cluster-spec` | 否（见 `docs/generic-schematic-format.md`） |
| 落盘后几何审计 | `scripts/audit/schematic-page-rules-audit.py` | 写后，读活工程摘要 | `schematic-brief --detail` | **SCH-GRID / SCH-WR / SCH-NF / SCH-CAP / SCH-LB** |
| 页级/框级审计 | `scripts/audit/sch-frame-check.py` | 写后，读活工程摘要 | `schematic-brief --detail` | **SCH-SH** |
| 过程门禁 | `scripts/audit/schematic-lifecycle-gate.py` | 收尾 | 报告文档 | 否（结构门禁，不判电气） |

**准确性顺序不变**：活 API 结构化摘要 > 源 LINE / 专项脚本 > 历史快照 > 直接解析 `.esch2`。任何断言都不得绕过活 API 去读源文件当现状。

---

## 1 编号体系

| 分组 | 含义 | 编号形态 |
|---|---|---|
| `SCH-SH` | 页面、图框、安全区、标题栏、页密度 | 新式：`SCH-SH-01` |
| `SCH-GRID` | 栅格对齐 | 旧式：`GRID_OFF_5` |
| `SCH-WR` | 导线：正交、零长、穿体、局部网树 | 旧式：`SEG_DIAG` 等 |
| `SCH-NF` | 网络旗标：单脚直连、朝向、电源网符号 | 旧式：`FLAG_BODY_OVERLAPS_WIRE` 等 |
| `SCH-CAP` | 电容：朝向、极性、地旗标共用、去耦距离 | 旧式：`CAP_*` / `DECOUPLING_CAP_TOO_FAR` |
| `SCH-LB` | 标签：压引脚 | 旧式：`LABEL_OVER_PIN` |
| `SCH-DRC` | EDA 原生 DRC 白名单化 | 新式：`SCH-DRC-01` |

**旧式 ID 不重命名**。它们已被脚本输出、历史 evidence、日志和报告引用，改名会让所有历史证据失去可比性。新规则一律采用 `SCH-<组>-<两位序号>`。`group` 字段负责把两种形态归到同一分组下统计。

---

## 2 严重度与豁免权限

三个级别，与脚本输出一致（小写）：

| severity | 含义 | 退出码影响 |
|---|---|---|
| `error` | 违反即不合格，必须修 | `--strict` 与否都返回 1 |
| `warn` | 需人工判断，可带证据豁免 | 仅 `--strict` 时返回 1 |
| `info` | 仅提示，不阻断 | 不影响退出码 |

豁免权限沿用 PCB 侧 `rules/pcb-placement-rules.yaml` 的五档命名：

| waiver | 谁能放宽 |
|---|---|
| `none` | 谁都不能，硬底线 |
| `user_only` | 只有用户明确同意 |
| `user_required` | 与用户确认后才能放宽 |
| `ai_allowed_with_evidence` | AI 可放宽，但必须留可核验证据 |
| `warn_only` | 本来就只是提示 |

---

## 3 SCH-SH：页面与图框

由 `scripts/audit/sch-frame-check.py` 执行（离线，只读 brief）。图框尺寸取本项目实测 `1170 × 825`；ref 文档写 1169×827，差 1~2 单位，以实测为准。

| ID | 规则 | 参数 | severity | waiver | 反例 |
|---|---|---|---|---|---|
| `SCH-SH-01` | 每页有且只有一个 sheet(图框) 组件，位于原点、无旋转 | `origin=(0,0)`, `rot=0` | error | none | 图框 x=5；图框 rot=90 |
| `SCH-SH-02` | 所有可见图元落在安全区 | `x∈[35,1140]`, `y∈[20,785]` | error | none | 器件放到 x=1200 |
| `SCH-SH-03` | 不得进入标题栏禁布区；**点落入与线段穿越都要判** | `x∈[460,1160]`, `y∈[10,190]` | error（标题栏隐藏时降 warn） | ai_allowed_with_evidence | 导线两端在区外、中段横穿标题栏 |
| `SCH-SH-04` | 页名格式 `<序号>_<大写功能缩写>` | 正则 `^\d+_[A-Z0-9_]+$` | warn | user_required | 页名写中文"电源入口与保护" |
| `SCH-SH-05` | 页密度：0 器件=空页，>50 建议拆页 | `max_real_components=50` | info | warn_only | 一页塞 63 个器件 |
| `SCH-SH-06` | 标题栏可见性需显式确认 | — | warn | user_required | 数据页 `showTitleBlock=false` 但无人确认是否有意 |

**实现纪律（来自 H750 实测，见 `docs/log.md` L-232）**：

1. **几何判定只取可见图元。** 初版把 `labels[]` 全量纳入，SCH-SH-03 在一页报 3 条，其中 2 条是 `visible:false` 的隐藏 Name/Global Net Name 标签造成的假阳性——**误报率 67%**。判据必须写成 `visible is False → 跳过`。
2. **禁布区必须判线段穿越。** 只判端点会漏掉"两端都在区外、中段横穿标题栏"的导线。用 Liang-Barsky 做线段–矩形相交。
3. **安全区只需判端点。** 轴对齐矩形是凸集，两端都在内则整段在内，不必做线段判定。

---

## 4 SCH-GRID / SCH-WR：栅格与导线

由 `scripts/audit/schematic-page-rules-audit.py` 执行。

| ID | 组 | 规则 | 参数 | severity | waiver |
|---|---|---|---|---|---|
| `GRID_OFF_5` | SCH-GRID | 器件/引脚/旗标/导线端点必须落在 5 单位栅格 | `grid=5`, `eps=1e-6` | error | none |
| `SEG_ZERO` | SCH-WR | 禁止零长线段 | `len=0` | error | none |
| `SEG_DIAG` | SCH-WR | 禁止斜线段，只允许 0°/90° | — | error | none |
| `WIRE_CROSSES_BODY` | SCH-WR | 导线不得穿越器件引脚包络内部 | `inset=1`, `overlap>5` | error | none |
| `LOCAL_NET_NOT_SHARED_TREE` | SCH-WR | 同网 ≥2 脚时必须存在一棵含 ≥2 脚的导线树 | `min_pins_in_tree=2` | error | none |

补充说明：

- `WIRE_CROSSES_BODY` 的包络是**引脚内缩矩形**（`min(x)+1 … max(x)-1`），不是符号外框；小于 3 脚的器件不参与判定。导线端点落在自身引脚上的段豁免。
- `LOCAL_NET_NOT_SHARED_TREE` 防的是"网络靠名字连上了，但图上没有任何一根线把两个脚连起来"——这类图纸人眼易漏、ERC 不报。

---

## 5 SCH-NF：网络旗标与网络符号

| ID | 规则 | 参数 | severity | waiver |
|---|---|---|---|---|
| `SINGLE_PIN_FLAG_FOLDED` | 单脚↔单旗标必须一根直线，不得折线 | `segments=1` | error | none |
| `SINGLE_PIN_FLAG_DIAG` | 单脚↔单旗标不得斜线 | — | error | none |
| `SINGLE_PIN_FLAG_SHORT` | 单脚↔单旗标引线不得过短 | `min_len=20` | error | none |
| `FLAG_BODY_OVERLAPS_WIRE` | 旗标本体不得与来线同侧（压线） | 见下 | error | none |
| `POWER_NET_USES_NAME_LABEL` | 电源/地网必须用 netflag，不得用可见 Name 标签 | `power_nets` 见 §8 | error | none |

`FLAG_BODY_OVERLAPS_WIRE` 的朝向判据（rot0 时 Power 本体朝 +y、Ground 本体朝 −y）：

```
竖直来线：body = (rot==0 ? 1 : -1) * (is_gnd ? -1 : 1)，要求 sign(ay-py) == body
水平来线：rot % 180 == 0（本体竖直）才合格
```

---

## 6 SCH-CAP / SCH-LB：电容与标签

| ID | 组 | 规则 | 参数 | severity | waiver |
|---|---|---|---|---|---|
| `CAP_NOT_VERTICAL` | SCH-CAP | 位号以 `C` 开头的两脚电容必须竖直（两脚同 x） | — | error | none |
| `CAP_POLARITY_INVERTED` | SCH-CAP | 电容非地端 y 应当大于地端 y（高电位朝上） | — | warn | ai_allowed_with_evidence |
| `CAP_GND_FLAG_NOT_SHARED` | SCH-CAP | 同一排 ≥2 颗电容的地不得各挂一个地旗标 | `row_tolerance_y=30` | error | none |
| `CAP_GND_FLAG_NOT_CENTERED` | SCH-CAP | 同排共用时地旗标须居中 | `center_tolerance=20` | error | none |
| `DECOUPLING_CAP_TOO_FAR` | SCH-CAP | 去耦电容到同网最近 `U*` 引脚曼哈顿距离上限 | `max_manhattan=120` | warn | ai_allowed_with_evidence |
| `LABEL_OVER_PIN` | SCH-LB | 可见标签包围盒不得压引脚端点 | `char_w=4.6`, `line_h=12`, `tol=2` | warn | ai_allowed_with_evidence |

说明：

- `CAP_*` 只作用于 `ref` 以 `C` 开头且恰好 2 脚的器件；IC 内部去耦不在此列。
- `DECOUPLING_CAP_TOO_FAR` 是**启发式**（同网最近的 `U*` 引脚），不是电气判据。跨页供电、远端去耦等合法例外必须带证据豁免。
- `LABEL_OVER_PIN` 的包围盒是估算（`4.6 × 字数` 宽、12 高），只有 `visible=true` 且有坐标的标签参与判定。

---

## 7 SCH-DRC：原生 DRC 白名单化

**不重写原生规则，只做显式登记与分级。** `schematic-brief` 已经把 EDA 原生 DRC 结果放在 `pages[].drc.items[]`，用 Python 再实现一遍没有价值；有价值的是**决定哪些允许存在**。

| ID | 规则 | 判据 | severity | waiver |
|---|---|---|---|---|
| `SCH-DRC-01` | 出现未登记的原生 DRC 规则 | 规则名不在 `native_drc_policy` | error | user_required |
| `SCH-DRC-02` | 登记为 `zero` 的规则仍然报出 | 命中 `native_drc_policy[名] == zero` | error | none |
| `SCH-DRC-03` | 登记为 `waived` 的规则出现 | 命中 `waived`，记 info 让其可见 | info | warn_only |
| `SCH-DRC-04` | brief 不含原生 DRC 数据 | 所有页都缺 `drc.items` | error | none |

当前白名单（`native_drc_policy`）：

| 原生规则 | 策略 | 含义 |
|---|---|---|
| `ATTRMATCHCODE` | zero | 属性与符号定义不匹配（Name/位号存的是字面量） |
| `CHECKFLOATPIN` | zero | 引脚悬空 / 未打 NC |
| `OBJECTOUTSIDESHEET` | zero | 图元落在图框外 |
| `SHOWDANDLING` | waived | 悬空引脚提示；嘉立创EDA 对多脚符号恒报，不影响连通性 |

三条实现纪律：

1. **原生 DRC 是工程级结果。** `schematic-brief` 把它复制到每一页（实测三页字节完全一致），所以必须**跨页去重后只审一次**，否则 N 页得到 N 倍重复计数。这是本项目已经踩过的坑：`counts.drc` 曾被误当页级指标（见 `docs/log.md` L-232）。
2. **`waived` 记 info 而不是静默丢弃。** 默认忽略会让 20 条 `SHOWDANDLING` 变成隐形噪音；记 info 后每个豁免项都在报告里留痕，且不影响退出码。
3. **`SCH-DRC-04` 必须存在。** 缺数据 ≠ 通过。`--max-error` 之类的宽松参数不应该让"没读到 DRC"变成绿灯。

新增白名单项的顺序：先人工判定性质 → 改 `rules/sch-rules.yaml` 的 `native_drc_policy` 与脚本常量 → 同轮更新本节 → 跑 `tests/test_sch_rules_table.py`（会校验两处一致）。

---

## 8 电源与地网清单

`POWER_NET_USES_NAME_LABEL` 与去耦判定共用的网络集合（与脚本常量一致）：

```
地：GND, AGND, PGND
电源：+3V3, 3V3, 5V, +5V, VMOT, VBAT_IN, VBAT_OUT, SW_OUT, VBAT_F, CORE_5V, CORE_3V3, 6V, VIN
```

新增电源域时必须同时改脚本常量与本表，否则新网不会被 `POWER_NET_USES_NAME_LABEL` 检查。

---

## 9 当前无法机检的部分

| 规则域 | 为什么不能机检 | 出路 |
|---|---|---|
| `SCH-BX`：分区框（RECT）存在性、越界、框内留白、框间距 | `schematic-brief` 的 `frames[]` 为空，不含 RECT 图元 | `getDocumentSource('active')` 取源 RECT，或 `renderRegion` 目检 |
| `SCH-SH-01`（规格部分）：图框是否 A4、Border、Device | brief 不含 `tb.Size / Page Size / Border / Device` | 活 API probe 的 `tb` 字段 |
| `SCH-WR-STYLE`：线色/线宽语义（电源红粗） | brief 不含导线样式 | `getDocumentSource` 的源 LINE 记录 |
| `SCH-BX` 衍生：器件排布节距、框内器件流向 | brief 只有坐标，无分区归属 | 需先拿到 RECT 才能归属 |
| `SCH-AT`：属性可见性白名单 | 见 §9.1 ——「模板未解析」不是缺陷，不能按原计划建规则 | 若需要，只做「可见属性名 ∈ {Designator, Name}」，实测当前 0 命中 |

**这些一律不得用"脚本 PASS"冒充已检查。** 报告里必须列为 UNVERIFIABLE 并写明所需数据源。

### 9.1 `SCH-AT` 被否决：`={...}` 是正常语法，不是未解析

原计划把"标签文本以 `=` 或 `{` 开头"判为 error（意图覆盖 `ATTRMATCHCODE` 类残留）。用 H750 驱动板真实 brief 核对后 **否决**：

| 实测（`L225d-p2-brief-detail.json`） | 数值 |
|---|---|
| 含 `={...}` 的标签总数 | 27 |
| 其中 `visible=true` | 25 |
| 唯一落在标题栏禁布区的 | 1（已被 `SCH-SH-03` 捕获） |

`={Value}` / `={Manufacturer Part}` 是嘉立创EDA 的**正常模板语法**，画布渲染时解析为实际值。若按原计划建规则，两页会产生 **25 条假阳性，误报率 96%**。

另外 `ATTRMATCHCODE` 是 EDA 原生 DRC 的规则名，已出现在 `schematic-brief` 的 `drc.items[]` 中（当前工程 0 条）。用 Python 重写一遍原生 DRC 没有价值——正确做法是把原生 DRC 结果纳入规则体系（见 `rules/sch-rules.yaml` 的 `pending.SCH-DRC`）。

保留的低优先做法：`SCH-AT` 只做「可见属性名白名单」（仅允许 `Designator` / `Name`）。实测当前可见标签只有 `Name`(65)，`Global Net Name` 全部隐藏，**0 命中**，属纯护栏。

---

## 10 变更纪律

1. 改规则 → 同时改 `docs/sch-rules.md` + `rules/sch-rules.yaml` + 对应脚本 + 双态夹具，四者同一次提交。
2. 新增规则 → 必须在 `tests/fixtures/` 下配"干净/缺陷"一对夹具，缺陷夹具要真的被检出。
3. 每轮改板 → 违规数按 `rule` 聚合统计，**必须单调下降**；出现上升立即回滚本轮改动。
4. 历史 ID 不改名。要淘汰的规则标 `deprecated: true` 并从脚本移除，保留表项供历史证据对照。
