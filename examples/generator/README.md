# 簇级通用生成器示例（T5）

`lceda-cluster-spec-v1`（见 [cluster-spec.schema.json](../../schemas/cluster-spec.schema.json)）→ 可 review 的单簇 EDA apply JS。

| 文件 | 说明 |
|---|---|
| [simple-cluster.json](simple-cluster.json) | 示例簇规格：`+5V → R1(1K) → LED1 → GND`，2 器件 / 3 导线组 / 2 netflag / 1 文本标签，`box [80,120,400,240]`，`margin=20`。`pins` 为**未旋转符号库偏移**（LED1 `rot180`：pin1 库偏移 `(-20,0)` → 世界 `(300,180)`；pin2 `(20,0)` → 世界 `(260,180)`）。 |
| [simple-cluster.src.js](simple-cluster.src.js) | 生成器产出的 apply 源码（含 `// @@include ../../scripts/lib/preflight.js`、嵌入 SPEC、通用 runtime；由生成器写出，勿手改）。 |
| [simple-cluster.js](simple-cluster.js) | 经 `scripts/lib/compose_code_file.py` 内联 preflight 后的单文件 apply JS（`lceda-pro invoke --code-file` 直接消费）。 |
| [../../scripts/design/cluster_generator.py](../../scripts/design/cluster_generator.py) | 离线生成器：规范化 + 静态校验 + 模板渲染 + 可选 compose；不调用任何 EDA API。 |
| [../../scripts/templates/cluster-apply.src.js](../../scripts/templates/cluster-apply.src.js) | 通用 runtime 模板（KEEP / CREATE / preflight / 写入 / 回读 / DRC / 结构化返回）。 |
| [../../tests/test_cluster_generator.py](../../tests/test_cluster_generator.py) | 离线测试：静态规则负例、生成/ compose / `node --check`、内置 Node mock-EDA 跑 CREATE / KEEP / 中止路径。 |

## 命令

```powershell
# 1) 离线生成（可选 --compose 产出单文件 JS）
python scripts/design/cluster_generator.py `
  --spec examples/generator/simple-cluster.json `
  --out examples/generator/simple-cluster.src.js `
  --compose examples/generator/simple-cluster.js

# 2) 用 T1 的 schema 校验器验证输入规格
python scripts/design/schema_validate.py examples/generator/simple-cluster.json

# 3) 离线测试（不连接 EDA；mock 只在 Node 内存里）
python tests/test_cluster_generator.py

# 4) 真正运行（写操作！先人工 review + snapshot；本示例没有 projectId/pageUuid，需先激活名为 P1 的页）
python scripts/lib/compose_code_file.py examples/generator/simple-cluster.src.js examples/generator/simple-cluster.js
lceda-pro invoke --session <sid> --code-file examples/generator/simple-cluster.js --timeout 300000
```

`--compose` 缺省调用 `scripts/lib/compose_code_file.py`；`--compose-script` / `--template` 可覆盖。
生成器把 preflight include 改写成相对输出文件可解析的路径：输出在 `scripts/build/` 时为 `../lib/preflight.js`，
在 `examples/generator/` 时为 `../../scripts/lib/preflight.js`；跨盘符临时目录回退为绝对路径（compose 均能解析）。

退出码：`0` 生成成功；`1` 规格/模板/compose 失败（**不写输出文件**）；`2` CLI 用法错误。stdout 为 UTF-8 JSON 摘要。

## 输入字段与生成器约定

输入遵循 `lceda-cluster-spec-v1`（`schemas/cluster-spec.schema.json`），生成器额外约定：

- **`components[].pins`**：`{n,x,y}` 是**未旋转的符号库偏移**（与 `selection.pins` / `probeD` 相同）。
  世界引脚 = 锚点 `(x,y)` + `R_ccw(rotation)·(pin.x,pin.y)`（R90 `(-y,x)`、R180 `(-x,-y)`、R270 `(y,-x)`）。
  生成器把世界坐标写入规范化 SPEC 的 `worldPins`；运行时 preflight / 回读都用 `worldPins`，**不再旋转**。
- **`components[].lcsc`**：CREATE 路径通过 `eda.lib_Device.getByLcscIds(lcsc)` 取器件，缺失/`null` 生成期即报
  `MISSING_LCSC`（schema 允许 `null`，但第一版生成器无法凭空创建器件）。`name` 与库返回名不一致时运行时记
  `DEVICE_NAME_DIFF` warning，仍用库名 add。`C000000` 这类占位编号生成期给 `PLACEHOLDER_LCSC` warning
  （运行时 `getByLcscIds` 返回 null → `DEVICE_NOT_FOUND` 零创建中止）。
- **`components[].kind`**（可选，生成器按 `ref`/`partKey` 推断并写入 SPEC）：`cap` 必须 `rot 90/270`，
  `resistor`/`diode`/`led` 必须 `rot 0/180`（AGENTS 18，同 `preflight.assertOrientations`）。
- **`nets[]`**：`{name, members:["REF.pin",...]}`（也接受字符串数组）。生成器校验 `members` 指向本簇存在引脚、
  同一引脚不属两网；wire/flag/label 的 `net` 必须已声明。`members` 可省略（宽松输入），`nets` 整体缺失时
  从 wires/flags/labels 派生并 warning。
- **`wires[]`**：`{key, net, segments:[[x1,y1,x2,y2],...]}`，每组必须是一棵连通无环树；校验 5 栅格、正交、
  非零、重复段、组内 T 接必须拆到端点、组内重叠、组间重叠/端点接触。可选 `showName`（无 label 时显示自动
  Name）与 `labelAt:{x,y,rot}`（等价于一条 label 提示）。
- **`flags[]`**：`{key,type,net,x,y,rot,showName}`；`type ∈ Power|Ground|AnalogGround|ProtectGround`；
  锚点必须是**同网**新导线端点、不得与任何器件引脚重合、flags 之间不得同点。`showName` 缺省：`Power=true`、
  其余 `false`（warning `FLAG_SHOWNAME_DEFAULTED`）；显式布尔会写入规范化 SPEC。
- **`labels[]`**：`{net,x,y,rot}`；5 栅格、两两不重合、不压引脚/flag 锚点、须落在所属导线组线段上（不在线上仅
  warning `LABEL_OFF_WIRE`）。同网有多个导线组时优先按「标签点落在哪一组线段上」消歧；仍不唯一（0 组或 ≥2 组
  都经过该点）才报 `LABEL_AMBIGUOUS_GROUP`，此时可显式带 `wire:"<group key>"`。每个导线组最多 1 个 label；
  无 label 的组自动 Name 隐藏。
- **`box`**：`[x1,y1,x2,y2]` 或 `{x1,y1,x2,y2}`；`x2>x1,y2>y1`。所有器件锚点/世界引脚/导线端点/flag/label
  必须落在 `box` 内并留 `margin`（默认 20，可用 `spec.margin` 覆盖）；越框是 **error**（`OUTSIDE_BOX`）。
- **`page`/`pageName`/`pageUuid`/`projectId`/`schematicName`**：`page` 为页号（如 `1`）或页标签（`"P1"`）；
  `pageName` 缺失时生成器派生并 warning。`pageUuid`/`projectId` 可空：运行时缺 `projectId` 读
  `getCurrentProjectInfo().uuid`；缺 `pageUuid` 时不切页，只按 `pageName` 校验当前活动页（不匹配即
  `NOT_ACTIVE_PAGE`，不写）。`schematicName` 缺省 `Schematic1`。
- 其它字段（`title`/`notes`/`role`/`id` 为整数等）按 schema 接受；规范化 SPEC 只保留生成/运行所需字段。

## 生成的 apply JS 行为

1. **解析工程/页**：`projectId` 缺省取 `dmt_Project.getCurrentProjectInfo().uuid`（并校验与 spec 不冲突）；
   有 `pageUuid` → `openDocument → waitForDocumentReady(tab,20000) → activateDocument(tab) → sleep →
   getCurrentSchematicPageInfo()`，校验 uuid 与 `pageName`；无 `pageUuid` 只校验当前页 `name === pageName`。
2. **读现状**：`sch_PrimitiveComponent/Wire/Attribute.getAll()` + `sys_FileManager.getDocumentSource('active')`
   的源 `LINE`（`lineGroup/startX/-startY/...`）与 `ATTR key=NET parentId` 组。
3. **KEEP（幂等）**：若本簇任一 `ref` 已存在 → `mode='KEEP'`，**只读校验、绝不创建/修改/save**：
   - 全部 ref 都在：逐个核对位置/旋转、`Supplier Part` 与 `lcsc`、是否重复位号；源 LINE 组（段集合 + 唯一 net）；
     导线 Name 数量/可见性/位置；netflag 的 net/坐标/旋转/Name 可见性；最后跑一次 DRC（只读）。
   - 只存在部分 ref：记 `PARTIAL_EXISTING_REFS` 并返回 `ok:false`（不补建、不删除）。
   - 任一不一致：`EXISTING_COMPONENT_MISMATCH` / `KEEP_WIRE_MISMATCH` / `KEEP_NAME_MISMATCH` /
     `KEEP_FLAG_MISMATCH` / `KEEP_LABEL_MISMATCH` 等，`ok:false`，仍不写。
4. **CREATE 静态 preflight**（纯计划；`errors[]` 非空立即返回 `mode='PREFLIGHT_FAILED'`，不写不 save）：
   5 栅格（锚点/世界引脚/线段端点/flag/label）、`assertWireGroups`（正交/非零/无重复段/连通无环）、
   计划内组间冲突、朝向、引脚两两重合、label 两两重合、label 压引脚/flag 锚点、`assertSymbols`
   （类型/旋转/栅格/锚点须为新线端点/不压引脚）、`assertInsideBox`。
5. **CREATE 现状冲突 preflight**：`assertWireConflicts(pfGroups, existingSegs)`（新线不得与既有源 LINE 重叠或
   端点接触）、新引脚/label 不得与既有引脚重合、新线端点不得落在既有引脚（含既有 netflag 锚点）上；
   有错 → `PREFLIGHT_FAILED`，不写。
6. **器件**：先对全部 component 调 `lib_Device.getByLcscIds(lcsc)`；任一为 null/无 `libraryUuid` → 报
   `DEVICE_NOT_FOUND` / `DEVICE_LIBRARY_UUID_MISSING`，**零创建**。全部解析成功才逐个
   `sch_SourcePrimitiveComponent.add({projectId, schematicName, pageName, libraryUuid, name, x, y,
   designator, rotation, mirror:false})`；add 失败即中止（`COMPONENT_ADD_FAILED`，不建线、不 save）。
   随后回读 id/位置/旋转 + `getAllPinsByPrimitiveId` 与 `worldPins` 全量比对；任何不一致 →
   `PIN_PREDICTION_MISMATCH` / `PIN_COUNT_MISMATCH` / `COMPONENT_READBACK_MISMATCH`，`aborted:true`，
   不建线、不建 flag、不 save。
7. **导线**：每个 wire 组**只调用一次** `eda.sch_PrimitiveWire.create(g.segments, g.net)`（完整 segments 数组 +
   net；后续段不单独传 net）。任一 create 失败 → `WIRE_CREATE_FAILED`，不建 flag、不 save。
8. **netflag**：每个 flag 调用一次 `eda.sch_PrimitiveComponent.createNetFlag(type, net, x, y, rot, false)`；
   失败 → `FLAG_CREATE_FAILED`，不 save。
9. **Name**：`sch_PrimitiveAttribute.getAll()` 按 `parentPrimitiveId` 找 `key='Name'`：
   - 导线组：有 label → `modify(id,{valueVisible:true,x,y,rotation})`；`showName===true` 无 label →
     `{valueVisible:true}`（保留自动位）；否则 `{valueVisible:false}`。每组必须恰 1 个 Name（`NAME_COUNT`）。
   - netflag：`showName===true` 则 `{valueVisible:true}`（Ground 默认隐藏，需显式 true）；否则
     `{valueVisible:false}`。
   - 改后回读核对；不一致 → `NAME_READBACK` / `FLAG_NAME_READBACK`，`aborted:true`，**不 save**。
10. **save + 回读 + DRC**：`sch_Document.save()` → 等 1300ms + `waitForAllDocsConsistent` → 再读：
    - 源 `LINE` 段数/段集合/唯一 `NET` 与 SPEC 逐组比对（`GROUP_READBACK`）；
    - Name 数量/值/可见性/位置（`NAME_READBACK` / `LABEL_READBACK`）；
    - netflag 的 `componentType==='netflag'`、net/x/y/rot、引脚落锚点、Name 可见性（`FLAG_READBACK`）；
    - 器件回读（`COMPONENT_READBACK`）；
    - `sch_Drc.check(true,false,true)`：与写前条目按 `{type,rule,net,primitives}` 对比，新增条目记
      `DRC_NEW`（`drc.newItems`）；DRC 不可用只 warning `DRC_UNAVAILABLE`。
11. **返回**：`{ok, mode:'CREATE'|'KEEP'|'PREFLIGHT_FAILED', aborted, abortReason?, saved, errors[], warnings[],
    cluster, page, projectId, before, existing, created{components,wires,flags}, nameOps, flagNameOps,
    preSaveChecks, readback{components,groups,flags,labels}, keep?, preflight, drc{before,after,items,newItems},
    steps[{k,ms}], totalMs}`。
    `ok:true` 仅当：CREATE 已 `save()===true` 且 `errors.length===0`；或 KEEP 全部校验通过且 `errors.length===0`。
    任何 preflight/中止/回读错误都不会 `save()`（`saved:false`）；`save()` 之后的回读/DRC 错误会 `saved:true, ok:false`。

### 不做什么

- 不删除、不修改既有器件/导线/netflag；第一版没有 `remove` 清理路径。目标页已有本簇 ref 时只 KEEP 或报错。
- 不生成框/标题（`sch_PrimitiveRectangle/Text`）；只处理本簇器件/导线/netflag/Name 标签。
- 不调用 `snapshot.js` / `wire-audit` / `round-accept` / 渲染：这些是落盘后的外部验收步骤（见脚本头注释）。

## 测试与证据（2026-12-20）

```
python scripts/design/schema_validate.py examples/generator/simple-cluster.json
  -> PASS examples\generator\simple-cluster.json  [lceda-cluster-spec-v1]  (0 error(s), 0 warning(s))

python tests/test_cluster_generator.py
  -> Ran 29 tests ... OK
```

测试覆盖（全部离线，不连接 EDA）：

- 规范化/旋转：`R1 rot0` 引脚世界 `(160,180)/(200,180)`；`LED1 rot180` 引脚世界 `(300,180)/(260,180)`；
  `C5` 式 `rot270 (-20,0) -> (420,590)`。
- 25 个负例规则：`BAD_SCHEMA`、`DUPLICATE_COMPONENT_REF`、`MISSING_LCSC`、`OFF_GRID`、`SEG_OFF_GRID`、
  `SEG_DIAGONAL`、`SEG_ZERO_LENGTH`、`GROUP_DISCONNECTED`、`GROUP_CYCLE`、`T_JUNCTION_NOT_SPLIT`、
  `SEG_DUPLICATE`、`FLAG_NOT_ON_WIRE_ENDPOINT`、`FLAG_PIN_COINCIDES_COMPONENT_PIN`、
  `FLAG_NET_ENDPOINT_MISMATCH`、`LABEL_PIN_COINCIDENT`、`LABEL_NO_GROUP`、`LABEL_AMBIGUOUS_GROUP`、
  `OUTSIDE_BOX`、`BAD_BOX`、`NET_NOT_DECLARED`、`BAD_NET_MEMBER`、`NET_MEMBER_CONFLICT`、
  `RES_DIODE_NOT_HORIZONTAL`、`MISSING_FIELD`、`BAD_FIELD`。
- 生成/ compose：`.src.js` 恰 1 条 preflight include；`sch_PrimitiveWire.create(g.segments,g.net)` 与
  `createNetFlag(...)` 各 1 个调用点（循环内 → 运行时每组一次）；嵌入 SPEC 与规范化结果逐字段相等；
  compose 后无 `// @@include` 指令、含 `__lcedaPreflight`，Node `--check`（包进 async 函数）通过；
  checked-in 的 `simple-cluster.src.js/.js` 与重新生成结果一致（include 路径归一后逐字节相等）。
- CLI 负例：非法 spec / 坏 JSON 退出码 1 且**不写输出文件**；`--out` 在 `scripts/build/` 时 include 为
  `../lib/preflight.js`。
- 内置 Node mock-EDA（纯内存假 `eda`，不接触真实 EDA）执行 compose 后 JS：
  - CREATE：`ok:true/mode:'CREATE'/saved:true`；`componentAdd=2`、`wireCreate=3`（每次完整 segments+net）、
    `netFlagCreate=2`、`save=1`；回读 LINE/Name/flag/器件全 ok；`+5V`/`GND` 导线 Name 隐藏、`LED_A` 显示于
    `(230,180)`；两个 flag Name 显示；最终 mock 状态 4 comps（2 器件+2 flag）/3 wires/1 save；DRC 0。
  - KEEP 二次运行：`mode:'KEEP'`、`saved:false`、`ok:true`；写调用计数不变（仅多 1 次只读 DRC）；
    篡改位置/标签后二次运行 `ok:false`（`EXISTING_COMPONENT_MISMATCH` / `KEEP_NAME_MISMATCH` /
    `KEEP_LABEL_MISMATCH`），仍无新写调用。
  - `dev_null`：`DEVICE_NOT_FOUND`，`componentAdd/wireCreate/netFlagCreate/attrModify/save` 全 0。
  - `pin_mismatch`：`PIN_PREDICTION_MISMATCH`，器件已 add 但 `wireCreate=0`、`save=0`、`aborted:true`。
  - `preflight_existing_wire`：`WIRE_OVERLAP_EXISTING`、`mode:'PREFLIGHT_FAILED'`，所有写调用 0。
  - `partial_existing`：`PARTIAL_EXISTING_REFS`、`mode:'KEEP'`，所有写调用 0。
  - `drc_new`：`saved:true` 但 `ok:false`、`DRC_NEW`、`drc.newItems=1`。
  - `page_mismatch`：`NOT_ACTIVE_PAGE`，所有写调用 0。
  - `wire_fail`：`WIRE_CREATE_FAILED`，`netFlagCreate=0`、`save=0`。
  - `showName` 缺省 + `wires[].showName=true`：Power Name 可见、Ground 默认隐藏、无 label 的 `LED_A` 自动
    中点显示。
