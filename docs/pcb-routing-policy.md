# PCB 路由策略：从单板经验到可移植的通用规则

> 版本：v1.0（2026-12-23）  
> 定位：**通用 PCB 路由/铜皮/过孔/测试点/验收**的规范与机检入口；不替代摆放规范、引脚/封装核对、原生 DRC，也不替代板厂 DFM。  
> 来源：`design/power-analyzer-pcb-review/REPORT.md` 的便携电源质量分析仪复盘 + ESP32-C3 项目已实测的 USB/圆角/层计划经验。  
> 证据口径：**[实测]** 来自 EDA 回读/已有逐次调用；**[规则建议]** 是可移植的工程约束；**[EST]** 是估算；**[OPEN]** 需样机/板厂/专项仿真确认。

---

## 0. 先解决什么问题

旧版 skill 的 PCB 部分只有：

1. `rules/pcb-placement-rules.yaml` + `pcb-preflight.js` 的**摆放**断言；
2. `rules/pcb-routing-rules.yaml` 的**ESP32-C3 项目布线经验/轮次状态**；
3. `pcb-route-geometry-audit.py` 的**固定小半径/禁长斜线**几何审计（从 0.20 mm USB 试作调出来）。

这导致三个问题：

- **项目经验被当成通用常数**：0.15–0.50 mm 圆弧、3.5 mm 斜线上限只适合那个紧凑的 ESP32-C3 USB 场景；另一个电源分析仪板的 0.254 mm 信号大量用 r≈0.762 mm 圆角、45° 弧对，并有 12 条 >3.5 mm 的已布斜线且原生 DRC 0。
- **只审走线看不到铜**：实际载流常由铺铜、铜颈、跨层过孔组承担；GND 由整层平面 + 多层铜 + 缝合孔完成；旧审计不读这些对象。
- **没有统一的项目路由策略与验收入口**：规则文件混合“通用规则、某板决策、某轮状态、历史日志”，无法知道哪些数值能复制，也不容易把原生 DRC、测试点、叠层和工艺证据合成 PASS/FAIL。

本文件给出**通用稳定层**；`docs/pcb-domain-guidance.md` 给大电流、精密模拟、开关电源、射频/高速等**特定方向**的简明检查表。

---

## 1. 三层分离：事实、规则、状态

| 层 | 放在哪里 | 是否可跨项目复用 | 说明 |
|---|---|---|---|
| **原始事实/快照** | `design/<project>/…` 的 geometry/drc/回读证据 | 结构可复用，坐标不可 | 实际有什么线/弧/过孔/铺铜/焊盘/测试点/DRC 条目 |
| **通用规则/模板** | 本文件、`rules/pcb-routing-policy.yaml`、`schemas/pcb-routing-policy.schema.json`、`scripts/audit/pcb-routing-policy-audit.py` | 是 | 约束的**字段、含义、检查方法、失败模式**；数值由项目/板厂/信号类别给定 |
| **项目决策/轮次状态** | 各项目自己的 policy 副本、layer plan、`design/esp32c3-pcb-final/…`、`rules/pcb-routing-rules.yaml` | 否 | 例：本板允许 Top-only、某轮只布 USB、某网络用 0.20 mm；不能直接搬到下一个项目 |

**硬规则**：

- `rules/pcb-routing-rules.yaml` 是 **ESP32-C3 项目历史规则/轮次日志**，不是通用常量库。跨项目只参考它记录过的“失败模式”，数值重新评审。
- 每个新 PCB 必须先有一份项目路由 policy（可从 `rules/pcb-routing-policy.yaml` 复制），列清 netClasses、层角色、工艺/装配方案、验收阈值与待证项。
- 不要把 L-xxx、具体坐标、某轮“待用户确认”写进通用规则；项目状态由证据/日志/快照维护。

---

## 2. 推荐执行流程（G4b → G5 前）

0. **入口确认**：读 `docs/pcb-design-process.md` 与 `docs/pcb-placement-rules.md`；确认叠层/板厂工艺/装配面已记录，而不是仍用 EDA 默认。
1. **先写项目 policy**：按“电流/信号类别 → 网络映射 → 过孔/铺铜/层/参考面/测试点/装配/DRC 门”填写，不从别板复制数值了事。
2. **布局冻结后再布关键网**：按优先级；记录本批允许修改范围，未授权不越界。
3. **生成期/写前断言**：焊盘中心、格点、线宽、圆弧相切、过孔规则等尽量在写入前判；写完再验，但不以 `ok:true` 代替业务判定。
4. **保存 → 关闭/重开或等持久化**：重新读取真实几何、POURED、DRC；写后立即读可能未生效（见 AGENTS 硬约束 8）。
5. **重新灌铜**：每次改线/改铺铜后重建铜皮，回读 fill 非空/孤岛/颈宽；空 `POURED`、仍显示旧 fill 都不能算通过。
6. **离线离线审计**（本文件的脚本）：
   ```bash
   python scripts/audit/pcb-routing-policy-audit.py \
     --geometry design/<project>/routing-geometry.json \
     --policy rules/<project>-routing-policy.yaml \
     --out design/<project>/routing-policy-audit.json
   ```
   退出码 0 只代表 JSON `ok:true`，仍需看 `errors/warnings/waived/checks`。
7. **专项复核**：按 `docs/pcb-domain-guidance.md` 对齐特定方向的 OPEN/EST；必要时做热/载流/信号完整性/EMC 实算或实测。
8. **原生 DRC**：必须真的执行（`state=passed` 且 violations 空）；早期可 `allow_connection_errors:true` 仅作中间阶段显式白名单，最终必须关闭。
9. **整板签核**：离线 policy audit + 原生 DRC + 布局 preflight + 网络连通/网表 + 渲染/3D/丝印/DFT + 叠层/板厂 DFM 证据；任一硬项缺证据即 FAIL/OPEN，不写“完成”。

> 本仓库现有 `scripts/audit/pcb-route-geometry-audit.py` 继续作为**低层几何检查**（相切、纯直线硬角等）；新审计不重复其切点/线角检测。两者可同时跑：旧器可用 `--arc-r-min-mm/--arc-r-max-mm/--max-long-diagonal-mm` 覆盖紧凑 USB 阈值；通用跨板规则用新 policy 审计。

---

## 3. 项目 policy 字段说明

canonical 模板：[rules/pcb-routing-policy.yaml](../rules/pcb-routing-policy.yaml)；机器 schema：[schemas/pcb-routing-policy.schema.json](../schemas/pcb-routing-policy.schema.json)；完整示例：[examples/pcb-routing/policy-example.yaml](../examples/pcb-routing/policy-example.yaml)。

### 3.1 结构

```yaml
schema: lceda-pcb-routing-policy-v1
name: <project-policy-name>
defaults:            # 只放经评审的全局默认；省略 = 不启用该项检查
  bend: { ... }
  diagonal: { ... }
unclassified_nets: ignore   # ignore | warn | error
classes:
  <class-name>:
    layers: [1, 2, 16]
    min_track_width_mm: ...
    max_track_width_mm: ...
    max_vias: ...
    bend: { radius_ratio_min, radius_ratio_max, abs_min_mm, abs_max_mm }
    diagonal: { max_length_mm }      # null/省略 = 不限制
    pour: { required, layers, min_count, require_filled }
    reference: { required, layer, net, kind }
nets:
  "<net-name>": { class: <class-name>, ...可覆盖任一项 }
via_in_pad: { default, allow_filled, allowed_refs, allowed, evidence }
via_integrity: { coincident_tolerance_mm, min_hole_to_hole_mm }
length_tuning:
  groups: [ { name, nets: [...], tolerance_mm, note? } ]
assembly: { require_recorded_plan, plan: top_only|double_sided, allowed_sides: [top, bottom] }
ground: { net: GND, min_vias }
stackup: { total_mm_range, required_planes }
test_points: { required_nets, layers, require_accessible }
signoff: { require_native_drc, allow_connection_errors }
waivers: [ { code, net?, reason, approved_by? } ]
```

合并优先级：**`defaults` < `classes[class]` < `nets[net]`**。`unclassified_nets: ignore` 时未列入 `nets` 的线不继承默认弯曲/线宽规则；`warn/error` 时未分类网络会单独报告，并按默认值审计。

### 3.2 各字段语义

| 字段 | 检查 | 说明/注意 |
|---|---|---|
| `layers` | 该网络每条 LINE/ARC 的层必须在列表内 | 按项目层 ID（EasyEDA：Top=1、Bottom=2、Inner1=15、Inner2=16）；不是所有网络都必须多层 |
| `min_track_width_mm` / `max_track_width_mm` | LINE、ARC 的 `w` 范围 | **仅线段宽度**；大电流网的有效铜宽需另由 `pour` 等验证，两者不可互相替代 |
| `max_vias` | 同网 VIA 数上限 | 对低电平模拟可设 0；对差分需结合差分对象长度/参考层一起判，不是越少越好 |
| `bend.radius_ratio_*` | ARC 的 `r/w` 范围 | 随线宽缩放；优先用相对比例，绝对上下限用于制造底线/异常极大弧 |
| `bend.abs_*_mm` | ARC 半径绝对范围 | 例如超出 [0.15,0.50] 但目标板常规 r=0.762 mm 不该被误杀；应按项目实际设置 |
| `diagonal.max_length_mm` | 单段同时有 dx、dy 的斜直线长度上限 | 省略/null = 该 class 不限制；一般信号可用 45° 长线，受控高速/差分按类别单独收紧 |
| `pour.required` | 该网必须有已填充 POUR | 用于大电流/高热网络；项目定义 `layers` 要求覆盖的层（可 Top+Bottom 双层） |
| `pour.layers` | 要求每一层至少一块已填 POUR | 只代表铜存在；颈宽/载流/温升仍须 cal/thermal 实测 |
| `reference.required` / `required_planes` | 指定层存在相应 net/kind 的已填铜面/平面 | 目前只证明“存在且实填”，不证明关键线下方全程连续无槽——属进一步 EDA/geometric check |
| `ground.min_vias` | GND 过孔数不少于阈值 | 只是数量下限，**不是**“越多越好”的替代；缝合间距/去耦就近需另查 |
| `via_in_pad` | 过孔中心落入 SMD 焊盘 AABB 的审计 | 模式见 §5；同一过孔只计一次；焊盘用回读 AABB，圆角/椭圆近似，不是 DFM 最终签核 |
| `via_integrity` | 同址/近同址过孔组、过孔钻孔重叠 | 默认容差 0.005 mm；同址多孔（含重复 via）报 `ROUTE_COINCIDENT_VIA_GROUP`，异网同址报 `ROUTE_COINCIDENT_VIA_DIFFERENT_NETS`，不同心钻孔交叠/低于 `min_hole_to_hole_mm` 报 `ROUTE_VIA_HOLE_OVERLAP`；原生 DRC 的 hole-to-hole 仍独立必跑 |
| `length_tuning.groups` | 声明等长/等延时组，实际铜长（直线+真实弧长，含蛇形弧；不含 teardrops）的最大最小差不超过 `tolerance_mm` | 成员网未布线报 `ROUTE_LENGTH_GROUP_NET_MISSING`，超差报 `ROUTE_LENGTH_GROUP_SKEW_EXCEEDED`；检查的是**实际几何长度**，不替代时序/传播延迟/阻抗仿真；组必须按接口时序定义，不能从图“看起来像一组”就硬套 |
| `assembly.plan` / `allowed_sides` | Bottom 器件是否与已记录的单/双面计划一致 | Top-only 是项目决策不是通用默认；双面板/二次回流/装配工艺须评估 |
| `test_points` | 每个 required net 是否至少一个已记录 TP；可选层/可达 | 没有 `testPoints[]` 数据就报缺失；几何可达/探针空间仍需人工/3D |
| `stackup.total_mm_range` | 回读总厚（mm）合理区间 | 防止把 mil/mm 混淆或异常叠层当签核；真实板厂叠层仍由 GUI/工艺确认 |
| `signoff.require_native_drc` | 必须有 `drc.state=passed` 且 `violations=[]` | `allow_connection_errors:true` 仅用于 G4b 中间阶段，且必须全为 connection 类；最终关掉 |
| `waivers` | 匹配 `code`（可限定 `net`）且有非空 `reason` 的 ERROR 降为 waived | 豁免必须写明技术理由/批准人；不能消除 WARNING；关键安全/制造硬项不宜免 |

### 3.3 Policy 不是“数值越多越好”

- 没有充分理由的字段保持省略/贴近实际工艺；每加一个 ERROR 都可能制造假失败。
- 数值依据优先级：器件手册/板厂能力/实际电流/叠层 → 实测/仿真 → 工程经验初值。对“3W”这类经验值，写清是偏好/回归统计还是硬门槛。
- 用 `scope: project_example`/注释标明示例，禁止把示例文件当模板直接投产。

---

## 4. 离线几何输入契约

审计器不访问 EDA；需要把真实回读转换成下面的 **mm JSON**（`pcb-routing-policy-audit.py --geometry`）。该结构是 `lceda-pcb-routing-geometry-v1` 的约定（本审计不强制 schema 校验额外字段）：

```json
{
  "lines": [{"id":"id1","net":"SIG","layer":1,"x1":0,"y1":0,"x2":2,"y2":0,"w":0.254}],
  "arcs": [{"id":"a1","net":"SIG","layer":1,"x1":0,"y1":0,"x2":0.5,"y2":0.5,"angle":90,"w":0.254,"arcRole":"route"},
           {"id":"m1","net":"MEM_D0","layer":1,"x1":0,"y1":0,"x2":0.18,"y2":0,"angle":90,"w":0.1524,"arcRole":"serpentine"}],
  "teardrops": [{"id":"t1","net":"GND","layer":1}],
  "vias": [{"id":"v1","net":"GND","x":2,"y":3,"dia":0.61,"hole":0.305,"filled":false}],
  "pours": [
    {"id":"p1","net":"PWR_IN","layer":1,"kind":"pour","filled":true},
    {"id":"p2","net":"PWR_IN","layer":2,"kind":"pour","filled":true},
    {"id":"plane15","net":"GND","layer":15,"kind":"plane","filled":true}
  ],
  "pads": [{"ref":"U1","pin":"25","net":"LCD_MOSI","layer":1,"smd":true,"bbox":[44.0,25.5,44.6,26.0]}],
  "components": [{"ref":"U1","layer":1},{"ref":"J1","layer":"bottom"}],
  "testPoints": [{"ref":"TP1","net":"VIN_RAW","x":99.07,"y":75.98,"layer":1,"accessible":true}],
  "stackup": {"totalThicknessMm": 1.6},
  "drc": {"state": "passed", "violations": []}
}
```

**字段来源/口径（适配 EDA 回读时务必遵守）**：

- 坐标、线宽、半径、总厚全部 **mm**；EDA mil 值乘 0.0254，不要把 mil 当 mm。
- `arcs[].arcRole`：`route`（默认）/`serpentine`（等长蜿蜒弧）/`teardrop`。**EasyEDA 源里真正的泪滴有独立 `TEARDROP` 记录（梁山派有 1138 个），必须单独导出到 `teardrops[]`，不要塞进 arcs**；旧板/旧 dump 若把泪滴或小蛇形弧混在 ARC 里，适配时须识别并注明 role（或至少不套普通弯曲规则）。`arcRole:"serpentine"`/`meander` 跳过普通弯曲半径检查，但计入 `length_tuning` 的铜长；其线宽/层/间距/制程/目标阻抗仍需独立验证。`arcRole:"teardrop"` 仅作为旧 dump 的兼容标记，不是推荐契约。
- `teardrops[]`：可选统计字段（id/net/layer/refs 数）；审计器在 `summary.teardrops` 与 `checks.teardrops` 报告数量，不计入直线/弧焊盘或弯曲判断。泪滴是 DFM/焊接/钻孔偏位余量常用做法，是否启用、覆盖对象、重生成后是否仍有非空正确铜由项目/板厂决定。
- `vias[].filled`：真实塞孔/填平/电镀填平证据为 true 才可填 true；未知填 false（fail-closed），不可用“目标板 DRC0”推断已填。`allowed` 的受限规则必须写 `reason`，且 policy `evidence` 要指向板厂能力/工程确认。`vias[].hole`（mm，孔径）用于 via_integrity 钻孔重叠；无-hole 数据时只查同址重复组，钻孔重叠仍靠原生 DRC。
- `pours[]`：应包括多边形 POUR **与**内层 PLANE/LAYER_FILL 的实际填充区域。`filled` 必须是重新灌铜后的非空回读；旧 `POURED:[]` 或只有边框时填 false。仅导出铺铜边框而不核对 fill，会漏掉空铜。
- `pads[]`：至少含 SMD 焊盘的实际位置/外框（mm）和 net/ref/pin；via-in-pad 用中心是否落入 AABB 近似，旋转/圆角/槽孔可另用精确几何补充。
- `components[]`：层用 EasyEDA 1=Top、2=Bottom 或 `"top"/"bottom"`；用于单/双面计划核对。
- `testPoints[]`：必须是实际可测试点（TP 位号或明确测试焊盘），不要只把普通信号焊盘列进去；`accessible` 可省略=未知，不可伪造。
- `drc`：来自**本板真实执行**的原生 DRC；`state` 必须 passed/ok，`violations:[]`。空板/未检查/仅 ConnectionError 都不能填 passed。API 返回的 detailed 数组与 summary 都保留在证据里。
- `stackup.totalThicknessMm`：从原生 `getStackup()` 回读并确认单位后换算；无读数时省略→policy 的厚度检查报证据缺失。

**适配范围提示**：本仓库旧 `pcb_geom_dump_final.js` 只导出 lines/arcs/vias；要跑完整新审计，需要按上表增加 pours/pads/…（这是数据契约，不冒充已存在的通用实时导出器）。本次只在离线脱敏几何/评审工程输出上验证算法；未在真实 EDA 里新增铺铜/平面 API 写入脚本，实际写盘仍按原工程流程 + 回读验证。

---

## 5. 通用规则详解

### 5.1 弯曲与斜线：先分网络类别，再谈半径

**目标板实测**：0.254 mm 信号线 458 段弧，半径中位 0.762 mm（约 3W），0.5 mm 线常见 1.5 mm；同时存在紧/大过渡与 45° 圆弧对+斜线。ESP32-C3 项目为 0.20 mm USB 试作调到 r=0.15–0.32 mm。两者都原生 DRC 通过，说明**没有单一 mm 范围是普适的**。

规则建议：

1. 普通信号与功率线的“偏好半径”可写成 `r ≈ k×w`（k 为项目约定；目标板经验约 3，仅作样例），同时给 `radius_ratio_min/max` 合理带宽和绝对制造下限。
2. 受控高速/差分按信号完整性/板厂叠层要求单独设置；不把 USB 的紧半径当所有线的上限。
3. 允许的拐角风格按 class 定义：相切圆弧、45° 弧对+短斜线、等边 45° 倒角、直连例外；风格禁令不混在半径数值里。
4. 长 45° 直线：低速/电源/不敏感网络可以允许较长；受控高速/时钟/差分由类别/长度预算限制；不接受为了“统一风格”把整板所有 45° 都判错。
5. 紧空间/避障例外要在项目证据中逐条记录，不用把全局 min 半径降到接近 0 来掩盖。

对应审计：`ROUTE_ARC_RADIUS_RATIO_BELOW_MIN/ABOVE_MAX`、`ROUTE_ARC_RADIUS_ABS_OUT_OF_RANGE`、`ROUTE_LONG_DIAGONAL`；纯直线硬角/相切仍由 `pcb-route-geometry-audit.py` 检查。

### 5.2 线宽/网络类：看有效铜，不只看 track width

- 项目 policy 应按“载流/热/阻抗/用途”给网络分类；`power_high_current`、`power_rail`、`analog_small_signal`、`low_speed_bus`、`usb_fs_diff`…只是角色名，阈值由项目定。
- 网络类里记录电流假设、允许线宽、是否必须铺铜、要求铺铜层、允许过孔数/类型、参考平面；**类名不能代替计算**（如 `PWR_30A` 不是 30 A 合格证）。
- 高电流通常由**局部实心铺铜 + 粗线 + 成组过孔**共同实现；审计要同时看 `pour.required/layers/filled` 与 `min_track_width_mm`，并另做温升/压降/电流密度复核（EST/实测）。
- 模数混合电源：模拟轨由磁珠/滤波生成并本地去耦；不要把数字电源噪声直接当模拟基准。网络名/器件拓扑和实际铺铜都属于证据。

### 5.3 GND 平面、铺铜与缝合

**电源分析仪实测**：Inner1 整层 GND（`LAYER_FILL` 回填），Top/Inner2/Bottom 三层 GND 多边形铜；177 个 GND 过孔；大电流网顶/底双面铜皮。DRC0 的完整板绝不是“只剩几根线”。

**梁山派实测（另一种合法结构）**：Top/Bottom 走线，Inner1 为整层 GND，Inner2 不是单一电源整层，而是在一个 `PLANE` 层里用多块 `LAYER_FILL` 分割出 `3V3 / 5V / 5V_DAP / AGND` 4 个电源/地平面域。**层名（如 Inner2 名叫 3V3）不等于该层只有一个网**，必须按 LAYER_FILL 的 netName 回读。同一分割平面层的相邻区域边界也需隔离间距（本次副本原生 DRC 报 AGND↔5V 平面间 9.9 mil < 10 mil 一项）；不能因“层类型是 PLANE”就认定安全。

通用检查清单：

- **先定层角色**：哪些层是完整参考平面、哪些可布信号/电源、哪层允许被跨分割；改层数/层型后必须重开/回读，不以 `setTheNumberOfCopperLayers(4)` 为叠层签核。
- **GND 单网优先**：除非有明确回流/安规/隔离理由，不人为拆 AGND/DGND；模拟区靠布局、局部电源去耦、完整参考平面。
- **铺铜前后都验证**：保存→重开→重新灌铜→读 `POURED`/copper region 非空与面积/孤岛/孔洞；只读到 `POUR` 边框、`POURED:[]` 不是完成。空岛/碎铜/窄颈要修或明确 waive。
- **去耦/地端回流**：去耦地端就近过孔/地铜，不只“铺了一片 GND”；关键换层/高速对需地回流孔。
- **功率铜**：关注铜颈宽度、跨层缝合过孔数量/位置、热斑/压降；不要只看类默认 track width。铜箔有效宽度来自多边形，必须实际测量/估算；“线宽达标”不是充分条件。
- 规则机检当前覆盖：`ROUTE_POUR_REQUIRED_MISSING`、`ROUTE_POUR_NOT_FILLED`、`ROUTE_POUR_REQUIRED_LAYER_MISSING`、`ROUTE_REFERENCE_PLANE_MISSING`、`ROUTE_GROUND_STITCHING_BELOW_MIN`。**未覆盖**：铜颈瓶颈、孤岛/热焊盘细度、平面被槽切开的逐线回流连续性——列为人工/专项 OPEN，勿把脚本 PASS 写成“电源完整性通过”。
- 对“同层多网 split plane”，在 `stackup.required_planes` 中逐层逐网列出（可多个条目同 layer）；审计输出 `checks.planeNetsByLayer` 列出每层实际实填的网。**区域间距/孤岛/跨分割**须叠加原生 DRC/铜区几何复核，当前脚本不量平面间距。

### 5.4 过孔：类型、盘中孔、载流与回流

`via_in_pad.default` 可选模式：

| 模式 | 结果 | 适用 |
|---|---|---|
| `allow` | 不检查 | 已有工艺专项确认/全板无 SMD 焊盘冲突的已知场景；不用于默认陌生板 |
| `warn` | `ROUTE_VIA_IN_PAD_REVIEW` WARNING | 早期布局/探索阶段，必须先复核 |
| `forbid` | `ROUTE_VIA_IN_PAD_FORBIDDEN` ERROR | 默认普通 PCB/无塞孔填平证据；目标板 94/335 盘中孔会全部被报出 |
| `filled_only` / `allow_filled_only` | `filled:true` 允许，否则 `ROUTE_VIA_IN_PAD_UNFILLED` ERROR | 板厂确认可电镀填平/树脂塞孔+盖帽（POFV等）；`filled` 必须来自工艺/回读证据 |
| `restricted` | 白名单内且写 `reason`、有 policy `evidence` 才 INFO；否则 ERROR | 仅对明确例外（如 QFN 热焊盘地孔阵列/已评估单点）开放，不能把全板几百孔都加进白名单 |

- **对照实测**：电源分析仪有 94 个盘中孔中心（GND 43、电源 24、其它信号 27），全部普通 `viaType:NORMAL`、无 fill 证据，是风险提示而非推荐复制；梁山派是 0/429 个过孔中心落入 SMD 焊盘 AABB——即使 LQFP144+TSOP54 高密度双面，也能用 pad 外 dog-bone/周边扇出过孔。**不要把“板子太密必须盘中孔”当借口**；若确实需要，按板厂填平/塞孔工艺走 restricted/filled 路径并保留证据。
- **过孔尺寸不硬编码**：电源分析仪全部 24/12 mil（0.610/0.305mm）通孔；梁山派大部分 18/8 mil（0.457/0.203mm）或17.717/7.874 mil小孔，另有 24/12mil 等；这是不同板厂/工艺/年代的选择。policy 不内置最小过孔直径检查，项目应记录 viaClasses 并按板厂当前能力/环宽/孔到孔DFM确认。
- 过孔尺寸/孔径/环宽/盖油/盘中孔属板厂 DFM；规则里不要只写“via_in_pad: prohibited”却不机检。新审计的 `via_in_pad` 检查已落地。
- 载流/热过孔阵列的数量/间距需按电流、孔径、铜厚、允许温升计算；`max_vias` 是信号过孔上限，不适用于散热/缝合阵列。
- **过孔完整性（本次新增）**：`via_integrity` 检同址/近同址重复孔组与钻孔重叠。梁山派原始 PCB 实测 10 组近同址过孔（2组三重、8组双重，总计多出12个孔），对应原生 DRC 的14条 Hole-to-Hole 报错（C(n,2)配对）；多为旧布局/优化留下的重复过孔。导入参考板后必须先查这类“静默叠加”，不要只看画面像单个孔。输出 `ROUTE_COINCIDENT_VIA_GROUP` / `ROUTE_COINCIDENT_VIA_DIFFERENT_NETS` / `ROUTE_VIA_HOLE_OVERLAP`；原生 DRC 仍独立必跑。
- **过孔相对同网焊盘/走线的位置**（详见 [`pcb-silkscreen-and-via-layout.md`](pcb-silkscreen-and-via-layout.md) §4）：梁山派429 via=131个同网SMD焊盘直接短线扇出+163个中途/分支换层+135个无走线端点（平面/铺铜/stitch型）；直接扇出0/429盘中孔、短线中位约1.07mm、119/131沿焊盘行/列法线；U2在焊盘列内侧+1.42mm dog-bone，FPC用两排不同深度via错位。默认先 pad外短线扇出，按信号/电源选用via尺寸/线宽；不要盲抄18/8mil孔径或把短线上限当统一硬阈值。现有 `via_in_pad/via_integrity` 只查盘中与重复/钻孔，不自动判“扇出方向/短线质量”；本类型统计见专项报告/审计样例。

### 5.5 参考层与层利用率

- 不能只看“某内层用了几个网”；需要回答：关键网（差分/时钟/模拟/高 di/dt）主走哪层？相邻完整参考层是谁？换层处回流孔在哪？是否跨过平面开槽/反焊盘密集区？
- 目标板把低电平模拟信号集中于 Top、紧邻 Inner1 GND；I²C 等较长低速走 Inner2/Bottom。说明“内层仅作参考/成组总线”比“内层绝不走信号”的教条更现实；但混合内层是否适用必须由项目层计划/回流证据确认。
- 梁山派是**典型四层信号/GND/分割电源/信号**：所有 LINE/ARC 只在 Top/Bottom（Top1407/Bottom1031条线），Inner1 GND、Inner2 多网电源平面；与电源分析仪“Inner2 混合信号”构成两种都存在的策略。不能把任何一种当唯一模板；用 `planeNetsByLayer`、实际层型、关键网参考面和原生 DRC 判断。
- 当前机检仅有策略的 `layers`、`max_vias`、`reference.required` 与旧审计的“内层单网告警”；**逐线参考面连续性/回流路径尚未自动验证**，关键板需人工叠加或专门工具。

### 5.6 装配面、测试点与可制造性

- **单/双面计划**：`assembly.plan` 必须写 `top_only` 或 `double_sided`，并与实际 Bottom 器件回读一致。电源分析仪 135 Top/27 Bottom，Bottom 放全部电源口、分流器/保险丝/跳线、部分 UI/测试点；梁山派 65 Top/20 Bottom，Bottom 放 SDRAM U2（几乎就在顶部 LQFP144 U1 正下方）、SPI Flash U3、7 颗 100nF 去耦（C12–C18，均落在 U1 焊盘 bbox 投影内）以及 SD 卡座/跳线/ESD。两者说明双面可服务于大电流、面板交互，也可服务于高密度存储与背面去耦；Bottom 有件而 policy 仅 Top-only → `ASSEMBLY_BOTTOM_NOT_APPROVED`。双面时须评估二次回流/大质量件/焊膏/钢网/测试工装，不可只看布局省面积。
- **测试点**：`test_points.required_nets` 列关键轨/地/复位/调试/通信；几何必须回读实际 TP/测试焊盘（ref/net/layer/坐标），可选 `layers` 与 `require_accessible`。目标板 TP1–TP6 覆盖 VIN_RAW/3V3/CEN/GND/SWD_CLK/SWD_IO；探针可达/遮挡仍需 2D/3D 人工确认。
- **叠层**：`stackup.total_mm_range` 是量级与单位 sanity，不是板厂叠层签核；目标工程 API 回读总厚 6.966 mil≈0.177 mm、单层铜/介质 0.472/0.984 mil 量级→明显异常，新审计以 `STACKUP_TOTAL_OUT_OF_RANGE` 报出。最终必须用目标板厂叠层/阻抗报告/实际 DFM。
- **Waiver**：`waivers` 必须带原因；安全/制造硬伤应回布局或工艺确认，不靠 waiver 消音。

### 5.7 等长蜿蜒弧、显式泪滴与导入参考板的完整性

- **蛇形/等长弧（本次新增 `length_tuning`）**：梁山派 164 段 ARC 全部集中在 12 个 EXMC/PE1 网，呈连续 ±90°、半径 0.127–0.254mm 的小弧波浪（不是普通大半径走线弯角），总弧长约 38.0mm；其中 EXMC_A0–A5 用弧后实际总长14.72–16.01mm，spread≈1.284mm；还有 D0/D1/D6/D14/D15/PE1 出现同类结构。它提供了“并联 SDRAM 总线需等长/调延时”的通用示例，但是否满足具体 GD32/SDRAM 时序、哪些网应成组并未在工程文档中给出，不能把推断组当签核。几何导出时对这些弧标 `arcRole:"serpentine"`；普通弯曲半径检查跳过它们，改为按 `length_tuning.groups` 计算**直线+真实弧长**的组内极差（`ROUTE_LENGTH_GROUP_SKEW_EXCEEDED`/`ROUTE_LENGTH_GROUP_NET_MISSING`/`ROUTE_LENGTH_GROUP_OK`）。长度不包含焊盘/过孔/teardrops，且不替代传输延时/偏斜仿真与实测。
- **蛇形弧不套普通弯曲带**：r=0.127mm 小于旧审计默认 .15mm 下限，若把蛇形弧当普通弯角会误报（旧 `pcb-route-geometry-audit.py` 默认不识别 role，适配时必须先用新 policy/几何分类或人工复核）。同一网可能同时有普通弯角弧与蛇形弧；按段角色/拓扑判断，不按半径猜一切。
- **显式 TEARDROP**：梁山派源记录有 **1138 条独立 `TEARDROP`**（Top755/Bottom383，覆盖132个网；另有少量 ARC），说明成熟板常把泪滴作为焊盘/过孔过渡的 DFM 铜。它不属于 ARC/不算圆弧转弯，也不应计入等长路线长度；导出到 `teardrops[]`，审计器统计在 `checks.teardrops`。目标板是否必须加泪滴由板厂/DFM/焊盘工艺决定，至少应在交付证据中记录是否生成、生成后是否有非空铜、改线后是否重生成。
- **导入参考板先取证、不先改**：本次梁山派副本原生详细 DRC 得 `failed` 16 项（1个 Inner2 平面域间距、14个 Hole-to-Hole 来自近同址重复过孔、1个 Import Changes/Netlist Error），且无显式差分对对象；PCB 中 USB1.A6/B6、A7/B7 网名映射与常规 USB 数据脚不一致，DRC 也报原理图/PCB netlist mismatch。**因此它是布局布线风格参考，不是电气/签核黄金样板**；导入任何厂商参考板都先保留只读原件、同哈希副本、原生 DRC+netlist 对比、记录版本/失败，再用其可复用模式，不可拿“官方/开发板”替代验收。

### 5.8 连线逻辑：同网拓扑与异网共处

> 参考：梁山派复盘 `design/liangshan-pi-pcb-review/REPORT.md` §3.5 与 `wiring-logic.json`；该证据是对端点/焊盘/过孔近似的拓扑与直段间距统计，不是 DRC。  
> 适用所有板：**先决定“这个网怎么连、和谁并行/交叉”，再决定线宽/圆角/过孔**；DRC只证明规则/连通，不证明拓扑合理。

#### 5.8.1 同一个网络（同网）

| 网络角色 | 推荐物理拓扑 | 检查点 |
|---|---|---|
| 一般点对点信号（I²C/UART/普通GPIO/时钟单负载） | 尽量一条主干点对点，少分支；必要分支从焊盘/过孔/干线节点T出 | 不要为凑整齐绕大圈/任意星形；同网端点/分支必须确实连通；等效长度/参考层由类别定 |
| 多点共享总线/控制（SDRAM地址/数据+连接器、复位树、BOOT、中断等） | 主干+短分支树/菊花链/按SI要求的fly-by；分支点用45°/90°/圆弧；同一网只一棵树/合法拓扑 | 列出所有终端（may include MCU、存储器、FPC、排针、上下拉、RC、开关、ESD）；长stub/过度分支按信号风险评估，不能只看连通；必要时调整端接/驱动/层叠 |
| 电源轨/地（3V3、5V、GND、模拟轨等） | **很多短局部去耦/供电簇 + 铜皮/平面多点馈入**，不是把所有引脚串成一条长线 | 每颗去耦先短接目标电源脚/地脚，再就近via/平面；检查回流路径/去耦回路/overcurrent neck；同网在几何上的多个铜岛可由via/平面合法连通，不能一眼当断线 |
| 多引脚并联/大电流 | 输入→保护/开关→采样→输出按电流路径布置；宽铜/铺铜+多孔并联 | 同网各支路电流分配、均流/热、避免细长瓶颈；不能把所有并联pin当成信号树 simplistic |
| 等长/延时网 | 同网主干中串入蛇形小弧/绕线，只对数据手册规定的组调整；尽量单链/对称回流 | `arcRole:serpentine`/`length_tuning` 量实际铜长；不要产生寄生环/长stub；时序/阻抗/串扰另算 |

统一规则：

1. **同网是一张图，不是若干孤立同名线**：每个需要连接的焊盘/过孔/分支都应在同一连通分量；无意的孤立铜、断开、重复via、叠孔、绕回形成的无法解释的环必须查。DRC连通性只做基本检查，不等于拓扑优雅。
2. **T接/分叉是正常的**：在焊盘中心、过孔或干线端点上T接，分叉角度优先45°/90°/圆弧；不要把分支端点“几乎碰上”干线当连接（应落端点/焊盘，后验netMap/连通+DRC）。
3. **跨层也是同网的一部分**：同网换层用via连接Top/Bottom（多层可按via类型），信号通常少换层；同一网多处via要有回流/去耦考虑，不是每个负载各飞一根。内部平面/铺铜上的同网供电点要通过via/热焊盘与局部stub相连，平面/铺铜算连通的一部分。
4. **同一网的铜不等于同一电流路径**：例如一条信号树的一支是采样、一支是保护/上拉，分支的寄生/压降应分别核；同网节点在布局上也要分清主干/短stub/回流/采样点。不要把同网的不同角色都按同一线宽/层/过孔处理，必要时在网表里拆分为独立sense/开尔文网。
5. **避免同名但不同网的短路**：不同引脚/不同标签若最终需要合并，是原理图/网表阶段决定；PCB阶段不得用重叠铜/叠孔“补救”。工具/导入造成的网络名错配（梁山派USB1映射异常）必须回网表核对，不能当设计意图。

#### 5.8.2 不同网络（异网）

1. **同层异网必须不接触/保持间距**：同层不同net铜线、焊盘、过孔、铺铜不得相交/贴靠；边到边间距≥板厂/项目clearance（通常由policy/原生DRC给）。梁山派直段近似显示最小异网边距≈0.1524mm(6mil)，大量并行总线贴在最小档；电源分析仪多数信号10mil但电源/大电流用粗线/铜皮。**贴最小规则间距是允许的工程选择，不代表SI/耐压/串扰合格**；高速总线/长并行/强干扰/高电压按3W/串扰/安规额外加距。
2. **同层遇阻挡优先换层而不是“跨过去”**：不同网在同一个导电层不能交叉/搭桥（除非器件/受控零欧跨接明确设计）；通过via换到另一外层再从另一via回来；换层处为高速信号考虑回流地孔/回流路径，不为省via让关键网多次上下跳。
3. **异网在不同信号层可以交错**：四层板Top/Bottom被内层平面隔开，异网Top-Bottom几何交叉通常不是短路（梁山派直段近似约1600个Top-Bottom异网交点，原生DRC未把这些当短路）；但跨层耦合、回流路径、分割平面/参考完整性、via stub仍须评估。**没有内层参考/隔离不满足时，不能把“双层可以交”推广到任意叠层**。
4. **并行总线是受控的异网关系**：相邻net可按固定pitch并排（梁山派LCD_R4/R5宽0.1397mm、间隙0.1524mm；EXMC_D2/D3宽0.1524mm、间隙0.1524mm；中心pitch≈0.292–0.305mm）。这样做是密排折中，不是默认推荐；高速边沿/长并行/大摆幅（如音频/时钟/PWM）需要间距/包地/参考面/串扰预算，关键时钟不无脑贴着普通IO跑满板。
5. **保护/隔离/平面域更严格**：ESD/TVS地泄放回路、模拟/数字/功率域边界、开槽/隔离带按安规/芯片手册；平面分割域相邻net也要满足隔离间距（梁山派AGND↔5V 9.9mil<10mil原生DRC）。异网“干净分开”不仅是线的间距，更是平面/回流/铜皮分离。

#### 5.8.3 可机检与人工的界线

- 机检/EDA：同网/异网连通(DRC)、同层clearance/短路(DRC)、重复via/钻孔重叠(本审计)、实际等长组(本审计)、层/宽度/铺铜/参考存在。约0.1524mm最小间距等仅是**参考板统计**，不能硬编码成所有板规则；pitch/间距必须以项目和板厂policy/DRC为准。
- 半自动/人工：同网拓扑是否点对点/树/多drop合理，分支stub是否过长，供电是否先近去耦再平面，异网并行长度/边沿串扰/参考连续/回流孔/平面分割、保护泄放、阻抗/时序。当前审计不用近似图断言这些“好坏”；需要布线前layer/net计划、关键网人工审查、必要时SI/PI/热/EMC实测或专项工具。

---

## 6. 审计输出与读法

`pcb-routing-policy-audit.py` 输出：

- `verdict`: `PASS`/`FAIL`；`ok` 仅看无 active errors（waived 另列）。
- `counts.errors_by_code/warnings_by_code`、`errors[]/warnings[]/infos[]/waived[]`（每条含 code/msg/detail 便于定位）。
- `summary`: 线/弧/孔/铺铜/焊盘/底器件/盘中孔/teardrops/近同址过孔组及多余孔数/钻孔重叠/DRC 状态/总厚/缺测点。
- `nets`: 每网 class、层、线宽集合、长度、过孔、已填铺铜层，便于对账。
- `checks.viaInPad.inPad[]`：盘中孔定位样本；`checks.testPoints`：TP 覆盖；`checks.viaIntegrity`：重复/近同址过孔组、钻孔重叠；`checks.lengthTuning`：各等长组实际长度/极差/是否通过；`checks.teardrops`/`planeNetsByLayer`：泪滴统计与各层实填的平面网络（可识别同层多网分割）。

典型失败码与处理：

| code | 处理 |
|---|---|
| `ROUTE_TRACK_WIDTH_BELOW_MIN/ABOVE_MAX` | 对照 class/电流/阻抗；改线宽或调 class 依据，不可直接放宽所有板 |
| `ROUTE_ARC_RADIUS_RATIO_* / ABS_*` | 检查是紧凑例外还是异常小/大弧；按类别设置带宽/waiver；不要误把泪滴当路由弧（标 `arcRole:teardrop`） |
| `ROUTE_LONG_DIAGONAL` | 确认该网速率/约束；低速可允许，高速/时钟按类别收紧 |
| `ROUTE_POUR_*` | 补铺铜、重铺、回读 fill；区分“没有 POUR 对象”与“有对象但没填” |
| `ROUTE_REFERENCE_PLANE_MISSING` | 配置并回读实际参考层/铺铜，检查层 ID/net 是否正确 |
| `ROUTE_VIA_IN_PAD_*` | 回布局/改通孔/确认填平塞孔工艺；禁止把未知当 filled |
| `ROUTE_COINCIDENT_VIA_GROUP` / `ROUTE_COINCIDENT_VIA_DIFFERENT_NETS` / `ROUTE_VIA_HOLE_OVERLAP` | 删除多余的重复过孔（保留一个合法 via）或拉开孔距/改孔径；若异网同址是短路，立即回退；原生 DRC hole-to-hole 仍作为独立证据 |
| `ROUTE_LENGTH_GROUP_SKEW_EXCEEDED` / `ROUTE_LENGTH_GROUP_NET_MISSING` / `ROUTE_LENGTH_GROUP_OK` | 对照接口时序确认是否真的需要等长及目标组；调蛇形/扇出/换层，不是随意放宽 tolerance 或把未布 net 从组里删掉；`OK` 只说明几何极差满足 policy，不代表时序签核 |
| `ROUTE_TEST_POINT_MISSING` | 加测试点或重新评审 required_nets；不是简单删列表 |
| `STACKUP_*` | 回 EDA GUI/板厂核对叠层单位/厚度；不能把回读值硬写进范围来消音 |
| `ASSEMBLY_*` | 记录/批准单双面计划，调整布局或流程 |
| `DRC_EVIDENCE_MISSING/NOT_EXECUTED/VIOLATIONS` | 真的跑原生 DRC（详细+布尔），处理违规；中间未布用仅 connection 白名单并标明阶段 |

**审计边界（必须随报告声明）**：

- 本审计是**离线静态几何/证据策略**，不代替 EDA 原生 DRC/DFM、板厂 CAM、载流温升、压降、SI/PI、EMC/ESD、热或安规。
- `pour.required` 仅证明存在/填/层覆盖，不证明铜颈能过目标电流；`reference` 仅证明指定层有平面，不证明回流连续；`ground.min_vias` 不证明每颗去耦地孔就近。
- `via_in_pad` 用 AABB 近似；圆角、异形、旋转高精度需更细几何。
- `drc.state=passed` 只作“已跑且 0”证据；规则 profile/板厂确认仍是 G5 独立项。

---

## 7. 已验证记录（2026-12-23）

- `tests/test_pcb_routing_policy.py`：20 个 unittest 覆盖通过/失败/waiver/模式选择，含 schema 校验三个示例/模板 policy、CLI 退出码、旧几何审计阈值覆盖、蛇形弧 role/length_tuning、近同址过孔及重叠钻孔；`python -m unittest tests.test_pcb_routing_policy` OK。
- 旧 `tests/test_pcb_route_geometry_audit.py` 5 例仍按原语义通过（兼容）；旧脚本新增 `--arc-r-min-mm/--arc-r-max-mm/--max-long-diagonal-mm`，默认保持历史 ESP32-C3 紧档，不把它们当通用默认。
- 将复盘工程转换为 `design/power-analyzer-pcb-review/target-geometry.json` 后，用示例 policy 跑新审计得到 `policy-audit-example.json`：原生 DRC passed，但策略审计 **FAIL 99 项**：
  - `ROUTE_VIA_IN_PAD_FORBIDDEN` 94（目标板普通通孔入 SMD 焊盘，缺填平工艺证据）；
  - `STACKUP_TOTAL_OUT_OF_RANGE` 1（回读总厚 0.176936 mm 不在合理范围）；
  - `ROUTE_LONG_DIAGONAL` 1（LCD_CLK 13.318 mm > 示例 low_speed 上限 12 mm）；
  - `ROUTE_ARC_RADIUS_ABS_OUT_OF_RANGE` 1 + `ROUTE_ARC_RADIUS_RATIO_BELOW_MIN` 2（3V3 上极小弧 r≈0.04 mm/0.67W；按示例带宽/底线暴露的紧凑异常，需复核或记录）；
  - 主流的 0.254 mm/0.762 mm（3W）等弧在示例容差内通过，说明规则不再误杀通用圆角；电流铺铜、模拟 Top-only、测试点、DRC 状态均在输出中体现。
- 复现：`python design/power-analyzer-pcb-review/export_policy_geometry.py` → `python scripts/audit/pcb-routing-policy-audit.py --geometry … --policy … --out …`。该示例故意采用 `project_example` 数值（via-in-pad forbid、叠层合理窗、LCD_CLK 限 12 mm），不是通用出厂默认，也不修改目标工程。
- **梁山派新增验证**：`design/liangshan-pi-pcb-review/export_policy_geometry.py` → `target-geometry.json`（2438线/164蛇形弧/1138 tears/429via/591 pads/85件；stackup total 1.600048mm）；`examples/pcb-routing/policy-liangshan-example.yaml` → `policy-audit-example.json` 得 **FAIL 11**：`DRC_VIOLATIONS`1（原生16违规：1平面安全间距+14 Hole-to-Hole+1 netlist mismatch）、`ROUTE_COINCIDENT_VIA_GROUP`10（多出12孔，对应14个孔对错误）；`ROUTE_LENGTH_GROUP_OK`1（EXMC_A0–A5 spread1.2841mm≤示例1.5mm）；`viaInPad=0/429`、via integrity近同址组全部报出、DRC state failed均如实输出，未把任何 DRC 违规 waive。目标板仅作风格参考，不改原件。

---

## 8. 与既有文档/脚本的关系

| 文件 | 作用 | 本文件补什么 |
|---|---|---|
| `SKILL.md` | 入口 | 增加 PCB 模式与先读/验收清单，明确本文件为通用路由入口 |
| `rules/pcb-placement-rules.yaml` / `pcb-preflight.js` | 摆放期几何/邻近/丝印/对齐 | 不替代；本文件管路由铜/过孔/层/DFT 策略 |
| `rules/pcb-routing-rules.yaml` | ESP32-C3 项目历史/战术规则 | 标注为项目特定；通用字段/模板迁至 `rules/pcb-routing-policy.yaml` |
| `scripts/audit/pcb-route-geometry-audit.py` | 低层几何：硬角/相切/紧profile半径/斜线/层计划 | 阈值可 CLI 覆盖；跨板 class 策略/铜/孔/TP/DRC 由新审计覆盖 |
| `scripts/audit/pcb-routing-policy-audit.py` | 通用策略审计 | 新入口；离线、无 EDA 依赖、可 CI |
| `docs/pcb-domain-guidance.md` | 特定方向简报 | 大电流/精密模拟/开关电源/射频高速/并行存储总线/ESD/混合装配等专项检查表与 OPEN 声明 |
| `docs/pcb-general-practices.md` | 通用工程实践 | 分层/参考面、低速最短换层、相切断流过孔、铺铜先保存再重建、丝印位号、同向焊盘近轴对齐、并发回滚闭环 |

---

## 9. 通用工程实践（可跨项目迁移）

下列规范已从项目证据册提炼为通用规则，具体数值/网络分类由项目 policy 决定，详见 `docs/pcb-general-practices.md`：

- **LAYER**：先回读实际层号/层型与角色；禁止整层只留一根次要信号；内层同样避让所有通孔焊盘/过孔；内层作信号后不得再声称其为完整参考平面。
- **ROUTE**：非关键低速网优先最短可行路径，遇阻隔用显式过孔换层，不为保持单层而绕远；优化优先看超过几何下界的绕行量/回流风险，不只看过孔数；关键差分/高速/大电流按类别优先。
- **VIA**：同网接地/回流就近过孔优先放在焊盘外相切处；连通确需时可微重叠焊盘边（约 .02–.03 mm 量级，DRC 为准）；完全落入焊盘内必须具名豁免并说明四周阻挡。相邻同网焊盘可共用边沿孔。
- **POUR**：铺铜默认参数即可；关键顺序是“闭合覆盖外框→create→save→rebuild→重开回读 filled/poured→原生 DRC”；`preserveSilos` 只决定孤岛保留，不是连通保证；实填不等于 GND/电源网络接通，仍须就近同网过孔/走线并 DRC 0。
- **SILK**：Top 放装配后可见的重要脚名/接口/极性与位号，Bottom 放次要标题/版本/密集件位号（底层方向按 EDA 实测）；每个元件必须有可见位号；功能字高按使用距离/板厂工艺，字高线宽比例一致；丝印避让焊盘/via/孔/文字。
- **ALIGN**：只有两个元件朝向/旋转方向相同才评估近轴焊盘候选；候选只提示 WARN，不自动移板；同向对齐后必须同步重布受影响网络、移丝印、重铺铜并回归 DRC/几何。对齐不得凌驾净距/板边/keepout。
- **CHANGE**：单网幂等脚本、备份、写后重开/回读/重铺/DRC；外部并发改动先只读差分再定点恢复；未验证项写 OPEN。
- **通用断言**：`pcb-layout-quality-audit.py`（L-172 布局/丝印/机械/placement order，见 `docs/pcb-layout-quality-assertions.md`）、`pcb-gnd-via-placement-audit.py --net <net>`、`pcb-reference-silk-audit.py`、`pcb-pad-axis-alignment-audit.py`、`pcb-route-geometry-audit.py`、`pcb-routing-policy-audit.py`、`pcb-footprint-silk-audit.py`；均为离线/估算门禁，不替代原生 DRC、DFM、热/载流/SI/EMI 签核。
- **统一门禁**：`pcb-release-gate.py --geometry <geo> --policy <policy> --out <gate> --snapshot <snap> --layout-spec <spec.yaml> --placement-plan <plan.json> --pcb-file <PCB1.epcb2>`；同时运行 policy+低层几何+viaPlacement/referenceSilk/padAxisAdvisory+layoutQualityChecks，任一硬项FAIL整体FAIL。**完整 release PASS 必须同时具备 snapshot 与 layout spec**；缺snapshot→硬FAIL `snapshotChecks`，缺layout-spec→硬FAIL `layoutQualityChecks`；`--allow-partial` 仅开发 `PARTIAL/releaseReady=false`。旧UNO板实测：原gate曾PASS，但加layout-quality后 FAIL 279 errors、releaseReady=false（C8/Y1/C12/U3丝印、101小字、49背位号、14 GND无直达via、尺寸超目标等）；见 `evidence/release-gate-old-with-layout-quality.json`。低层默认阈值不是普适值，用 `--arc-r-min-mm/--arc-r-max-mm/--max-long-diagonal-mm` 或项目封装适配。
- **工艺边界**：`via-in-pad`/接地过孔审计的具名内部焊盘豁免只是“无外置空间的几何风险接受”，**不能代替填平/塞孔/SMT证据或绕过项目 `via_in_pad` policy**。


## L-179 路由优先级（用户2026-12-24）
- 路由顺序硬约束：USB_DP/USB_DN（及必要CC/VBUS）→电源入口/保护→电源轨→时钟/复位→普通GPIO/LED/TP；项目必须输出 `routingOrder/routingPriorityClass` 并在每轮修复后回读。
- 修复必须优先拆低优先级网占位，锁定关键网后布其他网；不得将关键网当最后补丁或降低规则绕过。
