# examples/wiring — T3 选型→布线规划阶段示例

本目录是 `scripts/design/selection_to_wiring.py`（T3）的离线输入/输出示例，**不涉及任何 EDA 工程写操作**。

| 文件 | 说明 |
|---|---|
| `simple.selection.json` | 3 器件（U1 / R1 / C1）+ 3 网络（+5V / GND / SIG）的最小合成选型（`lceda-selection-v1`，全部占位、非真实料号） |
| `simple.wiring-plan.json` | 由 `selection_to_wiring.py` 从 `simple.selection.json` 生成（`lceda-wiring-plan-v1`，1 簇，0 unresolved，0 交叉） |
| `simple.connections.json` | 与 simple 选型同网表的显式连接规格（`{nets:[...]}`），演示 `--connections` 输入；配合无 `nets` 的 selection 可得到同一计划 |
| `multi-cluster.selection.json` | 5 器件按 `cluster` / `clusterId` 分为 `mcu` / `power` / `io` 三簇（含跨簇网络 +5V/GND、页元数据） |
| `multi-cluster.wiring-plan.json` | 上述三簇的计划：每簇独立 box/坐标，跨簇网络按簇拆线并用同名 netflag / label 保持全局同名连通 |
| `unroutable.selection.json` | 4 器件；`X1.1` 埋在自身 bbox 内部（四周无可用栅格格），`TRAP_NET` 几何不可布 |
| `unroutable.wiring-plan.json` | `TRAP_NET` 记入 `unresolved`（`kind: unroutable_net`）且不出现在簇 nets/wires 中；其余 3 网正常布线 |

## 生成 / 复现

```bash
python scripts/design/selection_to_wiring.py \
  --selection examples/wiring/simple.selection.json \
  --out examples/wiring/simple.wiring-plan.json

python scripts/design/selection_to_wiring.py \
  --selection examples/wiring/multi-cluster.selection.json \
  --out examples/wiring/multi-cluster.wiring-plan.json

python scripts/design/selection_to_wiring.py \
  --selection examples/wiring/unroutable.selection.json \
  --out examples/wiring/unroutable.wiring-plan.json
```

`--connections FILE` 可显式指定网表（`{"nets":[{name,members}]}`、裸 nets 列表、或 `{net: [members]}` 映射），
给出时**替换** `selection.nets`。`--strict` 在 `unresolved` 非空时退出码 1；`--origin x,y` 把每簇 box 平移到
页面坐标（路由对平移不变）；`--grid` 默认 5。内置 `validate_plan` 每次都会先校验再落盘。

## 输出契约要点（`lceda-wiring-plan-v1` → `lceda-cluster-spec-v1`）

* 顶层：`schema`、`clusters[]`（每项是完整 `lceda-cluster-spec-v1`）、`unresolved[]`、`warnings[]`、`summary`。
* `components[].pins[].x/y` 是**未旋转**的相对器件锚点偏移（与 selection 一致）；世界引脚 = `anchor + R_ccw(rotation)·(pin.x, pin.y)`
  （`R(90)(x,y)=(-y,x)`、`R(180)=(-x,-y)`、`R(270)=(y,-x)`，`rotation=0` 即 `component.x+pin.x, component.y+pin.y`；
  脚本导出 `absolute_pin_position(component, pin)` / `cluster_absolute_pins(cluster)` 辅助）。`rotation` 取 0/90/180/270。
* **朝向（AGENTS 18 / T5 preflight）**：电容类器件（ref `C*` / partKey `C_*`/`CAP*` / role 或 name 含 cap/capacitor）
  竖直摆放 → `rotation: 90`（若输入已给 90/270 则保留）；电阻/二极管/LED 横向 → `rotation: 0`（输入 0/180 保留）；
  其他器件按输入旋转（默认 0）。输出组件带 `kind`（cap/resistor/diode/led）供生成器判定。无效角度（如 45）进 unresolved。
* 每簇一个正交 WIRE 树/网络：段端点落 5 栅格、正交非零、无重复段、分支/拐角/引脚处已拆段（无端点落在他段内部）、
  连通无环；成员引脚都是段端点；异网不共格（tier 2 例外：只允许两网在各自直线段内部**垂直穿越**，无节点、不短接，
  记入 `summary.crossings` 并给出 `wire_crossings` 警告）。
* 电源/地类网络（Power / Ground / AnalogGround / ProtectGround）：每簇每网恰 1 个 netflag，`showName:true`、`rot:0`，
  锚点在同网导线端点（20 单位短线），不与器件引脚重合；**不用**普通 Name 标签。网络类别可由 net 的 `type`
  （power/ground/analog_ground/protect_ground/signal）显式指定，否则按网名启发式（+5V/3V3/VCC/VDD33/VIN → Power；
  GND/GND_U3/USB_GND/VSS → Ground；AGND/GNDA/AVSS → AnalogGround；PGND/PE/EARTH/CHASSIS → ProtectGround；其余信号）。
* 信号网络：每簇每网 1 个 Name 标签（落在同网导线上、5 栅格、不压引脚/flag/其他标签；信号 net 不出 flag）。
* 簇内坐标从 `--origin`（默认 `0,0`）起算，box 由布局 footprint 外包 + 路由环（`ROUTE_MARGIN=20`，pad 50..60）生成；
  **box 四周至少留 20 单位边距**（器件锚点、世界引脚、导线端点、flag、label 全部落在 `[x1+20,y1+20 .. x2-20,y2-20]` 内，
  与 cluster_generator 的 `OUTSIDE_BOX` margin=20 一致）。器件按行/架式布局（`cols=ceil(sqrt(n))` 等 5 种确定性变体），
  footprint = union(旋转后 bbox, 旋转后引脚范围) + 5 外扩，不重叠。
* 未决项（`unresolved[]`，对象含 `kind`/`reason`/`cluster`/`net`/`ref`/`member` 等）：
  `unknown_member`、`unknown_pin`、`invalid_member`、`invalid_net`、`empty_net`、`pin_in_multiple_nets`、
  `unsupported_rotation`、`invalid_pins`、`duplicate_ref`、`excluded_component_member`、`unroutable_net`、
  `flag_placement_failed`、`label_placement_failed`。未决网络不进 `clusters[].nets/wires`（簇规格自洽：nets 均有线）。

## 算法（简述）

1. **归一化**：校验 selection / connections，按 `cluster`/`clusterId`（缺省 `c1`）分簇，校验网表成员与引脚冲突；
   按 AGENTS 18 归一化朝向（电容 90/270，电阻/二极管/LED 0/180），世界引脚用 `R_ccw(rotation)` 计算。
2. **布局**：每簇按（旋转后）footprint 做确定性 shelf 布局（多组 gap/pad/cols 变体），box 含 20 边距 + 30..40 路由环。
3. **布线（tier 1，首选）**：格点 Dijkstra 多源生长树（每网一棵树、不同网硬隔离），引脚出口格预留、引脚
   2 格扇出带加软代价，失败后按历史拥塞代价 + 旋转网序迭代（最多 `MAX_CONGESTION_ITERS` 轮，总次数按网格面积限额）。
4. **布线（tier 2，兜底）**：tier 1 仍有未决时，允许两网在各自直线段内部垂直穿越（状态含方向、穿越格强制直行；
   拐角/分支/端点/引脚仍独占），输出 `crossings`。
5. **附件**：每网按需加 20 单位短线放 netflag（Power/Ground 类）或 Name 标签（信号类）；端点落在同网导线端点。
6. **自检**：`validate_plan` 独立复检（栅格/正交/连通无环/无 T 接/无共线重叠/引脚不被误穿/flag 与 label 规则/不越框）。

## 测试

```bash
python tests/test_selection_to_wiring.py
```

20 个用例：simple 契约（含电容 rotation 90、box 边距 20 断言）、确定性、引脚相对/绝对坐标与旋转换算、flag/label 规则、
多簇与跨簇网络、6 器件 8 网密集簇、`--connections` 覆盖、未知成员/未知引脚、几何不可布（埋脚）、
无效角度/非栅格/重复位号、一引脚多网、网名分类、校验器负例（含电容非竖直、越边距）、CLI（stdout/--out/--strict/--origin）、
示例新鲜度、bbox 各形态、单脚网络、T1 schema 校验器集成、朝向归一化+旋转世界引脚、T5 preflight 对 ldo-led 计划验收。
