# CLI 经验方法集（Playbook）

> 身份 1 的产出。**只记录实测过的内容**：每条结论后标注证据来源。
> 标注 `[实测]` = 本机真实调用返回；`[文档]` = 官方文档/API 说明，未亲自验证；`[推断]` = 推理，未验证。

---

## 0. 一句话方法论

CLI 不是「命令行画板工具」，而是**异步、有会话、有文档上下文的远程过程调用壳**。
所有坑都来自三个隐含状态：**会话（session）**、**文档（document）**、**落盘/画布两条流水线**。
把这三样管住，其余都是普通 CRUD。

---

## 1. 启动与环境探测

```bash
lceda-pro doctor            # {"ok":true,"value":{"connected":true,"bridgeVersion":"..."}}
lceda-pro session list      # 每个编辑器窗口 = 一个 session
lceda-pro mode query        # offline / half_offline / ONLINE
lceda-pro --help            # 命令集的唯一权威
lceda-pro --search <kw>     # 按关键词找命令
```

**命令全集（4.1.128 实测）**：`activate` `open` `stop` `doctor` `session list|close|abort` `mode switch|query` `invoke` `functions` `doc api|external|format` `format validate`，外加全局 `--mcp stdio|http`、`--search`、`--help`。

> 注意：**没有 `export` 顶层命令**。导出全部走 `invoke` 调 API。
> `[实测]` 曾有第三方文档声称有 `export netlist/BOM/Gerber` 子命令，实际不存在。

**PowerShell 抓不到 stdout**：`$x = & lceda-pro --help` 为空，`> out.txt` 也是空文件。用管道 `| Out-String` 或 `Start-Process -Wait -RedirectStandardOutput`。bash 下正常。
打包版固定输出 `NODE_OPTIONs are not supported in packaged apps` 噪音，`grep -v NODE_OPTION` 过滤。`[实测]`

---

## 2. 调用范式

```bash
lceda-pro invoke --session <SID> --timeout <ms> --code "<async 函数体>"
lceda-pro invoke --session <SID> --args '{"k":"v"}' --code-file op.js
```

| 规则 | 说明 |
|---|---|
| `--code` | 是**异步函数体**，用 `await`/`return`，返回值序列化为 JSON |
| 代码内全局对象 | `eda`，调用形如 `eda.sch_Netlist.getNetlist()` |
| 参数传递 | `--args` 必须是 JSON **对象**，代码内用 `__CLI__.args` |
| 大代码 | 用 `--code-file`（Windows 命令行上限 ~32KB，超了会 `ENAMETOOLONG`） |
| **`ok:true`** | **只代表 JS 跑完了，不代表业务成功**。必须检查 `value`，业务失败要在代码里 `throw` |
| 路径 | JS 里一律用正斜杠 |
| 超时 | `REQUEST_TIMEOUT` **不会中断代码**，只丢弃结果；盲目重跑有副作用风险 |

**返回 File/Blob 的转法**（截图、工程包都靠这个）：
```js
const b64 = await new Promise((res, rej) => {
  const r = new FileReader();
  r.onload = () => res(String(r.result).split(',')[1] || '');
  r.onerror = rej;
  r.readAsDataURL(blob);
});
return { b64 };
```
`[实测]` 用于 `.epro2`（557KB）与画布 PNG（190KB+）。

**输出解析陷阱**：出错时 CLI 会在 JSON 信封后**再附一行纯文本**（如 `SESSION_NOT_FOUND: ...`），直接 `json.load` 会报 `Extra data`。解析前只取首个完整 JSON 对象。
`[实测]` 今天踩了 3 次。

---

## 3. 能力矩阵（按域）

### 3.1 工程与文件夹管理 `dmt_Project` / `dmt_Folder`

`dmt_Project` 全部 14 个方法（不再是早期记录的 4 个）：
`openProject(uuid)` → bool｜`createProject`｜`copyProject`｜`deleteProject`｜`getProjectInfo(uuid)`｜`getCurrentProjectInfo()`｜
`getAllProjectsUuid(teamUuid?, folderUuid?, workspaceUuid?)`｜`modifyProjectFriendlyName(uuid, name)`｜
`modifyProjectDescription`｜`modifyProjectCollaborationMode`｜`moveProject`｜**`moveProjectToFolder(projectUuid, folderUuid?)`**｜
`getReadyState`｜`waitForReady`

`dmt_Folder` 7 个方法：**`createFolder(folderName, teamUuid, parentFolderUuid?, description?)`** → folderUuid｜
`modifyFolderName`｜`modifyFolderDescription`｜`moveFolderToFolder`｜`getAllFoldersUuid(teamUuid)`｜
`getFolderInfo(teamUuid, folderUuid)`｜`deleteFolder`

→ **工程可以归集进文件夹**，无需 GUI 手点。`folderUuid` 省略 = 团队根目录。`[实测]`（P34）

- `copyProject` 在 **ONLINE 模式是空操作**：返回 `undefined`/`null`，`durationMs` 仅 2ms，无报错。`[实测]`
- 复制工程的可用路径见 §6。

### 3.2 文档与视图 `dmt_EditorControl`
`openDocument(documentUuid)` → tabId｜`waitForDocumentReady(uuid, ms)` → bool｜`getCurrentRenderedAreaImage(tabId?)` → Blob（**会冻结，见 P23**）｜`zoomToRegion` / `zoomToAllPrimitives` / `zoomToSelectedPrimitives`｜`openPcb3DPreview`

**取证据用 `sch_Document.renderRegion(options)`** → `{ok, value: File}`（`projectId/schematicName/pageName/region{minX,minY,maxX,maxY}/width/format`），源数据直出、不受 UI 焦点影响。`[实测]`
配合 `sch_SelectControl.doSelectPrimitives(ids)` + `zoomToSelectedPrimitives()` 可定位任意图元。

### 3.3 原理图源数据（**不要求打开文档**）
`sch_SourcePrimitiveComponent`：`add`（放置器件）/ `replace`（换料）/ `update` / `updateAttribute` / `addNetFlag` / `remove` / `get`
`sch_SourcePrimitiveWire`：`add`（连导线）/ `remove` / `removePinWires`
`sch_SourceDocument`：`waitForPersistReady` / `getPersistState`

### 3.4 网表与连接关系
- `sch_Netlist.getNetlist()` → **JSON 字符串**（需 `JSON.parse`），非对象。`[实测]`
- 顶层键：`version / projectId / components / designRule / differentialPair / netClass / equalLengthNetGroup / differentialPairGroups`
- `components` 键名形如 `gge1`，**不是位号**；位号在 `props['Designator']`
- **连通性在 `components[k].pinInfoMap`**：`{ name, number, net, pinClass, pinDifferentialPairClass, props }` → 引脚到网络名，这是做引脚/外设分析最直接的入口。`[实测]`
- `pcb_Net.getNetlist()` → 文本（约 54KB 级）；**3D 预览页激活时返回 `null`**，甚至抛 `Cannot read properties of null (reading 'map')`。`[实测]`
- `sys_Tool.netlistComparison(netlist1, netlist2)` → `ISYS_ToolNetlistComparisonItem[]`，两份网表对比。`[文档]` 未跑通

### 3.5 DRC
```js
eda.sch_Drc.check(strict, userInterface, includeVerboseError)
```
**参数顺序是 `(strict, userInterface, includeVerboseError)`** —— 极易错。`[实测]`

| 组合 | 返回 |
|---|---|
| `check(true, false, false)` | boolean 门禁；`strict=true` 时 **warning 也算不通过** |
| `check(true, false, true)` | `ISCH_DrcError[]`，字段 `{type, rule, net, primitives}` —— **没有 message 字段**；`type` ∈ `fatalError / error / warn` |

`primitives` 里每项含 `{primitiveId, sheet, designator, name}`，能精确定位到器件引脚。
PCB 侧另有 `pcb_Drc.check / checkDetailed / getDrcResult / startRealTimeDrc / stopRealTimeDrc`。`[实测]`

### 3.6 制造与导出（全部走 `invoke`）
- **本地文件系统** `sys_FileSystem`：`saveFileToFileSystem(path, File)` → bool（**只能写 `getEdaPath()` 之内**，越界静默 false，见 P27）｜`createDirectoryInFileSystem(fullPath)`｜`existsPathInFileSystem`｜`listFilesOfFileSystem`｜`getEdaPath`｜`readFileFromFileSystem`｜`deleteFileInFileSystem`
- **取源数据** `sys_FileManager.getDocumentSource(uuid)`（**忽略 uuid、每次内容都变**，见 P26）｜`getProjectFileByProjectUuid(uuid, name)` → `File`（`.epro2` 整包，**唯一可信**）｜`importProjectByProjectFile`- `pcb_ManufactureData`：`getGerberFile` / `getPickAndPlaceFile` / `get3DFile` / `get3DShellFile` / `getBomTemplates`
- `sch_ManufactureData`：`getNetlistFile` / `getSimulationNetlistFile` / `getExportDocumentFile`

### 3.7 文件进出 `sys_FileManager`
`getProjectFileByProjectUuid(uuid, fileName)` → File（`.epro2`，需**工程管理 > 下载工程**权限，无权限恒 throw）
`importProjectByProjectFile(file, fileType, props, saveTo)` → `IDMT_BriefProjectItem`
`getDocumentSource` / `setDocumentSource` / `extractProjectInfo` / `importLibrary`

### 3.8 器件库
`ILIB_DeviceBatchSearch*` 系列（批量检索），`ELIB_DeviceJlcLibraryCategory`（嘉立创贴片库分类），`lib_Symbol|Footprint.getRenderImage`。`[文档]` 未实测

### 3.9 打包成 MCP
`lceda-pro --mcp stdio|http [--port 3030]` —— 内置 MCP server，不必自己封装桥接。`[文档]` 未实测

### 3.10 网络标签与网络符号（本节按「看什么 → 实际含义」写）

先分清**两类完全不同的东西**，它们名字都像「网络标签」，但机制相反：

| 类别 | 图元类型 | API | 连接机制 |
|---|---|---|---|
| **网络符号 netFlag**（+5V / GND / 模拟地 / 保护地 符号） | `Component` 图元 + 其属性 | `sch_PrimitiveComponent.createNetFlag` / `sch_SourcePrimitiveComponent.addNetFlag` | **靠 `Global Net Name` 字符串全局连接**，坐标只是视觉摆放 |
| **网络标签 netLabel**（贴在导线上的命名） | 独立 `Attribute` 图元 | `sch_PrimitiveAttribute.createNetLabel` / `sch_SourcePrimitiveAttribute.addNetLabel\|updateNetLabel\|removeNetLabel` | 靠坐标落在导线上 + `net` 字段 `[文档]` 本板未使用，未实测 |

**字段语义对照（`[实测]` 副本 USB拓展坞，1227 条属性图元）**

| 看什么 | 实际返回 | 真实含义 | 不能据此推断 |
|---|---|---|---|
| `sch_PrimitiveAttribute.getAll()` | 1227 条 | 全页**所有**属性图元：器件属性、引脚属性、图框属性混在一起 | 不能当作「标签列表」 |
| `.filter(a => a.getState_Key()==='Global Net Name')` | **26 条**（12 GND + 14 电源） | 就是 netFlag 的网络名属性，一块板有几个电源/地符号就有几条 | 不含导线上的 netLabel |
| `getState_Value()` | `+5V` / `GND` / `VCC+5V` | **电气连接的唯一依据**（字符串相同即同网络） | 不是显示文本，改名=改电气 |
| `getState_ParentPrimitiveId()` | `e663` | 指向所属 netFlag 的 **Component 图元** | 不指向导线、不指向引脚 |
| `sch_PrimitiveComponent.get(parent)` | `{PrimitiveType:'Component', Name:'GND', X, Y}` | 符号本体；`Name` 与 `Global Net Name` 的 Value 一致 | `X/Y` 是符号原点，**不是**连接点 |
| `getState_X()/Y()`（属性自身） | `895,300` vs 器件 `895,315` | 文字标签的绘制位置，与器件原点差一个偏移（此处 15） | 两者都不能当「连接点」用 |
| `sch_PrimitiveWire.getAll()` | 57 条 `{PrimitiveId, Line:[x1,y1,x2,y2], Net, Color, LineWidth, LineType}` | 导线**自带 `Net` 字段**，可直接得到该段导线的网络名 | `Net` 可能为空串 ≠ 未连接 |
| `sch_Netlist.getNetlist()` | 顶层键只有 `components / designRule / differentialPair / netClass / equalLengthNetGroup / differentialPairGroups` | **网表里没有 `nets` 对象**，网络由 `components[k].pinInfoMap[pin].net` 隐式聚合 | **网表里查不到任何标签的存在、位置或归属** |

> **核心结论**：`Global Net Name` 是「全局网络名」，**电气连接由字符串决定，与坐标无关**。
> 实测证据：26 个符号里有 1 个 GND 符号 `(200,735)` 距最近导线 **68 单位**（悬空），但网表里 GND 依然 27 个引脚全通 `[实测]`。
> 所以「移动电源/地符号的位置」不改变任何连接，只改变原理图可读性。

**两种管线接口的差异**
- 图元类 `sch_PrimitiveAttribute.*`：作用于**当前画布**，无显式上下文参数
- 源数据类 `sch_SourcePrimitiveAttribute.*`：无「当前图页」概念，每个方法必须同时带 **`projectId` + `schematicName` + `pageName`** 三段定位（`schematicName` 工程内唯一，`pageName` 图页内唯一）`[文档]`
- `addNetLabel` 入参只有 `{projectId, schematicName, pageName, net, x, y, rotation?, mirror?}` —— **没有 parent、没有引脚号**。标签与导线的绑定是**几何的**，不是逻辑的。`[文档]`

---

## 4. 已知坑（**每次开工前必读**）

### P1 · 一个会话 ≈ 一个文档上下文 ★最坑
跨文档读取会静默失败。实证：在「以 PCB 为主」的会话里
`openDocument(原理图)` → `waitForDocumentReady` → `sch_Document.waitForAllDocsConsistent()`（返回 `timeout:false`，即已一致）
→ `sch_Netlist.getNetlist()` **返回空串（长度 0）**，无异常。
同一文档、同样调用，在「以原理图为主」的会话里返回 70243 字符。`[实测]`

**结论**：多文档并行分析必须**一个文档一个会话**。这也是并行 agent 分工能成功的原因。

### P2 · 同一工程开在两个窗口时，后开的窗口读不到
用户窗口已打开某工程时，新建 headless 窗口再 `openProject` 同一工程：
`getReadyState()` 返回 **`"ready"`**，`openDocument` 也返回 tabId，但
`waitForDocumentReady` 等 150 秒仍 **`false`**，`getNetlist()` 返回空串。
换到已打开该工程的窗口，146ms 全部成功。`[实测]`

**结论**：**工程级 ready 会骗人，只有文档级 ready 可信**。多窗口操作同一工程前先确认没有别的窗口占着。

### P3 · headless 会话活不过客户端重启
客户端重启后旧 sessionId 全部失效（`SESSION_NOT_FOUND`）。`[实测]` 今天丢过两个会话。
自动化流程必须有重连：`session list` → 不存在则 `open --headless true` + 重新 `openProject`。

### P4 · Source API 异步落盘，有两条独立等待链
`ok:true` 只表示进了落盘队列。`[文档]`
- 要**磁盘最新**（关工程/换会话/交付/别的进程读文件）→ `sch_SourceDocument.waitForPersistReady`
- 要**画布最新**（读网表/DRC/区域查询/飞线）→ `sch_Document.waitForAllDocsConsistent`
混用会读到旧数据，并误判成「接口坏了」。

### P5 · 截图是「视口」不是「整页」，而且会冻结
`getCurrentRenderedAreaImage` 返回当前渲染视口，要整页得先 `zoomToBoardOutline` 或自行调视图。
**更关键：会话不再前台渲染后，它返回的还是上一帧，尺寸/字节完全一样（P23）。**
所以「看画面」一律走 `sch_Document.renderRegion`。`[实测]`
且 `zoomTo` 的 **Y 轴疑似反向**（传 240 结果落在 398），agent 靠试错校准才截到整页。`[实测]`

### P6 · 单位混用
同一份数据里板框是 **mil**（`1181.1024×3937.0079` = 30×100mm），器件坐标又是 **mm**（`x∈[0,30]`）。换算错极隐蔽。`[实测]`

### P7 · props 大量是公式引用
`Name` 常见值是 `={Value}` / `={Manufacturer Part}`，直接取会拿到公式串。
必须：值以 `={...}` 开头 → 取括号内字段名 → 回 props 读真实值。`[实测]`
另：`LCSC Part Name` 存的是**中文名称**（如「typec」），**真正的立创编号在 `Supplier Part`**（如 `C9900016956`）。`[实测]`

### P8 · `--search` 的模糊匹配会返回一堆无关项
关键词没命中时会按相关度返回不相关命令，容易误以为「有这条命令」。以 `--help` 的命令列表为准。`[实测]`

### P9 · 离线专属接口在 ONLINE 模式直接报错
`sys_FileSystem.getProjectsPaths()` → 「非半、全离线客户端环境无法调用本接口」。
`dmt_Project.getAllProjectsUuid()` → 返回 0 个（不报错，但结果误导）。`[实测]`

### P10 · 「最近导线的网络名相同」不能证明「已连接」★方法论坑
判定标签是否落在导线上，**必须同时要求距离 = 0**，只比网络名会误判。
实证：GND 符号 `(200,735)` 最近导线确实是 `e1320 / GND`，但距离 **68.01 单位**——它根本没接上，只是最近的那根线恰好也叫 GND。我第一版脚本只比名字，得出「24/26 一致」的错误结论。`[实测]`

### P11 · 导线 `Net` 为空串 ≠ 断开
57 条导线里有 2 条 `Net` 是空串（`30966c8fde0aa07a`、`3ebc239364f9cf3d`），但它们的端点上挂着 GND 符号——网络名由符号提供，导线自身不需要名字。
注意这 2 条恰好都是 16 位长 id，而其余导线是 `e714` 这类短 id；两者差异原因未查清。`[实测]`

### P12 · 图元 ID 有两种格式
同一页面里 `e1277`（短，4~5 字符）与 `5490ec6747c8104c`（长，16 位十六进制）并存。
做 ID 集合比对时不要假设格式统一；也**不要**假设「短 id = 自动生成、长 id = 手工新建」，该对应关系未验证。`[实测]`

### P13 · `getAll()` 的数量不是你以为的那个数 ★计数陷阱
`sch_PrimitiveComponent.getAll()` 返回 **52**，但器件只有 **25**。52 = 25 器件 + **26 个电源/地符号**（它们也是 `Component` 图元）+ 1 个图框（`Name` 空、坐标 `(0,0)`）。
`sch_PrimitiveAttribute.getAll()` 返回 **1227**，其中 `Pin Name/Number/Type` 各 132 条，`Global Net Name` 仅 26 条。
**判别法**：有 `getState_Designator()` → 器件；`getState_Name()` ∈ {`+5V`,`GND`,…} → 符号；`Name` 空 → 图框。`[实测]`

### P14 · 网表 `pinInfoMap` 没有引脚坐标，但图元层有
要判断「符号/标签贴在哪个脚上」时，网表给不了坐标。必须走
`sch_PrimitiveComponent.getAllPinsByPrimitiveId(compId)` → 返回**纯数据对象**（字段直接读，不是 `getState_*`），含 `pinNumber / pinName / x / y / **noConnected**`。
`noConnected` 就是 GUI 里的 NC 叉，**DRC 靠它决定要不要报 floatpin**。`[实测]`

### P15 · `modify` 不传 `net` 会**清空**网络 ★写操作坑，会真断线
`sch_PrimitiveWire.modify(id, { line })` 只传 `line`，导线的 `net` 会被清成 `""`，该导线随即失去网络归属、连接断开。
实证（副本 e633，端点全程未动）：`net` 从 `DM4` → `""`，`U1.1` 从 `DM4` 掉进自动网络 **`$1N633`**（名字里就是导线 id），`DM4` 只剩 `USB2.2`。补传 `net:'DM4'` 后立刻恢复，端点距引脚 `(0,0)`。
**规则：改路径必须 `{ line, net }` 一起传；改完必须回读 `net` 与 `netMap`，不能只看 `line`。** `[实测]`

### P16 · 只有器件有重叠检查，导线与标签没有
`sch_Document.checkComponentOverlaps()` 的 remarks 明写「**不检查网络标识或导线**」，且只比轴对齐包围盒、边缘/角点接触不计入、失败项进 `uncheckedComponents`（该列表非空时不能判定「无疑似重叠」）。
导线重合、交叉、T 接**没有现成接口**，必须自己算几何（`getAll` → 拆段 → 两两比较）。
本板实测：57 条导线 → **173 段**，全量两两比在 100ms 级，代价可接受。`[实测]`

### P17 · `modify` 的 `line` 方向会被规范化
传 `[655,370,685,370]` 读回 `[685,370,655,370]`；传 `[685,370,655,370]` 读回 `[655,370,685,370]`。**输入输出方向相反**。
所以「改了又改回」不能靠字符串相等判断，要判断**端点集合相等**（几何等价）。`[实测]`

### P18 · `modify` 是「合并段」语义，**不能用来精确还原** ★最贵的坑
把 19 根导线按备份几何用 `modify({ line: 段数组, net })` 还原，实测结果：

- 新段确实写进去了，但**旧段没有被删掉** → 残留支线（`e2332`、`e2177`、`e2487` 的用户支线仍在）
- 出现**重复段与零长段**：`[900,350, 805,350, 900,350]`
- 更糟的是 **丢失原有段**：`e1302` 从 U 形变成两条水平线，垂直段消失，`net` 也跟着从 `VCC+5V` 变 `""`
- 部分线返回 `ok:true` 但几何完全没变（`e714`）

结论：`modify` 适合「在已有导线上加/改局部」，**不适合做「把这条线变成另一条线」**。
精确还原只能用 `sch_SourcePrimitiveWire.remove` + `add`。`[实测]`

### P19 · `setState_Line()` 在 Source 层**无效**
`ISCH_PrimitiveWire` 确实暴露了 `setState_Line` / `setState_Net`，调用返回正常、不报错，
但 **1.8 秒后重读，`line` 与 `net` 与调用前完全一致**（`e1302`、`e714` 双例验证）。
不要被「方法存在 + 调用无异常」骗过去。`[实测]`

### P20 · `line` 的两种格式含义不同，扁平数组只有一段
`Array<number> | Array<Array<number>>` 都合法，但：

- `[[x1,y1,x2,y2],[x2,y2,x3,y3]]` = **两段**（推荐）
- `[x1,y1,x2,y2,x3,y3,x4,y4]` = **一整段折线**，多折线在这种写法下会被写歪/合并

`add` 的 remarks 还明确：相邻点必须水平或垂直，斜线报 `WIRE_GEOMETRY_INVALID`。`[实测+文档]`

### P21 · 「导线穿过引脚不连通」有例外：**折点会连通**
`add` 文档写「导线从连接点上穿过不会连通」，但实测：一根折线的**中间拐点**落在引脚坐标上时，该引脚被并入该导线网络。
原因：拐点本身是相邻两段的**端点**，符合「引脚作为线段端点才连通」。

这是本轮致命短路的成因：一条 DP 线被画成蛇形，拐点依次压住 `USB1.A5/A6/A7`，
`CC1` 网络同时含 D+ 与 D-（`U1.9/DM`、`U1.10/DP`、`A6/DP1`、`A7/DN1`、`B6/DP2`、`B7/DN2`），USB 数据线正负短路。

**检测方式**：区分「整根导线的首/尾端点」与「折线内部拐点」，只对后者报警。判据已进 `wire-audit.js` 的 `pins.midCross`。`[实测]`

### P22 · `.epro2` / `.epru` 可读，但几何不完整
`.epro2` 是 zip；解包后 `.epru` 是**多个 JSON 用 `|`+换行分隔**的文本，分隔符不规则，
需用**括号平衡扫描**（7073 个对象，0 失败）。导线几何在 `{"startX","startY","endX","endY","lineGroup"}` 上，
`lineGroup` 即导线 id，**y 需取负**（与画布 Y 轴反向）。

但：`type:"WIRE"` 有 57 个，带几何的 `lineGroup` 只有 **53** 个，**4 根取不到**。
按不完整的原始几何重建，实测掉了 11 个引脚连接（GND −8、+5V −5）。
**epru 适合做差分（哪些线被改过），不适合做完整重建。** `[实测]`

### P23 · 截图会**冻结**：`getCurrentRenderedAreaImage` 不是「当前画面」★证据类坑
会话失去前台焦点后，该接口返回的是**最后一次真实绘制的帧**，之后 `zoomToRegion` / `zoomToSelectedPrimitives` /
`openDocument` 的返回值都在变（能拿到新的 `{left,right,top,bottom}`），但图像**三个帧字节完全相同**。

实测：连截 3 帧，`blob.size` 恒为 `173517`、base64 长度恒为 `231356`，而缩放目标已从全页换到 `e1202` 的 bbox。
**结论：拿冻结帧当证据 = 假证据。** 若只看图不看字节，会以为"画面就是那样"。

**正解**：`sch_Document.renderRegion()` —— 直接从源数据渲染，不经过 UI 光栅化，永远是当前数据结构：

```js
const res = await eda.sch_Document.renderRegion({
  projectId, schematicName: 'Schematic1', pageName: 'P1',
  region: { minX, minY, maxX, maxY },   // 单位 10 mil，minX>=maxX 视为空区域
  width: 1600, format: 'png'            // format 支持 png / svg
});
const file = res.value instanceof Blob ? res.value : res;  // ★ 它自己也返回 {ok,value}
```

- 区域是**轴对齐矩形**，一次只能渲一块；要看全局就给整页 bbox。
- `value` 是 `File`，**不能穿 JSON 边界**，必须在同一进程内 `FileReader` 转 base64 —— 与 `.epro2` 同套路。
- 背景**透明**，深色主题下看似黑底，不是渲染失败。`[实测]`
- 脚本：`scripts/audit/render-region.js`

**判据**：任何"我用截图确认过"的结论，必须能说出**用的是哪个接口**；`getCurrentRenderedAreaImage` 需附字节数并验证两帧不同，否则按未验证处理。

### P24 · 一根线横穿多个网络标签 = **梳状短接**，网络数减少但引脚数不变
把一根线的端点/折点拖到若干个不同网络的导线端点上，每个交点会生成 **junction（红点）**，
于是 N 个网络被并成 1 个。典型指纹：

| 观测 | 值 | 含义 |
|---|---|---|
| 网络数 | 20 → 18 | **减少** |
| 引脚连接总数 | 86 → 86 | **不变** |
| 某个网络成员数 | CC2: 2 → 8 | 吞并了 DP(3) + DM(3) |
| 消失的网络 | `DP`、`DM` | 成员整体并入 `CC2` |

**与「断线」的区分**：断线 → 连接总数**下降**、出现空 `net`；短接 → 连接总数**不变**、网络数**下降**、某网络成员**暴涨**。
这一条比"几何上是否压住标签"更硬：几何重合可能无害（无 junction），但 junction 一定连通。

**定位手法**（`scripts/audit/dump-net-geom.js`）：按 `net` 过滤导线，看哪根线的段数异常增长，
并检查该线是否挂着**多个 `Name` 属性**（一个导线应只有一个网络名，多个即"一名多网"）。
`[实测]` 本次 `e1202`：基线 `[[115,645,145,645]]` 单段 → 现在 15 段（竖线 + 三个齿），
同时挂 `Name=DP/DM/CC2` 三个属性，三个齿端点分别落在 B5/B6/B7 三条引出线上。

**修的时候别只修一根**：一根梳子往往吃掉的是**N 根命名桩**。只恢复其中一根 →
网络数会回到 20，但**连接数会少 N-1**（本次少 2，CC2 缺 B5、DM 缺 B7）。
判据：网络数对、连接数不对 → 还有桩没补。

### P25 · 器件引脚坐标是**倒序**的，不能按图形或标准引脚定义推断 ★命名错位坑
`USB1`（USB-C 母座）B 面实测：

```
B9 VBUS y=615   B8 SBU2 y=625   B7 DN2 y=635
B6 DP2  y=645   B5 CC2  y=655   B4 VBUS y=665
```

图上文字从 B4 往 B9 排（y 递减），但 **B5(CC2) 的 y 比 B7(DN2) 大**，即视觉上 B5 在 B7 下方。
按「图上谁在上谁就是 B5」或「USB-C 标准排布」去给命名桩贴网络名，**两颗必然贴反**。
后果：网络数、连接数全对，**但成员互换**（CC2 拿到 B7、DM 拿到 B5），DRC 不报，只有 `netMap` 逐键 diff 能抓到。

**唯一可靠来源**：

```js
const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(componentPrimitiveId);
// 每项：getState_PinNumber() / getState_PinName() / x / y / rotation
```

**判据**：给引脚命名前，先读该脚 `{number, name, x, y}` 三元组；命名后必须用 `netMap` 验证
「`位号.引脚` 是否真的落到了预期网络」，不能只看网络数与连接数。`[实测]`

### P26 · `getDocumentSource(uuid)` **忽略 uuid**，且每次调用内容都变
传 `{documentUuid}`、`{projectId,documentUuid}`、裸字符串三种形式，命中的是**同一份**源数据；
两次调用只有 `client` / `updateTime` / `version` 不同，`docType` 恒定。

后果：想「逐文档导出源数据」会拿到 N 份同一个文档，且互相 diff 全是噪声。

**正解**：`sys_FileManager.getProjectFileByProjectUuid(uuid, name)` → `.epro2` 整包，
本地解包拿 `.epru`（含全部文档），再用 `scripts/backup/postprocess.py` 按 `DOCHEAD`+文档头切段。
`getDocumentSource` 只适合拿「当前活动文档」的即时文本。`[实测]`

### P27 · 本地写盘被限制在 `getEdaPath()` 之内，且**静默失败**
`sys_FileSystem.saveFileToFileSystem(path, File)` → `boolean`：

| 调用 | 返回 | 实际 |
|---|---|---|
| `('D:/…/设计目录/x.txt', File)` | `false` | **没写**，不抛错 |
| `('<getEdaPath()>/x.txt', File)` | `true` | 写出成功 |

- 参数顺序是 **(path, File)**；`(File, path)` 会报 `readAsDataURL: parameter 1 is not of type Blob`。
- 只能传 `File`/`Blob`，直接传字符串会走同一条报错。
- `createDirectoryInFileSystem(fullPath)` 可建目录（单层），返回 `true`。
- `getEdaPath()` 本机 = `C:\Users\LNN\Documents\LCEDA-Pro`；`getProjectsPaths()` 在 ONLINE 模式**不可用**
  （报「非半、全离线客户端环境无法调用」）。

**所以跨目录写文件的正确流程**：EDA 写到自己的目录 → 本地 shell 再搬进工作区。`[实测]`

### P28 · `.epro2` 每次导出哈希都不同，但拆出的图元 **逐行零差异**
同一工程连续导出两次：`.epro2` 559000 B / sha256 不同（zip 时间戳、缩略图），
但解包 → 按文档拆成 `.jsonl` 后，**2397 行完全一致**。

含义：
- 不能用 `.epro2` 哈希判断「工程有没有变」——它永远在变。
- **判断变化只能用 jsonl diff**，这也正是它适合进 git 的原因。
- `.epro2` 只做「整包回滚兜底」，不进仓库（见 `docs/git-workflow.md` §6）。`[实测]`

### P29 · 一根线挂多个网名 = 串联短接；网络数↓而引脚连接数**不变**就是它 ★最高危
判据（`scripts/audit/diff-snapshot.py` 已自动输出）：

```
L2：网络数 20→17，连接数 86→86        ← 合并而非断线
L1 聚合：{ 'e1664': ['DP4','GND','DM4','+5V'] }   ← 一根线挂 4 个 Name
```

本次实测：`e1664` 基线是 `[[105,260,75,260]]`（30 单位短桩，只挂 DP4），
被拉成 **x=75、y250→340 的竖线**，横向串起 4 个节点：

| 位置 | 基线应属 | 线 id（基线） |
|---|---|---|
| (75,250) | GND | `e1767` `[[105,250,75,250]]` |
| (75,260) | DP4 | `e1664` `[[105,260,75,260]]` |
| (75,270) | DM4 | `e1667` `[[105,270,75,270]]` |
| (75,315) | +5V | `e2512` 5 段折线 |

后果：GND 27 脚 + DP4 2 脚 + DM4 2 脚**全部并入 +5V** —— 电源对地短路。
DRC 只在有的工程里报 `SHOWFLOATING`/`CHECKFLOATPIN`，**不会报「电源短路」**，所以必须靠 netMap。

**修复**：删整根线 → 照基线几何逐根 `add`（含 net）。别用 `modify`。`[实测]`

### P30 · `add` 会自动插入零长段与回折段 → 段数膨胀**不是**用户拖动的证据
传 5 段干净折线 `[[105,280,75,280],[75,280,75,315],…]`，回读得到 9 段：

```
[75,280,75,280]   ← 零长段（EDA 自动插）
[125,315,75,315]  ← 回折段（原路返回）
```

基线 `e2512` 本身的 9 段里也有这类回折，说明**这是 EDA 的存储习惯，不是脏数据**。
教训：上一轮把「段数普遍偏多」当成「用户整体拖动过图」是**误判**，
段数只能用来发现「某根线被改过」，不能用来推断改动范围。`[实测]`

### P31 · `add` 拒绝斜线段，报 `WIRE_GEOMETRY_INVALID`
```
add(line=[[125,315,75,280]], net='+5V')
→ { ok:false, error:{ code:'WIRE_GEOMETRY_INVALID', message:'导线第 1 段不是水平或垂直' } }
```

基线 `e2512` 里那条斜线是 GUI 画出来的，CLI 只能画正交线。

**等效替代**：把斜线换成两点间直角路径（竖+横），只要**端点集合不变**，电气等价。
```
[125,315,75,280]  →  [75,315,75,280] + [75,315,125,315]
                      （这两段当时已存在，斜线本就是冗余捷径）
```
修完必须用 `netMap` 逐键比对确认端点仍连通。`[实测]`

### P32 · 推不上 GitHub ≈ 代理节点死了，跟 git/TLS 配置无关 ★排障优先看这条

现象会骗人，四层假象按出现顺序：

| 层 | 看到的现象 | 容易误判为 |
|---|---|---|
| DNS | `Trying 198.18.0.46:443` | 域名被墙 |
| TCP | `Test-NetConnection github.com 443` = **True** | 网络是通的 |
| TLS | `schannel: failed to receive handshake` / `CRYPT_E_REVOCATION_OFFLINE` | 证书吊销检查问题 |
| HTTP | 走代理 `CONNECT` 返回 **200** | 代理可用 |

**`198.18.x.x` 是 Clash TUN 的 fake-ip 地址段**，不是真实 IP；TCP 能建连是因为连的是本地 TUN 网卡，
握手必然失败。`CONNECT 200` 也是假的——mihomo 收到 CONNECT 就先回 200，之后才去连上游。

**三条命令定位**（`[实测]`）：
```bash
curl -sS --noproxy '*' -o /dev/null -w '%{http_code}\n' https://www.baidu.com   # 200 → TUN 本身正常
curl -sS -x http://127.0.0.1:7897 -o /dev/null -w '%{http_code}\n' http://cp.cloudflare.com/   # 502 → 上游挂了
powershell -File scripts/repo/mihomo.ps1 -Action status                          # 看 now 是否 alive=False
```
**判据：国内 200 + 境外 502/000 = 节点死，不是 git 问题。** 纯 HTTP 境外请求返回 **502** 是
mihomo 明确指出站失败，比 TLS 错误更早、更准。

**关键补充**：
- **`/proxies` 里的 `history[].delay` 是历史值，不是实时值** —— 香港02 显示 `delay=55`，但 `/proxies/<name>/delay`
  实时测返回 `{"message":"Timeout"}`。**判活必须用实时的 `-Action delay`，不能信 status 里那个数字**，
  否则会以为节点是好的、反复重试。
- 混合端口是 **7897**（`mixed-port`），不是环境变量里的 6010；环境变量里的代理值可能早已失效
- 控制接口只开在命名管道 `\\.\pipe\verge-mihomo`，**TCP 9097 不监听**
- 管道响应**多数是 chunked，但短响应（如 `/delay`）是 Content-Length**：不做分支判断会解出空串，
  必须先看响应头里的 `Transfer-Encoding`
- 切节点后 `curl` 立即恢复 200，`git ls-remote` 拿到 `c44066b` → 一次 `git push` 成功

**稳定性观察**（`[实测]` 本次两轮）：切到香港02 后成功推了一次，1 分钟后同一节点 `/delay` 就 Timeout 了。
**这类机场节点会在分钟级抖动**，所以正规做法是 `push.sh` 自动重试，而不是每次手动重来。

**别浪费时间的做法**：先 `mihomo.ps1 -Action status` 看 `now` 节点，`alive=False` 就直接切；
切完仍不通才去查 git 配置。本次在 `sslBackend`/`schannelCheckRevoke`/`http.proxy`/`GIT_SSL_NO_VERIFY`
上试了 9 种组合全部无效，真正原因是 `Proxies` 组选中的香港01 `alive=False`。

### P33 · 标签检查只覆盖「标签↔导线」，**标签↔标签完全没有检查**

`wire-audit.js` 的 `labels` 段只产出两项（源码 L315-323 求 rectHits、L435-439 求 dangling、L462-467 输出）：

| 输出字段 | 查什么 | 不查什么 |
|---|---|---|
| `dangling` | 标签距最近导线 `distance != 0`，或网络名与导线不一致 → 判悬空 | 标签有没有压到别的东西 |
| `diffNetRectHit` | 标签文本框压到**异网络**导线 | 压到**同网络**导线（视为正常） |

**因此 `labels` 段永远只报这两类。** 以下三类目前**无任何脚本能查**：
- 标签与标签互相重叠（不同网名的两个标签叠在一起，视觉不可读、易误判归属）
- 标签压到器件位号 / 器件图形
- 标签压到电源/地符号

判据：`wire-audit.js` 跑完 `labels.danglingCount == 0` **不等于**标签没问题，只等于"没悬空、没压异网络导线"。
要查重叠必须先补检查项（记为 `execution-plan.md` E13 的第一个动作）。`[源码核对，非推测]`

补检查项的实现要点（未实现，留作 E13）：
- 取 `key ∈ {Name, Global Net Name}` 且 `valueVisible !== false` 的属性
- 用「文本长度 × 字高」估矩形框：**同单位**（图纸单位）下与导线坐标可直接比，不需要换算
- 两两求交；不同 `value` 的重叠 = 严重（归属易错），相同 `value` 的重叠 = 重复标注（也报，但降级）

---

### P34 · 工程「改名 / 改描述」两个接口恒返回 `false` 且**不生效** ★只在创建时能写

`DMT_Project.modifyProjectFriendlyName(projectUuid, name)` 与 `modifyProjectDescription(projectUuid, description)`
在本环境（lceda-pro 4.1.128，ONLINE 会话，工程在团队空间）实测：

| 调用 | 返回 | 回读 |
|---|---|---|
| `modifyProjectDescription(P, 'probe-text')` | `false` | 仍为旧描述 |
| `modifyProjectDescription(P, 'probe\nline2')` | `false` | 同上 |
| `modifyProjectDescription(P, undefined)`（清空） | `false` | 同上 |
| `modifyProjectFriendlyName(P, 新名)` | `false` | 仍为旧名 |

接口无 `remarks`、无 `error`、不抛异常 —— **纯静默失败**。但 `createProject` 时传入的 `description` 是生效的
（本工程 `Arduino UNO R3 最小系统板 · 原理图` 的描述即创建时写入，`getCurrentProjectInfo()` 可回读全文）。

**结论**：阶段信息必须在 **`createProject` 那一刻**写进描述；建完再补，CLI 路径不通。
判据：`ret === false` 且回读未变 → 不要再换第三种写法试，直接按"只能创建时写"处理。

---

### P35 · 删图元只有 Source 路径有效；`sch_Primitive*.delete()` 是死路

| 写法 | 结果 |
|---|---|
| `sch_PrimitiveWire.remove(base, id)` | `EXECUTION_ERROR: remove is not a function`（该类无 remove） |
| `sch_PrimitiveWire.delete(base, id)` | 返回 `false`（签名只接 `primitiveIds`，首个参数传 base 对象即无效） |
| `sch_PrimitiveWire.delete(id)` | 返回 `false`，图元仍在 |
| `sch_SourcePrimitiveWire.remove({ projectId, schematicName, pageName, primitiveId })` | **`ok:true`，图元消失** |

组件与文本同理：`sch_SourcePrimitiveComponent.remove` / `sch_SourcePrimitiveText.remove`。

**配套坑**：`sch_Primitive*.getAll()` 要**无参调用**。传 `{ projectId, schematicUuid, pageUuid }` 会被当成
`componentType`（或被忽略），表现为「器件数返回 0，导线数却对」——这种半对最容易被误判成"设计缺件"。
判据：`getAll()` 计数与 `getNetlist()` 推出的位号集合不一致时，先查 `getAll` 入参，别怀疑图元。

---

### P36 · uuid 版 base 会在 add 时报 `SCHEMATIC_NOT_FOUND`，而且报的是 `undefined`

```
const sch = await eda.dmt_Schematic.getCurrentSchematicInfo(P);   // 返回对象里 name === undefined
const base = { projectId: P, schematicUuid: sch.uuid, pageUuid: page.uuid };
eda.sch_SourcePrimitiveText.add({ ...base, x, y, text })
// → SCHEMATIC_NOT_FOUND「工程内不存在名称为「undefined」的原理图」
```

同一份 base 交给 `sch_PrimitiveComponent.getAll` / `getNetlist` 又能用，所以这个错极易被归因到"文本接口坏了"。
**稳定写法：名称定位** `{ projectId, schematicName: 'Schematic1', pageName: 'P1' }`
（真实图页名是 `Schematic1_1` / `P1`，`Schematic1` 也能解析成功）。
判据：报错信息里出现 `undefined` 名称 → 换名称定位，不要改参数名。

---

### P37 · 位号/值的文字位置**由库符号决定**，`modify` 无文字偏移 → 排版只能靠留白

`SCH_PrimitiveComponent.modify` 的 `ISCH_PrimitiveComponentModifyOptions` 只有
`x / y / rotation / mirror / designator / name / uniqueId / manufacturer / …`，**没有位号/值文字坐标**。
文字锚点跟符号定义走：位号在本体上方、值在本体下方，各占约 12 单位。

所以「文字叠压」只能靠布局间距解决。实测安全值：

| 关系 | 最小间距 | 依据 |
|---|---|---|
| 同列相邻器件（纵向） | **46** | 本体最高 31（轻触开关）+ 上 12 + 下 12，留 1 余量 |
| 原先用的 30 | 不够 | 电阻本体仅 8 高，值在下、下一颗位号在上，两行直接叠住 |
| 横向列距 | ≥ 140 | 桩线 40 + 网络名文字，再留余量 |

---

### P38 · 离线预检必须建「文字带」模型，否则 0 问题是假象 ★

`uno_layout.py` 早先只查：本体重叠 / 桩线穿本体 / 共线短路 / 端点压引脚 / 十字交叉。
全过（`问题数 0`）却仍然出现「10kΩ 和 C5 叠在一起」——因为**文字根本不在检查模型里**。

补入 `LABEL_LABEL / LABEL_BODY / LABEL_WIRE` 三类检查（位号带在上、值带在下，高 12，宽 `max(40, 本体宽+20)`）后，
同一份坐标立刻报出叠压；改到间距 46 才回到 0。

**判据**：视觉有叠压而预检报 0 → 模型缺项，不要怀疑渲染。补检查项比逐张截图比对便宜一个数量级。
标题类文本同理：`scripts/build/uno_titles.py` 复用同一套矩形/线段模型**自动搜空位**，比手调坐标快且可复现。

### P39 · `remove` 少传 options 会失败，而 `add` 照样成功 → **新旧两条线并存** ★数据污染坑

```js
await eda.sch_SourcePrimitiveWire.remove(id);              // ✗ {ok:false, PARAM_REQUIRED: remove 缺少必填参数：options}
await eda.sch_SourcePrimitiveWire.add({...line, net});     // ✓ 仍然写入
```

后果实测：想「把 e998 改成直角并命名」，结果旧线还在、新线已建 → **58 根导线、两条 XOUT 重叠**，
画面看不出（几何几乎重合），只有 `wireCount` 从 57 变 58 才暴露。

正确写法 + 必须的确认：

```js
await eda.sch_SourcePrimitiveWire.remove({ projectId, schematicName, pageName, primitiveId });
await sleep(1200);
if (await find(id)) throw new Error('OLD_WIRE_STILL_THERE');   // 删没删掉必须回读确认
```

**通用教训**：任何「先删后建」的脚本，删除步骤之后必须有 `find(id) === null` 的断言；
`ok:false` 只说明这次调用失败，不说明数据没动。

### P40 · `modify({net})` 是改名的最优路径；**含斜线的导线对它静默失败**

| 场景 | `modify(id,{net})` | 说明 |
|---|---|---|
| 几何全正交 | ✅ 生效，**段数与坐标逐段不变** | 首选，比 `remove+add` 少一次膨胀段数的机会 |
| 几何含斜线段 | ❌ **静默失败**：返回异步对象（`{async:true,...net:'XOUT'}`），落盘后 `getState_Net()` 仍为空 | 必须走 `remove + add` 重建直角路径 |
| 零长导线（两端点重合） | ❌ 静默失败，网表退回 `$1N<id>` | 只能 `addNetLabel`（P41） |
| 端点无真引脚的孤立折线 | ❌ 静默失败 | 该线通常是电源符号定网的线，`net` 本应留空 |

**判据**：`modify` 的返回值不可信 —— 一律 `sleep(2000)` + `waitForAllDocsConsistent()` 后回读 `getState_Net()`。
批量改时逐根回读，**部分成功是最常见的结果**（本轮 5 根里 3 根成功、2 根静默失败）。

### P41 · 零长导线（两个引脚坐标重合）只能用 `addNetLabel` 命名

板上 `R3.2` 与 `LED1.2` 同在 `(890,585)`，靠一条**零长导线**连通（`line` 首尾同点）。
这条线在网表里正常产生 `$1N2828 = [LED1.2, R3.2]`，但 `net` 死活写不进去。

```js
await eda.sch_SourcePrimitiveAttribute.addNetLabel({ projectId, schematicName, pageName, net:'LED_A', x:890, y:585 });
// → {ok:true, value:{primitiveId:'58051299...', net:'LED_A'}}
```

判据：网表里 `$1N2828` **消失**、出现 `LED_A = [LED1.2, R3.2]`，网络数/连接数不变。
**注意**：`netLabel` 按坐标贴线，锚点必须落在导线上 —— 零长线的唯一落点就是那个重合点，
所以文字必然从该点向右铺开，容易压住器件（本轮 `LED_A` 被 LED 三角压住，见 O-12）。

### P42 · `add` 写网络名的位置取**首段中点**，中点不在 10 栅格 → DRC 报 `NETOBJECTONGRID`

新建导线时 `net` 写在「首段中点」（竖直段则旋转 90°）。这个点不在 10 mil 栅格上时，
DRC 多出一条 `warn: NETOBJECTONGRID`。

实测：`[[805,360,889,360],...]` 首段中点 x=(805+889)/2=**847** → 2 warn；
改成 `[[805,360,895,360],...]`（中点 850，且 `895,375→889,375` 收尾落在 X1.1）→ 回到 1 warn。

**方案**：重建前先算首段中点，把首段终点取成「使中点落 10 倍数」的坐标；
路径末端再用一小段正交线收回到真实引脚坐标（引脚坐标本身常不在栅格，如 889）。

**判据**：DRC 必须回到基线条数，且 `byType` 也要一致（`1 warn` 是 CHECKFLOATPIN，不是这条）。

### P43 · `setNoConnect` 的 `pinId` 必须带器件前缀；NC 是**声明**不是**连接** ★语义坑

```js
// DRC 的 CHECKFLOATPIN.primitives 给的是 "e393-e3"
await eda.sch_SourcePin.setNoConnect({
  projectId, schematicName, pageName,
  primitiveId: 'e393',        // 前半：器件图元 id
  pinId: 'e393-e3',           // 整串：两者须同时传且一致
  noConnect: true,
});
```

| 误解 | 事实 |
|---|---|
| "打 NC 等于把脚接好" | NC 只是**声明该脚不用**。给已接网络的脚打 NC 不会断线，只会让图纸出现「有网络又叉了 NC」的矛盾 |
| "打 NC 会改网表" | 不会。本轮 10 个脚打完 `netMap` 逐键 **0 差异**、网络 20/连接 86 不变 —— 所以**不能**用 netMap 当 NC 的验收依据 |
| "DRC 归零就说明电气正确了" | 只说明「每个悬空脚都被明确表态」了。屏蔽壳接地 vs 悬空是电气决策，NC 只是把它记下来 |

**验收依据只能是 DRC 条目 + 回读 `getState_NoConnected`**：
本轮 `CHECKFLOATPIN` 1 条（10 脚）→ `drc.total = 0`。

**副作用**：NC 会让同连接器内出现不一致（USB2 的 7 脚接 GND、5/6/8 标 NC）。
这类矛盾 DRC 不报，只能靠人判 —— 打 NC 前先看该连接器其它脚是否已接网络。

### P45 · 文字占位：CLI **没有字符包围盒**，只有「锚点 + 字号 + 对齐」→ 判重叠只能像素法 ★判据

网络标签 / 属性文字能拿到的全部量（`sch_PrimitiveAttribute.getAll()` 的对象 + `getState_*`）：

| 量 | 有 | 说明 |
|---|---|---|
| 锚点 `x` / `y` | ✅ | 标签锚点，不是文字左上角 |
| `getState_FontSize()` | ✅ | 多数网络标签返回 `null` = 继承默认（实测视觉上等于 10 号） |
| `getState_AlignMode()` | ✅ | 1 左上 / 2 左中 / 3 左下 / 4 中上 / 5 中心 / 6 中下 / 7 右上 / 8 右中 / 9 右下；**`null` ≡ 3**（实测，见 P46） |
| `getState_Rotation()` | ✅ | 0 / 90 |
| 文字内容 | ✅ | `value` |
| 字体度量 / 字符宽 / 文字包围盒 | ❌ | `doc api --search "BoundingBox"` = 0 条；`SYS_FontManager` 只有增删字体，**没有 measureText** |

→ 所以「文字实际压没压住图形」在数据层**算不出精确值**，只能：

1. `sch_Document.renderRegion` 出 PNG（P23）
2. 按固定配色分离图层（深色主题实测，容差 ±8）：

```
(0,0,255) 网络标签文字  (0,0,128) 文字暗态
(160,0,0) 器件符号线框  (136,0,0)/(135,0,0) 引脚名 / 引脚号
(0,136,0) 导线         (0,255,0) LED 等图形填充
(153,153,153) 引脚端点灰点
```

3. `text` 掩码膨胀 ±2px 后与 `sym`/`wire`/`fill` 求交，判据：

| 接触像素 | 判定 | 含义 |
|---|---|---|
| 0 | `CLEAR` | 干净 |
| 只有 `pin`（灰点） | `EDGE` | 标签压在自己引脚的端点上，正常 |
| ≥ max(6, 文字像素×0.5%) 的 `sym`/`wire`/`fill` | `OVERLAP` | 真压 |

脚本：`design/analyze-overlap.py`（纯 stdlib 解 PNG，不装 PIL）。
实测三态可分：LED_A 原态 `wire 112px` / XIN 原态 `wire 332 + sym 288` / U1 左侧那列（用户认为整齐）`只有 pin 57`。

**局限**：整图混算无法自动归属到「哪一个标签」→ 需要按标签逐窗渲染（`region = 锚点 ± 40`）。

**定性规律：水平走线的纵向净空（2026-12-17 实测补充）**

| 量 | 实测值 |
|---|---|
| USB2 pin2 / pin3 的 y | `270` / `260` → 差 **10 图纸单位 = 100 mil = 2.54 mm**（全页有 x 重叠的水平段最小间距也是 10，没有更密的） |
| 默认字号 2.032 mm（80 mil） | 墨迹高 **117 px / 174 px = 67%** 间距（≈6.7 单位 ≈1.71 mm；**墨迹高 ≈ 0.84 × 名义字号**） |
| 字号 2.9 mm | 墨迹 ≈ 174 px，**刚好占满 10 单位间距**，顶到相邻走线 |
| 安全阈值（按线性缩放） | 留 ≥20% 净空：字号 ≤ **2.4 mm**；留 ≥10%：≤ 2.7 mm |

→ 默认 2.032 mm 单行标签对 10 单位等距水平走线有约 1/3（≈0.83 mm）纵向余量，**不必担心压到上下水平线**；
调到 2.9 mm 即零余量。此规律**不覆盖横向宽度**——文字压竖线/符号仍需像素法或按字数估宽。

**竖直走线的锚点选择**：9 个值表示「锚点落在文字框的哪个点」（1 左上 / 2 左中 / 3 左下 / 4 中上 / 5 中心 / 6 中下 / 7 右上 / 8 右中 / 9 右下）。
水平文字（`rotation=0`）贴竖线时避开 **2/4/6/8**：4/6 让竖线从字中间穿过，2/8 让竖线贴框边且文字上下各占一半（5 中心更不能用）；
用四角 **1/3/7/9** 让整个文字框落在竖线一侧的象限。`rotation=90` 时文字框自身旋转，此规则不直接适用，需按旋转后的框判。

### P46 · 网络标签的归属靠 `parentPrimitiveId`，**不靠坐标吸附** ★反直觉

以为「标签必须吸附在导线上，挪开就丢网络」——**错**。实测 `sch_SourcePrimitiveAttribute.updateNetLabel({primitiveId,x,y})`：

| 操作 | 结果 |
|---|---|
| 沿线移动（815,350 → 825,350） | 生效，`netDiff = 0`，`parent` 仍是 `e927` |
| **脱线移动**（825,350 → 825,355，y 偏 5 不在任何导线段上） | 生效，`netDiff = **0**`，`parent` 仍是 `e927`，网络 20 / 连接 86 不变 |

结论：**坐标只是文字画在哪，归属由 `parentPrimitiveId` 维持**。所以方向「只挪标签」在电气上是零风险的；
代价仅是视觉上文字离开导线（渲染无「断开」提示，肉眼像飘着）。

`updateNetLabel` 的字段只有 `net` / `x` / `y` / `rotation` —— **没有 alignMode**。
改文字展开方向必须走前端画布类：`getAll()` 找到对象 → `setState_AlignMode(n)` → `await done()`（脚本 `scripts/fix/set-label-align.js`）。

**`align` 实测语义（锚点 = 文字框的哪个角）**：

| 值 | 文字相对锚点（页面坐标 y 向上） | 图上观感 |
|---|---|---|
| `null` ≡ 3 | 右上 | 文字在锚点上方偏右（本项目绝大多数标签） |
| 7 (RIGHT_TOP) | 左下 | 文字在锚点下方偏左 |
| 1 (LEFT_TOP) | 右下 | 文字在锚点下方偏右 |

推法：`null` 的 XOUT `(815,360)` 文字实落在 `x 813–833, y 362–368`（右上）；7 的 XIN 原态落在 `x 798–808, y 361–372`（左下）。
所以「XIN 的原点属性和别人不一样」= `align 7` vs 别人的 `null(3)`，改 `align 3` 即可同款。

### P47 · `update(component)` 只搬器件，**导线一根都不跟随** ★方向 2 的真实代价

`sch_SourcePrimitiveComponent.update({primitiveId,x,y})` 实测（R3，dx = −5）：

```
引脚：R3.1 (825,585)→(820,585)，R3.2 (865,585)→(860,585)   ← 跟随 ✅
导线：e2828 [890,585→865,585] 不变，e2865 [825,585→825,585] 不变   ← 不跟随 ❌
网表：R3.1 掉出 +5V、R3.2 掉出 LED_A，连接 86 → 84
```

所以「移动元件保持连接」必须**同时重建相关导线端点**（`remove + add` 或 `modify` 改 line），
成本随触及的线数线性上升；而 GUI 里框选拖动是整块搬，CLI 没这条路。

移回原位即刻恢复（86），说明是可逆的 —— 但仍属两次写操作，**不能当「试一下」玩**。

**方向优先级（本项目场景）**：① 只挪标签（零网表风险） → ② 改 `alignMode`（零网表风险，且能解决「文字压符号」这类锚点无处可去的场景） → ③ 重画导线（要 netMap 逐键验收） → ④ 移动器件（要同搬导线，风险最高）。

### P44 · `line` 里的 DIAGONAL 段在画布上**不画**；交叉数 ≠ 视觉隐患 ★两套真相

`e1302`（`VCC+5V`）实测 `line` 是 **7 段**，其中 2 段是 45° 斜线：

```
[100,615]-[145,615] ORTHO      横：从 B9 引出
[145,615]-[100,665] DIAGONAL   ← 斜穿 B8/B7/B6/B5 四组水平信号线
[100,665]-[100,615] ORTHO      竖回原处
[100,615]-[145,665] DIAGONAL   ← 反向再斜穿一次（构成 X）
[145,665]-[100,665] ORTHO
[100,665]-[100,615] ORTHO      又竖回去
[100,615]-[80,615]  ORTHO      再往左引出
```

两端其实是 **USB1.B9 与 USB1.B4 两个 VBUS 脚**（同一网络，最短路径只需 1 段竖线 50 长）。

| 层 | 看到什么 |
|---|---|
| `getAll().line` / `region-dump` 的 `segKinds` | 7 段，`DIAGONAL` × 2，`badSegs` 明确指出 idx 1/3 |
| `wire-audit.js` 的 `crossing` | 按 `line` 判交 → 报 8 处（DP/DM 各 2、CC1/CC2 各 1、两条之间 1） |
| **`renderRegion` 出图** | **只有正交方框，两条斜线看不见** ← 画布按正交规范化，不接受斜段 |

**结论**：本项目「8 处异网络交叉」是**数据层幽灵段**，图纸上没有 45° 交叉线，也就没有「看着像接了线」的视觉误导。
判几何一律用 `line`；判「图上长什么样」只能靠 `renderRegion`，两者不一致时**以 line 为准记事实、以渲染为准判观感**。

**不要反过来推**：看到画布是方框就以为 `line` 只有 4 段直角 —— 那会漏掉 `WIRE_GEOMETRY_INVALID` 的成因（P41 的 `e998` 同理）。

### P34 · 工程归集：`getAllProjectsUuid` 必须位置传参；移动成功后 `folderUuid` **不回填**

**坑 1：传对象 = 静默返回空数组。**

| 调用形式 | 返回 |
|---|---|
| `getAllProjectsUuid()` | `[]`（0 条） |
| `getAllProjectsUuid({ teamUuid })` | **`[]`（0 条，不报错）** ← 极易误判成"没有工程" |
| `getAllProjectsUuid(teamUuid)` | **29 条** ✓ |
| `getAllProjectsUuid(teamUuid, folderUuid)` | 该文件夹下的工程 ✓ |

签名写的是 `params: [{name:'teamUuid'}]`，但实际吃**位置参数**。同族方法 `getProjectInfo(uuid)`、
`getFolderInfo(teamUuid, folderUuid)`、`moveProjectToFolder(pu, fu)`、`createFolder(name, teamUuid, ...)` 都是位置参数。`[实测]`

**坑 2：`moveProjectToFolder` 返回 `true`，但 `getProjectInfo(pu).folderUuid` 永远 `null`。**

实测：移动后立即回读 + 连续 5 轮（间隔 2.5s，共 10s）都是 `folder: null, inTarget: false`，
而同一时刻 `getAllProjectsUuid(teamUuid, folderUuid)` **返回这 2 个工程**。

→ 判据只能是**按文件夹反查成员**：
```
getAllProjectsUuid(teamUuid, folderUuid) 含目标工程 == 移动成功
```
`getProjectInfo.folderUuid` 是**不填字段**，不能作判据（写后回读陷阱的又一例，同 §4 硬约束 8）。

**坑 3：用 `teamUuid` 冒充 `folderUuid` 查「根目录」会回落成查全团队。**

`getAllProjectsUuid(teamUuid, teamUuid)` → 29 条全量（含已移入文件夹的），因为 `folderUuid` 无效时
内核回落到按 `teamUuid` 查整团队（官方 remarks 已注明，实测吻合）。**无法用接口查"根目录下有哪些"**，
根目录是否干净只能靠 GUI 目视。

---

## 5. 可用组合范式

### A. 只读审计（安全，建议所有分析从这起步）
```
session list → openProject(副本) → openDocument(目标文档) → waitForDocumentReady
  → getNetlist / pcb_Net.getNetlist → 解析
  → sch_Drc.check(true,false,true) → 按 type 过滤
  → sch_Document.renderRegion → 落盘 PNG → 人/模型复核   ← 不要用 getCurrentRenderedAreaImage（P23）
```

### B. 工程复制（ONLINE 模式唯一可行路径）
```
getProjectFileByProjectUuid(uuid, name) → File
  → FileReader → base64 → 本地解码写 .epro2
  → importProjectByProjectFile(File, 'EasyEDA Pro', undefined,
      {operation:'New Project', newProjectOwnerTeamUuid, newProjectName, newProjectFriendlyName})
```
`.epro2` **不能**用 `open --path` 打开（只接受 `.eprj/.eprj2/.eprj3/.elib`），必须走导入。`[实测]`

### C. 修改后闭环校验（待实测）
```
openDocument → Source.add/update (写)
  → waitForPersistReady (磁盘)
  → waitForAllDocsConsistent (画布)
  → getNetlist 回读比对 (确认改到)
  → DRC (确认没引入新问题)
  → 截图 (确认画面)
```

### D. 并行分工（已验证）
每个文档一个 headless 会话 + 一个 agent，互不干扰。本次原理图 3m41s / PCB 5m52s 并行完成。

### E. 网络标签/符号改动后的立即验证（基线三元组法）

> 需求来源：改完器件上的网络标签后，必须确认「标签所在的逻辑位置」没被顺带改掉、「挂在该网络上的元件」没变。
> 判据不能是「看起来还在那儿」，必须是**三份快照逐项 diff**。

**第一步 · 改动前取基线（必须在同一会话内，否则踩 P1）**
```js
// ① 标签/符号快照
const attrs = await eda.sch_PrimitiveAttribute.getAll();
const labels = attrs.filter(a => a.getState_Key() === 'Global Net Name')
  .map(a => ({ id: a.getState_PrimitiveId(), net: a.getState_Value(),
               x: a.getState_X(), y: a.getState_Y(),
               parent: a.getState_ParentPrimitiveId() }));

// ② 电气真相快照：net → [位号.引脚]
const nl = JSON.parse(await eda.sch_Netlist.getNetlist());
const netMap = {};
for (const k of Object.keys(nl.components || {})) {
  const p = nl.components[k].props || {}, des = p['Designator'] || '?';
  for (const [pin, i] of Object.entries(nl.components[k].pinInfoMap || {})) {
    const n = i.net; if (n) (netMap[n] = netMap[n] || []).push(des + '.' + (i.number || pin));
  }
}
for (const n of Object.keys(netMap)) netMap[n].sort();

// ③ DRC 快照
const drc = await eda.sch_Drc.check(true, false, true);
```

**第二步 · 改动 → 等待两条流水线**
```js
await eda.sch_SourceDocument.waitForPersistReady();   // 磁盘
await eda.sch_Document.waitForAllDocsConsistent();     // 画布
```

**第三步 · 复测三项并 diff**

| 比对项 | 通过标准 | 不通过意味着 |
|---|---|---|
| 标签集合 | `id` 集合**完全不变**；只有目标项的 `net/x/y` 变化 | id 变了 = 标签被**删除重建**（父级关系已断） |
| **`netMap`** | **必须逐键完全一致**（key 集合 + 每个 key 的引脚数组） | 有差异 = **连接被意外改动**，立刻回滚。这是唯一硬证据 |
| DRC | 条目数不增，规则名不新增 | 新增项 = 引入了新问题 |

**第四步 · 几何复核（只影响可读性，不影响电气）**
```js
const wires = await eda.sch_PrimitiveWire.getAll();
// 对每个标签锚点算到所有导线的最近距离；要求 minDist === 0
```
`minDist > 0` 说明标签悬空摆放。对 **netFlag（电源/地）不影响连接**（见 §3.10 与 P10），对 **netLabel 可能导致网络名丢失**（`[文档]` 未实测）。

**判据速记：**
- 问「连接的元件变没变」→ 只看 `netMap`，不看坐标
- 问「标签还在不在原位」→ 看 `id` 集合 + `net` 值
- 问「摆得对不对」→ 看几何距离，只用于出图质量

### F. 安全移动导线（绕开障碍且不断线）`[实测]`

**适用**：原理图里某段导线挡住别的导线/标签，要改路径绕行，但两端连接点不能动。

```
① 建基线
   sch_PrimitiveWire.getAll() → 拆段 → 重合/交叉/T接 清单
   netMap = 网表 pinInfoMap 聚合
   drc   = sch_Drc.check(true,false,true)

② 记录目标导线的 原 line + 原 net（两个都要）

③ 造新路径：保留两个端点，只改中间
   直线 [x1,y1,x2,y2]
   → L 形 [[x1,y1, x1,y2], [x1,y2, x2,y2]]
   → Z 形 [[x1,y1, x1,ym], [x1,ym, x2,ym], [x2,ym, x2,y2]]

④ 写入（net 必须一起传，见 P15）
   sch_PrimitiveWire.modify(id, { line: 新路径, net: 原net })

⑤ 等两条流水线
   sch_SourceDocument.waitForPersistReady()  → 磁盘
   sch_Document.waitForAllDocsConsistent()    → 画布

⑥ 回读校验
   getState_Line()  → 方向可能反转（P17），按端点集合比
   getState_Net()   → 必须等于原 net
   netMap 逐键 diff → 目标网络的引脚集合必须不变 ← 硬证据

⑦ 重跑几何检测 → 不新增重合；重跑 DRC → 条目数不增
```

**失败处置**
| 现象 | 原因 | 处置 |
|---|---|---|
| `net` 变 `""`、引脚掉进 `$1N<导线id>` | 漏传 `net`（P15） | 补 `net` 重试 |
| `netMap` 有差异 | 端点被移动、脱离了引脚 | 用原 line + 原 net 整体回滚 |
| 回读 line 方向相反 | P17 规范化 | 正常，比端点集合即可 |
| DRC 新增 floatpin | 端点悬空 | 回滚 |

---

### G. 改动后验收闭环（用户改过 / 自己改过，都走这条）`[实测]`
```
① 基线   invoke --code-file scripts/audit/wire-audit.js > audit-base.json
② 改动   任何写操作，逐条记 log
③ 复验   同一脚本再跑一次 > audit-after.json
④ 判据   网络数 / 引脚连接数 不减
         diffPairShort == 0
         每个 netMap 键的成员逐项可解释
         overlap / tJunction / endpoint / crossing 不增加
⑤ 修     不一致 → 范式 H
⑥ 再验   回到 ③
```
**只比网络数不够**：本轮 `20 → 18` 才是线索，器件数与几何检查全是"正常"。
**跳过 ④ 就说"改好了"是本轮最大的错误**——手工重建把短路修好了，却让 GND 少了 8 脚。

### H. 精确还原 / 整体回滚（两条路，按收敛程度选）`[实测]`
**路线一 · 逐根还原（可控，但要求几何来源完整）**
```
sch_SourcePrimitiveWire.remove({projectId, schematicName, pageName, primitiveId})
  → sleep 1.5s
  → sch_SourcePrimitiveWire.add({projectId, schematicName, pageName, line: 段数组, net})
  → sleep 1.5s → 重跑审计
```
`add` 必须带 `projectId / schematicName / pageName` 三个字段，缺一个报 `PARAM_REQUIRED`。
实测 `add` 写入的几何**精确**（`[955,330,940,330,940,330,805,330]` 原样落盘，不合并不补点）。

**路线二 · 整体回滚（100% 正确，首选）**
```
sys_FileManager.importProjectByProjectFile(
  File(备份 .epro2), 'EasyEDA Pro', undefined,
  { operation:'New Project', newProjectOwnerTeamUuid, newProjectName, newProjectFriendlyName }
)
→ 审计，六个基线数字应对齐
```
实测：`57 导线 / 173 段 / 20 网络 / 86 连接 / 8 交叉 / 0 短路`，与最初基线完全一致。

**选择原则**：改动点 ≤ 3 且几何来源可信 → 路线一；改动面大或几何来源不全 → **直接路线二**，不要在坏工程上反复修。

---

## 6. 失败模式速查

| 现象 | 先查 |
|---|---|
| `SESSION_NOT_FOUND` | 客户端是否重启过 → `session list` 重建 |
| 网表返回空串 | P1/P2：是否跨文档、是否别的窗口占着 |
| `docReady:false` 但 `projReady:"ready"` | P2 |
| `ok:true` 但 `value` 为空 | 被调函数自身返回空，不是 CLI 失败；查业务前置条件 |
| `Extra data: line N` | P7 输出解析：JSON 后有附加文本行 |
| 截图内容不对/被裁 | P5：先调视图再截 |
| DRC 返回布尔而非数组 | §3.5 参数顺序传错 |

### P48 · 重画导线会**换掉挂在它上面的标签 id**（EDA 自动重建）；新标签初位 = **首段中点** ★引用陷阱

**实测（`e1019` 由 5 段回折改为 2 段直角）**

```
删前  e1019   net=XIN  segs 5（2 条 DIAGONAL）
      e1027   XIN  (810, 372.5)  parent=e1019   align=7
删后  e1019        ——  已不存在
新线  901240b48fa4261f  net=XIN  segs 3（EDA 自插 1 段零长）
新标  65c7c770029ddc80  XIN  (817.5, 370)  parent=901240b48fa4261f  align=null(≡3)
```

**三条结论**

| 事实 | 后果 |
|---|---|
| 旧标签随旧线**一起删除**，EDA 给新线**自动重建**一个同名标签 | 任何按 id 引用的清单（脚本常量、文档示例、结论文档里的 id）**全部失效** |
| 标签初位 = **新线首段中点**（`(805,370)-(830,370)` → `817.5`） | 想让标签落在对齐列/整数/栅格，**先设计首段长度**再决定要不要挪 |
| 重建的标签 `align = null`（≡3 右上），旧线那个是 `7` | 「重画」顺带清掉了异常对齐 —— XIN 那列对齐问题就是这么消失的 |

**判据（重画后必做）**：重新读一次标签表，**不要拿旧 id 继续操作**（`updateNetLabel(旧id)` 会 NOT_FOUND 或改到别的对象）。
本次重画后 `netMap` 逐键 diff = **0**、DRC 仍 0、段总数 173 → **171**（回折变直），连接 86 不变。

**附：`NETOBJECTONGRID` 与「首段中点是否在 10 栅格」不是简单对应 —— 未定性**

| 观测 | 首段中点 | DRC |
|---|---|---|
| 新线 `(805,360)→(895,360)`（上一轮 XOUT） | x=850（栅格） | 0 |
| 中途版本 | **x=847** | **报 `NETOBJECTONGRID`** |
| 本轮 XIN `(805,370)→(830,370)` | **x=817.5**（非栅格） | **0** |

所以不能据此推「非栅格必报」。当前可用的做法只有：**重画后一律跑一次 DRC，报了再调首段长度**，
不要凭规则预判。规律的成因（可能与既有同名文本位置冲突有关）**未验证**，不写入方法集。
### P49 · 盲检：不依赖历史快照，靠**自洽判据**找问题 ★方法

**为什么要盲检**：快照 diff 只能回答「哪里变了」，回答不了「变坏了没有」；
而且基线自己可能就带问题（全页扫之前，没人知道 0_0 区一直在压）。
盲检 = 只读当前图纸，用「图纸自身应该成立的约束」找矛盾。

**两层判据**

| 层 | 判据 | 工具 |
|---|---|---|
| 语义 | B1 父级失效 / B2 标签脱线 / B3 异网标签过近 / B4 同列不齐 / B5 该命名未命名 | `scripts/audit/blind-check.py <snapshot.json>` |
| 像素 | 蓝 text 与红 sym、绿 wire、灰 pin 接触 | `scripts/audit/scan-overlap.sh` → `scan-overlap.py` |

**B4 必须按「连续组」分段**，否则同 x 列上两段无关分组会被混判（本轮实测：`x=815` 上
DM/DP(300/310) 与电源列(340..370) 被塞进同一桶 → 误报 `gaps=[10,30,10,10,10]`）。
分段规则：y 间隔 > 20 断开，段长 < 3 不判。

**像素层先当分诊，不当判决**：`scan-overlap.py` 按 `touchPixels` 排序，先看最高两块，
再逐块看图。**`pin` 接触（标签锚点贴灰色引脚端点）是正常的**——锚点就在引脚上，
文字自然贴点；`sym` / `wire` 接触才是「字压到图形」的真问题。

**本轮盲检抓到的三类问题**（全部来自当前图纸自洽，没看历史）：
1. `XOUT` 标签 `rotation=90`（全页唯一被旋转的标签）→ 竖排压 `X1` 引脚 + 导线，`1_3` 块 327 px
2. 四个标签列散开：`VDD33(840,340)` / `VDD18(835,350)` / `XOUT(820,360)` / `XIN(830.02,372.64)`
   → 与「一列 y 一致、x 对齐」的规范冲突（B4）
3. `LED_A(890,585)` 压 `LED1` 三角（`align=1` 已对，锚点没回 `865`）→ `2_3` 块 124 px

**修复手段（全为标签操作，零电气风险）**：

```bash
# updateNetLabel 支持 rotation（ISCH_SourcePrimitiveAttributeUpdateNetLabelOptions 里有该字段）
... --code-file scripts/fix/move-netlabel.js \
  --args '{"id":"48483894ed51506d","x":815,"y":360,"rotation":0}'
... --code-file scripts/fix/move-netlabel.js --args '{"id":"e933","x":815,"y":340}'
... --code-file scripts/fix/move-netlabel.js --args '{"id":"e935","x":815,"y":350}'
... --code-file scripts/fix/move-netlabel.js --args '{"id":"65c7c770029ddc80","x":815,"y":370}'
... --code-file scripts/fix/move-netlabel.js --args '{"id":"c7027e79f50d25bd","x":865,"y":585}'
```

`move-netlabel.js` 已补 `rotation` 透传 + 回读校验（`after.rotation === 目标`）。
5 次调用全部 `NET_UNCHANGED`、`netDiff=[]`；`diff-nets.py` 逐键 **0**；标签 id 集合不变；
57/171/20/86 + DRC 0 全部不变；重扫 `1_3`/`2_3` 块变 **CLEAR**。

**基线残留（已知、非本轮引入、可接受）**：5 个块的 `pin` 接触（标签贴引脚灰点）+
`0_0` 的 `sym` 166（USB2/USB4 的器件描述文字压 GND 符号、`+5V` 压符号，属器件属性，归 E20）。

### P50 · 局部电路「整体平移」：显式清单三件套；FunctionGroup API 不适用于任意集群 ★方法

**接口盘查（用户授权试验 E19）**

- `sch_SourceDocument.getFunctionGroups / transformFunctionGroup / removeFunctionGroup` 存在（v4.1.83+），
  但分组是**算法派生视图、不写回数据**，且没有「创建分组」接口；实测 U2 的组只有 `members:["e2654"]`，
  **不包含电源符号、导线、标签** → 不能拿来做「任选一块局部电路整体平移」。
- 可行路径：`scripts/fix/move-cluster.js` 接收显式清单 `{components:[...], wires:[...], dx, dy}`。

**三件套（按顺序）**

| 对象 | 接口 | 关键事实 |
|---|---|---|
| 器件（含电源符号） | `sch_SourcePrimitiveComponent.update({primitiveId, x, y})` | 引脚 **跟随**、器件自身属性（Designator/Global Net Name 等）**联动**（文档 + 回读验证） |
| 导线 | `remove({projectId,schematicName,pageName,primitiveId})` → 确认消失 → `add({line:平移后, net:原net})` | 必换 **新 id**；不能 `modify` 改几何 |
| 导线上的 Name 标签 | 新线自动重建（或 fallback `addNetLabel`）→ `updateNetLabel({primitiveId,x,y,rotation})` | 锚点/旋转需显式还原；**valueVisible 会变 true** → 必须用前端 `sch_PrimitiveAttribute.modify(newId,{valueVisible:旧值})` 复原（source 接口无该字段） |

**实测（U2 局部组，2026-12-17）**：组件 `e2654(U2)`+`e2719(VCC+5V)`+`e2733(+5V)`，导线 `e2730`/`e2744`，
`dx=+400`：bbox 820~920 → 1220~1320（整组在图页右框外，A4 宽 1170），器件/引脚/导线/标签相对位置逐项保持；
`netMap` 逐键 0、连接 86 不变；新增 **5 条 `OBJECTOUTSIDESHEET` warn**（U2 + 2 符号 + 2 导线，页外必然）。
**验收口径**：b) `oldBbox+位移==afterBbox`；c) 逐对象坐标差 = (dx,dy)；d) 标签可见性/旋转/对齐一致；e) `netMap` diff=[]（DRC 页外警告需排除）。

---

### P51 · 局部电路「互换」实测：零长导线不可搬运 + 参考锚点 + 半途失败教训 ★避坑 ★方法

**互换验证（LED_A 簇 ↔ U2 簇，2026-12-17，L-036）**

| 簇 | 成员 | 旧位置（bbox） | 新位置（bbox） | 位移 |
|---|---|---|---|---|
| U2 | `U2 e2654` + `VCC+5V e2719` + `+5V e2733` + 导线 `1bf57a…`/`bddae8…`（隐藏标签 2 个） | 1220~1320, y635 | 825~925, y585 | (-395, -50) |
| LED_A | `R3 e2758` + `LED1 e2805` + `+5V e2854` + `GND e2879` + 导线 `e2828`/`e2865`/`e2890` + `LED_A` 标签 | 825~930, y585 | 1220~1325, y635 | (+395, +50) |

- 结果：`netMap` 与互换前**逐键相同**（20 网 / 86 连接）；导线 57 / 段 177 不变；DRC 仅 7 条 `OBJECTOUTSIDESHEET`（LED 簇落在图页右框外——U2 原位置本就在框外，互换必然），无 fatal/warn 其它项。
- **LED_A 标签**：导线 `add` 后自动重建的标签初位在首段中点 `(1272.5,635)`、`rot=null/align=null`，必须 `updateNetLabel(x=1260,y=635,rotation=0)` + 前端 `modify({alignMode:1})` 才回到「旧锚点+位移」；脚本若半途失败，标签修复这步不会跑到。

**零长导线是平移的硬限制（实测）**

- `e2865`(825,585 接 R3.1/+5V符号)、`e2890`(930,585 接 LED1.1/GND符号) 是一根 `LINE start=end` 的零长 WIRE。
- `Wire.add({line:[[1220,635],[1220,635]]})` → `WIRE_GEOMETRY_INVALID：导线长度为 0`；改成 0.1 也按栅格判 0；
  前端 `sch_PrimitiveWire.modify` 改零长线坐标 → 返回对象看着成功，**数据层不落库**（回读仍旧坐标）；
  `sch_PrimitiveWire.create` 零长 → `create failed!`。`delete` 后无法原样重建。
- 删除后两脚只是几何重合：网表**不连通**（R3.1 掉出 +5V、LED1.1 掉出 GND）且 DRC 出 `OVERLAPPIN` fatal；
  用 5 单位 stub（`[[x,y],[x,y+5]]`，net 空）替代后网表恢复 86 连接、fatal 消失，仅多 2 条页外 warn。
- 因此：**移动含零长线的簇前必须预检**；`move-cluster.js` 已加 preflight，发现零长线直接 `ZERO_LENGTH_WIRE` 返回、不做任何写操作。
  不要先搬器件再处理零长线——本轮先动 LED 簇在 `e2865` add 失败，留下了「器件已搬、一根线被删、标签未归位」的半移状态，靠手工补 stub + 修标签才收尾。

**参考坐标：当前脚本原先没有；建议加（已加可选 anchor/target）**

- 原实现只吃 `dx,dy` 纯平移向量：每个对象坐标各自 +dx,+dy；**不存簇原点/锚点、不吸附栅格、不判目标位置是否重叠/出页**。平移本身是向量运算，不需要参考系也能算对；但「互换/落位/复核」时全部要人手从 bbox 反推 dx/dy（本轮就是我手算 395/50）。
- 已加可选 `anchor` + `target`（未传时仍走原 dx/dy）：`anchor` 可 `bbox-min` / `bbox-center` / 组件 id（取其 x,y）/ `{x,y}`，位移 = target − anchor；返回 `anchorInfo`（anchorPoint/target/dx/dy/bbox），`dryRun` 可先算位移。建议以后落位/互换用锚点表达，并保持锚点在 5 单位网格上（如 1220/635 这类坐标）。
- 仍需注意：脚本不自动判定目标是否与其它簇重叠或出页；互换需分步错位（先移 A 到临时位或先清空目标区），否则两簇叠在同一坐标会触发 `OVERLAPPIN`/网表错乱（本轮顺序：U2 移出目标 → LED 再进；实际是 LED 先移撞了 U2 才发现）。
- 零长 stub 的方位目前是 `+y` 5 单位手写；若要产品化应作为策略参数（或改 GUI 整体拖动绕开零长 API 限制）。

---

### P52 · 零长线善后：别用空 net stub；电源符号外移 10 + 显式 net 导线 + 隐藏自动 Name；`removeNetLabel` 后必须 `save()` ★避坑

**问题现象（L-037）**：互换后 LED_A 簇的 `+5V`/`GND` 连接点看起来「多出一根多余走线」，竖排网名标签冒出来；XIN 双标签（`e1027`）在清理后又复活。

**原因与正确做法**

| 现象 | 原因 | 做法 |
|---|---|---|
| 5 单位 stub 像多余走线 / 灰色小圆点 | 上一轮删零长线后用 `net:''` 的 5 单位 stub 补连接：一端在重合的符号脚+器件脚、另一端悬空 → 悬空端画成灰点，且被 DRC 当 `$1N…` 自动网（`OBJECTOUTSIDESHEET`） | 不要用空 net stub。把电源符号外移 10 单位（`+5V` y+10、`GND` y-10）让符号脚与器件脚分开，再 `sch_SourcePrimitiveWire.add({line:[[符号脚],[器件脚]], net:'+5V'|'GND'})`；两端都落在引脚上，无悬空端 |
| 新加导线后出现竖排 `+5V`/`GND` 网名 | 带 `net` 的 `Wire.add` 会自动生成 `key=Name` 且 `valueVisible=true`、`rot=90` 的标签 | 用前端 `sch_PrimitiveAttribute.modify(labelId,{valueVisible:false})` 隐藏（与既有电源导线一致），回读 `vis:false` |
| XIN 双标签删了又回来 | `removeNetLabel` 返回 `ok:true`、当次 DRC 也降了，但未调用 `sch_Document.save()`；后续源同步/重载把 `e1027` 复活 | 删除/清理后显式 `await eda.sch_Document.save()`（返回 true），再重新读取确认；本轮 save 后 `after-led-cleanup.json` 只剩 1 个 XIN 标签 |

**最终状态**：`design/snapshots/after-led-cleanup.json`：57 导线 / 177 段 / 20 网 / 86 连接；`netMap` 与 `after-swap` 逐键相同；DRC 7 条全为 `OBJECTOUTSIDESHEET`（LED 簇在页外，R3/LED1/+5V/GND/LED_A/+5V 导线/GND 导线），无 `ONENETNAME`、无 fatal。证据：`design/led-cleanup-result.json`，截图 `design/shots/led-before-cleanup.png` → `led-cluster-clean.png`、`xin-before-cleanup.png` → `xin-clean.png`。

**参考坐标（`move-cluster.js` 正式支持）**：`anchor` + `target` 必须同时给（只给一个报 `ANCHOR_TARGET_BOTH_REQUIRED`）；`anchor` 支持 `bbox-min`/`bbox-center`/组件 id/`{x,y}`/`[x,y]`，`target` 支持 `{x,y}`/`[x,y]`；返回 `anchorInfo.relative`（各对象相对 anchor 的坐标，便于换位/复位核对）与 `anchorCheck`（`hitTarget`/`relPreserved`）；脚本收尾自动 `sch_Document.save()`。

---

### P53 · 布局规范：任意两元件引脚端点、任意两网络标签不得坐标重合（Δx=0 ∧ Δy=0） ★布局硬约束

**规范条文**

- 任意两个**元件引脚端点**之间：不得 `Δx=0 且 Δy=0`（坐标重合）；仅共行或共列（仅一个轴为 0）允许，例如同一排引脚同 y、同一列标签同 x、水平导线两端同 y。
- 任意两个**网络标签**（`key=Name` / `Global Net Name`）之间：同样不得坐标重合。
- 判据：对所有引脚端点两两、所有标签两两计算 `(dx,dy)`，`|dx|<=0.01 && |dy|<=0.01` 即违规（栅格 10 单位下等价于 `dx+dy=0`）。正例：LED 清理后 R3.1 `(825,585)` 与 `+5V` 符号脚 `(825,595)`：`dx=0, dy=10` 合法；LED_A 标签 `(865,585)` 与导线同 y，合法。
- 适用范围：SCH 坐标（图纸单位）；布局/移动/重建前预检，不是事后补救。

**为什么禁止**

| 重合对象 | 直接后果 | 实测出处 |
|---|---|---|
| 两引脚端点重合 | 两脚间只能用**零长导线**相连；`Wire.add` 判 `WIRE_GEOMETRY_INVALID: 导线长度为 0`（0.1 单位也按栅格判 0），`modify` 不落库、`create` 失败；删后两脚只是几何重合 → 网表断连 + DRC `OVERLAPPIN` fatal；整体平移时脚本必须 preflight `ZERO_LENGTH_WIRE` 拒跑 | L-036 / P51 |
| 引脚与电源符号脚重合 | 同上（LED 簇 `+5V`/`GND` 就是符号脚压在 R3.1/LED1.1 上）；事后只能靠「符号外移 10 + 显式 net 导线 + 隐藏自动 Name」补救，且容易残留空 stub、灰点、竖排网名 | L-037 / P52 |
| 两网络标签坐标重合 | 两个文字框叠在同一锚点：渲染叠字、`ONENETNAME`/重复标签难察觉；删除时可能只删掉一个，另一个在源同步/重载后复活（XIN `e1027` 与 `5f815a5f…`） | L-036 / L-037 |

**执行口径**

1. 布局阶段把器件引脚、符号脚、标签全部落在 10 单位栅格上，**一个坐标点只放一个对象**。
2. 发现引脚/符号脚重合 → 改布局（挪器件或用 `move-cluster.js` 的 `anchor`+`target` 整体落位让引脚分开），再补**两端都落引脚、长度 ≥10 的正规导线**；禁止用零长线、空 net stub 或重合标签绕过。
3. 发现两标签重合 → 删多余标签后必须 `sch_Document.save()` 固化，再回读确认只剩 1 个（P52）。
4. 码放/移动后的回归里同时看：DRC `OVERLAPPIN`/`ONENETNAME` 为 0、`netMap` 逐键不变、以及所有引脚对/标签对的坐标重合计数 = 0。

---

### P54 · Source 写操作后必须显式 `sch_Document.save()`；持久化看磁盘源数据，不看内存回读 ★持久化 ★避坑

**事件（2026-12-17，L-038）**：在 UNO R3 工程做 E14 核查时，会话里读到 30 器件 + 9 文本，但 `sch_PrimitiveWire.getAll()` = **0**、网表 pin 全部 `net=""`、DRC 5 条 `CHECKFLOATPIN`；用 `sys_FileManager.getDocumentSource('eb8c…')` 回读磁盘源数据（322330 字符）只有 `ATTR 918 / COMPONENT 31 / TEXT 9`，**没有任何 WIRE 对象**。历史验收 `design/uno-verify2.json` 是 137 导线 / 38 网络 / 137 连接 / DRC 0。

**根因**：`scripts/build/uno-r3-build-b.js`（`sch_SourcePrimitiveWire.add` ×137）与 `uno-r3-build-c.js`（NC + 验收）**从未调用 `sch_Document.save()`**；写入只在内存/当次会话生效，重启/重载后导线全失（器件与文本仍在磁盘）。此前所有单次验收只回读了内存对象，未验磁盘源数据，所以没发现。

**修复与验证（可复现）**

1. 重跑 `scripts/build/uno-r3-build-b.js` → `ok:137, fail:[], wireCount:137`；
2. 跑 `scripts/fix/save-doc.js` → `saveRet:true`；
3. 重跑 `scripts/build/uno-r3-build-c.js` → `ncDone:13, netCount:38, expectNetCount:38, diffs:[], drc:{n:0}, wireCount:137`；
4. 再跑 `save-doc.js` → `saveRet:true, wireCount:137`；
5. **磁盘回执**：`getDocumentSource('eb8c348139fa9967')` → `len 414408, types: {DOCHEAD:1, CANVAS:1, ATTR:1055, COMPONENT:31, TEXT:9, WIRE:137, LINE:137}`；
6. 与历史 `design/uno-verify2.json` 比 `netMap`：38 键逐键 diff = **0**；快照 `design/snapshots/uno-after-e14.json`：137 导线 / 38 网络 / 137 连接 / DRC 0。

**规范**

- 任何 Source 写操作（`Wire.add/remove`、`removeNetLabel`、`setNoConnect`、`Component.update` 等）之后、宣称完成之前，必须 `await eda.sch_Document.save()`（已封装 `scripts/fix/save-doc.js`）。`move-cluster.js` / 清理脚本已自带 save；**从零构建脚本（build-b/c）没带，需要单独补这一步**。
- **持久化判据是磁盘源数据**：`sys_FileManager.getDocumentSource(docUuid)` 里应有对应对象（导线看 `"type":"WIRE"` / `"LINE"` 数量）；内存 `getAll()`/DRC/网表全对 ≠ 已落盘。
- 标签过滤注意：器件自身也有 `key=Name` 的属性（值为 `={Value}` 或器件名，`parentPrimitiveId` 为器件 id，x/y 可能为 0 占位），**网络标签**应判为 `key==='Global Net Name'`（挂符号）或 `key==='Name'` 且 `parentPrimitiveId` 在导线 id 集合内（本轮实测 UNO 共 137 个网络标签，另有 27 个器件 Name 属性会干扰计数）。


> **云端工程例外（P57，2026-12-17）**：以上「`save()` 即固化」只对本地/离线工程成立；`ONLINE` 模式下 `sch_SourcePrimitiveWire.add/remove` 与 `removeNetLabel` 即使 `save()` 成功也不落盘（换会话即还原），须用前端 `sch_PrimitiveWire.create/delete`、`sch_PrimitiveAttribute.modify`，并以新会话重读验收。

---

### P55 · 多任务/并发：同会话 `invoke` **真并行不排队**、无锁；能力按「会话 / invoke / 文档」三层分 ★并发

**实测（2026-12-17，L-039）**：同一会话 `bd13dde8-…`（用户开着的 UNO 原理图窗口，只读测试）同时发两个 `invoke`，各自 `const t0=Date.now(); await new Promise(r=>setTimeout(r,3000)); return {t0,t1:Date.now()}`：

| 调用 | t0 | t1 | durationMs |
|---|---|---|---|
| A（`--args {"tag":"A"}`） | 1797445891047 | 1797445894813 | 3771 |
| B（`--args {"tag":"B"}`） | 1797445891641 | 1797445894814 | 3177 |

- 两条 t0 只差 **0.59s**（= 第二个 CLI 进程的启动开销），t1 只差 **1ms** → **两者是真正并发执行的**；若串行排队，B 应晚 ~3s 才进入代码。
- `__CLI__.args` 按调用隔离（A 返回 A、B 返回 B，不串）——但两者跑在同一渲染进程的编辑上下文里，共享同一个 `eda` 对象。

**能力分层（什么能并行、什么不能）**

| 层 | 结论 | 依据 |
|---|---|---|
| 多会话（多窗口）并行 | ✅ 可并行，且已验证用于并行 agent 分工（原理图 3m41s / PCB 5m52s） | §D、P1 反推 |
| 同会话并发 `invoke` | ✅ 真并行、不排队、无锁 | 本实测 |
| 单次 `invoke` 内部 | ✅ JS 异步，可 `Promise.all` 并发调多个 API | `--code` 为 async 函数体 |
| 同一工程开两个窗口 | ❌ 后开窗口「工程 ready 骗人、文档 ready 超时、网表空串」 | P2 |
| 一个会话跨文档读 | ❌ 静默返回空串 → **一个文档一个会话** | P1 |
| 并发度上限 / 并发参数 | `invoke` 无 concurrency/queue 选项（`--search` 也无）；上限**未压测** | 未验证 |

**硬约束（由「不排队 + 共享上下文」推出，写操作尤要注意）**

- **并发只读安全；并发写可能交错**（同线 `remove/add`、同属性 `update` 等互不知情）→ 写操作必须由调用方自行串行化（同一调用内顺序 `await`，或外层自加锁）。此条为**推断**，未拿正式工程做并发写测试。
- **`--timeout` 不中断代码**：到期只放弃等待并丢弃晚到结果，后台可能仍在写数据（见 `invoke --help` 的 `executionState`）→ 不能把超时当「任务已取消 / 可安全重跑」；唯一硬中断是 `session abort`（杀窗口、丢未保存编辑）。
- **多会话编排要带重连**：客户端重启后 headless 会话全失效（P3）→ `session list` → 不存在则 `open --headless true` + 重新 `openProject`。
- **批量 `open` 循环必须传 `session close --destroy`**（help 原文警告：否则每次调用泄漏一个完整编辑器窗口 + 渲染器）。
- 现状（2026-12-17 02:32）：`session list` 两个 `alive`，均为 `origin:user`（UNO 原理图 `bd13dde8-…`、USB 拓展坞 `7a6e0608-…`）；要并行两件事可在这两个不同工程的会话上跑，**同一工程受 P2 限制只能串行**。
- MCP 路径 `--mcp http` 是 stateless HTTP 多客户端，但落到同一会话时并发性质同上。

---

### P56 · 多个子代理「同工程分簇并行写」不可行；可并行只读 + 单写者串行落簇 ★并行边界

**结论**：同一工程不能多子代理并行写不同元件簇；可行的是「只读并行 + 一个写者按簇串行」或「副本分支改完再合入」。

**为什么不行**

| 障碍 | 依据 |
|---|---|
| 同工程第二个会话读不到（工程 ready 骗人、文档 ready 超时、网表空串）→ 无法一簇一会话 | P2 |
| 同会话并发不排队无锁 → 写操作会交错 | P55 |
| `netMap`/DRC/`save()`/回滚（快照、`.epro2`）全工程共享 → 验收与回滚无法按簇隔离 | P52、P55 |
| 重画导线换新 id + 标签自动重建；`GND`/`+5V` 等跨簇大网的 `netMap` 是整键 → 簇间共享图元会互相干扰 | P48 |

**簇的划分条件**：簇 = 器件 id 清单 + 独占导线 id 清单 + 独占标签 id 清单，图元级互不重叠；跨簇只能共享网络名，不能共享图元（显式清单模型与 `move-cluster.js` 一致）。

**可行路径**

| 方案 | 并行度 | 备注 |
|---|---|---|
| A. 一个写者串行分簇（推荐） | 写串行；子代理可并行做只读分析/出方案/写校验脚本 | 每簇 `snapshot → 改 → netMap 逐键 diff → DRC → save` |
| B. 并行只读 + 离线快照 | 真并行、无冲突 | 各代理读 `design/snapshots/*.json` 离线分析（同 L-006 经验） |
| C. 副本分支再合入 | 真并行写（各副本独立） | `.epro2` 导入副本 → 主线按显式清单重放合入；副本/主线 id 稳定与重放方式**未验证**，只适合大改 |

**真并行只能跨工程**（如当前 UNO 与 USB 拓展坞两个独立会话可同时跑）；同工程受 P2 限制只能串行。

---

### P57 · **云端（ONLINE）工程：Source 写不持久、前端 Primitive 写才持久**；验收必须换新会话/重开图页 ★持久化 ★避坑 ★本轮根因

**实测（2026-12-17，L-041）**：USB 拓展坞（`c963cd81…`，`ONLINE` 模式）反复出现「同一会话验收全对、重开就还原」。四轮复测定位到写接口分叉：

| 接口 | 同会话回读 | `save()` 后 | 新会话 / 重开标签页 | 判定 |
|---|---|---|---|---|
| `sch_SourcePrimitiveWire.add/remove` | 生效 | `save()` 返回 true、`getPersistState` 无 pending | **全部还原**（旧 id `e2865`/`e2890`/`fa5d8e1e`/`5dc9205e` 复活） | ❌ 不持久 |
| `sch_SourcePrimitiveAttribute.removeNetLabel` | 生效 | 同上 | 标签复活 | ❌ 不持久 |
| `sch_SourcePrimitiveComponent.update`（器件 x/y） | 生效 | 同上 | **仍在** | ✅ 持久 |
| 前端 `sch_PrimitiveWire.create(line, net)` | 生效（并自动并入同端点导线组） | — | **仍在**（`57 导线`、新 id `1768f1d07631413e`/`ad50fe314cafb985`） | ✅ 持久 |
| 前端 `sch_PrimitiveWire.delete(id)` | 生效 | — | 仍在 | ✅ 持久 |
| 前端 `sch_PrimitiveAttribute.modify(id,{valueVisible:false})` | 生效 | — | 仍在 | ✅ 持久 |
| `setDocumentSource` 回写 | 无效果 | — | — | ❌ 服务端不认 |

- `sch_SourceDocument.waitForPersistReady()` 对云端非 folder 工程返回 `{notApplicable:true}`：**不是失败，也不代表已落盘**。
- `sch_PrimitiveAttribute.delete` 对属性图元无效（文档注明）；隐藏标签用 `modify(id,{valueVisible:false})`。
- **唯一可信验收 = 换进程看**：`session close <id> --destroy true` → 新 `open --headless true` → `openProject` + `openDocument` → 重读 `getAll()`/`netMap`/DRC；或用户窗口 `closeDocument` + `openDocument` 重开图页。同会话 `getPersistState`/`saveRet` 都是假阳性。
- 同样机制导致用户窗口 UNO 的 137 导线丢失（此前用 Source `Wire.add` 建的）：改用前端 `sch_PrimitiveWire.create` 逐条重建（`design/_uno-fe-build.js`）→ 重开标签页与新会话复核均 137 导线 / 38 网 / 137 连接 / DRC 0。
- **副作用**：`create` 自动合并进同 net 既有导线组时可能留下**同 net 重复 Name 标签** → DRC `ONENETNAME` warn；用 `removeNetLabel` 删多余标签 + `save` 清零（标签为自动生成物，删后随线重建）。重画导线 id 会换新（P48），标签同样重新读 id。
- **口径修正**：P52/P54 的「Source 写后 `save()` 即可固化」只对本地/副本工程（`.epro2` 导入的离线工程）成立；对 `ONLINE` 云端工程必须用前端 Primitive 接口，或写入后按上表换会话实测再宣称完成。

---

### P58 · 分区块框 + 整页重排（E22）：`sch_PrimitiveRectangle` 存在且纯图形；云端重排走前端五步；器件中心必须对 10 栅格 ★布局 ★方法

**① 矩形图元存在，且是纯注释图元**：`eda.sch_PrimitiveRectangle.create(topLeftX, topLeftY, width, height, cornerRadius?, rotation?, color?, fillColor?, lineWidth?, lineType?, fillStyle?, bindSchematicPageUuid?)`（**位置参数**，文档示例：`create(600,750,80,30,0,0,'#FFA500','none',2,null,null)`）。
- 坐标系 y 向上：矩形实际占 `x∈[topLeftX, topLeftX+width]`、`y∈[topLeftY-height, topLeftY]`（`topLeftY` 是视觉上边）。
- `fillColor:'none'` 不填充；`cornerRadius:6` 圆角；`color:'#FFA500'`/`lineWidth:2` 与橙色簇标题同色系。
- 实测 8 个框写入后：DRC 0、网表 38 网 / 137 连接逐键不变、netMap/DRC 不把框当对象；`sch_PrimitiveRectangle.delete(ids)` 可删。

**② ONLINE 云端整页重排五步（全部前端接口，顺序执行）**
1. `snapshot.js` 存基线（`design/snapshots/pre-boxes.json`）；
2. `sch_PrimitiveWire.delete(ids)` 删旧导线（136 根一次删返回 `true`；**连带删掉挂在导线上的 Name 标签**，实测删 1 根后 netLabels 136 同步 -1、无悬挂）；
3. `sch_PrimitiveComponent.modify(id,{x,y})` 移器件（30/30 成功，0 错）；
4. `sch_PrimitiveWire.create([[x1,y1,x2,y2]], net)` 重建桩线（137/137；带 net 自动生成可见 Name 标签，横向标签 rot 0、竖向 rot 90、锚点在导线中点；137 根约 234s ≈ 1.7s/根，建议 `--timeout 300000`）；
5. `sch_PrimitiveText.modify(id,{x,y,content})` 更新标题 + `sch_PrimitiveRectangle.create(...)` 建框 → `sch_Document.save()`。

**③ 栅格硬约束**：器件中心必须落 **10 单位栅格**。实测居中布局产生 `.5` 中心 → 桩线端点 `.5` → DRC 48 条 `NETOBJECTONGRID` warn；中心吸附 10 的倍数后 DRC 0。引脚/桩线端点允许 5 单位结尾（Type-C、CH340C 引脚偏移 ±45，中心为 10 倍数时端点自然落 0/5，与原工程一致；按「端点必须 10 倍数」自检会误报 75 根）。

**④ 离线布局必须校验的项**（`scripts/build/uno_cluster_layout.py`，本页 A4 1170×825，y 向上）
- 本体 bbox 间距 ≥6；位号/值文字带（体上/下各 14）互不重叠；
- 每根桩线 40 长（沿引脚侧向外），端点/线段互不共线重叠、不交叉、端点不重合、不压别器件引脚；
- 单器件 footprint = body ∪ 文字带 ∪ 引脚∪桩线（引脚侧外扩 40），PAD 14 形成簇框：所有成员 footprint 在框内、异簇 footprint 不在框内、框两两不重叠且在页内；
- P53：引脚端点两两、标签锚点（桩线中点）两两 `Δx=0∧Δy=0` 计数 0，且标签锚点不落引脚端点；
- 标题贴框上边（`y = boxTop + 3~4.5`，`x = boxLeft + 8`，左下对齐）：不压本体/其他框/主标题（本页主标题基线 y=795，顶排框上边 ≤754）。

**⑤ 验收（E22 实测 2026-12-18，L-042）**
- `netMap` 对基线逐键 **0 diff**（38 网/137 连接）；DRC 0；`check-coincide` 150 引脚/137 标签/0 重合；`wire-audit` overlap/tJunction/endpoint/midCross/suspectMerge/crossing/dangling/diffNetRectHit 全 0；
- 重开标签页复核：`comps 31 / wires 137 / rects 8 / texts 9 / nets 38 / conns 137 / DRC 0`；
- 产物：`design/uno-cluster-plan.json`、`design/uno-cluster-report.md`、`design/shots/uno-cluster-boxes.png`、`scripts/build/uno_cluster_layout.py`、`uno-cluster-apply-{a,b,c}.js`、`scripts/audit/verify-uno-cluster.js`。

**⑥ 两个易踩坑**
- **同工程第二窗口读不到（P2 复现）**：用户窗口开着工程时，新开 headless 会话 `openProject` 返回 true、`getReadyState=ready`，但 `openDocument` → `waitForDocumentReady` 返回 false、`getAll()` 全空、`getNetlist()` 空串。持久化验收改在用户窗口 `dmt_EditorControl.closeDocument(tabId)` + `openDocument(pageUuid)` 重开标签页后读取即可（`tabId = pageUuid + '@' + projectUuid`）。
- **生成脚本的字段形状**：前端 create 的 STUBS 是数组 `[ref,pin,net,x1,y1,x2,y2]`，若写成 `s.x1` 会全是 `undefined` → 137 次 `Error: create failed!`，这是脚本 bug 不是接口/栅格问题（本轮先误判过一次）。


---

### P59 · 多图页功能分区（E22 第二版）：框是分区边界不是紧身衣；拆页用 copySchematicPage + 前端页内删改；副本位号会重排 ★布局 ★多页

**设计原则（2026-12-18 用户纠正 + 实测）**
- **框是“区分不同簇”的区域边界，不是把簇紧紧围住**：要给框内留白 `PAD` 与簇间留白；一个图页只放 2~3 簇，**簇多/挤就拆图页**而不是压框。
- 每页负责一部分功能（本例 P1 USB与串口 / P2 电源与复位指示 / P3 主控与晶振排针）；每簇空间变大后：**桩线加长（40→60）**、器件间距加大（12/14→22~42）、框内边距 14→34。
- **网络标签位置**：导线 create 自动生成 `Name` 标签（rot 0 横线 / rot 90 竖线），锚点=导线中点；因此标签离引脚距离 = 桩线长/2。验收要查：全部落所属框内（实测距框边最小 52）、不压器件本体、P53 无重合；竖标签（本例仅 J1 V+/V- 4 个）注意与相邻竖标签间距（10 栅格）。

**多图页 API 实测（lceda-pro 4.1.128 / ONLINE 工程 `50890104…`）**

| 接口 | 实测结果 |
|---|---|
| `dmt_Schematic.createSchematicPage(schematicUuid)` | 可用；返回 pageUuid；持久化（删除两份空页后再建/删均 OK）；默认名 `P2`/`P3` |
| `dmt_Schematic.copySchematicPage(srcPageUuid, schematicUuid)` | 可用且持久化；**整页深拷贝**（30 器件/137 导线/8 框/9 文本均带过来）；**副本位号被全局重排**（C1→C10…、U2→U4…、P3 C28…/U10…）；副本名=`源页名_N` |
| `dmt_Schematic.modifySchematicPageName(pageUuid, name)` | **可改任意页页名**（2026-12-18 第三版实测：三页分别调用 + `waitForReady` + 等约 1.2~1.5s 回读 → P1 `USB输入与串口` / P2 `电源与复位指示` / P3 `主控晶振排针`；关标签重开后 `getCurrentSchematicAllSchematicPagesInfo` 仍为新名，L-044）。**更正 v2 结论**：此前记为「只对首图页生效、复制页恒 false」已作废；单次调用/立即回读不可靠时重试并等待，判据以**重开后的页名**为准。旧后备做法（复制前改 P1 临时名使副本继承 `_N` + 页内页顶标题兜底）保留可用 |
| `dmt_Schematic.reorderSchematicPages(schUuid, items[])` | 可用（返回 true），可把页序排回 P1→P2→P3 |
| `dmt_SourceSchematic.updatePage / addPage`（alpha） | 抛 `SYS_ApiError: … 尚未实现`；别当可用接口 |
| 前端 `sch_Primitive*.delete(ids[])` | 组件/文本/矩形/导线接受数组；删除全部文档对象后计数立即为 0 |
| 前端 `sch_PrimitiveComponent.modify(id,{x,y,designator})` | 同时改坐标与位号成功（恢复副本被重排的位号用） |
| 跨页网络 | 网络标签/同名网络全局有效（官方文档“网络标签支持跨图页连接”）；实测拆 3 页后项目 netMap 38 键/137 连接对拆页前 **0 diff** |

**把单页工程拆成多页的固定流程（前端接口，ONLINE 持久，P57）**
1. `snapshot.js` 存基线；`createSchematicPage` 试建后 `deleteSchematicPage` 清空；
2. 需要功能页名时：先把 P1 改名成目标页名（仅 P1 可改）→ `copySchematicPage(P1,SCH)` 得副本（名带 `_1`）→ 再把 P1 改成下一页目标名 → 再 copy → 最后 P1 改回本名；`reorderSchematicPages` 排序；
3. probe 三页对象（`design/uno-mp-state.json`）：每页 comps（id/des/x/y）、texts、rects；用初始 `(x,y)` 把副本临时位号映射回原位号；
4. 生成器（`scripts/build/uno_multipage_layout.py`）离线排布 + 校验（框/体/FP/文字带/桩线/P53/issues=0）→ 生成每页 `uno-mp-apply-pN.js`；
5. 每页按序：`Wire.delete(all)` → `Rectangle.delete(all)` → `Text.delete(unneeded)` → `Component.delete(unneeded)` → `Component.modify({x,y,designator})` → `Text.modify` → `Rectangle.create` → `Wire.create([[x1,y1,x2,y2]], net)` ×N → `save()`；
6. 验收：每页 DRC 0 / check-coincide ok / wire-audit 全 0；项目 `netMap` 逐键 0 diff；closeDocument+openDocument 逐页重开复核；渲染三页 PNG 目视。

**踩坑**
- **副本位号重排**：`copySchematicPage` 会把副本位号全局重排；删除列表若拿临时位号与“原始保留集”比较会**把整页器件删光**（本轮误删 P2 全 30 件 → 删页、从仍完整的 P3 再拷贝重做）。生成器必须以 `orig_des` 判定去留，并在 `modify` 里把 `designator` 一起改回。
- **删页重拷**：`deleteSchematicPage` 返回 true 且持久；重拷的新页 UUID 变了，要重新 probe 更新 state 再生成对应页脚本。
- **create 后回读延迟**：P3 79 根 create 结束后立即读 `wiresAfter=0`、DRC 报 7 条 `SHOWDANDLING`/`CHECKFLOATPIN`；延迟后再读即 79 导线 / DRC 0（与 P54/P57 同源：前端写入异步刷新）。
- **复制页名/排序**：树名不规范不影响电气与渲染；页内页顶标题写明 P1/P2/P3 功能，工程树页序用 reorder 排好。
- **布局校验需同时看标签**：本版在离线校验外加“标签锚点=导线中点且全部落在所属框内、距框边≥50、无标签压本体”的复核（标签位置由自动生成决定，桩线加长即同步外移）。

**本轮证据（E22 第二版，L-043）**：`design/uno-multipage-report.md`、`design/uno-multipage-plan.json`、`design/uno-multipage-verify.json`、`design/uno-multipage-reopen.json`、`design/snapshots/{pre-multipage,uno-multipage,uno-multipage-reopen}.json`、`design/uno-mp-p{1,2,3}-coincide.json`、`design/uno-mp-p{1,2,3}-wire-audit.json`、`design/shots/uno-mp-p{1,2,3}.png`。

**E22 第三版补充（2026-12-18，L-044）——扩框占页 + 改页名**

- **页名已可改**（见上表更正）；判据：关标签重开 `mp-reopen-verify.js` 的 `pageList` 与 `cur` 均为新名，不看 `modifySchematicPageName` 单次返回值。
- **框铺满页区**：框外沿可用区 `[20,20,1150,760]`（A4 1170×825，四边留 20）、簇间距统一 30、框内边距（min_clearance）24、标题栏保留区 `[880,20,1150,180]` 不放框（P1-2/P2-5 底边止 y=180、P3-8 右边止 x=870）。
- **改名后 `renderRegion` 的 `pageName` 用新页名**（旧名会找不到页）。
- **验收仍以 `netMap` 逐键为准**：`pre-layout3` vs `after-layout3` 38 网/137 连接 0 diff；重开 9/34/2/3、11/24/3/4、13/79/3/4，DRC 0/0/0；逐页 coincide/wire-audit 全 0。
- **本轮证据**：`design/uno-multipage-report-v3.md`、`design/uno-multipage-plan-v3.json`、`design/uno-multipage-v3-{verify,reopen}.json`、`design/uno-mvp3-p{1,2,3}-{coincide,wire-audit}.json`、`design/snapshots/{pre-layout3,after-layout3}.json`、`design/shots/uno-mp-v3-p{1,2,3}.png`、`design/uno-mv3-apply-p{1,2,3}-result.json`。

**E22 第三版更正（2026-12-18，L-045）——`renderRegion` 无图框/标题栏，须用真实桌面截图**

- **能力边界**：`sch_Document.renderRegion` 只画器件/导线/文本/矩形，**不画 A4 红图框与右下标题栏**；只靠它做目视验收会漏掉压在标题栏上的器件/框（P3 c8 与 J2–J6 实际压进标题栏）。
- **真实截图方法**：`python -c "from PIL import ImageGrab; ImageGrab.grab(all_screens=True).save(...)"`（Pillow 已装；物理 1920×1200）。EDA 窗最小化时先 `user32.ShowWindow(h, 3/9)` + `SetForegroundWindow(h)`；`h` 从 `Get-Process lceda-pro | MainWindowHandle` 取。标签页不在时用 `eda.dmt_EditorControl.openDocument(pageUuid)` + `waitForDocumentReady` 重开三页即可在 GUI 出现。
- **标题栏占位**：在页面坐标右下（y 向上，精测 `x 561..1170 / y 0..190`），**不是** v3 假设的右上角；任何框/器件/桩线/标签/页顶标题都不得进入该区（避让区取 `[550,0,1170,200]`）。

**P60 · 真实 GUI 验收闭环（2026-12-18，L-046 / E22 第四版）**

- **切页要看画面必须 `activateDocument`**：`openDocument(uuid)` 只让渲染/当前文档变为该页（API 回读正确），可见标签页不切；要截该页画面须 `eda.dmt_EditorControl.activateDocument(tabId)`，`tabId = pageUuid + '@' + projectId`（`openDocument` 返回此串）。
- **同一工程各标签页画布平移可不同**：P1/P2 标题栏像素 (933..1610 × 842..1054)，P3 为 (966..1643 × 883..1050)（1920×1200 抓屏，74%）。像素判据（框/导线是否入标题栏）必须**每张图重新定位标题栏矩形**，不可复用上一张坐标。
- **像素判据**：截图内橙色框线 `(R>200, 110<G<205, B<110)`、绿色导线 `(G>110, R<120, B<140)` 与标题栏矩形求交 = 0；v4 实测三页 `orange_in_TB=0 / green_in_TB=0`，框线距 TB 12/12/14 px、导线 ≥111.8 px。
- **离线/生成器侧判据**：`design/uno-multipage-plan-v4.json` 中 8 框均不与 `TB=[561,0,1170,190]` 相交；verify 采集的 labels minDist 172.9/139.4/121.0，wires/comps/texts inTB 全 0；`netMap` 38/137 逐键 0 diff；逐页 coincide/wire-audit 全 0。
- **本轮证据**：`design/uno-multipage-report-v4.md`、`plan-v4.json`、`uno-multipage-v4-{verify,reopen}.json`、`snapshots/{pre,after}-layout4.json`、`uno-mvp4-p{1,2,3}-{coincide,wire-audit}.json`、`shots/uno-mp-v4-p{1,2,3}{,-gui}.png`。

**P61 · 明细表规范：每张电路图页隐藏明细表，集中到专用图页（2026-12-18，L-047 / L-048 / E22 第五版）★规范 ★多页 ★标题栏**

**规范（已写入 `AGENTS.md` 硬约束 13）**：P1~Pn 电路图页一律 `showTitleBlock=false`，整个原理图只保留一张专用页（本例 P4「项目明细表」）`showTitleBlock=true`；电路页版心 `[20,20]-[1150,760]` 可整幅铺满，布局生成器**不再设标题栏避让区（`KEEP=None`）**。

| 接口 / 行为 | 实测结果 |
|---|---|
| `dmt_Schematic.modifySchematicPageTitleBlock(showTitleBlock?, titleBlockData?)` | 可用（beta）；**只对当前激活页生效**，须先 `activateDocument(pageUuid+'@PID')` + `waitForDocumentReady`；false 隐藏明细表表格（红 A4 图框仍保留），回读 `getSchematicPageInfo().showTitleBlock=false`；写后 `save()` 才持久化。示例：P1/P2 true→false `modify=true`；`return {beforeShow,afterShow,postShow}` 全部对齐 |
| P3 历史状态不一致 | v2/v3 遗留 P3 `showTitleBlock=false` 但图框符号为 `Sheet-Symbol_A4` 且画面仍画表；**再调一次 `modifySchematicPageTitleBlock(false)` + `save()`** 后表消失，与 P1/P2（`Drawing-Symbol_A4`）一致 |
| `dmt_Schematic.createSchematicPage(schUuid)` | 可用；返回 `0fd386047b36706a`；默认页名 `P1`（不是 `P4`）、`showTitleBlock=true`、图框 `Drawing-Symbol_A4` |
| `modifySchematicPageName(newPageUuid, name)` | **新页标签页开着时恒返回 false**（连试 `P4`/`DETAIL`/`明细表`/`项目明细表` 共 8+ 次、含 activate/waitForReady/save 后重试均失败）；`closeDocument(newPageUuid+'@PID')` 关闭该标签页后再调用立即返回 **true**，回读即新名，重开仍在。旧页改名（v3）无此限制 |
| 专用页内容 | 明细表自动字段随页更新：`@Page Name=项目明细表`、`@Page No=4`、`@Page Count=4`；可用 `sch_PrimitiveText.create(30,795,header,0,'#1E90FF',null,18,true,false,false,3)` 加页眉、`(30,752,note,...,14,...)` 加说明；DRC 0 |
| 验收覆盖 | `audit/mp-verify.js` / `audit/mp-reopen-verify.js` 的 `PAGES` 已加入 P4 `0fd386047b36706a`；重开四页 9/34/2/3、11/24/3/4、13/79/3/4、1/0/0/2，DRC 0；四页开关 false/false/false/true |
| `audit/gui-shot.py`（新增） | 自动查找标题含「嘉立创EDA」的可见窗口 → `ShowWindow(3)` 最大化 + `SetForegroundWindow` → Pillow `ImageGrab.grab(all_screens=True)`；用法 `python scripts/audit/gui-shot.py <out.png> [--no-focus]`。`renderRegion` 仍不画图框/明细表，目视验收必须用它 |

**v5 整页铺满要点**
- `scripts/build/uno_mp_layout_v5.py` 由 v4 派生：`KEEP=None`，三页 8 框铺满版心（间距 30）：P1 c1 `[20,20,550,760]`/c2 `[580,20,1150,760]`；P2 c3 `[20,20,300,760]`/c4 `[330,20,550,760]`/c5 `[580,20,1150,760]`；P3 c6 `[20,380,270,760]`/c7 `[300,380,1150,760]`/c8 `[20,20,1150,350]`；`issues 0`，覆盖率 97.3%/94.7%/94.6%，minClear 100/20/40。
- 簇整体平移到新框中心并吸 10 栅格：P1 c2 y-90、P2 c5 y-90、P3 c8 x+300；其余不动；标签锚点仍=桩线中点且全落框内。
- **矩形 id 不能跨版本沿用**：v5 首轮用旧 `uno-mp-state-v4base.json`（rect id 已被 v4 替换）→ `Rectangle.delete(DEL_RECTS)` 返回 false、旧 2 框残留 + 新建 2 框 = 4 框。必须从最新 verify（`uno-multipage-v4-verify.json`）重建 `uno-mp-state-v5base.json`；若当前页已有残留，把该页全部现有 rect id 列入 `DEL_RECTS` 重跑直到 `rectDel=true`、`rectsAfterDel=0`、`rectsAfter=预期数`。apply 脚本还应 `activateDocument` 并断言 `cur.uuid === PAGE_UUID` 再改。
- v5 apply 期望：moved 8/10/12、stubs 34/24/79、rects 2/3/3、texts 3/4/4、drcN 0/0/0（P3 当次 `wiresAfter=0/drcN=7` 仍为异步延迟，重开 79/DRC 0）；moveErr/stubErr/rectErr/textErr 全空。

**v5 验收证据**：`mp-reopen-verify.js` 四页重开（pageList `USB输入与串口`→`电源与复位指示`→`主控晶振排针`→`项目明细表`）；`pre-layout5`→`after-layout5` `netMap` 38 网/137 连接逐键 **0 diff**（对 `after-layout4` 也 0）；逐页 coincide（44/34、24/24、82/79）0、wire-audit 全 0；`mp-verify` 四页 P4 comps1/wires0/labels0/rects0/texts2/drc0；真实 GUI 四张 `design/shots/uno-mp-v5-p{1,2,3,4}-gui.png`（P1~P3 右下无表格、框贴边；P4 仅明细表，图页=项目明细表、页 4 共 4）。
**产物**：`design/uno-multipage-report-v5.md`、`uno-multipage-plan-v5.json`、`uno-multipage-v5-{verify,reopen,p4-reopen}.json`、`uno-mvp5-p{1,2,3}-{coincide,wire-audit}.json`、`uno-mvp5-p{1,2,3,4}-open.json`、`snapshots/{pre-tbsplit,pre-layout5,after-layout5}.json`、`design/uno-mp-state-v5base.json`、`scripts/build/uno_mp_layout_v5.py`、`uno-mv5-apply-p{1,2,3}.js`、`uno-p4-detail.js`、`scripts/audit/gui-shot.py`。


---

**P62 · ONENETNAME：同一导线挂两个同名 Name 属性（2026-12-19，L-051 / E23 / B-4）★DRC ★wire.create**

**现象**：v6 P1 应用后 DRC 报 10 条 `warn:ONENETNAME`，`raw.net` 形如 `DTR、DTR`、`+5V、+5V`、`GND、GND`；电气 netMap 未变（38/137 0 diff）。

| 事实 | 证据 | 能断言什么 / 不能断言什么 |
|---|---|---|
| 10 条 DRC 与 10 根 wire 一一对应 | `design/_drc_now.json`（02:28:31）total 10、raw.primitives 的 primitiveId | 可定位到具体 wire；不能从 `raw.net` 直接读出有几根线 |
| 每根 wire 挂 2 个同名 `Name` 属性 | `design/_state_p1_now.json`（02:08）：16 wire / 34 label；10 根 ×2（同父、同坐标同旋转），6 根 ×1 | ONENETNAME 的直因 = 同名 Name 属性重复，不是 net 字段错 |
| 一次 `sch_PrimitiveWire.create(segs, net)` 传完整多段折线 → 1 wire + 1 Name（锚点=首段中点；竖直段 rot 90） | `_probe-wirelabel2.json` | **同网要一根多段线就一次 create 传完**；不要拆成多次 create |
| 同网二次 `create(segs, net)` 共端/同段 → 并入**同一 primitiveId**、line 段数增加；探针后 ONENETNAME 10→11 | `_probe-wirelabel.json`（w1 173ba8c8e998bd32，w2 后仍同 id、line 2 段） | 同网多次 create 会叠加 Name → 踩 ONENETNAME；**导线数 ≠ create 次数** |
| 挪标签不能消除重名 | `_probe-label-move.json`：DTR 一个标签 935→915 成功，netMap SAME，DRC 仍 10 | 只能改位置，不能去重 |
| 无 net `create(segs)` → wire.net '' 但**自动带一个空值 Name 属性**；`create(segs,'')` 保存后仍 ''；netflag 不给无 net 导线定网；netflag + `create(segs,'GND')` → wire.net 'GND' 不报 | `_probe-wirelabel3.json` | 空 Name 属性是 EDA 自动加的；要导线属于某网，create 时显式传 net |
| 仍有第二来源未查明：v6 里 +5V/CC1/CC2/CH_V3 仅 1 次 create 也双 Name；DTR kept 桩 nseg 1 双 Name；`wiresBefore 6`、`wireDel true → wiresAfterDel 1` 异常 | `apply-v6-p1.json`、`_state_p1_now.json` | **未验证**：疑与残留 wire 合并/kept 桩重建有关，勿当结论 |

**处置方向（E23，未开始 · 不自动执行）**：① 先查第二来源；② 用 `sch_PrimitiveAttribute.delete(id)`（返回非 Promise，别链 `.catch`）删多余 Name 或整体重建时一次 create；③ 判据：DRC 0 且每根 wire 恰 1 个 Name 属性。

**P63 · 前端写入语义探针：netflag 符号 / Wire.create / Attribute.modify / Attribute.delete（2026-12-19，L-052）★API**

| 探针 | 调用 | 实测结果 | 文件 |
|---|---|---|---|
| GND 符号 | `sch_PrimitiveComponent.create('Ground', 'GND', x, y, rot)` | 返回 `componentType:'netflag'`、`net:'GND'`、`subPartName:'pid8a0e77bacb214e'`；**锚点即引脚点**（GND 引脚长 10）；rot 0/90/180/270 引脚朝向已量 | `_probe-netflag.json`、`_probe-netflag-rot.json`、`_probe-netflag-vis.json` |
| +5V 符号 | `sch_PrimitiveComponent.create('Power', '+5V', x, y, rot)` | 同上，`componentType:'netflag'`；引脚长 5 | `_probe-netflag*.json` |
| 删符号 | `sch_PrimitiveComponent.delete(id)` | 有效（P4 探针图元已清干净） | `_cleanup-p4-netflag.json`、`_probe-netflag-clean.json` |
| 移 wire 的 Name 标签 | `sch_PrimitiveAttribute.modify(id,{x,y})` | 成功；wire.net / parent 不变；netMap SAME | `_probe-label-move.json` |
| 删属性 | `sch_PrimitiveAttribute.delete(...)` | **返回非 Promise**；`.catch` 报 `TypeError: eda.sch_PrimitiveAttribute.delete(...).catch is not a function` | `_probe-wirelabel.json` |
| 属性列表 | `sch_PrimitiveAttribute.getAll()` | 含 `key`（`Name`/`Relevance`/…）、`parentPrimitiveId`、`x`、`y`、`rotation`、`valueVisible` | `dump-attrs-ids.js` / `uno-comp-attrs.json` |
| 一次多段 + T 接 | `sch_PrimitiveWire.create(3 段含 T 形, net)` | 接受，1 wire | `_probe-wirelabel3.json` |

**用法**：电源/地网络用 netflag 图元表达（GND→`Ground`、+5V→`Power`）；同网合并成一根多段折线时一次 create 传完整折线；删自动空 Name 属性用 `sch_PrimitiveAttribute.delete(id)`（非 Promise）。

**P64 · 视觉读图（read_image）启用与限制（2026-12-19，L-049）★工具**

- 现象：`read_image` 报 `model "deepseek-v4.1-flash-sg" does not declare image input`。根因：profile `C:\Users\LNN\.dsh\profiles\desktop\cordis.patch.yml` 的 dsh-connect-workbuddy `regions.global.imageModelIds` 未列 `-sg`，`imageSelectionExplicit: true` 使有效集合只取该表（`effectiveImageIds`）；`NATIVE_MODALITY_BY_MODEL_ID` 里只有 `deepseek-v4.1-flash` 无 `-sg`，`nativeModalityOf('-sg')` 落 `unknown` → 不预选。
- 处置：备份 patch（sha256 A7350B20…）→ 在 `regions.global.imageModelIds` 末尾加 `- deepseek-v4.1-flash-sg` → `dsh-hmr` `watchConfig` 热重载 → `read_image design/shots/v6_p1_after_apply.png` 成功（1400×987）。属 AI 工具配置，不动 EDA 工程。
- 限制：`renderRegion` 不画图框/明细表，要核图框用 `scripts/audit/gui-shot.py` 真截图；读图能看出「交叉/绕行/标签压字」等定性问题，像素级判据仍用脚本。

**P65 · 只读勘察别人的工程（K230D 参考工程，2026-12-19，L-054）★方法 ★只读**（报告：`design/k230d/README.md`）

| 动作 | 调用 | 实测结果 / 坑 |
|---|---|---|
| 切到用户会话 | `lceda-pro invoke --session 70fd9791… --code-file scripts/audit/k230d-probe1.js` | `session list` 里 origin=user 的窗口即用户正在看的工程；**不要**用自己 UNO 会话去 open 别人的工程 |
| 拿工程/页元信息 | `DMT_Schematic.getAllSchematicPagesInfo()` / `getSchematicPageInfo(projId, schName, pageName)` | 返回 16 页（页名+uuid+titleBlockData）；本工程全部 `showTitleBlock=true` |
| 逐页导图元 | `openDocument(projId, schName, pageName)` → `waitForDocumentReady` → `activateDocument` → sleep 1200 → `sch_Primitive{Component,Wire,Bus,Attribute,Rectangle,Text,Polygon,Circle,Arc}.getAll()` → `closeDocument` | 16 页 47s；`openDocument` 会**切走用户窗口的标签页**（只读勘察可接受，结束停在最后一页）；`getAll` 返回的是 `getState_*` 风格对象（`comps` 里值来自 attr `Value`，TP 的 name 来自 `name_expr`） |
| 渲染单页 | `scripts/audit/k230d_render.py --all --width 1800`（内部 `eda.invoke('sch_Document.renderRegion', {projectId, schematicName, pageName, region:{x,y,w,h}, width, format:'png'})`） | **`--timeout` 单位是毫秒**：误传 120 → `REQUEST_TIMEOUT request 'invoke' timed out after 120ms`；改 120000 后 16 页全成功。renderRegion 不画图框/明细表（P64） |
| 拿网表 | `SCH_Netlist.getNetlist('JLCEDA')`（JSON 字符串，1.1MB）+ `getNetlist('Protel2')`（按网分组文本） | JLCEDA 结构：`{version,projectId,components:{uid:{props,pinInfoMap:{pin:{name,number,net,pinClass,pinProps}}}},designRule,netClass,equalLengthNetGroup,differentialPair,…}`；**无顶层 nets**，要自己按 `pinInfoMap[].net` 聚合；`props` 里 `Value/Manufacturer Part/Supplier Part/Footprint/Designator` 等 |
| 数据模型 | — | ① `netflag` 的网名在 attr `Global Net Name`（280 个）；导线上的网络标签是 wire 的 attr `Name`（357 个）；② `netport`（五边形方向符号）也是 Component 类型（本工程 5 个：`PIN5V_OUT_IN+`×3、`8V-24V_IN+`×2）；③ `short_symbol`（短接标识/net tie，20 个）：**会把两个不同名的网合并**——合并后的网名取其一（P08 的 `VDD_0V8` 并入 `VDD0V8_CORE`；P10 `I2C4_SCL` 并入 `CAM2_SCL`），所以网表里查不到被并掉的旧名，别误判"网络丢失"；④ NC 引脚 `pin.nc=true`（53 个）；⑤ 不贴器件 `bom=false, pcb=true`（22 个）；⑥ `attrs` 里 `Name`/`Global Net Name`/`Relevance`/`Check`/`Group ID` 等系统属性大量存在 |
| 判读 | `python scripts/audit/k230d_stats.py` | 一次出：器件/引脚/网数、自动名 vs 描述名、地网/电源网、TP、NC 件、0Ω、逐页计数、netflag 计数 → `stats.json` |

**用法**：给任何"别人的工程"做规范参考/能力盘查时，按「probe1 → dump → render → netlist → analyze → stats」六步走，全程只读；写报告时把「调用返回的数字」与「渲染图的视觉判断」分栏标注。

---

**P66 · USB-C 簇「元件对齐引脚 + 上下 GND 分网」实操（UNO R3 P1 v8，2026-12-19，L-055）★方法 ★写入实测**

> **更正（L-060）**：本条的「上下 GND 分网 / 新网 `USB_GND`」是 AI 对用户「上侧 GND 连起来、下侧 GND 连起来」的误读；用户澄清**上下壳地都是同一个 GND**，已在 L-060 删除 `USB_GND` 并把下壳并入 `GND`（`Ground` 符号）。本条只保留作历史记录，**不要复用分网方案**。

| 动作 | 调用 / 做法 | 实测结果 / 坑 |
|---|---|---|
| 引脚→元件对齐 | 先列 J1 每个要用到的脚，按**脚所在 y 行**摆电阻：R1 22Ω→DP1(A6,390)、R2 22Ω→DN1(A7,380)、R3 5.1kΩ→CC1(A5,410)、R4 5.1kΩ→CC2(B5,350)；`modify(x,y,rotation=180)` | 同网第二脚不占电阻位：DP2(B6)、DN2(B7)、VBUS(A4B9,B4A9) 用同名 Name 的 stub 并入。**漏 stub → CHECKFLOATPIN**（首轮漏 4 根，DRC 5 项） |
| 上下 GND 分网（历史误读，L-060 更正） | 新网名只写在 wire 的 `Name` 上即可（同名全局连通，无需额外声明）：下侧 `J1.B1A12/J1.2/J1.3` 写 `USB_GND`；上侧 `J1.1/J1.4/J1.A1B12` 保持 `GND` | 期望 netMap：GND 29→26、新增 USB_GND 3 脚、其余 36 网不变、连接 137 不变、网数 38→39；**L-060 已并回 GND（GND→29、USB_GND 删除、网数 38）** |
| `Wire.create(segs, net)` 的 segs 格式 | **必须嵌套线段数组** `[[x1,y1,x2,y2],…]` | 传**扁平坐标数组** → 回读 line 逐段反序 → `getState_Line` 读成锯齿 → wire-audit **误报 crossing**（fix2/fix3 踩坑）。多段折线一次 create = 1 wire + 1 Name |
| Name 锚点 | create 存回的 line 是反向的；自动 Name 锚点 = 存回后第一段水平段中点 | 要指定位置用 `Attribute.modify`：GND→(745,415)、CH_V3→(745,427.5) rot90 |
| 重复 Name（ONENETNAME） | 同网二次 create 并入同一 wire 并叠加第二个 Name（P62） | `Attribute.delete` 删重复 Name 返回 **false**；`valueVisible=false` 不消 DRC → **remove + add 重建该线**（单一 Name）。重建后 DTR/+5V/CH_V3/GND 的 ONENETNAME 消失，DRC 0 |
| 回折 / 共线相邻段 | create 会把两条共线相邻段合并后反向排进链 → 回读折线来回折返（GND 在 (675..815,415) 折 3 次） | 改为**不含共线相邻段的最小链**重建（fix5 → `fdc31024fc6eec5c`）；拐点处零长段无害（DRC 0） |
| 移动器件后的文字 | `modify(x,y,rotation)` 后属性文字跟着走，偏移固定：Designator (cx−10, cy+5)、Name (cx−10, cy−15) | 间距压到 10 时文字压线：R2 的 `R2`@(190,385) 压 y=390 的 USB_DP 线；R1 的 `22Ω`@(110,375) 碰 y=380 的 UD_N 线头 → `Attribute.modify` 挪文字（fix6：R1.Name→(103,372)、R2.Designator→(162,364)、R2.Name→(190,364)）。**属性文字重叠不进 DRC** |
| 文本度量（判重叠） | 蓝字 Name 锚点左下、向上 9~10 单位，宽≈4.6×字符数（GND 14.8 / USB_DP 27.2 / 22Ω 12.6 / 5.1kΩ 18.0） | 先按 bbox 解析算，再 `render_page.py --region` 放大目检（renderRegion 接口） |
| 验收读数（after） | `wire-audit` + `check-coincide` + DRC + renderRegion | wire 24 / seg 56 / net 39 / 连接 137；overlap/tJunction/endpoint/labels/diffPairShort 全 0；crossing diff 1（CH_V3 × GND @(745,415)，无节点）；pins.midCross 3（同网 GND 线在 U2.1 脚 (815,415) 的折点）；coincide pin 44 / label 24 全 0 |
| 脚本组织 | 一轮改动一个 apply 脚本（AGENTS R2） | 这轮拆成 apply + fix1~fix6 共 7 个、边试边补，**反面教材**（L-055） |

**判读要点**：① 引脚对齐看「脚所在 y 行」而不是元件编号；② 同网多脚用标签 stub 并网，不把电阻挪到第二脚；③ 同网脚合并/拆分后必须核对成员迁移与总连接数不变（本条「分网」已被 L-060 更正为上下壳同属 GND）；④ 属性文字重叠不进 DRC，只能靠度量/渲染看；⑤ `segs` 扁平数组是静默错误——回读 line 才能发现。

---

**P67 · Ground 网络标识（netflag）的几何、文字中心与接地写法（UNO R3 P1 v9，2026-12-19，L-056）★写入实测**

| 动作 | 调用 / 做法 | 实测结果 / 坑 |
|---|---|---|
| 建独立接地符号 | `eda.sch_PrimitiveComponent.createNetFlag('Ground','GND',x,y,0,false)` | 返回 `componentType:'netflag'`、`net:'GND'`、pin 在 (x,y)；`getAll()` 里 element 有 componentType/net/x/y 但**无 pins 数组**（取引脚用 `getAllPinsByPrimitiveId(id)`） |
| rot0 Ground 几何 | 像素量 `_probe_netflag.png`（2.5px/unit） | 竖线 y0→y0−9.4；三横杠 y0−9.4..−10.6(x±10.6)/−12.6..−13.6(±7.4)/−15.4..−16.6(±4.6)；文字中心 (x0,y0−25)，范围 y0−27.4..−22.6、x0−7.4..+7.8 |
| 接地写法（引脚不得与符号重合，AGENTS 硬约束 11） | 器件引脚 → 20 单位短线 → Ground 符号放在线另一端（C1.pin2(660,385)→Ground@(640,385)；C6.pin2(1020,415)→Ground@(1040,415)；U2.1(815,415)→Ground@(740,415)） | 短线 net 写 'GND' 即并入 GND；符号 pin 落在短线端点，连通靠线 |
| 隐藏短线上的 Name | `sch_PrimitiveAttribute.modify(nameAttrId,{valueVisible:false})` | 回读 valueVisible=false，wire.net 仍 GND，DRC 0（与 P62「valueVisible 不消 ONENETNAME」不冲突：那是指双 Name 共存） |
| 符号文字属性 | netflag 的 `Name` 与 `Global Net Name` 属性 x,y = 文字中心 | 要挪 GND 文字直接 modify 这两个属性的 x,y；文字宽度≈4.5×字符数 |
| 粗估文字框误报 | wire-audit labels.diffNetRectHit 用 ±9×±6 粗框 | 本例 GND_U2 文字框 (740,390) 粗框 y384..396 碰 CH_V3 线 y=385，实际文字 y387.6..392.4 离导线 2.6 → 目检渲染确认后记「已知非缺陷」 |
| 文字避让 | 新线 Name 自动锚点 = 存回后第一段水平段中点 | CH_V3.Name 放 (712,385) 会与 GND 文字叠成 "CH_V3GND"；改 (704,385) 后渲染清楚 |
| 幂等 apply 脚本 | 按 net+line（正反向都算）匹配已有线复用；按 componentType/netflag/net/x/y 匹配已有符号复用；接受 24/21/26 线三态 | `uno-v9-apply-p1.js` 重跑只移属性、不重复建线（create 全 'exists'） |
| 验收读数（after） | wire-audit + check-coincide + DRC + renderRegion | wire 26 / seg 38 / comp 30 / net 39 / 连接 137；overlap/tJunction/endpoint/crossing diff/midCross/diffPairShort 全 0；labels dangling 0（rectHit 1 见上）；coincide ok pin 47/label 29；netMap 与 pre 逐键 0 diff |

**判读要点**：① 接地符号必须经短线接引脚，不可让 netflag pin 与器件 pin 坐标重合；② GND 文字中心在符号下方 25 单位，估重叠用真实渲染度量而非 ±9×±6 粗框；③ 隐藏 Name 用 valueVisible=false 有效；④ 引脚表用 getAllPinsByPrimitiveId，不要假设 getAll 带 pins。

**P68 · 规范条文：网络标签对齐 + 特殊网络 netflag 符号（2026-12-19，L-057，已写入 AGENTS.md 硬约束 14/15）★规范**

**条文一 · 网络标签对齐（硬约束 14）**

| 项 | 规定 | 依据 / 判据 |
|---|---|---|
| 成列/成行 | 同簇/同组标签：成列 = 锚点 `x` 相同、连续组内 `y` 等距（默认 10 单位、落 5 栅格）；成行 = 同 `y`、`x` 等距 | 已实测样例：晶振四网 `VDD33/VDD18/XOUT/XIN` @ `x=815`, `y=340/350/360/370`（L-030、AGENTS §六）；`eda-cli-map.md`「同 x 对齐 + y 等距」 |
| 到达方式 | ① 先设计导线首段长度（新标签初位 = 首段中点，P48/P66）→ ② `Attribute.modify(id,{x,y})` / `scripts/fix/move-netlabel.js` 平挪（零网表风险）；重画线后重读 id（旧 id 作废、`align` 重置） | P48、P66、`scripts/README.md` 组合范式 |
| 禁止 | 为对齐移动器件/导线；标签坐标重合（约束 11，共行/共列允许）；压器件本体/引脚名；同网标签交叉 | AGENTS §四.11/12、L-056 |
| 验收 | `python scripts/audit/blind-check.py <snapshot>` 的 B4 `COLUMN_IRREGULAR` 为 0 + `wire-audit` labels 无新增 + `renderRegion` 目检 | `scripts/README.md` blind-check 段；B4 按 y 间隔 >20 分连续组（P49） |
| 现状 | 仅晶振四网标签实测成列；其余页未统一重排（**未验证**），v7 落盘时统一对齐 | 不追溯扣旧账 |

**条文二 · 特殊网络用 netflag 符号（硬约束 15）**

| 界面菜单（EasyEDA Pro 网络标识下拉） | CLI 类型（`ESCH_SourcePrimitiveComponentNetFlagType`） | 实测状态 |
|---|---|---|
| VCC(V) | `Power` | 类型枚举 `doc api` 确认；`Power` 已用 `+5V` 实测（P63），网名 `VCC` 未单独测 |
| +5V | `Power` | ✅ P63/P67 |
| 地(G) | `Ground` | ✅ P63/P67（含 rot0 几何、文字中心、20 单位短线写法） |
| 模拟地(A) | `AnalogGround` | ❌ 仅枚举确认，写入/几何未实测（E26） |
| 保护地(P) | `ProtectGround` | ❌ 仅枚举确认，写入/几何未实测（E26） |

- 写法：器件引脚 → 20 单位短线（`net` 写目标网名，自动 Name `valueVisible:false` 隐藏）→ 独立符号 rot0（`Power` 朝上引脚在下；`Ground`/`AnalogGround`/`ProtectGround` 朝下引脚在上）；符号 pin 不得与器件 pin 重合（约束 11）；`Global Net Name` 与目标网名逐字一致；跨页同名靠 `Global Net Name` 全局连通，不补 Name 标签。
- 接口：`sch_PrimitiveComponent.create(type, net, x, y, rot)` / `createNetFlag(type, net, x, y, rot, visible)`（P63/P67）。
- 验收：`netMap` 该网成员集合正确 + DRC 0 + `check-coincide` 0 + 渲染目检（Ground 文字中心 `y0−25`，P67）。

> **L-077 更正（2026-12-20）**：上面“独立符号 rot0 / 20 单位短线”只是当时默认写法，不是通用规则。按 AGENTS 15（L-077 修订）：单脚—单 flag 默认**单段直线**（长度 ≥20），且 **flag 本体必须背向最后一段来线**——竖直来线时来线自下而上用 `Power rot0`/`Ground rot180`，自上而下用 `Power rot180`/`Ground rot0`，不能一律 rot0；水平来线默认 Power rot0/Ground rot0 本体与来线垂直。多脚共享符号按 AGENTS 17，详见 P86 更正。

**佐证来源**：用户截图（EasyEDA Pro 网络标识菜单 5 项）；`lceda-pro doc api --class-name ESCH_SourcePrimitiveComponentNetFlagType` 返回 4 值 `Power / Ground / AnalogGround / ProtectGround` 及朝向说明（`rotation=0` 时 Power 朝上引脚在下、三个地朝下引脚在上）；P63/P67 实测记录。存量工程（UNO R3）目前只用过 `Ground`(GND) 与原有 `Power`(+5V)，`AnalogGround`/`ProtectGround`/`VCC` 尚未在工程里建过。

**P69 · 分支 WIRE 组：多段同网 create 语义、源数据真 LINE、网格与审计口径（2026-12-19，L-058）★写入/读取坑**

**模型（`lceda-pro doc api --class-name SCH_PrimitiveWire`）**：一个 WIRE 组 = 一个连通分量（`getAll()` 一行）；组内几何是独立 LINE 记录（`lineGroup`→组 id）。端点落在线段上（端点重合 / T 接 / 端点命中中段）并入同组；正交中段十字交叉不连通。junction 不可创建，由端点度数派生。

| 场景 | 实测（UNO P1 USB 优化，`design/uno-usb-opt-fix2-p1.json` / `fix3-p1.json`） | 教训 |
|---|---|---|
| 同网再次 `create(segs, net)` 共端/同段 | 并入同 primitiveId，**同时追加同名 Name/NET → DRC `ONENETNAME`**（fix2：`+5V、+5V`、`GND、GND、GND`） | 同一连通组只有**首次** create 传 net |
| 后续段并入既有组：`create(segs)` **不传 net**（探针 `_probe_branch.js`） | 返回同组 id；`net` 参数不追加 Name（g1 有 1 个 Name，g2 省略 net 无新 Name，g3 再传 net 得 2 个） | 分支/多段共享网正确写法：首段 `create(segs,'GND')`，其余 `create(segs)`（与 `uno-route-apply` 生成器一致） |
| 组内 `getAll().line` / `getState_Line()` | **分支组（≥2 条 LINE）扁平序列化会按链式顺序重拼，出现不存在的斜线段**（例：GND 组返回 `[330,440→390,460]` 等；Power 组多出回折段）；`renderRegion` 实际画的是正确直角图 | 分支组的 line 字段**不能**做几何审计；单链组正常 |
| 真几何读取 | `sys_FileManager.getDocumentSource('<active>')`（P26：忽略 uuid）返回 JSONL：每条 `{"type":"LINE",...}||{...}|`（注意尾 `|` 需 strip），`body.startX/startY/endX/endY`（**y 取负**）及 `lineGroup`；`WIRE` 记录列出组 id；`ATTR key:'NET' parentId` 给组网名 | 分支组几何/连通以源 LINE 为准；`scripts/audit/wire-graph-audit.js` 即此实现 |
| 网格 | fix2 符号放 (136,365)/(168,340) → DRC `NETOBJECTONGRID`×4 | 所有器件/符号/线段坐标落 **5 单位网格**（10 更稳）；改布局先按 5 取整 |
| 无效写法 | 删除 netflag 后旧线 `wire.net` 变 `''`（emptyNetWires）即使重放同点新符号 | 重跑后回读 `wire.net`；必要时删线按正确 net 重建 |
| 分支组正确结构例子（终态） | VCC/C6：W1 `[905,415→955,415]` net +5V + W2 `[955,415→980,415]` 不传 net → 同组 `3abcf0303c30916b`，1 个 Name，Power@(955,415)；J1 GND：A `330,440→330,475→380,475→380,460` net GND + B `380,460→390,460` + C `390,460→390,480` → 同组 `ddfa5755c3de6511`，1 个 Name，Ground@(390,480)；wire 25 / LINE 34 / DRC 0 | — |

**验收口径**：
- 几何：`wire-graph-audit.js`（源 LINE）→ 组数/线段数、非正交、overlap/tJunction/endpoint/crossing（same/diff 全 0）、组内多 NET、引脚中段接触；旧 `wire-audit.js` 的 `overlap/tJunction/endpoint/crossing/labels/netMap` 仍有效，但在含分支组页面上 `pins.midCross` 会把分支组的伪斜线报成假阳性（L-058：8 条全在 2 个分支组），需以 graph audit 复核。改进旧脚本登记 **B-8 / E27**。
- 网络：`netMap` 对写前快照逐键 0 diff + DRC 0 + `check-coincide` ok + `blind-check` 只剩 netflag Name 的 B1 ORPHAN 伪影；渲染 `renderRegion` 目检（junction 圆点、netflag 文字不压线/线、列对齐）。
- 标签对齐：成列 x=250（y330,350）与 x=285（y370..410 等距 10）在本例 B4=0；粗框 `diffNetRectHits` 仍有 1 条遗留 GND_U2/CH_V3 误报（P67/B-6）。
- Ground rot0 文字中心 (x,y−25)；Ground rot180 文字中心 (x,y+25)（fix3 实测 attr (160,435)@锚点 (160,410)、attr (390,505)@锚点 (390,480)）。

**佐证**：`docs/log.md` L-058；`design/uno-usb-opt-fix2-p1.json`（失败：DRC6 ONENETNAME/NETOBJECTONGRID）、`design/uno-usb-opt-fix3-p1.json`（DRC0 save true）、`design/uno-usb-opt2-after-graph.json`（lines34，0 问题）、`design/uno-usb-opt2-after-audit.json`（midCross 8 假阳性 id 列表）、`design/uno-usb-opt2-after-coincide.json`、`design/snapshots/after-usb-opt2.json`、`design/shots/uno-usb-opt-after-*.png`；`doc api --class-name SCH_PrimitiveWire`。

**P70 · 本轮沉淀的复用脚本链：共享网络组 + 标签成列 + 单命令验收闸门（2026-12-19，L-059）★工具**

| 脚本 | 解决什么 | 关键参数 / 幂等 | 验证状态 |
|---|---|---|---|
| `scripts/fix/apply-netflag-groups.js` | 把「一棵导线树 + 1 个 netflag + 隐藏 Name」做成参数化写入：首段 `create([seg],net)`、后续 `create([seg])` 不传 net；预检 5 网格、树连通、flag 锚点在段端点且不与引脚重合、不与既有线接触；`remove.wires/components` 先清旧图元；回读源 `LINE` 校验线集/单 NET/Name 恰 1 条隐藏 + flag 引脚 + DRC 不增 + save | `groups[{key,net,flag{type,x,y,rot},segments}]`、`grid`、`dryRun`、`save`、`allowCrossing`；已有同线集合同网组且符号同位 → `EXISTS` | 对 P1 终态 9 组 `dryRun`：9/9 `EXISTS`，group/flag id 全对上，0 冲突（`design/uno-usb-opt-reuse-groups-dryrun.json`）；**写路径未单独实测**（复用 fix3 已验 API 序列，登记 B-9/E28） |
| `scripts/fix/align-labels.js` | 批量把导线 `Name` 标签排成列/行：只 `Attribute.modify(id,{x,y})`，不动线/器件；写后校验坐标/parent/可见性、`netMap` 0 diff、可见标签无坐标重合、DRC 不增、save | `columns[{x,y0,gap,ids}]`（自上而下）/`rows[{y,x0,gap,ids}]`（自左而右）/`targets[{id,x,y}]`；坐标落 `grid`；已在位 → `KEEP` | 对 P1 终态 3 列 12 个标签 `dryRun`：12/12 `KEEP`（`design/uno-usb-opt-reuse-align-dryrun.json`）；写路径未单独实测（同 E28） |
| `scripts/audit/round-accept.py` | 一轮改动离线验收闸门：读 `--pre/--post/--audit/--graph/--coincide`，转调 `blind-check.py`，一次判 PASS/FAIL 并落 `--out` JSON；检查 netMap 逐键、DRC≤max、wire-audit 几何/差对短路/labels/网表一致、graph 真几何+直线数对账、coincide、盲检 B2~B5=0；B1 仅当父级是**现存器件**（netflag Name 伪影）放行计数，陈旧残留判 FAIL；粗框命中与旧 midCross 只作 WARN | 退出码 0=PASS / 1=FAIL；`--allow-net-diff N`（默认 0）、`--max-drc`、`--b1-fail`、`--skip-blind`；渲染目检不在脚本内，报告里写明需另跑 `render_page.py` | 用 P1 终态既有产物跑通：**verdict PASS**（14 项 PASS、2 WARN、0 issues；`design/uno-usb-opt2-accept.json`） |

**组合范式（新改动固定五步）**：`snapshot pre` → `apply-netflag-groups.js`（先 dryRun 再写）→ `align-labels.js`（先 dryRun 再写）→ `snapshot post + wire-audit + wire-graph-audit + check-coincide` → `round-accept.py` + `render_page.py` 目检。与 AGENTS 硬约束 14/15/16/17 一一对应；每一步的判据都先看 `dryRun`/`verdict`，再谈「完成」。

**判读要点**：① `apply-netflag-groups.js` 的 `segments` 顺序无关，脚本自动按共享端点排连通序；不连通（T 接未拆段）直接 `BAD_GROUP`；② 幂等判定靠源 `LINE` 集合 + 同位置同朝向符号，不靠 `getAll().line`；③ `round-accept.py` 里旧 `pins.midCross` 只记 WARN、`--graph` 缺失判 FAIL（分支组页面必须以真 LINE 为准）；④ 新脚本写路径首次使用须走完整验收，当前仅 dryRun 验证（E28）。

---

**P71 · USB-C 16P 接口簇特化布线范式（2026-12-19，L-058/L-059）★方法 ★规范**

> 全文与参数表见 `docs/usb-interface-wiring.md`（含引脚→网络表、坐标、复用流程、坑清单）；规范条款见 AGENTS 硬约束 11/14/15/16/17。

| 维度 | USB-C 簇专属做法 | 依据 / 判据 |
|---|---|---|
| 引脚分配 | 16P：DP1/DP2 同网 `USB_DP`、DN1/DN2 同网 `USB_DN`、CC1/CC2 各自独立、VBUS 两脚 `+5V`、**上壳 GND（1/4/A1B12）与下壳 GND（2/3/B1A12）同为 `GND`**、SBU1/2 NC | J1 pinName 表（L-058）；**L-060 更正**：旧记「按设计分 `GND`/`USB_GND` 两网」系误读，已全部并入 `GND` 并换 `Ground` 符号 |
| 电阻对齐 | 按连接器脚所在 y 行摆：R1 22Ω↔DP1 y390、R2 22Ω↔DN1 y380、R3 5.1k↔CC1 y410、R4 5.1k↔CC2 y350；rot180 pin1 朝连接器；**同网第二焊盘（DP2/DN2）用同名导线并入，不摆第二颗电阻**。**旋转提醒**：以上朝向/对齐/文字偏移以 rot180 为例，符号旋 0/90/270 或换封装时须按实际旋转重取坐标 | R1@(120,390)、R2@(200,380)、R3@(200,410)、R4@(200,350)；漏 stub 会 `CHECKFLOATPIN`（P66）；旋转说明见 `usb-interface-wiring.md` §二 规则 5（L-060） |
| 电源/地共享 | 去耦/滤波电容必须**导线直连**目标电源引脚并共享 1 个 Power（C6.1—U2.16 组 + `Power +5V`@955,415）；J1 上壳三脚连树共享 1 个 `Ground` rot180@(390,480)；**下壳：pin2/pin3 钩形组共享 `Ground` rot0@(345,290)（组 `9086a4f28fcb36d4`），B1A12 独立 `Ground` rot0@(220,330)（组 `5d3a0b6a1409f338`）**；CC 下拉各自短线接独立 Ground；同网其他位置可各放符号靠 Global Net Name 连通 | 硬约束 15/17；VCC 组 `3abcf0303c30916b`、上壳 GND 组 `ddfa5755c3de6511`（L-058）；下壳两组（L-060） |
| 标签列 | J1 左列 x=285：USB_DP 370/USB_DN 380/USB_DP 390/USB_DN 400/CC1 410（等距 10）；短列 x=250：`CC2` 350（原 USB_GND 330 已移除，L-060）；U2 侧 x=785：UD_N 365/UD_P 375/CH_V3 385/D1 395/D0 405（等距 10） | 硬约束 14；`align-labels.js` dryRun 12/12 KEEP（`design/uno-usb-opt-reuse-align-dryrun.json`）；B4=0（L-060 后仍 0） |
| 文字避让 | R1.Name (103,372)、R2.Name (190,364)、R4.Name (190,333)、U2/C1/C6 文字随移；GND rot180 文字在 y+25（R3 160,435；J1 上壳 390,505），GND rot0 文字在 y−25（下壳 (220,305)/(345,265)），不夹在两信号线间 | 渲染目检 + 坐标；文字重叠不进 DRC |
| 固定坑 | 窄间距下电阻文字压线；粗框 `diffNetRectHit` 1 条为 GND_U2/CH_V3 误报；盲检 B1 11 条为 netflag Name 伪影；分支组旧 `midCross` 假阳性 | P67/P69/B-6/B-8；L-060 后 B1 11 条（9→11，新增 2 个 Ground）；`round-accept.py` 已分类处理 |

**判读要点**：① 先按「脚所在 y 行」对齐，不是按元件编号顺序；② 同名第二焊盘只并网不加件；③ 电容与 VCC、多 GND 脚靠实线树 + 共享符号，不靠贴标签凑网络；④ 列对齐只挪 Name 属性（零网表风险），重画线后必须重取标签 id；⑤ 旋转符号后引脚/文字偏移随旋转变，模板数字不可照搬。

**佐证**：`docs/usb-interface-wiring.md`；`design/snapshots/after-usbgnd-merge.json`（L-060 终态）；`design/uno-usbgnd-merge-apply-p1.json`；`design/uno-usbgnd-merge-after-{audit,coincide,graph}.json`；`design/uno-usbgnd-merge-accept.json`（PASS）；`design/snapshots/after-usb-opt2.json`；`design/uno-usb-opt2-after-{audit,coincide,graph}.json`；`design/uno-usb-opt2-accept.json`（PASS）；`design/uno-usb-opt-reuse-{groups,align}-dryrun.json`；`design/shots/uno-usb-opt-after-*.png`、`design/shots/uno-usbgnd-merge-after-*.png`；`docs/log.md` L-058 / L-059 / L-060。

---

**P72 · 网络归类误读更正：误建独立网并回主网（UNO R3 P1 `USB_GND`→`GND`，2026-12-19，L-060）★写入实测**

| 步 | 做法 | 实测结果 / 判据 |
|---|---|---|
| ① 认错定范围 | 用户指出文档中「下侧壳地独立成网 `USB_GND`」是 AI 误读：上下壳地都是 `GND`；旧网导线 2 根（`5a96885655df089e` B1A12 横线、`8d3cfbf5c6e0cd81` pin2/3 钩形线）与 2 个可见 `USB_GND` Name 标签 | 读 `docs/usb-interface-wiring.md` 与 P1 当前源 LINE；写前 `snapshot.js` 基线 `design/snapshots/pre-usbgnd-merge.json`（25 wire / 39 net / 137 连接 / DRC 0） |
| ② 目标组设计 | 保留原导线几何不变，改网名并换符号：B1A12 `Ground` rot0@(220,330)（文字 220,305）；pin2/3 钩形组 `Ground` rot0@(345,290)（文字 345,265）；`apply-netflag-groups.js` 用 `remove.wires` 列旧 2 根，再按同几何重建 2 组 `net:"GND"` | `dryRun:true` → `CREATE_GROUP`×2、0 错误；`dryRun:false` → `ok true / errors [] / 回读 wireOk+flagPinOk true / DRC 0 / save true`，`design/uno-usbgnd-merge-apply-p1.json` |
| ③ 验收差异须显式声明 | 预期 netMap 变化不是 0 diff：`GND` +`J1.2/J1.3/J1.B1A12`（26→29）、`USB_GND` 删除、net 39→38、conn 137 不变、其余 37 网不变 | `round-accept.py --allow-net-diff 2` → **PASS**（14 项通过、3 WARN：粗框 1/旧 midCross 16/B1 伪影 11；`design/uno-usbgnd-merge-accept.json`）；`check-coincide` ok（pin 55/label 36/0 重合）；`wire-graph-audit` 真几何全 0、midContacts 0、wire 25/line 34 |
| ④ 渲染目检 | 看新 Ground 符号/文字与邻近电阻文字、CC2/导线间距 | `render_page.py`：`design/shots/uno-usbgnd-merge-after-{top,left,full}.png` 无压字/压线；旧 `USB_GND` 标签消失；下壳两处 GND 符号清晰 |
| ⑤ 工具坑（本次新发现） | CLI 调用默认激活页可能不是目标页：直接跑 `snapshot.js` 曾采到「电源与复位指示」（13 wire / 11 comp） | 已给 `snapshot.js` / `wire-audit.js` / `check-coincide.js` / `wire-graph-audit.js` 增加可选 `--args '{"pageUuid":"...","projectId":"..."}'` 先激活目标页；重采 P1 基线 25 wire 正确 |


---

**P73 · 布线模板的相对坐标写法（换工程复用，2026-12-19 L-061 改版）★规范**

| 项 | 规则 |
|---|---|
| 锚点 | 每类模板指定基准器件锚点（`comps[].x/y`）：USB-C 连接器 J1 (360,380)、CH340C U2 (860,380)（本工程实测） |
| 换算 | `Δx = 绝对x − 锚点x`，`Δy = 绝对y − 锚点y`；换工程先量本工程对应器件锚点 `(ax,ay)`，`新x = ax + Δx`、`新y = ay + Δy`，两端取整到 5 栅格 |
| 表格写法 | 每格同时保留「绝对 / (Δ dx,dy)」；导线路径写成 `x1,y1→x2,y2（Δ）`；列 x 给公式（如主列 `J1.x−75`，y 从 `J1.y−10` 每 10 一格） |
| 失效条件 | Δ 仅在**同型号符号/同封装引脚几何**下成立；换符号、换封装或器件旋转（0/90/270）后引脚落点、设计ator/Name 文字偏移都会变，必须按本工程实测引脚重算并渲染核对（`docs/usb-interface-wiring.md` §〇、§二 规则 5） |
| 示例 | J1.A6 绝对 (330,390) ↔ Δ(−30,+10)；若新工程 J1 锚点 (200,300)，则 A6 = (170,310) |

**佐证**：`docs/usb-interface-wiring.md`（§〇 换算公式+失效条件、§一~§五 双格式坐标、§七 坑「换工程照抄绝对坐标」）；`docs/log.md` L-061。

---

**P74 · 整组一次 `create(完整折线, net)` 写法 + invoke 超时并发坑（2026-12-19 L-061，P2 U3 簇）★写入实测**

| 步 | 做法 | 实测结果 / 判据 |
|---|---|---|
| ① 设计 3 组（P2 `0603b73e03590200` c3：U3 AMS1117 + D1 + C7） | `+3V3`：U3.2—C7.1—U3.4（7 段，`Power` rot0@225,460）；`+5V`：D1.2—U3.3（5 段，`Power` rot0@185,400）；`GND`：U3.1—C7.2（5 段，`Ground` rot0@45,270）。全部坐标 5 栅格、走线避开器件/标签/异网线 | 写前 `design/snapshots/pre-u3-opt.json`（wire13/seg99/comp11/label22/net38/conn137/DRC0）；dryRun 3 组 `CREATE_GROUP` |
| ② `apply-netflag-groups.js` 真写（失败留证） | 单次 invoke（`--timeout` 预算 240s）逐段 `create` + 多段 sleep，3 组共 ~40 段 | `REQUEST_TIMEOUT ... code may still be running in the render`（仅错误信封 `design/uno-u3-opt-apply-p2.json`）；**后台脚本继续执行**写出 3 根残线（+3V3 完整、+5V 仅首段、GND 空网 4 段）+ DRC 2 warn |
| ③ 超时后并发事故 | 立刻运行自写恢复脚本 `uno-u3-opt-apply-p2.js`（一次 create 整折线），旧后台脚本同时仍在写 | +5V/GND 被拆组并叠加 NAME → DRC 1 ONENETNAME；旧锚点符号 `+5V@140,400`、`GND@120,270` 残留 → 不能当成功 |
| ④ 终态重建 `uno-u3-opt-fix2-p2.js` | 删 2 旧符号 + 2 被拆线 → 每组**一次** `create(完整 segs 数组, net)` → `createNetFlag` → `attribute.modify(...,{valueVisible:false})` 隐藏 Name → DRC/save | `design/uno-u3-opt-fix2-p2.json`：`ok true/err None/totalMs 62784`；deleted 5776ms / createdWires 57782ms / verified 57936ms `okAll true` / drcN 0 / saved 62784；comp 14、wires 13（保留 10 + 3 新） |
| ⑤ 验收 | `snapshot.js` + `wire-audit.js` + `wire-graph-audit.js` + `check-coincide.js`（带 pageUuid/projectId）→ `round-accept.py` → `render_page.py` | `after-u3-opt.json`：wire13/seg93/comp14/label22/net38/conn137/DRC0；netMap 对 pre **0 diff**（38/137）；graph 全 0 / lines53 / pins27 mid0；coincide ok（pin27/label16）；blind B1 3 条 netflag Name 伪影、B3 1 条存量 c4 `GND@440,420 vs RESET@395,420`（pre 已有）；gate **FAIL** 仅因该存量 CLASH（15 PASS/2 WARN/1 FAIL，非 U3 引入，登记 B-11/E30）；渲染 3 张目检无压字/压线 |

**判读要点**：① 多段折线（含分支树）优先**一次** `create(整条 segs, net)`：只有 1 个 Name、无逐段叠加，且比逐段 create 快很多；② 调用 `lceda-pro invoke` 返回 `REQUEST_TIMEOUT` 不代表后台已停，**先用只读探针确认当前 wires/flags/DRC 状态**，确认没有写入再动手，否则并发会拆组叠 Name；③ `apply-netflag-groups.js` 当前实现是逐段 create + sleep，活页写 3 组就可能超过 240s，新改动先用小步或自写整折线脚本（E29 待改）；④ 新写线若有旧标签压线/乱绕，先删旧线让旧 Name 随线消失，再在线上重建 netflag；⑤ 渲染确认 +5V/GND/+3V3 符号文字不压线（Power rot0 文字 y+10、Ground rot0 文字 y−25）。

**佐证**：`design/uno-u3-opt-apply-p2.json`（超时信封）、`design/uno-u3-opt-fix2-p2.json`（终态）、`design/snapshots/pre-u3-opt.json`、`design/snapshots/after-u3-opt.json`、`design/uno-u3-opt-after-{audit,graph,coincide}.json`、`design/uno-u3-opt-accept.json`、`design/shots/uno-u3-opt-after-{cluster3,closeup,full}.png`；`docs/log.md` L-061；`docs/execution-plan.md` §12/E29/E30。

---

**P75 · 电源网络符号化（VIN）+ GND 就近/同侧符号 + 滤波电容竖直摆放（2026-12-19 L-062，P2 U3 簇二轮）★规范 ★写入实测**

| 步 | 做法 | 实测结果 / 判据 |
|---|---|---|
| ① 规范修订（AGENTS 15/17/18） | ① 电源类网络统一 `Power` 符号（含 `VIN` 中间母线）；② 地类 `Ground` 改**就近/同侧**：同侧/就近接点小树共享 1 个地符号，不同侧/远处各自独立符号靠 Global Net Name 连通，不得长绕线硬串（J1 上/下壳、U3.1 vs C7.2）；③ 滤波/去耦电容竖直（rot90/270，电源朝上、地朝下就近 Ground），电阻横向 | 写入 `AGENTS.md` §四 15/17/18、`docs/usb-interface-wiring.md` 头注/§三 规则5/§五 朝向规范/§七 坑、playbook P75 |
| ② 原理图（`scripts/build/uno-u3-opt3-p2.js` → `design/uno-u3-opt3-p2.json`） | 删旧 4 线（+3V3/+5V/GND/VIN stub）+ 旧 3 netflag → `modify(C7,{x:150,y:300,rotation:270})` → 5 组整折线各一次 `create(segs, net)` → 5 个 netflag → 隐藏 5 组自动 Name → DRC/save | `ok true/err None/totalMs 39267`；DRC 0、save true；before 13 wire/14 comp → after 14 wire/16 comp |
| ③ C7 竖直 | rot270：pin1(150,320) rot90（上，接 +3V3）、pin2(150,280) rot270（下，就近 Ground）；Designator 自动到 (165,300) | 探针 `c7Pins` 与写后一致；渲染 `C7` 文字在右不压线 |
| ④ VIN 符号化 | D1.1(130,370) → 20 单位短线 `[130,370→110,370]` net `VIN` + `Power` rot0 @(110,370)（Name 可见 (110,380)，短线自动 Name 隐藏） | 组 `d8e795e77b8c39c0` / flag `daa84324f29b543e`；netMap `VIN=[D1.1,J2.8]` 不变 |
| ⑤ GND 就近拆分 | U3.1(100,470)→`Ground`@(45,470)（组 `1b26b9c10a3f7fae`/flag `e52faa79d76f63ec`，文字 (45,445)）；C7.2(150,280)→`Ground`@(150,260)（组 `bac56074a06e3c78`/flag `6353e3c57a0ac9e8`，文字 (150,235)）；两者不共享 | 无长绕线；GND 网 29 脚仍不变（netMap 0 diff） |
| ⑥ +3V3/+5V | +3V3：U3.2(100,460)→(60,460)→(60,340)→(150,340)→(150,320) C7.1→(225,320)→(225,460)→U3.4(210,460)，`Power`@(225,460)（组 `d7f18ba0488c4f3a`/flag `8ba81ca545be3d7c`）；+5V 保持 D1.2—U3.3 5 段，`Power`@(185,400)（组 `2e881f988cd86100`/flag `b002c549cbe1c707`） | 7 段链在 C7.1 处经过 pin 端点成 T 圆点；无交叉/无压字 |
| ⑦ 验收 | `after-u3-opt2.json` 14 wire / seg 86 / comp 16 / label 23 / **net 38 / conn 137 / DRC 0**；netMap 对 `pre-u3-opt2` 逐键 **0 diff**；graph 14 wires/lines 50/全 0/pins 29 endpoint29 mid0；coincide ok pin29/label19；audit labels 5 dangling 0 rectHitDiff 0；blind B1 5（netflag Name 伪影）+ B3 1 条存量 c4（GND/RESET）；gate **FAIL 仍仅该存量**（15 PASS/2 WARN/1 FAIL；`design/uno-u3-opt2-accept.json`）；渲染 `design/shots/uno-u3-opt2-after-{closeup,cluster3,full}.png` 目检：U3.1 左就近 GND、C7 竖直底部就近 GND、VIN/±power 符号文字均不压线 | 写入脚本 `scripts/build/uno-u3-opt3-p2.js` |

**判读要点**：① 电源网（含 VIN）一律 `Power` 符号：引脚 → 20 单位短线 → 符号锚点；短线 net 写网名、自动 Name 隐藏，符号 Name 可见（Power rot0 文字中心 `y+10`，Ground rot0 `y−25`）。② GND 不再追求整簇一个符号：同侧小树共享、异侧/远处各自独立（`Ground` 符号互相靠 Global Net Name 连通）；避免长绕线。③ 旋转电容 `modify(id,{x,y,rotation:270})` 后引脚/Designator 自动重排，必须回读实际引脚再定线；滤波电容竖放、电阻横放。④ 整折线一次 `create(segs, net)`（链状，线经过引脚/拐点都行）写完后仍须隐藏导线自动 Name、别动符号 Name。

> **L-077 更正**：本表③“pin1(150,320) rot90（上）/pin2(150,280) rot270（下）”的括注是旧稿笔误，以坐标为准：该库 `pin1=(-20,0)`，`rot270` 后 pin1 在上（`(150,320)`，y 更大）、pin2 在下（`(150,280)`）；`rot90` 相反（pin1 在下）。判读要点①“20 单位短线 rot0”与④“折线”是当时写法：现按 AGENTS 15/17，单脚—单 flag 默认单段直线、flag 本体背向最后一段来线，折线须有多脚树/避障/共用母线等理由；见 P86 更正。

**佐证**：`design/uno-u3-opt3-p2.json`、`design/snapshots/{pre,after}-u3-opt2.json`、`design/uno-u3-opt2-after-{audit,graph,coincide}.json`、`design/uno-u3-opt2-accept.json`、`design/shots/uno-u3-opt2-after-{closeup,cluster3,full}.png`；`AGENTS.md` 15/17/18；`docs/usb-interface-wiring.md`；`docs/log.md` L-062；E31/B-12。


---

**P76 · 生成期断言（preflight）清单：把硬约束 11/12/14~18 写成落盘前断言（2026-12-19 L-064；源头：开源 skill `b02_build.js` 的 5 栅格断言）★方法**

| # | 断言 | 对应约束 | 判定式（坐标/字段） | 违例后果（实测/已知） |
|---|---|---|---|---|
| ① | 5 栅格 | 16 | 器件/符号/线段端点 `x%5==0 && y%5==0` | `NETOBJECTONGRID`；开源 skill b01 被 `seg()` 断言报出 `off-grid seg 72,525`（b02 修正为 75 起，errors=[]） |
| ② | 正交非零 | 16 | 每段 `x1==x2` 或 `y1==y2`、长度 >0、无重复段 | 斜线/零长段 → 真几何异常、源 LINE 校验失败 |
| ③ | 组语义 | 16 | 每组首段带 `net`、并入段不传 `net`；一棵树恰 1 条隐藏 Name（`valueVisible=false`） | 同网二次传 net → DRC `ONENETNAME`（P69） |
| ④ | 冲突 | 16 | 新线端点/线段不得与既有导线端点重合或接触 | 静默并入旧组、叠加 Name；替换必须先 `remove`（L-061 并发事故） |
| ⑤ | 重合 | 11 | 任意两引脚、任意两标签不得 `Δx=0 且 Δy=0`（共行/共列允许） | 叠字/复活；`check-coincide.js` pin/label 非空即违例 |
| ⑥ | 符号 | 15/17 | netflag 类型/rot 枚举、文字偏移符合（Power rot0 文字 `y+10`、Ground rot0 `y−25`、rot180 `y+25`）、符号 pin 不压器件引脚；**本体背向最后一段来线**：竖直来线通过条件 `sign(ay−Py)==sign(bodyDir.y)`（等价 `sign(Py−ay)==−sign(bodyDir.y)`；压线/同侧违例 `sign(Py−ay)==sign(bodyDir.y)`，即 `P` 与本体同侧）（bodyDir：Power rot0 +1/rot180 −1；Ground rot0 −1/rot180 +1），同组任一段不得伸入本体半平面（L-077） | 文字压线/压器件；符号 pin 与引脚重合（约束 11）；旧版不查本体-来线，L-077 审查 30 个 flag 中 12 个同侧压线仍 DRC 0 放行 |
| ⑦ | 朝向 | 18 | 滤波/去耦电容竖直（两 world pin 同 `x`）、电阻/二极管横向（新画/重画适用）；**极性另按 world pin 与网络判**（见⑪）：非地端在上、GND 在下 | 旧版只判 `rot∈{90,270}`，放行 ESP32-C3 7/7 电容 rot90 颠倒；存量不追溯（E31），重画簇按新规范 |
| ⑧ | 标签成列 | 14 | 同列 `x` 相同、`y` 间距 10、落 5 栅格 | `blind-check.py` B4 `COLUMN_IRREGULAR` |
| ⑨ | 不越框 | 12 | 器件/导线/标签落所属分区框内并留边距 | 视觉压框、跨簇；渲染目检不通过 |
| ⑩ | 直连优先（L-077） | 15/17 | WIRE 组恰含 1 个器件引脚 + 1 个 netflag 时 `segments.length==1`、正交、与引脚同 `x` 或同 `y`、端点=引脚 world 与 flag anchor、长度 ≥20 | 旧版无此断言，ESP32-C3 有 10 个“单引脚→单 netflag”组加无功能折线（+4 组冗余双引脚组，共 14 个简化机会） |
| ⑪ | 电容极性（L-077） | 18 | 去耦/滤波电容一端接 GND 类网络时两 world pin 同 `x`，非地端 `y >` GND 端 `y`，GND 符号在电容下方；非地端优先与电源轨同高直连、本体在轨下方（L-070）；本库 `pin1=(-20,0)` 非地端=pin1 须 `rot270`（`rot90` 即颠倒） | 只改 rot 不改锚点会对调 pin1/pin2 网络；L-077 审查 C1–C7 全部 rot90 → pin1(+5V/+3V3/EN) 在下、GND 在上 |
| ⑫ | 内部短接 canonical+NC（L-077） | 17 | `internalConnectedPins` 每组至多一个成员在 `nets[]`；入网组的余脚在 `ncPins` 且落盘 `setNoConnect` 回读 `noConnected`；NC 不入网/不作导线端点；同组两脚不得同网或同 WIRE 组 | 旧 schema/生成器无 NC 字段，四脚按键 4 个内部短接脚被外部并线（101 连接含 4 个重复内部连接）；expected 自证循环 |
| ⑬ | 折线理由（L-077） | 15 | 任何 `segments.length>1` 的 WIRE 组须在 `wires[].note`/审查清单给出允许条件 ①~④ 及障碍/拓扑证据；单脚—单 flag 无理由折线一律失败 | 仅写“对齐/美观/躲字”不算理由；标签成列只约束信号 Name 标签，不约束 netflag |
| ⑭ | 验收口径（L-077） | 19 | DRC 0 + `netMap` 与 expected 一致 + `round-accept` PASS 不等于合格；须同时过 ⑥⑦⑩~⑬ 与渲染目检；expected 按 canonical 生成 | L-076 终态四页 DRC 0/netMap 一致/gate PASS，但 L-077 审查仍读出 12 flag 压线、7/7 电容颠倒、10 处折线、4 个冗余内部连接 |

**写法约定**：断言失败写入 `errors[]`（含坐标与规则号）并 `return`，不 `create`、不 `save`；`invoke` 返回 `ok:true` 不代表通过——必须 `errors.length===0` 且回读校验（源 LINE 段数 / 网名 / Name 数 / DRC / `save()` 返回值）一致。现状：共享断言模块已于 L-069 抽出（`scripts/lib/preflight.js`，E32 完成）；**L-077 新增的 ⑥⑦⑩~⑭ 属 2026-12-20 规范修订，对应 preflight/schema/生成器整改另行验收，未落地前不得宣称已有这些断言**（旧 preflight 只查 rot 枚举，曾放行 7/7 电容颠倒与 12 个 flag 压线）。

**佐证**：`experiments/openskill-unor3/scripts/b02_build.js`（`seg()` 内 5 栅格断言；b01→b02 修正记录见其 `REPORT.md`）；`scripts/build/uno-u3-opt3-p2.js`；`AGENTS.md` §四 19；`docs/log.md` L-064。

---

**P77 · 整图/整簇生成器优先于增量补丁（2026-12-19 L-064；对比开源 skill 一遍成型 vs 本轮逐簇重画）★方法**

| 维度 | 整图/整簇生成器（推荐：从零、整簇重画、模块实例化） | 增量补丁（仅限零网表小改） |
|---|---|---|
| 结构 | 单脚本：器件表 → 线段表 → 符号表 → 端口表 → 属性表；开头清理本簇旧物，整折线一次 `create(segs, net)`，内置约束 19 断言，结尾回读 + DRC + save | `remove`/`modify` 单点操作 + 写前 `snapshot.js` 基线 |
| 重跑语义 | 幂等：出错整脚本重跑（v1→b02 只改 1 处 off-grid，像素差 2.08%） | 不可重跑，易与残留旧物冲突 |
| 验收 | `errors=[]` + netMap 对写前快照逐键 0 diff（或预期迁移）+ `round-accept` PASS + 渲染目检 | 必须 `snapshot.js` 基线 + netMap 逐键 diff + `round-accept` |
| 实测 | 开源 skill `b02_build.js`：31 器件 / 155 段 / 20 flag / 61 port / 62 属性一次生成；本仓库 `uno-u3-opt3-p2.js`：删旧 4 线 → 5 组整折线各一次 create + netflag（ok true / DRC 0 / save true） | `scripts/fix/move-netlabel.js`、`apply-netflag-groups.js`（后者逐段写易超时，归 E29） |
| 适用 | 空白页、整簇重画（E30 c4/c5）、模块实例化 | 只挪标签、改文字、单根线替换 |

**判读要点**：整簇重画不是「推倒重来不管网表」——生成器必须保证 `netMap` 与写前逐键等价（只换几何不改电气）或按预期迁移；`errors[]` 为空 + 回读一致 + `round-accept` PASS 才叫完成。整图生成器的规范数值来自硬约束 12/14~19，生成期断言即 P76 清单。

**佐证**：`experiments/openskill-unor3/scripts/b02_build.js` 与 `REPORT.md`（v1/b02 对比表）；`scripts/build/uno-u3-opt3-p2.js`、`design/uno-u3-opt3-p2.json`；`AGENTS.md` §四 20；`docs/log.md` L-064。

---

**P78 · 在线工程批量本地备份（2026-12-19 L-067）★方法**

- `lceda-pro mode query` 返回 ONLINE；`session list` 确认在线客户端会话后，只调用 `sys_FileManager.getProjectFileByProjectUuid(uuid, friendlyName)` 读云端工程文件。返回为 Blob（本轮 6 个均有数值 `size`），再用 `sys_FileSystem.saveFileToFileSystem(dest, new File([blob], name))` 写本地；**整个过程没有调用保存/删除/移动工程接口**。
- 文件夹归属：团队 `5dfafee35c5745c38792b26fb6191e2f` 的 `getAllProjectsUuid(teamUuid, folderUuid)` 返回成员；`getProjectInfo.folderUuid` 不能作为唯一依据（本轮为空）。盘点得 29 工程、7 文件夹；只导出仓库明确引用的 6 个（3 个 USB 拓展坞、2 个 UNO R3、1 个 K230D 参考），其余 23 个不打包。
- CLI 调用：`lceda-pro invoke --session <sid> --timeout 300000 --code-file scripts/backup/export-cloud-projects.js` 返回 `ok:true, savedCount:6, failedCount:0`；**`ok:true` 不是成功判据**，还须逐行 `savedOk === true`、`originalBytes === 本地字节数`，ZIP `testzip() is None`、`project2.json` 标题匹配、含 `.epru`。完整证据 `design/cloud-backups/20261219-201640/manifest.json`（含 SHA-256），人看 `README.md`。
- 时间戳目录名不要写 `toISOString().replace(/[-:T]/g,'').slice(0,15)`：会把毫秒前的点留下成尾点目录（本轮 EDA 确实生成；普通路径 `Test-Path` false，Python `\\?\` 可读）。改 `slice(0,14)`；搬移后清理本轮缓存。
- 本机 Windows PowerShell `--args '<合法 JSON>'` 调 `lceda-pro.exe` 连续 3 次 `INVALID_ARGS: --args is not valid JSON`；**改用 Python `subprocess.run([... '--args', json.dumps({"teamUuid":"..."})])` 实测成功（`list-projects.js` 返回 `projects=29/folders=7`）**，CLI `--args` 本身可用；坑在 PowerShell 到原生 exe 的传参路径（建议用 Python 参数数组）。未打开工程时无参 `list-projects.js` 返回 0 工程/0 文件夹，须显式传团队。
- **边界**：本地 `.epro2` 是只读下载的备份，不是已导入的活动工程，不自动同步或替换当前工程。2026-12-19 在线验收：6 包 / 11,187,046 B，全部 CRC 通过；恢复流程本轮未做。

**佐证**：`design/cloud-backups/20261219-201640/{README.md,manifest.json}`；`scripts/backup/export-cloud-projects.js`；`scripts/audit/list-projects.js`；`docs/log.md` L-067。

---

**P79 · HALF_OFFLINE 本地 `.eprj3` 导入与迁移基线（2026-12-19，L-068）★本地模式★导入**

- **导入前确认**：`mode query` 返回 `HALF_OFFLINE`；`doctor` 的 `connected:true`；本机用户窗口会话可用。`getEdaPath()` 返回 `C:\Users\liunian\OneDrive\文档\LCEDA-Pro`。`readFileFromFileSystem` 受 EDA 目录限制（P27）：先把 `.epro2` 暂存到 `getEdaPath()\wb-backups\`，再在 JS 中读取 `File`。
- **导入调用（实际成功）**：`sys_FileManager.importProjectByProjectFile(file, 'EasyEDA Pro', {importOption:'ImportDocument'}, {operation:'Offline Client Local Path', folderPath:'D:\\666WorkSpace\\LCEDA_WorkSpace\\UNO-R3-local'})`。返回 `itemType:'Project'`、`friendlyName:'Arduino UNO R3 最小系统板 · 原理图'`、**本地 UUID `0fe460a73ae2be7d0ed879ec539371010c3682b490a3a44bfbf89568915cd49b`**（本地绝对路径的 SHA-256，不是云端 `50890104…`）；耗时 4104 ms，`sourceBytes=1365286`，`sourceFileName` 是暂存绝对路径。脚本 `scripts/backup/import-cloud-backup-to-local.js`；导入后在 EDA 会话中 `dmt_Project.openProject(localUuid)` 返回 true。
- **导入落盘目录**：`D:\666WorkSpace\LCEDA_WorkSpace\UNO-R3-local\Arduino UNO R3 最小系统板 · 原理图`，含同名 `.eprj3` 索引、`sch/Schematic1/{USB输入与串口,电源与复位指示,主控晶振排针,项目明细表}.esch2`、`pcb/PCB1.epcb2` 等。**目录里有 11 个 `.esch2`、2 个 `.ecfg`**（多出 `MAIN_USB_1/_2`、`P1/P2/P3`、`电源与复位指示_1/_2` 等非活动文件）；`getCurrentProjectInfo()` 的活动树 `Board1/Schematic1` 只有 4 页：P1 `1ea7…`、P2 `0603…`、P3 `602c…`、P4 `0fd3…`（P4 `showTitleBlock=true`，其余 false）。**本地做文件解析/体检时先按 `.eprj3` profile 或工程树筛活动页，禁止递归扫描目录全量。**
- **本地基线（`snapshot.js`，均显式传本地 projectId + pageUuid）**：P1 25 wire / 43 API seg / 20 comp / 32 label / 38 net / 137 conn；P2 14 / 86 / 16 / 23 / 38 / 137；P3 79 / 79 / 13 / 91 / 38 / 137；P4 0 / 0 / 1 / 0 / 38 / 137。证据 `design/local-migration/baseline-P{1..4}.json`、`summary.json`、`README.md`。
- **等价性对比**：P1 与导入前云端 `design/snapshots/after-usbgnd-merge.json` 的 netMap 相等，wire ID/每段几何、label ID+parent、comp ID 集合全等；P2 与 `after-u3-opt2.json` 同上全等；P3/P4 netMap 亦等于云端 after-u3-opt2。即导入保留活动页电气与几何，只是 project UUID 改为本地标识。
- **本地 DRC 新差异（只登记，未修）**：本地 4 页 `sch_Drc.check(true,false,true)` 均返回 1 条 `warn/ATTRMATCHCODE`，涉及 P1 C6 `36b1359f3c7c1c69` 与 P2 C7 `e4964c59dd2c8054`；官方说明为器件标准化（属性与供应商编号不匹配）。导入前后 attrs 均见 `Supplier Part=C2922480` / `Manufacturer Part=CL21A106KAYNNNE`，不是导入写坏；旧云端按页快照 DRC 0。根因与标准化处置未验证 → B-14/E34。**后续本地验收用本地基线做条目集合 diff；若仍要求 DRC 0，必须先单独处理该项。**
- **边界**：本轮是导入副本，不改云端工程、不覆盖旧备份；`dmt_Project.getCurrentProjectInfo()` 活动树还有 `PCB1`（空）和 `Panel 主控与晶振排针`，未改动。临时暂存从 EDA 目录删除；证据保留 `design/local-migration/`。

**佐证**：`design/local-migration/{import-uno-r3-local,open-local-project,baseline-P1,baseline-P2,baseline-P3,baseline-P4,drc-detail,c6c7-attrs,summary}.json`、`design/local-migration/README.md`；`scripts/backup/import-cloud-backup-to-local.js`；`docs/log.md` L-068。

---

**P80 · 本地 HALF_OFFLINE 整簇重画经验（E30/E31，2026-12-19 L-069）★避坑★本地绘制**

- **运行中的本地 UUID 随路径变化**：P0 后工程目录被移动到 `LCEDA_WorkSpace` 根下，`dmt_Project.getCurrentProjectInfo().uuid` 从 `0fe460a7…` 变为 `06510fed…`（本地 UUID = 绝对路径 SHA-256）；活动页 UUID 不变。脚本/快照须每次从当前项目读 PID，不沿用旧快照里的 projectId。
- **`createNetFlag(type,net,x,y,rot,false)` 对 Ground 的 Name 默认不可见**：本轮新 Ground `nameAttrs.vis=false`，Power 仍是 true；需要显式 `sch_PrimitiveAttribute.modify(nameId,{valueVisible:true})` 才显示 `GND` 文本。此时坐标保持自动 `y0−25`（例 (440,385)/(870,595)/(1100,425)）。改后再回读、重渲染。
- **自动网络标签 = 第一段中点，不等于“对齐”**：E31 的新 CH_V3 首段 815→735 中点是 775，原来 U2 左列 UD_N365/UD_P375/CH_V3 385/D1 395/D0 405 都 x=785；生成后 blind B4 `COLUMN_IRREGULAR`（gaps 10,20,10）1 条。将 CH_V3 Name 平挪到 (785,385)（仍在 wire 上）→ B4 0、gate PASS。E30 的 RESET auto 400,460，改为与 DTR 同排 y=590（RESET 380,590；DTR 450,590）。
- **旋转后器件文字会自动挪位，可能压线**：C1 rot270 在 x=735 时自动 Designator/Name 到 (750,365)/(750,355)，与 UD_P(y375,x755..815)/UD_N(y365) 导线区域冲突，renderRegion 局部图直接看出；把 C1 移到 x690 后文字到 x705、导线端点 x690，完全避开，视觉通过。**旋转后必须重读 Designator/Name 位置并看局部图，不能只看引脚。**
- **整簇生成器实测**：E30 一轮约 44.7s（预检 2.9s → 删旧9线 → 移/旋6件 → 10组20段 create → 5个 flag → 名称处理 → 回读 44.6s）；E31 约 31.2s。比旧 `apply-netflag-groups.js` 逐段慢路径稳定；所有线坐标/器件中心先断言。v1 结果中的小偏差（Ground 文本隐藏、C1位置）均已由更新后生成器/复测覆盖，最终以 final snapshot/accept 为准。
- **本地验收口径**：本地 DRC 始终 1 warn `ATTRMATCHCODE` (C6/C7，E34 基线)；`round-accept.py --max-drc 1` 应 PASS。`wire-audit.pins.midCross` 仍是分支组旧伪值（E30 22 条；E31 14 条），以 `wire-graph-audit` 的 `pins.midContacts=0` 为准（E27 未修）。blind B1 11 条是可见 netflag Name 的伪影（非导线悬空）。E31 的 `labels_coarse_box_hits` 1 条（GND@740,390 粗框 vs CH_V3）是 P67/B-6 同类假阳性，渲染目检无压字。
- **`format validate` 只作结构辅助**：P2 当前 `ok:true`（warning CANVAS/info）；P1 `ok:false` 110 条 `SCHEMA_REQUIRED` 在 E31 前备份已存在（同量、首条 fileLine3962），不是本轮写坏，登记 E35；EDA live API 读/写/渲染正常。不要因本地已有坏记录误判本轮失败，也不要据此自动改源。

---

**P81 · 竖直电容的上端对齐/排列顺序 + 多分支网络标签专用支线（2026-12-19 L-070）★规范修订★**

- **竖直电容上端对齐**：竖直去耦电容的上端（通常 pin1/电源或信号侧）优先落在所连网络的水平走线上，与对应的 IC/电源引脚同一水平线，水平直连避免台阶。本轮 C6 原先在 (`1000,415`) rot270 → 上端 `(1000,435)`，而 U2.16 在 `(905,415)`、Power+5V 在 `(955,415)`，走线要经过 `955→980→980,435→1000,435` 两次额外直角，视觉上还是「U2.16 → +5V 符号 → C6」。改为 C6 中心 `(1000,395)` rot270：pin1=`(1000,415)`、pin2=`(1000,375)`；`C6_5V` 线改为 `905,415→1000,415→1040,415`（2段），Power `+5V@(1040,415)`，顺序成 **U2.16 → C6.1 → +5V 符号**，电容在中间、电源符号在最右；GND 短线下接 `Ground@(1000,355)`。改前 C6_5V 4段、C6_GND 1段；改后 C6_5V 2段、C6_GND 1段。P1 由 47 seg 降为 43（API 值），graph lines 36→34，netMap 0 diff。
- **同轴顺序规则**：同一水平支路按「IC/源引脚 → 去耦电容 → 电源网络符号（+5V/+3V3 等）」读，电容在中间、电源符号在最右；不要把电源符号夹在 IC 引脚和电容之间，也不要让电容上端越过电源符号。竖向电容上端（pin1）是否电源/信号侧取决于符号朝向和库定义，先用 `getAllPinsByPrimitiveId` 实测引脚，再用方向规则。C1 已是 `U2.4(815,385) → C1.1(690,385)` 同一水平 y385。
- **多分支网络标签支线（stub）**：旧 c4 `RESET` 的 Name 在 `(380,590)` 的 R5→汇接点竖段上，电气虽属于整个 RESET WIRE 组，但容易被误认为只属于 R5 这一路；应改从主节点左边引专用支线，Name 放支线端。新拓扑：保留三岔节点 `(380,550)` 三个方向为「上到 R5.1 `(400,650)` / 右到 C5.2 `(420,550)` / 左标签支线 `(350,550)`」，再把 SW1.1 与 SW1.2 从 C5.2 下方分支：`420,550→420,480`，在 `(420,480)` 分 `→420,460`(SW1.1) 与 `→460,480→460,460`(SW1.2)。Name=`RESET` 锚点 `(350,550)`，parent 仍是同一 RESET WIRE 组；总 8 段、0 额外电气变化。
- **何时需要专用支线**：① 同一 WIRE 连通树有 T 接/多级分支（3+ 汇接端）；② 网络名要提示「别处/别页同名会连到这里」，或该网络在多个簇/页出现；③ 标签若放在某支路主干上会被误读为某器件专属。反例即旧 RESET 在 R5 竖直段上。纯点对点（2 脚、无分支）的短线可把 Name 放中点；局部两脚短线无需硬上支线；Power/Ground 用约束15的 netflag，不用该文本标签规则。与约束14的列/行对齐冲突时，**分支语义清晰优先**：不为凑列把标签挪回主干；仍应尽量在空白侧、5栅格、不越框/不压字。
- **EDA API 限制（本轮实测）**：`Wire.create` 对「单节点四岔十字（deg4：上下左右四段交于同一点）」返回 `CREATE_FAILED → create failed!`。首轮 live 尝试直接把 9 段树（在原三岔点加左支线）传给 `create` 失败，旧线已删，临时 state 变 `wire14/conn133/DRC2`；立即从本轮前备份恢复并重开，在临时副本复测：四岔 9 段仍失败；把标签支线从三岔下移变成新 T 节点成功，但最终采用上述 8 段：在 `(420,480)` 分 SW1 两臂，使 `(380,550)` 保持三岔。**改这类拓扑前先备份；失败立即恢复；先隔离副本试验，不在活工程反复删建。**
- **验收读数（反馈版）**：P1 `25 wire/43 seg/20 comp/32 label/38 net/137 conn/DRC1`；P2 `15/55/21/24/38/137/DRC1`；graph 几何全0、mid0；coincide ok；`uno-feedback-p1-accept.json`/`uno-feedback-p2-accept.json` 均 **PASS 0 issues**；截图 `uno-feedback-e31-p1-closeup.png` / `uno-feedback-e30-c4.png` 目检：C6上端与U2.16同一水平直连且+5V在右；RESET标签独立在左支线、主干语义清晰。

> **L-077 更正（2026-12-20）**：① 本条的 C6/C7 `rot270` 方向正确（`pin1=(-20,0)`，`rot270` 后 pin1 在上：C6 pin1 y=415 > pin2 y=375；C7 pin1 y=320 > pin2 y=280）；**`rot90` 则是 pin1 朝下**，不能把 rot90 当 pin1 朝上（ESP32-C3 7/7 电容 rot90 全部 GND 在上即反例，见 P86 更正）。② 本条 RESET 树把 SW1.1 与 SW1.2 两脚都外部并线，是 UNO 历史拓扑，只作多分支专用支线示意；四脚轻触按键 1–2、3–4 内部短接，新规范按 AGENTS 17 每组只取一个代表脚入网、同组余脚显式 NC，不得照抄该两臂分支。专用支线规则仍适用于其他多分支网络。

---

**P82 · 双主机本地 UUID / `ATTRMATCHCODE` 的 `Name` 根因 / `format validate` 历史最小记录（2026-12-20 L-071）★本地模式★属性★格式校验**

- **双主机本地 UUID**：同一份 `.eprj3` 工程目录在两台主机上绝对路径不同，`getCurrentProjectInfo().uuid` 不同（A机 `06510fed…`；B机重新导入 `304c5d4a…`），活动页 UUID 不变；任何 `snapshot.js` / `wire-audit.js` / `graph` / `coincide` 调用都先读当前 `projectId`，不要沿用另一台主机的 PID。B机仓库 `D:\666Workplace\LCEDA-Pro`，工程 `D:\666Workplace\LCEDA_WorkSpace\...`；A机仓库 `D:\666WorkSpace\LCEDA\lceda-cli_skills`。双主机对照见 `design/local-migration/README.md`。
- **B机只读复核**：四页 `snapshot` 计数与 A机终态一致（P1 25/43/20/32，P2 15/55/21/24，P3 79/79/13/91，P4 0/0/1/0；均 38 net/137 conn）；`netMap`/wires 全等，labels/comps 按 id 排序后集合全等（P1 数组顺序差异来自 `getAll()`）；graph 全 0、coincide ok；P1/P2/P4 `round-accept --max-drc 1` PASS。P3 的唯一 FAIL 是存量 B4 `COLUMN_IRREGULAR`（x≈930 列 gaps `[10,20,10,20,…]`），与 `baseline-P3.json` 同项，非导入回归。
- **`ATTRMATCHCODE` 根因（临时副本实测）**：本地四页各 1 warn，`primitives` 同时列出 C6 `36b1359f3c7c1c69` 与 C7 `e4964c59dd2c8054`（项目级汇总，与当前激活页无关）。C6/C7 的 `Name` 属性为字面量 `CL21A106KAYNNNE_C2922480`，同类电容 C1/C5 为 `={Value}`。临时副本中单改 `Supplier Part` C2922480→C15850 仍 warn；把 C6/C7 的 `Name` 改为 `={Value}` 后 `sch_Drc.check(true,false,true)` 返回 `[]`；再把 `Supplier Part` 改回 C2922480 仍 `[]`；`sch_Document.save()` true、关闭重开副本并激活 P1 后仍 `[]`。因此触发点是 `Name` 属性字面量，不是供应商编号本身。**不要把该实验当成已应用修复；原工程是否改由用户决定。** 证据 `design/local-migration/e34-name-attr-probe.json`。
- **`format validate` 的 `SCHEMA_REQUIRED` 不是写坏判据**：严格模式 P1 110 条 = **10 个 `NO_CONNECT` ATTR × 缺 11 个样式字段**（此前“11 个 ATTR”是笔误）；P3 另有 3 个 `NO_CONNECT` ATTR×11 = 33 条；P4 另有 2 个 TEXT 各缺 `strikeout`；P2 0 条。四页 `--lenient true` 均 `ok:true`（缺字段降为 warning）。这些是历史最小记录，不是 E31 写入新增；EDA 打开/保存/渲染正常。证据 `design/local-migration/e35-format-validate.json`。
- **临时副本实验纪律**：只复制到 `%TEMP%\uno-e34-probe` 操作，不碰原工程；实验后关闭 headless 会话并删除副本。用户窗口 `30c6…` 与活工程保留。原工程只做只读 snapshot/audit，无任何属性写入。

---

**P83 · E34 修复应用 / E27 wire-audit 源 LINE / E35 `--lenient` 口径（2026-12-20 L-072）★本地模式★修复★工具**

- **E34 修复已应用（原件）**：`scripts/fix/uno-e34-name-attr-fix.js` 在用户窗口会话激活 P1/P2，用 `sch_PrimitiveAttribute.modify(attrId,{value:'={Value}'})` 修改 C6 `615374537f0e511b`、C7 `9d80d19a3db6a11b` 的 `Name` 属性（原值 `CL21A106KAYNNNE_C2922480`）；每页 `sch_Document.save()` 均 true；回读源文件确认 `Name` 值为 `={Value}`、`valueVisible:false` 保持。四页 `sch_Drc.check(true,false,true)` 均返回 `[]`；`netMap`/wires 与改前全等；P1/P2/P4 `round-accept --max-drc 0` PASS（P3 仅存量 B4）。
- **E27 wire-audit 改源 LINE**：`scripts/audit/wire-audit.js` 的几何不再读 `getAll().line`（分支组伪斜线），改为 `sys_FileManager.getDocumentSource('active')` 解析 `WIRE`/`LINE`/`NET` 记录；`doc.segCount` 保留原 API 段数，新增 `sourceSegCount` 与 `geometrySource:'source-LINE'`。单段线仍只看两端点；多 LINE 分支组的段端点均按合法接线点（与 `wire-graph-audit` 的 pins 口径一致），只有线段中段压引脚才计入 `pins.midCross`。实测：P1 14→0、P2 23→0、P3 0→0、P4 0→0；`netMap`、overlap/tJunction/endpoint/crossing、labels、diffPairShort 均不变；P1/P2/P4 gate PASS（P3 仅存量 B4）。
- **E35 验收口径**：用户确认采用 `--lenient true` 处理历史最小记录，不归一化源文件。E34 后 strict：P1 110 / P3 33 / P4 2、P2 0；lenient 四页 `ok:true`。`SCHEMA_REQUIRED` 明细见 `design/local-migration/e35-format-validate.json`；不要再把 110 条误写为 11 个 ATTR（实际是 10 个 `NO_CONNECT` ATTR×11 字段）。
- **证据**：`design/local-migration/e34-apply-result.json`、`after-e34-P{1..4}.json`、`e27-wire-audit-P{1..4}.json`、`e27-summary.json`、`e35-format-validate.json`；`docs/log.md` L-072。

---

**P85 · 通用簇级原理图流水线（2026-12-20 L-075）★离线工具链★经验通用化**

- **从 UNO 专用到通用输入**：`schemas/` 定义 7 个文档：`lceda-requirements-v1`（需求/电源轨/功能/接口/连接）、`lceda-selection-v1`（选型/BOM/引脚/理由/未决）、`lceda-connections-v1`、`lceda-cluster-spec-v1`（每簇器件/网络/走线/flag/标签/框）、`lceda-wiring-plan-v1`、`lceda-cluster-to-pages-v1`、`lceda-pipeline-run-v1`。`scripts/design/schema_validate.py` 支持递归目录/glob 和跨文件检查。
- **引脚口径（重要）**：`pins[].x/y` 是未旋转符号偏移；世界坐标 = 元件锚点 + R_ccw(rotation)·pin（R90(x,y)=(-y,x)、R180=(-x,-y)、R270=(y,-x)）。`selection_to_wiring` 与 `cluster_generator` 均已按此实现；不要把 `pins` 直接当世界坐标。
- **阶段 1 需求→选型**：`requirements_to_selection.py` 用 `scripts/design/catalog/parts.json`（20 个 UNO 真实料位；package/footprint 无证据为 null）按 function kind/params 选型，输出确定性 BOM/nets/unresolved；未知 kind/料号/参数不静默丢弃，进 `unresolved[]`。
- **阶段 2 选型→布线**：`selection_to_wiring.py` 每簇 shelf 布局 + 5 栅格正交树布线；电源/地每簇 1 个 netflag，信号网 1 个标签；电容 90/270、电阻/二极管/LED 0/180；box 留 ≥20。Tier-2 允许无节点异网正交交叉并记 `wiringCrossings` warning（不是短路判据；要求零交叉需拆小簇/人工调）。
- **簇→页**：`cluster_to_pages.py` 按 `docs/cluster-to-pages-design.md` 的每页 2~3 簇、跨页网络最小、去耦跟随 IC、标题栏策略生成 page-plan；`uno_to_generic.py` 把 UNO R3 现有资产抽成 8 个 cluster spec（119 树/148 段/21 flag/99 label）。
- **簇级生成器**：`cluster_generator.py` + `scripts/templates/cluster-apply.src.js` 输出单簇 `.src.js/.js`；preflight 失败不写；器件先解析全部 LCSC 再创建，回读 pin 预测；每组一次 `Wire.create(segments,net)`；CREATE/KEEP 幂等；save 后回读源 LINE/Name/flag/DRC。**真实 EDA 会话未执行，只有 mock EDA 测试**；落盘前必须在副本 `snapshot→apply→回读→DRC→gate`。
- **端到端**：`scripts/design/run_pipeline.py` 串起四阶段并生成每簇 JS；`examples/pipeline/ldo-led`（5 件/4 网/1 簇）和 `examples/pipeline/uno-like-clustered`（30 件/8 簇/84 簇内网/3 页，0 unresolved、54 crossings）已验证。`schema_validate.py --recursive examples` = 30 文件 30 PASS / 0 error / 1 expected warning（unroutable TRAP_NET）。
- **E36 标签收口**：P3 只挪 4 个标签（x=910/920，其余 10 个 x=930 等距），不挪器件/导线；blind B1~B5 全 0、gate PASS、netMap/wires 全等；`renderRegion` 目检。证据 `design/local-migration/e36-summary.json`、`design/shots/uno-e36-*`。
- **未做/边界**：E37 USB 拓展坞副本试点仍未开始；真实 EDA 写入未验收；复用模块库按用户要求延后；catalog 的封装/料号补全仍是 E10/E16。

> **L-077 更正（2026-12-20）**：上面“电容 90/270、电源/地每簇 1 个 netflag”是 L-075 当时实现，不是朝向/极性规范。L-077 审查确认：`selection_to_wiring` 默认 `cap → rot90` 与本库 `pin1=(-20,0)` 组合使 pin1 朝下（极性颠倒）；自动放置的 netflag 未按“本体背向来线”检查；单脚—单 flag 也未强制单段直线。以 AGENTS 15/17/18/19 与 P86 更正为准；代码整改另行验收，未验收前不得把 P85 旧默认当规范范例。

---

**P84 · 簇→页整理（Cluster → Pages）设计要求（2026-12-20 L-073，文档）**

- 已新增 `docs/cluster-to-pages-design.md`（REQ-C2P-001 v1.0 草案），把“原件功能簇→多图页”的经验整理为设计要求：范围/非目标、角色与安全边界、输入输出、分页规则（每页 2~3 簇、跨页网络最小、去耦跟随 IC、标题栏约束 13、位号 `orig_des` 映射）、`page-plan` schema、FR/NFR、验收标准、USB 拓展坞 2 页试点和风险清单。
- 边界：原件只读、副本执行、E37 未开始·不自动执行；当前 `HALF_OFFLINE` 且本地 `cloud-backups` 只有 manifest 时，先确认可导出当前原件整包，不用旧备份替代。首个试点只做只读评估与 `page-plan` 草案，用户确认后才写副本。
- 相关：`docs/execution-plan.md` E37、`docs/pending-flows.md` B-17、`AGENTS.md` 文档地图、`docs/log.md` L-073。

---

**P86 · ESP32-C3 新工程真实落盘：通用 cluster_generator 首次真实验收与 6 个新坑（2026-12-20 L-076；L-077 更正 P86-1/P86-7：真落盘≠可读性/极性合格）★真实落盘★簇生成器**

- **里程碑**：`cluster_generator.py` + `cluster-apply.src.js` 生成的 apply JS 首次在**真实独立工程**执行（此前仅 mock）：新工程 `ESP32-C3 最小系统板 · 原理图`（UUID `d800722d3977…`），9 簇、26 个真实 LCSC 器件、25 网/101 引脚连接、3 张电路页 + 1 张明细页。最终四页 `netMap` 与离线 expected **逐键一致**，DRC 0，P1–P3 `round-accept --max-drc 0` PASS；生成期 preflight 未放行任何非法规格。证据 `design/esp32c3-minimal/evidence/{apply-*,final/*}`。
- **P86-1 同器件两引脚直连段会被 `Wire.create` 丢弃（实测保留；推荐做法按 L-077 更正）**：c22 首次写入时，EN/GND 树中画了 SW1.2→SW1.1、SW1.3→SW1.4 等同器件相邻脚之间的直接线段，`create` 返回成功但读回缺这些段，且 DRC 报 `SW1.1/SW1.4/SW2.1/SW2.4 CHECKFLOATPIN`。**实测结论不变：不要把同器件两脚之间的直连段当作可靠中继。**
  - **首选（内部短接 canonical，L-077 更正）**：先按数据手册/实测确认器件内部短接组。TS-1187A-B-A-B 四脚轻触按键 **1–2 内部短接、3–4 内部短接**（SW1/SW2 同）：每组只取**一个代表脚**入网——SW1.1=EN、SW1.3=GND；SW2.1=IO9、SW2.3=GND；同组余脚 **SW1.2/SW1.4/SW2.2/SW2.4 显式 NC**（`sch_SourcePin.setNoConnect`，回读 `noConnected`；簇规格记入 `ncPins`）。**外部不得再并线/桥接**，同组两脚不得同时写入 `nets[]` 或同一 WIRE 组。这样根本不需要同器件两脚直连或离脚桥接；L-077 审查估算（**未实施**）连接数 101→97、显式 NC 2→6、可删 4 个按键侧桥接分支。规范见 AGENTS 17/19⑬、`docs/generic-schematic-format.md` 2.2/3.3。
  - **最后手段（off-pin 桥接，不再是通用推荐）**：仅当同器件两脚**并非内部短接**却必须外部同网（或该内部组因故无法用 NC 表达）时才用——各脚先引到离引脚节点（off-pin node）再过桥（旧例：SW 两脚各竖引 20 到 y=610，再以 10 单位横桥相连）；桥节点不得落引脚，避免无分支共线冗余节点（EDA 合并段 → generator `GROUP_READBACK` 段数不等）。旧稿把 off-pin 桥接写成通用解法，遗漏了内部短接代表脚+NC 这一更根本的减线规则，现更正推荐顺序：**内部短接代表脚+NC ≫ off-pin 桥接（仅非同内部组/最后手段）**。
  - 生成期检查：ESP32 专用离线规划器已有“同器件两脚直连段”自检，但共享 `preflight.js`/通用流水线此前没有（L-077 审查）；应提升为共享断言（共享 preflight 整改另行验收，未验收前不得宣称已有）。
- **P86-2 `sch_PrimitiveComponent.modify` 不能改 netflag**：对 Power/Ground 调 `modify(id,{rotation})` 抛“仅当器件类型为元件时允许使用该函数进行修改”。netflag 要移动/转朝向：删旧 flag `sch_PrimitiveComponent.delete(id)`，用 `sch_PrimitiveComponent.createNetFlag(type,net,x,y,rot,false)` 重建，找其 `Name` 属性 `valueVisible:true`；相关导线端也需删除重建，不能只改 `Wire` 或只挪文字。
- **P86-3 只挪可见 Name 不够**：`wire-audit.js` 的 `diffNetRectHits` 仍按 netflag 的 `Global Net Name` 属性坐标报异网压线；只 `modify(Name x/y)` 后仍报旧位置。要么同步移动 `Global Net Name` 的坐标（并确认符号也一起移动），要么优先按 P86-2 整组重建。最终采用重建符号/线端并保留默认名称偏移，避免“文字漂浮”。
- **P86-4 隐藏 wire Name 与可见 Ground Name 会算标签重合**：P1 U2.1 短线 [370,610→370,660] 的自动隐藏 Name 中点 (370,635) 与 Ground@(370,660) 的 Name (370,635) 重合，`check-coincide` 判违规。把短线延到 (370,680) 并 Ground 同点，隐藏 Name 中点 (370,645) 与可见名 (370,655) 错开即可。判据：`check-coincide ok:true`，不要只看 `wire-audit`。
- **P86-5 删除唯一 Ground 后重接的 wire 可能变 `net:''`**：P2 U1.9 GND 的旧 Ground 删除重建成 rot0 后，原 wire 快照 `net:''`（即使新 Ground Global Net Name 已把它拉进 GND 网表）；`wire-audit` `emptyNetWires` 非空、盲检 B5 `UNNAMED=1`，`round-accept` FAIL。重建该 wire 时显式 `sch_PrimitiveWire.create(segs,'GND')` 并隐藏其 Name 后恢复。判据：`netMap` 正确还不够，必须 `emptyNetWires=[]`/B5=0。
- **P86-6 `showTitleBlock` 策略会被后续写盘重置**：`prepare-pages` 时 `modifySchematicPageTitleBlock(false)+save()` 回读 false，但在全部簇/保存之后重开，四页均回 true。**在全部电气与文字写入完成后**再运行 `finalize-titleblocks`（activate→`modifySchematicPageTitleBlock(want)`→save→回读），然后关闭重开确认 P1–P3 false/P4 true；仅当次回读不可信。另：`modifySchematicPageName` 需先关闭新页标签、`getSchematicPageInfo().showTitleBlock` 以重开回读为准。
- **其它实数**：新建本地工程 `dmt_Project.createProject(friendly,asciiName,workspacePath,undefined,desc)` → UUID 为新 `.eprj3` 路径派生、默认自动建 `Board1/Schematic1/P1` 与 PCB1；`lib_Device.batchSearchDevices` 实际报 `SYS_ApiError: result.lists is not an array`，单查用 `lib_Device.search`+`getByLcscIds`；`C2922480` 10µF 的 `ATTRMATCHCODE` 仍用 E34 配方：`Name`→`={Value}`；C7 EN 电容按官方 WROOM-02 v1.7 数据手册 §9 推荐从 100nF 换成 C15849 1µF，`sch_SourcePrimitiveComponent.add` 在相同 (380,530) rot90 回读 pin1=EN/pin2=GND，netMap 不变。**注（L-077）**：此处 `(380,530) rot90` 是审查前的落盘状态，正是问题④的实例（rot90 使 pin1 在锚点下方、GND 在上），不是朝向/极性范例；按 AGENTS 18 应 rot270 且本体下移 40 保持 pin1 在 EN 轨，并重画 GND 支路（未实施）。
- **验收补充**：源码真几何 `wire-graph-audit`、`check-coincide`、`blind-check`、`round-accept` 与最终真实 GUI 截图（仅 P4 显示明细表）需配套；`renderRegion` 不画图框。证据 `design/esp32c3-minimal/final-verification.json`、`design/esp32c3-minimal/README.md`、`docs/build-journal-esp32c3-minimal.md`。未做/未验：PCB、热、EMI/ESD、BOM/制造导出（B-19/E40，未开始·不自动执行）。
- **P86-7 真落盘 ≠ 可读性/极性合格（2026-12-20 L-077 审查；本轮只修订规范，未实施工程修复）**：L-076 里程碑的“四页 `netMap` 与 expected 逐键一致 + DRC 0 + P1–P3 `round-accept --max-drc 0` PASS”只证明**写入通路可用、网表与生成器自算的 expected 一致**，不证明图纸合格。审查 [`design/esp32c3-minimal/review/REVIEW.md`](../design/esp32c3-minimal/review/REVIEW.md)（机判明细 `review/findings.json`、`review/current-P*.json`）在同一终态读出四类交付缺陷：
  - ① **netflag 压线**：30 个 netflag 中 **12 个**本体与最后一段竖直来线同侧（`+3V3` 4、`+5V` 2、`GND` 6；P1 5 / P2 5 / P3 2），旧 preflight 只查 rot 枚举/锚点不查本体-来线；
  - ② **内部短接脚外部并线**：SW1/SW2 把内部短接的 1–2、3–4 分别并入 EN/IO9/GND，共 101 连接中 **4 个是重复内部连接**；旧 schema/生成器无 NC 字段，P86-1 旧稿还把 off-pin 桥接当推荐；
  - ③ **单脚—单 flag 多余折线**：**10 个**“单引脚→单 netflag”WIRE 组带无功能拐点（P1×4、P2×4、P3×2；例 R7.1/R10.1 的 +3V3、J1 的 VBUS/GND、J2.1/J2.2），加上按键/壳地双引脚冗余组另有 4 组，共 14 个简化机会；根因是旧规范只写“20 单位短线”没有直连优先/折线例外界定，生成器为对齐/躲字手工加直角；
  - ④ **电容极性颠倒**：**7/7** 电容（C1–C7）全部 `rot90`，`pin1=(-20,0)` 经 `R90` 到 `(0,-20)`（锚点下方），故 pin1（+5V/+3V3/EN）在下、pin2（GND）在上，GND 在电容上方；旧 preflight 只接受 `rot∈{90,270}` 放行，`selection_to_wiring` 默认也是 90。
  - **结论与更正**：`expected-netmap` 来自同一设计输入/生成器，生成器把 SW 四脚都写进 nets，expected 就要求 101 连接——**expected 一致不能自证设计精简/可读/极性正确**；必须按 canonical 连接生成 expected（内部短接余脚不计入必需连接），并新增 ①~④ 机判（AGENTS 19 ⑩~⑮）与渲染目检。P86 的 L-076 里程碑只能表述为“真实落盘通路首次验收通过，随后 L-077 审查登记四类交付缺陷”；**截至 L-077 工程/生成器/审计工具尚未实施修复，本 playbook 修订也不代表已修复**。审查报告明确只登记、不改工程/脚本/规范，规范修订与整改包（A 工程修复 / B 文档 / C 脚本测试）另行验收。

---

**P87 · L-078 四类反馈真实整改通过：共享 preflight/生成器/流水线补强后的实测（2026-12-20）★真实落盘★新审计**

- **结果**：用户批准 E41 A/B/C 并让多子代理并行后，lead 备份并同路径重建独立工程（UUID 仍 `d800722d…`，四页 UUID 重发，见 README），用补强后的 `cluster_generator.py` 真实落盘 9 簇。最终 **26 件 / 25 网 / 97 canonical 连接 / 6 显式 NC / DRC 0**；`round-accept --max-drc 0 --allow-net-diff 4` 三页 PASS，实际 diff **3 键**仅为移除 SW1.2、SW1.4、SW2.4、SW2.2（EN/GND/IO9 各去重）。四页重开后 `doc/netMap/wires` 与关前逐字节相等。证据 `design/esp32c3-minimal/evidence/e41-final/*`、`final-verification.json`。
- **规范实现（已不是仅文档）**：`scripts/lib/preflight.js` 导出 assertFlagDirections / assertSameComponentPinSegments / assertCapPolarity / assertNcPins / assertInternalShortPins / assertFlagStubs；`assertSymbols(..., wireGroups)` 可选查方向。schema 新增可选 `ncPins`、`components[].internalConnectedPins`、`wires[].note`；cluster_generator 保留这些字段并镜像静态校验，SPEC 增 `netMembers/netTypes/ncPins/internalConnectedPins`。`templates/cluster-apply.src.js` 的 CREATE 在 add 器件与引脚核对后对 `ncPins` 自动 `eda.sch_SourcePin.setNoConnect({projectId, schematicName, pageName, primitiveId:器件id, pinId:完整 pin primitiveId})` 并回读 `noConnected`；KEEP 只读验证；NC 不入网/不建线。实测 c22 的 4 个 NC 与 c11 的 2 个 NC 均回读 true；`pin.primitiveId` 实际形如 `<compId>-eN`。
- **极性/朝向实践**：`src/selection_to_wiring.py` 默认电容 rot270（按 pin1/pin2 x 关系决定），显式反极性自动纠正+warning；ESP32 c12/c21/c22 的 C1–C7 改 rot270 并锚点下移 40，pin1 仍留在各电源/EN 轨 y（C1/C3 590、C2/C4 600、C5/C6 140、C7 510），pin2 GND 在下（550/560/100/470）并下挂 Ground；本库 `pin1=(-20,0)` 的 R90→(0,-20) 确实朝下，不能把它当朝上。最终 live C1–C7 全 `nonGroundAboveGround=True`。
- **flag 朝向与直连**：c11 J1 的四条电源/地脚改单段水平直连，壳体多脚小树按来向上/下选 Ground rot0/180；c22 R7/R10 +3V3 水平直连、C7 GND 直下、SW1.3 GND 直下、SW2.3 GND 向左直连；c21 U1.9/EP 水平直连；c31 J2 +5V/+3V3 同行水平直连且 Power rot180（避免让下方 GND 来线穿本体）。最终 30 个 flag 中 flagOverlap **12→0**，21 个单脚+单 flag 组全部单段直连。
- **内部短接 NC**：SW1/SW2 四个内部组每组仅代表脚 1/3 入网，2/4 脚显式 NC，删除外部桥接；101→97、NC 2→6；无同器件直连段；`assertInternalShortPins`/validator 已机器校验。**P86-1 的 off-pin 桥接只保留为非同内部组/最后手段，不再是推荐做法。**
- **独立活页审计**：新增 `scripts/audit/esp32c3-e41-probe.js`（只读 getAll/getAllPinsByPrimitiveId 得 flags/caps/world pins/noConnected）+ `scripts/audit/esp32c3_e41_audit.py`。最终 `e41-audit.json`/`e41-audit-reopen.json`：flagOverlap 0、flagDoglegViolations 0、capPolarityViolations 0、internalShortViolations 0、actualNc 恰 6；不仅依赖生成器自评。DRC/netMap/gate 之外必须叠加此类语义审计（P86-7 的教训）。
- **新实测坑（L-078）**：
  1. `wire-audit.labels.diffNetRectHit` 能抓到**隐藏/可见 Ground Name 文字框压异网导线**：draft1 P2 `SW2.3 GND@(120,640) rot0` 的名称框(120,615)压到 EN 水平线 y=610；把 GND 改为向左单段 `Ground@(80,660)` 后归 0。仅看 `pins.midCross`、coincide、DRC 不会报；布局前后都要跑完整 wire-audit 并看 label 项。
  2. 同路径重建工程后页 UUID 会变化；gen 页表、annotate/finalize/fix-name-attrs/polish 等脚本的 PAGE 常量都要同步。重建后默认页也可能要等 `waitForReady`+延时才可列出（否则 `getAllSchematicPagesInfo` 空、误报 TARGET_PROJECT_MISMATCH）。
  3. 重开 headless 后直接 `getSchematicPageInfo(uuid)` 曾返回 undefined（页未activate/时序），可靠做法：等待 `dmt_Project.waitForReady()` + ~1.2s 后用 `getAllSchematicPagesInfo()` 找对应 uuid（该列表含 name/showTitleBlock）；再逐页 snapshot 验证计数/网表。关闭重开后的 `showTitleBlock` 仅 P4 true。
  4. 可见窗口刚开时直接 `zoomToAllPrimitives` 可能不生效/停在异常放大（实测 P2 238% 局部图）；先 `lceda-pro activate` 置前，再按页 `openDocument→waitReady→activateDocument→sleep→zoomToAllPrimitives`，约3s 后截图，四页恢复 70% 全页。抓错/局部图要删掉重拍，不拿局部图当全页证据。
  5. 读回 NC 的 `pin.primitiveId` 是带组件前缀的完整 pinId（`<compId>-eN`），`setNoConnect` 的 `primitiveId` 参数应传器件 id，`pinId` 传完整 pin primitiveId；模板已从回读 pin 对象取，不手抄。
- **范围/边界**：A 只改 ESP32-C3 自有工程（原 UNO 未动）；C2 未重生成 `examples/pipeline/ldo-led` committed 旧 rot90 产物（动态 plan test 通过），属遗留示例边界；PCB/热/EMC/ESD/制造仍 E40/B-19 未开始。全量离线 `python -m unittest discover -s tests -p "test_*.py"` **296 OK**、Node preflight PASS。最终 GUI 四页 + `renderRegion` 四页在 `design/esp32c3-minimal/shots/`。

---

**P88 · L-079 七项可读性反馈沉淀：DRC/gate/旧 preflight 仍漏的 6 类机判（2026-12-20，真实工程未改）★可读性★机判补强**

- **背景**：C3 终态 L-078 四页 DRC 0、25 网/97 连接、flag/极性/NC 审计通过，但用户仍指出 7 项：① C1/C2 字号非默认；② 并排电容 GND 符号偏侧+折线（C1/C3、C2/C4、C5/C6）；③ U1 的 3V3 去耦电容放到 U1 下方而非左侧；④ LED_USER 标签压 LED2；⑤ SW1/SW2 应右侧脚入网、左侧脚 NC；⑥⑦ SW1/SW2 相似网络布线不一致、EN 标签应在右侧。
- **根因（实测）**：
  1. **库符号字体继承**：`C2922480` 的 `Designator`/`Name` 自带 `fontSize:6.75`，`sch_SourcePrimitiveComponent.add` 原样继承；C3/C4 等为 null。旧 preflight 完全不检查 attr fontSize。副本探针实测 `sch_PrimitiveAttribute.modify(id,{fontSize:null})` 可归一（C1 Designator 6.75→null）；`Name` 传 `fontSize:null` 时可见文字位置会物化，需回读属性。
  2. **GND 符号偏侧/折线**：`c12` Ground@(190,550) 而 C1/C3 GND 脚 (220/260,550)，中点 (240,550)；`g_out_gnd` 四段 `600,560→640,560→700,560→700,530→740,530`，中点 (620,560)。`c21` C5/C6 中点 (320,100)，flag@(260,100)。新规则 ⑰ 要求共享地符号落同排 GND 脚水平中点且组内不离排折线。
  3. **去耦电容侧别**：`c21` U1@(320,250) rot0，pin1 3V3 world=(280,285) 在左侧；C5@(300,120)/C6@(340,120) 在下方。规范 18 旧文只说上端同高/IC→电容→符号顺序，未强制同侧。新规则 ⑱ 由 Power netflag 找电源网、按芯片电源脚 world x 侧别要求电容在电源脚同侧外沿。
  4. **标签文字框压器件**：`c33` R6→LED2.1 中线 label@(290,560)，8 字符按 4.6×8=36.8 宽到 326.8，覆盖 pin LED2.1(320,560) 与 pin hull [320..360]+4pad。新规则 ⑯用近似 bbox 判 label↔pin/component/label。
  5. **内部短接代表脚**：SW 库 pin1/3 左、pin2/4 右；旧网表硬编码 SW1.1/SW1.3/SW2.1/SW2.3 入网。按“同网其余成员质心曼哈顿距离”右侧脚更近（SW1 EN pin1 295 vs pin2 255；GND pin3 135 vs pin4 95；SW2 IO9 230 vs 190；GND 275 vs 235）。注意不能用“到任一成员最近”（会在 SW2 GND 误判 pin3），必须按 rest-of-net 质心。新规则 ⑲。
  6. **同族布线/标签侧别**：旧 `g_en` 出线朝左、`g_io9_boot` 出线朝左但其余网络在右，EN 标签在节点左、IO9 在右；新规则 ㉑ 检查开关脚出线是否朝余网质心侧、兄弟开关网络标签相对最近三岔节点方位一致、开关脚离开方向一致。
- **实现落点**：`scripts/lib/preflight.js` 导出 `assertLabelClearance` / `assertCapGroundRow` / `assertDecouplingCapSide` / `assertInternalShortRepresentative` / `assertDefaultFont` / `assertSwitchNetStyle`（AGENTS 19 ⑯~㉑、约束 22）；`cluster_generator.py` 的 Python 静态镜像 ⑯~⑲/㉑ 已接入 `normalize_and_validate`（⑳ 字号归一仅在真实 EDA apply 侧；`selection_to_wiring.py` 标签净空筛选+同排电容前置并重生成示例，全量 297 OK）；`cluster-apply.src.js` 静态接 ㉑，KEEP/postSave 调 `assertDefaultFont`，CREATE 6a 字号归一并在失败时 `ATTR_FONT_NORMALIZE_FAILED` 中止不 save；`cluster-generator.src.js` 模板注释同步；示例已重生成。
- **验证读数**：对 C3 旧规格离线复判新增 15 errors：`c12` 3（CAP_GND_FLAG_NOT_CENTERED×2、CAP_GND_NODE_DOGLEG×1）、`c21` 3（FLAG_NOT_CENTERED×1、DECOUPLING_CAP_WRONG_SIDE×2）、`c22` 7（INTERNAL_SHORT_REPRESENTATIVE_NOT_NEAREST×4、SWITCH_NET_APPROACH_AGAINST_NET×2、SWITCH_NET_LABEL_SIDE_INCONSISTENT×1）、`c33` 2（TEXT_OVERLAPS_PIN + TEXT_OVERLAPS_COMPONENT）；其余 5 簇 0。Node preflight PASS；Python 全量 297 tests OK（示例重生成后；新增 C3 旧簇规格静态镜像回归）。证据 `design/esp32c3-minimal/review/l079-readability-findings.json`；新增只读活页审计 `scripts/audit/esp32c3-l079-probe.js` + `esp32c3_l079_audit.py` 对实时工程读数 `l079-live-audit.json` 共 20 条（含 6 条 `ATTR_FONT_NOT_DEFAULT` 与附带发现 3 条 `VALUE_TEXT_HIDDEN`：C1/C2/C5 的 `Name=={Value}` 但 `valueVisible=false`）。
- **边界/下一步**：真实 C3 工程、`gen_esp32c3_minimal.py`、clusters/expected-netmap、`esp32c3_e41_audit.py` 均未改；登记 **E42/B-21（未开始·不自动执行）**。整改时需同步：① 选右侧代表脚（SW1.2/SW1.4/SW2.2/SW2.4 入网，1/3 改 NC）并更新 `EXPECTED_NC`/netMap；② C5/C6 移到 U1 左侧同高 y=285 时避让现有 x=220 左侧标签列；③ 机判近似 bbox/rot90/270 仍为估算，最终须重开快照+DRC+gate+独立审计+渲染目检。**本轮规范/脚本修复≠C3 工程已修**（后记：用户批准后 E42 已于 L-081 完成就地整改，实做与坑见 P89）。


---

**P89 · E42 七项可读性整改实做：就地改真实工程的方法与踩坑（2026-12-20，L-081）★在原工程就地修★渲染目检不可省**

- **背景**：用户批准 E42 并要求“备份完后直接在原工程里面改”。备份：整目录 `design/backups/esp32c3-pre-e42/`（9 文件 / 1,277,452 B，与源一致）；用的是 A 机 GUI 会话（`lceda-pro session list` 中 origin=user 的会话可 `invoke`；新开 headless 会因同工程已开窗口而 `waitForDocumentReady=false`）。
- **就地改的 API 组合（实测 2026-12-20，eda 上）**：
  - 删 WIRE：`eda.sch_SourcePrimitiveWire.remove({projectId, schematicName:'Schematic1', pageName, primitiveId: wireId})` → `{ok:true,value:{primitiveId}}`；`sch_PrimitiveWire` 上没有 remove。删后 600ms 重读 `getAll()` 确认消失。
  - 建 WIRE：`eda.sch_PrimitiveWire.create(segments, net)`（同 template）→ 返回新 id 字符串；源 LINE 需 `getDocumentSource('active')` 复查（y 取负）。
  - 删 netflag：`eda.sch_SourcePrimitiveComponent.remove({projectId,schematicName,pageName,primitiveId:flagId})`（`modify` 不支持 netflag）；建：`eda.sch_PrimitiveComponent.createNetFlag(type,net,x,y,rot,false)` → 之后必须 `sch_PrimitiveAttribute.modify(nameAttrId,{valueVisible:true})` 才显示 Name（Ground 也一样）。
  - 移器件：`eda.sch_SourcePrimitiveComponent.update({projectId,schematicName,pageName,primitiveId,x,y})` → ok；**属性 (Designator/Name) 的 x/y 随动**（C5 (300,120)→(140,265) 时 Designator 自动 (315,120)→(155,265)），必要时再显式 modify 到目标锚点。
  - 属性：`eda.sch_PrimitiveAttribute.modify(id,{fontSize:null,valueVisible:true,x,y})` 可一次设好；但 `alignMode:null` **不生效**（6.75 的 C1/C2 Name 原 alignMode=3 设 null 后仍=3）。字号 6.75→null 后渲染字号与 C3/C4 默认一致（见 e42-P1/P2）。
  - NC：`eda.sch_SourcePin.setNoConnect({projectId, schematicName, pageName, primitiveId:compId, pinId:'<compId>-<pinSuffix>', noConnect:true|false})`；用 `getAllPinsByPrimitiveId(compId)` 的 `p.primitiveId`（已是全串）。改 NC 前先设旧代表脚 false 再建线。
  - 页内说明文字：`eda.sch_PrimitiveText.getAll()`（`content` 字段）→ `eda.sch_PrimitiveText.modify(id,{content})`；改后必须渲染看是否跑出页面边界。
- **踩坑（DRC 0 / 机判 0 仍存在，全部由 renderRegion 目检抓到）**：
  1. **新建 WIRE 的自动 Name 默认 `valueVisible=true`**（GND 线在锚点处多画一个 "GND"，P1 snapshot labels 32→36 才发现；实测 probes 的 attrs parent=wire 可见）。除带标签的组外，创建后必须 `modify(nameAttrId,{valueVisible:false})`。修复脚本 `esp32c3-e42-fix-p1-names.js`。
  2. **C6 的 `100nF`（5 字符≈23 宽）在 x=180 时文字框 195→218，紧贴 x=220 的 IO5 标签**（4.6 宽/字符模型，只差 2 单位）→ C5/C6 整体再左移 20 到 x=120/160（C6 Name 175→198，净空 22）。
  3. **右接 GND 符号位置**：SW1.4 从 (160,560) 向右 40 到 Ground@(200,560) 时符号压按键型号文字 `TS-1187A-B-A-B`（Name attr @(130,550)，15 字符 → x≈130..199）；改 x=240 时 GND Name 文字 (240,535) 撞 R7 的 `+3V3` 文字（约 222..246）；改向下 (160,540) 走线又穿过型号文字。最终：**隐藏 SW1/SW2 的 Name（valueVisible=false，值保留）+ 右接 Ground@(200,560)/(200,660)**。同时把 SW1 Designator y 605↔595 的试验复位到 605。
  4. **说明文字加长会溢出页面**：P2 设计说明第 4 条改长后行尾被页边界截断（renderRegion 可见）；压回到与原句等长（21 字符后缀）“走线接 2/4 脚，1/3 脚显式 NC。”才完整显示。
- **验收口径**：每页修完立刻 `snapshot.js`/`wire-audit.js`/`wire-graph-audit.js`/`check-coincide.js`（带 pageUuid+projectId args；PowerShell 传 JSON 用 `'{\"tag\":\"...\"}'` 反斜杠转义，否则 INVALID_ARGS），再 `round-accept.py --max-drc 0 --allow-net-diff 4`（本轮 diffKeys=3 均为 SW 代表脚迁移）、`esp32c3_l079_probe.js + esp32c3_l079_audit.py`（20→0）、`esp32c3_e41_audit.py`（EXPECTED_NC 更新为新 6 个）、`renderRegion` 目检 e42-P1..P4。
- **边界**：未做关闭重开复核（GUI 用户会话保持打开）；只改原理图数据；E41 审计的 EXPECTED_NC 已同步；`scripts/audit/esp32c3_l079_audit.py` 的 VALUE_TEXT_HIDDEN 现只针对 `={Value}`（型号 `={Manufacturer Part}` 允许隐藏）。

---

**P90 · PCB 空板只读基线：原理图 DRC 0 ≠ PCB 已存在或已通过（2026-12-20，L-082）★写 PCB 前必读**

- **背景**：ESP32-C3 原理图 E42 已验收，但用户只要求“看工程情况 + PCB 规划”。不能用原理图 DRC 0 推断 PCB 状态；先读活动工程树和 PCB 域只读接口。以下均在本机 `lceda-pro 4.1.128`、用户 GUI 会话 `544655f2…` 实测。
- **可复现只读调用顺序**（打开 PCB 标签会切换 UI 焦点，读后要恢复；不是写数据）：
  1. `lceda-pro session list` → 唯一 alive 会话 `origin=user`；`eda.dmt_Project.getCurrentProjectInfo()` → 活动工程 `dad59a99…`，`data[0].itemType='Board'` 下 `schematic.page` 4 页、`pcb.uuid='4945e25ee5f84cd8'`（PCB1）。
  2. `const tab = await eda.dmt_EditorControl.openDocument(pcbUuid)` → `waitForDocumentReady(tab,20000)` true → `activateDocument(tab)`；`dmt_SelectControl.getCurrentDocumentInfo()` 确认 `uuid` 为 PCB。
  3. `eda.pcb_PrimitiveComponent.getAll()` → `[]`；`pcb_PrimitivePad/Line/Arc/Polyline/Fill/Region/Pour/Poured/Via/String/Dimension/Attribute/Image/Object.getAll()` → **全部 `[]`/count 0**。空板不只是“没器件”，而是所有 PCB 图元都为 0。
  4. `await eda.pcb_Net.getNetlist()` → **字符串**（不是对象），`JSON.parse` 后 `components:{}`、version `2.0.0`、带 `designRule`；说明尚未从原理图同步，不能用它和 `sch_Netlist` 比数量就说等价。
  5. `await eda.pcb_Drc.getDrcResult()` → `{state:'notChecked',totalCount:0,failedItems:0,violations:[]}`。**`totalCount=0` 不等于 DRC 0**；空板从未检查。`pcb_Drc.check`/`checkDetailed` 会实际执行检查，本轮未调用（也不该把空板检查当设计合格）。
  6. `await eda.pcb_Layer.getAllLayers()` → 只返回启用信号层 `Top Layer(id=1, layerStatus=1)`、`Bottom Layer(id=2, layerStatus=1)` 两项（结果包含停用内层；过滤条件是 `type==='SIGNAL' && layerStatus===1`）。`await eda.pcb_Layer.getStackup()` → `{unit:'mil',totalThickness:62.993112,layers:[...]}`；Top/Bottom 铜约 `1.37895 mil≈0.035 mm`，FR4 介质 `59.4488 mil`、εr `4.5`，换算约 1.60 mm/外层约 1 oz。**这是默认叠层，不代表项目已选 2 层。**
  7. `await eda.pcb_Drc.getCurrentRuleConfigurationName()` → `'JLCPCB Capability(Two Layers Board)'`；`getCurrentRuleConfiguration()` 返回 `{config:{Spacing,Physics,Plane,Expansion,...},name}`（不是与 `getRuleConfiguration` 同形的浅对象）。规则在 `value.config.config` 下：`Spacing['Safe Spacing'].copperThickness1oz` 有 `row/column/tables`；`config.Physics.Track.copperThickness1oz.form.data['1']` = min 0.127/default 0.254/max 2.54 mm；`config.Physics['Via Size'].viaSize.form` 外径 min 0.50/default 0.61、钻孔 min 0.30/default 0.305 mm；`Other Spacing.otherClearance.hole2Hole=0.3 mm`。`Copper Analysis`/`Drill Hole Analysis`/`Silkscreen Analysis`/`Solder Mask Analysis` 下多为空数组，不能据此认为 DFM 专项已启用/已通过。
- **恢复**：`const before=await eda.dmt_SelectControl.getCurrentDocumentInfo()` 记 `tabId`；读后在 `finally` 里 `await eda.dmt_EditorControl.activateDocument(before.tabId)`，再读当前文档确认回到 P1 `01e8a8f0…`。本轮无 save/create/modify/delete/import/autoRoute。
- **坑**：① 原理图 25 网/97 连接、四页 DRC 0 不能推出 PCB 有内容或 PCB DRC 0——必须分别读两个文档域；② `getDrcResult().state='notChecked'` 时常带 `totalCount=0`，别把 0 当通过；③ `getStackup()` 单位是 mil，别直接当 mm；④ 规则名里的 `Two Layers Board` 是预设名，不是用户拍板；⑤ 只读也会切标签，读完必须恢复用户原活动文档。
- **证据/产物**：`design/pcb-research/current-project-probe.json`（探针读回，脚本已删）、`design/pcb-research/current-rule-config.json`（完整规则读回）；分析见 `docs/pcb-design-plan.md` §1.3、L-082。


---

**P91 · PCB G4a 写路径：四层图元、板框、NPTH、仅摆放与物理叠层陷阱（2026-12-20，L-084）★写 PCB 前必读**

- **适用/边界**：用户 GUI 会话 `544655f2…`，当前活动 PCB `4945e25e…`；本板从 312 B 空板开始。写前已备份 `design/backups/esp32c3-pre-pcb-g4a/`（9 文件）并核哈希；执行脚本 `scripts/build/esp32c3-pcb-g4a-apply.js` 可重跑。以下均为真实调用结果，不是只读理论。
- **导入**：`await eda.pcb_Document.importChanges(undefined, true)` → true（同一 Board 关联原理图；GUI 会话需 force 才跳过确认），`await eda.pcb_Document.save()` → true；回读 `pcb_PrimitiveComponent.getAll()` 26 个、`pcb_Net.getAllNetsName()` 25 个。导入后的自动落点是一条散带，必须再自定义摆放；`save()` 后磁盘 `pcb/PCB1.epcb2` 从 312 B 增至 513,741 B。
- **四层图元/叠层**：`await eda.pcb_Layer.setTheNumberOfCopperLayers(4)` → true；`getAllLayers()` 里 Top/Bottom/Inner1(id15)/Inner2(id16) `layerStatus=1`。**刚改层后立即 `getStackup()` 仍返回旧 2 层模板（Top/Dielectric1/Bottom，62.993 mil）——这是 stale 读回**；`save()`→true 后关闭 PCB 标签并重开，`getStackup()` 返回 4 层默认数据：总 66.680465 mil≈1.694 mm（Top/Inner1/Inner2/Bottom 各约 1.378–1.379 mil≈0.035 mm；Dielectric1 FR4 59.449 mil≈1.510 mm；D2/D3 PP 各 0.4653 mil≈0.0118 mm）。`getAllPhysicalStackingConfigurations()` 仍为 []，`getCurrentPhysicalStackingConfiguration*` undefined，`overwrite...`/`savePhysicalStackingConfiguration` 运行时是 stub。**不要把 set 4 层或默认 1.694 mm 当成板厂叠层/阻抗已签核**；B-23/E45 记录，需 GUI/板厂配置并回读。
- **板框**：`Board Outline Layer id=11`。`const poly=eda.pcb_MathPolygon.createPolygon(['R', x_top_left_mil, y_top_left_mil, width_mil, height_mil, 0, 0]); await eda.pcb_PrimitivePolyline.create('', 11, poly, 6, false)`；Y 向上，矩形 `(x,y)` 是左上角，`['R',0,2086.6142,1000,2086.6142,0,0]` 得到 25.4×53.0 mm 板框（source 回读 1000×2086.6142 mil）。`pcb_PrimitivePolyline.getAll()` 同时含其他层折线（本板机械层 14 又画了模组体/天线区参考轮廓），筛选 `getState_Layer()===11` 才是板框。
- **NPTH 安装孔**：`pcb_PrimitivePad.create(12, 'H1', x_mil, y_mil, 0, ['ELLIPSE', d_mil, d_mil], '', ['ROUND', d_mil], 0,0,0, false, 0, null, null, null, true)` → 层12、metallization=false、无 net，圆孔 d=2.2mm（86.6142mil）；回读 `getState_Pad()`、`getState_Hole()`、`getState_Metallization()`。**坑：`pcb_PrimitivePad.getAll()` 不是“自由焊盘列表”，它含所有组件焊盘（本板 111 个）**；首次执行按 `freePads` 判断时报 `UNEXPECTED_FREE_PADS_111`。按 `getState_PadNumber()` 为 H1–H4（或别的独特命名）筛选才是安装孔。
- **摆放**：`pcb_PrimitiveComponent.modify(id,{x,y,rotation})`（x/y 单位 mil；顶层 rot=度，CCW 正）逐件设置；坐标mm×39.37007874。批量后 `await 1200ms`，再 `save()`→true、`await 1800ms`，重读 `getState_X/Y/Rotation`；脚本对 26 件计划坐标回读 0 mismatch。`rotation` 只改旋转，不改器件层（全顶层）；本板不使用底层器件。`pcb_PrimitiveComponent.getAllPinsByPrimitiveId` 返回焊盘要取 own props（`p.x/p.y/p.pad/p.net`），不是 getState_X；可用其算封装跨度/焊盘 AABB。
- **机械参考轮廓**：`pcb_PrimitivePolyline.create('',14,poly,4,false)` 在 Mechanical 层画 18×20mm 模组体与 18×6mm 天线区；非铜/非 DRC keepout primitive，只作文档/目检。本板 U1 锚点 (12.7,45.9)mm，天线区 y=53..59mm 过伸板顶 6mm。
- **验收边界**：G4a 仅摆放后 `pcb_Drc.check(true,false,true)` 返回 1 组 **Connection Error ×105**（全为未连接），无其他 errorType；**这是未布线预期，不是 DRC 0/G4a 通过**。G4b 布线/铺铜后才验收。真实截图用 `zoomToAllPrimitives()` 后再 `python scripts/audit/gui-shot.py`（`zoomToBoardOutline()` 会把板外机械轮廓裁出视口；截图见 `design/pcb-g4a/13-g4a-gui.png`）。
- **证据**：`design/pcb-g4a/README.md`、`03-g4a-placement-plan.json`、`04-g4a-apply-result.json`、`05-placed-geometry.json`、`06-outline-layer-probe.json`、`07`–`10` stackup 探针、`11-drc-after-placement.json`、`12-pcb-netmap.json`（25网/97连接，与 E42 expected 逐键0 diff）、`13/14` 截图；L-084、B-23/E45、执行表 §28。


---

**P92 · PCB 摆放 preflight/spec 落地与 EDA 只读快照坑（2026-12-20/21，L-088，E46）★PCB 规则/布局**

- **分层**：`placement-spec`（意图+器件坐标/rot/簇/交互/17 邻近关系/waiver） + `geometry-snapshot`（实际或计划焊盘 bbox/文字/孔）→ `scripts/lib/pcb-preflight.js` 纯函数；规则 canonical `rules/pcb-placement-rules.yaml`（version 3）→ `rules/pcb-placement-rules.json`（`python scripts/lib/pcb_rules_to_json.py` 生成，Node 无 YAML 依赖）。`schemas/pcb-placement-spec.schema.json` 为 draft2020-12，用 Python jsonschema 校验。
- **断言**：`runPcbPreflight(spec,snap,rules)` 返回 `{ok,errors,warnings,infos,waived,rejected_waivers,decisions,counts,by_error_code}`；error/warning 带 `rule/code/priority/severity/refs/detail`；L0 板内/keepout；P-01 丝印带 `字高×1.4+0.30`；P-01b 用排针焊盘中心均值算排距；P-02 簇半径/间距 WARN；P-03 2D edge_max `min(8.5,短边/3)=8.4667`、按钮走廊忽略 header；P-04 用**同网正确 pin 对**的 pad 外缘 AABB；P-05 按 `alignMode`/rotation 估算文字框，隐藏文本不计、重叠任意焊盘即 ERROR；L3 AI waiver 必须有 reason+evidence，L1 `approved_by='ai'` 被拒并进 `rejected_waivers`，L1 `user` 带证据才 waived。`resolveConflicts` 输出 3 条 `decisions`（P-01b>P-01、P-04>P-02、P-05>P-01）。
- **坑1：旋转焊盘尺寸必须交换**。`pcb_PrimitivePad.getAll()`/`getAllPinsByPrimitiveId` 的 `pad['RECT', w, h]` 是**未旋转**局部尺寸；实际旋转在 `pad.rot`（如 C5 rot270 → `p.rot=-90`）。算 AABB 必须 `if (round(p.rot)%180===90) [w,h]=[h,w]`；否则会把旋转后的 C5/R3 等算成横宽，邻近距离/间距皆错。只读探针 `scripts/audit/pcb-snapshot-probe.js` 已按此导出 mm 快照（`design/pcb-g4a/geometry-snapshot-v1/v2-actual.json`）。
- **坑2：spec/规则不要只留在文档代码块**。E46 之前 YAML 只在 `docs/pcb-placement-rules.md` §4.3 示例，`rules/` 无文件、仓库无 `pcb-preflight.js`/spec；落地后真实文件才可被 Node/Python 读取/回归。测试断言 `yaml == json` 防漂移。
- **apply 内联**：EDA `--code-file` 不 require 本地 JSON/YAML；`gen_esp32c3_pcb_g4a_v2_apply.py` 把 spec + planned snapshot + rules JSON + preflight.js 源码全部内联到 `scripts/build/esp32c3-pcb-g4a-v2-apply.js`；顶部先 `runPcbPreflight`，`!ok` 即 return `{stage:'preflight',error:'PCB_PLACEMENT_PREFLIGHT_FAILED'}`（不 create/modify/save）；通过才 guard doc=PCB/26 件/4层/1板框/2机械/4孔 → 写坐标/旋转 → 隐藏可见 attrs → save → 回读。
- **隐藏导入属性**：PCB 导入后 `pcb_PrimitiveAttribute.getAll()` 79 个（Footprint 26、Designator 26 可见、Device 26、Name1）；`pcb_PrimitiveString.getAll` 0。`await eda.pcb_PrimitiveAttribute.modify(id,{valueVisible:false})` 可隐藏全部可见 Designator；等待+save 后实际快照 `texts=0, strings=0`。**隐藏自动文字 ≠ 丝印设计完成**，G4a-v2 的 P-05 是 `P05_NO_VISIBLE_TEXT` 空通过；G4b 仍需加板名/逐脚名/按键/LED/警告并用真实字符串 bbox 复核。
- **G4a-v2 实测**：写前工程备份 `design/backups/esp32c3-pre-pcb-g4a-v2/`（9 文件哈希）；apply `ok:true ... mismatches:0, visibleAttrCount:0`；实际回读 `preflight-v2-actual.json` `ok:true,errors:0,warnings:15`（全部 P-02 L4）；17 项 P-04 均 ≤ limit（C4→U2.2 0.533mm/2，C2 0.276/5，C7 3.172/5，R7 4.579/5，R10 0.638/5，R8 0.471/5，R9 0.293/5）；独立几何审计：最小焊盘间距 0.182mm（C4.1 vs U2.3）、最小板边 0.343mm（R7.1）、孔≥1.759mm；网表 25/97/26 diff0；DRC 仅 105 未连接（111−6NC，未布线不是 DRC0）。
- **验证命令**：`node scripts/lib/pcb-preflight.test.cjs`；`python -m unittest tests.test_pcb_placement_rules -v`（10 tests：v1 16 errors、v2 0 errors、P-01/P-01b/L0/P-04/P-05 负例、waiver 权限、schema、YAML==JSON、网表）。证据见 `design/pcb-g4a/{preflight-v1,preflight-v2-actual,geometry-snapshot-v2-actual,22-v2-geometry-audit,19-g4a-v2-apply-result}.json` 与 `23/24` 截图。
- **边界**：G4a-v2 仅摆放；G4b 布线/铺铜/真实丝印未开始；E45 四层物理叠层仍 OPEN；2层/G5/G6 未开始。


---

**P93 · PCB 丝印检查别只查属性文字：封装内置 Top Silk 要从 FOOTPRINT 文档取（L-089 更正）**

- 现象：G4a-v2 `pcb_PrimitiveAttribute.getAll()` 可见 0、`pcb_PrimitiveString.getAll()` 0、`pcb_PrimitiveLine.getAll()` 0，但板上仍有大量黄色丝印外框压焊盘/互压；`P05_NO_VISIBLE_TEXT` 被误当丝印合格。实际是封装自带 `POLY layerId=3`（Top Silk；Bottom Silk 为4）图形，位于 `.epcb2` 嵌入的 `FOOTPRINT` 文档（当前 11 个封装，含 L/ARC/CIRCLE）；`pcb_PrimitiveComponent.getState_Footprint().uuid` 指向该文档。`pcb_PrimitiveComponent.getAll()`/`getAllPinsByPrimitiveId` 不暴露 silk 图形，`pcb_PrimitiveLine.getAll()` 只含独立走线。
- **读取/POLY 格式**：`.epcb2` 每行 `header||body|`（`rstrip('|')` 再 json.loads）。FOOTPRINT 文档里的 POLY 路径有 3 种：`[x,y,'L', x,y, x,y,...]`（L 后可跟多对坐标，不是仅一对！）；`[x,y,'ARC',sweepDeg,endX,endY]`（按扫角采样圆弧；C0805 四角 90°）；`['CIRCLE',cx,cy,r]`。局部坐标 mil；按组件 `(x,y,angle)` 旋转平移（world=anchor+R_ccw(angle)*local；C1 rot270 示例 pin1(-39.37)→y+39.37mil），×0.0254→mm。可用 `scripts/audit/pcb-footprint-silk-audit.py`。
- **距离口径**：丝印是**线状墨迹**，不是整块 bbox。`clearance_mm = seg_rect_dist(中心线段,焊盘外框) − 线宽/2`；负值=墨迹压入焊盘，0=相切。焊盘用真实回读 bbox（矩形/旋转90后仍轴对齐）；不要用整块封装丝印 bbox（它包住焊盘/中间空白，会误判）。同面比较；跨面 top silk/bottom silk 分开。
- **本板实测（`design/pcb-g4a/29-footprint-silk-audit.json`，570 段；线宽0.15/0.1524/0.2/0.254/0.5mm）**：36 组 POLY×它件焊盘重叠（61 段对），15 个丝印归属器件/10 个被压焊盘归属；最差 C4 silk→U2.3 −0.127、J3→C3/C4 −0.127、LED2→R6.2 −0.127、C6→U1.1 −0.0667、C7→U1.5 −0.0667；不同器件丝印互压 225 段对、13 对（最差 −0.254：C3/J3、C4/J3、J2/LED2）。各封装自身丝印到自身焊盘均>0（0603/0805 约0.122–0.152，LED1 0.0535、U1 0.0526、J1 0.0716）→ 是**器件过密/外框伸出压邻件**，不是封装自相重叠。
- **试算规则（L-090 用户调整，docs/pcb-placement-rules.md §8；暂定，后续可改）**：**跨器件**丝印↔其他焊盘、不同器件丝印互压：`c<0.15mm` ERROR（底线）、`0.15≤c<0.20mm` WARN、`c≥0.20mm` 绿区；**同一封装自身丝印是嘉立创库自带**（除非自行改器件），只记 informational，不作为摆放违规。YAML `P-05b` status=`provisional_trial_user_2026-12-21`，当前仅 `pcb-footprint-silk-audit.py` 试算（0.15/0.20），尚未接入 `pcb-preflight.js`；新阈值下当前板 65 个跨器件丝印→焊盘 <0.15（36重叠+29净距不足）、11个0.15–0.20 WARN；跨器件丝印互压15对 <0.15。在 P-05b 接线前不要把 `P05_NO_VISIBLE_TEXT` 当成丝印验收。


**P94 · 方向性接口净距：按朝向最外侧材料选 silk-silk / silk-pad / pad-pad（L-091，试算）**
- 规则：不要把所有跨器件丝印→焊盘配对一把抓；对每对器件先定接近轴（锚点差主导 x/y），取两者在垂直方向的投影重叠带，在带内看每个器件朝对侧的**最外侧材料**：丝印墨迹比焊盘外→silk，否则→pad。silk+silk 量 silk-silk；silk+pad 量 silk-pad；pad+pad 量 pad-pad。阈值暂0.15底线/0.20绿区（YAML P-05b provisional）。
- 坑：不能拿整侧最大丝印范围判“有丝印”。本板 U1 的 pin1 小圆/模块内部轮廓在引脚内侧，会出现整侧 extents 显示 silk，但实际朝向左侧电阻的最外侧是焊盘；按投影带内最外侧才正确（R7/R8/R10→U1 必须报 silk-pad -0.0111）。`scripts/audit/pcb-interface-clearance.py` 实现在 `29-footprint-silk-audit.json` 的 `silkSegments` + 实际 geometry snapshot 上；`30-interface-clearance-v2.json`：325 对，23 ERROR（15 silk-silk+8 silk-pad），0 WARN，302 green。该脚本目前仍只读试算，未接入 preflight；自身库丝印只记 informational。


**P95 · G4a-v3 重排实操：先电气/机械，再用方向性丝印 + 放置密度优先级权衡（L-092）**
- 用户新增 P-06/L2b：元件/丝印密度相对均匀，优先把非强绑定小器件放在两排针之间中部；元件摆放优先于丝印美观；P-05b<0.15mm 视为“无丝印空间”的可行性否决→在L0–L2内调元件（旋转/位移），不牺牲P-04/P-01b；0.15–0.20mm WARN可接受，不追绿区。优先级 L0>L1>L2_usability>L2b_placement_density>L3_readability>L4_aesthetics。
- 实际重排方案（26件，未改封装）：C1/C2 放到 U2上下中部（水平 rot180）；C3/C4竖放U2右侧（rot90）；U1右移0.56/下移0.025，R7随之右移；C6/C5/C7/R7/R8/R10左侧链；LED1/2与R5/R6右移；SW1右移10.2、SW2右移17.6；R3/R4 x23.95并下移，R9转竖向(24.2,49.73,270)。结果：方向性 P-05b 0 ERROR/12 WARN/313绿；P-04 17/17；P-02/P-03 warnings18（SW1边距+走廊 WARN）；DRC 105未连、无Clearance（首次因C6顶焊盘0.28<0.30有2条板边间距错，整体链下移0.025→边0.305，清除）。
- **坑**：不能只看“全部丝印→焊盘”宽口径；方向性接口需取投影带内朝外最外侧材料，且整侧最大范围会被U1 pin1圆点误导。水平放置 C5(0805) 在左侧会与 U1 焊盘重叠且 pad 越板边，只能竖放；C6顶焊盘需≥0.30板边，会把整条左侧链/P04余量压到极限（R7→EN4.999/5）。C6封装丝印仍微越板顶0.08mm/C6/C7左边0.03mm，未改库，需板厂裁切或后续处理。P-05b仍是audit试算，未接入js preflight。


**P96 · PCB 项目内封装丝印编辑（A-plan：被动器件标记区分，L-095/L-096/L-097）**
- **只在工程库副本上改，不动系统库**：`lib_Footprint.openInEditor(footprintUuid, projectLibUuid)` → `waitForDocumentReady` → `sys_FileManager.getDocumentSource()`（这是编辑器完整源，约30KB）→ 改 `POLY` layerId=3 行 → `lib_Footprint.updateDocumentSource(uuid,projectLibUuid,next)` → 等1s回读 → `closeDocument(tab)`。
- **关键坑**：`lib_Footprint.getDocumentSource(uuid,projectLibUuid)` 对工程库副本可用但 `updateDocumentSource` 返回 false；必须先 openInEditor。`LIB_Footprint.get` 返回的 libraryUuid 可能仍是系统库uuid，不能直接用于 PCB 元件创建。删除/精简 POLY 后工程 `.epcb2` 会出现墓碑行 `header|||`；解析 silk 的 Python 审计脚本必须跳过空 body，否则 `json.loads` 崩。
- **被动器件标记 profile（已验证并回读）**：电容为**垂直焊盘轴线的竖短线** `path[0,-L/2,'L',0,L/2]`；电阻为**沿焊盘轴线的横短线** `path[-L/2,0,'L',L/2,0]`。长度随封装增长：C0603：3mil宽/16mil长；C0805：4mil宽/20mil长；R0603：3mil宽/16mil长。实际坐标换算：1mil=0.0254mm，故0603长0.406mm、0805长0.508mm。只改 layerId=3；焊盘/阻焊/装配层不动。
- **可复用脚本**：`scripts/build/esp32c3-pcb-passive-silk-markers.js`（内联 PROFILE；通过 lceda-pro invoke --code-file 运行；返回 `ok:true` + 每个封装的 markers/lenMil）。历史第一版是统一中心tick脚本 `esp32c3-pcb-g4a-v4-footprint-trim.js`；后来按用户反馈升级为有方向/按封装的标记 profile。改后必须保存 PCB、重跑 `pcb-footprint-silk-audit.py` + `pcb-interface-clearance.py` 确认方向性 P-05b 未回归，并目检。
- **边界**：这是显示/焊接标示层简化，不等同于完整位号/极性丝印；G4b 仍需补回最小可读标识并按 PL-22 参考值复核。不要用该脚本改系统库或 LED/连接器/模组本体丝印。


**P97 · 板框/机械折线修改与快照探针单位坑（L-099 G4a-v5）**
- **改板框必须传 IPCB_Polygon 对象**：`pcb_PrimitivePolyline.modify(id,{polygon: rawArray})` 会返回对象但回读 polygon 完全不变（静默 no-op）；正确写法：`const poly=eda.pcb_MathPolygon.createPolygon(["R",0,1960.6299,1000,1960.6299,0,0]); await eda.pcb_PrimitivePolyline.modify(id,{polygon:poly}); await save();`；mil↔mm：49.8mm=1960.6299mil。机械层14同类矩形（模组体/天线区）同步用 createPolygon 下移 3.2mm（125.9843mil）。**改后必须回读 `getState_Polygon().getSource()`，不能信 invoke ok / modify 返回对象。**
- **快照探针 `getAllPinsByPrimitiveId()` 字段坑**：返回 pin 的 `pad` 对 `ELLIPSE/OVAL` 是 `[type,width_mm,height_mil]`（如 J2 圆焊盘 `["ELLIPSE",1.7,66.9]`、NPTH `["ELLIPSE",0.056,2.2]`），`RECT` 才是两维 mil；旋转字段是 `p.rotation` 不是 `p.rot`，90/270 要交换 w/h。原探针统一×0.0254 且未读 rotation，会把 1.7mm 圆焊盘算成宽0.0432mm（已有 v2–v4 证据保留历史，v5 起修正）。
- **9+9 排针同步流程**：原理图删旧器件/旧线→建 `PZ254V-11-09P` 新器件和 18 根带 net 的 Wire→`sch_Document.save()`；切 PCB 调 `pcb_Document.importChanges(undefined,true)` 后 `save()`，回读确认 J2/J3 变为工程库 `HDR-TH_9P-P2.54-V-M(d7fa6fb3f0571851)`。导入后新属性默认可见，需隐藏。排针/U1 丝印间距不足时优先调整排针 y（对称同时下调0.20mm），跑 `pcb-interface-clearance.py` 复核全绿。
- **实测 v5 关键值**：板 25.4×49.8、U1 y42.7、J2/J3 `(5.08/20.32,23.89,90)`、方向性 325 绿 0 错 0 警、preflight 0 err/22 warn、DRC 仅105未连、网表25/97三方逐键一致。


**P98 · G4b 手工布线 API 与最小 DRC 约束（L-100）**
- **走线**：`eda.pcb_PrimitiveLine.create(net, layer, startX, startY, endX, endY, lineWidth, false)`，坐标/线宽单位 mil（mm×39.37007874）；Top=1、Bottom=2、Inner1=15、Inner2=16。多段同网逐段 create，端点相接；交叉处会被原生分割。**过孔**：`eda.pcb_PrimitiveVia.create(net,x,y,holeDiameter,diameter)`；本板DRC最小 viaSize 为**外径≥0.5mm、孔径≥0.3mm**（0.45/0.25会报Physical Error）。**删除重建**：`pcb_PrimitiveLine.delete(ids)`/`pcb_PrimitiveVia.delete(ids)` 可批量清空后重布。
- **本板实测 DRC 最小间距**：Track↔Track ≥0.102mm；Track↔TH Pad ≥0.152mm；Track↔Hole ≥0.176mm；SMD Pad↔Via ≥0.152mm；铜到板边≥0.30mm。**via-in-pad/过孔压器件本体禁止**；过孔与相邻焊盘/孔要留足半径+间距。
- **布线优先级（参考 skill）**：RT-03 时钟/差分/模拟→一般信号→电源→地；GND不按信号拉线，按CU-13铺铜+就近地孔；RT-04 四层板内层不走普通信号（本板当前4层均SIGNAL、E45叠层OPEN，需先确认L2地/L3电源）；RT-11 禁直角/锐角/非45°斜线；RT-16/17 禁via-in-pad；RT-33 小封装阻容腹下禁穿线/过孔压本体。ESP32-C3原生USB为FS，不套USB2 HS 90Ω表，但仍应短/对称/等长。
- **本轮坑**：Bottom走线要避开**所有TH焊盘/安装孔**（J1 shell GND、J2/J3、H1/H2）；H2(22.4,3)Ø2.2mm使DM_IN不能直穿x22.4附近；CC1/CC2若走Bottom会与DM_IN的U形绕行交叉，改全程Top独立走线后DRC干净。DRC `Connection Error` 数按未连焊盘计，已布6网14个焊盘使105→91；仍有91未连不是DRC0。


**P99 · G4b 圆弧拐角与差分对/等长实操（L-101）**
- **圆弧**：`eda.pcb_PrimitiveArc.create(net,layer,startX,startY,endX,endY,arcAngle,lineWidth,1,false)`；TWO_POINT_ARC模式=1。90°拐角圆弧：按入/出向量叉积 cross>0 取 `arcAngle=+90`，cross<0取`-90`；圆弧起止点=拐点沿入边退r、沿出边进r；直线端点同步裁到起止点；r取0.15–0.4mm，r要小于相邻短段约0.45倍。可在脚本中批量fillet，先删旧Line/Via/Arc再重建。
- **差分对**：`await eda.pcb_Drc.createDifferentialPair(name,positiveNet,negativeNet)`→true；`getAllDifferentialPairs()`回读 `{name,positiveNet,negativeNet}`。创建后DRC会按默认长度容差 **≤0.254mm** 检查并报 `Differential Pair Error`（DifferentPairLengthError），必须实际等长，不可忽略。网络长度：`await eda.pcb_Net.getNetLength(net)`（mil）×0.0254=mm。
- **等长手法**：短的那根做蛇形（只在本网已占通道的空白侧），弧半径0.15–0.25mm；长度差用DRC实测迭代，勿只按曼哈顿长度。注：`pcb_Net.getNetLength` 会包含圆弧实际长度；差分对DRC的`width`为长度差mm。
- **中心对齐**：R4上移0.078mm后 R4.2 与 U1.13 同为y=41.201mm，`USB_DM` 才能纯水平；移动R4后需更新placement-spec-v5/geometry-snapshot/preflight/几何审计与测试。
- **避穿焊盘间隙**：USB_DM_IN 原Top y4.4穿过R2两焊盘间，改从R2.2上方 y5.83 外侧绕行；设计前用焊盘bbox检查路线是否落在同一元件两pad之间，能绕外侧就绕。
- **最终回读（Tier1）**：55直线+40圆弧+6过孔（Ø0.5/孔0.3）；差分对2组；长度 USB_DP_IN58.120 / USB_DM_IN57.948（差0.172mm）、USB_DP3.746 / USB_DM3.746（差0.000）、CC1 8.798 / CC2 8.298mm；DRC仅91未连接，无间距/物理/差分对错误。


**P100 · 连接焊盘中心对齐启发式（L-102）**
- **判定**：对同一网络的所有焊盘取中心 (cx,cy)。若两个要直接互连的焊盘 `|dx|≈0`（可竖直线）或 `|dy|≈0`（可水平线），或者当前走线只有1–2个折弯，则可把其中一个**无源/非结构小器件**平移极小量，让该坐标严格相等；常见于 LED 串联电阻、上拉/NC电阻↔模组引脚、去耦电容↔LDO/模组电源脚。
- **操作前**：先按焊盘中心找候选，确认移动量（如0.002–1.2mm）不碰板边/邻近焊盘/丝印/结构件，不牺牲P-04/P-01b/P-05b；一次只动最小必要器件。
- **操作后**：`pcb_PrimitiveComponent.modify(id,{x,y,rotation})`→`pcb_Document.save()`→`pcb-snapshot-probe.js`回读→更新placement-spec/preflight/geometry audit→`pcb_Drc.check`→测试。本次实测 R8+R0.9、R10+1.199、R9−0.076、C4−0.3、C6−0.32、C7 x+0.053、R5/R6 y+0.004（经一次+0.002回读后再+0.002）后pads中心精确相等；DRC/preflight无回归。
- **反例/不可硬移**：C3对齐U2.3会挤压C4.2 GND焊盘；R3对齐U1.14会撞R4.2；不能为了对齐破坏L0/L1/间距。R4/C4/C6/C7/R5/R6/R8/R9/R10属于可移动小器件；U1/U2/J1/J2/J3/结构孔先锁定。


**P101 · 差分同层优先与原理图新增ESD/导入流程（L-104）**
- **USB_DM_IN同层化**：避免差分线 Bottom→Top→Bottom 的中途换层；J1/R4为SMD Top，靠近连接器/电阻各放一个换层过孔，长距离尽量在同一内/底层走。Bottom走线只需避让TH焊盘/NPTH孔（J1 shell GND、J2/J3、H1/H2）；SMD顶焊盘（R2等）不阻挡Bottom，不必为“绕R2焊盘”回到Top。改后USB输入对过孔由4个降到2个，长段全在Bottom，长度与等长不变。
- **原理图新增两脚ESD**：`lib_Device.search('PESD5V0S1BL')`→`sch_PrimitiveComponent.create({uuid,libraryUuid},x,y)`→`modify(id,{designator})`→`getAllPinsByPrimitiveId`取world pin→`sch_PrimitiveWire.create([x,y,x±50,y],net)`连目标网络和GND；`sch_Document.save()`→`sch_Drc.check(true,false,true)`；实际D2=+5V/GND，D3=USB_DP_IN/GND，D4=USB_DM_IN/GND；网表29器件/25网/103连接。
- **导入**：`pcb_Document.importChanges(undefined,true)`→true后新增3个DFN1006封装（自动落在板外，需手动移入板内并隐藏属性）；导入不会自动布线或重排，保护器件需另行布局布线；新器件入网后DRC未连接数增加（99）。

**P102 · 用立创商品数据手册入口取“具体料号”PDF（L-114，2026-12-22；无专门 API，SSR 页面解析 + 原厂回退）**
- **API 现状**：`lceda-pro doc api --search datasheet` / `--search 数据手册` 在公开 `eda` 命名空间均为 0 结果；CLI 无 datasheet 子命令；`doc external` 在 render 下返回 `COMMAND_SPACE_NOT_READY`。不要宣称有官方“取手册 API”。
- **推荐首选**：`eda.lib_Device.getByLcscIds('C2687116')`（或 `search`）返回对象里 `otherProperty` 是**对象**；`otherProperty.Datasheet` 为立创数据手册页 URL。不要把 `otherProperty` 当 JSON 字符串反复 `JSON.parse`（会得到 `[object Object]`）。
- **下载链路（已固化 `scripts/audit/lcsc-datasheet.py`）**：请求数据手册页必须带浏览器 `User-Agent` 和 `Referer: https://item.szlcsc.com/`（默认 Python UA 得 405）；解析 HTML `<script id="__NEXT_DATA__">`，取 `props.pageProps.webData.productRecord.pdfFileDetailVO.fileUrl`（可带 `urlSign`），或遍历 `fileTypeVOList[].detailVOList[].fileUrl`；拼 `https://atta.szlcsc.com` + 路径（+sign）下载，校验 `%PDF` 头。实测成功：USBLC6-2SC6 C2687116、SMD0805P050TF C438897、AMS1117-3.3 C2891839、ATmega328P-AU C14877、CH340C C84681、1N4148WS C909968、PM2.54 排母等。
- **坑/回退**：部分料号 `otherProperty.Datasheet` 为空字符串（实测 C717054 LM66100DCKR、C9900014631 SS14）→记录 `NO_DATASHEET_LINK` 并回退原厂资料（LM66100 用 TI `https://www.ti.com/lit/ds/symlink/lm66100.pdf`/SLVSEZ8A），不要猜 atta 路径。SSR 页面不是稳定 API，改版/被拦时按脚本报错人工处理。
- **读手册救电路的两例**：(1) TI LM66100 §8.3.2 / §9.2.2.1：单路防倒灌要把 CE 接 VOUT；双颗交叉 CE 的 ORing 在两输入长时间相等时可能两颗全关——本项目 USB 5V 与 VIN≈5V 正撞坑，改为 USB 单颗 CE=VOUT + VIN 用 SS14；(2) CH340C 手册 p2/p3 明示 UD+/UD− 不额外串阻→删除原 22Ω R1/R2、直连 U2.5/U2.6，并给 VCC 加 100nF。经验值不能替代具体料号数据手册。

**P103 · 原理图 apply 的工程 ID、恢复模式与属性/文本坑（L-114 实测）**
- **`--args projectId` 必须与目标 `--session` 的当前工程一致**：曾把 scratch 副本 projectId（dbbd…）传给 live 会话；脚本 preflight 读的是 live 活动页却被当作目标，删除旧线/R1/R2 成功后 Source.add 报 `PROJECT_NOT_FOUND dbbd…` 中止（未 save）。**任何批量写前先取 `dmt_Project.getCurrentProjectInfo().uuid` 核对**，不要复用别的工程 args。失败后立即比对磁盘 `.esch2` SHA-256 与备份：本次 live 内存脏 16 件/16 线但磁盘哈希仍与备份一致（尚未 save）。`closeDocument+openDocument` 不会丢弃内存脏态；不要在未核状态时反复删建。
- **恢复模式**：给 apply 脚本加 `resumeAfterDelete:true`（跳过旧件检查/删除，只做“add 组件→回读引脚→属性→建线/flag→回读→save”）；本次 live 续建后 38 件/41 线、DRC 仅 C7 ATTRMATCHCODE、save true，最终 40 网/177 连接。脚本默认应优先用当前工程 uuid，args 仅显式测试覆盖。
- **`Text.modify` 的异步/覆盖**：`sch_PrimitiveText.modify(id,{content})` 单传 content 未生效；带 `{x:t.x,y:t.y,content}` 生效；紧接 `Text.create` 时一次 modify 的更新可能仍是旧值→需等待 ≥1.5s 并在 create 后再读回/重施。注释脚本本轮用等待+复核修复。
- **测试点 Name 隐藏**：对 C238131（5019）TP Name 同时传 `{value,valueVisible:false}` 未生效（回读 vis:true）；**单独再调一次 `modify(id,{valueVisible:false})`** 才隐藏。电阻 R10/R11 的 Name 保持库默认 `={Value}`；强改 `={Manufacturer Part}` 会报 ATTRMATCHCODE。同理 F1/U5 改静态 Name（无 Value attr 时）也会 ATTRMATCHCODE，保留库默认 `={Manufacturer Part}`、用图纸注释说明功能。
- **wire-audit 看的是隐藏 `Global Net Name` attr 的坐标**：把 netflag 可见 `Name` 挪开躲线后，wire-audit `labels.diffNetRectHit` 仍按隐藏 `Global Net Name` 的旧 x/y 报命中；须把同一 flag 的 `Global Net Name` attr x/y 也改到新位置（不改 value/net，实测 VBUS_IN 成员不变、DRC 0）。基线 P1 的既有 GND@740,390 命中仍为 1，不新增即可。
- **单脚-单 flag 与树**：本项目的 24/14/22 个新线组按“首段 create([seg],net)，其后 create([seg]) 不带 net”连接成树；单脚-单 flag 保持直线（除焊盘相邻/异网导线阻挡的 J7 电源脚，已在 wires[].note 写明 AGENTS 15 例外②）。`check-coincide`/graph/wire-audit 全 0 后再 save 与 format validate。
- **验收口径**：`snapshot` 的 `componentCount` 是把本页多类图元都算入；实际器件看 designator 列表。DRC 0 不能代替渲染目检：本轮靠 renderRegion 发现 C12 与 +3V3 回环相撞、C13 GND 压 SW1 文字、J7 注释压 J5 料号并逐一改位置。

**P104 · L-115 画后 7 条反馈：活页可读性审计清单与新断言（2026-12-22，只读实读 + 补规范）**
- **先分清“电气通过”与“可读性通过”**：`wire-audit` / `wire-graph-audit` / `check-coincide` / `DRC 0` 只覆盖导线-导线、引脚/标签重合、官方 DRC；**抓不到** 导线穿器件本体（实测 U2.13 DTR `[905,385→965,385]` 穿过 C11 本体）、电源网用普通 Name（U1 +5V Name、P3 共 17 个电源/地 Name）、框内偏上（P1 c1 dy=+111.5、P2 c2 dy=+157.5 等）、从属电容/上拉成孤岛（C10→F1 gap 100、C12→U3 gap 131.5、R10/R11→J7 gap 137.9/168.0）、既有库件字号非默认（C6 Designator=6.75、C7 Designator=6.75、U2 Designator/Name=6.75）、晶振各脚各一个同名桩（XTAL1 三个单段 WIRE 各 1 label）。不得把 0 error 当总体验收。
- **活页实读方法（只读，不改工程）**：用 `sch_PrimitiveComponent.getAll()` 取所有 `componentType==='netflag'` 的 id，再从 `sch_PrimitiveAttribute.getAll()` 中剔除 parent 属于 flag 的 `Name`，剩下的可见 `Name` 才是导线文本标签；probe 要同时取 `fontSize`（`attr.fontSize` 可为 6.75，无值才是 null）。本次证据：`design/uno-improve/evidence/l115-live-probe.json`、`l115-issue-findings.json`、`l115-issue-facts.txt`。
- **新增断言（`scripts/lib/preflight.js`，测试 `node scripts/lib/preflight.test.cjs` PASS）**：`assertSpecialNetSymbols(labels, flags, opts)`（`POWER_NET_USES_NAME_LABEL` / `SPECIAL_NET_WRONG_FLAG_TYPE`）；`assertLocalNetSharedTree(net, localPins, groups, labels)`（`LOCAL_NET_NOT_SHARED_TREE` / `LOCAL_NET_LABEL_COUNT`，同一本地簇同网引脚须同一 WIRE 组、仅 1 个可见 Name，跨区用分支/端口）；`assertClusterProximity(targets,{maxGap:80})`（`COMPONENT_CLUSTER_TOO_FAR`，pin hull 距离代理）；`assertFrameCentering(points, frame)`（`FRAME_CONTENT_NOT_CENTERED`，容差 `max(25,10%×框宽/高)`）；`assertWireBodyClearance(segs, comps)`（`WIRE_CROSSES_COMPONENT_BODY`，优先真实 `bodyBBox`，缺省 pin hull+4pad；端点接该器件 pin 的段豁免）；`assertDefaultFont` 已有，但须在**落盘后对全页全部现存器件**（含隐藏 Name）跑，不只新簇 CREATE。测试已含本次真实坐标：C11×DTR、C10→F1、P1c1 偏上、XTAL1 双独立桩等。
- **人工审查项**：① 跨主要元件两侧同网不绕半圈——U3 +3V3 大环是反例、U5 CE→VOUT 绕 pin4/5 少连接侧是允许例；② 跨区专用分支/端口是否语义清晰（晶振本地共享树 + 分支末端放 XTAL1/XTAL2）；③ 从属映射（C10→USB 保护簇、C12→U3、R10/R11→J7）与 proximity 阈值复核；④ 电源轨/去耦与同侧信号/文字的净空（C11/C6 右移并延长 +5V 轨后需渲染目检）；⑤ `assertWireBodyClearance` 的 pin-hull 代理对连接器耳/壳线有假阳性：本次它对 P1 J1 耳 GND 环 `[345,310→345,290]` 也报了 `WIRE_CROSSES_COMPONENT_BODY`，但 J1 真实本体/耳部需用 symbol `bodyBBox` 复核，不能直接当缺陷；若调用者能提供真实 `bodyBBox` 应优先传。
- **修复流程（本轮未改图，登记 B-27/E48）**：先全页补齐特殊网 netflag（含存量，不仅要改 U1 +5V）；晶振 Y1/C3/C4 本地连线成树 + 单可见标签 + 分支末端标签；C10/C12/R10/R11 回归所属簇；拆 U3 +3V3 大环（就近 Power/标识）让 C12 能直接靠 U3.3；每框按内容 bbox 整体重居中；C11/C6 右移、延长 +5V 轨并复核 DTR 文字/线净空；全页 Designator/Name fontSize→null（U2/C6/C7 等）；落盘后跑新断言全页 0 error + netMap 逐键/`snapshot`/`wire-audit`/graph/coincide/DRC + renderRegion 目检。规范全文见 AGENTS 17（修订）+ 23（新增），审查映射见 `design/uno-improve/L115-post-drawing-review.md`。

**P105 · L-117/E48：长 invoke 超时/并发 probe 污染、stop 重启回滚、headless 落盘与跨路径 `.esch2` 陷阱（2026-12-22，实测）**
- **现象**：在旧用户可见窗口对 live 跑 `uno-e48-apply.js`（约 300+ API 次 + sleeps，scratch headless 同一脚本约 90s/页），540s 返回 `REQUEST_TIMEOUT`（`cause.executionState=UNKNOWN_OR_STILL_RUNNING`，代码未中断、结果丢弃）。我未确认结束即发只读 probe；probe 的 `activateDocument` 切换活动页与仍在执行的写脚本交错，导致 live **内存**出现跨页脏（P1 comps 38→23、wires 41→18；P2 wires 19→22；P3 wires 89→91 等），磁盘 `.esch2` 因未到 save 仍 17/17 与备份 SHA-256 一致。**教训：同一会话有长 invoke 未确认结束时，绝不能再发任何 invoke（哪怕只读 probe 会切页）；REQUEST_TIMEOUT 后先查磁盘哈希/等/停服务，不可并行探测。**
- **恢复**：`lceda-pro stop` 可停掉卡住的 server（`session list` 变空）；从 pre-E48 备份完整复制回 live 目录（逐文件 SHA 相同）；随后 `lceda-pro open --path <live eprj3> --headless true` 在 live 同路径重新打开，运行同一脚本：P1 82.1s、P2 46.9s、P3 42.0s 均 `v.ok=True/errors=[]/drc=[]/save=True`。关闭 headless（`session close --destroy true`）再 `open --path <live>` 可见窗口，probe 返回 38/41、29/20、47/84、1/0、DRC []，正常。**长脚本优先 headless 在目标路径运行；完成后重开可见窗口；不要直接沿用旧可见 stuck 会话。**
- **不要跨路径搬 `.esch2`**：曾将 scratch（路径不同，projectId `26bad…`）保存的 `.esch2` 拷到 live 路径（projectId `0651…`），`format validate --lenient` 4/4 仍 `ok:true`，但 live 打开后图页报“请先 openDocument/获取所有器件失败”、可见窗口 probe 超时；说明本地工程 `.esch2` 含路径/UUID 绑定。已从备份回滚，并只在 live 自身 headless 会话写/保存。最终盘文件全部由 live 会话 c739… 写出（哈希 `evidence/e48-disk-final-files.json`）。
- **实现坑（本轮 headless 调试）**：① `sch_PrimitiveComponent.modify` 对 `componentType==='netflag'` 报“仅当器件类型为元件时允许修改”→ 移 netflag 必须 delete+createNetFlag（类型按网名：GND→Ground 其余 Power；创建后还需找 Name attr 设 `valueVisible:true`，按原位置设 x/y，Global Net Name attr 也随位移）。② shiftFrame 重建 wire 时 `LINE` 方向/顶点可能被归一化（如 `130,350→115,350` 变 `115,350→130,350`，组首段/段顺序变化）；旧组定位用**无序** `lineHas(a,b)`，不能假设方向；重建后每组 Name 数验收、旧线段全删净再建，否则叠线会合并组并 `SPLIT_WIRE_GROUP`/`ONENETNAME`。③ 删除旧线只删到匹配的一组不够：如旧 J7 A4/A5 stub 未删，新直连线与旧 stub 同网合并→两组各 2 个 Name → DRC ONENETNAME；所有旧 stub 都要列入删除并核对 groups 数。④ 渲染净空必须看**真实符号图形外扩**：C8 极板宽约 x428..452（pin hull±4 仅 436..444）；GND flag 放 x450 会压极板，改 x460 才清；C11/C6 穿过 DTR 是本轮原问题。⑤ 居中 bbox 应只计电路图元（器件/引脚/netflag/导线端点/可见标签），**不计自由说明文字/标题**；否则顶部 note 会把偏下电路“配平”成假居中；AGENTS 23㉖ 已明确并据此调整 P2 c1 不整体下移。⑥ 规避交叉须按所有同列/相邻信号 stub 全检查：U1 左侧信号 stub 端点 x500、右侧到 x960，AVCC flag 分支放 x950 会穿 D13(y525)，XTAL2 竖线 x205 会穿 C4 GND(y500)；修正为 x970 / x245。⑦ 多脚同网在相邻异网引脚（U1 pin3..6、J2 pin2..8）无法共用树时，允许各引脚组就近 Power/Ground flag（17 修订条款），但每处仍需渲染确认不压线/文字；不能为共享 1 个符号绕跨异网线。
- **最终验收**：live 可见重开 probe 与 headless 一致；`e48-final-P1..P4.png` + zooms；新断言仅 P1 J1 pin-hull 代理误报 1，其余全 0；既有四页 wire-audit/graph/coincide/DRC 全 0（P1 baseline rectHit 1）；netMap 逐键等同（40/177）。详见 `design/uno-improve/E48-remediation-report.md`。

**P106 · L-118：局部同网电容共享旗标与晶振基准布局——规范/机检一般化（2026-12-23）**
- **不是“有旗标/DRC 0”就行**：E48 后 C10 有独立 `VBUS_IN@75,570` 而 F1.1 已有 `VBUS_IN@150,560`；C7.1 有独立 `+3V3@190,350` 而 U3.4 已有 `+3V3@240,460`。旧规则 17 只说“优先共享”，缺强制机检。L-118 起 AGENTS 17/23㉙：同簇同网去耦/负载/滤波电容的非地端必须与目标器件/接口脚并入**同一 WIRE 组并共享该组唯一同网 Power 旗标**；只有异网引脚交错阻挡（U1 pin3..6、J2 +5V 间夹信号等）才可各局部组独立旗标并注明。正例实测：C10@(110,540) rot270 pin1(110,560)—Power VBUS_IN(150,560)—F1.1(180,560)，C10.2(110,520)—GND(110,500)；C7.1(150,320)—(210,320)—U3.4(210,460)—Power +3V3(240,460)，U3.2 左侧 +3V3(55,460) 保留。机检 `assertCapPowerFlagSharing(caps,groups,{targets})` → `CAP_POWER_FLAG_NOT_SHARED` / `CAP_POWER_TARGET_NOT_SHARED`（组内无同网 Power flag；或组内只有电容脚/缺 opts.targets 指定目标；E48 旧反例均命中）。
- **电容默认竖直是硬规则、覆盖存量重画**：旧规则 18 泛称“滤波/去耦电容一般竖直”，E48 保留了 C3/C4 rot0 横放；L-118 明确**晶振负载/模拟滤波电容也 rot270**：非地端（信号）在上、GND 端在下；GND 标识在电容正下方，上端落在水平信号线上；重画/审查晶振簇必须一并整改历史横放。**先取真实 world pin**：本库 22pF C3/C4 为 ±15 world 偏移（anchor y=555 → pin1 570/pin2 540），而普通 100nF/10µF 是 ±20；本轮 scratch 初设 anchor550 得 pin y565/535 与 Y1 y570 差5、检查失败，改 anchor555 才对。不要凭“锚点±20”假设；用 `getAllPinsByPrimitiveId` 实测。
- **晶振 Pierce 基准布局（AGENTS 23㉚）**：Y1 水平@ (150,570)（pin1 130,570 / pin2 170,570）；C3 竖直 (80,555) rot270，C4 竖直 (215,555) rot270；上端 pin1 均在 y570 水平 rail 上：XTAL1 `[80,570→115,570]`,`[115,570→130,570]` + 上分支 `[115,570→115,600]`，可见 Name XTAL1@(115,600)；XTAL2 `[170,570→195,570]`,`[195,570→215,570]` + 上分支 `[195,570→195,600]`，Name XTAL2@(195,600)；下脚 pin2(80,540)/(215,540) 垂直向下到 Ground@(80,500)/(215,500) rot0；标签 C3(95,555)/22pF(95,535)、C4(230,555)/22pF(230,535)；U1 侧 stub 保留。旧“绕右/下 x245/y460、x100/y460 竖线、C4 GND 线穿 XTAL2”等全部删除。机检 `assertCrystalLoadLayout(items)` → `CRYSTAL_LOAD_CAP_NOT_VERTICAL`/`CRYSTAL_LOAD_GND_NOT_BELOW`/`CRYSTAL_LOAD_NOT_ON_HORIZONTAL_RAIL`/`CRYSTAL_LOAD_ROUTE_NOT_HORIZONTAL`/`CRYSTAL_LABEL_NOT_ON_BRANCH`（输入 `{net,y1Pin,cap:{signal,gnd},gndFlag,segs,labels}`；路径 cap.signal→Y1 pin 全为 y=rail 的水平共线，标签在路径节点挂出的非路径分支端点）。
- **方法学结论**：①“同网共享优先于各放旗标”——局部能合并就不允许重复旗标；②“默认朝向/极性是硬规则”——覆盖存量/重画簇，不因是新画/旧画豁免；③“模拟/晶振用基准几何”——先摆标准拓扑再连线，不为连电容绕外围；④“规范必须配机检+活页审计+渲染目检”——新规则已入 `preflight.js` 与 `preflight.test.cjs`；本轮 live 证据 `l118-final-*`、`l118-disk-final-files.json`、`l118-visible-reopen-probe.json`。
- **结果/边界**：live P1/P2/P3 wires 40/19/84、comps 37/28/47、四页 DRC 0、netMap 与改前逐键相同（40/177）、format validate 4/4 ok；仅 P1 J1 pin-hull 代理误报1；未接入 generator/Python镜像；未改 PCB/BOM/未commit。详见 `design/uno-improve/L118-wiring-norms-report.md`。

**P107 · L-119：元件中心轴对齐的三层经验 + P-09 预检断言（2026-12-23，真实布局落盘）**
- **先区分两层经验**：既有 P100/R-04 是“相连焊盘”因走线直连/≤2折弯而对齐中心坐标，属 L1 电学；它并未覆盖“无直接同轴约束的器件为了整齐/读图成列成行”。本次补 P-09 布局整理层。
- **经验判据（按优先级）**：① L1 先对齐相连焊盘消折弯；② L2 同链横排共用水平中心线 y、同向竖排共用竖直中心线 x（R3/R4/R9 竖列同 x；F1/D7 串联功率路径同 y）；③ L3 外观成列/成行但不强制等距、不移动结构/主控/接口去凑；④ 任何对齐均须让位 L0板内/天线、L1 P-04、P-05b焊盘/丝印/钻孔、板高；冲突则保留/最接近安全位置并 waiver，不得改旋转/极性/网络。
- **操作（仅布局）**：`scripts/build/esp32c3-l119-align-pcb.js` 幂等设 `R9.x=23.95`（−0.251mm，与已同列的 R3/R4 汇合）、`F1.y=24.35`（−0.25mm，与 D7 汇合），保存→重开→实读。`align-l119-apply.json` 二次跑 `changes:[]`、`before` 五类布线对象全0。
- **断言**：`pcb-preflight.js` 新增 `componentAlignmentCenter(comp)`（铜焊盘包络中心，不用原始库锚点）与 `assertComponentAxisAlignment(groups,snap,opts)`；`runPcbPreflight()` 自动读 `spec.alignmentGroups`，按 P-09（L4 ERROR，可AI有证据waive）输出 `P09_COMPONENT_AXIS_ALIGNED`/`P09_COMPONENT_AXIS_MISALIGNED`；缺失/非法轴/少于2件均报错。默认容差0.01mm，只检查显式声明组，不自动推断全部“应该对齐”。
- **实测**：`layout-final-align.json` 实际中心 R3/R4/R9 x=23.9497mm；F1/D7 y=24.35095/24.351mm（差0.05µm）。`layout-final-align-preflight.json` ok=true/errors0，2组P09绿、P04 17/17；接口630/630绿、钻孔0ERROR、最小异件焊盘隙0.2019mm；`layout-final-align-drc.json` 仍仅125条未布线Connection Error，0走线/0过孔/0铺铜/0板级文字，不是DRC0。Node预检PASS、Python 17 OK。证据与规范：`design/esp32c3-pcb-final/layout-final-align*`、`design/pcb-g4a/placement-spec-v7-align.json`、`rules/pcb-placement-rules.yaml` P-09、`docs/pcb-placement-rules.md` §15。

**P108 · L-120（UNO L-119）：同网局部支路顺序“网络标识 → 电容 → 目标引脚”与落盘经验（2026-12-23，真实落盘）**
- **规则**：同一网络的局部简单支路（去耦/基准/晶振负载等：一个电容、一个电源/GND旗标或一个可见 Name 标签、一个主要目标器件引脚）应让**电容位于网络标识与目标器件引脚之间**：沿从标识到目标脚的导线路径顺序为 `标识（flag/标签） → 电容接入脚 → 目标引脚`。禁止标识夹在电容与目标脚之间（旧 C10：C10@110—VBUS_IN@150—F1.1@180；旧 C1：C1@665—CH_V3@760—U2.4@790；旧 Y1：C3@80—XTAL节点115—Y1.1@130；旧 C12：C12@50—+5V节点75（从185,400引来）—U3.3@100；旧 C2：U1.20@900—AREF@975—C2@1050；旧 C9：U1.18@900—+5V节点970—C9@1000），也禁止电容落标识外侧（旧 C7：C7接U3.4之外侧 +3V3@240,460）。**基准正例 U1.4 VCC**：`+5V@(410,645) — C8.1(440,645) — U1.4(560,645)`；U2.16 +5V 母线上 `flag1105 — C6(1060) — C11(990) — U2.16(880)` 多电容也合格（每电容均在 flag 与引脚之间）。**例外**：多分支复杂信号网（RESET 树滤波电容 C13，无单一“另一端”）与串联耦合电容（C5 DTR/RESET）不强套单一路径顺序；简单局部去耦/基准/晶振负载必须满足。机检 `assertCapBetweenIdentifierAndPin(items)` → `CAP_NOT_BETWEEN_IDENTIFIER_AND_PIN` / `CAP_IDENTIFIER_OR_TARGET_MISSING`（items 含 `net,ref,capPin,identifiers,targets,segs`；同网图切段后要求存在标识节点与目标脚节点使 capPin 位于其路径中间且不等于两端）。本轮旧 L-118 probe 被抓出 **8 项**（P1 C1,C10；P2 C7,C12；P3 C2,C3,C4,C9），整改后三页全 0。
- **整改坐标（最终 live）**：P1 C10/F1：`VBUS_IN@(75,560)—C10.1(110,560)—F1.1(180,560)`（旗标从150移到75，C10保持110,540/GND@110,500）；C1：`CH_V3标签(640,320)/节点(640,295)—C1.1(665,295)—U2.4(790,295)`；P2 c1 整体右移+30后：`+3V3@(150,320)—C7.1(180,320)—(240,320)—U3.4(240,460)`、`+5V@(65,480)—(65,450)—C12.1(80,450)—(105,450)—U3.3(130,450)`（D1.2支路 105,400—215,400—215,370—200,370 也经 C12.1）；U3@190,460/D1@180,370/C7@180,300/C12@80,430，自由注释不动；P3：`XTAL1标签(55,600)/节点(55,570)—C3(80,570)—Y1.1(130,570)`、`Y1.2(170,570)—C4(215,570)—XTAL2标签(230,600)/节点(230,570)`；`U1.18(900,535)—C9(970,535)—(1015,535/515)—+5V@(1015,515)`（C9@970,515，Name@986,470，GND@970,465）；`U1.20(900,555)—C2.1(1050,555)—AREF标签(1085,555)`；C8/U1.4、C6/C11等原已合格。
- **落盘坑**：① 外移旗标/标签前先查**异名同区符号碰撞**：本轮 C12 +5V 若放(50,480) 会与 U3.2 +3V3@(55,460) 符号相叠→改走外侧左 `(35,480)→(35,450)`；C9 Name(986,490) 与 +5V@1015,515 rot180 文本太近→下移(986,470)；② 旗标外移会改变框内电路 bbox：P2 c1 外移后内容 bbox [35,260,210,500]，中心122.5 vs 框中心160 dx=-37.5 超出容差28→整簇右移+30（4实际器件/7 flags/7 wire groups/器件属性全部+30；自由注释不随移也不计入 bbox），最终 bbox [65,260,240,500]、中心152.5、dx=-7.5/dy=-10 通过，framesOffCenter=0；③ 整簇平移时 netflag 不能 modify，须删除后按旧 rot/net 重建；wire 组与属性坐标均需同步平移，重建后 hideSpecialWireNames；④ `assertCrystalLoadLayout` 的标签分支检查已从“仅在 cap→Y1 路径节点”放宽为“可挂在水平 rail 上电容外侧节点”，否则会误报新规范 Y1 布局；顺序由 L-119 断言把关。⑤ 新审计须跑旧 probe 证明能抓反例：本轮旧态 8 项全中，新态 capOrder 0 才可信。
- **验收/边界**：live 实际器件49不变；组件37/28/47/1、flags21/14/25、wires40/19/84/0；四页DRC0；netMap与L-118逐键相同40/177；format validate4/4 ok:true；新审计仅 P1 `wireCrossesBody` J1 pin-hull 代理已知误报1；既有 wire-audit/graph/coincide/DRC 四页全0（P1 rectHit1基线既有隐藏GND@715,300/CH_V3项）；渲染 `l119-final-P1..P4.png` + `l119-final-P1-c10.png`/`l119-final-P1-c1.png`/`l119-final-P2-u3.png`/`l119-final-P3-crystal.png`/`l119-final-P3-c9c2.png` 目检通过；可见 `df872c74…` probe37/40、28/19、47/84、1/0、DRC[]。新断言未接入generator/Python镜像；J1代理需真实bodyBBox；仅原理图，未样机/EMC/热/SPICE、未改PCB/BOM/未commit。详见 `design/uno-improve/L119-routing-order-report.md`。

**P108 · L-120：受控第一批——专用相切圆弧成对试布 USB_OUT、层计划与拐角断言（2026-12-23，真实落盘）**
- **先分工再动手**：旧 `pcb_route_stage1.js` 是旧布局硬编码单端脚本，`pcb_router.py` 是直线硬直角 A*，均不能当差分布线器；新建 `scripts/build/esp32c3-l120-usb-out-pair.js`，只负责已授权的 USB_OUT_DIFF 两网，不改其他网络。生成阶段断言(scope/layer/width/正交/切线余量/半径/长度差)，写前核对无关图元为0，幂等只删建自身网络。
- **前置**：备份 `design/backups/esp32c3-pre-route-L120/` 10文件SHA一致；`lceda-pro session list` 当前headless `f9a0…`；重新打开工程实读36件全Top、0线/弧/孔/文字。工程已有 `USB_IN_DIFF(DP_IN+/DM_IN−)`、`USB_OUT_DIFF(DP+/DM−)` 两差分对，持久化可查；差分对关系存在不等于走线已成对。
- **USB-C引出经验**：A6/B6均D+，A7/B7均D−，可逆USB2设备将A6+B6合并D+、A7+B7合并D−，不是取A6+B7；入口ESD/保护短桩后只留一对长线。本项目原理图/网表已如此归并。
- **层计划**：`design/esp32c3-pcb-final/layer-plan-L120.json`逐网给优先/主层/允许层/过孔上限/理由。L1 SMD局部扇出与关键短线；L2完整GND参考；L3 +5V/+3V3电源；L4 USB_IN长对与GPIO/UART总线；L3禁止再单留EN。仅计划，铺铜/内层电源未实现。
- **首日第一批实际**：仅 `USB_DP`/`USB_DM` 两网 L1、线宽0.20mm、0过孔。DP `(23.95,41.204)→(22.80,41.204)→(22.80,39.70)→(21.45,39.70)` r.20；DM `(23.95,38.2015)→(23.20,38.2015)→(23.20,38.946)→(22.80,38.946)→(22.80,38.2015)→(21.45,38.2015)` r.18，外扩等长绕线。`Arc.create(net,layer,start,end,signedAngle,width,1,false)`：正角为左/逆时针转，负角右转；实测弧端点回读量化到0.0001mm，名义r.15回读约.14986，审核半径容差需±.001，后改r.18避免边界。最终8直线/6弧/0孔，保存→close/open重开回读 `post-route-L120-geom2.json`。
- **实测验收**：`post-route-L120-geom-audit2.json` ok=true/errors0：DP/DM全L1，6弧半径.1791–.2007mm、均与相邻直线相切误差<8°，无直线硬直角，计划允许层通过，无过孔、无内层单网。原生 `getNetLength` 返回**mil**：DP150.878701mil=3.8323mm，DM144.880821mil=3.6801mm，差0.1523mm≤0.254mm。`post-route-L120-drc2.json`：仅121条未布线Connection Error，无Clearance/Differential Pair等错误；USB_DP/USB_DM已不在ConnectionError列表（各2焊盘全通）。总错误125→121=两网各消2条。其余26网未布，**不是全板DRC0**。
- **必要性断言**：新增 `scripts/audit/pcb-route-geometry-audit.py`：ROUTE_SHARP_LINE_CORNER（纯直线节点转角>45°）、ROUTE_ARC_RADIUS_OUT_OF_RANGE、ROUTE_ARC_NOT_TANGENT、ROUTE_UNPLANNED_NET/ROUTE_LAYER_NOT_ALLOWED/ROUTE_VIA_LIMIT_EXCEEDED/ROUTE_INNER_LAYER_SINGLE_NET。`tests/test_pcb_route_geometry_audit.py` 5例（实际正例/硬直角/45°倒角/小弧半径+不相切/层计划单网）与 placement17例共22 tests OK。
- **审查限制**：本轮是 MCU 侧局部逃逸短对，R3/R4源端2排间距3.0mm收束到MCU端1.5倍，扇出段非恒定耦合间距；只能称等长/相切/同层的差分短对试布，不能称全程紧耦合或90Ω受控阻抗已签核。DRC配置名仍显示默认“JLCPCB Capability(Two Layers Board)”（虽物理4层），属工具/规则配置待核对项；未铺铜未做全板/制造。后续须用户确认后才继续。

**P109 · L-122：90°圆弧半径够不够用 + 已验证布线经验固化（2026-12-23）**
- **当前实测半径**：USB_OUT DP约0.20mm、DM约0.18mm；USB_IN DP主弧/等长弧0.20mm，DM主干0.32mm，局部入口/保护分支0.15–0.20mm；线宽均0.20mm。全部DRC原生可过、几何审计相切/半径通过，无绝对DFM问题（EDA半径下限.15，回读量化约.00015mm）。
- **是否要增大**：按工程目的分级。①制造/DRC：够用，0.18–0.32mm对0.20mm线完全可制造；②ESP32-C3原生USB是Full-Speed 12Mbps，短弧r≈1–1.6倍线宽不会带来实质性USB-FS信号完整性风险；③若是480Mbps/受控阻抗/严格高速，通常弯角半径希望≥3×线宽（0.2mm线→≥0.6mm），现有0.18–0.32不足偏紧；④紧空间逃逸弧0.18–0.25可保留，新布/重布默认0.30–0.50mm，优先更大但不为美观重画已验收弧，因为改半径会改弧长→破坏差分等长，并占切线长度可能碰焊盘。规则 `corners.radius_policy_L122` 固化。
- **可复用经验/脚本**：几何生成：生成期断言→写前审计→保存→close/open重开→回读→原生DRC→几何审计；源坐标取实际焊盘中心，弧端点API量化±.00015，半径容差要计入。半径增大后重算直/弧长：r90替换两段r，弧长πr/2，相对直角省(2−π/2)r；差分长度差≤.254mm。原生长度`getNetLength`单位mil；DRC原生差分对错误报mm。专用`esp32c3-l120-usb-out-pair.js`、`esp32c3-l121-usb-in-diff.js`是回归脚本；新布采用独立单网/成对脚本并保留其他网铜。via是分支/换层锚点，不应被纯直线硬角审计误判；单段斜直引线允许，多段须圆角/45°倒角。新普通信号默认r.30。
- **L-122继续布线**：电源入口第一段 `VBUS_FUSED` F1.2→D7.2 top直线，宽0.50mm（熔断后主路径加粗，增大通流、降低压降），中心y=24.351对齐；无弧无孔。`esp32c3-l122-vbus-fused.js`幂等只重建自身。实测lines42→43 arcs25 vias6；几何审计ok/errors0；DRC ConnectionError111→109，VBUS_FUSED不再报错且无其他类错误。仅是电源入口第一段，USB_VBUS/EXT_5V/+5V/+3V3仍未布，不宣称主供电完成。


### P110 四层实板布线与跨层经验（L-135~L-146）
- `pcb_Layer.getAllLayers()`真实层号：Top1、Bottom2、Inner1=15、Inner2=16，均type=SIGNAL；Silk=3/4。布线要分配L3与L2，不要让L3单网或把全部长线堆外层。
- 内层仍避让所有通孔via/TH pad；.20mm轨经验中心距：轨↔轨.352mm、轨↔via .502mm、via↔via .652mm（以原生DRC为准）。被已有内层墙分割时按用户偏好优先最短+显式过孔换层。
- 重开读取snapshot/geom逐ID差分；外部同时改动时只定点回滚确认项，禁止整板旧备份覆盖。

### P111 板级丝印与GND铺铜API（L-148~L-150）
- 板级文字用`pcb_PrimitiveString.create(layer,x*MM,y*MM,text,'default',fontSize,lineWidth,alignMode,rot,reverse,expansion,mirror,lock)`；`alignMode=5`居中。回读去`strings`，`texts`可能空；写前删旧层文字防重复。
- 丝印要装配后可见：Top外露边带放重要接口/脚名，Bottom放标题/版本/背面位号。**Bottom层的镜像方向按具体EDA/版本实测**：本版实测Bottom源文字`mirror=false`即可从底面正常读；不要想当然设置 mirror=true。项目实例的排针脚名放塑壳外侧并纵坐标对齐各焊盘行中心。
- 铺铜实测配方：闭合外框→`pcb_PrimitivePour.create('GND',layer,polygon)`（可选参数都有默认值）→**先 save**→`rebuildAllCopperRegions()`→等待→重开回读。旧结论“`preserveSilos=false` 时输出空/必须 true”已纠正：该参数决定是否保留孤岛；关键是先保存再重建。成功时 `pcb_PrimitivePoured.getAll()` 与 `getCopperRegion().pourFills` 非空。
- 实填≠连通：本项目铺铜后GND DRC 39→48；必须接缝/消孤岛后原生DRC passed才算GND完成。


### P112 默认参数铺铜复核（L-152~L-153）
- `pcb_PrimitivePour.create('GND', layer, polygon)` 可省略全部可选参数，默认解析为 solid、preserveSilos=false、priority0、lineWidth0.2、自动名POURn。
- 用户L3 POUR1默认铺铜外框R,-210,2035,1390,2305覆盖整板；同参数克隆到Top/Bottom/Inner1后重开回读fills=85/24/22，加L3 22段；原生DRC GND ConnectionError从35降到8（剩U1_19等孤立焊盘），证明确实有效。此前内缩小框/先rebuild后save导致空填充，不可误归因于silos=true。

**P110 · L-163：原理图现状认知——先读活 API 结构化摘要（schematic-brief），不直接读原始 `.esch2`（2026-12-23，实测）**
- **问题**：AI 想了解当前原理图绘制/设计状态时，过去每次临时写 probe、或误以为要直接翻 `.esch2`/`.eprj3`。结论：**读原始原理图文件不是最直接/最可靠的入口**；EDA 活 API 的结构化摘要 + netMap + DRC 才是主依据，只有分支导线真几何需经活 API `getDocumentSource` 取源 LINE，磁盘原始文件只用于备份/哈希/format validate/Git diff。
- **标准命令**：`lceda-pro session list` 确认目标工程 alive session → `lceda-pro invoke --session <sid> --timeout 180000 --code-file scripts/audit/schematic-brief.js --args '{"detail":false}' > design/<project>-schematic-brief.json`。脚本自动发现当前 Schematic 所有页，逐页只读激活并恢复原页，默认约14s/24KB。实测 UNO 会话 `007a5cc5-…`：`value.schema=schematic-brief/v1`，project `06510fed…`，pageOrder P1-P4，`netMap` 40网/177连接；每页 `counts` P1 components37/real15/flags21/wires40/groups40/labels98(vis55)/frames2/texts5/drc0；P2 28/13/14/19/19/61(33)/3/5/0；P3 47/21/25/84/84/156(100)/3/7/0；P4 1/0/0/0/0/1(1)/0/15/0；四页 DRC total0。输出证据 `design/uno-improve/evidence/uno-schematic-brief-final.json`。
- **输出字段**：`schema, source, generatedAt, project{uuid,friendlyName}, pageOrder[{tag,uuid,name}], netMap{net:[ref.pin,...]}`；每页 `{tag,uuid,name,showTitleBlock,counts,components[{ref,value,name,x,y,rot,pins[{n,name,x,y,nc}]}],netflags[{net,x,y,rot}],notes[{content,x,y}],drc{total,byType,error,items}}`；`detail:true` 追加 `wireGroups[{id,net,nets,segments(源LINE),labels}]`、`frames`、`labels`、`rawComponents`（含全部 attrs）。注意 `labels` 含器件属性与隐藏 wire Name；`wires` 是 API 对象数，导线真几何用 `detail.wireGroups`（源 LINE）。
- **按问题选层**：页/器件/值/引脚名/NC/图框/注释 → schematic-brief；电气设计真相 → netMap；复杂网络/分支真实几何 → wireGroups(源LINE)/wire-audit/wire-graph-audit；几何/可读性规则 → check-coincide/preflight；视觉压线 → renderRegion；设计需求/为什么这样 → requirements/design 报告/执行表（原理图只编码“怎么连”，不含额定余量/验证状态）。
- **为何不直接读 `.esch2/.eprj3`**：内部序列化、本地工程 path/UUID 绑定、目录可能残留非活动 `.esch2`、导线方向与自动隐藏 Name 是落盘表示；直接解析易误把非活动/旧缓存/自动名当设计真相；跨路径复制 `.esch2` 会加载失败（P105）。需要源 LINE 时用 `getDocumentSource('active')` 取当前页，不绕过 EDA。历史 `design/snapshots/*.json` 只作对比基线，不能冒充当前状态。
- **写前写后**：写前 brief + `snapshot.js`；写后重新 brief + wire-audit/graph/coincide/round-accept/preflight/renderRegion，逐键 diff netMap；`invoke ok:true`、`drc.total=0`、计数一致不等于完成。规范已写入 `SKILL.md`“原理图现状认知规范”与 `AGENTS.md` 约束24。

- **实测小坑（重定向）**：在 PowerShell 里直接 `lceda-pro invoke ... > file.json` 本次得到 0 字节空文件；改用 Python `subprocess.run([...], capture_output=True)` 取 stdout 再 `json.loads`/写文件正常（24KB stdout，14.0s）。遇到空输出不要重发写操作（本脚本只读）；先用 Python subprocess 或 `| Out-File` 捕获。证据 `evidence/uno-schematic-brief-final.json`（49KB 格式化）。

- **实测加固（同轮）**：① 初版 `components[].value` 直接取 `getState_Value()` 得空、`name` 只显示 `={Value}`/`={Manufacturer Part}` 模板——不可把模板当器件值；已改为读取该器件 attrs 的 `Value`/`Manufacturer Part` 并解析 Name 模板，输出 `value`=实际显示值、`name`、`mpn`（如 C7 10uF/CL21A106KAYNNNE、U3 AMS1117-3.3、Y1 16MHz/ECS-160-18-5PXEN-TR、C10 100nF/CL10B104KB8NNNC）、`description` 截断。② 一次重跑曾遇 P3 `SYS_ApiError: 获取所有器件失败`（可见/user 会话短时激活未稳/并发切页），其余页正常；已给每页 `getAll` 加最多4次重新 activate+等待重试。加固后连续两次完整成功（19.4s/18.9s，4页全无 error，netMap 40/177）。证据仍为 `design/uno-improve/evidence/uno-schematic-brief-final.json`（覆盖为加固版输出）。遇到单页此类错误不要断言电路坏，重试或改用稳定 headless 会话只读。

### P113 · UNO R3 从空PCB实做的操作坑（2026-12-23 L-165）
- 每次 `lceda-pro invoke` 都要在同一代码里 `openDocument(pcbUuid)`→`waitForDocumentReady(returnedTab)`→`activateDocument(returnedTab)`→sleep；否则当前doc可能仍是原理图页，PCB API返回null/空并非空板。导入用 `pcb_Document.importChanges(undefined,true)`→save，会自动散放板外，仍需自己画outline/孔/摆位。
- `getAllPinsByPrimitiveId` 的pad bbox/旋转与 `pad` 数组要从当前API实测取单位；旧 `pcb-snapshot-probe` 的OVAL/ELLIPSE混合单位注释不能直接信。router inclusion要包含无网络的NC焊盘（仍阻挡异网铜）并只在接入节点用真实ELLIPSE圆/OVAL胶囊内点判断。
- J1 USB-C 有DRC可引用的隐藏铜对象（本轮e55/e56）不在pin/primitivePad列表里；连接器主体应作为keepout，而不是穿过body布线。DRC Safe Spacing需自写映射obj id→ref/pin/net；`getDrcResult` NoConnection代表对象可能是isolated group的via/pad，不能只当pad中心没接触，必要时用底部GND trace到TH GND pin验证。
- `pcb_PrimitivePour.create('GND',layer,poly,'solid',false,...)`→save→`rebuildAllCopperRegions()`→等8-12s→`getCopperRegion().pourFills`/`PrimitivePoured.getAll`；最终Top94/Bottom37 fills。fill非空仍可能18个SMD GND孤岛，需stitch；stitch通过位置必须同时避开顶层+底层铜，不能只看top。手动改via用 `pcb_PrimitiveVia.modify(id,{diameter:rawMil})`；改route后要清线/整包重apply并重铺再DRC。
- 验收分家：原生DRC passed0 + routing policy PASS≠低层几何/整体合格；本轮policy PASS但几何126硬角FAIL，且丝印0/制板包无。pptl: 项目脚本/证据见 `design/uno-r3-pcb/README.md`与 `skill-pcb-gap-review.md`。

### P114 · PCB 开画前必须实际发“Kickoff 确认卡”（L-169）
- **坑**：读完原理图后直接按自己的偏好选板框/层数/装配面/验收并 `importChanges`/摆放，即使做到DRC0，也是把应由用户拍板的产品/工艺决策静默当成AI默认。L-165 的 UNO实做就是反例：2层/68.58×53.34mm/4×Ø3.2孔/Top-only 均未经用户确认。
- **正确顺序**：任何 PCB 写操作前先读 `docs/pcb-kickoff-checklist.md`；只读查活原理图+已有Brief/决定→列“已确认/仍需用户决定/AI可自主执行”→把未决的 K1机械、K2层叠工艺装配、K3电源保护热、K4关键信号、K5交付验收、K6丝印位号一次问完（每组带推荐+影响，可用 ask_user_question）。**未回复前只读可继续，任何建PCB/导入/板框孔/摆放/布线/铺铜/丝印写入一律不做**；不得拿EDA默认2层/默认规则/AI偏好当用户确认。
- 用户明确“你决定/按推荐”才可代定，记“AI决定（非用户确认）”并保留OPEN风险；回答写 Brief决策表+log后再G4a。连续执行模式不免用户决策项。该门见 SKILL.md PCB模式开头、AGENTS开场8/硬约束25、流程文档G3→G4a、Brief模板；契约测试 `tests/test_pcb_kickoff_gate.py`。

### P114 · PCB收尾：45°切角替换直角与Bottom位号索引表（2026-12-23 L-170）
- 对 `ROUTE_SHARP_LINE_CORNER` 不必把每条线重做弧：离线读取geometry audit的detail.ids/xy，针对degree-2的90°角按两邻线各内缩 c=min(cap,0.45×邻线长) 并用新增同宽45°斜线连接，新线两端转角各45°；分支/via端不动。先写preview geometry跑audit再备份、清旧line重写全部、rebuild pours、重开DRC/policy/gate。UNO：126硬角→448线(原322+126)/0弧/0error；原生DRC仍passed0，线长微减，需更新policy长度说明。
- 密集Top板可用Bottom位号索引表满足每件可见位号：将全部ref按类型分组排成规则行列（UNO 49件10×5，0.72mm），布前用实际geometry pad/via/NPTH包围盒做碰撞筛查；`referenceSilk`的REF_SILK_NOT_AXIS_ALIGNED只是advisory，Bottom索引表不贴件中心会触发49 WARN。Bottom文字源mirror=false按本版EDA实测；仍需实体翻板/1:1 DFM确认。
- `pcb-release-gate.py` release PASS必须带--snapshot；不带给FAIL snapshotChecks，开发只可用--allow-partial（PARTIAL/releaseReady=false）。UNO最终`release-gate-final.json`: PASS/releaseReady=true，五项0errors，但只代表离线规则范围，不替代制造/热/SI签核。

### P115 · 把工作副本整套PCB写回实际工程：先关可见会话、只回PCB元数据、实际活读复核（2026-12-23 L-171）
- `.eprj3`是目录型工程，CLI help说明与可见编辑器双向同步；用户窗口仍开着空板时直接覆盖磁盘有内存回写风险。先live只读确认实际原工程为空（激活PCB后组件0），完整备份，再`session close --session … --destroy true`关原窗口；只复制`pcb/PCB1.epcb2`和项目`.eprj3`（其余原理图哈希逐一相等，不要覆盖sch），`lceda-pro open --path …`可见重开新session。
- 写回后别信文件大小：在重开实际工程里调用与副本相同的只读Exporter（只把UUID guarda5dd→0651），确认projectUuid0651、组件/线/孔/pour/strings与副本final逐对象相等、DRC passed0、统一gate带snapshot PASS。PowerShell `| Set-Content -Encoding utf8`在PS5产生BOM，三个snapshot审计用utf-8 strict会JSONDecodeError；evidence需用utf-8-sig读→utf-8无BOM写再重跑，不把工具链ENCODING ERROR误判为板失败。

### P116 · PCB交付前必须同时过硬门禁：DRC/geometry/ref存在不够，封装丝印/默认字高/近位号/布局机械要单列（L-172）
- `pcb-footprint-silk-audit.py`信息型输出不会让gate失败；必须由`pcb-layout-quality-audit.py`消费并ERROR，且release gate要求`--layout-spec --placement-plan --pcb-file`。
- 不能用Bottom ref表或0.65–0.8mm字蒙混referenceSilk min0.45；默认用户字高≥1.0、同面ref距本体≤3mm、每接口逐脚top标签近pad≤3mm、STRING墨迹bbox↔pad/文字。
- 布局spec还需板目标/对称/对齐组/等边孔距/GND每pad独立via/placementOrder+priorityClass；旧UNO板FAIL279 errors是实测反例。


### P197 · UNO R3 L-194：板级丝印/封装丝印审计与重布线收口实测坑
- `pcb_PrimitiveString.getState_X/getState_Y/getState_FontSize/getState_LineWidth` 返回的是 **mil/raw 单位**；导出 mm 乘0.0254，写入 raw 乘39.37。不要在同一个脚本里把 getState 结果再乘39.37（会把26.1mm读成40455mm）。
- `pcb_PrimitiveString.create(layer,xMil,yMil,text,'default',fontSizeMil,lineWidthRaw,5,rotation,false,0,false,false)`：rotation为参数9；Top user rot90可读回90；Bottom层4用mirror=false读到正确镜像。写入后必须用独立只读导出器回读，不能以创建脚本的错误单位换算判断。
- `pcb-snapshot-probe.js`/`getAllPinsByPrimitiveId().pad` 单位：RECT=[type,宽mil,高mil]；ELLIPSE=[type,宽mm,高mil]；OVAL在本版为mil/mil（U1.4 OVAL[17.7,65]→0.4496×1.651mm）。一刀切把OVAL当mm会得到17.7mm假pad bbox并误报via-in-pad/间距。
- 封装库内嵌 FOOTPRINT 的 POLY 总存 layerId=3；实际元件在Bottom（raw COMPONENT.layerId=2）时其库丝印属于Bottom4。审计/落丝印前必须把库丝印映射实际面；否则Bottom TP1/T2的库丝印会被误当Top，阻碍J4下排用户标签候选且错误比较跨面焊盘。L-194已修 `pcb-footprint-silk-audit.py` 输出 `silkSegments[].layer`、按同面比pad/silk；LQ15按 `seg.layer==string.layer`。
- LQ15 user允许class/entry级 `side`、`directionDeg`、`fontSizeMm`覆盖后，Bottom TP user可font1.0 rot0，而Top排针仍1.6 rot90；Bottom SMD pad层2必须参与LQ04暴露焊盘（原先仅Top layer1+TH12，Bottom字符串可压Bottom SMD pad漏检）。
- 移动/删线后EDA会自动在节点处拆线成新ID：`pcb_PrimitiveLine.delete(ids)` 返回true不代表列表长度简单±N；删除旧ID后新线可能自动拆成多段、旧ID从getAll消失。验收必须以最新导出geometry+geometry audit/DRC为准，不要用旧ID继续改。
- 重布斜线/折线后除DRC还必须重跑低层geometry audit：任何新90°/锐角会产生 `ROUTE_SHARP_LINE_CORNER`；>3.5mm任意非正交段会 `ROUTE_LONG_NON_ORTHOGONAL`。任意角倒角可用 `design/uno-r3-pcb/scripts/60-chamfer-plan.py <geo> <audit> <plan> [cap]` 生成；短段 cut=min(cap,0.45*len)，不能硬拒51°/66°。
- 连接新布线高度/间距紧时：先查overlap（焊盘/器件hull/其他网络走线/过孔/通孔），别只查via中心；LQ15的静态文本模型允许via重叠但实际丝印尽量避让；轻微丝印槽位不足优先用精确坐标（如D13 y14.734、LED2 ref y18.047）或调整局部无源器件，不要放宽LQ gate。
- EDA会话可能意外关闭：`session list`确认closed后重新 `lceda-pro open --path <实际工程> --no-headless`，用返回新sessionId，不要重放旧id。写入中及时save；最终以重新opened会话再读DRC/字符串/文件mtime为准。


### P198 · L-195 通用化补记：LQ16 / 任意角倒角规划 / 封装丝印分层
- 丝印审计不能只看焊盘/封装丝印：`LQ16`新增出板、NPTH圆、opt-in板边距硬判；过孔圆与同面器件pin-hull检测因盖油/IC居中位号等项目取舍，默认WARNING，spec `silk.clearance.forbidViaOverlap/forbidComponentBodyOverlap:true` 升硬ERROR。UNO当前0ERR+29WARN仍PASS；不要把“PASS”说成strict零净空风险。
- 任意角倒角用共享 `scripts/fix/pcb-route-chamfer-plan.py`（旧项目内90° `24-chamfer-geometry.py`弃用）；`plan_chamfer`纯函数可测试。规划只离线输出replaced/added，不直接改EDA；应用后必须重跑geometry/DRC/re-pour。
- 封装库丝印layerId3→实际Top3/Bottom4映射已抽 `actual_silk_layer`；焊盘同面暴露 `pad_exposed_on_side`；随改随测，避免后续再次把Bottom TP库丝印误堵Top标签。
