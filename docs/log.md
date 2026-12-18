# 对话与执行流水（追加式）

> **只追加，不改历史。**发现旧条目有错，追加「更正」条目并指向原编号。
> 每条包含：**指令行为**（用户/AI 做了什么）／**事件**（发生了什么）／**结果**（可核验的产出）。

---

## 2026-12-13

### L-001 · 环境就绪
- **指令行为**：用户提供 `D:\Applications\IDEs\lceda-pro\lceda-pro.exe` 路径（此前探测器报未安装）
- **事件**：探测器只扫 Program Files 与 `%LOCALAPPDATA%\Programs`，自定义路径扫不到
- **结果**：确认 JLCEDA Pro **4.1.128**.eafc08c8、`doctor` 返回 `connected:true`、大陆版 `lceda-pro`；已将安装目录写入**用户级 PATH**（用 .NET `SetEnvironmentVariable` 避开 `setx` 1024 截断）；复验 `detect-easyeda-cli.ps1` → `edition=lceda-pro, onPATH=true, CLI usable=true`

### L-002 · 赛事信息采集
- **指令行为**：用户给出赛事页、群公告、FAQ 链接，问「比什么」「怎么选赛道」
- **事件**：抓取赛事页 + 官方 FAQ + 选题灵感库
- **结果**：整理为 `docs/competition.md`。关键结论：双赛道按「核心功能是否依赖大模型」划分；AI Agent 赛道名额 22 vs 工具生态 12；模型兼容性为加分项；赛道提交后不可改

### L-003 · 赛道决策
- **指令行为**：用户确认「那就 agent 赛道」，并问立项信息能否修改
- **事件**：查 FAQ 第 03 条
- **结果**：**赛道不可改，其他立项信息可申请修改**（页面不能编辑时找群内技术支持+客编）。选定方向：灵感库第 7 项「嵌入式开发 AI 助手」

### L-004 · CLI 能力盘查
- **指令行为**：用户说「你说一下当前的 cli 能实现什么功能」
- **事件**：逐域 `doc api --search` 探针（netlist / drc / source / place / wire / bom / gerber / image / 3d / project / path）
- **结果**：产出能力矩阵（见 `cli-playbook.md` §3）。查实关键接口：`SCH_SourcePrimitiveWire.add/remove`、`SCH_SourcePrimitiveComponent.add/replace/update`、`ISCH_SourceNetlistNet/NetPin`、`DMT_EditorControl.getCurrentRenderedAreaImage`、`PCB_ManufactureData.getGerberFile/getPickAndPlaceFile/get3DFile`、`sys_Tool.netlistComparison`
- **更正（针对前序对话）**：我曾引述 skill 文档称 CLI 有 `export` 子命令，实际**不存在**，导出全部走 `invoke`

### L-005 · 工程复制
- **指令行为**：用户「你把这个工程拷贝一份，然后对拷贝的进行操作」
- **事件**：
  1. 工程不在工作区，`design/projects/projects-recovery/example-projects/libraries` 全空
  2. `session list` → 用户窗口 `9cd3335c…` 打开「USB拓展坞」，`path:null`
  3. `getCurrentProjectInfo` → uuid `c963cd81…`，团队 `5dfafee3…`（流年171）
  4. `copyProject` → 返回 `undefined` / `null`，`durationMs:2`，无报错
  5. `getAllProjectsUuid` → **0 个**；`getProjectsPaths` → 抛「非半、全离线客户端环境无法调用本接口」
  6. `mode query` → **ONLINE**
- **结果**：确认 **ONLINE 模式下 `copyProject` 是空操作**。改走 `getProjectFileByProjectUuid`（557KB `.epro2`，需「工程管理>下载工程」权限）→ base64 → 本地解码 → `importProjectByProjectFile({operation:'New Project'})`，得到副本 **`d458c680c8f14b8eac6d55df59e80e9a`**「USB拓展坞-AI测试副本」。本地备份 `design/usb-hub-backup.epro2`

### L-006 · 双 agent 分头审计（原理图 / PCB）
- **指令行为**：用户「你派发两个subagent分别看原理图和pcb,然后描述一下,如果有截图功能的话就用截图一起核对」
- **事件**：
  - 先自测截图通路：`getCurrentRenderedAreaImage` → Blob → base64 → PNG 196KB，能出图
  - 建两个 headless 会话（`aab97831` 原理图 / `ae706a38` PCB），避免文档上下文互抢
  - 并行派发两个 general-purpose agent，各自独占会话，禁止写操作
  - 截图落盘至 `design/shots/`，agent 自行 ViewImage 核对
- **结果**：原理图 agent 3m41s、PCB agent 5m52s 完成
  - 原理图：25 器件 / 20 网络 / 86 引脚连接，4 功能区；DRC 1 warn `CHECKFLOATPIN`（10 个悬空脚）
  - PCB：2 层 / 1.60mm / 30×100mm / 25 器件 / 106 焊盘 / 222 段走线 / 零飞线 / 2 块 GND 铺铜 + 3 块铜填充 / 196 过孔；DRC error=1，规则 `Import Changes`，`PCB and schematic netlist does not match`
  - 报告：`design/sch-analysis.md`，截图 `design/shots/*.png`

### L-007 · **更正**：所谓「完成」不成立
- **指令行为**：用户追问「你确认完成了刚才的流程吗？再看一遍原理图，刚才你判断完成的依据是什么」
- **事件**：复核自己的证据链
- **结果**：**流程未完成**。依据只有三层：两张截图（只能证明画面不矛盾）、一次网表读取（只拿到 `compCount=25`）、其余全靠 agent 转述。**网表级等价性从未验证**，「25/20 数量一致所以是假报警」属于相关性推断，不是证明
- **更正 1（针对 L-004/L-006 的转述）**：`LCSC Part Name` 字段存的是**中文名称**（U1=「USB2.0高速4端口HUB控制器」，USB1=「typec」），**真正的立创编号在 `Supplier Part`**（U1=C192893）。此前把字段名说错，结论方向仍成立
- **更正 2**：SHELL 接地不一致的范围报小了。逐脚复核实况：
  ```
  USB2  SHELL 5=悬空 6=悬空 7=GND   8=悬空
  USB4  SHELL 5=悬空 6=悬空 7=悬空  8=悬空
  USB5  SHELL 5=悬空 6=悬空 7=悬空  8=悬空
  ```
  是 **USB4、USB5 两个口**的 pin7 都悬空，不是只有 USB4

### L-008 · 重新审计原理图（逐字段）
- **指令行为**：用户「再看一遍原理图」
- **事件**：
  1. 新建 headless 会话 `cce181d7` → `openProject(副本)` → `openDocument(原理图)` → `waitForDocumentReady` **150 秒仍 false**
  2. 但 `dmt_Project.getReadyState()` 返回 **`"ready"`** —— 工程级 ready 与文档级 ready 不一致
  3. 直接读 `getNetlist()` → 空串
  4. 改用用户已打开副本的窗口 `9862e459` → `docReady:true`、网表 **70243 字符**，146ms
- **结果**：从原始数据逐字段重算，得到可信数字
  ```
  netlist 70243 chars | components 25 | nets 20 | pin connections 86
  ```
  - 17 个料位无 `Supplier Part`（13 C + 3 R + LED1）；8 个有编号（U1/U2/USB1~5/X1）
  - 无源件 `Name` 为公式 `={Value}`，真实值在 `Value` 字段：C1/C2=`100nF`、C3/C6/C8/C10/C12=`10uF`、C4/C5/C7/C9/C11/C13=`0.1uF`、R1/R2=`5.1K`、R3=`2K`
  - 网络 Top：GND 27 脚 / `+5V` 16 / `VCC+5V` 7 / DM、DP 各 3 / 其余 2
  - 下行口映射：USB2→DM4/DP4、USB3→DM3/DP3、USB4→DM2/DP2、USB5→DM1/DP1（U1.1~U1.8）
  - **新坑（已记入 playbook P2）**：同一工程开在两个窗口时，后开窗口 `projReady="ready"` 但 `docReady=false`、网表空
- **产出**：`design/audit-sch.json`、`design/audit-fields.json`

### L-009 · 工作区初始化
- **指令行为**：用户要求在本文件夹初始化比赛信息、写 AGENTS.md 说明对话时该做什么、准备身份 2 的执行表草稿
- **事件**：建立文档体系
- **结果**：`AGENTS.md`（协作契约：两种身份、开场/过程中/收尾的固定动作、硬约束）＋ `docs/competition.md`（赛事事实/赛道/交付/工程清单）＋ `docs/cli-playbook.md`（能力矩阵 9 域、9 条已知坑、4 个组合范式、失败模式速查）＋ `docs/execution-plan.md`（E0~E12 执行表，E5 标注阻塞）＋ 本文件

### L-010 · 网络标签机制实测（回答「逻辑位置的判断依据」）
- **指令行为**：用户提出「改完网络标签后要立即 DRC、并确认标签所在逻辑位置与挂载元件未被改动」，问 CLI 里判断依据是什么；同时要求记录格式统一为「CLI 要看的东西 ↔ 实际含义」
- **事件**：逐层探测标签相关 API，并在副本上做几何核验
- **结果**：
  - **网表里没有 `nets` 对象**。顶层键实测为 `version / projectId / components / designRule / differentialPair / netClass / equalLengthNetGroup / differentialPairGroups`，其中 `netClass / differentialPair / equalLengthNetGroup` 全为空 `{}`。网络只能由 `pinInfoMap[pin].net` 聚合，**网表不留任何标签痕迹**
  - `sch_PrimitiveAttribute.getAll()` → **1227 条**；`Key === 'Global Net Name'` 的有 **26 条**（12 GND + 14 电源/`VCC+5V`），即本板的电源/地符号数量
  - 每条的 `ParentPrimitiveId` 各不相同，指向 `PrimitiveType:'Component'`、`Name:'GND'` 的符号本体 → **这批是 netFlag，不是导线上的 netLabel**；本板未使用 netLabel
  - 属性坐标 (895,300) 与器件原点 (895,315) 差 15，是文字偏移
  - `sch_PrimitiveWire.getAll()` → 57 条，字段 `{PrimitiveId, Line:[x1,y1,x2,y2], Net, Color, LineWidth, LineType}`
  - 几何核验：26 个符号中 **25 个距离 = 0** 落在导线上；**GND `(200,735)` 距最近导线 68.01 单位**（悬空）；2 条导线 `Net` 为空串但端点挂着 GND
  - **注意**：第一版脚本只比「最近导线网络名」，得出 24/26 一致的错误结论 → 已写为 P10
- **结论**：`Global Net Name` 靠**字符串全局连接**，坐标不影响电气；悬空 GND 符号不破坏连通性（网表 GND 仍 27 脚）
- **产出**：`cli-playbook.md` §3.10（字段语义对照表）＋ P10/P11/P12 ＋ 范式 E（基线三元组法）；`execution-plan.md` 新增 E7a 与 §3「网络标签改动的判定规范」；`design/netlabel-dump.json`、`design/netflag-geom.json`

### L-011 · 「EDA 概念 ↔ CLI 实体」对照表建立 + USB SHELL 结论翻转
- **指令行为**：用户问「EDA 里某个特征（如网络标签所在的逻辑位置）对应 CLI 中的什么，有没有记录」
- **事件**：逐层补测图元层与引脚层，新建对照表文档
- **结果**：
  - **此前没有集中记录**。散落在 playbook §3.4/§3.10 与 P7 里，缺一张「GUI 对象 → CLI 实体 → 字段 → 不能推出什么」的表 → 新建 `docs/eda-cli-map.md`
  - **计数陷阱**：`sch_PrimitiveComponent.getAll()` = **52**，但器件只有 **25**。拆解：25 器件 + 26 电源/地符号（`+5V` 7 + `VCC+5V` 4 + `GND` 15）+ 1 图框（`Name` 空、`(0,0)`）。符号是 `Component` 不是 `Attribute`
  - **引脚层有坐标和 NC 标识**：`getAllPinsByPrimitiveId(compId)` → 纯数据对象 `{pinNumber, pinName, x, y, noConnected, primitiveId, ...}`；网表 `pinInfoMap` **没有坐标**
  - **USB SHELL 真相反转**：`noConnected` 实测 — USB2/USB3/USB4 的 pin5/6/7/8 全为 `false`，**USB5 全为 `true`**。所以 DRC 报的 10 个悬空脚是「**USB5 打了 NC 叉、其余三口没打**」导致的标识不一致，**不是漏画接线**。原 O-2「USB4/USB5 pin7 漏接地」判断作废
  - 「某个网络标签所在的逻辑位置」在 CLI 里**没有对应字段**，需 符号坐标 + 引脚/导线坐标 + 距离==0 三样组合；且对 netFlag 而言这只影响出图，不影响电气
- **产出**：`docs/eda-cli-map.md`（新）；`cli-playbook.md` P13/P14；`execution-plan.md` §2 SHELL 行改写；`design/usb-shell-nc.json`

### L-012 · 导线移动的 CLI 映射（含一次真实的「改断又修好」）
- **指令行为**：用户提出场景「把导线挪到合适位置，要求移动后的路径不与其他导线或网络标签重合」，要研究其在 CLI 中的映射
- **事件**：查导线写接口与碰撞检测能力 → 建几何检测器 → 在副本 e633 上做真实改写实验 → 出问题 → 定位 → 修复 → 验证
- **结果**：
  - **改路径**：`sch_PrimitiveWire.modify(id, {line, net})`，`line` 可传嵌套多段（L/Z 形绕行）
  - `getState_Line()` 是**扁平数组**，本板 57 条导线拆出 **173 段**（长度 4/8/12/16/20/28 → 1/2/3/4/5/7 段）
  - **重合检测无现成接口**：`sch_Document.checkComponentOverlaps()` 的 remarks 明写「不检查网络标识或导线」，必须自算几何
  - 自建检测器跑出的基线：**共线重叠 0 / 端点落在别段中段 0 / 无节点交叉 8**（DP、DM × VCC+5V，VCC+5V × CC1/CC2）
  - **★ 实验事故与修复**：只传 `line` 改 e633 形状，`net` 被清成 `""`，`U1.1` 从 `DM4` 掉进自动网络 **`$1N633`**（名字即导线 id），`DM4` 只剩 `USB2.2`。补传 `net:'DM4'` 后恢复；verify 端点距 U1.1 引脚坐标 **`(0,0)`**，证明不是强设造假；DRC 回到基线 1 warn / `CHECKFLOATPIN`
  - **连带发现**：`modify` 的 `line` 方向会被规范化反转（传 A→B 存成 B→A），回滚不能靠字符串相等
- **产出**：`cli-playbook.md` P15/P16/P17 + 范式 F（安全移动导线，含失败处置表）；`eda-cli-map.md` §5（导线移动与不重合检测）；`execution-plan.md` 新增 E9a；`design/wire-geom-check.json`

---

### L-013 · 用户改线审计：检出致命短路，根因是「折线拐点压引脚」

- **背景**：用户手动改了原理图导线（自称含「不同网络导线交叉」「导线与网络标签」），要求查出来并修复。
- **指令行为**：`session list` → 确认副本开在用户窗口 `9862e459` → 新建 `scripts/audit/wire-audit.js`（8 类检查一次出）→ 跑 → 与基线比对。
- **结果（查出什么）**：
  - 导线 57 → **58** 条，段 173 → **188**，网络 20 → **18**
  - 异网络交叉 8 → **29**（集中在 Type-C 区，`VCC+5V` 出现 `[145,615]→[100,665]` 这类 45° 对角线）
  - **★ 差分极性短路 1 处**：`CC1` 网络同时含 D+ 侧（`U1.10/DP`、`USB1.A6/DP1`、`B6/DP2`）与 D- 侧（`U1.9/DM`、`A7/DN1`、`B7/DN2`）——USB 数据线正负短接，功能完全不成立
  - 导线声明 `DM`/`DP` 但网表无此网络（`e641`/`e1216`/`e642`/`e1202`/`e1212` 五根）
  - 标签层**干净**：悬空 0、压异网络线 0（用户以为的「导线和网络标签重合」在本板并未发生）
- **根因（关键）**：不是交叉、不是压标签，而是**导线折线的中间拐点落在引脚上**。
  `e1212(net=DP)` 被画成 7 段蛇形，拐点依次压住 `USB1.A5(CC1)`、`A6(DP1)`、`A7(DN1)`，三个引脚被并入同一网络。
  `add` 文档写「导线从连接点上穿过不会连通」，但**拐点本身是相邻段的端点**，所以连通（→ P21）。
- **方法论纠正**：第一版检测只判「端点落引脚（正常）」与「线段中段落引脚」，把「折线拐点」误并入端点而漏检。
  改为「只有整根导线的首/尾才算正常接线，内部拐点一律报警」后，才检出。
- **产出**：`scripts/audit/wire-audit.js`（含 `pins.midCross`、`diffPairShort`、`wireNetVsNetlist`）；`design/audit-wire-now.json`

---

### L-014 · 修复尝试连续失败：`modify` 合并语义 / `setState_Line` 无效 / 重建掉 11 脚

- **目标**：把 20 根被改动的导线还原为备份几何。
- **尝试 1 · `modify({line, net})` 扁平数组**：19 根全返回 `ok:true`，但**回读晚于写入**（Source 异步），当场回读值不可信。
- **尝试 2 · `modify` 嵌套段数组**：`e687`、`e2340` 几何正确（共线中点被合并，电气等价），但批量后大面积出错：
  - 旧段**未删除** → 用户支线残留（`e2332` `[75,165]→[75,135]→[105,135]`、`e2177`、`e2487` 仍在）
  - 出现重复段与零长段（`[900,350, 805,350, 900,350]`）
  - **丢失原有段**：`e1302` 从 U 形变两条水平线，垂直段消失，`net` 从 `VCC+5V` 变 `""`
  - 部分线 `ok:true` 但几何完全没变（`e714`）
  - → 结论：`modify` 是**合并语义**，不能做「把这条线变成另一条线」（P18）
- **尝试 3 · `setState_Line()`**：方法存在、不报错，1.8 秒后重读**前后完全一致**（`e1302`、`e714` 双例）→ Source 层无效（P19）
- **尝试 4 · `remove` + `add` 重建**：单根实验成功且几何**精确**（`[955,330,940,330,940,330,805,330]` 原样落盘）。
  批量 18 根后：**差分短路归 0**、`DM=3`/`DP=3`/`CC1=2`/`CC2=2` 全部回正，但——
  - **GND 27 → 19 脚（−8）**，**+5V 16 → 11 脚（−5）**，网络 20 → 21
  - 根因：`orig-wires.json` 从 `.epru` 的 `lineGroup` 解析，**只覆盖 57 根中的 53 根**，缺的 4 根导致断线（P22）
- **★ 教训**：只看「短路消失」会误判成功。**必须比对 `netMap` 的引脚连接总数**，这一步此前没做，等于没验收。

---

### L-015 · 整体回滚验收通过：六个数与基线完全一致

- **指令行为**：`sys_FileManager.importProjectByProjectFile(备份 .epro2, operation:'New Project')` → 新工程 `460ca605…`「USB拓展坞-AI修复验证」→ `openProject` → `openDocument` → 跑 `wire-audit.js`
- **结果**：

| 指标 | 回滚后 | 基线 | 判定 |
|---|---|---|---|
| 导线 | 57 | 57 | ✓ |
| 段 | 173 | 173 | ✓ |
| 网络 | 20 | 20 | ✓ |
| 引脚连接 | 86 | 86 | ✓ |
| 异网络交叉 | 8 | 8 | ✓ |
| 差分短路 | 0 | 0 | ✓ |
| 标签悬空 / 重叠 / T接 / 端点重合 | 0/0/0/0 | 同 | ✓ |

- **结论**：**「从备份重导入」是唯一 100% 正确的回滚**，手工改线在几何来源不完整时必然留残。
- **工程状态**：`d458c680`（AI测试副本）已损坏，不建议再用；后续实验请用 `460ca605`。

---

### L-016 · 脚本与契约固化（响应「把一系列操作写成文档和脚本，插到环节下」）

- **指令行为**：新建 `scripts/` 目录与 `scripts/README.md`；把审计、修复、回滚三件事固化为脚本；把「改动后强制验收闭环」写进身份 2 的职责。
- **产出**：
  - `scripts/audit/wire-audit.js` —— 8 类检查一次出，主力
  - `scripts/audit/pin-endpoint.js` —— 引脚对位（已并入 wire-audit）
  - `scripts/fix/restore-wires.js` —— 历史反例（`modify` 版本，勿用）
  - `scripts/fix/rebuild-wires.js` —— `remove + add` 正确范式
  - `scripts/README.md` —— 每个脚本的调用方式、输出判读、标准闭环
  - `AGENTS.md` 身份 2 增加 **★核心动作：改动后强制验收闭环**（触发条件 + 五步 + 三层检查表）
  - `AGENTS.md` 硬约束 +3 条：写后必验收、禁 `modify` 还原、写后立即回读不可信
  - `execution-plan.md` 新增 E7b（用户手动改动审计）、E9b（整体回滚）、§3.5（三层检查与落点危险度）、§4（脚本与环节对应）
  - `cli-playbook.md` P18~P22、范式 G（验收闭环）、范式 H（精确还原/回滚）

---

### L-017 · 用户第二次手动改动：梳状短接（CC2/DP/DM 三网合一）+ 截图能力纠错

- **触发**：用户「我又加了一根线，穿过 cc2/dp/dm 网络标签，你有没有试过截图分析」。
- **先自检**：此前的"截图看过"不成立 —— 本会话 `getCurrentRenderedAreaImage` 已**冻结**（连截 3 帧字节全同，`blob=173517` / `b64=231356`），缩放返回值在变、图像不变。**这是当时没发现改动的原因之一。**
- **纠错**：改用 `sch_Document.renderRegion({projectId,schematicName:'Schematic1',pageName:'P1',region,width,format})`，
  返回值是 `{ok,value:File}`（**双层信封**），`FileReader` 转 base64 落盘。→ `scripts/audit/render-region.js`
- **截图结论**（`design/shots/render-e1202.png`、`render-cc2-short-wide.png`）：
  一根绿色竖线上端悬空（灰点）、下端悬空，中段在 CC2 / DP / DM 三处生成 **3 个红色 junction**，
  把 USB1 的 B5(CC2)、B6(DP2)、B7(DN2) 三条引出线短接在一起。
- **数据结论**（`wire-audit` 基线 vs 当前）：
  | 项 | 基线 | 当前 | 判读 |
  |---|---|---|---|
  | 网络数 | 20 | **18** | −2 |
  | 引脚连接 | 86 | **86** | 不变 → 是**合并**不是断线 |
  | CC2 成员 | R1.1, USB1.B5 | R1.1, U1.9, U1.10, A6, A7, B5, B6, B7 | 吞并 DP+DM |
  | `DP` / `DM` | 各 3 脚 | **消失** | 整体并入 CC2 |
- **定性**：不是"视觉上压住标签"，是**真实电气短路**：USB1 的 D+/D− 互短且短到 R1(5.1k) 上，U1 的 DP/DM/CC2 三脚互短。
- **根因图元**：`e1202`。基线 `[[115,645,145,645]]` 单段 → 现 15 段（x=115 竖线 y625→670 + 三个齿 y=635/645/655），
  并额外挂载 `Name=DM`(@115,635)、`Name=CC2`(@115,655) 两个属性（一个导线三个网络名）。
- **修复方案（待用户确认）**：`sch_SourcePrimitiveWire.remove('e1202')` → `add([[115,645,145,645]], net='DP')`
  → 等 2s → `wire-audit.js` 复验 `netMap` 与 `audit-restored.json` 逐键一致（20 网络 / 86 连接 / DP=3、DM=3、CC2=2）。
- **产出**：`cli-playbook.md` P23（截图冻结 + renderRegion 正解）、P24（梳状短接判据）、§3.2 接口补充、P5 修订、范式 A 修订；
  `scripts/audit/render-region.js`、`dump-net-geom.js`、`dump-all-wires.js`、`locate-labels.js`、`select-shot.js`。

---

### L-018 · 修复 L-017 的梳状短接（三次迭代，最终与基线逐键一致）

- **指令**：用户「就是这个短接三网络的线，然后你修复一下」，并纠正「我没操作过整体移动，原理图实图也没有问题」。
- **接受纠正**：L-017 里「几乎每根线段数都多」**不是用户改动**，是 `getAll()` 的读出口径
  （会把零长度段、回折段一并返回）。撤回该推断，diff 只以 netMap / 图元 id 为准。
- **修复前**：57→55 根、173→185 段、20→18 网络、86→86 连接（CC2 吞并 DP/DM）。

**三次迭代（每次都被验收拦下，没有一次"改完就算"）**

| 轮 | 动作 | 结果 | 被什么拦住 |
|---|---|---|---|
| p1 | `remove e1202` → `add [[115,645,145,645]] net=DP` | 20 网络 ✓，但连接 **84**（CC2 缺 B5、DM 缺 B7） | 少了 2 脚 |
| p2 | 补 `[[115,635,145,635]] net=CC2`、`[[115,655,145,655]] net=DM` | 57/173/20/**86** ✓，但 **B5↔B7 互换** | netMap 成员不一致 |
| p3 | 两根桩 net 对调（635→DM、655→CC2） | **全部一致** | — |

**根因（本轮最值钱的一条）**：`USB1` 符号的 B 面引脚在 y 轴上是**倒序**的。

```
B9 VBUS y=615   B8 SBU2 y=625   B7 DN2 y=635
B6 DP2  y=645   B5 CC2  y=655   B4 VBUS y=665
```
图上文字从上往下是 B4→B9，但 **B5 的 y（655）比 B7（635）更大**。
按「图形顺序」或「USB-C 标准排布」去推断谁该叫 CC2、谁该叫 DM，**必然错**。
唯一可靠来源：`sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)` 逐脚读 `getState_PinNumber()` + `x/y`。

**修复后的最终验收（`design/audit-final.json` vs `design/audit-restored.json`）**

| 项 | 基线 | 修复后 |
|---|---|---|
| 导线 / 段 | 57 / 173 | 57 / 173 ✓ |
| 器件 / 网络 / 连接 | 25 / 20 / 86 | 25 / 20 / 86 ✓ |
| netMap 逐键 | — | **完全一致（0 处差异）** |
| 异网络交叉 | 8 | 8 ✓ |
| 差分短路 / 重叠 / T接 / 端点重合 | 0 | 0 ✓ |
| 标签悬空 / 压线 | 0 / 0 | 0 / 0 ✓ |
| DRC | 0 error + 1 warn(CHECKFLOATPIN,10 悬空脚) | 同 ✓ |

**画面证据**：`design/shots/after-fix-usb1.png`（renderRegion 直出）——
B5/B6/B7 已是三根**各自独立**的短桩，左端全为灰点（悬空端点），无竖线、无 junction、无梳齿。
原故障图：`render-e1202.png` / `render-cc2-short-wide.png`。

**产出**：`scripts/fix/fix-e1202.js`（p1）、`fix-e1202-p2.js`（p2）、`fix-e1202-p3.js`（p3）；
`cli-playbook.md` P25；`eda-cli-map.md` 反查表补引脚坐标行。

---

### L-019 · 仓库骨架 + 工程本地备份可行性验证

- **指令**：同意整理仓库骨架；问「工程本地文件备份可行吗（虽然 EDA 有云备份）」。
- **EDA 内置版本能力（GUI，CLI 无接口）**：手动创建版本 15 份 / 自动备份 10 份（10~120 分钟）/
  缓存恢复 15 次（本地，每 5 分钟）/ 切换版本只能"恢复为新工程"。`dmt_Project` 只有
  open/create/copy/delete/move，**没有任何 version/history/snapshot 方法**。
- **赛事对应条款**：硬性交付要求第 2 条 ——「从项目启动起保留真实、连续的 commit / PR 记录，
  不得临近截止一次性上传」；交付平台必须是 GitHub 公开仓库。

**本地备份：可行，已跑通**

| 环节 | 接口 / 方法 | 实测结果 |
|---|---|---|
| 取整包 | `getProjectFileByProjectUuid(uuid,name)` | `.epro2` 559000 B |
| 写盘 | `saveFileToFileSystem(path, File)` | 返回 `true`；**只能写 `getEdaPath()` 之下**（P27） |
| 建目录 | `createDirectoryInFileSystem(fullPath)` | `true` |
| 拆分 | `scripts/backup/postprocess.py` | 7137 对象 → 52 个文档；SCH 284 KB / PCB 759 KB / 合计 2.2 MB |
| 可 diff | 两次导出的 `SCH_PAGE-2e50054e.jsonl` 逐行 diff | **2397 行零差异** |
| 不可 diff | 两次导出的 `.epro2` sha256 | 不同（zip 时间戳/缩略图）→ 只做兜底（P28） |

**踩到的坑**：`getDocumentSource(uuid)` 忽略参数，两次都返回同一个 `SCH_PAGE`（191377 B，只有
`client/updateTime` 不同）→ 逐文档导出此路不通，必须走 `.epro2` 解包（P26）。

**仓库**：`git init` 于工作区根；2 个 commit（骨架 + 换行符规范化）；168 文件 / 12411 行入库。
排除 `online-projects-backup/`（EDA 本地库 23 MB）、`*.epro2`、临时 raw json。
新增 `.gitignore` / `.gitattributes` / `README.md` / `docs/git-workflow.md`。

**产出**：`scripts/backup/backup-project.js`、`scripts/backup/postprocess.py`；
`cli-playbook.md` P26~P28 + §3.6 接口补充；`docs/git-workflow.md`（commit 规范、分支约定、与 EDA 备份的定位对比）。

---

### L-020 · 用户第三次手动改动：一根竖线串起 4 个网名（电源对地短路）→ 一次修好

**触发**：用户报「刚才我加了几根线」，要求检查并修复。

**检查（先跑 `snapshot.js`，3 秒定性）**
```
计数：导线 57→56  段 173→186  网络 20→17  连接 86→86  DRC 1→7 warn
```
网络少 3 而引脚连接**一个没少** → 合并类故障（P29 判据），不是断线。

**定位（`dump-power-attr.js` + `dump-wire-attrs.js`）**
- 一根线挂了 4 个名字：`{ e1664: ['DP4','GND','DM4','+5V'] }`
- `e1664` 基线 `[[105,260,75,260]]` 单段 → 现在 **21 段**，实质是 **x=75、y250→340 的竖线**
- 横向串起四个节点：GND(250) / DP4(260) / DM4(270) / +5V(315)
- 用户同时**删掉了**三根独立引出线：`e1767`(GND)、`e1667`(DM4)、`e2512`(+5V)
- 另加 2 根 net 为空的断头线：`83cbc4ca`(375,610→490,610)、`a4553e83`(480,660→480,745)

**后果**：GND 27 脚 + DP4 2 脚 + DM4 2 脚 **全部并入 +5V** —— 整板电源对地短路。
这个故障 DRC **不报**（只报 SHOWFLOATING/CHECKFLOATPIN），只有 netMap 能发现。

**修复（`fix-e1664.js` + `fix-e1664-p2.js`，remove + add）**
| 轮 | 动作 | 结果 |
|---|---|---|
| p1 | 删 `e1664`；按基线 add GND/DP4/DM4 | 三根成功；`+5V` 报 `WIRE_GEOMETRY_INVALID`（基线含斜线） |
| p2 | `+5V` 改用全直角等效折线（端点集合不变） | 成功 |

**验收**：`netMap` 逐键完全一致 → 20 网络 / 86 连接；GND 27 脚、+5V 16 脚、DP4 2 脚、DM4 2 脚全部复原；
差分短路 0；重叠/T接/端点重合 0；交叉 8（= 基线）。
DRC 3 warn = 1 `CHECKFLOATPIN`（基线）+ 2 `SHOWFLOATING`（用户新加的 2 根悬空废线，未删，待用户决定）。

**顺带纠正上一轮的误判**：段数普遍偏多**不是**用户拖动全图，而是 `add`/EDA 存储会插入
零长段与回折段（P30）。上一轮据此说「整张图都被拖动过」是错的，本轮已实测证伪。

**产出**：`scripts/audit/dump-power-attr.js`、`dump-wire-attrs.js`、`scripts/fix/fix-e1664.js`、
`fix-e1664-p2.js`；`cli-playbook.md` P29~P31；快照 `design/snapshots/after-fix-e1664.json`。

### L-021 · 2026-12-13 · GitHub 推送打通：真因是代理节点死，不是 git/TLS

**背景**：前四轮推送全部失败（`schannel handshake failed`、`openssl unexpected eof`、走 6010 得 502、
沙箱外同样失败）。期间试过 9 种组合：`http.sslBackend=openssl|schannel`、`http.schannelCheckRevoke=false`
（local + global）、`GIT_SSL_NO_VERIFY=1`、`http.version=HTTP/1.1`、`http.sslVersion=tlsv1.2`、
显式 `http.proxy`、`curl --ssl-no-revoke`、`GH_TOKEN` Basic 头 —— **全部无效**。

**真因**：Clash Verge 的 `Proxies` 策略组选中的 `🇭🇰 香港01 Hysteria2` 是 `alive=False, delay=0`。
其余节点均活（香港02 55ms / 日本01 67ms / 日本02 66ms / 泰国01 155ms / 加拿大01 332ms）。

**定位链**（每层都曾误判过，记下来）：

| 现象 | 误判 | 真相 |
|---|---|---|
| `Trying 198.18.0.46:443` | 域名被墙 | `198.18.x.x` 是 TUN fake-ip 段，DNS 服务器本身是 `198.18.0.2` |
| `Test-NetConnection github.com 443` = True | 网络通 | 连的是本地 TUN 网卡 |
| `schannel: failed to receive handshake` / `CRYPT_E_REVOCATION_OFFLINE` | 证书吊销检查 | 上游根本没通，只是超时位置看起来像吊销失败 |
| 走代理 `CONNECT` 返回 200 | 代理可用 | mihomo 收到 CONNECT 先回 200，之后才连上游 |
| 环境变量 `HTTPS_PROXY=127.0.0.1:6010` | 代理端口是 6010 | 6010 早已不监听；真实混合端口是 **7897**（`mixed-port`） |
| `curl 127.0.0.1:9097/version` 连不上 | 内核没起 | 控制接口只开命名管道 `\\.\pipe\verge-mihomo`，TCP 9097 不监听 |

**决定性判据**：`http://cp.cloudflare.com/`（纯 HTTP、走 7897）返回 **502** → mihomo 明确指出站失败，
比 TLS 错误更早更准。国内 baidu 200 + 境外 502 = 节点死。

**修复**：经命名管道 `PUT /proxies/Proxies {"name":"🇭🇰 香港02 Hysteria2"}` 切组 → 复查 `now` = 香港02 delay=55
→ `curl` api.github.com 得 403（链路通、未认证）、`curl github.com` 得 200、`git ls-remote` 拿到 `c44066b`
→ `git push -u origin main` 成功：`c44066b..cbc9102  main -> main`。

**命名管道踩的两坑**：① 必须 `NamedPipeClientStream`（TCP 连不上）；② 响应 `Transfer-Encoding: chunked`，
不手写 chunk 解码则 `ConvertFrom-Json` 报「无效的 JSON 基元: 14f51」（`14f51` 是 chunk 长度）。

**产出**：`scripts/repo/mihomo.ps1`（status / switch / delay 三动作）、`scripts/repo/push.sh`（等到可达再推）、
`cli-playbook.md` P32；`scripts/README.md` 新增 `repo/` 章节。

**顺带**：本地 5 个提交全部推上去了（`2780a9f` → `cbc9102`），工作区只剩 `scripts/repo/` 未提交。

**第二次推送（同一轮内又断）**：切到香港02 后成功推了 `cbc9102`，1 分钟后再推 `a9c36bb` 又报
`schannel handshake failed`。此刻 status 里香港02 仍显示 `delay=55`，但 `/proxies/.../delay` 实测
`{"message":"Timeout"}` —— **history 里的 delay 是历史快照，不能用来判活**。
改测日本01 得 `{"delay":64}`，切过去 → `curl api.github.com` 200 → `push.sh` 一次成功
（`cbc9102..a9c36bb`）。结论：机场节点分钟级抖动，必须靠 `push.sh` 重试而不是手动逐次试。

**已核对远端**：`origin/main == a9c36bb`，193 个文件，`scripts/repo/` 两个脚本都在。

---

### L-022 · 2026-12-13 · 用户告知后续四条流程；核对出「标签重叠」是检查缺口

**用户告知的后续流程**（原话保留在桌面 `LCEDA-后续流程提醒.md`）：

1. 检查网络标签之间不重叠以及纠正位置
2. 元件与元件间的相对坐标位置，以及元件间网络的相关性（去耦电容等）
3. 两元器件间未命名的导线命名
4. 原理图绘制的前提准备：器件选型（成本 / 功能场景 / 数据手册翻阅与信息提取 / 功能要求提问）+ PCB 大方向

**本轮唯一技术结论**：核对 `scripts/audit/wire-audit.js` 标签检查的实际覆盖面
（源码 L315-323 求 `rectHits`、L435-439 求 `dangling`、L462-467 输出）：

- 有：`dangling`（标签距线 ≠ 0 或网名与导线不一致）、`diffNetRectHit`（标签框压**异网络**导线）
- **无**：标签↔标签重叠、标签↔器件、标签↔电源/地符号

→ 第 1 条需求**当前没有任何脚本能跑**，`labels.danglingCount == 0` 只代表"没悬空"，不代表"没重叠"。
必须先补检查项才能进 E13。记为 **P33**（`[源码核对]`，不是推测）。

**产出**：桌面 `C:\Users\LNN\Desktop\LCEDA-后续流程提醒.md`（四条原话 + 每条判据与对应工具）；
`cli-playbook.md` P33；`execution-plan.md` 新增 E13~E16；`log.md` O-11。

**未做**：本轮**零写操作**，未新增/删除/修改任何图元；工程仍是干净基线（57/173/20/86，DRC 1 warn）。

---

### L-023 · 2026-12-13 · 工程树归集：3 个拓展坞工程，2 个副本收进文件夹

**起因**：用户发现工程树里有 3 个「USB拓展坞」，问是不是备份、能否建文件夹或隐藏。

**只读盘点**（`scripts/audit/list-projects.js`，session `88548e27`）：

```
团队 teamUuid = 5dfafee3…   工程 29 个，全部 folderUuid = 空（全在根目录）
已有文件夹 6 个（用户自建，全空）：拓展板项目 / 开源 / 开发板 / 能跑就行 / 教程 / 创作
拓展坞相关 3 个：
  c963cd81  USB拓展坞                ← 原件，当前打开，未动过
  d458c680  USB拓展坞-AI测试副本      ← 用户改坏 + 手工修复不彻底（GND 少 8 脚）
  460ca605  USB拓展坞-AI修复验证      ← 从 .epro2 重导入，等于基线
另：a42bff1b H750VBT拓展板 是另一个工程，未动
```

**接口更正**：`dmt_Project` 实际有 **14 个方法**（早前只记 4 个），含 `moveProjectToFolder`；
另有 **`dmt_Folder` 7 个方法**（`createFolder` / `getFolderInfo` / `getAllFoldersUuid` …）。
→ 「建文件夹归档」CLI 能做，不必 GUI 手点。已更正 playbook §3.1。

**写操作**（`scripts/fix/move-projects.js`，用户选定方案：新建文件夹）：

```
createFolder('USB拓展坞·AI副本', teamUuid) → f76c0bd8…（created=true）
moveProjectToFolder(d458c680…, f76c0bd8…) → true
moveProjectToFolder(460ca605…, f76c0bd8…) → true
```

**验收（关键）**：`moveProjectToFolder` 返回 true，但 `getProjectInfo(pu).folderUuid` 连续 5 轮
（间隔 2.5s、共 10s）**始终为 null**。真正的判据是反向查询：

```
getAllProjectsUuid(teamUuid, f76c0bd8…) → len=2  hits=[d458c680, 460ca605]  ✓
getFolderInfo(teamUuid, f76c0bd8…)      → name=USB拓展坞·AI副本, parent=team  ✓
getAllProjectsUuid(teamUuid)            → 29（总数没少，工程未丢）  ✓
```

→ 记为 **P34**（三条坑：`getAllProjectsUuid` 必须位置参数、`folderUuid` 不回填、`teamUuid` 冒充
`folderUuid` 会回落查全团队）。

**未做**：未删除任何工程（`d458c680` 仍保留在文件夹里）；未改图元；`a42bff1b H750VBT拓展板` 未动。

---




| 编号 | 事项 | 阻塞原因 | 下一步 |
|---|---|---|---|
| O-1 | PCB 报 `netlist does not match` 未定性 | `netlistComparison` 两次失败（跨文档空串、会话失效） | 见 `execution-plan.md` §1 |
| O-2 | ~~USB4/USB5 pin7 悬空是否为漏画~~ | **已闭合**（L-011）：是 NC 标识只加在 USB5 导致的不一致，非漏画 | 转 E9 统一标识策略 |
| O-3 | 4 个安装孔是否 NPTH | API 无法判定 | 打样前与板厂对齐 |
| O-4 | 丝印图片是否溢出板框 | 数据与截图矛盾 | 目视复核 |
| O-5 | 17 个料位无立创编号 | 未开始 | E10 |
| O-6 | netLabel（导线上命名标签）的真实行为未实测 | 本板未使用该类标签，无法在现有工程上验证 | 在副本上新建一个 netLabel 做实验（E7a 执行时顺带） |
| O-7 | 长 id 导线（`30966c8fde0aa07a`）与短 id 导线（`e714`）差异原因 | 无文档说明 | 暂不追，记录现象 |
| O-8 | `orig-wires.json` 缺 4 根线的几何 | `.epru` 的 `lineGroup` 只覆盖 53/57，其余无几何记录 | 若要支持精确还原，需换用「在编辑器中读基线」而非解析 epru |
| O-9 | `modify` 的合并语义是否只发生在多段线上 | 单段线（`e1212`、`e1546`）表现正常，多段线出问题 | 待单独设计对照实验 |
| O-10 | ~~用户新加的两根悬空废线是否删除~~ | **已闭合**：已按用户确认删除（`83cbc4ca`、`a4553e83`），DRC 回落到 1 warn = 基线值 | — |
| O-11 | **标签↔标签重叠无检查项** | `wire-audit.js` 的 `labels` 段只有 dangling + diffNetRectHit（P33）；标签↔器件、标签↔电源符号同样未查 | E13 第一个动作：补检查项并先跑出重叠清单 |

## L-023 · 新建「Arduino UNO R3 最小系统板」原理图工程：从零到出图

**日期**：2026-12-14 ｜ **身份**：2（践行者）+ 新建工程（无副本基线，全程离线预检把关）

### 指令序列

| 步 | 调用 | 结果 |
|---|---|---|
| 1 | `dmt_Project.createProject` + `dmt_Schematic.createSchematic` / `createSchematicPage` | 工程 `50890104b60a4ad58b9ec7504028c606`，A4（1170×825），图页 `P1` |
| 2 | `lib_Device.batchSearchDevices` + `getByLcscIds` | 30 个器件的立创编号与库 UUID 全部确认（库 UUID `0819f05c4eef4c71ace90d822a990e87`） |
| 3 | 探针：`SCH_PrimitiveComponent.create` | **卡死超时** → 画布路径在 CLI 下不可用，改 Source 写盘路径 |
| 4 | `lib_Symbol.getGeometry` 普查 19 类符号 | 拿到每类符号的本体包围盒与引脚相对坐标，用于离线排布 |
| 5 | `sch_SourcePrimitiveComponent.add` ×30 | 全部落位成功 |
| 6 | `sch_SourcePrimitiveWire.add` ×137 | 每根引脚一律引 40 长桩线 + 网络名，同名跨组自动合并（P 已验证） |
| 7 | `sch_SourcePin.setNoConnect` ×13 | 未用引脚标 NC |
| 8 | `sch_Netlist.getNetlist` + `sch_Drc.check` | 38 网络 / 137 引脚连接，逐键零差异；DRC 0 项 |
| 9 | `sch_Document.renderRegion` | 整页 PNG + 局部放大，目视复核 |

### 中途做的两轮返工（都有据）

**返工一：桩长 30 → 40。** 30 时网络名落在 5 栅格点上，DRC 报 `NETOBJECTONGRID`；改 40 后 0 项。
**返工二：整页重排（间距 30 → 46）。** 见 P37/P38：文字叠压，预检报 0 是模型缺项。补了文字带检查后
重排（本页 30 器件全部重放、137 根桩线重画），重排前后 `netMap` **逐键零差异**，DRC 仍 0。

### 本轮新增的可复用件

- `scripts/build/uno_layout.py`：离线布局 + 碰撞预检（含文字带三类检查）
- `scripts/build/uno_titles.py`：标题自动搜空位（复用同一套矩形/线段模型）
- `scripts/build/uno_gen.py`：由 `uno-plan.json` 生成 A/B/C 三段可执行脚本
- `scripts/build/uno-r3-clear2.js`：Source 路径清空整页（P35）
- `scripts/build/uno-r3-titles.js`：标题写入 + 样式（内容匹配，不依赖图元 id，可重复执行）
- `scripts/build/uno-r3-verify.js`：一次回读 器件/导线/文本/网络成员/DRC

### 未闭合

- 工程**改名/改描述**接口恒 `false`（P34）→ 阶段说明靠 `createProject` 时的描述承载，已在描述里写明
  「身份2 践行者 / E16+E9a」与验收数字
- 只做到原理图；PCB 布局布线（E17）未开始
- 全页仍是"每引脚一根短桩 + 网络名"范式，未画总线与跨块长线

## L-024 · 审查段：三个可读性问题登记 + 四个待解决流程入表 + 双段模式固化

**日期**：2026-12-14 04:2x ｜ **身份**：审查者（第一段执行见 L-023）｜ **零写操作**（未动任何 EDA 图元）

### 本轮只做文档，不做修复

用户明确要求：**问题只记录，不修复；流程文档里的条目 AI 不自行开工，等用户主导。**
因此本轮没有任何 `invoke` 写调用，工程状态未变（30/137/38/137，DRC 0）。

### 三个问题（现象与出处已落到 `docs/pending-flows.md` B 段）

| 编号 | 现象 | 出处（可复查） | 引出流程 |
|---|---|---|---|
| B-1 | 功能块标题与电路图形重合；处置沿革 = 先删再补 → 手调 4 条坐标 → 自动搜空位 | `uno-r3-full2/3/4.png`、`uno-r3-v2.png`；`uno-r3-text-move.js`、`uno_titles.py` | E19、E20 |
| B-2 | 只有"单引脚短桩 + 网名"，元件之间没有直观连线（电气对、看不出接哪） | `uno-verify2.json`（38 网络零差异）、`uno-r3-schematic-final.png` | E21 |
| B-3 | 9 条标题 + 30 器件 + 137 网名，全靠坐标远近暗示归属，编号顺序 ≠ 阅读顺序 | `uno-titles.json`、`uno-r3-schematic-final.png` | E22 |

**记一条易误读处**：`uno-r3-titles.js` 是"先删旧文本再写新的"，中间态等于"去掉标注"；
实际处置是**换位置**（先手调，后自动搜位），不是取消标题。

### 三个问题各自拆出的待探究方向

| 问题 | 方向一 | 方向二 |
|---|---|---|
| B-1 | E19 局部/整块电路移动（导线不跟随 → `remove + add` 重写；`netMap` 要逐键不变） | E20 文字↔图形冲突检查（无文本包围盒接口，锚点/行高/换行均未实测） |
| B-2 | E21-a 单件 + 桩线 + 网名作为单元移动（移动 = 删旧桩 + 按新坐标 add） | E21-b 同网络多段并成一条线（一网一线；`modify` 是合并段语义不能用来拼线） |
| B-3 | E22 用框约束分区（rect/frame/group 类图元是否存在都还没查） | 编号与阅读顺序对齐、导出 PDF 可读 |

依赖：**E19 → E20 → E22 → E21**（E19 是地基；E21 需先把元件挪近才有意义）。

### 本轮文档变更

| 文件 | 变更 |
|---|---|
| `docs/pending-flows.md` | **新建**，问题登记唯一来源（A 段旧工程 4 条迁入 + B 段本轮 3 条 + C 共性 + D 检查手段现状） |
| `docs/execution-plan.md` | 新增 E19~E22，状态一律「未开始 · 不自动执行」，`证据` 列回指 pending-flows |
| `docs/build-journal-uno-r3.md` | **新建**（原名 `build-journal.md`，同日改名），本轮 17 节因果链（起点→死路→假设验证→写盘→返工→审查五问→依赖链） |
| `AGENTS.md` | 新增「★ 固定模式：执行 → 审查（两段式）」+ 审查五问 + 产出三件 + 「待解决流程不自动开工」；文档地图补 2 行；工程状态表补 UNO R3 |
| `C:/Users/LNN/Desktop/LCEDA-后续流程提醒.md` | 改为**索引版**（全文以项目文档为准），列 7 条活问题与依赖顺序 |

### 审查五问的答案（本轮的自我判定）

| 问 | 答 |
|---|---|
| 结论站得住？ | 电气结论站得住（`netMap` 逐键 0 差异 + DRC 0）；可读性结论**只有目视**，无判据 |
| 哪些是推断？ | 文本锚点语义、行高系数、框类图元是否存在、总线语义——全部标「未验证」 |
| 方法集缺什么？ | 缺"从零建图"整条线（已补 `scripts/README.md` build 段 + E17/E18 + P34~P38） |
| 有副作用？ | 画布 `create` 超时一次（`getAll` 已确认空跑）；`delete` 试错 3 次，无脏数据 |
| 留了什么给人？ | 3 个问题 + 4 条流程 + 1 个双段模式 |

**未做**：E19~E22 的任何探究（按约定等用户主导）；云端未同步，仅本地提交。

---

## L-025 · 文档改名：`build-journal.md` → `build-journal-uno-r3.md`（约定一项目一份）

**日期**：2026-12-14 04:28 ｜ **身份**：文档维护 ｜ **零 EDA 写操作**

**起因**：用户指出 `build-journal.md` 后续只会写 UNO R3 的内容，而其他硬件设计项目也要有各自的同类文档；
原文名是通用名，会导致"新项目往旧文件里续写"的歧义。改名 + 立约定。

| 动作 | 结果 |
|---|---|
| `git mv docs/build-journal.md docs/build-journal-uno-r3.md` | 保留历史（`git log --follow` 可追溯） |
| `AGENTS.md` §二 产出三件 | 改为 `docs/build-journal-<项目>.md`，注明**一个硬件项目一份，不混写** |
| `AGENTS.md` §五 文档地图 | 当前篇指向 `-uno-r3`，另加一行「后续硬件项目 `build-journal-<项目>.md`，首轮绘图收尾时创建」 |
| 本篇头部 | 加「范围」段：本文件只写 UNO R3；跨项目通用方法进 `cli-playbook.md` |
| `docs/log.md` L-024 | 顺带修正两处旧引用（`build-journal.md` → 新路径；`见 L-013` → `见 L-023`） |

**约定（判据）**：新硬件项目的因果链**新建** `docs/build-journal-<项目>.md`，
不往现有篇追加；只有"换了项目也成立"的方法才回写 `cli-playbook.md`。
这样 `pending-flows.md` / `execution-plan.md` 保持跨项目共用，过程记录按项目隔离。

---

## L-026 · 原件原理图：7 根无名导线命名（E15）+ 交叉项按用户要求不动

**日期**：2026-12-15 01:10–01:30 ｜ **身份**：2 践行者 ｜ **工程**：**原件** `c963cd81`（用户明确指定，非副本）
**前置**：`.epro2` 备份 → `design/backups/orig-20261215-pre/project.epro2`（557,520 B）

### 开场审计（不是"工程有问题"，而是"没有故障可修"）

| 项 | 实测 | 与基线 `clean-baseline.json` |
|---|---|---|
| 导线 / 段 | 57 / 173 | 一致 |
| 网络 / 引脚连接 | 20 / 86 | `netMap` **逐键 0 差异** |
| 重叠 / T接 / 端点重合 | 0 / 0 / 0 | 一致 |
| 差分短路 | 0 | 一致 |
| 折点压引脚 | 84（`atBend` 全 false） | 84，一致 |
| DRC | 1 warn | 一致 |

**结论**：无短路/断线。用户要的「修复」只能是缺陷类，故给出四类候选并让用户选：
① 7 根 `net` 为空的导线命名 ② 统一 SHELL NC 消 warn ③ 8 处异网交叉避让 ④ BOM。
用户选 **①**，并对 ③ 明确「这个别动」（③ 待解释后再定）。

### 关键认知：`net` 为空 ≠ 悬空

7 根线里 **5 根早已电气连通**，EDA 给未命名网络自动取名 `$1N<首根导线 id>`：

| 线 | 两端实际引脚 | 自动网 | 语义（按 U1 引脚名） | 处置 |
|---|---|---|---|---|
| `e922` | C2.1 ↔ U1.13 `VDD33` | `$1N922` | 3.3V 去耦 | ✅ `modify({net:'VDD33'})` |
| `e927` | C1.1 ↔ U1.14 `VDD18` | `$1N927` | 1.8V 去耦 | ✅ `VDD18` |
| `e998` | U1.15 `XOUT` ↔ X1.1 | `$1N998` | 12MHz 晶振输出 | ✅ 重建直角 + `XOUT` |
| `e1019` | U1.16 `XIN` ↔ X1.2 | `$1N1019` | 晶振输入 | ✅ `XIN` |
| `e2828` | R3.2 ↔ LED1.2（**坐标重合**，零长线） | `$1N2828` | 限流电阻→LED 阳极 | ✅ 网络标签 `LED_A` |
| `30966c8f` | USB1.B12(GND) ↔ GND 符号 | 无（符号定网） | 接地桩 | ✅ 命名 `GND` |
| `3ebc2393` | GND 符号 ↔ USB2.7(SHELL) ↔ C7.2 ↔ C6.2 | 无（符号定网） | **有效接地折线** | ⛔ 不改 |

`3ebc2393` 单独查证（`region-dump` 150~260 / 240~350）：它把 GND 符号、`USB2.7`、`C7.2`、`C6.2`
连成 GND，三脚在网表里都确实是 GND；`net` 字段空是**正确状态**（网络由 GND 符号的 Global Net Name 决定），
对它 `modify({net:'GND'})` **静默失败**。它的真实缺陷是形状（3 段回折 + 1 段 y=314.99999999999994 伪斜线），
属于「一网一线」的画法问题（E21），不是本轮范围。

### 三个接口行为（本轮实测，已进 playbook P39~P42）

| 接口 | 行为 | 后果 |
|---|---|---|
| `modify(id, {net})` | 只改 net，几何逐段不动 | ✅ 首选；几何全正交时不会膨胀段数 |
| `modify(id, {net})` 于**含斜线**导线 | **静默失败**（返回异步对象 ok，落盘后 net 仍空） | 必须改走 `remove + add` 重建直角 |
| `SourcePrimitiveWire.remove(id)` | 报 `PARAM_REQUIRED: remove 缺少必填参数：options` | ⚠️ 而随后的 `add` 会成功 → **新旧两条线并存** |
| `addNetLabel({net,x,y})` | 零长线唯一可行命名路径；回读 `$1N2828` 消失、`LED_A` 成员正确 | ✅ |

**本轮踩到的实际事故**：`e998` 首次重建时 `remove` 只传 id 失败、`add` 成功 → 58 根导线、两条 XOUT 重叠。
处置：修 `rewire.js` 的 remove 签名 + 删除前回读确认线已消失 + 用参数化版 `remove-orphan-wires.js` 删掉残留旧线（58→57）。

**第二处返工**：新 XOUT 线首段为 (805→889)，中点 x=847 不在 10 栅格 → DRC 由 1 warn 变 **2 warn**（`NETOBJECTONGRID`）。
处置：路径改为 `805→895→895,375→889,375`（首段中点 850），warn 回到 1。

### 最终验收（`design/snapshots/clean-after-naming.json`）

```
57 导线 / 173 段 / 20 网络 / 86 连接 / DRC 1 warn(CHECKFLOATPIN)
重叠 0 / T接 0 / 端点重合 0 / 差分短路 0 / 交叉 8（基线值，未动）
netMap 逐键 diff（5 个重命名归一后）= 0
```

`python scripts/audit/diff-nets.py clean-baseline.json clean-after-naming.json --rename '$1N922=VDD33,...'`
→ `nets 20 vs 20 | pins 86 vs 86 | diff keys: 0`

**渲染确认**：`renderRegion` 出图，`X1 12MHz` 旁的 `XIN/XOUT/VDD18/VDD33` 四个网名各自落在对应线上。
**遗留**：`LED_A` 标签锚点只能在两脚重合点 (890,585)，文字被 LED 符号压住 → 归入 E13（标签位置纠正）。

### 本轮新增脚本

| 脚本 | 作用 |
|---|---|
| `audit/probe-empty-wires.js` | 无名导线普查：两端引脚 + 自动网名 + ORPHAN/CONNECTED_UNNAMED 定性 |
| `audit/region-dump.js` | 矩形区域「导线段 + 引脚 + 器件」三联清单（斜线/零长/回折标出） |
| `audit/drc-dump.js` | DRC 条目明细（type+rule）+ 导线 net 全表 |
| `audit/diff-nets.py` | netMap 逐键比对，支持 `--rename` 归一 |
| `fix/set-wire-net.js` | 只改 net 不动几何，改后回读几何逐段比对 |
| `fix/rewire.js` | 单根删旧建新（入参正交/连通校验，删后确认消失） |
| `fix/add-netlabel.js` | 零长线/孤立线的网络标签路径 |

---

## L-027 · SHELL 悬空脚统一打 NC：DRC 从 1 warn 到 **0 项**

**日期**：2026-12-15 01:40 ｜ **工程**：原件 `c963cd81` ｜ **用户决策**：四口 SHELL 全部打 NC

### 决策依据（不是"顺手清 warn"）

DRC 那 1 warn 的 10 个脚，按连接器分布并不一致：

| 连接器 | 5 | 6 | 7 | 8 | 备注 |
|---|---|---|---|---|---|
| USB2 | 悬空 | 悬空 | **接 GND** | 悬空 | 同壳一半接地一半空 |
| USB3 | 悬空 | 悬空 | **接 GND** | 悬空 | 同上 |
| USB4 | 悬空 | 悬空 | 悬空 | 悬空 | 四脚全空 |
| USB5 | NC | NC | NC | NC | 原设计已声明不用 |

两条路差别很大：**全接地**要加线（GND 27→37 脚、连接数上升、`netMap` 必变）；
**全 NC** 只改引脚属性（`netMap` 逐键不变）。用户选**全 NC**，并已知代价：
USB2/USB3 会出现「7 脚接地 + 5/6/8 声明不用」的内部矛盾（已写入 `AGENTS.md` 基线段）。

### 接口与判据

```js
sch_SourcePin.setNoConnect({ projectId, schematicName, pageName, primitiveId, pinId, noConnect })
```

`pinId` 必须带器件前缀：DRC 给的 `primitiveId: "e393-e3"`，前半 `e393` 是**器件**图元 id、
整串才是 `pinId`，两者都要传且保持一致。

执行 `scripts/fix/set-nc.js --args '{"fromDrc":true,"designators":["USB2","USB3","USB4"]}'`
（目标直接从 DRC 的 `CHECKFLOATPIN.primitives` 取，免手抄）：

```
tried 10 / ok 10 / skipped 0 / failed 0
drcAfter {total: 0, byType: {}}
netCount 20 / connCount 86
```

### 验收（`design/snapshots/clean-shel-nc.json`）

```
57 导线 / 173 段 / 20 网络 / 86 连接 / DRC 0 项
netMap 对 clean-after-naming 逐键 diff = 0
```

渲染 `design/shots/usb2-nc.png`：USB2 的 5/6/8 显示绿色 NC 叉，7 脚仍是绿线接 GND 符号 —— 矛盾点如实可见。

**本轮至此的全部改动（原件）**：5 个自动网名命名 + `e998` 直角重建 + `e2828` 网络标签 + 10 引脚 NC。
六项基线数字与 DRC 均向好的方向收敛，`netMap` 语义零变化。

---

## L-028 · 「8 处异网络交叉」实为数据层幽灵段：画布不画 DIAGONAL

**日期**：2026-12-15 01:42 ｜ **工程**：原件 `c963cd81` ｜ 只读，零写操作

用户要求把「VCC+5V 两条斜线穿 4 组信号线」截图看看。三张 `renderRegion` 出图
（`design/shots/cross-both.png` / `cross-left.png` / `cross-right.png`）：

- 左簇（USB1 侧，x 100–145）：图上是一个**正交方框**，框内 CC2/DP/DM 三条水平线，**没有斜线**
- 右簇（USB5 侧，x 255–310）：同样是方框，框内 DM/DP/CC1
- 两簇形状对称，各一个红色 VBUS 结点

回读 `region-dump` 的 `segKinds` 才对上：

```
e1302  segs 7  ['ORTHO','DIAGONAL','ORTHO','DIAGONAL','ORTHO','ORTHO','ORTHO']
       badSegs idx1 [145,615,100,665]   idx3 [100,615,145,665]
```

**两端是 USB1.B9(145,615) 与 USB1.B4(145,665)，同为 VBUS/VCC+5V** —— 一根线把一个网络的两个脚
用 7 段回折连起来（最短只需 1 段竖线），中间白绕两圈并插了两条 45° 斜线。

所以 `wire-audit.js` 报的 8 处 `crossing` 全部来自这两条 **DIAGONAL 段**，
而 `sch_Document.renderRegion` **不绘制斜段** → 图纸上从来没有「斜线穿过信号线」的观感。

| 之前说法 | 更正 |
|---|---|
| 「两条斜线在图上看起来像接了线，有视觉误导」 | 图上没有斜线，是正交方框；交叉只存在于 `line` 数据 |
| 「8 处交叉需重走线避让」 | 视觉上无需避让；该改的是**这根线的画法本身**（一网一线 / 7 段回折，归 E21） |

已回写 `cli-playbook.md` P44（`line` 与渲染两套真相，判几何用 line、判观感用渲染）。
未做任何写操作，基线（57/173/20/86，DRC 0）不变。

---

## L-029 · 标签与图形重合：像素判定 + 方向 1/2 可行性实测

**日期**：2026-12-15 02:10–02:25 ｜ **工程**：原件 `c963cd81` ｜ 用户前提：当前工程是他**手动整理完**的状态

### 一、怎么判断文字压没压住图形

CLI 无字符包围盒（`--search "BoundingBox"` = 0 条，`SYS_FontManager` 无 measureText），
能拿到的只有锚点 / FontSize / AlignMode / Rotation / 文本。
→ 用 `renderRegion` 出图，按固定配色分离图层（P45），`design/analyze-overlap.py` 判三态。
实测可分：LED_A 原态 `wire 112`／XIN 原态 `wire 332+sym 288`／U1 左侧那列 `只有 pin 57`（CLEAR）。

### 二、方向 1（挪标签）—— 零电气风险，结论反直觉

| 实验 | 结果 |
|---|---|
| `updateNetLabel` 沿线移动 VDD18 (815,350)→(825,350) | 生效，`netDiff 0` |
| **脱线**移动 (825,355，y 偏 5) | 生效，`netDiff **0**`，网络 20/连接 86 不变 |
| `align: null` 写回 | **无效**（仍是旧值），只能设具体枚举 |

**归属靠 `parentPrimitiveId`，不靠坐标吸附** —— 挪到线外也不丢网络。这一条推翻「标签必须贴线」的直觉。

XIN「原点属性不同」的真因 = `alignMode 7`（文字在锚点左下），其余标签 `null ≡ 3`（右上）。
LED_A 原 `align 3` 压 LED 三角 → 改 `1`（文字转右下）后 `analyze-overlap` 从 `OVERLAP` 变 **`CLEAR`**；
XIN 改 `1` 又改 `3`，`3` 时文字回到右上、不再压 16 脚名，但会压住自己网络的斜线段（`wire 664`）——
因为 `e1019` 本身是 5 段含 2 斜的回折线，没有干净落点。

### 三、方向 2（移元件）—— 可行但要付「重画导线」的钱

`update({primitiveId,x,y})` 移动 R3 dx=−5：引脚跟随、**导线一根不跟随**、`+5V`/`LED_A` 各掉一个成员，连接 86→84。
移回原位恢复 86。→ 「移动元件保持连接」必须同时重建相关导线（P47）。

### 四、优先级

① 挪标签（0 风险） → ② 改 alignMode（0 风险，专治「锚点无处可去」） → ③ 重画导线（netMap 逐键验收） → ④ 移动器件（最高）

### 五、本轮实际改动（两处，已验收）

- `LED_A`（58051299…）`align 3 → 1`：压 LED 三角 → CLEAR
- `XIN`（e1027）`align 7 → 3`：不再压 `16` 引脚名（仍与自己网络的斜线相切，待 `e1019` 重画后彻底解决）

验收：`design/snapshots/after-label-align2.json` 对用户整理后的基线 `after-led-align.json`
**netMap diff keys 0**；57 导线 / 173 段 / 20 网络 / 86 连接 / DRC 0 全部不变。

### 六、附带更正

此前认为 LED_A 挂的是「零长线」——实测 `e2828` 是 `(890,585)→(865,585)` 的 25 长直线；
零长的是 `e2865`（R3.1 ↔ +5V 符号，`(825,585)` 与 `(825,585)` 重合）。

---

## L-030 · `e1019` 重画成直角 → XIN 并入对齐列（DRC 0，netMap 逐键 0）

**日期**：2026-12-15 02:20 ｜ **工程**：原件 `c963cd81` ｜ **用户确认**：接着做（上轮提议的「重画 e1019 + XIN 对齐 815」）

### 起因

`e1019`（`XIN`）是 5 段自交回折线，首尾端点都不在引脚上，连通靠两个**中间折点**恰好压在
`X1.2 (830,375)` 与 `U1.16 (805,370)`。它没有干净的文字落点 —— 上轮把 XIN 从 `align 7` 改成 `3` 后
不再压 `16` 脚名，却压到自己网络的斜段。

### 设计

端点必须落在两个引脚上：`U1.16 (805,370)` → `X1.2 (830,375)`。取 2 段直角，
垂直段落在 `X1.2` 的 x 上（即 `830,370 → 830,375` 竖直入脚，最短且视觉上「从引脚正下方接入」）。

### 执行与回读

```
rewire e1019 segs=[[805,370,830,370],[830,370,830,375]] net=XIN
→ ok  newId=901240b48fa4261f  net='XIN'
     回读 segs 3 段（EDA 自插 1 段零长 [830,370,830,370]，已知行为 P30）
```

**关键发现（P48）**：标签 `e1027` 随旧线被删，EDA **自动重建**同名标签 `65c7c770029ddc80`，
初位 = 首段中点 `(817.5, 370)`，`align = null`（≡3）。所以「XIN 的 alignMode 是 7」这个异常
不是手动修的，是重画线时被一并清掉的。

随后 `move-netlabel` 把锚点从 `817.5` 平移到 `815`：`netDiff = []`，`onWireAfter` 仍命中新线首段。

### 验收

| 项 | 改前 `pre-e1019` | 改后 `after-xin-fix` |
|---|---|---|
| 导线 / 段 | 57 / 173 | 57 / **171**（回折变直，-2） |
| 网络 / 连接 | 20 / 86 | 20 / 86 |
| DRC | 0 | **0** |
| 标签数 | 78 | 78（`e1027` 出、`65c7c770…` 入） |
| `netMap` | — | **逐键 diff = 0** |
| 交叉 / 重叠 / T接 / 端点重合 / 差分短路 | 8 / 0 / 0 / 0 / 0 | **8 / 0 / 0 / 0 / 0** |
| 折点压引脚 `midCross` | 84 | **76**（少 2 个回折点） |

四个标签现在完全成列：`VDD33 (815,340)` / `VDD18 (815,350)` / `XOUT (815,360)` / `XIN (815,370)`，
`alignMode` 全为 `null`（≡3），间距等 10。渲染 `design/shots/xin-fixed.png`：`analyze-overlap` 判 **CLEAR**
（`touchPixels` 空、`intrusionRatio 0.0`）。

### 交叉数为什么没降

`e1019` 那 2 条斜段只和自己交叉，不与其他网络相交 → `wire-audit` 的 8 处全部来自 `e1302`/`e1381`
（`VCC+5V`，P44 的幽灵段，用户已定不动）。**别拿「重画完交叉数该减」当验收判据。**

---

## L-031 · 盲检（不看历史快照）建立 + 修 3 处标签问题 → 正式基线

**日期**：2026-12-15 02:32 ｜ **工程**：原件 `c963cd81` ｜ **用户要求**：又改了图，**不得靠快照 diff 找问题**

### 盲检流程（新沉淀，见 P49）

1. `snapshot.js` → `design/bc-snapshot.json`（只作定口径，不拿历史基线比）
2. **语义自洽**：`scripts/audit/blind-check.py` 判 B1~B5
3. **像素**：`scripts/audit/scan-overlap.sh` 全页 4×3 分块 → `scan-overlap.py` 按 `touchPixels` 排序
4. 对最高分的块 `renderRegion` 缩小看真实画面

### 盲检抓到的问题（全部来自当前图纸自洽）

| # | 问题 | 自洽判据 | 证据 |
|---|---|---|---|
| 1 | `XOUT` 标签 `rotation=90`（全页唯一被旋转的标签） | 所有网络标签 rot 应一致为 0 | 块 `1_3` OVERLAP：`sym 196 + wire 131`，图见竖排文字压 X1 引脚与导线 |
| 2 | 四标签列散：`VDD33(840,340)` `VDD18(835,350)` `XOUT(820,360)` `XIN(830.02,372.64)` | B4 同列 x 对齐、y 等距 | xs 分散 20、gap 不齐 |
| 3 | `LED_A(890,585)` 压 LED1 三角（align=1 已对，锚点未回 865） | 像素 sym/fill 接触 | 块 `2_3` OVERLAP：`fill 35 + sym 89` |

开头的「数量」是陷阱：改前 57/171/20/86/DRC 0 与上轮**完全一样**，只有 `midCross` 76→80、
空名线 1→3（`e2890` 新零长）是线索；**盲检没有用它们**，直接用自洽判据定位。

### 修复（5 次 move-netlabel，全部 `NET_UNCHANGED` + `netDiff []`）

- `XOUT 48483894ed51506d` → `(815,360) rotation 0`（`move-netlabel.js` 补了 rotation 透传 + 回读校验）
- `VDD33 e933` → `(815,340)`；`VDD18 e935` → `(815,350)`；`XIN 65c7…` → `(815,370)`
- `LED_A c7027e79…` → `(865,585)`

### 验收（`design/snapshots/after-blind-fix.json`）

```
netMap 对 bc-snapshot 逐键 diff = 0
57 导线 / 171 段 / 20 网络 / 86 连接 / DRC 0
标签 id 集合不变（仅 5 个坐标/旋转修正）
覆盖块 1_3（327→0）、2_3（124→0）→ CLEAR；局部 XIN 区、LED 区 analyze-overlap CLEAR
```

### 残留（已知、非本轮引入）

- 5 块 `pin` 接触：标签锚点贴灰色引脚端点（`1_2` U1 左侧列、`2_1` CC1/CC2、`2_0` GND+X、`0_2` DP1）
  —— 锚点就在引脚上，文字自然贴点，判为**正常形态**
- `0_0` 的 `sym 166`：USB2/USB4 器件描述（"USB-A型母座…直边"）压左下 GND 符号、`+5V` 压符号
  → 器件属性文字，归 E20（不在本轮，未动）

**结论**：本轮盲检有效、修复零电气风险 → `after-blind-fix.json` 定为**正式基线**。

---

## L-032 · 本轮实测映射回写 `docs/eda-cli-map.md`

**日期**：2026-12-15 02:46 ｜ **工程**：原件 `c963cd81` ｜ **性质**：只改文档，无工程写操作

回写内容（全部来自本轮 P43~P48 实测）：

- §1 表格补：网络标签 Key=`Name`（非 `Global Net Name`）、归属字段 `parentPrimitiveId`、朝向 `AlignMode/Rotation`、重画后标签自动重建、NC 写入接口及 DRC `pinId` 格式（`e393-e3`）、导线自动名 `$1N<wireId>`、斜段 DIAGONAL
- §3 补 `Wire.Net` 空串三种情况（符号定网折线 / 零长线 / 未命名线）
- §4 反查表补 8 行：标签挂哪根线、文字压图判法、有无斜段、交叉判据、改名失败模式、移动器件、重画后旧标签 id
- §5 补：`modify` 含斜线/零长静默失败、`addNetLabel`、重画流程、移动器件、改 alignMode 的接口路径
- 新增 §5.1 斜段两套真相、§5.2 标签朝向枚举、§5.3 重画重建标签、§5.4 像素压图判定（含配色表与三态判据）
- 头部注明 §5 之后的数据基线为 `after-blind-fix.json`（57/171/20/86，DRC 0）

---

## L-033 · 文档过时项核实并同步 + 未标准化元件选型流程入待办

**日期**：2026-12-15 02:52 ｜ **性质**：只改文档

### 过时项核实（用 git 历史 + 实测编号，不是凭当前记忆）

| 位置 | 原写法 | 核实 | 处置 |
|---|---|---|---|
| `execution-plan.md` §3.2 netLabel 行 | 「坐标落在导线上 + net 字段」「改坐标可能丢网络名（未实测）」 | **真过时**：14392a2（12-13）建表时的未验证假设，当时该行已标「本板未用，未实测」；7e8538a（12-15）P46 对真 netLabel 实测脱线移动 `netDiff=0`、`parent` 不变，机制被推翻 | 改为「归属靠 `parentPrimitiveId`；改坐标不影响连接」并加更正注 |
| `pending-flows.md` 顶部基线表 | 「当前两组：副本 460ca605… / UNO」 | **真过时**：df7cf36（12-14）写的「当前」；12-15 用户指定改原件，正式基线迁至 `c963cd81` + `after-blind-fix.json` | 改为三行（原件正式基线 / 旧副本归档 / UNO）并加更新注 |
| `pending-flows.md` A-3 | 「已处置 6/7（L-026）」、O-12 未闭合 | **真过时（阶段态）**：L-030 收口 7/7、L-031 闭合 O-12 | 改为 `7/7（L-026→L-030/L-031）` 并列 7 根去向 |
| `pending-flows.md` A-1 注 | 「挪到别的导线上就会改电气」 | 未实测推断；P46 机制相反 | 改为「机制上不改，待单测验证」 |
| `AGENTS.md` 工程表/基线引用 | 原件「未动过」、460ca605「用它做后续实验」、当前基线 `clean-baseline.json` | **真过时**：与 `after-blind-fix` 正式基线段自相矛盾 | 同步为原件正式基线、旧副本归档、`after-blind-fix.json` |

### 新增待办（用户要求）

`pending-flows.md` 新增 **E 节「未标准化元件的选型定型流程（待开展）→ 流程 E16」**：
盘点归类 → 明确电气/功能要求（缺信息问用户）→ 查数据手册并记录出处 → 立创候选比选（价/起订量/库存/交期/替代）→ 用户确认 → 写属性并统一命名 → `netMap`/DRC 回归 → 选型表入档；范围当前为 17 个缺 `Supplier Part` 料位 + `100nF/0.1uF` 命名不统一。`execution-plan.md` E16 行同步展开步骤。

---

## L-034 · 标签文字占位定性规律核实（2.032mm/2.9mm、竖线锚点）+ 直角判定口径

**日期**：2026-12-17 00:50 ｜ **性质**：只读核实 + 文档补充；工程未改

- 实测 USB2 引脚坐标：pin2 `(105,270)`、pin3 `(105,260)` → y 差 **10 单位 = 100 mil = 2.54mm**；全页有 x 重叠的水平导线最小间距亦为 10（无更密平行线）。
- 用户像素观测与换算一致：默认字号 2.032mm 墨迹高 `117/174 = 67%` 间距（≈6.7 单位 ≈1.71mm，约 0.84×名义字号）；字号 2.9mm 时 ≈174px 占满 10 单位间距。安全阈值：留 20% 净空字号 ≤2.4mm，留 10% ≤2.7mm。
- 竖向走线：9 个 `alignMode` 是锚点落在文字框的哪个点；`rotation=0` 的横排文字贴竖线避开 2/4/6/8（5 更不可），用四角 1/3/7/9 把文字框放入竖线一侧象限；`rotation=90` 需按旋转后的框另判。
- 直角判定：`line` 逐对拆段看 `(dx,dy)`；一为 0 为 ORTHO、均非 0 为 DIAGONAL、均 0 为 ZERO。现有脚本用严格 `!==0`，所以 `314.99999999999994` 这类伪斜线会判 DIAGONAL；若要区分需另用容差标 `NEAR_ORTHO`，不能直接忽略。
- 回写：`cli-playbook.md` P45 追加「定性规律」「竖向走线锚点」两段；`eda-cli-map.md` §5.1 追加「怎么判走了直角」。

---

## L-035 · E19 试验：U2 局部整体平移到图页框外（相对位置 0 偏差）

**日期**：2026-12-17 01:20 ｜ **工程**：原件 `c963cd81`（用户授权）｜ **脚本**：`scripts/fix/move-cluster.js`（新）

### 行前状态下场

- 备份：`design/backups/pre-u2-move/project.epro2`（562,976 B）；快照 `design/snapshots/pre-u2-move.json`
- **注意**：行前活动画布已偏离正式基线——59 导线 / 181 段、`$1N998` 替代 `XOUT`、DRC 1 warn（`ONENETNAME $1N1019`，XIN 双标签）。
  这与 U2 无关，先记录、不顺手改。

### 动作与回读

- 清单：组件 `e2654`(U2) + `e2719`(VCC+5V 符号) + `e2733`(+5V 符号)；导线 `e2730`(net VCC+5V) + `e2744`(net +5V)；隐藏 Name 标签 `e2732`/`e2746`
- 平移：`dx=+400, dy=0`
- 器件：`update` 后 `(820,635)/(920,635)/(865,635)` → `(1220,635)/(1320,635)/(1265,635)`，引脚同步
- 导线：`e2730 → 1bf57ac9264c30d7` `[1235,635,1220,635]`；`e2744 → bddae85178bcb843` `[1295,635,1320,635]`，net 不变
- 标签：`e2732 → 27c32994a230f991`、`e2746 → 19451f28da9b6862`，锚点→`(1220,635)/(1320,635)`、rot 90、align null 保持；
  **valueVisible 被 EDA 重建为 true（隐藏网名冒出来）→ 前端 `sch_PrimitiveAttribute.modify(id,{valueVisible:false})` 复原**
- 包围盒：820~920 → **1220~1320**（> A4 宽 1170，整组在右框外），`bboxShiftOk=true`
- 脚本内 `netDiff=[]`、net 20 / 连接 86；渲染：`design/shots/u2-cluster-before.png` / `u2-cluster-after.png`（位移后观感与原件一致）
- 附：`getFunctionGroups` 存在但分组为派生视图（U2 组只有 `["e2654"]`），无建组接口，不适配任意局部组 → 改走显式清单脚本

### 收尾复验与残留

- 保存 `design/snapshots/after-u2-move.json`、`design/u2-move-result.json`
- 写操作触发源数据同步后，行前的重复幽灵对象被收敛：导线 59→57、段 181→177、标签 79；**netMap 恰好与正式基线 `after-blind-fix` 完全一致**（XOUT 恢复）
- 现存 DRC 6 项：`ONENETNAME` 1 条（`e1019` net=XIN、两个同名 XIN 标签，行前已存在）+ `OBJECTOUTSIDESHEET` 5 条（U2/2 符号/2 导线，本次页外移动必然）
- 结论：整体平移方法成立；**U2 组当前停留在图页右框外**，如需复位可反向调用同脚本（新 id、dx=-400）

---

## L-036 · XIN 双标签清理 + LED_A 簇 ↔ U2 簇互换 + 零长导线限制与参考锚点

**日期**：2026-12-17 01:22 ｜ **工程**：原件 `c963cd81` ｜ **快照**：`pre-swap.json` / `after-swap.json`

### 1) XIN 双标签

- `e1019` 上两个 `Name=XIN`：`e1027` `(810,372.5)` `align=3`（旧残留）+ `5f815a5f4232f9eb` `(815,370)` `align=null`（成列那个）。
- `sch_SourcePrimitiveAttribute.removeNetLabel({projectId,schematicName,pageName,primitiveId:'e1027'})` → `ok:true`；回读仅剩 `5f81…`。
- DRC `ONENETNAME` 1 条消失（6→5 条，剩 5 条均为 U2 页外 `OBJECTOUTSIDESHEET`）。

### 2) LED_A 簇 ↔ U2 簇互换

- 基准 `pre-swap.json`：DRC 5 warn、57 导线 / 177 段 / 20 网 / 86 连接。
- U2 簇（`e2654` U2 + `e2719` VCC+5V + `e2733` +5V + 导线 `1bf57a…`/`bddae8…` + 2 隐藏标签）从 (1220~1320,635) → (825~925,585)，位移 `(-395,-50)`：
  `484fcc5d…`/`23dfb011…`，标签 `49b0d1…`/`309318…`（rot90、align null、vis false 保持）。该次调用脚本内 `netDiff` 报了 2 项（+5V/VCC+5V），系此前 LED 半移态（零长线缺失）所致，不是 U2 位移引起；最终修齐后 `after-swap` 对 `pre-swap` 逐键为 0。
- LED_A 簇（`e2758` R3 + `e2805` LED1 + `e2854` +5V + `e2879` GND + 导线 `e2828`/`e2865`/`e2890` + `LED_A` 标签）从 (825~930,585) → (1220~1325,635)，位移 `(+395,+50)`：
  器件 `R3 (1240,635)` / `LED1 (1305,635)` / 符号 `+5V (1220,635)`、`GND (1325,635)`；`e2828 → f1a487d126bddc83` `[[1285,635,1260,635]]`；标签 `c6f1e5b0eefda556` 修到 `(1260,635) rot=0 align=1 vis=true`。
- **踩坑**：先移 LED 簇时 `e2865`（零长线）`remove` 成功但 `add` 报 `WIRE_GEOMETRY_INVALID：导线长度为 0`，脚本半途退出 → 器件已移、`e2865` 被删、`LED_A` 标签停在自动重建位 `(1272.5,635)`；且 LED 先移入了 U2 还在的坐标造成短暂重叠 fatal。补救：
  - 零长线删除后两脚仅几何重合：网表不连通（R3.1 掉出 +5V、LED1.1 掉出 GND）+ DRC `OVERLAPPIN` fatal；
  - 用 5 单位 stub（`[[1220,635],[1220,640]]` `fa5d8e1f…`、`[[1325,635],[1325,640]]` `5dc9205e…`，net 空）替代 → 连接恢复 86、fatal 消失；0.1 单位也被判 0；
  - 前端 `modify` 改零长线坐标/把 5 单位收成 0/`create` 零长均不落库或失败；
  - 标签用 `updateNetLabel(1260,635,rot=0)` + 前端 `modify({alignMode:1})` 复原。
- **终验**：`after-swap.json` 与 `pre-swap.json`：`netMap` **逐键完全相同**（20 网 / 86 连接）；导线 57 / 段 177；DRC 7 条全为 `OBJECTOUTSIDESHEET`（LED 簇现处 U2 原位置，图页右框外，>1170）：R3/LED1/+5V/GND/LED_A/$1N2903/$1N2904；无 fatal/warn 其它类型。
- 渲染：`design/shots/swap-u2-at-led.png`、`design/shots/swap-led-at-u2.png`（可见两处 5 单位小 stub）；快照 `design/snapshots/pre-swap.json`、`after-swap.json`。

### 3) 工具与参考坐标

- `scripts/fix/move-cluster.js` 加：① preflight 检查零长导线 → `ZERO_LENGTH_WIRE` 直接返回、不做任何写；② 可选 `anchor` + `target`（`bbox-min`/`bbox-center`/组件 id/`{x,y}`）自动算 dx/dy，结果带 `anchorInfo`；dryRun 验证过 `bbox-min [825,585] → target [2200,100] = dx1375,dy-485`。
- 结论：原实现**不涉及参考坐标**（只吃 dx/dy 向量）；需要与否：纯平移不需要，但「落位/互换/复查/防出页防重叠」有必要——已加可选锚点，但仍不自动判目标重叠/出页。
- 回写：`cli-playbook.md` P51、`eda-cli-map.md` §5 零长行、`scripts/README.md`、`execution-plan.md` E19 进展。

---

## L-037 · 清理 LED_A 簇多余 stub + XIN 双标签复活 + 参考坐标正式化

**日期**：2026-12-17 01:55 ｜ **工程**：原件 `c963cd81` ｜ **快照**：`after-led-cleanup.json`

- 现象核实：LED 簇两处 5 单位空 net stub `fa5d8e1f…`（1220,635→640）、`5dc9205e…`（1325,635→640）自由端成悬空（灰点、DRC `$1N2903/2904`）；探针发现 `e1027` XIN 标签复活（与 `5f815a5f…` 重合，`ONENETNAME` 回来）。
- 修复：
  1. `removeNetLabel('e1027')` → 只剩 `5f815a5f…`；本次末尾 `sch_Document.save()` 后重读确认仍只有 1 个 XIN。
  2. 删除两根 stub；电源符号外移：`+5V e2854` (1220,635)→(1220,645)，`GND e2879` (1325,635)→(1325,625)；新增导线 `41e39b16…` `[[1220,645,1220,635]] net +5V`、`d6cd5993…` `[[1325,635,1325,625]] net GND`（两端分别落在符号脚与器件脚，无悬空端）。
  3. 新导线自动生成竖排可见 Name 标签 `4442245c…`/`fbdbeb80…` → 前端 `sch_PrimitiveAttribute.modify(..., {valueVisible:false})` 隐藏并 save。
- 验证：`after-led-cleanup.json` 对 `after-swap.json`：`netMap` 逐键相同（20 网 / 86 连接），导线 57 / 段 177，标签 78；DRC 7 条全为 `OBJECTOUTSIDESHEET`（R3/LED1/+5V/GND/LED_A/+5V 导线/GND 导线），无 `ONENETNAME`。
- 渲染：`led-before-cleanup.png` → `led-cluster-clean.png`（+5V/GND 各以 10 单位竖线接 R3.1/LED1.1，无灰点无竖排网名）；`xin-before-cleanup.png` → `xin-clean.png`。
- 工具：`move-cluster.js` 的 `anchor`/`target` 正式化（必须成对、支持数组/组件 id/bbox、返回 `anchorInfo.relative` 与 `anchorCheck`、收尾 `sch_Document.save()`）；dryRun 验证 `anchor:e2654 target:[2200,100] → dx=1330,dy=-485`；只给 anchor 报 `ANCHOR_TARGET_BOTH_REQUIRED`。
- 归因：`removeNetLabel` 后未 `save()` 是 XIN 标签复活的可能原因（后续源同步/reload 还原）；已把 `save()` 纳入清理收尾规范。

---

## L-038 · 新增 P53 布局规范（端子/标签不得坐标重合）+ UNO R3 解决 E14 + 发现并修复 UNO 导线未落盘丢失

**日期**：2026-12-17 02:30 ｜ **工程**：UNO R3 `50890104b60a4ad58b9ec7504028c606`（会话 `bd13dde8-…`）｜ **性质**：规范新增 + 只读核查（E14）+ 重建落盘（UNO 导线恢复）

### 0) 新增规范 P53（用户要求）

- 条文：任意两个**元件引脚端点**之间、任意两个**网络标签**之间，不得 `Δx=0 且 Δy=0`（坐标重合）；仅共行/共列（单轴为 0）允许。
- 依据：LED 簇两脚重合只能靠零长线（`WIRE_GEOMETRY_INVALID`，删后 `OVERLAPPIN` fatal，只能 P52 符号外移补救）；XIN `e1027` 双标签同点叠字且删后复活（L-036/L-037）。
- 落点：`docs/cli-playbook.md` **P53**；`AGENTS.md` 硬约束第 11 条；新增只读检查脚本 `scripts/audit/check-coincide.js`（引脚两两 + 网络标签两两，`|dx|<=0.01 && |dy|<=0.01` 判违规，输出 `pinCoincidences` / `labelCoincidences` 与允许的共轴统计）。
- 标签口径修正：器件自身也有 `key=Name` 属性（`={Value}`/器件名、parent=器件、x/y=0 占位），网络标签只取 `key==='Global Net Name'` 或 `key==='Name' 且 parent ∈ 导线 id`；否则会把 3 个器件属性误报为重合标签。

### 1) UNO R3：E14 核查（结果全部通过）

执行脚本（会话 `bd13dde8-…`，工程 `50890104…`；先 `openDocument('1ea7c759aced6d86')` 激活 P1）：
- `scripts/audit/e14-report.js` → `design/uno-e14-data.json`：30 器件（+1 图框=31 对象、0 电源符号）/ 137 导线 / 137 网络标签 / 9 文本 / 38 网络 / 137 连接 / DRC 0；`checkComponentOverlaps()`：`checkedCount=30, overlaps=[], uncheckedComponents=[]`。
- `scripts/audit/wire-audit.js` → `design/uno-wire-audit.json`：`overlap same/diff=0/0, tJunction=0, endpoint=0, pins.midCross=0, diffPairShort=0, labels dangling=0, labelDiffNetHit=0`。
- `scripts/audit/check-coincide.js` → `design/uno-coincide.json`：`pinCoincidences=[]、labelCoincidences=[]`；允许的共轴：pinSameXOnly=552、pinSameYOnly=60。
- `scripts/audit/e14_summarize.py` → `design/uno-e14-report.json` / `.md`：位置核查表（30 行，参考锚点 = U1 中心 (760,470)，列 x/y/相对 U1 的 dx,dy/引脚数/引脚包围盒）+ 去耦归属表 + 判据全部 `true`。

**分侧（E14 ①）**：SCH 侧图纸单位（10 mil/单位）共 30 器件；工程树里存在 `PCB1`（uuid `fe8c60b4ce2be218`）但 `pcb_PrimitiveComponent.getAll()` = **0 个器件**（未同步/空板），无 mm 坐标可混比 → 本报告只列 SCH 侧，PCB 侧为 N/A。

**去耦归属表（E14 ③，netMap 两端判据）**：

| 位号 | Pin1 网络 | Pin2 网络 | 分类 | 目标轨 | 结论 |
|---|---|---|---|---|---|
| C1 | CH_V3 | GND | 去耦/旁路 | CH_V3 | PASS |
| C2 | AREF | GND | 非去耦功能电容（AREF 滤波） | - | PASS |
| C3 | XTAL1 | GND | 非去耦功能电容（晶振负载） | - | PASS |
| C4 | XTAL2 | GND | 非去耦功能电容（晶振负载） | - | PASS |
| C5 | DTR | RESET | 复位耦合电容 | - | PASS |
| C6 | +5V | GND | 去耦/旁路 | +5V | PASS |
| C7 | +3V3 | GND | 去耦/旁路 | +3V3 | PASS |
| C8 | +5V | GND | 去耦/旁路 | +5V | PASS |
| C9 | +5V | GND | 去耦/旁路 | +5V | PASS |

- 验收判据（E14）：无器件 AABB 重叠 ✓；每个去耦电容两端分属「电源轨 + GND」、无悬空/同网 ✓；无器件-导线（`midCross`）/导线-导线/标签问题 ✓；DRC 0 ✓。
- 此轮**未移动任何 UNO 器件**，所以未触发 `move-cluster.js`；参考坐标沿用其 `anchor` 语义（锚点 U1 中心，相对坐标 = 对象坐标 − 锚点）。整页像素 `analyze-overlap` 汇总 `OVERLAP`（text 与 wire 整图混算无法归属，按 P45 不用于通过/失败判据；留 E20 文本↔图形口径）。

### 2) 意外发现：UNO 磁盘持久化版本无导线（137 根丢失）→ 已重建并落盘

- 首次读 UNO 数据：`sch_PrimitiveWire.getAll()` = **0**、网表所有 pin `net=""`、DRC 5 条 `CHECKFLOATPIN`；`getDocumentSource('eb8c348139fa9967')`（322330 字符）只有 `ATTR 918 / COMPONENT 31 / TEXT 9`，无 WIRE；现场快照 `design/snapshots/uno-broken-nowires.json`（0 导线 / 0 网络 / 0 连接 / 5 warn）。
- 根因：`scripts/build/uno-r3-build-b.js` 与 `uno-r3-build-c.js` 用 Source 接口写入后**从未调用 `sch_Document.save()`**，且当时只验了内存；重载后导线丢失（器件/文本仍在磁盘）。已记 **P54**。
- 恢复（复用原构建脚本，重建后保存并验磁盘）：
  1. `scripts/build/uno-r3-build-b.js` → `ok:137, fail:[], wireCount:137`；
  2. `scripts/fix/save-doc.js` → `saveRet:true, wireCount:137`（新脚本）；
  3. `scripts/build/uno-r3-build-c.js` → `ncDone:13, ncFail:[], netCount:38, expectNetCount:38, diffs:[], drc:{n:0}, wireCount:137`；
  4. 再 `save-doc.js` → `saveRet:true`；
  5. 磁盘回执 `getDocumentSource('eb8c348139fa9967')` → `len 414408, types: {DOCHEAD:1, CANVAS:1, ATTR:1055, COMPONENT:31, TEXT:9, WIRE:137, LINE:137}`；
  6. 与 `design/uno-verify2.json` 比 `netMap`：38 键逐键 diff=0；快照 `design/snapshots/uno-after-e14.json`：137 导线 / 137 段 / 38 网络 / 137 连接 / DRC 0（`labelCount 164` 含 27 个器件 Name 属性，网络标签实为 137）。
- 结论：UNO 已恢复到构建时状态并可持久化；E14 全部通过。新增脚本 `scripts/audit/check-coincide.js`、`scripts/audit/e14-report.js`、`scripts/audit/e14_summarize.py`、`scripts/fix/save-doc.js`。

---

## L-039 · CLI 多任务/并发能力核实：同会话 `invoke` 真并行、不排队、无锁 → 新增 P55

**日期**：2026-12-17 02:32 ｜ **工程**：只读（会话 `bd13dde8-…` 用户 UNO 窗口，未改任何工程数据）｜ **性质**：CLI 能力实测 + 文档沉淀

### 0) CLI 命令/能力面核实（`--help` 原文）

- `session list|close|abort`：每个编辑器窗口一个 session；`close --destroy` 用于不保留窗口的批处理（help 明确警告否则每次泄漏一个窗口+渲染器），`abort` 是唯一硬杀（丢未保存）。
- `invoke --timeout`：到期返回 `REQUEST_TIMEOUT`，**代码不中断、晚到结果丢弃**（`executionState`）；参数无 concurrency/queue 类选项，`--search parallel|concurrency|queue|lock` 无并发命令。
- `--mcp http`：stateless HTTP 多客户端。
- `doctor`：`connected:true, bridgeVersion 4.1.128`。
- `session list`：当前 2 个 `alive` 均为 `origin:user` —— `bd13dde8-…`（UNO R3 原理图）、`7a6e0608-…`（USB 拓展坞）。

### 1) 同会话并发实测（只读）

同一会话 `bd13dde8-…` 同时发两条 `invoke`，各 `await setTimeout(3000)`：

| 调用 | t0 | t1 | durationMs |
|---|---|---|---|
| A | 1797445891047 | 1797445894813 | 3771 |
| B | 1797445891641 | 1797445894814 | 3177 |

t0 差 0.59s（CLI 进程启动开销）、t1 差 1ms → **真并行**（串行应有 ~3s 起始差）；`__CLI__.args` 不串（A 得 A / B 得 B）。

### 2) 结论与硬约束（写入 P55）

- 可并行：多会话（已验证并行分工）、同会话并发 invoke（本实测）、单 invoke 内 `Promise.all`。
- 不可：同工程双窗口（P2）、一会话跨文档（P1）。
- 并发同会话**无锁无队列** → 并发只读安全，并发写可能交错，需调用方自串行（**推断，未实测**）；`--timeout` ≠ 取消；客户端重启 headless 会话失效需重连（P3）；批量 `open` 必须 `session close --destroy`。
- 并发上限未压测（未验证）；无内置并发参数。
- 落点：`docs/cli-playbook.md` **P55**。

---

## L-040 · 同工程多子代理分簇并行写可行性结论 → 新增 P56

**日期**：2026-12-17 02:37 ｜ **性质**：机制分析（只读，无工程改动）

- 结论：**同工程多子代理并行写不同元件簇不可行**（P2 同工程不能双会话 → 无法一簇一会话；P55 同会话并发无锁无队列 → 写交错；`netMap`/DRC/`save`/回滚全工程共享 → 验收与回滚无法按簇隔离；P48 重画换 id、跨簇大网整键）。
- 簇划分条件：器件 + 独占导线 + 独占标签 id 清单，图元级互不重叠；跨簇只共享网络名（与 `move-cluster.js` 显式清单一致）。
- 可行：A 单写者串行分簇（推荐）、B 并行只读 + 离线快照、C 副本分支改完按显式清单重放合入（id 稳定性未验证）；真并行只能跨工程。
- 落点：`docs/cli-playbook.md` **P56**。

---

## L-041 · 云端工程持久化机制定位（P57）+ USB 两簇复位/两处引脚重合修复 + UNO E14 验收与 137 导线前端重建

**日期**：2026-12-17 ~ 12-18 ｜ **工程**：USB 拓展坞原件 `c963cd81…`（ONLINE）、UNO R3 `50890104…`（用户窗口 + 独立 headless 复核）

### 1) 根因：ONLINE 工程 Source 写不持久（→ P57）

- 四轮复测：同一 headless 会话里 `sch_SourcePrimitiveWire.add/remove`、`sch_SourcePrimitiveAttribute.removeNetLabel` 即时生效、`sch_Document.save()` 返回 true、`getPersistState` 无 pending，但 `session close --destroy` 后新开会话（新进程）或用户窗口重开标签页，改动**全部还原**（旧 id `e2865`/`e2890`/`fa5d8e1e`/`5dc9205e` 复活）；`setDocumentSource` 回写无效；`waitForPersistReady()` 返回 `{notApplicable:true}`。
- 可用通道：前端 `sch_PrimitiveWire.create/delete`、`sch_PrimitiveAttribute.modify(id,{valueVisible:false})`、`sch_SourcePrimitiveComponent.update`（器件 x/y）→ 新会话/重开标签页后仍在。
- 副作用：`create` 合并进同 net 导线组可能留下重复 Name 标签 → DRC `ONENETNAME`；用 `removeNetLabel` + save 清掉。
- 落点：`docs/cli-playbook.md` **P57**；P54 加「云端工程例外」注。

### 2) USB 拓展坞：两簇复位 + 两处 P53 重合修复（→ `design/restore-result.json`）

- U2 簇回 `(825~925,585)`、LED_A 簇回页外原位；子代理（general-purpose-1）用旧 Source 接口做的 `after-restore` 验收正确但未持久，本轮改用前端接口重做。
- 删 4 根零长/空网线 → 前端建 `+5V` `[825,595,825,585]`、`GND` `[930,585,930,575]`。
- `check-coincide` 报两处引脚重合（P53）：GND 符号 `e1574.1` 压 `C3.1 (400,590)`、`e1645.1` 压 `C5.1 (850,250)` → 符号 x 各移 -10（`{400,590}`→`{390,590}`、`{850,250}`→`{840,250}`），前端补 `GND` 导线 `[390,590,400,590]`（并入 e1542）与 `9e070cd12ddf9bf3 [850,250,840,250]`；新标签 `e1585`/`2adb64f8c41a6986` 隐藏；重复标签 `3133e78c963b7751` 删除。
- 终态 `design/snapshots/after-p53-fix.json`：**57 导线 / 179 段 / 52 器件 / 78 标签 / 20 网络 / 86 连接 / DRC 0**；`netMap` 对 `after-blind-fix`、`after-restore`、`after-fe-fix` 逐键 **0 diff**；`check-coincide` ok=true（132 引脚 / 82 标签 / 0 重合 / 共轴 117+187）；`wire-audit` overlap/tJunction/endpoint/diffPairShort/labels dangling 全 0，pins.midCross 88、suspectMerge 13、crossing 8（与历史基线同型，未新增）；新会话复核仍在。

### 3) UNO R3 E14 验收 + 137 导线重建

- `design/uno-e14-report.md/.json`：位置核查表（锚点 U1 中心 `(760,470)`，SCH 图纸单位 30 器件）、去耦归属表 C1(CH_V3/GND)/C6(+5V/GND)/C7(+3V3/GND)/C8(+5V/GND)/C9(+5V/GND) PASS；C2(AREF/GND)、C3/C4(XTAL1/2+GND)、C5(DTR/RESET) 非去耦功能电容，无悬空/同网；判据全 true。`checkComponentOverlaps` checked=30 / overlaps=[] / unchecked=[]；PCB1 `pcb_PrimitiveComponent.getAll()`=0（空板未同步，mm 侧 N/A）。
- 用户窗口发现 UNO 导线=0（此前 Source 写丢失）→ 由 `design/uno-plan.json` 生成 `scripts/build/uno-r3-fe-rebuild.js`（137 条，`sch_PrimitiveWire.create([[x1,y1,x2,y2]], net)`）在用户会话重建：137 导线 / 38 网 / 137 连接 / DRC 0；`netMap` 对 `design/uno-verify2.json` 38 键逐键 0 diff；`check-coincide` 150 引脚 / 137 标签 / 0 重合；`wire-audit` 各项 0。
- 持久化复核：用户窗口 `closeDocument + openDocument` 重开仍 137 导线；独立新 headless 会话 `92d7a8d0…` 跑 `scripts/audit/verify-uno-fresh.js` → `{open:true, comps:31, wires:137, nets:38, conns:137, drcN:0}`。
- 脚本归档：`scripts/build/gen-uno-fe.py`、`scripts/build/uno-r3-fe-rebuild.js`、`scripts/audit/verify-uno-fresh.js`；删除 `design/_*` 临时文件。

---

## L-042 · E22：UNO R3 按功能元件簇重排 + 8 框 + 8 标题（已验收，第一版）

**日期**：2026-12-18 ｜ **工程**：UNO R3 `50890104…`（ONLINE，用户窗口会话 `6898b6d4…`）｜ **性质**：写操作（重排 + 新建框/标题）

### 1) 簇定义（核心 + 周边，30/30 器件全覆盖）

| # | 簇（核心） | 周边元件 | 成员 |
|---|---|---|---:|
| 1 | USB-C 输入（J1） | R1/R2 22Ω 串阻、R3/R4 5.1k CC 下拉 | 5 |
| 2 | CH340C USB-UART（U2） | C1 CH_V3 去耦、C6 +5V 去耦 | 3 |
| 3 | 5V / 3.3V 电源（U3） | D1 VIN 二极管、C7 +3V3 滤波 | 3 |
| 4 | 复位电路（SW1） | R5 RESET 上拉、C5 DTR→RESET 耦合 | 3 |
| 5 | 状态指示（LED1/LED2） | R6/R7 限流 | 4 |
| 6 | 16MHz 晶振（Y1） | C3/C4 匹配电容 | 3 |
| 7 | ATmega328P-AU 主控（U1） | C2 AREF 去耦、C8/C9 +5V 去耦（原「MCU 去耦」并入） | 4 |
| 8 | UNO R3 排针（J2–J6） | —（接口连接器组） | 5 |

原「复位 / 16MHz 晶振」拆成 2 簇（各一核心）；编号按阅读顺序（上排 1→5、下排 6→8）。

### 2) 布局与框

- 画布 1170×825；两排：上排 5 框（y 496~756），下排 3 框（y 133~416）；框 `[minX,minY,maxX,maxY]` 见 `design/uno-cluster-plan.json`。
- 框：`sch_PrimitiveRectangle.create(box.minX, box.maxY, w, h, 6, 0, '#FFA500', 'none', 2, null, null)` ×8；DRC 0、netMap 不变（纯图形）。
- 标题：`sch_PrimitiveText.modify` 改原 8 条（字号 14 / 橙色 / 加粗 / 左下对齐），贴框上边 `x=boxLeft+8, y≈boxTop+4`。
- 器件中心全部吸附 10 栅格；离线校验 issues=0（体/文字带/桩线/框/标题/P53 全通过）。

### 3) 执行（前端接口，P57/P58）

- A：`sch_PrimitiveWire.delete` 删旧线（首轮 136 根一次删 true，标签随线自动清）+ `sch_PrimitiveComponent.modify` 移 30 器件（moved 30 / 0 错）；因首轮中心含 .5 出 48 条 `NETOBJECTONGRID`，吸附 10 栅格后重跑 A（moved 30，DRC 仅余无线的 5 条 CHECKFLOATPIN）。
- B：`sch_PrimitiveWire.create` ×137（created 137 / wireAfter 137 / DRC 0 / save true，耗时 234s）。首跑 137 次 `create failed!` 系生成脚本把 STUBS 数组当对象读 `s.x1`（undefined），修正解构即成功。
- C：`sch_PrimitiveText.modify` 8 条 + `sch_PrimitiveRectangle.create` 8 个 → rectCount 8 / DRC 0 / save true。

### 4) 验收（执行 → 审查）

| 项 | 结果 | 证据 |
|---|---|---|
| netMap vs 整理前 | 38 键 / 137 连接逐键 **0 diff** | `design/snapshots/pre-boxes.json` → `uno-after-cluster-boxes.json` |
| 计数 | 137 导线 / 31 comp / 164 attr / 38 网络 / 137 连接 / DRC 0 | 同上 |
| P53 重合 | 0（150 引脚 / 137 标签；共轴 552+60） | `design/uno-after-cluster-coincide.json` |
| wire-audit | 全 0（overlap/tJ/pre/midCross/suspectMerge/crossing/dangling/diffNetRectHit） | `design/uno-after-cluster-wire-audit.json` |
| 几何归属 | min stub 边距=14；137 标签锚点全在框内；无外来器件 | 布局校验 / `design/uno-cluster-report.md` |
| 重开标签页持久化 | comps 31 / wires 137 / rects 8 / texts 9 / nets 38 / conns 137 / DRC 0 | `design/uno-cluster-reopen-verify.json` |
| 视觉 | 8 框 + 标题 + 成员均在框内 | `design/shots/uno-cluster-boxes.png` |

注意：新开 headless 会话打开同工程复现 P2（openProject true / ready true 但 openDocument ready false、getAll 0、netlist 空串），持久化验收改用用户窗口 `closeDocument + openDocument` 重开标签页完成。

### 5) 产物与遗留

- 新增：`scripts/build/uno_cluster_layout.py`、`scripts/build/uno-cluster-apply-{a,b,c}.js`、`scripts/audit/verify-uno-cluster.js`、`design/uno-cluster-plan.json`、`design/uno-cluster-report.md`、`design/shots/uno-cluster-boxes.png`。
- 落点：`docs/cli-playbook.md` **P58**；`docs/execution-plan.md` E22；`docs/pending-flows.md` B-3。
- 遗留：框/标题导出 PDF 是否保留（E11 一并验）；E22 后续若增删器件需同步跑布局生成器并重排。


---

## L-043 · E22 第二版：UNO R3 多图页功能分区（框是分区边界）+ 长桩线 + 标签位置复核

**日期**：2026-12-18 ｜ **工程**：UNO R3 `50890104…`（ONLINE，用户窗口会话 `6898b6d4…`）｜ **触发**：用户反馈「框是用来区分簇的，不是把簇围起来；单页 8 框必然占满图页；把部分簇放到新图页，每页负责一部分功能；框要扩大、走线适当变长、注意标签位置」

### 1) 设计认知修正

- 框 = **区域边界/分区标记**：应留出足够的簇内边距与簇间留白，而不是紧贴内容；单页塞 8 个簇必然填满图页、框间只剩缝隙 → 改为多图页。
- 拆为 **3 页 / 8 簇 / 30 器件**（每页 2~3 簇、专门负责一部分功能），每簇空间更大、器件更分散、桩线更长。
- 具体参数：桩线 40→**60**；框内边距 14/18→**34**；簇内间距 12/14→22~42；簇 5 状态指示改「LED1-R6 / LED2-R7」两列；每页 1 个 A4 图框 + 1 个页标题 + 簇标题。

| 页 | 图页 UUID（树中名） | 页顶标题 | 簇 | 器件 | 导线 | 框 | 文本 |
|---|---|---|---|---|---:|---:|---:|---:|
| P1 | `1ea7c759aced6d86`（USB与串口） | `UNO R3 最小系统板 · P1 USB 输入与 CH340C 串口` | 1(J1,R1-R4)、2(U2,C1,C6) | 8 | 34 | 2 | 3 |
| P2 | `0603b73e03590200`（USB与串口_2） | `… P2 电源 / 复位 / 状态指示` | 3(U3,D1,C7)、4(SW1,R5,C5)、5(LED1/R6,LED2/R7) | 10 | 24 | 3 | 4 |
| P3 | `602cb164be67eaef`（USB与串口_1） | `… P3 ATmega328P 主控 / 晶振 / 排针` | 6(C3,Y1,C4)、7(U1,C2,C8,C9)、8(J2-J6) | 12 | 79 | 3 | 4 |

- 页面树名限制：`dmt_Schematic.modifySchematicPageName` 仅对首图页生效；对 `createSchematicPage` 新建页、`copySchematicPage` 复制页均反复返回 false；`dmt_SourceSchematic.updatePage/addPage` 抛「尚未实现」。做法：复制前把 P1 临时改名为目标功能名（副本自动带 `_N`），最后把 P1 改回 `USB与串口`；再用 `reorderSchematicPages` 把页序排为 P1→P2(电源)→P3(主控)。页内页顶标题写明 P1/P2/P3 功能兜底。
- 拆页机制（全部前端接口，ONLINE 持久，P57）：先 `snapshot`；`createSchematicPage` 试建后删；`copySchematicPage(P1, SCH)` 两次得到完整副本（各含 30 器件/137 导线/8 框/9 文本）→ 每页 `sch_PrimitiveWire.delete(all)`、`Rectangle.delete(all)`、`Text.delete(unneeded)`、`Component.delete(unneeded)` → `Component.modify({x,y,designator})` 移保留件并改回原位号 → `Text.modify` 改页标题/簇标题 → `Rectangle.create` 建框 → `Wire.create` 重建桩线 → `save()`。
- **副本位号自动全局重排**（`copySchematicPage` 行为）：P2 副本位号变成 C10…/U4…，P3 变成 C28…/U10…；用初始 `(x,y)` 与 P1 位号表反查，在 `modify` 时一并改回原设计号。最终 30 位号全局唯一（8+10+12），`getState_Name` 值全部与改造前一致。
- **跨页网络**：网络标签按名称全局连接（官方文档 + 实测）：拆页后项目网表 netMap 对 `pre-multipage` 38 键/137 连接逐键 **0 diff**。
- 生成器踩坑：删除列表最初按「副本临时位号」比对保留集 → P2 误删全部 30 器件（保留 10 件也删了，moves 10 全报 `getState_ComponentType` undefined）。恢复：删掉坏 P2，从仍完整的 P3 再 `copySchematicPage` 一份 → probe 更新 `design/uno-mp-state.json` 的 P2 项 → 生成器改为按 `orig_des` 判定删除/保留 → 重跑 P2 成功（compsAfterDel 11、moved 10、wire 24、DRC 0）。
- 异步回读假象：P3 apply 脚本结束瞬间读 `wiresAfter=0`、DRC 7 条（SHOWDANDLING / CHECKFLOATPIN）；马上再读即 79 导线 / DRC 0（前端 create 后 getAll 刷新延迟），最终以重新打开/等待后的读数为准。

### 2) 布局（桩线 60 / 框内边距 34）

- 簇框：P1 `[176,236,574,574]`(398×338)、`[721,233.5,999,573]`(278×339.5)；P2 `[26,263.5,324,548]`(298×284.5)、`[406,273.5,634,538.5]`(228×265)、`[716,308,1144,501.5]`(428×193.5)；P3 `[116,453.5,344,706.5]`(228×253)、`[446,413.5,1054,743]`(608×329.5)、`[336,62,834,363]`(498×301)。
- 框间距：P1 147；P2 82/82；P3 顶部 6↔7 为 102，上排↔下排 50.5。
- 器件中心全部落 10 栅格；离线校验（本体/FP/文字带/桩线交叉共线端点/P53/框包含/标题/页边界）issues **0**。

### 3) 验收（证据）

- 每页：comps 9/11/13（含每页 1 图框）、wires 34/24/79（合计 137）、rects 2/3/3（合计 8）、texts 3/4/4（合计 11）、DRC 0/0/0 — `design/uno-multipage-verify.json`。
- 项目 `netMap`：38 网 / 137 连接，`pre-multipage` vs `uno-multipage`（及重开 `uno-multipage-reopen`）逐键 **0 diff**；DRC 0。
- 每页 `check-coincide`：ok=true，P1 44 引脚/34 标签、P2 24/24、P3 82/79，重合 **0** — `design/uno-mp-p{1,2,3}-coincide.json`。
- 每页 `wire-audit`：overlap/tJunction/endpoint/midCross/suspectMerge/dangling/diffNetRectHit/crossing **全 0** — `design/uno-mp-p{1,2,3}-wire-audit.json`。
- 网络标签：137 个标签锚点=导线中点（≤1.5 误差）；全部在所属框内（距框边最小 **52**；各簇最小 64/56.5/56.5/56.5/52/56.5/56.5/58）；0 个标签压器件本体；rot 90 仅 J1 V+/V- 4 个；其余 133 个 rot 0。
- 持久化：关闭三页标签 → 逐页重开：计数/DRC/网表保持；`reorderSchematicPages` 页序 P1→P2→P3；30 位号唯一、值一致 — `design/uno-multipage-reopen.json`。
- 视觉：`design/shots/uno-mp-p1.png`、`-p2.png`、`-p3.png`（`sch_Document.renderRegion` 源数据渲染）+ P1 J1 / P3 U1 局部放大目视通过。

### 4) 产物

- 报告 `design/uno-multipage-report.md`、布局 `design/uno-multipage-plan.json`、验证 `design/uno-multipage-verify.json` / `design/uno-multipage-reopen.json`、快照 `design/snapshots/{pre-multipage,uno-multipage,uno-multipage-reopen}.json`。
- 脚本 `scripts/build/uno_multipage_layout.py`、`scripts/build/uno-mp-apply-p{1,2,3}.js`、`scripts/audit/mp-verify.js`、`scripts/audit/mp-reopen-verify.js`。
- 落点：playbook **P59**；`docs/execution-plan.md` E22；`docs/pending-flows.md` B-3；`AGENTS.md` 硬约束第 12 条。

---

## L-044 · E22 第三版：UNO R3 簇位置优化 / 框铺满页区 / 三页图页改名（2026-12-18）

**用户指令**：优化元件簇位置 → 扩大簇框尽量占满图页 → 修改图页名字（在 v2 多图页基础上）。

### 1) 改动

- 改动前快照：`design/snapshots/pre-layout3.json`（`snapshot.js`，当时读到 P1：wireCount 34 / comp 9 / netMap 38 网 / conn 137）。
- 布局 v3 参数：框外沿可用区 `[20,20,1150,760]`、簇间距统一 30、`min_clearance` 24、桩线 60、标题栏保留区 `[880,20,1150,180]`。
- 新生成器 `scripts/build/uno_mp_layout_v3.py` → `design/uno-multipage-plan-v3.json`（离线校验 issues 0）→ `scripts/build/uno-mv3-apply-p{1,2,3}.js` 逐页应用（前端 delete 旧线/框 → Component.modify 移件+改位号 → Text.modify → Rectangle.create → Wire.create → save）。
- 图页改名：`dmt_Schematic.modifySchematicPageName(uuid, name)` 三页分别调用，`waitForReady` + 等待约 1.2~1.5s 后回读；目标名 P1 `USB输入与串口`、P2 `电源与复位指示`、P3 `主控晶振排针`。

### 2) 应用结果（`design/uno-mv3-apply-p{1,2,3}-result.json`）

| 页 | moved | created | rectsAfter | textsAfter | compsAfter | drcN(当次) | save |
|---|---:|---:|---:|---:|---:|---:|---|
| P1 | 8 | 34 | 2 | 3 | 9 | 0 | true |
| P2 | 10 | 24 | 3 | 4 | 11 | 0 | true |
| P3 | 12 | 79 | 3 | 4 | 13 | 7（`SHOWDANDLING`×4 + `CHECKFLOATPIN`×3，wiresAfter 0） | true |

> P3 当次读到的 `wiresAfter=0 / drc 7` 是前端 create 后 getAll 刷新延迟（已知现象）；以重开后的读数为准（见下）。

### 3) 验收（重开 + 审计）

- 关标签重开（`mp-reopen-verify.js` → `design/uno-multipage-v3-reopen.json`）：P1 9/34/2/3/DRC0；P2 11/24/3/4/DRC0；P3 13/79/3/4/DRC0；`pageList` 三页名 = `USB输入与串口` / `电源与复位指示` / `主控晶振排针`。
- `netMap`：`pre-layout3` 与 `after-layout3`（`snapshot.js`）= 38 网 / 137 连接，逐键 0 diff；对 v2 `uno-multipage.json` 亦 0 diff。
- `check-coincide`：P1 44 引脚/34 标签/0 重合；P2 24/24/0；P3 82/79/0。
- `wire-audit`：三页 overlap/tJunction/endpoint/crossing/midCross/suspectMerge、labels.dangling/diffNetRectHit、diffPairShort、wireNetVsNetlist 全 0。
- 渲染（`sch_Document.renderRegion`）：`design/shots/uno-mp-v3-p{1,2,3}.png` 目视通过。
- 记录更正：v2「modifySchematicPageName 只对首图页生效、新建/复制页恒 false」结论作废（见 playbook P59 更正）；本轮三页改名经重开验证生效。

### 4) 产物

- `design/uno-multipage-report-v3.md`、`design/uno-multipage-plan-v3.json`、`design/uno-multipage-v3-verify.json`、`design/uno-multipage-v3-reopen.json`、`design/snapshots/{pre-layout3,after-layout3}.json`、`design/shots/uno-mp-v3-p{1,2,3}.png`。
- 脚本 `scripts/build/uno_mp_layout_v3.py`、`scripts/build/uno-mv3-apply-p{1,2,3}.js`（已登记 `scripts/README.md`）。
- 落点：`docs/execution-plan.md` E22 第三版；`docs/pending-flows.md` B-3 补记；`docs/cli-playbook.md` P59 更正 + 第三版证据；`docs/build-journal-uno-r3.md` §18。

### 2026-12-18 L-045 真实客户端桌面截图；发现 P3 压标题栏（更正 v3 避让区方位）

- 触发：用户问「你截不了这种图吗」并贴出客户端真实画面（可见红图框、右下标题栏、三个页签）。
- 方法：Python Pillow `ImageGrab.grab(all_screens=True)`（物理 1920×1200，逻辑 1280×800，150% 缩放）；EDA 主窗口当时为最小化（`IsIconic=1`、rect 在 -21333），先 `ShowWindow(SW_MAXIMIZE)` + `SetForegroundWindow`；三个页签用 `eda.dmt_EditorControl.openDocument(uuid)` + `waitForDocumentReady` 重开后出现在标签栏（P1/P2/P3）。
- 读出：页面坐标 y 向上（截图上方 = 大 y）。P3 计划 c8=`[20,20,870,350]`、J6=(440,100) 落在右下标题栏占位区（目测约 `x 480..1170 / y 0..200`）；真实画面里排针 J2–J6 与标题栏（含「Schematic1/图页/页 3 共 3」等）互相覆盖。v3 里预留的「右上角 `[880,20,1150,180]`」为错误方位，`renderRegion` 产物不画图框/标题栏，故前三页审计全 0 也未暴露。
- 产物：`design/shots/uno-mp-v3-p3-gui.png`；临时探针 `_open-docs.js` 与中间桌面图已清理。

### 2026-12-18 L-046 布局 v4：按真实右下标题栏重排三页（修复压线）

- 量测（更正 L-045 目测）：按真实 GUI 截图像素换算，A4 标题栏外框 = 页坐标 `x 561..1170 / y 0..190`（y 向上）；v4 硬避让区 `KEEP=[550,0,1170,200]`。
- 离线：`scripts/build/uno_mp_layout_v4.py`（显式 8 框；x1≤550 可落底边、x>550 的框 y0≥200；min_clearance 20）0 issues；覆盖率 P1 85.1% / P2 82.4% / P3 70.9%；生成 `uno-mv4-apply-p{1,2,3}.js`。
- 新框：P1 c1=[20,20,550,760]、c2=[580,200,1150,760]；P2 c3=[20,20,300,760]、c4=[330,20,550,760]、c5=[580,200,1150,760]；P3 c6=[20,380,270,760]、c7=[300,380,1150,760]、c8=[20,20,550,350]。
- 落盘：三页 apply 无报错（moves 8/10/12、stubs 34/24/79、rects 2/3/3、texts 2/3/3、drcN 0/0/0；moveErr/stubErr/rectErr/textErr 全空）。
- 验收：`mp-reopen-verify` 重开 9/34/2/3、11/24/3/4、13/79/3/4 全 DRC 0、页名保持；`pre-layout4`→`after-layout4` netMap 38 网/137 连接逐键 0 diff；逐页 check-coincide（44/34、24/24、82/79）全 0、wire-audit 全 0；verify 实际对象 vs 真标题栏 `[561,0,1170,190]`：labels minDist 172.9/139.4/121.0，wires/comps/texts inTB 全 0。
- 真实 GUI 截图：`uno-mp-v4-p{1,2,3}-gui.png` 三张；按每张图重新定位标题栏做像素核对：`orange_in_TB=0` `green_in_TB=0`，框线距 TB 12/12/14 px、导线距 TB ≥111.8 px。切页须 `eda.dmt_EditorControl.activateDocument(tabId)`（只 `openDocument` 画面不切）；各标签页画布平移不同，像素坐标不可跨图复用（P1/P2 TB 933..1610×842..1054，P3 966..1643×883..1050）。
- 产物：`design/uno-multipage-report-v4.md`、`uno-multipage-plan-v4.json`、`uno-multipage-v4-{verify,reopen}.json`、`snapshots/{pre-layout4,after-layout4}.json`、`uno-mvp4-p{1,2,3}-{coincide,wire-audit}.json`、`shots/uno-mp-v4-p{1,2,3}.png`、`shots/uno-mp-v4-p{1,2,3}-gui.png`、`uno-mv4-apply-p{1,2,3}-result.json`；落点：E22 第四版 / B-3 / playbook P60 / journal §19。

### 2026-12-18 L-047 新增规范：图纸隐藏明细表，集中到专用图页 P4「项目明细表」

- 触发：用户要求「加个规范，每个图纸的明细表都隐藏掉，然后单独给明细表分配一个图页」。
- 基线：`snapshot.js --args '{"tag":"pre-tbsplit"}'` → `netMap` 38 网、DRC 0。
- 回读（`getSchematicPageInfo`）：P1/P2 `showTitleBlock=true`（`Drawing-Symbol_A4`），P3 `showTitleBlock=false` 但图框为 `Sheet-Symbol_A4` 且画面仍画明细表（历史状态不一致）。
- 隐藏：逐页 `activateDocument(pageUuid+'@PID')` → `waitForDocumentReady` → `modifySchematicPageTitleBlock(false)` → `save()`。P1：true→modify=true→after=false；P2：同；P3：false→modify=true→post=false（再调一次并保存后画面表格消失）。回读三页 `showTitleBlock=false / Title Block="0"`；真实截图确认 P1/P2/P3 右下表格不再绘制（红图框仍在）。
- 新建专用页：`createSchematicPage(eb8c348139fa9967)` → `0fd386047b36706a`，默认名 `P1`、`showTitleBlock=true`。`modifySchematicPageName(newUuid,'项目明细表')` 在其标签页开着时连续 8+ 次返回 false（`P4/DETAIL/明细表/项目明细表` 均失败）；`closeDocument(newUuid+'@PID')` 关闭标签页后立即返回 **true** 并改名成功（`reorderSchematicPages` 也返回 true）。页面激活后 `sch_PrimitiveText.create` 写入页眉 `Arduino UNO R3 最小系统板 · P4  项目明细表`（id `ecb921ff15ce18b7`，x30 y795 蓝18粗）与说明 `本页集中展示图框明细表；P1~P3 图页已隐藏明细表，整页版心用于电路布局。`（id `e0b4958c9bc3e0ce`，x30 y752 橙14粗），`save()`。
- 持久化复核（`_p4-reopen.js`）：关标签重开 P4 → name=`项目明细表`、showTitleBlock=`true`、titleBlockData `@Page Name=项目明细表 / @Page No=4 / @Page Count=4 / Version=V1.0 / Company=嘉立创EDA / Symbol=Drawing-Symbol_A4`；comps=1（A4 图框）、wires=0、rects=0、texts=2、DRC 0；四页开关回读 false/false/false/true。
- 产物：`design/shots/uno-mp-v5-p4-gui.png` 等；脚本 `scripts/build/uno-p4-detail.js`；规范写入 `AGENTS.md` 硬约束 13。

### 2026-12-18 L-048 布局 v5：明细表隐藏后整页铺满 + 簇居中（E22 第五版）

- 生成器：`scripts/build/uno_mp_layout_v5.py`（由 v4 派生）：`KEEP=None`（不再避让标题栏），版心 `[20,20]-[1150,760]`，8 框显式铺满：P1 c1 `[20,20,550,760]`/c2 `[580,20,1150,760]`；P2 c3 `[20,20,300,760]`/c4 `[330,20,550,760]`/c5 `[580,20,1150,760]`；P3 c6 `[20,380,270,760]`/c7 `[300,380,1150,760]`/c8 `[20,20,1150,350]`。校验 `issues 0`；覆盖率 P1 97.3% / P2 94.7% / P3 94.6%，minClear 100/20/40；输出 `design/uno-multipage-plan-v5.json` 与 `uno-mv5-apply-p{1,2,3}.js`。
- 位移：P1 c2 U2/C1/C6 y-90；P2 c5 LED1/LED2/R6/R7 y-90；P3 c8 J2~J6 x+300（在整宽框内居中）；其余不变。
- 首轮踩坑并修复：v5 初次误用 `uno-mp-state-v4base.json`（矩形 id 来自 v3 verify，已被 v4 替换）→ P1 `rectDel=false`、旧框残留 2 + 新框 2 = 4 个。由 `uno-multipage-v4-verify.json` 重建 `design/uno-mp-state-v5base.json`，重生成脚本并把 P1 现有 4 个矩形 id 全列入 `DEL_RECTS` 重跑：`rectDel=true / rectsAfterDel=0 / rects=2 / rectsAfter=2`。
- 落盘结果：P1 moved 8 / stubs 34 / rects 2 / texts 3 / DRC 0；P2 10/24/3/4/0；P3 12/79/3/4（当次 `wiresAfter=0/drcN=7` 为异步延迟，重开 79/DRC 0）。三页 apply 的 moveErr/stubErr/rectErr/textErr 全空。
- 验收：`mp-reopen-verify.js`（已纳入 P4）关标签重开四页 → P1 9/34/2/3、P2 11/24/3/4、P3 13/79/3/4、P4 1/0/0/2，DRC 全 0，页名/页序 `USB输入与串口`→`电源与复位指示`→`主控晶振排针`→`项目明细表`；`pre-layout5`→`after-layout5` `netMap` 38 网/137 连接逐键 0 diff（对 `after-layout4` 也 0）；逐页 coincide（44/34、24/24、82/79）全 0、wire-audit 全 0；`mp-verify` 采集四页（P4 comps1/wires0/labels0/rects0/texts2/drc0）。
- 真实 GUI：`scripts/audit/gui-shot.py` 抓四页 `design/shots/uno-mp-v5-p{1,2,3,4}-gui.png`；P1~P3 右下无明细表且框贴版心边，P4 显示明细表（图页=项目明细表、页 4 共 4）。
- 产物/落点：`design/uno-multipage-report-v5.md`、`plan-v5.json`、`v5-{verify,reopen,p4-reopen}.json`、`uno-mvp5-p{1,2,3}-{coincide,wire-audit}.json`、`uno-mvp5-p{1,2,3,4}-open.json`、`snapshots/{pre-tbsplit,pre-layout5,after-layout5}.json`、`scripts/audit/gui-shot.py`、`scripts/build/uno-p4-detail.js`；E22 第五版 / B-3 / playbook P61 / journal §20 / scripts/README。


### 2026-12-19 L-049 启用视觉读图（deepseek-v4.1-flash-sg）+ 用图复核 v6 P1

- 现象：`read_image` 报 `model "deepseek-v4.1-flash-sg" does not declare image input`。根因：profile `C:\Users\LNN\.dsh\profiles\desktop\cordis.patch.yml` 里 dsh-connect-workbuddy `regions.global.imageModelIds` 未列 `-sg`，且 `imageSelectionExplicit: true`（不预勾）；插件 `workBuddyModelInput(info)` 以 `info.multimodal === true` 决定 inputModalities。
- 处置：备份 patch 文件（sha256 A7350B20…）→ 在 `regions.global.imageModelIds` 末尾加 `- deepseek-v4.1-flash-sg` → HMR 热重载（`dsh-hmr` 的 `watchConfig` 监视 profile patch 文件）→ `read_image design/shots/v6_p1_after_apply.png` 成功（1400×987，sha256 50631fa9…），两张 zoom 亦可读。
- 目视（v6 P1 渲染）：c1 J1 簇仍乱——导线多处交叉/绕行、USB_DP/USB_DN 标签压 J1 引脚名、CC1/CC2 竖排标签压线、结点密集；c2 U2 簇较整齐（D0/D1/UD_P/UD_N/DTR 对齐），但 C1 的 CH_V3 竖线跨过 GND 横线、C6 的 GND 回线绕 U2 上方。
- 说明：这是 AI 工具配置改动，不涉及 EDA 工程。


### 2026-12-19 L-050 E21 第一版 route-v1：簇内同网改真实正交走线（仅 P1/P2 落盘，P3 未执行）

- 背景：E21「同网络多段合并为直观连线」——把每簇内同网 ≥2 引脚的桩线换成真实正交导线；本簇只出现 1 个引脚的网仍保留 60 长桩 + 网名。
- 离线：`scripts/build/uno_route_layout.py`（630 行，读 `design/uno-multipage-plan-v5.json` + `uno-probeD.json`）→ `design/uno-route-plan-v1.json`；`uno_route_validate.py`（182 行）校验；`uno_route_label_plan.py`（196 行）每组选 1 个可见标签锚点 → `design/uno-route-label-plan-v1.json`；`uno_route_apply_gen.py`（89 行）→ `scripts/build/uno-route-apply-p{1,2,3}.js`。约束：走线在框内缩 5、5 栅格、不穿本体/文字带/异网引脚；异网只允许直线中段穿越；同网允许 T 接（EDA 自动打断）。
- 落盘结果（`design/uno-route-p1-apply.json` / `uno-route-p2-apply.json`）：
  - P1：created 18 / keptCreated 7 / keptErr [] / routeErr [] / wiresBefore 16 → wireDel true → wiresAfterDel 0 → wiresAfter 16 / expected 25 / drcN 0 / save true（63924 ms）
  - P2：created 11 / keptCreated 5 / wiresBefore 24 → wireDel true → wiresAfterDel 0 → wiresAfter 13 / expected 16 / drcN 0 / save true（22948 ms）
  - P3：脚本已生成，**未执行**（仍为 v5 的 79 线 / 91 标签）。
- 读数：「create 次数（25 / 16）> wiresAfter（16 / 13）」——同网相连的多次 create 被 EDA 合并成**一个多段 wire 图元**（`wire-label-probe.json`、`_probe-wirelabel.json` 同现象：二次 create 同网共端返回同一 primitiveId，line 由 1 段变 2 段）。**导线数不能按 create 次数对账**，等价性看 netMap 逐键。
- 遗留：P3 未走 route-v1；route-v1 的 P1 随后被 v6 覆盖（见 L-051）。

### 2026-12-19 L-051 布局 v6（核心元件为主体）+ 仅 P1 应用 → 10 条 ONENETNAME，P1 画面返工

- 用户要求（2026-12-19 00:52 前后）：「以核心元件为主体，其他元件的位置要放在核心元件引脚那一侧，比如引脚朝左，那么对应要连的元件也应该在核心元件左边，以此类推；布线前要先考虑元件摆放位置」。
- 离线：`scripts/build/uno_reflow_v6.py`（263 行）→ `design/uno-layout-v6-positions.json`（26 个位号新 x/y/rot；锚点均为 10 倍数）+ `design/uno-mp-geom-v6-virtual.json`；`uno_route_layout_v6.py`（630 行）→ `design/uno-route-plan-v6.json`；`uno_route_validate_v6.py` → `design/_v6_validate.txt`：**issues 0、crossings 40**（P1 c1 15 / c2 1；P2 c3 1 / c4 0 / c5 0；P3 c6 0 / c7 2 / c8 21）；`uno_route_apply_gen_v6.py` → `scripts/build/uno-v6-apply-p{1,2,3}.js`。
- 落盘（只应用了 P1，`scripts/audit/run_invoke.py` 调 `uno-v6-apply-p1.js`；`design/apply-v6-p1.json`）：moved 8 / moveErr [] / created 18 / keptCreated 7 / keptErr [] / routeErr [] / wiresBefore 6 → wireDel true → wiresAfterDel 1 → wiresAfter 16 / expected 25 / **drcN 10，全为 warn:ONENETNAME** / save true（36984 ms）。**P2、P3 的 v6 脚本已生成但未执行**（P2 仍是 route-v1 的 13 线，P3 仍是 v5 的 79 线）。
- 异常读数（未解释，标未验证）：① wiresBefore 6 与 04:02 的 16 不符；② wireDel true 但 wiresAfterDel 1（删后仍剩 1 根）。两者可能同源（前端删/建异步或残留 wire），未查明。
- 电气等价：`design/_netmap_v6.txt`（01:29 导出，表头 `nets 38 conns 137`）与 `design/snapshots/after-layout5.json` 的 `netMap` 逐键比对 **0 diff**（38 键 / 137 连接；本次更新时用脚本重算确认）。→ route-v1 + v6 P1 没改电气成员。
- DRC 明细（`design/_drc_now.json` 02:28:31，全部在 P1 `1ea7c759aced6d86`）：ONENETNAME ×10——DTR×1、+5V×2、CC1×1、CC2×1、GND×2、USB_DN×1、USB_DP×1、CH_V3×1；`raw.net` 形如 `DTR、DTR`、`GND、GND`。
- 根因定位（`design/_state_p1_now.json` 02:08，逐 wire 统计 label）：P1 共 16 wire / 34 label（含器件属性）；其中 **10 根 wire 各挂 2 个同名 `Name` 属性**（同一父 id、同坐标同旋转），与 10 条 ONENETNAME 一一对应：
  - 970e9a16bb8c326b DTR（nseg 1，kept 桩；两个标签原都在 935,385）
  - dfbb6387058749ee +5V(nseg5)、a3dbdb54b15c3864 CC1(5)、9f72312c5f993c94 CC2(5)、762eb99fe2ea54af GND(43)、65360a5aa0b07258 USB_DN(9)、afd039f5f6c08ec0 USB_DP(11)、7138b9e2503bac34 +5V(5)、88974c4886f995e6 CH_V3(5)、7838d264207e8de2 GND(15)
  - 其余 6 根（UD_P×2、UD_N×2、D0、D1）各 1 个 Name。
- 机制（推断，未完全验证）：同网多次 `sch_PrimitiveWire.create(segs, net)` 会并入同一 wire 并把 Name 叠加——`_probe-wirelabel.json` 实测二次 create 同网共端返回同一 primitiveId、line 变 2 段，且该探针后 ONENETNAME 由 10 变 11（+1）。v6 中 GND 7 次 / USB_DN 2 次 / USB_DP 2 次 create 属此情形；但 +5V/CC1/CC2/CH_V3 仅 1 次 create、DTR kept 桩 nseg1 也双 Name → 还有第二来源未查明。
- 标签挪动探针（`_probe-label-move.json`）：`sch_PrimitiveAttribute.modify(id,{x:915,y:385})` 把 DTR 的一个 Name 标签从 935→915 成功，netMap SAME、DRC 仍 10 → 挪标签不能消除重名（另一同名标签仍在 935）。
- 目视（`design/shots/v6_p1_after_apply.png` + `v6_p1_zoom_c1.png` / `_c2.png`，见 L-049）：c1 J1 簇仍乱（交叉/绕行、标签压引脚名），c2 U2 簇较整齐但 C1 的 CH_V3 竖线跨 GND 横线、C6 的 GND 回线绕 U2 上方。→ v6 P1 需返工（v7）。

### 2026-12-19 L-052 探针：前端接口的写入语义（netflag / wire create / label modify / attr delete）

（全部在 P4「项目明细表」页或探针页做，做完清理；证据文件见括号）

| 探针 | 调用 | 实测结果 | 文件 |
|---|---|---|---|
| GND 符号 | `sch_PrimitiveComponent.create('Ground', 'GND', x, y, rot)` | 返回 `componentType:'netflag'`、`net:'GND'`、`subPartName:'pid8a0e77bacb214e'`、`rotation:rot`；**锚点即引脚点**（GND 引脚长 10）；rot 0/90/180/270 的引脚朝向已量 | `_probe-netflag.json`、`_probe-netflag-rot.json`、`_probe-netflag-vis.json` |
| +5V 符号 | `sch_PrimitiveComponent.create('Power', '+5V', x, y, rot)` | 同上，`componentType:'netflag'`；引脚长 5 | `_probe-netflag*.json` |
| 删除符号 | `sch_PrimitiveComponent.delete(id)` | 有效；P4 探针符号/导线/属性已清干净（`_cleanup-p4-netflag.json`、`_probe-netflag-clean.json`） | 同左 |
| 带 net 建线 | `sch_PrimitiveWire.create([[x1,y1,x2,y2], ...], 'TESTA')` | 一次传多段折线 → **1 个 wire 图元 + 1 个 Name 属性**（值=net，锚点=首段中点，竖直段 rot 90） | `_probe-wirelabel2.json` |
| 同网再建 | 第二次 `create(同网, 共端/同段)` | 并入**同一 primitiveId**（line 段数增加），不新建 wire；随后 DRC ONENETNAME +1（探针后 11 条，原 10 条） | `_probe-wirelabel.json` |
| 不带 net 建线 | `sch_PrimitiveWire.create(segs)`（net 省略） | 新 wire `net:''`，但**自动带一个空值 Name 属性**（vis true） | `_probe-wirelabel.json`、`_probe-wirelabel3.json` |
| 带 net 建线但先无网 | `create(segs,'')` | wire.net `''`，保存后仍 `''`，DRC 不报 | `_probe-wirelabel3.json` |
| netflag + 无 net 导线 | 符号 + `create(segs)` | wire.net 仍 `''`，不自动继承符号名（该探针 drcFinal 无新增 ONENETNAME） | `_probe-wirelabel3.json` |
| netflag + 带 net 导线 | 符号 + `create(segs,'GND')` | wire.net `'GND'`，DRC 不报 ONENETNAME | `_probe-wirelabel3.json` |
| 同 create 多段 T 接 | `create(3 段含 T 形)` | 接受，1 wire | `_probe-wirelabel3.json` |
| 移动 wire 的 Name 标签 | `sch_PrimitiveAttribute.modify(id,{x,y})` | 成功（DTR 标签 935→915）；wire 的 `net`/parent 不变，netMap SAME | `_probe-label-move.json` |
| 删属性 | `sch_PrimitiveAttribute.delete(...)` | **返回非 Promise**（`.catch` 报 `TypeError: ...delete(...).catch is not a function`）→ 调用方别链 `.catch`，直接 `await` 或包 try | `_probe-wirelabel.json` |
| 属性 id 列表 | `sch_PrimitiveAttribute.getAll()` | 可读（含 `key`：`Name`/`Relevance`/…，`parentPrimitiveId`、`x`、`y`、`rotation`、`valueVisible`） | `dump-attrs-ids.js` / `uno-comp-attrs.json` |

- 结论（可据此设计 v7）：① 电源/地符号用 netflag 图元（GND→`Ground`、+5V→`Power`），不再用「带 net 的 stub 导线 + 网名」表达电源；② 同网要合并成一根多段折线时**一次 create 传完整折线**，避免多次 create 叠加 Name；③ 若要删掉自动生成的空 Name 属性，用 `sch_PrimitiveAttribute.delete(id)`（注意非 Promise）。

### 2026-12-19 L-053 v7 设计（未落盘）+ 会话状态

- 用户新规范（12-19 02:0x）：重排三页——P1 c2（CH340C）、P2 c3~c5、P3 c6~c8 先做；**J1 簇用户会专门指导**；电源网用 netflag 符号；同簇引脚同轴直连；跨簇网用 stub + Name 标签；导线不交叉、标签不压字/不压引脚名；最终 DRC 0、netMap 逐键 0 diff、重开验收。
- 进行到：读引脚表（`_v7_allpins.txt` 等）、逐簇推演摆放与走线；`scripts/build/_v7_analyze.py` 只做了 v6→v7 的引脚/方向分析。**v7 尚无 plan 文件、无 apply 脚本、工程未再改动**（当前状态 = L-051 的 v6 P1 + route-v1 P2 + v5 P3）。
- 会话：设计会话 `77d9d02c-0b45-47fe-bb75-ee6bc9796a93`（alive）；项目 PID `50890104b60a4ad58b9ec7504028c606`。
- 视觉读图已启用（L-049）。
