# EDA 概念 ↔ CLI 实体 对照表

> 用途：你在 EDA 界面里看到一个东西，想知道「CLI 里它叫什么、怎么取、取到的数代表什么」。
> 标注：`[实测]` 本机真实返回｜`[文档]` 官方说明未验证｜`[推断]` 推理未验证
> 数据基线：§1~§4 取自副本「USB拓展坞-AI测试副本」，原理图页 `2e50054eb3ec4fbd97473eda266bd795`
> **§5 之后（含 §5.1~§5.4）为 2026-12-15 原件 `c963cd81…` 修复轮实测补充**：基线为 `design/snapshots/after-blind-fix.json`（57 导线 / 171 段 / 20 网络 / 86 连接 / DRC 0，§5 里的 `173 段` 是重画 `e1019` 之前的值）

---

## 0. 读法

四个问题依次问：**GUI 里是什么 → CLI 里是谁 → 哪个字段 → 什么不能从它推出来**。
第四列是重点，前三次踩的坑全在「拿对了字段、下了错结论」。

---

## 1. 原理图：GUI 对象 → CLI 实体 `[全部实测]`

| GUI 里看到的 | CLI 实体 | 取法 | 关键字段 | 不能据此推断 |
|---|---|---|---|---|
| 器件（R / C / U / 接插件） | `Component` 图元 | `sch_PrimitiveComponent.getAll()` | `getState_Designator()` → `'C1'` | 数量见 §2，别直接数 |
| 器件位号 | 同图元的状态 | `getState_Designator()` | `'U1'` / `'USB2'` | 图元 id `e393` **不是**位号 |
| 器件参数值（10uF / 2K） | 器件属性 | 网表 `props['Value']` | `'10uF'` | 直接从 Component 取 `Name` 会得到 `={Value}` |
| **电源 / 地符号（+5V、GND）** | **`Component` 图元**（不是 Attribute！） | `getAll()` 里 `getState_Name()` = `+5V` / `GND` / `VCC+5V` | `getState_X/Y` | 它和真器件**混在同一个 `getAll()` 里** |
| 符号的电气网络名 | `Attribute` 图元，`Key = 'Global Net Name'` | `sch_PrimitiveAttribute.getAll()` → filter | `getState_Value()` → `'GND'` | 不是显示文本；坐标不影响电气 |
| 符号属于哪个「符号」 | 属性 → 父图元 | `getState_ParentPrimitiveId()` → `sch_PrimitiveComponent.get(pid)` | 返回 `PrimitiveType:'Component'` | 它不指向导线，也不指向引脚 |
| 导线 | `Wire` 图元 | `sch_PrimitiveWire.getAll()` | `Line:[x1,y1,x2,y2]`、`Net:'DM4'` | `Net` 可为空串（≠ 断开，见下）；`Net` 形如 `$1N<wireId>` = **仅 EDA 自动名、没人给它命名** |
| 导线自动名 | `Wire.Net` | 同上 | `$1N2828` | **不是**网络标签；改过名的网络用标签值，不叫 `$1N…`。给 7 根无名线命名的入口就是这个模式 |
| 导线含斜段 | `Wire.Line` 里的 45° 段 | `getState_Line()` 逐对拆段判是否水平/竖直 | DIAGONAL 段 | **画布不画斜段**（P44），`renderRegion` 图上是正交方框；数据层与画布是两套真相 |
| **网络标签（给导线命名）** | **`Attribute` 图元，`Key = 'Name'`** `[实测]` | `sch_PrimitiveAttribute.getAll()` → filter（`key=='Name'` 且 value 非空且不以 `=` 开头） | `getState_Value()` → `'LED_A'`；`x/y/rotation/alignMode/fontSize/parentPrimitiveId` | `Global Net Name` 是电源/地符号的，**不是**网络标签；`fontSize` 常为 `null`（=默认 10）；无字符包围盒（P45） |
| 标签挂在哪根线（归属） | `Attribute.ParentPrimitiveId` | `getState_ParentPrimitiveId()` → `sch_PrimitiveWire.get(pid)` | 导线 `primitiveId` | **不是**靠坐标吸附：标签挪到线外 `netMap` 仍 0 差异（P46）。挂的是「哪根线」不是「哪个网络」 |
| 标签文字朝哪边展开 | `Attribute.AlignMode` + `Rotation` | `getState_AlignMode()` / `getState_Rotation()` | `null`≡3；`7`；`1` | 见 §5.2 枚举表；`alignMode` **不能用 `updateNetLabel` 改**，要前端对象 `setState_AlignMode` |
| **重画一根导线后的标签** | 旧标签**不保留**，EDA 自动重建同名新标签 | 重画后重新 `getAll()` 取表 | 新标签 id、初位 = 新线**首段中点**、`align=null` | 不能拿旧标签 id 继续操作（P48）；新标签的 `onWire` 位置由首段长度决定 |
| 器件引脚 | `ComponentPin`（**纯数据对象**） | `getAllPinsByPrimitiveId(compId)` | `pinNumber` / `pinName` / `x` / `y` | 网表 `pinInfoMap` **没有坐标** |
| **引脚上的 NC 叉（非连接标识）** | 引脚字段 | 同上 | **`noConnected: true/false`** | DRC 不报 ≠ 电气正确，见 §3 |
| 打/去 NC 叉（写） | `sch_SourcePin.setNoConnect` `[实测]` | `{projectId,schematicName,pageName,primitiveId,pinId,noConnect}` | DRC `CHECKFLOATPIN.primitives` 给的是 `"e393-e3"`：**前半=器件图元 id → `primitiveId`，整串 → `pinId`，两者都传** | NC 是**声明**不是连接：给已接网的脚打 NC 不断线、网表不变（P43）；验收看 DRC 条目 + 回读 `getState_NoConnected`，**不能**用 `netMap` |
| 网络标签（给导线命名） | `Attribute` 图元（`createNetLabel(x,y,net)` 产物） | `getAll()` → filter（**Key 名未实测**） | `getState_Value()` | 本板一个都没用 → O-6 |
| 图框 / 标题栏 | `Component` 图元，`Name` 为空，坐标 `(0,0)` | `getAll()` 里的 `e1` | — | 会让器件计数 +1 |
| 图页名 / 原理图名 | 属性，`Key = '@Page Name'` / `'@Schematic Name'` | 同上 `getAll()` | — | 也混在 1227 条里 |

---

## 2. 数量陷阱（最容易错的地方）`[实测]`

| 你以为 | 实际 | 差在哪 |
|---|---|---|
| `sch_PrimitiveComponent.getAll()` 数量 = 器件数 | **52 ≠ 25** | 52 = 25 器件 + **26 个电源/地符号** + 1 个图框 |
| `sch_PrimitiveAttribute.getAll()` 数量 = 器件属性数 | **1227** | 含 `Pin Name/Number/Type` 各 132 条、图框属性、`Relevance` 83 条等 |
| 网表 `components` 数 = 图上器件数 | **25 = 25** ✅ | 这个反而一致 |
| `Global Net Name` 条数 = 网络标签数 | **26 条 = 电源/地符号数** | 一个符号一条，与网络个数（20）无关 |

**52 的拆解（实测）**：`+5V` 7 + `VCC+5V` 4 + `GND` 15 = 26 个符号；`={Value}` 16 + `={Manufacturer Part}` 8 = 24 个带属性器件；空名 2 个（其中 `e1` 是图框）。

> 判据：**有 `getState_Designator()` 值 → 器件**；**`getState_Name()` ∈ {`+5V`,`GND`,…} → 符号**；**空名 → 图框**。

---

## 3. 「某个网络标签所在的逻辑位置」→ CLI 里没有这个字段

GUI 里你能看到「这个 GND 符号贴在 U1 的 pin4 那一端」。CLI 里**没有任何单一字段表达这件事**，它是三样东西的组合：

| 要拿什么 | CLI 取法 | 注意 |
|---|---|---|
| 符号自己在哪 | `Component.getState_X/Y` | 与属性文字坐标差一个偏移（本板 15） |
| 周围有什么 | 引脚 `pin.x/pin.y`、导线 `Wire.Line` | 网表 `pinInfoMap` 没有坐标 |
| 到底贴上没 | 自己算距离，**必须 == 0** | 只比网络名会误判（P10 的血证） |

**关键在于：对 netFlag（电源/地）这套计算只影响出图质量，不影响电气；只有 netLabel 才是几何绑定。**
（`[实测]` 补充：netLabel 的归属字段是 `parentPrimitiveId`，**坐标不影响电气**，见 §1 表与 P46；
真正影响电气的只有「删线/重画线」本身，重画会连标签一起换掉，见 §5.3。）

**`Wire.Net` 为空串的三种情况（都不是断开）** `[实测]`：

| 情况 | 例 | 电气归属 |
|---|---|---|
| 电源/地符号定网的短折线 | `3ebc2393`（GND 符号自带折线） | 由 `Global Net Name` 决定，net 本就该空 |
| 零长导线（两端点重合） | `e2865`（R3.1 与 +5V 符号重合，长 0） | 把两个同点对象连起来用 |
| 新加/重画后尚未命名的线 | 7 根 `$1N…` 线 | 网表名 = `$1N<wireId>` |

**证据**：26 个符号里 25 个距离 0，`GND (200,735)` 距最近导线 68.01 单位（悬空），而网表 GND 仍 27 脚全通 `[实测]`。

---

## 4. 反查表：想判断某件事，唯一该看的字段

| 想判断 | 唯一可靠依据 | 不可用（会错） |
|---|---|---|
| 器件是否连到某网络 | `pinInfoMap[pin].net` | 坐标、导线相邻 |
| 两个器件是否相连 | 网络名相同 | 图上是否画了线 |
| 某网络有哪些脚 | 聚合 `net → [位号.引脚]` | 数导线段数 |
| 某个悬空脚是否**刻意** | `pin.noConnected` | DRC 是否报（只报没打 NC 的） |
| 器件真实型号 | `props['Supplier Part']`（立创编号）/ `Manufacturer Part` | `LCSC Part Name`（是中文名，如「typec」） |
| 位号有没有重复 | `Designator` 集合去重 | 网表条数 |
| 网络标签有没有被改动 | 标签 `id` 集合 + `netMap` 逐键 diff | 截图对比 |
| 板子尺寸 | `pcb` 板框折线，单位 **mil** | 器件坐标（**mm**） |
| 画面长什么样（要给人/模型看） | `sch_Document.renderRegion({projectId,schematicName,pageName,region,width,format})` → `{ok,value:File}` | `getCurrentRenderedAreaImage`（**会冻结在上一次真实绘制**，见 P23） |
| 某个交点是"视觉交叉"还是"真连通" | 有 **junction（红点）** 或端点重合 → 连通；仅中段穿过 → 不连通 | 肉眼看图分不清 |
| **某个引脚的真实坐标 / 编号** | `sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)` → `getState_PinNumber()` + `x/y` | **图上文字顺序、USB-C 标准排布**（本板 B5 的 y 比 B7 大，倒序，见 P25） |
| 命名桩该贴哪个网络名 | 上面这个三元组 + 改名后用 `netMap` 验证 `位号.引脚` 落点 | 网络数/连接数（全对但成员会互换） |
| 某个网络标签挂在哪根导线 | 标签 `getState_ParentPrimitiveId()` → 导线 id | **坐标贴不贴线**（挪出线外仍挂在原线，P46） |
| 标签/属性文字有没有压住图形 | 只能像素法：`renderRegion` 出 PNG → `design/analyze-overlap.py` 分图层判 CLEAR/EDGE/OVERLAP（见 §5.4） | CLI 数据层（无包围盒，P45）；肉眼估 |
| 某根线有没有斜段 | `Line` 逐对拆段看是否水平/竖直（`region-dump` 的 `badSegs`） | 看渲染图（斜段不画，P44） |
| 图上某处交叉是不是真问题 | 数据层 `line` 判交 + 判断有没有 junction/端点重合 | 只数 `wire-audit` 的 `crossing`（含幽灵斜段） |
| 给线改名会不会动到别的网络 | `modify({net})` 仅对**全直角线**有效；含斜线/零长线静默失败（P40/P41） | 返回 `ok:true`（信封只代表 JS 跑完） |
| 移动器件后连接还通不通 | 重读 `netMap`；导线**不会跟随**，必须同步重画相关线（P47） | 引脚跟随了（引脚跟、线不跟，连接 86→84） |
| 重画后旧标签 id 还能用吗 | **不能**；重读 `getAll()` 取新标签 id（P48） | 旧 id（会 NOT_FOUND 或改到别的对象） |

---

## 4.1 「一根线横穿几个网络标签」→ 梳状短接

| 想判断 | 依据 |
|---|---|
| 是否真的短接 | 网络数↓ + 连接总数不变 + 某网络成员暴涨（P24） |
| 是哪根线干的 | 按 `net` 过滤导线，找段数异常增长的那根（`scripts/audit/dump-net-geom.js`） |
| 一根线挂了几个网名 | 该 `primitiveId` 上的 `Name` 属性个数，>1 即"一名多网" |
| 交点是不是 junction | 渲染图上的**红点**；灰点=悬空端点 |

---

## 5. 导线移动与「不重合」检测 `[全部实测]`

GUI 里的动作「拖一段导线，让它绕开别的线」→ CLI 里拆成两步：**改路径** + **自己算重合**。

| 想做的事 | CLI | 关键点 |
|---|---|---|
| 读所有导线 | `sch_PrimitiveWire.getAll()` | `getState_Line()` 是**扁平数组** `[x1,y1,x2,y2, x3,y3,x4,y4…]`，多段连续写 |
| 拆成线段 | 每 2 个坐标取一对 | 实测长度分布：4→1段、8→2段、12→3段、16→4段、20→5段、28→7段 |
| 改路径 | `modify(id, { line: [[…],[…]], net })` | `line` **可传嵌套多段**；**`net` 必须一起传**（P15：不传就清空，连接直接断）；**含斜线或零长时 `modify` 静默失败**（P40/P41）→ 只能 `remove + add` 重画（勿用 `modify` 做几何还原：它是合并段语义，会残留支线） |
| 给零长导线命名 | `sch_SourcePrimitiveAttribute.addNetLabel({projectId,schematicName,pageName,net,x,y})` | `modify({net})` 对零长线存不住；x/y 取重叠点；文字会从该点铺开，易压器件（P41） |
| **移动/重建零长导线** | **无接口**（`L-036`） | `Wire.add([[x,y],[x,y]])` 返回 `WIRE_GEOMETRY_INVALID: 导线长度为 0`（试 0.1 单位同样按栅格判 0）；前端 `sch_PrimitiveWire.modify` 把已有零长线改到新坐标/改成零长都**返回成功对象但不落库**（回读仍是旧坐标）；`Sch_PrimitiveWire.create` 零长直接 `create failed!`。**推荐善后（L-037）**：不要用空 net 的 5 单位 stub（悬空端灰点、`$1N…` 自动网、压在符号脚上）；把电源符号外移 10 单位，用 `Wire.add({line:[[符号脚],[器件脚]], net:'+5V'|'GND'})` 画两端都落在引脚上的正常导线 |
| 带 `net` 的 `Wire.add` 之后 | 自动生成 `key=Name` 网名标签 | 与既有电源导线一致设为隐藏：前端 `sch_PrimitiveAttribute.modify(labelId,{valueVisible:false})`（源接口无该字段），回读 `vis:false` |
| `removeNetLabel` 删标签会不会持久 | 返回 `ok:true`、当次 DRC 也降，但**未 `save()` 可能被后续源同步/重载还原**（XIN `e1027` 复活，L-037） | 删除后显式 `await eda.sch_Document.save()`，再重新读取确认；`move-cluster.js` 收尾已补 `save()` |
| 重画导线 | `remove`（传全 options + 删后 `find===null` 断言）→ `add({line,net})` | 挂在旧线上的标签会被**自动重建**：新 id、初位=首段中点、`align=null`（P48，见 §5.3） |
| **移动器件** | `sch_SourcePrimitiveComponent.update({primitiveId,x,y})` | **引脚跟随、导线一根不跟随** → 连接直接掉（P47）；要保持连接必须同时重画相关导线 |
| 把属性文字改朝向 | `updateNetLabel` **没有** `alignMode` 字段；走前端画布对象：`getAll()` 取对象 → `setState_AlignMode(n)` → `wait done()`（`scripts/fix/set-label-align.js`） | `rotation` 有：`updateNetLabel` 支持 `{rotation}`（已验证回读一致） |
| 读回确认 | `getState_Line()` / `getState_Net()` | 方向会被规范化反转（P17），按端点集合比，别比字符串 |
| **导线之间是否重合** | **没有接口，自己算** | `checkComponentOverlaps()` 明写「不检查网络标识或导线」 |
| 器件之间是否重叠 | `sch_Document.checkComponentOverlaps()` | 只比 AABB，边缘/角点接触不算，有 `uncheckedComponents` |
| 几何工具 | `sys_Math.intersects / bboxIntersects / distanceToPoint / containsPoint` | **多边形语义**，不是线段；纯 JS 手算更直接 |

**实测基线（本板，可当作「干净」参照）**

```
57 条导线 → 173 段
① 共线重叠          0 处
② 端点落在别段中段   0 处   （T 型连接，会产生意外连通）
③ 无节点交叉         8 处   （DP/DM × VCC+5V、VCC+5V × CC1/CC2，允许但影响可读）
```

**三类检查的意义不同，别合并**

| 检查 | 电气后果 | 该不该改 |
|---|---|---|
| 共线重叠 | 视觉重复，易误判从属 | **必须改** |
| 端点落在别段中段 | **可能产生意外连接**（最危险） | 确认后改 |
| 无节点交叉 | 通常不连通（原理图约定），但降低可读性 | 可接受，多了再改 |

**「与网络标签重合」怎么判**
数据层**没有字符包围盒**（`BoundingBox` 搜索 0 条），只有锚点 `getState_X/Y` + `getState_FontSize`（常 `null`=10）+ `getState_AlignMode` + `getState_Rotation` + 文字长度。
所以数据层只能粗判；**精确判定改走渲染像素法**（`renderRegion` → 配色分图层，见 §5.4），`[实测]` 已能稳定区分 CLEAR / EDGE / OVERLAP。

---

### 5.1 斜线段：数据层与画布是两套真相 `[实测]`

| 看的地方 | 看到什么 |
|---|---|
| `getAll().line` / `region-dump` 的 `segKinds` | `e1302` 7 段，其中 2 段 `DIAGONAL`（45° 斜穿 4 组信号线） |
| `wire-audit.js` 的 `crossing` | 按 `line` 判交 → 报 8 处（**全部来自 `e1302`/`e1381` 的斜段**） |
| `renderRegion` 出图 | **没有斜线**，画布按正交规范化，只画方框 |

判法：几何事实用 `line`；观感用 `renderRegion`；两者不一致时不要互相推断（P44）。
推论：**重画线后 `crossing` 数不降 ≠ 没修好**——本次 `e1019` 重画消除 2 条自交斜段，8 处交叉一处没少。

**怎么判「是不是走了直角」**：把 `getState_Line()` 逐对拆成段 `[x1,y1,x2,y2]`，算 `dx=x2-x1`、`dy=y2-y1`：
- `dx==0 && dy==0` → `ZERO`（零长）
- `dx!=0 && dy!=0` → `DIAGONAL`（斜段）
- 恰有一个为 0 → `ORTHO`（水平/竖直，直角）

`region-dump.js` 的 `classify` 与 `rewire.js` 的入参校验按**严格 `!== 0`** 判；所以 `[235,315,165,314.99999999999994]` 这种浮点误差也会判成 `DIAGONAL`（伪斜线，P44 那条）。
若只想区分「肉眼直角」与真斜线，需另用容差（如 `|d|≤1e-6`）标成 `NEAR_ORTHO` 并单独告警，**不能当作 ORTHO 直接放过**（否则写回/重建时会带进非正交几何）。

### 5.2 标签朝向字段语义 `[实测]`

| `AlignMode` | 枚举 | 锚点是文字框的哪个角 | 观感（y 向上） |
|---|---|---|---|
| `null` ≡ 3 | 左下(BOTTOM_LEFT) | 右上参考 | 文字在锚点上方偏右（本项目绝大多数） |
| `7` | RIGHT_TOP | 左下 | 文字在锚点下方偏左 |
| `1` | LEFT_TOP | 右下 | 文字在锚点下方偏右 |

其余：1 左上 / 2 左中 / 3 左下 / 4 中上 / 5 中心 / 6 中下 / 7 右上 / 8 右中 / 9 右下。
`Rotation`：`0` 横排、`90` 竖排（`XOUT` 曾因 `rotation=90` 竖排压住 X1 引脚与导线，全页唯一一个）。
标签列整齐的判法：同 x 对齐 + y 等距（B4 同列判据）。

### 5.3 重画导线 → 标签被 EDA 自动重建 `[实测]`

| 重画前 | 重画后 |
|---|---|
| `e1019`（XIN）5 段，标签 `e1027` `(810,372.5)` `align=7` | 新线 `901240b48fa4261f` 3 段（EDA 自插 1 段零长），新标签 `65c7c770029ddc80` `(817.5,370)` = **首段中点**，`align=null`(≡3) |

后果：① 旧标签 id 作废，任何写死的标签 id 清单都要重读；② 新标签落点由**新线首段长度**决定（想对齐先设计首段）；③ `align` 会被重置成默认 —— 重画顺带清掉了异常对齐。
验收仍以 `netMap` 逐键 diff 为准（本次 0）。

### 5.4 文字压图形检测：像素法（补齐 P45 的「做不到」）`[实测]`

1. `sch_Document.renderRegion` 按标签局部窗出 PNG；
2. 按深色主题配色分离图层（容差 ±8）：

| 颜色 RGB | 图层 |
|---|---|
| `(0,0,255)` / 红通道 255 | 网络标签文字（蓝） |
| `(160,0,0)` | 器件符号线框 |
| `(136,0,0)` / `(135,0,0)` | 引脚名 / 引脚号 |
| `(0,136,0)` | 导线 |
| `(0,255,0)` | 图形填充（LED 三角等） |
| `(153,153,153)` | 引脚端点灰点 |

3. 文字掩码膨胀 ±2px 与各层求交，判据：`0` → CLEAR；只有灰点(`pin`) → EDGE（**正常**，锚点就在引脚上）；`≥ max(6, 文字像素×0.5%)` 的 `sym`/`wire`/`fill` → OVERLAP（真压）。
4. 全页盲检：4×3 分块扫（`scripts/audit/scan-overlap.sh`）→ `scan-overlap.py` 按接触像素排序，先看最高块再出图核对。
5. 局限：整图混算归属不到具体标签，要逐标签开窗；`pin` 接触当正常形态过滤掉。

**本次实测三态**：`LED_A` 压三角 → `sym 89 + fill 35`（OVERLAP）；`XIN` 原态 → `wire 332 + sym 288`；U1 左侧整齐列 → 只有 `pin 57`（EDGE）。

---

## 6. 今天由这张表直接推翻的旧结论
**原结论（L-006）**：USB4 / USB5 的 SHELL pin7 悬空 → 疑似漏画，需用户确认。

**实际（L-011）**：

| 位号 | SHELL pin5/6/7/8 的 `noConnected` | DRC 是否报 |
|---|---|---|
| USB2 | 全部 `false`（pin7 接 GND） | 报 5/6/8，共 3 个 |
| USB3 | 全部 `false`（pin7 接 GND） | 报 5/6/8，共 3 个 |
| USB4 | 全部 `false`（pin7 也悬空） | 报 5/6/7/8，共 4 个 |
| **USB5** | **全部 `true`（打了 NC 叉）** | **不报** |

**真相**：DRC 报的那 10 个「悬空脚」，性质是**NC 标识只加在了 USB5 上**，不是四口接线接错了。四个口同料同用途，标识处理不一致——这才是真问题，而且属于 DRC 永远报不出来「为什么」的那类。

---

## 6. K230D 参考工程只读勘察补充（2026-12-19，L-054 / P65）`[实测]`

> 工程 `c037499e554647fba12a601efb40204b`（16 页）；数据来自 `design/k230d/dump-all.json` + `netlist.json`；详见 `design/k230d/README.md`。

| GUI 里看到的 | CLI 实体 / 字段 | 实测值 | 不能据此推断 |
|---|---|---|---|
| 电源/地符号（netflag） | `Component` 图元（`ctype='netflag'`）+ attr `Global Net Name` | 全工程 280 个（GND 144、VDD_3V3 35…）；网名 = `Global Net Name` | 不是 wire 的 `Name` 标签；符号只是视觉摆放，连通靠网名字符串 |
| 五边形方向符号（页间接口 netport） | `Component` 图元（`ctype='netport'`） | 5 个：`PIN5V_OUT_IN+`×3、`8V-24V_IN+`×2；网名在 `Global Net Name` | 与 netflag 是两种图元；**写接口未验证** |
| 短接标识（net tie） | `Component` 图元（`ctype='short_symbol'`，2 个引脚） | 20 个（P04×1、P08×4、P10×12、P13×3） | **它会把两个不同名的网合并成一个网**（网表里只剩其中一个名：P08 `VDD_0V8`→`VDD0V8_CORE`；P10 `I2C4_SCL`→`CAM2_SCL`）→ 网表里"少了一个网名"不等于丢网；**写接口未验证** |
| 不贴器件（灰显 / `NC/…`） | 器件属性 `Add into BOM` = False、`Convert to PCB` = True；attr `Value` = `NC/…` | 22 个 `bom=false,pcb=true`；12 个图上写 NC | 值写 `NC` 与 BOM=False 是两回事（有些仅灰显+注释）；**写接口未验证** |
| 测试点位号 / 值 | `Component` 图元 `ctype='part'`，位号 `TPn`；"值"是 `name_expr`（`comps[].name`），**不在 attr `Value`** | 28 个 TP；TP1 name=`USB0_N`…；TP19~TP26 name 为空 | TP 的 name 是自由文本，不必等于网表网络名（TP17 `5V` vs `PIN5V_OUT_IN+`）；网表 `props.Value` 为 None |
| 总线 | `Bus` 图元 | 本工程 0 条；并行信号逐根网络标签 | 不能用"有没有总线"判断设计规范优劣 |
| 器件"值"的显示 | 器件 attr `Name` = `={Value}` 或 `={Manufacturer Part}` 公式 | 实际显示值在 attr `Value` / `Manufacturer Part` | 从 Component 的 name 直接读会得到公式串 |
| 注释文本（标题/说明/公式/待办） | `Text` 图元 | 132 条；fs 10~50；color 紫 `#9933CC`/红 `#FF0000`/绿 `#00FF00`/灰 | 颜色是视觉语义不是字段语义；不能从文本推断电气 |
| 分区框 | `Rectangle` 图元（纯图形） | 33 个；分区框只有 5 个（P04/P14 蓝框 + P13×3），其余在 P01 框图、P07 图例 | 矩形不参与网表/DRC |
| 架构图箭头 | `Polygon` 图元 | 67 个全在 P01 | **写接口未验证** |
| 网表 | `SCH_Netlist.getNetlist('JLCEDA')` → `components[uid].pinInfoMap[pn].net` | 378 器件 / 1303 引脚 / 209 命名网（141 描述名 + 68 自动名）/ 53 无网络脚 | 无顶层 nets 数组；单脚网 0 个 |
