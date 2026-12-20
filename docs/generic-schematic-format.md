# 通用原理图流水线数据格式（Generic Schematic Pipeline Format）

| 项 | 值 |
|---|---|
| 版本 | v1.4（2026-12-20；L-079 可读性/同族一致性增补：标签文字净空、同排电容 GND 居中、去耦电容同侧、内部短接代表脚就近、默认字号归一、开关同族布线一致；对应 AGENTS 19 ⑯~㉑ 与约束 22。v1.3 为 L-077 netflag 背向来线/直连优先/内部短接 NC/电容极性；v1.2 新增 `lceda-connections-v1`、`lceda-pipeline-run-v1`） |
| 目的 | 把 UNO R3 专用经验抽成**通用输入格式**：任何原理图都能按 `requirements → selection → wiring-plan → 簇级生成器 → page-plan` 走同一条流水线 |
| Schema | [`schemas/requirements.schema.json`](../schemas/requirements.schema.json)、[`selection.schema.json`](../schemas/selection.schema.json)、[`connections.schema.json`](../schemas/connections.schema.json)、[`cluster-spec.schema.json`](../schemas/cluster-spec.schema.json)、[`wiring-plan.schema.json`](../schemas/wiring-plan.schema.json)、[`page-plan.schema.json`](../schemas/page-plan.schema.json)、[`pipeline-run.schema.json`](../schemas/pipeline-run.schema.json)（JSON Schema draft 2020-12） |
| 校验器 | [`scripts/design/schema_validate.py`](../scripts/design/schema_validate.py)（纯 Python 标准库，不依赖 `jsonschema`） |
| 测试 | [`tests/test_schema_validate.py`](../tests/test_schema_validate.py)（195 个用例，`python tests/test_schema_validate.py`） |
| 相关设计 | [`docs/cluster-to-pages-design.md`](cluster-to-pages-design.md) 第 9 节（page-plan 语义）、[`AGENTS.md`](../AGENTS.md) 硬约束 11~21、[`scripts/lib/preflight.js`](../scripts/lib/preflight.js)、[`scripts/templates/cluster-generator.src.js`](../scripts/templates/cluster-generator.src.js) |
| 状态 | 格式 + 校验器已实现并测试；**校验通过 ≠ 可写入 EDA，更 ≠ 可读性/极性合格**（见第 6 节安全边界与 L-077 审查）。T1 只读，未调用任何 EDA 写接口；v1.3 的几何/极性/NC 条款属规范先行，schema/生成器/preflight 落地状态以整改验收为准 |

> 本文是**数据契约**，不是执行授权。任何写工程的动作仍须用户确认、只在副本上、写前快照、写后回读验收。

---

## 1. 流水线总览

```text
 requirements ──▶ selection ──▶ wiring-plan (clusters[] = lceda-cluster-spec-v1) ──▶ cluster generator ──▶ EDA apply JS
  (做什么)        (用什么)            (放哪、怎么连)                                  (单簇落盘，写前断言/写后回读)
                      │                    │
                      │                    └──▶ page-plan（簇→页，按分页规则）
                      ▼
   connections（可选显式网表，lceda-connections-v1）──▶ wiring-plan 的 --connections 输入

 run_pipeline.py（总编排）把以上阶段串起来，并在 <out-dir>/pipeline-summary.json 写出运行摘要（lceda-pipeline-run-v1）
```

| # | 阶段 | schema id | schema 文件 | 输入 → 输出 | 当前实现 |
|---|---|---|---|---|---|
| 1 | 需求 | `lceda-requirements-v1` | `requirements.schema.json` | 用户目标 → 功能 / 电源轨 / 接口 / 约束（+ 可选连接规格） | 人工或需求抽取 |
| 2 | 选型 | `lceda-selection-v1` | `selection.schema.json` | requirements → 器件 / 料号 / 引脚（相对锚点）/ BOM / 假设 / 未决 | `scripts/design/requirements_to_selection.py`（T2） |
| 2b | 显式连接规格（可选） | `lceda-connections-v1` | `connections.schema.json` | 网表 `[{name, members, type?}]` → 作为 wiring 阶段的显式连接输入（与 `requirements.connections` / `selection.nets` 同一 `{name, members}` 约定，可互相替代） | 手写或从 `requirements.connections` / `selection.nets` 导出；`selection_to_wiring.py --connections`（T3） |
| 3 | 布线规划 | `lceda-wiring-plan-v1` | `wiring-plan.schema.json` | selection + 连接规格（`selection.nets` / `requirements.connections` / 独立 `connections` 文档）→ 每簇锚点 / 旋转 / 走线 / netflag / 标签 / 分区框 | `scripts/design/selection_to_wiring.py`（T3）；UNO 回归抽取 `scripts/design/uno_to_generic.py`（T4） |
| 4 | 簇级生成 | `lceda-cluster-spec-v1`（单簇） | `cluster-spec.schema.json` | 一个簇规格 → 可 review 的单簇 apply JS（生成期断言 + 整折线 create + 回读） | `scripts/design/cluster_generator.py` + `scripts/templates/cluster-apply.src.js`（T5） |
| 5 | 分页 | `lceda-cluster-to-pages-v1` | `page-plan.schema.json` | wiring-plan 的簇 + 分页规则 → page-plan | `scripts/design/cluster_to_pages.py`（T4） |
| 6 | 运行摘要（派生） | `lceda-pipeline-run-v1` | `pipeline-run.schema.json` | 总编排一次运行 → `<out-dir>/pipeline-summary.json`（引用路径 + 关键计数 + `generated[]`） | `scripts/design/run_pipeline.py` |

> 同目录下的 `catalog/parts.json` 是 T2 的器件目录（数据，不是 schema）；`scripts/design/schema_validate.py` 是各阶段共用的离线校验闸。

---

## 2. 通用约定（所有 schema 共用）

### 2.1 坐标、5 栅格、旋转与引脚（**最重要**）

- 坐标与 EDA 一致（原理图单位），**5 单位栅格**。
- **必须落 5 栅格（error）**：`components[].x,y`（锚点）、`wires[].segments` 的 4 个值、`flags[].x,y`、`labels[].x,y`。
- `box` 不要求 5 栅格（UNO 实测簇框有 `.5` 值，如 `[331, 493.5, 529, 753]`）。
- **引脚约定（T1 固定，T3/T4/T5 一致）**：`pins[].x,y` 是**未旋转的符号库偏移**（与 `selection.pins`、`design/uno-probeD.json` 相同），**不随 `rotation` 改写**。放置后的世界坐标为

  ```text
  world = anchor + R_ccw(rotation) · pin
  R(0)   (x, y) = ( x,  y)
  R(90)  (x, y) = (-y,  x)
  R(180) (x, y) = (-x, -y)
  R(270) (x, y) = ( y, -x)
  ```

- 实测依据：`design/uno-mp-geom-v6-virtual.json` 的 150 个已放置引脚 **150/150** 满足该式。例：`C5 @(420,570) rot270`，pin1 相对 `(-20,0)` → 世界 `(420,590)`；`C6 @(1000,395) rot270`，pin1 → `(1000,415)`。
- **电容方向实例（L-077 实测，务必按公式、不要凭记忆）**：本库电容 `pin1=(-20,0)`、`pin2=(20,0)`：`rot90` → pin1 `(0,-20)`（锚点**下方**、屏幕下方）、pin2 `(0,+20)`（上方）；`rot270` → pin1 `(0,+20)`（**上方**）、pin2 `(0,-20)`（下方）。所以“pin1 朝上”要用 **`rot270`**，`rot90` 是 pin1 朝下（GND 在上、非地端正端在下，极性颠倒）。ESP32-C3 审查中 C1–C7 共 7/7 只电容因统一 `rot90` 全部反接。仅把 90 改 270 且保持锚点会对调 pin1/pin2 所接网络；应把本体下移 40（如 C1 `(220,610) rot90` → `(220,570) rot270`，pin1 仍 `(220,590)` 留在 +5V 轨）。
- 引脚绝对端点（`anchor + R·pin`）不在 5 栅格 → **warning**（`cluster.pin_grid`）；两个引脚绝对坐标重合 → **error**（`cluster.pin_coincide`，AGENTS 11）。
- `rotation` / `flags[].rot` / `labels[].rot` 取值 `0 | 90 | 180 | 270`。

### 2.2 网络与成员

- `nets[] = {name, members: ["REF.pin", ...]}`：`name` 在文档内唯一；`members` 非空；每个成员必须指向存在的 `components[].pins[].n`；**同一引脚只能属于一个 net**（`*.pin_multi_net`）。
- `wires[].net`、`flags[].net`、`labels[].net` 必须在 `nets[]` 中声明（`cluster.*_net_unknown`）。
- 跨页 / 跨簇同名网络按 EDA 全局网络名连通；**分页不得改网络名**（page-plan 的 `crossPageNets` 只能引用已有名字）。
- 同一约定也用于 `requirements.connections`、`selection.nets` 与独立的 `lceda-connections-v1` 文档（`connections.schema.json`）：`{name, members:["REF.pin",...], type?}`；成员存在性在对应阶段校验（selection/connections 指向器件引脚，requirements 阶段只查格式）。
- 校验器**不**自动推导连通性（见 6.5）：`members` 是声明，不是从几何算出来的。
- **内部短接引脚与 NC（L-077）**：器件引脚若在器件内部短接（如 TS-1187A-B-A-B 四脚轻触按键：1–2、3–4 各自一组），须在 `components[].internalConnectedPins` 登记（如 `[["1","2"],["3","4"]]`）；`nets[].members` 每组只列**一个代表脚**（SW1.1=EN、SW1.3=GND；SW2.1=IO9、SW2.3=GND），同组余脚（SW1.2/SW1.4/SW2.2/SW2.4）列入 `ncPins` 并显式落 `setNoConnect`，**不得把同组两脚都写入同一网络，也不得外部并线/桥接**。NC 脚不参与 `nets`、不得作为导线端点。无内部短接证据的器件不得假设内部短接；同器件两脚并非内部组却必须外部同网时，按 playbook P86-1 最后手段（off-pin 桥接）处理并写明理由。`ncPins`/`internalConnectedPins` 为推荐扩展字段，schema/生成器支持以 L-077 整改验收为准。

### 2.3 导线 `wires[] = {key, net, segments: [[x1,y1,x2,y2], ...]}`

- **一个 `wires[]` 元素 = 一棵物理连通的树**（所有段通过共享端点连通且无环）。同一 `net` 可以有多条 `wires` 条目（彼此独立的桩线 / 树），如 UNO 的 137 根 stub 就是 137 条 wire。
- 每段必须：端点 5 栅格、正交（`x1==x2 || y1==y2`）、长度 > 0。
- 禁止（error）：重复段（`cluster.segment_duplicate`）、共线重叠（`cluster.segment_overlap`）、**某段端点落在另一段内部**（`cluster.endpoint_on_segment`，T 接 / 短路——分支点必须拆成段端点）、环（`cluster.wire_cycle`）、组不连通（`cluster.wire_disconnected`）。
- 垂直相交但交点不是任何一段的端点 → 视为无电气接触的交叉，允许（UNO 基线有 8 处已知交叉）。
- 与生成器的关系（AGENTS 16）：每棵树**首段带 `net`，其余并入段不传 `net`**；整折线一次 `create(segs, net)`；一棵树恰 1 个隐藏 Name（由生成器处理，不在 schema 中重复表达）。
- **单脚—单 flag 直连优先（L-077）**：一个 `wires[]` 条目若只含 1 个器件引脚与 1 个 netflag，默认必须为**单段直线**：与引脚同 `x`（竖直）或同 `y`（水平）、长度 ≥20、两端点恰为引脚 world 坐标与 flag 锚点，并满足 2.4 的朝向规则。**折线仅允许**：① 同网多脚汇树/分支/合流（≥2 个器件引脚或 ≥2 个需共母线的接点）；② 避障（器件本体/异网引脚/既有异网导线/框边限制）；③ 共用电源/地符号且直连会迫使其他同网脚绕行（须按 AGENTS 17 就近/同侧评估）；④ 共用母线/符号拓扑本身需要。任何折线须在 `wires[].note` 写明允许条件与障碍/拓扑证据；不得为标签成列、躲字或“整齐”加折线（应移动 flag/无源文字或改直连方向）。

### 2.4 netflag `flags[] = {key, type, net, x, y, rot, showName}`

| 字段 | 约定 |
|---|---|
| `type` | `Power`（电源，含 VCC/+5V/+3V3/VIN 等母线）· `Ground` · `AnalogGround` · `ProtectGround` |
| `rot` | Power `rot0` 本体向 +y（朝上、引脚在下）、`rot180` 本体向 −y（朝下、引脚在上）；Ground 类 `rot0` 本体向 −y（朝下、引脚在上）、`rot180` 本体向 +y（朝上、引脚在下）；0/90/180/270。**最终以“本体背向最后一段来线”判定（见下），不能只看默认 rot0** |
| `showName` | 布尔；Ground 需显式 `true`；Power 按页面规范（生成器决定可见性，不靠默认值） |
| `x,y` | 5 栅格；**必须是同网某条 wire 的端点**（`cluster.flag_anchor`），且**不得与任何器件引脚绝对坐标重合**（`cluster.flag_pin_coincide`） |
| 其它 | `key` 唯一；两个 flag 不得同坐标（`cluster.flag_coincide`）；`net` 必须在 `nets[]` |

**朝向判据（L-077 机判）**：取锚点 `A=(ax,ay)` 处同 WIRE 组的最后一段来线 `P→A`（`P` 为另一端）。竖直来线：`Py<ay`（线在锚点下方、自下而上）→ 本体须朝上：`Power rot0` / `Ground rot180`；`Py>ay`（线在锚点上方、自上而下）→ 本体须朝下：`Power rot180` / `Ground rot0`。**通过条件（本体背向来线）`sign(ay−Py)==sign(bodyDir.y)`，等价于 `sign(Py−ay)==−sign(bodyDir.y)`；压线/同侧违例条件 `sign(Py−ay)==sign(bodyDir.y)`（`P` 与本体在锚点同侧）**；`bodyDir`：Power rot0 `+1` / rot180 `−1`；Ground（含 Analog/Protect）rot0 `−1` / rot180 `+1`。同一锚点多段汇接时任一段不得伸入本体半平面。水平来线（`Py==ay`）：本体竖直（默认 Power rot0 朝上 / Ground rot0 朝下）与来线垂直，不算同侧压线；锚点仍是符号最外端连接点。反例：GND 线从下方上来却用 rot0；Power 线从上方下来却用 rot0。其他旋转或特殊几何须渲染目检并在 `flags[].note` 记录。

电源/地放置规范仍按 AGENTS 15/17：电源同网多脚优先导线成树 + 共享 1 个 `Power`；地就近/同侧各自独立 `Ground` 靠 Global Net Name 连通；不得用普通文本标签代替 netflag。单脚接单 flag 仍必须单段直线（2.3）；共用符号不得成为加折线的理由。

### 2.5 网络标签 `labels[] = {net, x, y, rot}`

- 5 栅格；`net` 必须在 `nets[]`；`rot` ∈ 0/90/180/270。
- 两个标签不得坐标重合（`cluster.label_coincide`，error）；标签压器件引脚 / flag → warning；标签不在同网导线上 → warning（`cluster.label_off_wire`）。
- 标签成列/成行（AGENTS 14）、多分支网络专用 stub（AGENTS 21）、不压字不越框由生成器 preflight 与渲染目检负责；schema 只保证坐标与网名可判。**成列/成行只约束信号 Name 标签；Power/Ground netflag 不参与标签列对齐，不得为对齐在 flag 前加折线（AGENTS 15/17）**。

### 2.6 分区框 `box = [x1,y1,x2,y2]`

- 必须 `x2 > x1`、`y2 > y1`（`cluster.box`）；坐标不必 5 栅格。
- 器件锚点 / 引脚 / 导线端点 / flag / label 超出 `box` → **warning**（`cluster.outside_box`）；「留边距、不越框」由生成器用 `preflight.assertInsideBox` 硬断言（AGENTS 19 ⑨）。

### 2.7 ID、页与引用

- `cluster.id`：非空字符串或整数（≥1），在 wiring-plan 内唯一；`cluster.name` 建议唯一（重名只告警，但 page-plan 只能按 id 引用重名簇）。
- `cluster.page`：1-based 整数或页标签字符串（`1` / `"P1"`）；`cluster.pageName`：页显示名（必填；同一 page 的簇应一致，否则 warning）。
- `wiring-plan.clusters[]`：每个元素都是**完整 cluster spec**，必须带 `"schema": "lceda-cluster-spec-v1"` 及全部必填字段；`component.ref` 跨簇唯一。
- `page-plan.pages[].clusters`：可写**簇 id 或簇名**（设计文档 §9 示例用簇名）；两者都能匹配时按 id 优先，若 id 与另一簇的 name 撞车 → `cross.ambiguous_cluster`。建议统一用 id。

### 2.8 扩展字段与可空字段

- **`additionalProperties` 全部开放**：未声明字段允许（`title`、`notes`、`summary`、`stats`、`labelAt`、`align`、`meta`…）。**只有 `required` 列表是硬约束**；schema 的 `properties` 只约束已声明字段的类型/枚举。
- selection 的 `lcsc`、`mpn`、`package`、`symbol`、`footprint`、`libraryUuid` 可省略或为 `null`（无证据写 `null`）；**不得编造 LCSC 编号**。示例占位 `C000000` 仅限明确标注的示例——校验器会给 `selection.placeholder_lcsc` warning。
- `unresolved[]` / `assumptions[]` / `interfaces[]` / `constraints` 接受「字符串或对象」的宽松形态，便于各阶段记录；推荐形态见第 3 节。

---

## 3. 七个 schema 的必填 / 可选字段

### 3.1 `lceda-requirements-v1`（[`requirements.schema.json`](../schemas/requirements.schema.json)）

**必填**：`schema` · `id` · `title` · `text` · `power` · `functions` · `interfaces` · `constraints`

| 字段 | 必填 | 说明 |
|---|---|---|
| `id` / `title` / `text` | ✔ | 需求 ID（`selection.requirementsId` 必须等于它）、标题、自然语言需求 |
| `power.rails[]` | ✔ | `{name, voltage, current_mA?}`；`name` 即网络名（如 `+5V`/`GND`），`voltage` 数值（V），`current_mA` 可选 ≥0 |
| `functions[]` | ✔ | `{id, kind, qty, params}` 全部必填；`qty` 整数 ≥1；`params` 对象（无参数写 `{}`）；`kind` 为自由词表（`mcu`/`usb-uart-bridge`/`ldo`/`crystal`/`decoupling`/`header`/`reset`/`led_indicator`/`crystal_load_caps`…） |
| `interfaces[]` | ✔ | 可为空数组；对象（推荐 `{id, name, kind, signals[]}`）或字符串 |
| `constraints` | ✔ | 数组（推荐 `{id, kind, text}` 对象，字符串亦可）**或**自由对象（如 `{"maxHeight_mm": 1.6}`） |
| `connections[]` | 可选 | 期望连接规格 `{name, members: ["U1.4", ...]}`，wiring 阶段消费 |
| `notes[]` | 可选 | 字符串 |

语义校验：rail 名、function id、interface id、constraint id 唯一；connections 成员格式 `REF.pin`、同一引脚至多属一个网络。

### 3.2 `lceda-selection-v1`（[`selection.schema.json`](../schemas/selection.schema.json)）

**必填**：`schema` · `requirementsId` · `components` · `bom` · `assumptions` · `unresolved`；**可选**：`id` · `title` · `nets` · `catalog` · `summary` · `notes`

`components[]`：

| 字段 | 必填 | 说明 |
|---|---|---|
| `ref` `role` `partKey` `name` | ✔ | 位号（唯一）、功能角色、器件目录键、器件名/型号 |
| `pins[]` | ✔ | `{n, name?, x, y, side?}`；`n,x,y` 必填；`x,y` 为未旋转符号偏移；`side` ∈ left/right/top/bottom/null |
| `reason` `confidence` `source` | ✔ | 选型理由；置信度 **number 0..1**；证据来源（字符串或对象，如 `"design/uno-probeD.json#devs.U_MCU"`） |
| `lcsc` `mpn` `package` `symbol` `footprint` `libraryUuid` | 可选/可空 | 字符串或 `null`；无证据写 `null`；`C000000` 仅示例占位 |

- `bom[]`：每行 `{ref, ...}`（单器件，如 `{ref:"R1", qty:1, ...}`）**或** `{refs:[...], qty}`（按料号合并）。`ref(s)` 必须存在于 components；同一 ref 不得出现在两行；`qty` 若给出必须等于该行引用数。未被 BOM 覆盖的器件 → warning（`selection.bom_coverage`）。
- `assumptions[]`：字符串（对象亦可）。`unresolved[]`：字符串或非空对象（推荐 `{functionId?, kind?, qty?, reason, detail?}`）。
- `nets[]`（可选）：`{name, members: ["U1.4", ...]}` —— 与 cluster-spec 的 nets 同形，**键名是 `members`，不是 `pins`**；成员必须指向本文件 `components` 的引脚，每个引脚至多属一个 net。

### 3.3 `lceda-cluster-spec-v1`（[`cluster-spec.schema.json`](../schemas/cluster-spec.schema.json)）

**必填**：`schema` · `id` · `name` · `page` · `pageName` · `box` · `components` · `nets` · `wires` · `flags` · `labels`
**可选**：`projectId` · `pageUuid` · `schematicName` · `title` · `notes`（以及任意扩展字段）

| 对象 | 必填字段 | 可选字段 |
|---|---|---|
| `components[]` | `ref`, `partKey`, `name`, `x`, `y`, `rotation`, `pins[]` | `lcsc`, `role`, 扩展 |
| `pins[]` | `n`, `x`, `y` | `name`, `side` |
| `nets[]` | `name`, `members[]` | `type` |
| `wires[]` | `key`, `net`, `segments[]`（每段 4 个数字） | `showName`, `labelAt`, `note`（折线理由/障碍或拓扑证据，L-077）, 扩展 |
| `flags[]` | `key`, `type`, `net`, `x`, `y`, `rot`, `showName` | `note`（特殊旋转/目检说明）, 扩展 |
| `labels[]` | `net`, `x`, `y`, `rot` | 扩展（如 `key`, `align`） |
| `ncPins[]`（L-077 推荐扩展，可选） | — | 显式 NC 的 `REF.pin` 数组（如 `["SW1.2","SW1.4","SW2.2","SW2.4"]`）；不得出现在 `nets[].members`/导线端点；落盘须 `setNoConnect` 回读（AGENTS 17/19⑬） |
| `components[].internalConnectedPins`（L-077 推荐扩展，可选） | — | 内部短接组，如 `[["1","2"],["3","4"]]`；每组至多一个脚入网（AGENTS 17/19⑬） |

语义规则见第 2 节；错误/告警清单见 6.2。`ncPins` / `internalConnectedPins` 的 schema 声明与生成器/回读支持以 L-077 整改验收为准；在落地前可先作为扩展字段记录，但不得据此宣称已由 schema 强制。

### 3.4 `lceda-wiring-plan-v1`（[`wiring-plan.schema.json`](../schemas/wiring-plan.schema.json)）

**必填**：`schema` · `clusters`（非空；每项为完整 cluster-spec，含 `schema`）· `unresolved`（数组，可为空）
**可选**：`id` · `title` · `summary` · `stats` · `notes`

- 语义：cluster `id` 全计划唯一；`component.ref` 跨簇唯一；每簇递归执行 cluster-spec 全部检查（错误路径形如 `$.clusters[1].wires[0].segments[0]`）；同 `page` 的 `pageName` 不一致 → warning；cluster 重名 → warning。
- `unresolved[]`：字符串或非空对象（推荐 `{kind, reason, detail?}`）。

### 3.5 `lceda-cluster-to-pages-v1`（[`page-plan.schema.json`](../schemas/page-plan.schema.json)）

遵循 [`docs/cluster-to-pages-design.md`](cluster-to-pages-design.md) §9。**必填**：`schema` · `project` · `strategy` · `pages` · `expected`

| 字段 | 必填 | 说明 |
|---|---|---|
| `project.sourceProjectUuid` | ✔ | 原件 UUID（只读来源）；`sourcePath?` `copyProjectUuid?` `copyPath?` 可选/可空 |
| `strategy.pageCount` | ✔ | 必须等于 `len(pages)`（error） |
| `strategy.maxClustersPerPage` | ✔ | 每页簇数上限（超限 error；>3 告警，设计要求 2~3 簇/页） |
| `strategy.titleBlockPolicy` | ✔ | `only-detail-page`（至多一页 `showTitleBlock=true`，硬约束 13）· `all` · `none`；其他值仅告警 |
| `pages[].id/name` | ✔ | 页 ID 与页名（页 id 唯一、页名唯一） |
| `pages[].clusters` | ✔ | 簇 id 或簇名数组；一个簇只能属于一页（同页内不得重复） |
| `pages[].components` | ✔ | 原始位号 `orig_des`；一个器件只能属于一页 |
| `pages[].crossPageNets` | ✔ | 跨页网络名；不得新造（跨文件时校验必须存在于 wiring-plan 的 nets） |
| `pages[].showTitleBlock` | ✔ | 布尔 |
| `expected.{netCount,connCount,drcTotal}` | ✔ | 整数 ≥0；参考值，与 wiring-plan 不一致仅 **warning** |

- 专用明细页可表示为 `clusters: []`、`components: []`、`showTitleBlock: true` 的页（`only-detail-page` 允许 0 或 1 个 true；空簇页只有 `showTitleBlock=true` 才不告警）。
- `expected.connCount` = 各网络成员数之和；`netCount` = 去重后的网络名个数。

### 3.6 `lceda-connections-v1`（[`connections.schema.json`](../schemas/connections.schema.json)）

**必填**：`schema` · `nets`；**可选**：`title` · `id` · `description` · `requirementsId` · `notes`（以及任意扩展字段）

| 字段 | 必填 | 说明 |
|---|---|---|
| `schema` | ✔ | 固定为 `lceda-connections-v1` |
| `title` | 可选 | 标题/说明（如 `"Explicit connection spec for examples/wiring/simple.selection.json"`） |
| `nets[].name` | ✔ | 网络名；文档内唯一 |
| `nets[].members` | ✔ | 非空数组，成员为 `REF.pin`（如 `U1.1`、`J1.A1B12`）；成员不得重复，同一引脚至多属于一个 net |
| `nets[].type` | 可选 | 网络类别（自由词表，如 `power` / `ground` / `signal` / `bus` / `clock`） |

- 语义与其它文档的 `nets` **完全相同**（校验器复用同一 `_check_nets`）：`connections.net_duplicate`、`connections.net_member_duplicate`、`connections.pin_multi_net`；成员格式错误 → `schema.pattern`。
- 单独校验时只查文档内语义（无法验证位号/引脚是否存在）；与 selection 一起传入时校验每个成员必须解析到 `selection.components[].pins[]`（error：`cross.connection_ref_unknown` / `cross.connection_pin_unknown`）；若 selection 带 `nets`，网表不一致 → warning（`cross.connection_selection_mismatch`）。
- 与 wiring-plan 一起传入时校验网表是否被布线计划实现：连接网缺失（`cross.connections_net_missing`；若该网在 `wiring-plan.unresolved[]` 中会注明）、成员集合不同（`cross.connections_net_mismatch`）→ warning（与 `requirements.connections → wiring-plan` 口径一致）。
- 与 `requirements.connections` / `selection.nets` 的关系：三者是同一 `{name, members}` 约定的不同载体；`connections` 文档用于把网表从 selection 中独立出来，作为 `selection_to_wiring.py --connections FILE` 的显式输入（`examples/wiring/simple.connections.json` 即示例）。

### 3.7 `lceda-pipeline-run-v1`（[`pipeline-run.schema.json`](../schemas/pipeline-run.schema.json)）

`scripts/design/run_pipeline.py`（总编排）的产物 `<out-dir>/pipeline-summary.json`：**派生记录，不是新的设计输入**。**必填**：下表全部字段（`generated` 可为空数组）。可空：`requirements`（string\|null）、`clusterAssignment`（string\|null；未用 `--cluster-assign` 时为 `null`）、`wiredNets` / `wiringCrossings`（wiring-plan 无 `summary` 时为 `null`）、`generated[].js`（`--no-compose`/`--no-js` 时为 `null`）、`generated[].counts`（生成失败时可为 `null`）。

| 字段 | 类型 | 说明 |
|---|---|---|
| `schema` | const | `lceda-pipeline-run-v1` |
| `requirements` | string\|null | requirements 文档路径（`--requirements` 原样记录：相对 cwd 或绝对路径） |
| `selection` / `wiringPlan` / `pagePlan` | string | 写出的文档路径（相对 out-dir，如 `selection.json`） |
| `clusterAssignment` | string\|null | 可选：簇分配文件路径（`--cluster-assign`）；未使用为 `null` |
| `components` / `selectionNets` / `selectionUnresolved` | int ≥0 | selection 的器件数 / nets 数 / unresolved 数 |
| `clusters` | int ≥0 | wiring-plan.clusters 数量 |
| `wiredNets` | int\|null | wiring-plan.summary.wired_nets：各簇 nets 条目数之和（同一全局网跨簇各计一次） |
| `wiringUnresolved` | int ≥0 | wiring-plan.unresolved 数量 |
| `wiringCrossings` | int\|null | wiring-plan.summary.crossings：异网正交交叉（无节点）数量 |
| `pages` | int ≥0 | page-plan.pages 数量 |
| `generated[]` | array | 每簇生成结果（顺序同 wiring-plan.clusters；`--cluster` 过滤 / `--no-js` 时可少于 `clusters` 或为空数组） |

`generated[]` 每项 **7 个字段全必填**：`id`（簇 id 的字符串形式，generated 内唯一）、`spec`（写出的 cluster-spec JSON 路径）、`src`（`.src.js` 路径）、`js`（compose 后 `.js` 路径或 `null`）、`ok`（布尔）、`errors`（数组；对象 `{rule, msg}` 或字符串）、`counts`（`{components, wireGroups, segments, flags, labels}` 或 `null`）。

- **文档内语义**：`generated[].id` 重复 → error `pipelinerun.generated_id_duplicate`；`len(generated) > clusters` → error `pipelinerun.generated_count`；`generated[].ok=false` → warning `pipelinerun.generated_not_ok`；`0 < len(generated) < clusters` → warning `pipelinerun.generated_partial`（`--cluster` / `--no-js` 的合法子集）。
- **跨文件**（summary 与被引用文档一起传入时，如整目录或 `examples/**/*.json`）：按 summary 记录的路径解析 selection / wiring-plan / page-plan（及 `generated[].spec` 的 cluster-spec），对比 `components` / `selectionNets` / `selectionUnresolved`、`clusters` / `wiredNets` / `wiringUnresolved` / `wiringCrossings`、`pages` → 不一致为 error `cross.pipelinerun_selection_counts` / `cross.pipelinerun_wiring_counts` / `cross.pipelinerun_page_counts`；`generated[].id` 不在 wiring-plan 簇中 → error `cross.pipelinerun_generated_cluster`；`generated[].spec` 的 id 不符 → error `cross.pipelinerun_generated_spec`；`generated[].counts` 与 spec/簇实算不符 → warning `cross.pipelinerun_generated_counts`。被引用文档未传入 → 该检查 `skipped`（不算失败）。
- 示例见 `examples/pipeline/ldo-led/pipeline-summary.json` 与 `examples/pipeline/uno-like-clustered/pipeline-summary.json`（后者 `clusterAssignment` 指向 `examples/uno-r3/generic/uno-r3.clusters.json`）。

---

## 4. 端到端示例（同一份 fixture 也是测试数据）

下面的五段 JSON 与 [`tests/test_schema_validate.py`](../tests/test_schema_validate.py) 的 `make_*()` 完全对应：一个 **5V LED 指示板**（通用示例，`lcsc` 全为 `null`，不冒充 UNO，也不编造料号）。存成 5 个文件即可复现校验。

### 4.1 `01-requirements.json`

```json
{
  "schema": "lceda-requirements-v1",
  "id": "req-blinker-01",
  "title": "5V LED 指示板（通用示例）",
  "text": "用 2P 排针引入 5V 电源，经 1k 限流电阻点亮一颗红色 LED。",
  "power": {
    "rails": [{"name": "+5V", "voltage": 5, "current_mA": 20}, {"name": "GND", "voltage": 0}],
    "input": "外部 5V 电源（J1）"
  },
  "functions": [
    {"id": "F1", "kind": "led_indicator", "qty": 1, "params": {"color": "red", "forward_mA": 10}},
    {"id": "F2", "kind": "current_limit", "qty": 1, "params": {"resistance_ohm": 1000}},
    {"id": "F3", "kind": "power_header", "qty": 1, "params": {"pins": 2}}
  ],
  "interfaces": [{"id": "I1", "name": "PWR", "kind": "header-2p", "signals": ["+5V", "GND"]}],
  "constraints": [{"id": "C1", "kind": "layout", "text": "R1 与 D1 同页，串联在 +5V 与 GND 之间"}],
  "connections": [
    {"name": "+5V", "members": ["R1.1", "J1.1"]},
    {"name": "LED_A", "members": ["R1.2", "D1.1"]},
    {"name": "GND", "members": ["D1.2", "J1.2"]}
  ]
}
```

### 4.2 `02-selection.json`（节选：`components` 展示完整字段，`bom` 每行一个器件）

```json
{
  "schema": "lceda-selection-v1",
  "id": "sel-blinker-01",
  "requirementsId": "req-blinker-01",
  "components": [
    {
      "ref": "R1", "role": "led-resistor", "partKey": "RES_1K", "lcsc": null, "name": "1k 电阻",
      "mpn": null, "package": null, "symbol": null, "footprint": null, "libraryUuid": null,
      "pins": [{"n": "1", "name": "1", "x": -20, "y": 0, "side": "left"},
               {"n": "2", "name": "2", "x": 20, "y": 0, "side": "right"}],
      "reason": "限流电阻：5V - LED 压降约 2V，10mA 对应约 1k（示例值）。",
      "confidence": 0.9, "source": "catalog:example#RES_1K"
    },
    {
      "ref": "D1", "role": "led-indicator", "partKey": "LED_RED", "lcsc": null, "name": "红色 LED",
      "pins": [{"n": "1", "name": "A", "x": -20, "y": 0, "side": "left"},
               {"n": "2", "name": "K", "x": 20, "y": 0, "side": "right"}],
      "reason": "满足 F1 led_indicator。", "confidence": 0.85, "source": "catalog:example#LED_RED"
    },
    {
      "ref": "J1", "role": "power-header", "partKey": "HDR_1X02", "lcsc": null, "name": "2P 排针",
      "pins": [{"n": "1", "name": "1", "x": -20, "y": 10, "side": "left"},
               {"n": "2", "name": "2", "x": -20, "y": -10, "side": "left"}],
      "reason": "满足 F3 power_header，引入 +5V/GND。", "confidence": 0.9, "source": "catalog:example#HDR_1X02"
    }
  ],
  "bom": [
    {"ref": "R1", "partKey": "RES_1K", "lcsc": null, "name": "1k 电阻", "qty": 1, "role": "led-resistor"},
    {"ref": "D1", "partKey": "LED_RED", "lcsc": null, "name": "红色 LED", "qty": 1, "role": "led-indicator"},
    {"ref": "J1", "partKey": "HDR_1X02", "lcsc": null, "name": "2P 排针", "qty": 1, "role": "power-header"}
  ],
  "assumptions": ["示例为通用教学案例，不对应真实工程；lcsc 留 null 表示未选料号。"],
  "unresolved": [],
  "nets": [
    {"name": "+5V", "members": ["R1.1", "J1.1"]},
    {"name": "LED_A", "members": ["R1.2", "D1.1"]},
    {"name": "GND", "members": ["D1.2", "J1.2"]}
  ]
}
```

### 4.3 `03-connections.json`（可选：显式连接规格，与 `selection.nets` 同网表）

```json
{
  "schema": "lceda-connections-v1",
  "title": "5V LED 指示板显式连接规格（通用示例）",
  "nets": [
    {"name": "+5V", "members": ["R1.1", "J1.1"], "type": "power"},
    {"name": "LED_A", "members": ["R1.2", "D1.1"], "type": "signal"},
    {"name": "GND", "members": ["D1.2", "J1.2"], "type": "ground"}
  ]
}
```

`title` 与 `nets[].type` 都可省略；`nets` 必填。`members` 的 6 个 `REF.pin` 全部能在 `02-selection.json` 中找到；网名/成员与 `selection.nets` 以及 `04-wiring-plan.json` 各簇 `nets` 的并集一致。

### 4.4 `04-wiring-plan.json`（两个簇：`c-led` 在第 1 页，`c-conn` 在第 2 页；`+5V`/`GND` 跨页）

```json
{
  "schema": "lceda-wiring-plan-v1",
  "id": "wp-blinker-01",
  "clusters": [
    {
      "schema": "lceda-cluster-spec-v1", "id": "c-led", "name": "LED 指示簇",
      "page": 1, "pageName": "指示灯页", "box": [0, 0, 200, 140],
      "components": [
        {"ref": "R1", "partKey": "RES_1K", "lcsc": null, "name": "1k 电阻", "x": 60, "y": 60, "rotation": 0,
         "pins": [{"n": "1", "x": -20, "y": 0, "side": "left"}, {"n": "2", "x": 20, "y": 0, "side": "right"}]},
        {"ref": "D1", "partKey": "LED_RED", "lcsc": null, "name": "红色 LED", "x": 120, "y": 60, "rotation": 0,
         "pins": [{"n": "1", "name": "A", "x": -20, "y": 0, "side": "left"}, {"n": "2", "name": "K", "x": 20, "y": 0, "side": "right"}]}
      ],
      "nets": [
        {"name": "+5V", "members": ["R1.1"]},
        {"name": "LED_A", "members": ["R1.2", "D1.1"]},
        {"name": "GND", "members": ["D1.2"]}
      ],
      "wires": [
        {"key": "w_r1_5v", "net": "+5V", "segments": [[40, 60, 20, 60]]},
        {"key": "w_led_a", "net": "LED_A", "segments": [[80, 60, 100, 60]]},
        {"key": "w_gnd", "net": "GND", "segments": [[140, 60, 160, 60]]}
      ],
      "flags": [
        {"key": "F_5V", "type": "Power", "net": "+5V", "x": 20, "y": 60, "rot": 0, "showName": true},
        {"key": "F_GND", "type": "Ground", "net": "GND", "x": 160, "y": 60, "rot": 0, "showName": true}
      ],
      "labels": [{"net": "LED_A", "x": 90, "y": 60, "rot": 0}]
    },
    {
      "schema": "lceda-cluster-spec-v1", "id": "c-conn", "name": "电源排针簇",
      "page": 2, "pageName": "接口页", "box": [0, 0, 120, 120],
      "components": [
        {"ref": "J1", "partKey": "HDR_1X02", "lcsc": null, "name": "2P 排针", "x": 60, "y": 60, "rotation": 0,
         "pins": [{"n": "1", "x": -20, "y": 10, "side": "left"}, {"n": "2", "x": -20, "y": -10, "side": "left"}]}
      ],
      "nets": [{"name": "+5V", "members": ["J1.1"]}, {"name": "GND", "members": ["J1.2"]}],
      "wires": [
        {"key": "w_j1_5v", "net": "+5V", "segments": [[40, 70, 20, 70]]},
        {"key": "w_j1_gnd", "net": "GND", "segments": [[40, 50, 20, 50]]}
      ],
      "flags": [
        {"key": "F_5V_2", "type": "Power", "net": "+5V", "x": 20, "y": 70, "rot": 0, "showName": true},
        {"key": "F_GND_2", "type": "Ground", "net": "GND", "x": 20, "y": 50, "rot": 0, "showName": true}
      ],
      "labels": []
    }
  ],
  "unresolved": [],
  "summary": {"clusterCount": 2}
}
```

坐标自检：R1.1 世界 `(40,60)` = 导线 `w_r1_5v` 起点；R1.2 `(80,60)` ↔ D1.1 `(100,60)` 由 `w_led_a` 相连；D1.2 `(140,60)` → `(160,60)` = `F_GND` 锚点（单段直连，水平来线、Ground rot0 本体朝下，不与来线同侧）；`F_5V` 锚点 `(20,60)` 是 `w_r1_5v` 端点且不压器件引脚；标签 `(90,60)` 在 `w_led_a` 上。

> L-077 修订说明：本示例 `w_gnd` 已由旧两段折线改为单段直连（`D1.2(140,60)→F_GND(160,60)`），以符合“单脚—单 flag 默认单段直线”；`tests/test_schema_validate.py` 的 `make_cluster_led()` 夹具同步由测试 owner 负责（若某时点仍保留旧折线 `[[140,60,160,60],[160,60,160,40]]`、`F_GND@(160,40)`，那只是 schema 结构回归数据，不代表推荐布线）。

### 4.5 `05-page-plan.json`

```json
{
  "schema": "lceda-cluster-to-pages-v1",
  "project": {
    "sourceProjectUuid": "example-source-uuid",
    "sourcePath": "examples/blinker/project.eprj3",
    "copyProjectUuid": "example-copy-uuid",
    "copyPath": "examples/blinker/copy.eprj3"
  },
  "strategy": {"pageCount": 2, "maxClustersPerPage": 3, "titleBlockPolicy": "only-detail-page"},
  "pages": [
    {"id": "P1", "name": "指示灯页", "clusters": ["c-led"], "components": ["R1", "D1"],
     "crossPageNets": ["+5V", "GND"], "showTitleBlock": false},
    {"id": "P2", "name": "接口页", "clusters": ["c-conn"], "components": ["J1"],
     "crossPageNets": ["+5V", "GND"], "showTitleBlock": false}
  ],
  "expected": {"netCount": 3, "connCount": 6, "drcTotal": 0}
}
```

`netCount=3`（`+5V`、`LED_A`、`GND`）；`connCount=6`（1+2+1 + 1+1）；跨页网络 = `+5V`、`GND`（成员出现在 ≥2 页）。

### 4.6 校验

```powershell
python scripts/design/schema_validate.py 01-requirements.json 02-selection.json 03-connections.json 04-wiring-plan.json 05-page-plan.json
# PASS ... [lceda-requirements-v1]  (0 error(s), 0 warning(s)) ×5
# PASS cross requirements -> selection -- selection.requirementsId == requirements.id ('req-blinker-01')
# PASS cross connections -> selection
# PASS cross connections -> wiring-plan
# PASS cross requirements.connections -> wiring-plan
# PASS cross selection -> wiring-plan
# PASS cross wiring-plan -> page-plan
# Summary: 5 file(s), 5 passed, 0 failed; 0 error(s), 0 warning(s)
```

也可把五份文件放进同一目录后传目录：`python scripts/design/schema_validate.py <dir>`（目录默认只展开一层 `*.json`，加 `--recursive`/`-r` 才递归）。`connections` 是可选的：不传也能校验，只是少了 `connections -> selection` / `connections -> wiring-plan` 两项检查。若目录里还有 `run_pipeline.py` 写出的 `pipeline-summary.json`（`lceda-pipeline-run-v1`），它会与同目录的 selection / wiring-plan / page-plan 做计数一致性检查。

---

## 5. 校验器用法

```text
python scripts/design/schema_validate.py <doc.json | dir | glob> [more ...] [--recursive] [--strict] [--json] [--no-cross]
python scripts/design/schema_validate.py --schema requirements <doc.json>   # 强制 schema（id 或短名）
python scripts/design/schema_validate.py --list                             # 列出已知 schema id
python scripts/design/schema_validate.py "examples/**/*.json"               # glob（含 ** 时递归展开，只取文件）
python scripts/design/schema_validate.py --recursive examples               # 目录递归展开 **/*.json
```

- **输入展开**：普通文件按原样校验；目录默认 `*.json`（`--recursive`/`-r` 时 `**/*.json`，按路径排序、只取文件）；含 `*`/`?`/`[` 的参数按 glob 展开（`**` 递归，如 `examples/**/*.json`），不匹配任何文件 → `io` 错误（exit 1）；重复的解析路径只校验一次（先出现者为准）。
- **schema 自动识别**：读取文档的 `schema` 字段；缺失/未知 → `schema.missing` / `schema.unknown`（列出已知 id）。
- **退出码**：`0` 无 error（warning 不致命）；`1` 有 error（含文件不存在 / JSON 解析失败 / `--strict` 下有 warning）；`2` 命令行用法错误。
- **`--strict`**：warning 也判失败（用于对 warning 清零的验收场景）。
- **`--json`**：stdout 输出机器可读报告：
  ```json
  {"ok": true, "strict": false,
   "files": [{"path": "...", "schema": "lceda-wiring-plan-v1", "ok": true, "errors": [], "warnings": []}],
   "crossChecks": [{"name": "wiring-plan -> page-plan", "detail": "...", "ok": true, "errors": [], "warnings": []}],
   "summary": {"files": 2, "passed": 2, "failed": 0, "errors": 0, "warnings": 0}}
  ```
  每条 issue 形如 `{"rule": "cluster.grid", "path": "$.wires[0].segments[0]", "message": "..."}`。
- **`--no-cross`**：只做单文档校验（跳过跨文件检查）。
- **`--schema-dir DIR`**：指定 `*.schema.json` 所在目录（默认仓库 `schemas/`）。
- 纯标准库：`python -S scripts/design/schema_validate.py <doc>` 也能跑（测试里已覆盖）。

### 5.1 两层校验

1. **Schema 层**：校验器直接读取 `schemas/*.schema.json`，实现 draft 2020-12 子集（`$ref` 含 `wiring-plan → cluster-spec.schema.json` 文件引用、`type`、`required`、`properties`、`items`、`minItems/maxItems`、`minLength`、`minimum/maximum`、`pattern`、`enum`、`const`、`minProperties`、`oneOf`、`anyOf`、`allOf`、`uniqueItems`）。修改 schema 即生效，校验器不硬编码字段表。
2. **语义层**（仅在 schema 层无错时执行）与**跨文件层**（见 5.3）。

### 5.2 语义规则速查

| 范围 | error（exit 1） | warning（默认不致命） |
|---|---|---|
| 通用 | `schema.*`（required/type/enum/pattern/min*/oneOf…）、`schema.missing/unknown/root`、`io` | — |
| requirements | `rail_duplicate` `function_id_duplicate` `interface_id_duplicate` `constraint_id_duplicate` `net_duplicate` `net_member_duplicate/format` `pin_multi_net` | — |
| selection | `component_ref` `pin_duplicate` `bom_unknown_ref` `bom_duplicate_ref` `bom_qty` `net_*` `pin_multi_net` | `bom_coverage`、`placeholder_lcsc` |
| connections | `net_duplicate`、`net_member_duplicate/format`、`pin_multi_net` | — |
| cluster-spec | `grid`（锚点/导线端点/flag/label）、`box`、`component_ref`、`pin_duplicate`、`pin_coincide`、`wire_key_duplicate`、`wire_net_unknown`、`wire_orthogonal`、`wire_zero`、`wire_cycle`、`wire_disconnected`、`segment_duplicate`、`segment_overlap`、`endpoint_on_segment`、`flag_key_duplicate`、`flag_net_unknown`、`flag_coincide`、`flag_pin_coincide`、`flag_anchor`、`label_net_unknown`、`label_coincide`、`net_duplicate`、`net_member_duplicate/format/ref/pin`、`pin_multi_net` | `pin_grid`（引脚绝对坐标 off-grid）、`outside_box`、`label_on_pin`、`label_on_flag`、`label_off_wire` |
| wiring-plan | `cluster_id_duplicate`、`component_ref_duplicate`（+ 每簇的 cluster 规则） | `cluster_name_duplicate`、`page_name_mismatch` |
| page-plan | `page_count`、`page_id_duplicate`、`page_name_duplicate`、`duplicate_entry`、`cluster_duplicate`、`component_duplicate`、`max_clusters`、`titleblock_policy` | `max_clusters_gt3`、`clusters_gt3`、`empty_page`、`titleblock_policy_unknown`、`drc_expected` |
| pipeline-run | `generated_id_duplicate`、`generated_count`（`len(generated) > clusters`） | `generated_not_ok`（某簇 `ok=false`）、`generated_partial`（`0 < len(generated) < clusters`） |

> 所有规则名前都带 scope 前缀，如 `cluster.flag_anchor`、`selection.bom_qty`、`pageplan.page_count`；实际 message 为英文、带具体坐标/位号/网络名。

### 5.3 跨文件检查（把相关文件一起传入时自动执行）

| 配对 | 检查 | 级别 |
|---|---|---|
| requirements ↔ selection | `selection.requirementsId == requirements.id` | error（`cross.requirements_id`） |
| connections ↔ selection | `connections.nets[].members` 的每个 `REF.pin` 必须解析到 selection 的 `components[].pins[]`（`cross.connection_ref_unknown` / `cross.connection_pin_unknown`）；若 selection 带 `nets`：网名/成员不一致（`cross.connection_selection_mismatch`） | error / warning |
| connections ↔ wiring-plan | 每条连接网络的实现情况：wiring-plan 中缺该网（`cross.connections_net_missing`，若在 `unresolved[]` 中会注明）、成员集合不同（`cross.connections_net_mismatch`） | warning |
| selection ↔ wiring-plan | 器件 ref 必须在 selection 中（`cross.selection_ref`）；`partKey` 一致（`cross.partkey_mismatch`）；簇内引脚号必须存在于 selection 引脚（`cross.pin_unknown`）；selection 有而簇未列 → `cross.pin_missing` | error / warning |
| selection ↔ wiring-plan | 若 selection 有 `nets`：网名缺失（`cross.selection_net_missing`）、成员集合不同（`cross.selection_net_mismatch`） | warning |
| requirements.connections ↔ wiring-plan | 经 `selection.requirementsId` 配对；网名/成员不一致（`cross.connection_net_*`） | warning |
| wiring-plan ↔ page-plan | 页引用的簇必须按 id 或 name 解析到（`cross.unknown_cluster` / `cross.ambiguous_cluster`）；每簇恰好一页（`cross.cluster_multi_page`、`cross.unassigned_cluster`）；`pages[].components` 必须等于该页簇器件并集（`cross.page_component_missing/extra`）；所有器件必须上页（`cross.unassigned_component`）；`crossPageNets` 必须是已定义网络（`cross.crosspage_unknown_net`） | error |
| wiring-plan ↔ page-plan | `crossPageNets` 与「真实跨页」不一致（`cross.crosspage_not_on_page` / `cross.crosspage_missing`）；`expected.netCount` / `expected.connCount` 与 wiring-plan 实算不一致（`cross.expected_netcount` / `cross.expected_conncount`） | warning |
| pipeline-run ↔ 被引用文档 | 按 summary 记录的 `selection` / `wiringPlan` / `pagePlan` 路径解析到同传的文档：`components`/`selectionNets`/`selectionUnresolved`、`clusters`/`wiredNets`/`wiringUnresolved`/`wiringCrossings`、`pages` 与实算不一致（`cross.pipelinerun_selection_counts` / `cross.pipelinerun_wiring_counts` / `cross.pipelinerun_page_counts`）；`generated[].id` 不在 wiring-plan 簇中（`cross.pipelinerun_generated_cluster`）；`generated[].spec` 的 id 不符（`cross.pipelinerun_generated_spec`）；`generated[].counts` 与 spec/簇实算不符（`cross.pipelinerun_generated_counts`） | error / warning |

**配对规则（多份同类文档同传时）**：requirements↔selection 按 `requirementsId == id` 配对（仅当各只有 1 份且 id 不符时才报 mismatch，多份时不匹配的视为无关示例并 `skipped`）；selection↔wiring 按评分选最像来源的一份——优先 ref 集合完全相等，其次 `partKey` 一致数、对称差小、共享 ref 多、`selection.nets` 成员吻合（共享 ref 为 0 且有多份 → skip）；connections↔selection 取「成员全部可解析」且共享 ref 最多的一份；connections↔wiring 取「网名+成员精确吻合数」最多、ref 集合相等、共享 ref 最多的一份（共享 ref 为 0 且有多份 → skip）；wiring↔page-plan 取能解析到最多簇引用的一份（0 且有多份 → skip）；pipeline-run↔被引用文档**不靠猜测**：按 summary 里记录的路径（相对 summary 所在目录、或相对 cwd/绝对路径）精确解析到同传的报告，被引用文档未传入则该检查 `skipped`。因此把多组互不相关的示例一起校验不会产生误报；**要跨文件校验某一组，把该组相关文件一起传入即可**。`--no-cross` 可完全关闭。

### 5.4 校验器**不**做什么（边界）

- 不调用 EDA API、不读写工程、不跑 DRC、不判断电路功能/选型正确性、不校验料号真伪、不查器件目录（`partKey`/`lcsc` 与 catalog 的一致性由 T2/T5 自己保证）。
- 不检查导线是否真的接到引脚（只检查 `net.members` 引用的 `REF.pin` 存在且唯一归属；UNO 抽取中 stub 首端与引脚世界坐标是否一致由 T4/T5 的生成期断言与落盘后审计负责）。
- 不检查同页不同簇之间、跨簇的引脚/标签/导线碰撞（每簇独立校验；整页碰撞与几何由 `preflight`、`wire-audit`、`check-coincide` 负责）。
- `box` 越界、标签不在导线上、引脚 off-grid 只是 warning；`expected.*` 与 wiring-plan 不一致也只是 warning（最终以基线快照与 `netMap` 逐键 diff 为准）。
- 不检查 `flags[].showName` 的可见性语义、`Power/Ground` 放置是否符合「共享/就近」规范（属生成器与审计职责）。

---

## 6. 安全边界（必须遵守）

1. **格式与校验通过只是离线第一道闸**，不代表可写入 EDA、不代表业务成功；`invoke` 的 `ok:true` 也只代表 JS 跑完。
2. **原件只读、写操作只在副本**；写前必须有完整备份 + `snapshot.js` 四件套基线 + `page-plan` 预检；单写者串行、不并发写；用户确认后才执行（E37 未授权前只读）。
3. **生成期断言先于写**（AGENTS 19/20）：任何落盘脚本在调用 `create/modify/save` 前必须用 `scripts/lib/preflight.js` 断言 5 栅格、正交非零、组语义（首段带 net/并入段不带）、冲突、重合、符号（类型/rot 枚举/文字偏移/锚点）、朝向（电容竖直、电阻横向）、标签成列、不越框；并按 L-077 增补断言 **netflag 本体背向最后一段来线、单脚—单 flag 单段直线、电容按 world pin 与网络判极性（非地端在上、GND 在下）、内部短接 canonical+NC 回读、折线理由**（AGENTS 19 ⑩~⑮）；`errors[]` 非空立即中止（不 create、不 save）。本校验器**不替代** preflight，只做更早的离线 schema/语义拦截；上述新增断言的共享实现以整改验收为准。
4. **写后必须回读验收**：源 LINE 真几何（`wire-graph-audit.js`）、`wire-audit.js`、`check-coincide`、`blind-check`、`round-accept.py`、`netMap` 逐键 diff、DRC、`renderRegion` 目检、重开复核；写操作后立即回读不可信（Source 异步 1~2 秒）。**L-077：真落盘 ≠ 可读性/极性合格**——`netMap` 与 expected 一致 + DRC 0 + `round-accept` PASS 仍可能同时存在 flag 本体压线、电容上下颠倒、无意义折线、内部短接脚外部并线；必须叠加 ⑩~⑭ 机判与渲染目检，且 expected 连接数按 canonical（内部短接余脚不计入必需连接）生成，避免 expected 自证循环。审查证据见 `design/esp32c3-minimal/review/REVIEW.md`。
5. **不修改用户原始工程、不自动执行 E37 或任何新 E 编号、不虚构 API**；`AnalogGround`/`ProtectGround` 写入与几何未实测（E26），落盘前先探针。
6. **不编造料号**：`lcsc` 无证据写 `null` 或记入 `unresolved`；`C000000` 只能作明确标注的示例占位。
7. T1 本次只新增 `schemas/`、`scripts/design/schema_validate.py`、`tests/test_schema_validate.py`、`docs/generic-schematic-format.md`；未改 EDA 工程、未改 `docs/log.md` / `docs/execution-plan.md` / `docs/cli-playbook.md` / 其他 agent 文件。

---

## 7. UNO R3 经验抽取

### 7.1 数据来源与已验证事实（只读）

| 文件 | 提供什么 | 关键事实 |
|---|---|---|
| `design/uno-probeD.json` | 20 种器件的 `lcsc`、`name`、`libraryUuid`、`symbolUuid`、`bbox`、`pins[{n,name,x,y,side}]` | 全部引脚偏移为 5 的倍数；引脚坐标即**未旋转**符号偏移 |
| `design/uno-plan.json` | 30 个器件（`ref,key,name,lcsc,x,y`）+ 137 个 stub + 38 个网络 | stub = `{ref,pin,net,x1,y1,x2,y2}`；137 个 pin 连接 |
| `design/uno-cluster-plan.json` | 8 个簇（`id,name,members,box,title,title_xy`）+ 30 器件 + 137 stub | 簇框含 `.5`（如 `[331,493.5,529,753]`），故 box 不强制 5 栅格 |
| `design/uno-multipage-plan-v5.json` | 3 页（P1 8 器件/34 stub、P2 10/24、P3 12/79）、30 器件、137 stub、38 网络 | 30 个位号跨页唯一；每页 stub 两端点全 5 栅格、无重复/重叠 |
| `design/uno-mp-geom-v6-virtual.json` | 每页 `comps[]`（含 `rotation` 与**世界**引脚）、`wires[]`（`id:"syn:REF.pin"`, `net`, `segs`）、`labels[]`（`text,x,y,rot`） | 150/150 引脚满足 `world = anchor + R(rot)·pin`；标签全 5 栅格、无重合、不压引脚；stub 无重复/重叠/端点压线 |
| `design/uno-layout-v6-positions.json` | `positions[ref] = {x,y,rot}` | 可作 rotation 的备用来源（v5 multipage-plan 本身**没有** rotation） |

**基线口径**：UNO R3 四页工程为 **38 网络 / 137 连接**（AGENTS 第六节）；137 个 stub 即 137 个引脚连接，每个 stub 是一条独立的 2 点 wire；同一网络的多根 stub 是**多条** `wires[]` 条目（同 `net`、不同 `key`），不能合并成一棵树。

### 7.2 UNO 字段 → 通用字段映射

| UNO 来源 | 通用格式 |
|---|---|
| `uno-plan.components[].{ref,key,name,lcsc,x,y}` | `cluster.components[].{ref, partKey:key, name, lcsc, x, y}` |
| `probeD.dev[key].pins[]`（`n,name,x,y,side`） | `cluster.components[].pins[]`（未旋转，同 selection） |
| `uno-mp-geom-v6-virtual` `comps[].rotation`（或 `uno-layout-v6-positions.positions[ref].rot`） | `components[].rotation` |
| `stubs[]` / v6 `wires[].{id,net,segs}` | `wires[] = {key: id, net, segments: segs}`（一 stub 一 wire） |
| `stubs[].{ref,pin,net}` | `nets[] = {name: net, members: ["ref.pin", ...]}` |
| `labels[]`（`text,x,y,rot`） | `labels[] = {net: text, x, y, rot}` |
| 真实工程中的 Power/Ground 符号（AGENTS 15/17） | `flags[] = {key, type, net, x, y, rot, showName}` |
| `uno-cluster-plan` / `multipage-v5` 的 `clusters[].{id,name,members,box}` | cluster `{id, name, box, components}` |
| `multipage-v5 pages[].{tag,name,components}` + 簇 id | `page-plan.pages[].{id: tag, name, clusters, components}` |
| `expected` | `page-plan.expected = {netCount: 38, connCount: 137, drcTotal: 0}` |

### 7.3 留在通用格式之外（UNO / 布局特化）

- 器件目录（`scripts/design/catalog/parts.json`、probeD 的 `bbox`/`libraryUuid`/`symbolUuid`）：`partKey` 引用它；cluster-spec 只要求 `partKey/name/lcsc`（后两者可空），不内嵌目录。
- 布局算法参数：`rowA_top`、`row_gap`、`pad`、`x0/x1`、`stub_length 60`、`gap 30`、`min_clearance`、`page_size [1170,825]`、`region [20,20,1150,760]`、`title_xy`、标题文本、`coverage/minClearance/gaps` 报告 —— 这些是布局/规划器内部参数，不是通用契约。
- 标题栏/明细页：UNO 实际是 3 张电路页 + 1 张专用明细页（P4 `showTitleBlock=true`），电路页 `false`（硬约束 13）。通用 page-plan 用 `showTitleBlock` + `titleBlockPolicy` 表达；专用明细页可写成 `clusters: []`、`components: []`、`showTitleBlock: true` 的页（校验器允许，`only-detail-page` 下 0 或 1 个 true 均可）。
- 「每页 2~3 簇」「去耦跟随 IC」「跨页网络最小化」等分页规则由 `strategy.maxClustersPerPage` 与 T4 的 `cluster_to_pages.py` 落实，schema 不硬编码（`maxClustersPerPage > 3` 仅告警）。

### 7.4 已知缺口 / 未验证

- probeD **没有** footprint / package / mpn 证据 → selection 中这些字段为 `null`；示例不编造。
- `uno-multipage-plan-v5.json` **没有** rotation 字段 → 抽取时必须从 `uno-mp-geom-v6-virtual.json` 或 `uno-layout-v6-positions.json` 取，否则旋转后的引脚世界坐标会对不上 stub。
- `uno-mp-geom-v6-virtual.json` 里所有网络（含 GND/+5V）都是文本 `labels`；真实工程按 AGENTS 15/17 用 netflag。`flags[]` 的最终取舍由生成层决定（本格式两者都支持；校验器不强制「电源必须用 flag」）。
- `AnalogGround` / `ProtectGround` 仅 API 枚举确认，写入与几何未实测（E26）。
- 校验器不验证「wire 首端是否正好落在引脚世界坐标上」；这依赖 T4 抽取与 T5 生成期断言 + 落盘后 `wire-audit`/`netMap`/DRC 验收。
- 跨页网络清单必须由 wiring-plan 实算（成员出现在 ≥2 页）后写入 page-plan；校验器只做 warning 级一致性检查。
- 未验证：真实 EDA 写入（T1 只读）；T2~T5 的端到端联合运行由 lead 集成验收。
- **L-077 规范修订（v1.3）的落地边界**：`ncPins`/`internalConnectedPins` 的 schema 字段、共享 preflight 的 flag 本体/直连/电容极性/内部短接检查、`selection_to_wiring` 电容默认方向（旧默认 `rot90` 与本库 `pin1=(-20,0)` 组合会 pin1 朝下）与示例夹具同步，均属另行整改验收项；在这些实现验收前，schema 校验 PASS 不代表上述条款已检查。本轮仅修订规范文档，ESP32-C3 工程未修复（L-077 审查结论）。

### 7.5 联调实测（2026-12-20，只读）

| 命令 | 结果 |
|---|---|
| `python tests/test_schema_validate.py` | `Ran 195 tests ... OK`，exit 0 |
| `python scripts/design/schema_validate.py examples/requirements/uno-like.json examples/selection/uno-like.selection.json examples/uno-r3/generic/uno-r3.clusters.json examples/uno-r3/generic/page-plan.json` | 4 files passed，**0 error / 0 warning**；4 项跨文件检查全 PASS（selection↔wiring 30 shared refs / 30 partKey match / exact ref set；wiring↔page-plan 8 cluster refs matched） |
| 上述 UNO 回归示例的计数（由 wiring-plan 实算） | 8 簇、38 个去重网络、137 个成员、119 条 wire、99 个 label、21 个 flag、0 unresolved；3 页（P1 2 簇/8 器件、P2 3/10、P3 3/12）；`expected = {38, 137, 0}` 与实算一致 |
| `python scripts/design/schema_validate.py examples/requirements examples/selection examples/wiring examples/generator examples/uno-r3/generic` | 12 files passed，**0 error / 1 warning**（唯一 warning：`unroutable.wiring-plan.json` 故意留下的 `TRAP_NET` 未布线，`cross.selection_net_missing`，符合预期）；exit 0 |
| `python scripts/design/schema_validate.py "examples/**/*.json"`（等价于 `--recursive examples`） | **30 files passed，0 failed；0 error / 1 warning**（唯一 warning 仍是上述 `TRAP_NET`，`cross.selection_net_missing`），exit 0。两份 `examples/pipeline/*/pipeline-summary.json` 以 `lceda-pipeline-run-v1` 通过，并各自 `PASS cross pipeline-run -> referenced docs -- paired with: selection, wiring-plan, page-plan`（0 error / 0 warning；ldo-led 5 器件/4 nets/1 簇/1 页，uno-like-clustered 30 器件/38 nets/8 簇/84 wired-net 条目/54 crossings/3 页，`generated[]` 计数与 spec/簇一致） |
| 上述全量示例中的 `examples/wiring/simple.connections.json` | PASS（`lceda-connections-v1`）；`connections -> selection` 配对 `simple.selection.json`（3 shared refs，7/7 members resolve），`connections -> wiring-plan` 配对 `simple.wiring-plan.json`（3/3 net(s) match exactly，exact ref set: yes），均 0 error / 0 warning |
| `python -S scripts/design/schema_validate.py <doc.json>` | exit 0（证明纯标准库） |

说明：多份示例同传时，跨文件配对按 5.3 的规则自动选择来源（例如 `simple`/`multi-cluster`/`unroutable` 三个 wiring 示例复用同一批位号 `U1/R1/C1`，仍能各自配到自己的 selection）；pipeline-run 按 summary 记录的路径精确配对；无关示例以 `skipped` 标注而不是报错。

---

## 8. 文件清单与复现

| 文件 | 作用 |
|---|---|
| [`schemas/requirements.schema.json`](../schemas/requirements.schema.json) | `lceda-requirements-v1` |
| [`schemas/selection.schema.json`](../schemas/selection.schema.json) | `lceda-selection-v1` |
| [`schemas/connections.schema.json`](../schemas/connections.schema.json) | `lceda-connections-v1`（可选显式网表 `{title?, nets:[{name,members,type?}]}`） |
| [`schemas/cluster-spec.schema.json`](../schemas/cluster-spec.schema.json) | `lceda-cluster-spec-v1` |
| [`schemas/wiring-plan.schema.json`](../schemas/wiring-plan.schema.json) | `lceda-wiring-plan-v1`（`clusters[]` 通过 `$ref` 引用 cluster-spec schema） |
| [`schemas/page-plan.schema.json`](../schemas/page-plan.schema.json) | `lceda-cluster-to-pages-v1` |
| [`schemas/pipeline-run.schema.json`](../schemas/pipeline-run.schema.json) | `lceda-pipeline-run-v1`（`run_pipeline.py` 的 `pipeline-summary.json` 运行摘要） |
| [`scripts/design/schema_validate.py`](../scripts/design/schema_validate.py) | 校验器（schema 子集 + 语义 + 跨文件；可作库导入：`validate_documents` / `run_validation` / `main`） |
| [`tests/test_schema_validate.py`](../tests/test_schema_validate.py) | 195 个用例：7 类合法最小例 + 端到端（含 connections）+ pipeline-run（schema/语义/计数跨文件/glob/`--recursive`）+ 缺必填/类型/枚举/网格/正交/连通/成员引用/重合/跨文件/CLI 退出码/`--strict`/`--json`/`python -S` |

```powershell
python tests/test_schema_validate.py
# Ran 195 tests ... OK   (exit 0)

# 校验任意阶段文档（单份或一组）
python scripts/design/schema_validate.py examples/requirements/uno-like.json examples/selection/uno-like.selection.json
python scripts/design/schema_validate.py examples/wiring/simple.connections.json examples/wiring/simple.selection.json examples/wiring/simple.wiring-plan.json
python scripts/design/schema_validate.py examples/wiring/simple.selection.json examples/wiring/simple.wiring-plan.json
python scripts/design/schema_validate.py examples/uno-r3/generic/uno-r3.clusters.json examples/uno-r3/generic/page-plan.json
python scripts/design/schema_validate.py examples/pipeline/ldo-led
python scripts/design/schema_validate.py "examples/**/*.json"     # 递归全量（glob 或 --recursive examples）
python scripts/design/schema_validate.py --json <doc.json>
```

兄弟阶段（T2~T5 维护）：`scripts/design/requirements_to_selection.py`、`scripts/design/selection_to_wiring.py`、`scripts/design/uno_to_generic.py`、`scripts/design/cluster_to_pages.py`、`scripts/design/cluster_generator.py`、`scripts/templates/cluster-apply.src.js`；目录/示例见 `scripts/design/catalog/`、`examples/`。

---

## 9. L-079 可读性与同族一致性增补（2026-12-20）

本轮输入是 ESP32-C3 终态上的 7 项用户反馈；规范侧新增 AGENTS 约束 19 ⑯~㉑ 与约束 22，数据契约/生成器同步如下（**只改共享工具与规范；真实 C3 工程未改，登记 E42/B-21**）：

| 问题 | 机判规则/错误码 | 数据/模板落点 |
|---|---|---|
| 标签覆盖器件引脚或本体 | ⑯ `assertLabelClearance`：`LABEL_TEXT_OVERLAPS_PIN` / `_COMPONENT` / `_LABEL`（近似文字框=锚点起算 4.6×字符数×字号10，组件 pin hull+4pad；rot90/270 留目检） | `SPEC.labels`/`wires` 无新必填字段；生成器/模板静态调用 |
| 并排电容 GND 符号偏侧/折线 | ⑰ `assertCapGroundRow`：`CAP_GND_FLAG_NOT_CENTERED` / `CAP_GND_NODE_DOGLEG` | 共享 Ground flag 锚点须在同排电容 GND 脚水平中点；导线组保持同 y |
| 去耦电容放到芯片下方/对侧 | ⑱ `assertDecouplingCapSide`：`DECOUPLING_CAP_WRONG_SIDE` | 由同网 `Power` flag 识别电源网、从芯片 worldPins 推侧别；电容 anchor 须落在电源脚同侧外沿 |
| 按键内部短接代表脚选错侧 | ⑲ `assertInternalShortRepresentative`：`INTERNAL_SHORT_REPRESENTATIVE_NOT_NEAREST`（按该网其余成员质心曼哈顿距离，而非“到任一成员最近”） | `components[].internalConnectedPins` 已有；NC 余脚见 17/⑬ |
| 库符号继承非默认字号 | ⑳ `assertDefaultFont`：`ATTR_FONT_NOT_DEFAULT`；模板 CREATE 自动 `modify(id,{fontSize:null})` 后回读，KEEP/postSave 只读校验 | 属性元数据来自真实 EDA 回读，离线 spec 无字体字段；结果写 `fontOps/fontReadback/readback.fonts` |
| 同族开关网络布线/标签侧别不一致 | ㉑ `assertSwitchNetStyle`：`SWITCH_NET_APPROACH_AGAINST_NET` / `SWITCH_NET_APPROACH_SIDE_INCONSISTENT` / `SWITCH_NET_LABEL_SIDE_INCONSISTENT` | `SPEC.labels[].wire` 关联导线组，配合带开关的 SPEC 与 label 判定 |

校验口径：上述规则在 `scripts/lib/preflight.js` 实现并由 `cluster-apply.src.js` 模板调用，`cluster_generator.py` 的 Python 静态镜像 ⑯~⑲/㉑ 已接入 `normalize_and_validate`（`test_cluster_generator` 含 C3 9 簇镜像回归）；`selection_to_wiring.py` 同步加入标签包围盒净空与同排电容前置，`examples/pipeline/ldo-led`、`examples/wiring/{simple,unroutable}.wiring-plan.json` 已重生成；Node preflight 测试与 Python 全量 297 tests OK，`examples/generator/simple-cluster.{src,}.js` 已重生成。对 C3 旧规格运行新版规则：c12 3、c21 3、c22 7、c33 2 条错误（合计 15），c11/c13/c23/c31/c32 为 0；机判明细存 `design/esp32c3-minimal/review/l079-readability-findings.json`。**机判通过仍不代表图纸合格**，仍需渲染目检与真实快照验收。
