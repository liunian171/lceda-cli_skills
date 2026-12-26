# 原理图规则规范（SCH-*）

> 机读规则表：[`rules/sch-rules.yaml`](../rules/sch-rules.yaml)（单一事实源）
> 本文件是**正文**：说明每条规则为什么存在、量化参数、反例、豁免权限。
> 两者必须同步修改；`tests/test_sch_rules_table.py` 会交叉校验本文件提到的规则 ID 与两个审计脚本内置的 ID 完全一致。
>
> 版本：v2（2026-12-26）｜覆盖 34 条规则｜坐标系：`0.01 inch`，Y 轴向上为正，图框 `1170 × 825`（实测，非 ref 的 1169×827）

---

## 0 规则分层与执行位置

原理图的规则分三层执行，缺一层就会出现"写的时候没错、落盘之后错"或反之：

| 层 | 执行者 | 时机 | 输入 | 本文件覆盖 |
|---|---|---|---|---|
| 生成期断言 | `scripts/lib/preflight.js` | 写前，未落盘即中止 | 簇规格 `cluster-spec` | 否（见 `docs/generic-schematic-format.md`） |
| 落盘后几何审计 | `scripts/audit/schematic-page-rules-audit.py` | 写后，读活工程摘要 | `schematic-brief --detail` | **SCH-GRID / SCH-WR / SCH-NF / SCH-CAP / SCH-LB** |
| 页级/框级审计 | `scripts/audit/sch-frame-check.py` | 写后，读活工程摘要 | `schematic-brief --detail` | **SCH-SH** |
| 源记录审计 | `scripts/audit/sch-source-audit.py` | 写后，读源记录 | `dump-page-source.js`（`getDocumentSource`） | **SCH-BX / SCH-WR-STYLE** |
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
| `SCH-BX` | 分区框（数量/样式/器件归属/间距），需源记录 RECT | 新式：`SCH-BX-01` |
| `SCH-WR-STYLE` | 导线样式（线色/线宽），需源记录 LINE | 新式：`SCH-WR-STYLE-01` |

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
| `SCH-SH-02` | 内容不得超出图框 | `x∈[0,1170]`, `y∈[0,825]` | error | none | 器件放到 x=1200 |
| `SCH-SH-03` | 不得进入标题栏禁布区；**标题栏隐藏时整条跳过** | `x∈[460,1160]`, `y∈[10,190]` | error | ai_allowed_with_evidence | 标题栏可见时导线中段横穿 |
| `SCH-SH-04` | 页名格式 `<序号>_<大写功能缩写>` | 正则 `^\d+_[A-Z0-9_]+$` | warn | user_required | 页名写中文"电源入口与保护" |
| `SCH-SH-05` | 页密度：0 器件=空页，>50 建议拆页 | `max_real_components=50` | info | warn_only | 一页塞 63 个器件 |
| `SCH-SH-06` | 标题栏可见性需显式确认 | — | warn | user_required | 数据页 `showTitleBlock=false` 但无人确认是否有意 |
| `SCH-SH-07` | 内容应留出建议边距（ref 数值，仅提示） | `x∈[35,1140]`, `y∈[20,785]` | warn | warn_only | 页标题文字在 (30,795) |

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
| `LOCAL_NET_NOT_SHARED_TREE` | SCH-WR | 同网脚必须可视连通：全部在树里，或按网类别用旗标/标签分发 | `min_pins_in_tree=2`, `cluster_radius=120`, `special_nets_require_flags=2`, `signal_net_visual_exemption=2` | error | none |
| `LONG_WIRE_SPANS_ZONE` | SCH-WR | 长线横穿功能区（含连接器脚时升 error） | `max_seg_len=400`, `connector_escalates_to=error` | warn | ai_allowed_with_evidence |

补充说明：

- `WIRE_CROSSES_BODY` 的包络是**引脚内缩矩形**（`min(x)+1 … max(x)-1`），不是符号外框；小于 3 脚的器件不参与判定。导线端点落在自身引脚上的段豁免。

- `LOCAL_NET_NOT_SHARED_TREE` 防的是"网络靠名字连上了，但图上没有任何可视连接手段"——这类图纸人眼易漏、ERC 不报。**判据必须认「标签连接」风格**：UNO R3 实测网络 USB_DN 的 4 个脚是各拉一根短线接同名 label，属合法画法；若只看导线树会把这类网全判成断网（实测 31 条误报）。

  现行判据按顺序短路三条：

  | 序 | 判据 | 结论 |
  |---|---|---|
  | ① | 全部脚都在同一棵 ≥2 脚的树里 | 合规（最理想画法） |
  | ② | 电源/地等特殊网：每个脚要么在该网树里、要么落在「同网 netflag 收尾」的桩线上，且 `flag_cnt ≥ 2` | 合规 |
  | ③ | 普通信号网：`flag_cnt + label_cnt ≥ 2`（靠名字跨簇连接） | 合规 |

  三条都不满足时：特殊网若用了可见 Name 标签 → **error**；否则 warn。信号网则检查**同簇对**（`曼哈顿 ≤ cluster_radius`）是否真连，未连 → error；跨簇不强制连树。

- **作用域必须是「簇」，不能是「整页」**（2026-12-26 用户确认，H750 事故根因）。`brief` 不含分区框（RECT），无法直接用「框」定义簇，故以「两脚曼哈顿距离 ≤ `cluster_radius`(120)」代替。**禁止把作用域放大到整页**——否则连接器脚与主电路脚会被判"同簇必须连树"，被迫拉长线直连。

- **连接器/接口引脚一律经 netflag 接入**，不受 ③ 的同簇连树约束（位号前缀 `J` / `CN` / `USB` / `XT` / `DC` / `CON` / `JP`）。它们的连通由 `LONG_WIRE_SPANS_ZONE` 反向约束：**不允许用长线把它们拉进主电路**。

- `LONG_WIRE_SPANS_ZONE` 是 2026-12-26 新增，起因是 H750 驱动板把连接器 `J1.1` 与保险丝 `F1.1` 用一根实线沿页顶 `y=750` 横穿全页（单段 590 单位）。此前条文没有任何一条禁止「拉长线横穿」，于是"连线"成了唯一能过审计的选择。判据：树内存在长度 > `max_seg_len`(400) 的线段；该树含连接器脚 → **error**（须改 netflag），否则 warn（可读性）。400 约图幅宽度 1170 的三分之一。

---

## 5 SCH-NF：网络旗标与网络符号

| ID | 规则 | 参数 | severity | waiver |
|---|---|---|---|---|
| `SINGLE_PIN_FLAG_FOLDED` | 单脚↔单旗标用了折线（可读性提示） | `segments=1` | info | warn_only |
| `SINGLE_PIN_FLAG_DIAG` | 单脚↔单旗标不得斜线 | — | error | none |
| `SINGLE_PIN_FLAG_SHORT` | 单脚↔单旗标引线不得过短 | `min_len=20` | error | none |
| `FLAG_BODY_OVERLAPS_WIRE` | 旗标本体不得与来线同侧（压线） | 见下 | error | none |
| `POWER_NET_USES_NAME_LABEL` | 电源/地网必须用 netflag，不得用可见 Name 标签 | `power_nets` 见 §10 | error | none |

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
| `DECOUPLING_CAP_TOO_FAR` | SCH-CAP | 去耦/负载电容到**同网最近的非 C 器件**的曼哈顿距离上限 | `max_manhattan=120` | warn | ai_allowed_with_evidence |
| `LABEL_OVER_PIN` | SCH-LB | 可见标签包围盒不得压引脚端点 | `char_w=4.6`, `line_h=12`, `tol=2` | warn | ai_allowed_with_evidence |

说明：

- `CAP_*` 只作用于 `ref` 以 `C` 开头且恰好 2 脚的器件；IC 内部去耦不在此列。
- `DECOUPLING_CAP_TOO_FAR` 是**启发式布局意图提示，不是原理图错误**——原理图是逻辑连接图，距离本身没有电气意义；这条规则唯一的作用是提醒"这颗电容画得离它服务的器件很远，PCB 布局时容易被摆错、读图的人也不知道它服务于谁"。目标必须是**同网最近的非 C 器件**：原实现只找 `U*`，把晶振负载电容判成"离 MCU 太远"（实测 C3/C4 距 Y1 仅 50/45，距 U1 却是 525/380）。跨页供电、远端滤波属合法例外，须带证据豁免。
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

## 8 SCH-BX：分区框（源记录通道）

**数据来源换了。** `schematic-brief` 的 `frames[]` 恒为空、也不含 RECT 图元，所以分区框必须走 `sys_FileManager.getDocumentSource('active')` 的源记录：

```bash
# 1) 采集（只读）
lceda-pro invoke --session <sid> --code-file scripts/audit/dump-page-source.js > design/<proj>/evidence/<page>-source.json
# 2) 审计（离线）
python scripts/audit/sch-source-audit.py --source design/<proj>/evidence/<page>-source.json --out design/<proj>/evidence/<page>-bx.json
```

源记录每行格式：`{"type":"RECT","ticket":12,"id":"..."}||{...payload...}|`。

**顶点字段是 `dotX1/dotY1/dotX2/dotY2`**（不是常见的 `x/y/w/h`，也不是 `startX/endX`），且 `strokeWidth` / `fillColor` 用 **`null` 表示"走默认值"**。这两点由真实样本 `evidence/rect-sample.json` 校准，搞错会让 `SCH-BX-03/04/05` 静默失效或成批误报。

| ID | 规则 | 判据 | severity | waiver |
|---|---|---|---|---|
| `SCH-BX-01` | 每页分区框 2–4 个 | RECT 计数；`0` 或 `<2` = error（分区未做完），`>4` = warn | error | user_required |
| `SCH-BX-02` | 分区框样式一致 | `#4A7EBB` / `SHORT_DASH` / 宽度为 `null` 或 1 / 填充为 `null` / 圆角 6 | warn | ai_allowed_with_evidence |
| `SCH-BX-03` | 器件必须在某个框内 | 组件 `(x,y)` 至少落在 1 个 RECT 内；**仅当框数 ≥2 时判** | error | none |
| `SCH-BX-04` | 相邻框间距 ≥ 15 | 两两框的最近间距；仅当框数 ≥2 时判 | warn | ai_allowed_with_evidence |
| `SCH-BX-05` | 分区框必须完全落在图框内 | 源坐标 `x∈[0,1170] y∈[-825,0]` | error | ai_allowed_with_evidence |

实测结论（H750 驱动板，2026-12-26）：

```
L225-p1-source.txt : RECT=0  LINE=59  COMPONENT=33
L225-p2-source.txt : RECT=0  LINE=61  COMPONENT=29
rect-sample.json   : RECT=1  LINE=72  COMPONENT=41   ← 用户按规范颜色/虚线画的测试框
```

- 前两份：**分区框数为 0** → `SCH-BX-01` error。
- 第三份（校准样本）：颜色 `#4A7EBB` ✓、`SHORT_DASH` ✓、宽度 null ✓、无填充 ✓，**但圆角 0（规范 6）、只有 1 个（下限 2）、且框在 `x=1135..1265 / y=-910..-835` → 右越界 95、下越界 85**。审计输出 1 条 `SCH-BX-01` error + 1 条 `SCH-BX-02` warn（仅圆角）+ 1 条 `SCH-BX-05` error。

四条实现纪律：

1. **坐标系不混用。** 源记录的 y 与 brief 相反（brief `J_IDC.1 (470,455)` ↔ 源 `LINE (470,-455)`）。本组规则只在**源坐标内**自洽比较（组件与 RECT 同为源坐标），不跨通道拼。图框在源坐标里是 `x∈[0,1170] y∈[-825,0]`（y 向下为负）。
2. **面板不全时不做归属判定。** 框数 `<2` 时只报 `SCH-BX-01`，跳过 `SCH-BX-03/04`。否则「随手画的单个框」会被当成分区边界，一次报出几十条"器件在框外"，把真正的根因（分区没做）淹掉。实测该页 41 个器件，若强判会产生 40 条噪音。
3. **`null` 是默认值，不是违规。** 样式判据对 `strokeWidth` / `fillColor` 采用「`null` 或等于规范值」；只有 `strokeColor` / `strokeStyle` 要求显式设置。
4. **框内留白（`SCH-BX-06`）仍暂缓。** 需要一个**合格**分区框样本 + 导线归属才能判四边净距，现列在 `pending`。

---

## 9 SCH-WR-STYLE：导线样式

同样走源记录：`LINE` 记录带 `strokeColor / strokeStyle / strokeWidth`，而 brief 完全不给样式。

| ID | 规则 | 判据 | severity | waiver |
|---|---|---|---|---|
| `SCH-WR-STYLE-01` | 统计非默认样式导线 | `strokeColor/strokeWidth/strokeStyle` 任一非 `null` 的 LINE 计数 | info | warn_only |

实测：两页共 120 条 LINE，**非默认样式 0 条**（全部 `null`，即跟随主题默认）。

**刻意只做 info，不判 error。** ref 建议“电源红粗（`#D90000`/宽 2）”，但这属于视觉规范决策，不是电气错误；本项目尚未采纳。等用户拍板后再把 `expected_power` 升为可判定规则。

**已知限制**：源记录的 `WIRE` 只有 `{zIndex, locked}`，**不含网络名**。所以“这条线是不是电源线”当前无法从源记录判定，需要 `WIRE ↔ LINE.lineGroup` 与 brief `netMap` 联合映射。该限制在输出里以 UNVERIFIABLE 形式显式列出。

---

## 10 电源与地网清单

`POWER_NET_USES_NAME_LABEL` 与去耦判定共用的网络集合（与脚本常量一致）：

```
地：GND, AGND, PGND
电源：+3V3, 3V3, 5V, +5V, VMOT, VBAT_IN, VBAT_OUT, SW_OUT, VBAT_F, CORE_5V, CORE_3V3, 6V, VIN
```

新增电源域时必须同时改脚本常量与本表，否则新网不会被 `POWER_NET_USES_NAME_LABEL` 检查。

---

## 11 当前无法机检的部分

| 规则域 | 为什么不能机检 | 出路 |
|---|---|---|
| `SCH-BX-06`：分区框内留白（框边到器件/导线的净距） | 需要一个**合格**分区框样本 + 导线归属；现有样本是越界测试框 | 有合格样本后在 `sch-source-audit.py` 补四边净距判定 |
| `SCH-SH-01`（规格部分）：图框是否 A4、Border、Device | brief 不含 `tb.Size / Page Size / Border / Device` | 活 API probe 的 `tb` 字段 |
| `SCH-WR-STYLE-01`（电源归属）：这条线是否电源网 | 源记录 `WIRE` 只有 `zIndex/locked`，不含网络名 | 需 `WIRE ↔ LINE.lineGroup` 与 brief `netMap` 联合映射 |
| `SCH-BX` 衍生：器件排布节距、框内器件流向 | 需先有可靠 RECT 与器件→框归属 | 已能判「器件属于哪个框」，节距待补 |
| `SCH-AT`：属性可见性白名单 | 见 §11.1 ——「模板未解析」不是缺陷，不能按原计划建规则 | 若需要，只做「可见属性名 ∈ {Designator, Name}」，实测当前 0 命中 |

**这些一律不得用"脚本 PASS"冒充已检查。** 报告里必须列为 UNVERIFIABLE 并写明所需数据源。

### 11.1 `SCH-AT` 被否决：`={...}` 是正常语法，不是未解析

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

## 12 变更纪律

1. 改规则 → 同时改 `docs/sch-rules.md` + `rules/sch-rules.yaml` + 对应脚本 + 双态夹具，四者同一次提交。
2. 新增规则 → 必须在 `tests/fixtures/` 下配"干净/缺陷"一对夹具，缺陷夹具要真的被检出。
3. 每轮改板 → 违规数按 `rule` 聚合统计，**必须单调下降**；出现上升立即回滚本轮改动。
4. 历史 ID 不改名。要淘汰的规则标 `deprecated: true` 并从脚本移除，保留表项供历史证据对照。
