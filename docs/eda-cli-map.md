# EDA 概念 ↔ CLI 实体 对照表

> 用途：你在 EDA 界面里看到一个东西，想知道「CLI 里它叫什么、怎么取、取到的数代表什么」。
> 标注：`[实测]` 本机真实返回｜`[文档]` 官方说明未验证｜`[推断]` 推理未验证
> 数据基线：副本「USB拓展坞-AI测试副本」，原理图页 `2e50054eb3ec4fbd97473eda266bd795`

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
| 导线 | `Wire` 图元 | `sch_PrimitiveWire.getAll()` | `Line:[x1,y1,x2,y2]`、`Net:'DM4'` | `Net` 可为空串（≠ 断开） |
| 器件引脚 | `ComponentPin`（**纯数据对象**） | `getAllPinsByPrimitiveId(compId)` | `pinNumber` / `pinName` / `x` / `y` | 网表 `pinInfoMap` **没有坐标** |
| **引脚上的 NC 叉（非连接标识）** | 引脚字段 | 同上 | **`noConnected: true/false`** | DRC 不报 ≠ 电气正确，见 §3 |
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
| 改路径 | `modify(id, { line: [[…],[…]], net })` | `line` **可传嵌套多段**；**`net` 必须一起传**（P15：不传就清空，连接直接断） |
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
标签**没有包围盒接口**。只能估：锚点 `getState_X/Y` + `getState_FontSize` + `getState_AlignMode` + 文字长度（`getState_Value()` 的字符数）。
所以「标签是否压住导线」目前只能做**粗判（锚点到线段距离）**，做不到精确的矩形重叠。这是已知局限。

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
