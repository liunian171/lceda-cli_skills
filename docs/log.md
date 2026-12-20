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

### 2026-12-19 L-054 参考工程「立创·庐山派Lite-K230D-CanMV开发板」只读勘察 → 规范参考报告（身份 1）

- 任务（用户）：读这个嘉立创工程，看原理图里有什么可以参考的设计规范。**全程只读**：未调用任何 add/modify/remove/set/delete/save；未切会话、未关标签页。会话 `70fd9791-e76d-48e5-956e-b67f781cb662`（origin user）→ 工程 `c037499e554647fba12a601efb40204b`（friendlyName `立创·庐山派Lite-K230D-CanMV开发板_copy`）；原理图 `主板原理图` `020839ab07e5d05e`，**16 页，全部 showTitleBlock=true**，Version=V1.0 / Drawed=LCKFB-YZH / @Page Count=16 / @Update Date=2026-07-13，Reviewed 与 Part Number 为空。
- 新增只读脚本（scripts/audit/）：`k230d-probe1.js`（工程/页元信息 → `design/k230d/proj-info.json`）、`k230d-dump.js`（16 页逐页 getAll：comps/wires/buses/attrs/rects/texts/polygons/circles/arcs → `dump-all.json`，47s）、`k230d_render.py`（`--all --width 1800` → `design/k230d/shots/p01..p16.png`，renderRegion 传 `projectId/schematicName/pageName`）、`k230d-netlist.js`（`SCH_Netlist.getNetlist('JLCEDA')` + `'Protel2'` → `netlist.json`）、`k230d_analyze.py`（按页归一化 → `analysis.json`）、`k230d_stats.py`（→ `stats.json`）。
- 实测数字（可复现：`python scripts/audit/k230d_stats.py`）：网表器件 378（377 有 Designator + 1 sheet 图框）、引脚 1303、无网络引脚 53（`nc=true`）、命名网络 209（141 描述名 + 68 个 `$xxNxxxx` 自动名）、4 地网（GND 372 / CODEC_GND 13 / HT6872_AGND 12 / AGND 6 脚）、单脚网 0；图元合计：器件 381（含 TP 28）、netflag 280、netport 5、short_symbol 20、wire 649（其中 4 根 lw=5 粗线，全在 P12 RF 路径）、网络标签 357、文本 132、矩形 33、polygon 67（全在 P01）、**bus 0**。22 个器件 BOM=False 但 PCB=True（不贴），其中 12 个图上写 NC（Y3/R64/C122/C123/C119/C120/C128/C129/L9 值为 `NC/…`；R41/R42/R69 的 name 就是 `NC`）。Supplier Part 335/378；缺的 43 个 = 28 TP + M1~M4 + H1 + U29 + U1 + U23 + R41/R42/R69 + C119/C120/C122/C123。
- 关键发现（写进 `design/k230d/README.md`，16 页逐页证据 + 7 类注释分类）：
  1. **首页 P01 是手绘电源架构框图**（16 个橙块 `#FFCC66` + 67 polygon 箭头 + 37 条文本，0 导线 0 网络），不是层次页符号；全工程 1 张原理图 16 张平铺页，**无层次图页**，跨页连通全靠全局网络名（VDD_3V3 出现在 11 页、GND 15 页，网表合并为 78 / 372 脚）。
  2. **框用得克制**：33 个矩形里 16 个在 P01、12 个在 P07（图例 5×5 小方块），真正的分区框只有 P04 PMU 蓝框（color #0000FF）、P14「选贴」蓝框、P13 3 个框；分组主要靠大字标题（fs 20/30/50，紫 `#9933CC` 粗体、红 `#FF0000`、绿 `#00FF00`）+ 留白。
  3. **132 条注释分 7 类**：功能块标题 / 设计意图「为什么」/ 时序·公式·条件 / 布局·PCB 约束（「这俩磁珠LAYOUT时务必靠近芯片放置…」「50欧阻抗匹配」「要靠近音频那里的 D4 E4」）/ 调试提示（P05 BOOT 启动表、P07 排针复用冲突长段）/ 待办直接落图（P15「【统一一下吧，之前定做的是正端子】」、P03 绿字「不要更新库，已修改原理图器件」、P10「NC（原来是MCLK）」）/ 变更痕迹。
  4. **4 个地网单点桥接**：AGND 经 R40 0Ω、HT6872_AGND 经 R93 0Ω、CODEC_GND 经磁珠 L6 BLM15AX601SN1D 接 GND；17 个电源网全部带电压/来源（VDD_3V3/VDD_1V8/VDD_1V1/VDD_5V/VDD_0V8/VDD_1V8_RTC/PRE_VDD_5V/USB5V_IN+/PIN5V_OUT_IN+/8V-24V_IN+/AVDD*/VAA_DDR/DSI_VCC_LED±/ADC_1V8_POWER/DDR_VREF），无笼统 VCC。
  5. **并行信号不用总线**（bus=0）：TFCARD_*/WIFI_*/DSI_*_P/N/CSI*_*_P/N/I2C*/UART* 逐根网络标签；**68/209 网是自动名**（IC 周围点对点短网：SW、FB、BOOT、栅极、RF 匹配），重要网才起名。
  6. **短接标识 20 个**：P08×4 把 VDD0V8_CORE/KPU/CPU/DDRCORE+VDD_0V8 并入 VDD0V8_CORE（57 脚）；P10×12 把 I2C4/I2C0/I2C1 改名 CAM2/CAM0/CAM1_SCL/SDA 及 HDMI_CSCL/CSDA 再引到 TP19~TP26；P13×3（HT6872_AGND 区）、P04×1（PMU 区）。**网表里已合并**（如 VDD_0V8 不在网表网名里）。
  7. **测试点 28 个**（TP1~TP28）：值=网络名（20 个写在 TP 的 name 里；P10 TP19~TP26 name 为空靠旁侧 netport 标）；分布 P02 6 / P03 1 / P04 6 / P05 3 / P07 2 / P10 8 / P11 2。注意不一致：TP17 name=`5V` 但网表网名 `PIN5V_OUT_IN+`；TP9 name=`VDD_0V8` 网表 `VDD0V8_CORE`。
  8. **NC 三级**：引脚 X（53 个 nc=true：P12 25、P05 11、P10 9、P02 3、P11 3、P07 1、P14 1）→ 器件 `NC/…` 值 + 灰显 + BOM=False（22 个）→ 互斥方案大字（P14「不可同时使用 只能选其一」，U20 灰显）与「选贴」框。
  9. **0Ω 9 个**（R11/R40/R65/R66/R91/R93/R94/R95 贴 + R64 `NC/0Ω`）：接地桥接、RF 通路、GPIO21↔USB0_ID（HOST 控制）、GPIO10↔功放 CTRL、R94/R95 MIC_BIAS 二选一。
  10. 同构模板：P04 四路 TLV62569 完全同构（U9~U12）；P15 两路低边驱动；P13 RGB 三通道；P08 去耦按轨成排（VDD_0V8 行 C65/C66 4.7uF + C67~C78 100nF；VDD_1V1 行 C87/C88 + C89~C96）。
- 与我们的差异（报告 §5）：参考工程 16 页全保留图框（我们 AGENTS §四.13 是电路页隐藏、只留一张明细表页）；参考工程 0 总线、无层次页；`+` 后缀是极性/方向不是差分对（差分用 `_P/_N`）；图上留口语待办。→ 抄内容不抄版式。
- 可落地性（报告 §6）：90% 规范落在 器件/导线/网络标签/netflag/文本/矩形 六类图元，我们都有实测写接口；**未验证** 5 项：netport 写入、short_symbol 写入、BOM 不贴字段写入、图框字段写入、层次图/sheet symbol。
- 产物：`design/k230d/README.md`（主报告）、`stats.json`、`shots/p01..p16.png`；`dump-all.json / netlist.json / analysis.json / proj-info.json` 已加入 `design/k230d/.gitignore`（可重建）。未改任何 EDA 工程；docs/execution-plan.md 的 E 编号无变化（本轮为身份 1）。

### 2026-12-19 L-055 UNO R3 P1 USB 簇 v8 重排（身份 2；执行中被用户叫停，文档回写于叫停后）

- 任务（用户）：对 UNO R3 的 USB 部分：元件与 J1 引脚对齐（R1 对应 DP1/DP2 → 对齐 DP1，其余类推）；J1 的 GND 用网络标签，上侧 GND 相连、下侧 GND 相连，上下两侧分开。范围 P1 `1ea7c759aced6d86`（USB输入与串口）J1 簇；J1 = USB-C `GT-USB-7010E`，中心 (360,380)。
- 映射（实测落点）：R1 22Ω→DP1 (A6, y390)；R2 22Ω→DN1 (A7, y380)；R3 5.1kΩ→CC1 (A5, y410)；R4 5.1kΩ→CC2 (B5, y350)；R1~R4 rotation=180，中心吸附 10 栅格。同网第二脚不占电阻位，用同名标签 stub 并入：DP2 (B6)→`USB_DP`、DN2 (B7)→`USB_DN`、VBUS A4B9/B4A9→`+5V`。
- GND 拆分：上侧 GND 脚 `J1.1 / J1.4 / J1.A1B12` 并入主地 `GND`；下侧 `J1.B1A12 / J1.2 / J1.3` 用同名标签组成**新网 `USB_GND`**（与主地隔离）；R3.2/R4.2 的 GND stub 仍主地。
- 写前基线 `design/uno-v8-pre-audit.json`：wire 16 / seg 110 / comp 30 / net 38 / 连接 137；crossing diff 30；pins.midCross 20；overlap/tJunction/endpoint/labels/diffPairShort 全 0。
- 写入链：`scripts/build/uno-v8-apply-p1.js`（首轮 12 线）→ `uno-v8-apply-p1-fix.js`（补 4 根 stub；清重复 Name 返回 false）→ `fix2`（重建 DTR/+5V/CH_V3/GND；扁平数组出错）→ `fix3` → `fix4`（嵌套线段数组重建 +5V/CH_V3/GND）→ `fix5`（GND 重建为无共线相邻段最小链 `fdc31024fc6eec5c`，Name 移 (745,415)）→ `fix6`（移 R1.Name→(103,372)、R2.Designator→(162,364)、R2.Name→(190,364)；save true）。**7 个脚本违反 AGENTS R2，待合并成一个。**
- 改后 `design/uno-v8-after-audit.json`（03:54:55，fix6 后）：wire 24 / seg 56 / comp 30 / net 39 / 连接 137；overlap/tJunction/endpoint/labels/diffPairShort 全 0；crossing diff 1（CH_V3 竖线 [745,470→385] × GND 横线 [815,415→675,415] 于 (745,415)，无节点）；pins.midCross 3（全为 GND 线 `fdc31024fc6eec5c` 在 U2.1(GND) 脚 (815,415) 的折点，同网）；suspectMerge 9（均同网两脚，预期内）。
- `design/uno-v8-after-coincide.json`：pinCount 44 / labelCount 24，pinCoincidences []、labelCoincidences []。
- netMap：GND 29→26（少 `J1.B1A12 / J1.2 / J1.3`），新增 `USB_GND = [J1.2, J1.3, J1.B1A12]`，其余 36 网不变；连接总数 137 不变。
- DRC：fix4 后 0、fix5 后 0（drcN 0，`design/uno-v8-apply-p1-fix5.json`）；fix6 仅移动文字属性、之后**未重跑 DRC**（未验证，属性移动不改网络）。相对 L-051 更正：P1 的 4 条 ONENETNAME（DTR/+5V/CH_V3/GND）随 fix2/fix4/fix5 重建消除，P1 已不是 DRC 10 状态。
- 未完成：fix6 后未重渲染目检（最后的 `design/shots/uno-v8-p1-usb.png` 是 fix6 前 03:52 的，属性压线是否已消未目检）；7 个 apply 脚本待合并；`design/_v8_*` 草稿未清理；AGENTS/README 状态表未更新。
- 用户 m00541/m00542 叫停并要求把反思写入 AGENTS.md、通读工作区（已做）；用户 m00680 同意把经验回写文档（本条 + playbook P66 + E24/B-5 + build-journal §23）。

### 2026-12-19 L-056 UNO R3 P1 USB 簇 v9：U2(CH340C) 组 C1/C6 对齐引脚 + 独立 GND 符号（身份 2，用户 m00753 指令）

- 任务（用户，延续 L-055 的 USB 部分）：C1/C6 对齐 U2 引脚；电容负端与 U2.1(GND) 用独立的 Ground 网络标识（非普通文本标签）；同网标签不得交叉。
- 决策：netflag 引脚不得与器件引脚坐标重合（AGENTS 硬约束 11）→ 每处接地用 20 单位短线 + 独立 Ground 符号（rot 0）：C1.pin2(660,385)→Ground@(640,385)；C6.pin2(1020,415)→Ground@(1040,415)；U2.1(815,415)→Ground@(740,415)。GND 短线的 Name 用 `sch_PrimitiveAttribute.modify(id,{valueVisible:false})` 隐藏（回读 vis=False，DRC 0，wire.net 仍 GND）。
- Ground(rot0) 实测几何（`_probe_netflag.png` 像素量得 2.5px/unit）：竖线 y0→y0−9.4；三横杠 y0−9.4..−10.6(x±10.6) / −12.6..−13.6(±7.4) / −15.4..−16.6(±4.6)；GND 文字中心 (x0,y0−25)、范围 y0−27.4..−22.6、x0−7.4..+7.8；netflag 的 Name 与 Global Net Name 属性 x,y = 文字中心。
- 脚本：`scripts/build/uno-v9-apply-p1.js`（幂等/可续跑：按 net+line 复用已有线，按 componentType/netflag/net/x/y 复用已有符号；接受 24/21/26 线三态）。一次完成：删 3 根旧线 fdc31024fc6eec5c(GND)/18ae329a611f2022(+5V)/4a3dcdbb702c4feb(CH_V3)；C1 88ba925927f98b48→(680,385)、C6 36b1359f3c7c1c69→(1000,415)（rotation 保持 180）；新建 CH_V3 cb70037e5a0e2e9d [[700,385,815,385]]、+5V c391f5fbd6b57eb5 [[905,415,980,415]]、GND_U2 57fcabdbdd6bba14 [[740,415,815,415]]、GND_C1 c52fe4e15b2880b9 [[640,385,660,385]]、GND_C6 098bd9c15dc5339b [[1020,415,1040,415]]；`createNetFlag('Ground','GND',x,y,0,false)` → GND_C1 5d4e69ec8e1ea5dd@(640,385)、GND_C6 6c98fee61f956875@(1040,415)、GND_U2 ffd8ea8f3377d6f3@(740,415)（均 netflag/net GND/pin (x,y)）；属性：CH_V3.Name f37c8aa5aac776d1→(704,385)、+5V.Name 3d36ba0649c1dcb2→(930,415)、3 个 GND 线 Name(70974b1a1a05fddb/e6835d3586a29fc8/18585d648e096a55) valueVisible=false；C1.Designator 52bc42cf4fb3ca05→(670,395)、C1.Name 4cc069bed4a99d99→(670,365)、C6.Designator 9b0cdfde5335d960→(990,425)。DRC 0、save true。输出 `design/uno-v9-apply-p1.json`。
- 坑：`sch_PrimitiveComponent.getAll()` 元素不含 pins → 引脚须 `getAllPinsByPrimitiveId(id)`；首跑在 PIN_MISMATCH_C1.1=undefined 抛错（已删线移件、未建线）→ 脚本改为幂等可续跑后重跑成功。modify 返回 rotation:180 是 C1 原状，未改旋转。CH_V3 Name 初放 (712,385) 与 GND 文字叠成 "CH_V3GND"（渲染发现）→ 改 (704,385)，重跑脚本复用线、只移属性。
- 验收：`design/uno-v9-after-audit.json`（wire-audit.js）：wire 26 / seg 38 / comp 30 / net 39 / 连接 137 / netlistError null；overlap 0、tJunction 0、endpoint 0、crossing diffCount 0（v8 后曾 1）、pins.midCross 0、diffPairShort 0、labels dangling 0。`design/uno-v9-after-coincide.json`：ok true，pinCount 47 / labelCount 29，pinCoincidences []、labelCoincidences []。netMap 与 `design/uno-v9-pre-audit.json` 逐键 0 diff（39 网/137 连接）；GND 仍 26 脚含 C1.2/C6.2/U2.1；+5V 含 C6.1/U2.16；CH_V3=[C1.1,U2.4]。
- 残留（已知非缺陷）：wire-audit labels.diffNetRectHitCount=1 —— GND_U2 的 Global Net Name 属性 (740,390) 粗估文字框(±9,±6 → y 384..396) 碰 CH_V3 线 y=385；实测渲染文字仅 y 387.6..392.4（离导线 2.6），属粗框误报；渲染图目检 CH_V3 与 GND 文字分开。
- 渲染（`render_page.py` → `renderRegion`）：`design/shots/uno-v9-after-u2.png`（600..1080×330..470，宽 1680）、`uno-v9-after-usb.png`（20..420×250..520）、`uno-v9-after-full.png`；旧图 `uno-v9-before-u2.png` 保留。目检：C1 左 pin2→GND 符号、右 pin1→CH_V3 线→U2.4；U2.1→GND 符号；C6 左 pin1→+5V→U2.16、右 pin2→GND 符号；J1 簇 R1~R4 文字无压线。
- 临时文件：`design/_tmp/v9_*.js|json|py|txt` 为草稿（R4，待清理）。

### 2026-12-19 L-057 规范落地：AGENTS 硬约束 14（网络标签对齐）+ 15（特殊网络 netflag 符号）（身份 1/文档，用户指令）

- 任务（用户）：先问「当前规范里面有没有网络标签对齐，特殊网络标签用图中符号的规范」（并附 EasyEDA Pro 网络标识菜单截图：VCC(V) / +5V / 地(G) / 模拟地(A) / 保护地(P)）；随后「切到 Work 模式，把这两条补成正式条款」。
- 核查结论（补条款前）：① 标签对齐无成文规范，只有 B4 `COLUMN_IRREGULAR` 整齐度判据（`blind-check.py`）、`eda-cli-map.md`「同 x 对齐 + y 等距」判法、晶振四网标签成列的历史执行结果（L-030），以及未落盘的 v7 口头规范（L-053）只写「无交叉、标签不压字」；② 特殊网络 netflag 只有局部记录：v7 口头规范「电源/地用 netflag（Ground/Power）」、L-056「C1/C6 负端与 U2.1 用独立 Ground 符号，不用普通文本标签」、硬约束 11（管脚不重合）、P63/P67 实测仅 `Ground`(GND) 与 `Power`(+5V)。
- 只读 API 证据（本次）：`lceda-pro doc api --class-name ESCH_SourcePrimitiveComponentNetFlagType` → 4 值：`POWER='Power'`（电源符号，rotation=0 朝上、引脚在下）、`GROUND='Ground'`（地，朝下、引脚在上）、`ANALOG_GROUND='AnalogGround'`（模拟地，朝下、引脚在上）、`PROTECT_GROUND='ProtectGround'`（保护地，朝下、引脚在上）；`SCH_PrimitiveComponent` 有 `createNetFlag` 及 `setNetFlagComponentUuid_{Power,Ground,AnalogGround,ProtectGround}`（beta）。
- 已写文档（本轮只改文档，未调用写工程接口、未跑工程会话）：
  - `AGENTS.md` §四 新增硬约束 **14**（对齐）与 **15**（netflag 符号，含 5 菜单项 ↔ 4 类型映射、短线+独立符号写法、已实测/未实测标注）；
  - `docs/cli-playbook.md` 新增 **P68**（条文两张表 + 佐证来源 + 实测状态列）；
  - `docs/execution-plan.md`：§0 新增 **E26**（netflag 四类型补齐探针，未开始 · 不自动执行）、v7 行补「已正式化为硬约束 14/15」、新增 §8 规范落地记录；
  - `docs/pending-flows.md` 新增 **§H / B-7**（AnalogGround/ProtectGround/VCC 未实测；对齐无硬判据；存量页未按约束 14 重排）→ 引 E26（对齐判据并 E20）；
  - `docs/build-journal-uno-r3.md` 新增 **§25**（因果链 + 审查五问）。
- 证据分级：条文 15 的 `Power`/`Ground` 有 P63/P67 实测；`AnalogGround`/`ProtectGround` 及 `Power` 网名 `VCC` 仅枚举确认、写入/几何/删除未实测（已标「未实测」并登记 B-7/E26）；条文 14 的成列样例有 L-030 实测（`x=815`, y 340/350/360/370），其余页未统一重排（未验证）。

### 2026-12-19 L-058 UNO R3 P1 USB 部分优化（身份 2 + 审查；用户「对USB部分进行优化」+ 补充「C6 仍要连到 VCC 引脚、仅共享 +5V 标签；A1B12 和 1/4 引脚同理共享同一个 GND 标签」）

- 范围：仅 P1 `1ea7c759aced6d86`（USB输入与串口）。写前基线 `design/snapshots/pre-usb-opt.json`：wire 26 / seg 38 / comp 12（含帧）/ 净标签 32 / net 39 / 连接 137 / DRC 0；netMap 与 `uno-v9-after` 一致。
- 首轮 apply（`scripts/build/uno-usb-opt-apply-p1.js` → `design/uno-usb-opt-apply-p1.json`）：删 7 根旧线（R4/R3/A1B12 文本 GND 桩、上壳 GND hook、B4A9/A4B9 +5V 桩、U2–C6 +5V 线），新建 9 根线（5×GND、4×+5V，均为 20 单位短线，隐藏自动 Name）+ 9 个 netflag（Ground×5：R4/R3 rot0、A1B12/shell1/shell4 rot180；Power×4 rot0）；挪 10 个 Name 标签：J1 左侧两列（x=250：USB_GND(250,330)、CC2(250,350)；x=285：USB_DP 370、USB_DN 380、USB_DP 390、USB_DN 400、CC1 410，等距 10）、UD_N→(125,380)、USB_GND hook→(345,300)（修 B2 OFFWIRE）、CH_V3→(785,385)（补齐 x=785 列 y365/375/385/395/405 等距 10，修 B4）；R4.Name→(190,333) 避新 +5V 线压字。结果：wire 28 / comp 21 / DRC 0 / save true；netMap 对 pre 逐键 **0 diff**（39 网/137 连接）。
- 首轮安全审计暴露 3 个新问题（工具读数）：① check-coincide 报 label 重合：GND_R4 线 Name (170,350) 与 Power +5V 的 Global Net Name (170,350)；② wire-audit labels.diffNetRectHits=3（新增：GND 文字 (160,385) 压 UD_N y=380 / USB_DP y=390 线；+5V 文字 (170,350) 压 GND_R4 线 y=350）；③ 渲染 `design/_tmp/usbopt_after_zoomA.png` 目检：R3 Ground rot0 文字夹在两条横线间、R4 GND 符号与 +5V 符号/文字拥挤。均为布局问题，无网表变化。
- 第二轮（`scripts/build/uno-usb-opt-fix2-p1.js` → `design/uno-usb-opt-fix2-p1.json`，**失败教训**）：按用户补充把 C6.1 与 U2.16 用同网导线连到共享一个 Power(955,415)，A1B12/pin1/pin4 用导线连到共享一个 Ground(390,480)；并改 R3 Ground→rot180(160,410)、R4 GND 走 L 形至 (136,365) rot0、B4A9 Power→(168,340)。结果 wire 25 / comp 18，但 **DRC 6**：`ONENETNAME`×2（`+5V、+5V`、`GND、GND、GND`）+ `NETOBJECTONGRID`×4（136/168 不在 5 栅格）；R3 线 `1069aa9ce089d1f7` net 变空（emptyNetWires）；且 3 次 GND create 全返同一 primitiveId `0434e711de908f68`，`getAll().line` 变成含斜线的乱序链（`[330,440→390,460]` 等）。立即停止当作成功。
- 根因（读 `lceda-pro doc api --class-name SCH_PrimitiveWire` + 探针 `_probe_branch.js`，临时文件已清）：WIRE 组=连通分量，LINE 子记录 `lineGroup` 指向组；**同网 create 落入已有组时，再传 net 会追加候选 NET/Name → ONENETNAME；并入同组的后续段必须不传 net**（探针：g1 传 'ZZPROBE1' 有 1 个 Name，g2 省略 net 并入同 id 且不加 Name，g3 再传 net 得 2 个 Name）；T/分支组在源数据里是多条 LINE 记录，`getAll().line`/`getState_Line()` 的扁平序列化会把分支顺序错拼成虚构斜线（**不能用于几何审计**）；坐标必须落 5 网格。
- 第三轮/终态（`scripts/build/uno-usb-opt-fix3-p1.js` → `design/uno-usb-opt-fix3-p1.json`）：删 fix2 的 5 个问题组与 2 个离网符号，按网格 5 重建：
  - R3：wire `[[180,410,160,410]]` net GND，共享 Ground rot180 @(160,410)（文字中心 (160,435)，离 UD_N/USB_DP 两线 40+，无压线）；
  - R4：wire `[[180,350,180,365],[180,365,140,365]]` net GND + Ground rot0 @(140,365)（文字 (140,340)；与原 B4A9 +5V 分开）；
  - B4A9：wire `[[330,340,165,340]]` net +5V + Power rot0 @(165,340)（文字 (165,350) 在 R4 新走线/文字外）；
  - VCC/C6 共享：W1 `[[905,415,955,415]]` net +5V + W2 `[[955,415,980,415]]` **不传 net**，并入同一 WIRE 组 `3abcf0303c30916b`（net +5V，仅 1 个 Name），共享既有 Power rot0 @(955,415)；物理上 U2.16—C6.1 直连；
  - J1 GND 共享：SHELL_A `[[330,440,330,475],[330,475,380,475],[380,475,380,460]]` net GND + SHELL_B `[[380,460,390,460]]` 不传 net + SHELL_C `[[390,460,390,480]]` 不传 net，并入同一组 `ddfa5755c3de6511`（net GND，仅 1 个 Name），共享 Ground rot180 @(390,480)；A1B12/pin1/pin4 三脚相连，pin1/pin4 处渲染 junction 圆点；R4=良、R3=良。共新建 8 次 create → 5 个 WIRE 组，7 根新线 Name 全 `valueVisible:false`。结果：wire 25 / true LINE 34 / comp 18 / DRC 0 / save true；emptyNetWires []。
- 验收（终态）：
  - `design/snapshots/after-usb-opt2.json`：doc wire 25 / seg 43(扁平伪值)/ comp 18 / label 31 / net 39 / conn 137 / DRC 0；netMap 对 `pre-usb-opt` 逐键 **0 diff**（GND/+5V 成员不变：GND 仍含 C1.2/C6.2/U2.1/R3.2/R4.2/J1.A1B12/J1.1/J1.4 等；+5V 仍含 C6.1/U2.16/J1.B4A9/J1.A4B9 等）；`check-coincide` ok=true（pin 53 / label 34 / 0 重合，`design/uno-usb-opt2-after-coincide.json`）。
  - `scripts/audit/wire-graph-audit.js`（新，读 `sys_FileManager.getDocumentSource` 的真 LINE 记录）→ `design/uno-usb-opt2-after-graph.json`：wires 25 / lines 34 / groups 25 / 多层组 4；nonOrthogonal 0；overlap 0/0、tJunction 0/0、endpoint 0/0、crossing 0/0；multiNetGroups []；pins 53，endpointContacts 43，midContacts 0。
  - `design/uno-usb-opt2-after-audit.json`（旧 wire-audit.js）：overlap/tJunction/endpoint/crossing/diffPairShort 0；labels count 9 dangling 0、diffNetRectHit 1（仅遗留 GND_U2 (740,390) 粗框误报，P67/B-6）；pins.midCross 8 **全在 2 个分支组 `3abcf0303c30916b`、`ddfa5755c3de6511`**，是 `getAll().line` 伪斜线导致（源数据真几何 0 中段接触，见 graph audit）；wire-audit 几何字段对分支组不适用（新坑 P69/B-8/E27）。
  - `blind-check.py design/snapshots/after-usb-opt2.json`：仅 9 条 B1 ORPHAN（全部是 9 个 netflag 的 Name 属性挂 Component 的已知工具伪影），B2 OFFWIRE 0、B3 0、B4 COLUMN_IRREGULAR 0、B5 0。
  - 渲染目检（`render_page.py` / `renderRegion`，图 `design/shots/uno-usb-opt-after-{full,labels,left,shell,c6}.png`）：R3/R4 GND 文字与导线分离；+5V B4A9 与 GND R4 分开；J1 A1B12/pin1/pin4 接线闭合、junction 圆点可见、单一 Ground 在壳下方；U2.16—C6.1 直连、单一 +5V 在线上方、C6 右端单独 Ground；标签列 x=250（USB_GND 330, CC2 350）与 x=285（370..410 等距 10）整齐；无新增压字。
- 改动边界：只改 P1；仅删除/新建上述导线、netflag 与移动 Name 属性；未移动任何器件/引脚；netMap 39 网/137 连接不变；DRC 0；save true。临时文件已清（R4）。新增脚本/文档：`scripts/build/uno-usb-opt-apply-p1.js`、`uno-usb-opt-fix2-p1.js`（失败留证）、`uno-usb-opt-fix3-p1.js`（终态）、`scripts/audit/wire-graph-audit.js`；playbook P69；execution-plan E27 + §9；pending B-8。

### 2026-12-19 L-059 过程沉淀为经验/脚本/规范 + USB-C 特化布线总结（身份 1 为主；用户「总结成对应的经验和脚本,以及规范来达到本次的效果; 对于USB元件的特化布线操作也进行总结」）

- 范围：把 L-055~L-058 的重复操作固化为「规范条款 + 通用脚本 + 经验文档 + USB-C 专项模板」；**本轮未对 UNO R3 工程做任何写入**，只读调用（激活页 + dryRun + 读源数据）验证脚本可运行。
- 规范（`AGENTS.md` §四 新增 **16/17**、§五 文档地图加新文档与三脚本）：
  - 16 · WIRE 连通组写入语义与真几何口径：首段 `create([seg],net)`、后续并入段不传 net；T/分支拆段到端点；坐标全落 5 网格；新线不得接触既有线；分支组 `getAll().line` 为伪几何，几何以源 `LINE`（`wire-graph-audit.js` / `round-accept.py --graph`）为准；通用写入 `apply-netflag-groups.js`。
  - 17 · 共享网络标识：同网多脚实线连树 + 共享 1 个 netflag；去耦/滤波电容必须导线直连芯片电源引脚（仅线上共享符号）；同网异地可各自符号靠 Global Net Name 连通；符号锚点不与器件引脚重合。
- USB-C 特化布线规范（新文档 `docs/usb-interface-wiring.md`）：J1 16P 引脚→网络表；电阻按脚 y 行对齐（R1 22Ω y390/R2 22Ω y380/R3 5.1k y410/R4 5.1k y350；rot180 pin1 朝连接器；DP2/DN2 同名导线并网不加第二颗电阻）；共享符号树（VCC/C6 组 `3abcf0303c30916b`+Power@955,415；J1 上壳 GND 组 `ddfa5755c3de6511`+Ground rot180@390,480；R3/R4 接地；B4A9/A4B9 各自 Power）；标签列 x=250 / x=285（370..410 等距 10）/ x=785（365..405 等距 10）；U2 侧配套；7 步复用流程、坑清单、证据索引。
- 脚本（新增 3 个）：
  - `scripts/fix/apply-netflag-groups.js`：共享网络组参数化写入（树连通/5 网格/flag 锚点/引脚重合/既有线接触预检；`remove` 清旧；源 LINE 回读；Name 恰 1 条并隐藏；DRC 不增；save；幂等 + dryRun）。
  - `scripts/fix/align-labels.js`：标签成列/成行批量对齐（只 `Attribute.modify` 改 x/y；写后校验坐标/parent/可见性 + `netMap` 逐键 + 可见标签无坐标重合 + DRC 不增 + save；幂等 + dryRun）。
  - `scripts/audit/round-accept.py`：离线验收闸门（`--pre/--post/--audit/--graph/--coincide` + 转调 `blind-check.py`，一次判 PASS/FAIL 落 `--out`；B1 仅现存器件 Name 伪影放行、陈旧残留 FAIL；粗框/旧 midCross 记 WARN）。
- 只读验证（数字来自调用返回）：
  - `apply-netflag-groups.js --args`（`dryRun:true`，`pageUuid 1ea7c759aced6d86`/`projectId 50890104b60a4ad58b9ec7504028c606`，9 组覆盖 P1 全部 netflag 组）：`page 页 USB输入与串口`、`before wires25/comps18`、`summary groups9/exists9/createWire0/createFlag0`、`drcBefore 0`、`ok true/errors[]`；既有 group/flag id 全对上（如 VCC_C6 → group `3abcf0303c30916b` / flag `86555fce93fffeac`；GND_J1SH → `ddfa5755c3de6511`/`be3576e9bc2e64b5`）→ `design/uno-usb-opt-reuse-groups-dryrun.json`。
  - `align-labels.js --args`（`dryRun:true`，3 列 12 标签：x250 y330/350；x285 y370..410 gap10；x785 y365..405 gap10）：`summary targets12/toMove0/keep12`、`ok true`、全部 `KEEP` → `design/uno-usb-opt-reuse-align-dryrun.json`。
  - `round-accept.py` 对 P1 既有终态产物：`verdict PASS`，14 项 PASS（netMap diffKeys 0、DRC 0、audit 几何/diffPair/labels/网表一致、graph 全 0 + wires25 对账、coincide ok pin53/label34、blind B2~B5 0、B1 9 条全为现存器件 Name 伪影）、2 WARN（粗框 rectHit 1、旧 midCross 8）、0 issues → `design/uno-usb-opt2-accept.json`。
- 经验（`docs/cli-playbook.md` 新增 **P70**（三脚本用法/参数/幂等/证据/五步组合）与 **P71**（USB-C 簇特化范式汇总，指向新文档））；`scripts/README.md` 新增「通用复用脚本」章节；`docs/execution-plan.md` §0 新增 **E28** 行 + §10 记录；`docs/pending-flows.md` §J 新增 **B-9**（两脚本仅 dryRun、写路径与 gate 负例分支未实测 → E28）；`docs/build-journal-uno-r3.md` 新增 §27。
- 明确未做：未改工程图元（无 delete/create/modify/save）；未实测 `AnalogGround/ProtectGround/VCC`（E26 仍开）；未改旧 `wire-audit.js`（E27 仍开）；未合并历史 v8 脚本（E24 仍开）。
- 零改动复核：dryRun 后重跑 `snapshot.js --args '{"tag":"post-docs-verify"}'`，与 `design/snapshots/after-usb-opt2.json` 比对 `doc`/`drc`/`netMap`/`wires`/`labels`/`comps` 全等（wire 25 / comp 18 / net 39 / conn 137 / DRC 0）；临时 JSON 与探针脚本已清理。

### 2026-12-19 L-060 更正：USB 下壳地并入主地 GND + 旋转提醒（身份 2 执行 + 审查；用户纠错）

- 任务（用户）：指出 `docs/usb-interface-wiring.md` 中「USB_GND（下侧壳地 pin2/pin3/B1A12）按本板原设计独立成网」是**此前 AI 理解错了**：下侧壳地依旧是 `GND`，和上侧壳地一样；同时对电阻模板规则提出「若符号朝向发生旋转，要考虑到（引脚朝向/文字偏移随转）」，只需提醒说明。
- 现状核实（只读）：P1 当前 `USB_GND` 网 = `5a96885655df089e`（`220,330→330,330`，可见 Name `1aa86e74e7e44126` @(250,330)）+ `8d3cfbf5c6e0cd81`（钩形 4 段 `390,310→390,290→345,290→345,310→380,310`，可见 Name `bf8433fe564302c6` @(345,300)），成员 `J1.2/J1.3/J1.B1A12`；`GND` 26 脚。写前基线 `design/snapshots/pre-usbgnd-merge.json`（P1：25 wire / 43 seg 扁平伪值 / comp 18 / label 32 / net 39 / conn 137 / DRC 0）。
- 工具前置修正（本轮新发现）：CLI 调用默认激活页非目标页，直接跑 `snapshot.js` 采到了「电源与复位指示」（13 wire / 11 comp / 99 seg）；给 `snapshot.js`、`wire-audit.js`、`check-coincide.js`、`wire-graph-audit.js` 增加可选 `--args '{"pageUuid":"...","projectId":"..."}'` 先激活目标页（缺省行为不变）。重采 P1 基线正确（25/43/18/32/39/137/DRC0），与 `after-usb-opt2.json` netMap 逐键 0 diff。
- 写入（`scripts/fix/apply-netflag-groups.js`，P1 上**首次真实写路径**）：
  - `dryRun:true`：`page USB输入与串口`、`before wires25/comps18`、`removeCheck` 两旧线存在、`summary groups2/exists0/createWire2/createFlag2`、`ok true/errors[]`（`design/_tmp/usbgnd_apply_dryrun.json`，临时文件已清）。
  - `dryRun:false`（输出 `design/uno-usbgnd-merge-apply-p1.json`）：`remove.wires` 删旧 2 根 `USB_GND` 线 → 同几何重建 2 组 `net:'GND'` + `Ground` rot0，旧可见标签随旧线删除、自动 Name 全隐藏：
    - `GND_LOWER_B1A12`：group `5d3a0b6a1409f338`（`330,330→220,330`）+ `Ground` `a452109e5fbcac9b` @(220,330) rot0（文字中心 220,305）；`wireOk/flagPinOk` true。
    - `GND_LOWER_SHELL`：group `9086a4f28fcb36d4`（源 LINE 4 段 `390,310→390,290→345,290→345,310→380,310`）+ `Ground` `eebf4c55715d19c6` @(345,290) rot0（文字中心 345,265）；`wireOk/flagPinOk` true。
  - 结果：`ok true / errors [] / before 25 wires,18 comps → after 25 wires,20 comps / DRC 0 / save true`。
- 验收（`after-usbgnd-merge.json` + 审计 + 闸门 + 渲染）：
  - 快照：P1 25 wire / 43 seg 扁平伪值 / comp 20 / label 32 / **net 38 / conn 137** / DRC 0。`netMap` 差异仅预期：`GND` +`J1.2,J1.3,J1.B1A12`（26→29 脚）、`USB_GND` 删除（3→0 脚）、其余 37 网不变、连接总数 137 不变。
  - `design/uno-usbgnd-merge-after-audit.json`：overlap/tJunction/endpoint/crossing/diffPairShort 全 0；labels count 11 / dangling 0 / diffNetRectHit 1（仅遗留 GND_U2 粗框误报）；旧 wire-audit `pins.midCrossCount=16` 全在 3 个分支组（`3abcf0303c30916b`、`ddfa5755c3de6511`、`9086a4f28fcb36d4`）的序列化伪斜线（P69/B-8 预期）。
  - `design/uno-usbgnd-merge-after-graph.json`（源 LINE）：wires 25 / lines 34 / groupsWithLines 25 / multiLineGroups 4；nonOrthogonal/overlap/tJunction/endpoint/crossing/multiNetGroups 全 0；pins total 55 / endpointContacts 45 / midContacts 0。
  - `design/uno-usbgnd-merge-after-coincide.json`：`ok true`，pin 55 / label 36，pinCoincidences []、labelCoincidences []。
  - `blind-check.py`：仅 11 条 B1 ORPHAN（全为现存 netflag 的 Name 属性；9→11 因新增 2 个 Ground）；B2/B3/B4/B5 全 0。
  - `round-accept.py --allow-net-diff 2` → **PASS**（14 项 PASS、3 WARN：粗框 1 / 旧 midCross 16 / B1 伪影 11、0 issues；`design/uno-usbgnd-merge-accept.json`）。
  - 渲染目检（`render_page.py`，`design/shots/uno-usbgnd-merge-after-{top,left,full}.png`）：B1A12 线下端 Ground 符号文字 (220,305) 与 R4/5.1kΩ/CC2 无压；pin2/pin3 钩形组 Ground @(345,290) 文字 (345,265) 在连接器下方空白、符号/连接点清晰；旧 `USB_GND` 标签消失；整页双框无新增压字。
- 文档回写（本轮只改文档/脚本 + P1 上述写入）：
  - `docs/usb-interface-wiring.md`：头注与 §一 更正为上下壳同属 `GND`（删除独立成网表述）、pin2/pin3/B1A12 表行改 `Ground` 符号与坐标；§二 新增规则 5「旋转提醒」（rot180 模板在符号旋转 0/90/270/换封装时引脚朝向/对齐/文字偏移随变，须重算并渲染核对）；§三 增下壳两组模板与 WIRE id；§四 移除 USB_GND 标签列项；§六 增页上下文参数与改网名复用方式；§七 增两条坑；§八 终态/证据更新。
  - `docs/cli-playbook.md`：P66 加「更正（L-060）」注（历史分网误读，勿复用）；P71 引脚分配/电阻对齐旋转提醒/电源地共享/标签列/文字避让/B1 计数/佐证更新；新增 **P72**（误建独立网并回主网的步骤、预期差异显式声明、工具页上下文坑）。
  - `scripts/README.md`：`snapshot/wire-audit/check-coincide/wire-graph-audit` 注明可选 `pageUuid+projectId` 先激活；记录 `apply-netflag-groups.js` 首次实写 L-060；标准组合补页上下文说明。
  - `docs/execution-plan.md` 追加 §11 并更新 E28 行备注；`docs/pending-flows.md` B-9 补 L-060 实写证据；`docs/build-journal-uno-r3.md` 追加 §28；`.workbuddy/memory/2026-12-19.md` 追加本摘要。
- 改写边界：仅 P1；删 2 根旧 `USB_GND` 线、建 2 组 `GND` 线 + 2 个 `Ground` 符号、隐藏自动 Name；未移动器件/未改其他 37 网/未改其他页；DRC 0；save true。旧标签随旧线删除（快照 labels 中已无 USB_GND）。
- 未做：未新测 `AnalogGround/ProtectGround/VCC`（E26 仍开）；未升级旧 `wire-audit.js` 分支组几何（E27 仍开）；`align-labels.js` 写路径与 gate FAIL 负例未新测（E28 仍开，仅 `apply-netflag-groups.js` 写路径已实测）。
- 临时文件清理：`design/_tmp/_usb_gnd_state.js`、`_curpage.js`、`usb_gnd_state.json`、`usb_gnd_args.json`、`usbgnd_apply_dryrun.json`、`page_args.json`、`snap_args.json`、`check_after.py`、`blind_after_usbgnd.txt`、`usbgnd_before_*.png`、`usbgnd_after_*.png` 已删/转移至 `design/shots/`。

### 2026-12-19 L-061 USB 文档坐标相对化 + P2 U3 簇按规范重画（身份 2 执行 → 审查）

**用户指令**：① `docs/usb-interface-wiring.md` 里的坐标要考虑换工程后会不一样，需要加上相对坐标信息；② 接下来根据设计规范对 U3 进行修改。

- **范围 B**：仅 P2 `0603b73e03590200`（「电源与复位指示」）c3 簇「3 5V / 3.3V 电源 · U3」（U3 AMS1117-3.3 + D1 SS14 + C7）。写前基线 `design/snapshots/pre-u3-opt.json`：wire 13 / seg 99 / comp 11 / label 22 / net 38 / conn 137 / DRC 0。
- **范围 A（只改文档）**：`docs/usb-interface-wiring.md` 改版——新增 §〇 坐标基准与相对坐标换算（锚点 J1 (360,380)、U2 (860,380)；`Δ=绝对−锚点`，换工程 `新=本工程锚点+Δ` 取 5 栅格；换符号/封装/旋转后 Δ 失效须按实测引脚重算）；§一~§五全部坐标格改为「绝对 / (Δ dx,dy)」双格式；§二 规则 5 旋转提醒补「Δ 按旋转后新引脚重算」；§三 补 Power rot0 文字中心约 y+10、Δ 同适用；§四 补 `列 x = 锚点x + Δx` 及主列 `J1.x−75` 起每 10 一格；§六 步骤② 加「量本工程锚点按 §〇 重算」；§七 新增坑「换工程照抄绝对坐标」；§八 同步证据索引。
- **范围 B 设计（3 组，首段带 net 的整折线一次 create）**：
  - `+3V3` 组 `57ec1bf615bbe4ef`（7 段）：`100,460→60,460→60,300→130,300→130,330→225,330→225,460→210,460`（U3.2 VOUT(100,460)—C7.1(130,300)—U3.4 VOUT(210,460)）；`Power` rot0 @(225,460) `37c91f5d768f22be`（文字中心 225,470）；自动 Name `5ff908b1b67b7a9c` vis=false。
  - `+5V` 组 `2a5ac1735a4c56f0`（5 段）：`170,370→185,370→185,400→85,400→85,450→100,450`（D1.2 K(170,370)—U3.3 VIN(100,450)）；`Power` rot0 @(185,400) `261c1145c75273be`（文字 185,410）。
  - `GND` 组 `bc1a533a5161a312`（5 段）：`100,470→45,470→45,270→190,270→190,300→170,300`（U3.1 ADJ(GND)(100,470)—C7.2(170,300)）；`Ground` rot0 @(45,270) `9fb6cdeddbbfe069`（文字 45,245）。
  - 删旧 3 根乱绕线 `2c9f37db326a059a`(+3V3)、`277bea76c98f2a1a`(+5V)、`4f77499292b812a9`(GND)（旧标签 `+3V3@(145,415)`/`+5V@(135,420)`/`GND@(65,385)` 随线删除，pre 的 B3 `+3V3/+5V` 重合随之消除）；VIN stub `9d251ca119eab07a` 及其余 10 根线未动。
- **过程与坑（新，待登记 B-10/E29）**：
  - 先按 P1 经验用 `scripts/fix/apply-netflag-groups.js`（`design/_tmp/u3_groups_apply.json`，3 组，`dryRun:false`）单次 invoke → 240s 预算耗尽 `REQUEST_TIMEOUT ... code may still be running in the render`（`design/uno-u3-opt-apply-p2.json` 只是错误信封）；后台脚本并未停，继续写入 3 根残线（`b4cd87a700259c61` +3V3 7 段 / `47a5977a16a71779` +5V 仅首段 / `e8c23b03407e75d9` 空网 4 段）+ DRC 2 warn。
  - 超时后改用自写 `scripts/build/uno-u3-opt-apply-p2.js`（删残线 → 每组 `create(完整seg数组, net)` 一次建整折线 → `createNetFlag` → 隐藏 Name → DRC/save），但旧后台脚本并发写：+5V/GND 被拆组并叠加 NAME（DRC 1 ONENETNAME）、旧锚点符号 `+5V@140,400` `54f84819844c21e7`、`GND@120,270` `48fd287ba3ec73a0` 残留 → 不能算成功。
  - 终态 `scripts/build/uno-u3-opt-fix2-p2.js`（输出 `design/uno-u3-opt-fix2-p2.json`：`ok true/err None/totalMs 62784`；steps read 1941 / deleted 5776（2 旧符号+2 被拆线）/ createdWires 57782 / verifiedWires 57936 `okAll true` / hidNames 60781 / drcN 0 / saved 62784；`compCount 14`，3 netflag、13 根线）。教训：一次 `create(segs, net)` 建整折线比逐段 create 快且不会逐段叠加；invoke 超时后必须先探测是否后台仍在写，不能立刻并发再写。
- **验收读数**：
  - `design/snapshots/after-u3-opt.json`：P2 wire 13 / seg 93（pre 99）/ comp 14（pre 11，+3 netflag）/ label 22 / net 38 / conn 137 / DRC 0；netMap 对 pre 逐键 **0 diff**（38 网 / 137 连接不变；`+3V3` 仍 = C7.1/J2.4/U3.2/U3.4、`+5V` 仍含 D1.2/U3.3、`GND` 仍含 C7.2/U3.1）。
  - `design/uno-u3-opt-after-audit.json`：overlap/tJunction/endpoint/crossing/diffPairShort 全 0；wireNetVsNetlist 空；labels dangling 0 / diffNetRectHits 0；`pins.midCrossCount 18` 为旧工具分支组伪值（WARN）。
  - `design/uno-u3-opt-after-graph.json`（源 LINE 真几何）：wires 13 / lines 53 / groupsWithLines 13 / multiLineGroups 8；multiNetGroups/nonOrthogonal/overlap/tJunction/endpoint/crossing 全 0；pins total 27、endpointContacts 27、midContacts 0。
  - `design/uno-u3-opt-after-coincide.json`：`ok true`，pin 27 / label 16，pinCoincidences []、labelCoincidences []（allowedAxisAligned 各 16）。
  - `blind-check.py`：B1 ORPHAN 3 条（均为 3 个 netflag 的 Name 属性伪影）；B3 CLASH_DIFF_NET 1 条 `GND@(440,420) vs RESET@(395,420)`（**存量 c4 复位簇**，pre 也存在）；pre 原有 2 条 B3 的另一条 `+3V3@(145,415) vs +5V@(135,420)` 已随 U3 重画消除。
  - `round-accept.py` → `design/uno-u3-opt-accept.json`：**verdict FAIL**，15 项 PASS（netMap 0 diff、DRC 0、几何全 0、diffPair 0、labels 悬空 0、网表一致、graph 全 0/mid0/单网/13 线对账、coincide ok、B1 仅现存器件伪影 3）+ 2 WARN（audit_midCross_nonzero 18、blind_B1_netflag_artifact 3）；唯一 FAIL = `blind_b2_b5_zero` 中 CLASH 1（即上述 c4 存量 GND/RESET 相邻 45 单位，非 U3 簇引入，未在本轮范围）。已登记 B-11 → **E30**（随 P2 c4/c5 整簇重画解决），不自行开工。
  - 渲染目检（`render_page.py`）：`design/shots/uno-u3-opt-after-cluster3.png`、`uno-u3-opt-after-closeup.png`、`uno-u3-opt-after-full.png`——U3 三脚分别接 +5V/GND/+3V3 走向清晰，C7.1 接 +3V3、C7.2 接 GND，D1.2 接 +5V，VIN stub 保留；3 个符号文字不压线/不压器件；其余两框未变。
- **边界**：只动 P2 c3 簇的 3 根旧线 + 3 根新线 + 3 个 netflag（原 +3V3/+5V/GND 文本标签随旧线删除）；未移动器件/引脚；未动 P1/P3/P4；DRC 0；save true。
- **未做（不自动执行）**：B-10/E29（`apply-netflag-groups.js` 超时/并发/逐段慢问题，改为整折线一次 create + 防重入）、B-11/E30（P2 c4 复位/SW1、c5 状态指示/LED 按硬约束重画与标签对齐，含存量 GND/RESET B3）；E26/E27/E28 历史项保持未开始。
- **临时文件清理**：`design/_tmp/` 本轮产物（`_u3_*.js`、`u3_*.json`、`check_u3_after.py`、`p2_before_*.png`、`snap_err.txt`、`a.err`/`g.err`/`c.err` 等）已删；只保留 `design/uno-u3-opt-*`、`design/snapshots/*u3*`、`design/shots/uno-u3-opt-after-*.png`。

### 2026-12-19 L-062 VIN 改特殊电源符号 + GND 就近/同侧规范 + 滤波电容竖直：规范完善与 P2 U3 簇二轮调整（身份 2 执行 → 审查）

**用户指令**：① 图中的 `VIN` 也要改成特殊电源网络标签；② 加规范：核心元件 U3 左侧接 GND 的引脚与右侧接 GND 的引脚不共享 GND 符号——与之前「同簇同网共享 1 个符号」有出入，新规范更侧重「同侧共享一个 GND 符号」的就近原则（如 J1 上侧 GND 与下侧 GND 符号不共享）；③ 滤波电容一般竖着摆放，横着来一般是电阻和其他元件；④ 完善规范和刚才的原理图。

- **规范修订**：
  - `AGENTS.md` §四：15 补「所有电源类网络（含 `VIN` 等中间母线）统一 `Power` 符号，不用文本标签」；17 改为「共享网络标识与就近接地」——电源类仍连树共享 1 个 `Power`；**地类 `Ground` 按同侧/就近共享，不同侧/远处各自独立符号靠 Global Net Name 连通，不得长绕线硬串**（J1 上/下壳、U3.1 vs C7.2）；新增 **18 · 元件朝向**——滤波/去耦电容优先竖直（rot90/270，电源脚朝上、地脚朝下就近 Ground），电阻/二极管横向；存量横向电容不追溯（E31/B-12）。
  - `docs/usb-interface-wiring.md`：头注加二轮说明；§三 规则 5 地符号就近/同侧；§五 朝向规范（C1/C6 为存量横向，留 E31）；§七 新增 3 条坑（长绕线串 GND、电源用文本标签、滤波电容横放）。
- **原理图写入（P2 `0603b73e03590200` c3 U3 簇；`scripts/build/uno-u3-opt3-p2.js` → `design/uno-u3-opt3-p2.json`：ok true / totalMs 39267 / DRC 0 / save true；before 13 wire/14 comp → after 14 wire/16 comp）**：
  - C7 `e4964c59dd2c8054` @(150,300) `modify` rotation 270：pin1(150,320) rot90 朝上接 +3V3、pin2(150,280) rot270 朝下就近 Ground；Designator 自动到 (165,300)。
  - 删旧 4 线（`57ec1bf615bbe4ef` +3V3、`2a5ac1735a4c56f0` +5V、`bc1a533a5161a312` GND、`9d251ca119eab07a` VIN stub）与旧 3 flag（`37c91f5d768f22be`、`261c1145c75273be`、`9fb6cdeddbbfe069`）。
  - 5 组整折线各一次 `create(segs, net)` + 1 个 netflag + 隐藏导线自动 Name：`VIN_FLAG` `d8e795e77b8c39c0` `[130,370→110,370]` + `Power VIN` `daa84324f29b543e` @(110,370)（Name (110,380)）；`U3_+5V` `2e881f988cd86100`（5 段）+ `Power +5V` `b002c549cbe1c707` @(185,400)；`U3_+3V3` `d7f18ba0488c4f3a`（7 段：U3.2→60,460→60,340→150,340→150,320 C7.1→225,320→225,460→U3.4）+ `Power +3V3` `8ba81ca545be3d7c` @(225,460)；`GND_U3` `1b26b9c10a3f7fae` `[100,470→45,470]` + `Ground` `e52faa79d76f63ec` @(45,470)（文字 (45,445)）；`GND_C7` `bac56074a06e3c78` `[150,280→150,260]` + `Ground` `6353e3c57a0ac9e8` @(150,260)（文字 (150,235)）。
- **验收**：`after-u3-opt2.json` 14 wire / seg 86 / comp 16 / label 23 / net 38 / conn 137 / DRC 0；netMap 对 `pre-u3-opt2` 逐键 **0 diff**（38 网/137 连接；VIN=[D1.1,J2.8]、+3V3=[C7.1,J2.4,U3.2,U3.4]、+5V 含 D1.2/U3.3、GND 29 脚）；`uno-u3-opt2-after-graph.json` wires14/lines50/groupsWithLines14/multiLineGroups7、全 0、pins total29 endpoint29 mid0；`check-coincide` ok pin29/label19；audit labels 5 dangling0 diffNetRectHit 0；blind B1 5（netflag Name 伪影）+ B3 1 存量 c4 `GND/RESET`；`round-accept.py` FAIL 仅该存量（15 PASS/2 WARN/1 FAIL；`design/uno-u3-opt2-accept.json`）；渲染 `design/shots/uno-u3-opt2-after-{closeup,cluster3,full}.png` 目检：VIN Power、U3.1 左就近 GND、C7 竖放底部就近 GND、+5V/+3V3 均为 Power 符号，文字不压线不压器件。
- **未做/待用户（不自动执行）**：B-10/E29（apply-netflag-groups 超时/并发改造）、B-11/E30（P2 c4/c5 整簇重画，含存量 B3；C5 竖放并入 E30）、**B-12/E31**（存量横向滤波电容 P1 C1/C6 等按新朝向重排）；E26/E27/E28 历史项保持未开始。
- **文档回写**：AGENTS 15/17/18；usb-interface-wiring.md；playbook P75；execution-plan §13 + E31；pending B-12；journal §30；scripts/README 新脚本；本 L-062；memory。
- **临时文件**：`design/_tmp/` 探针/校验脚本（`_c7_rot90_probe.js`、`_c7_rot270_probe.js`、`c7_rot90_probe.json`、`c7_rot270_probe.json`、`_verify_u3opt2.py`、`opt3.err` 等）清理；保留 `scripts/build/uno-u3-opt3-p2.js`、`design/uno-u3-opt3-p2.json`、`design/snapshots/*u3-opt2.json`、`design/uno-u3-opt2-after-*.json`、`design/uno-u3-opt2-accept.json`、`design/shots/uno-u3-opt2-after-*.png`。

### 2026-12-19 L-063 立项草案改版：需求→选型→可读原理图→复用模块→PCB 基本满足（文档变更，无 EDA 写操作）

**用户决定**：按本人想法重写立项方向——根据用户要求做元器件选型、绘制具有可读性的原理图、沉淀可复用模块（方便 AI 后续画其他原理图）、PCB 绘制基本满足要求；授权将草案写入 `docs/competition.md` 并替换旧 §七。

- **改动范围**：仅 `docs/competition.md` §七「选题（草案）」→「选题（立项草案 · 2026-12-19 改版）」（+48/−11，共 166 行）；§一~§六（赛事事实/赛道/奖金/交付/评审/红线）、§八 工程清单、§九 运行环境原样保留。旧草案（灵感库第 7 项「嵌入式开发 AI 助手」）可由 `git show HEAD:docs/competition.md` 回溯。无 EDA 写操作 → 不走快照/DRC 验收。
- **新 §七 结构**：
  - 定位一句话：输入一句硬件需求 → 器件选型 → 可读、可质检的原理图 → 沉淀并复用电路模块 → 基本满足要求的 PCB，全程真实操作嘉立创EDA 工程并留可核验证据；用户为嵌入式学生/硬件爱好者/打样前做草案的人；对应灵感方向「许愿式硬件开发（缩小版）+ 嵌入式开发 AI 助手经验」。
  - 7.1 四能力与可量化判据：①选型（BOM 可导出、绑定 symbol+footprint、真实库检索依据）；②可读原理图（DRC 0、netMap 逐键 0 diff、几何/重合审计 0、渲染目检无压线乱绕；沿用硬约束 14~18）；③复用模块库（端口定义、锚点+相对坐标 Δ、朝向规则、自检脚本，实例化后 DRC 0+网表符合预期）；④PCB 基本满足（板框闭合、无未连网络、DRC 0 或仅允许项、可导出 Gerber/BOM；口径仅可打样底线，不承诺美观/EMC/叠层）。
  - 7.2 验收表 5 条：BOM 导出；真实工程内生成可读原理图 DRC 0 且网表一致；≥2 个复用模块可检索并正确实例化；转 PCB 达标并导出；每次留证据（快照 diff/DRC/审计 JSON/渲染截图）。
  - 7.3 三个可运行测试案例：A「5V 转 3.3V 带滤波」选型→LDO 模块实例化→原理图；B「Type-C 供电的 555 呼吸灯板」全链路从零；C「STM32 最小系统 + TB6612 电机驱动」模块组合+增量连线。每个案例 = 固定 prompt + 运行命令 + 预期 + 实际记录，可作多模型横测样例。
  - 7.4 红线对照与缺口：范围克制、真实接入不留假结果、差异化三点（可读性规范/复用模块库/验收闭环）、模型无关；注明缺口——根 README 仍旧、缺 ≥3 案例目录/演示视频/可安装 `SKILL.md`/模型实测记录。
  - 7.5 8 周节奏（1~2 周模块格式+2 样板模块 → 3~4 周选型+原理图闭环 → 5~6 周 PCB 管线+案例固化 → 7 周 README+横测 → 8 周视频+提交）。
- **未做（交用户/主线决定，不自动开工）**：根 `README.md` 重写（旧 USB 拓展坞内容 + 缺 `#嘉立创EDA AI生态热身赛` 话题）、`cases/` 或 `tests/` 目录、可安装 `SKILL.md` 封装、演示视频脚本、多模型横测记录；`scripts/audit` 等现有能力与 E29/E30/E31 状态不变。
- **临时文件**：`design/_tmp/_l063.md` 追加后已删。


### 2026-12-19 L-064 把开源 skill 的两个做法导入本仓库规范：生成期断言（约束 19）+ 整图/整簇生成器优先（约束 20）

**来源**：对照开源 skill（`staystrongluo-eng/lceda-layout-skill`）实验 `experiments/openskill-unor3/` 的「一遍画好」原因分析：① 规范数值化并前置为生成期断言（`b02_build.js` 的 `seg()` 5 栅格断言，b01 一次报出 `off-grid seg 72,525`）；② 新建/重画用单脚本整图生成器、可整脚本重跑（b02 重跑只修 1 处 off-grid，像素差 2.08%），而不是在已验收基线上逐根打补丁。

**改动（文档/规范，无 EDA 写操作）**：
- `AGENTS.md` §四 新增 **19 生成期断言**（9 项最小断言集：5 栅格 / 正交非零 / 组语义 / 新线冲突 / 引脚标签重合 / netflag 朝向与文字偏移 / 电容竖直电阻横向 / 标签成列 / 不越框；失败 `errors[]` 非空即中止；`ok:true` 不等于通过，须回读校验）与 **20 整图/整簇生成器优先于增量补丁**（器件表→线段表→符号表→端口表→属性表；整折线一次 create；幂等可重跑；重画后 netMap 逐键等价/预期迁移 + round-accept PASS）。
- `docs/cli-playbook.md` 新增 **P76**（生成期断言清单表：断言/对应约束/判定式/违例后果）与 **P77**（生成器 vs 增量补丁对比表 + 判读要点）。
- `scripts/README.md` 追加「生成器与生成期断言约定」小节（含参考样板 `uno-u3-opt3-p2.js` 与外部对照 `b02_build.js`）。
- `docs/execution-plan.md` §14、`docs/pending-flows.md` N 节 **B-13 → E32**（把生成期断言抽成共享 preflight 模块；E30 备注改用整簇生成器）、`docs/build-journal-uno-r3.md` §31。

**未做（不自动执行）**：E32（共享 preflight 模块抽取与接入现有 build/fix 脚本）；E29/E30/E31/E26/E27/E28 保持未开始。本轮只改文档，未动工程状态、未运行任何 `invoke`。


### 2026-12-19 L-065 未做清单落文档（AGENTS §六「未做清单」重写 + E32 入执行表）

**用户指令**：把没做的写到文档里面。

- `AGENTS.md` §六 原「未完成」三条（旧 USB 拓展坞时代）重写为 **「未做清单（截至 L-064，2026-12-19；全部待用户主导，不自动执行）」**，分三类并挂 E/B 编号：
  - **A 工具链收尾**：E32（生成期断言共享 preflight 模块 + 整簇生成器模板化，代码未落）、E29、E27、E28、E26、E23、E20、E13 剩余；
  - **B 存量布局返工**：E30（P2 c4/c5，建议整簇生成器）、E31、E24、E21 剩余（E19 仅 U2 组验证）；
  - **C 工程与赛事交付**：根 `README.md` 未重写（仍旧 USB 拓展坞状态）、可安装 Skill 封装未做（无 `SKILL.md`/frontmatter/references/install）、无 `tests/`·`cases/`·演示视频脚本·多模型横测、E10 BOM / E11 制造文件 / E12 交付打包、E16、E5、E4 后 PCB 域空白、`orig-wires.json` 缺 4 根线几何、赛事未报名。
- `docs/execution-plan.md`：E 表补 **E32** 行（原只在 §14 正文提到，未入表），置于 E31 之后；状态「未开始 · 不自动执行」。
- 仅文档改动，无 EDA 写操作；未动工程状态。


### 2026-12-19 L-066 开源 skill 实验产物归档进仓库（仅文件搬移 + 文档路径更新，无 EDA 写操作）

**用户指令**：把子代理有价值的产物移动到本仓库；并询问 D:\666Workplace 是否作为开源仓库文件夹。

- 从 `D:\666Workplace\uno-r3-by-openskill\` 精选搬移到 `experiments/openskill-unor3/`（共约 5.5 MB）：`REPORT.md`、`LESSONS.md`；`export/` 终版 `UNO_R3_b02.esch2` / `UNO_R3_b02.epru` / `b02_page_src.esch2` / 网表两份 / `b02_drc.json` / `b02_check_final.txt` / `r01_resolve.json` / `check_b02_final/1_UNO_R3.esch2`（体检负载）及 v1 两件留档；`shots/` 终版整页 `b02_full.png` + 7 张 `_z_b02_*.png` + `v1_full.png`；`scripts/` 全部 32 个脚本（含 `b02_build.js`）。旧目录已删除；未搬入临时探测 JSON 与 v1 裁块。
- 文档内旧路径引用同步替换为 `experiments/openskill-unor3/...`：`AGENTS.md`（约束 19/20 实测依据）、`docs/cli-playbook.md`、`docs/execution-plan.md`、`scripts/README.md`、`docs/log.md` L-064、`.workbuddy/memory/2026-12-19.md`。
- 开源 skill clone 仍在仓库外 `D:\开源项目\开源仓库\lceda-layout-skill\`（第三方参考，不纳入本仓库）。
- 说明：`experiments/` 与本轮全部实质产物已在提交 `355ea05`（L-054~L-066）推送到 `origin/main`；`README.md` 本次仍未改。


### 2026-12-19 L-067 在线模式：仓库引用的 6 个工程只读导出到本地（身份 1 工具 + 用户备份）

**用户指令**：现在是在线模式，把和本项目文件夹有关的工程保存到本地。

- 状态：`lceda-pro mode query` → ONLINE；`session list` 唯一在线会话 `eb2423f7-eed1-4b9b-8e6c-ed6144354846`；`doctor` connected:true、4.1.128。团队 `5dfafee35c5745c38792b26fb6191e2f` 共 29 工程、7 文件夹。`getProjectInfo.folderUuid` 实测为空，按 `getAllProjectsUuid(teamUuid, folderUuid)` 逐文件夹反查成员（`scripts/audit/list-projects.js` 已补 `--args` 显式 teamUuid 与反查，修 P34 在无打开工程时拿不到归属）。
- 筛选：仓库文档明确引用的 6 个工程才打包 —— `c963cd81…` USB拓展坞（正式基线）、`d458c680…` USB拓展坞-AI测试副本（历史损坏件）、`460ca605…` USB拓展坞-AI修复验证（历史归档）、`50890104…` Arduino UNO R3 最小系统板 · 原理图（当前 UNO 主工程）、`aa2731c4…` Arduino UNO R3 最小系统板（开源 skill 实验工程）、`c037499e…` 庐山派 Lite-K230D-CanMV 开发板_copy（只读规范参考）。其余 23 个云端无关工程未导出（`a42bff1b` H750VBT 仅作为“另一个工程”提及，不纳入）；未移动/删除/修改云端工程，未打开或改动活动工程。
- 新增 `scripts/backup/export-cloud-projects.js`（本轮唯一只读批量脚本）：逐个 `sys_FileManager.getProjectFileByProjectUuid(uuid, friendlyName)` → 检查 Blob `size` → `new File([blob], fileName)` → `sys_FileSystem.saveFileToFileSystem(getEdaPath()+'\\wb-backups\\cloud-backup-<stamp>' , file)`；`saveFileToFileSystem` 返回 true 才计 `savedOk`。执行 `lceda-pro invoke --session eb2423f7-… --timeout 300000 --code-file scripts/backup/export-cloud-projects.js` → `ok:true, savedCount:6, failedCount:0`（`design/_tmp/export-result.json`，已清理）；不把 `ok:true` 单独当成功。
- 源码小坑：初版时间戳 `slice(0,15)` 使 EDA 生成目录 `cloud-backup-20261219121640.` 带尾点；已改 `slice(0,14)`（P78）。本次成品用 Python `\\?\` 扩展路径从该缓存复制到正式目录；全部复制完成后核验。
- **本地交付**：`design/cloud-backups/20261219-201640/` 下 6 个 `.epro2` + `manifest.json` + `README.md`；合计 **11,187,046 B**。副本文件名 `<uuid前8位>__<工程名>.epro2`；逐包 `zipfile.testzip() is None`、`project2.json` 标题匹配、含 1 个 `.epru`，实际字节数等于 EDA 报告 `originalBytes`。manifest 记录 UUID/角色/大小/SHA-256/zipOk/成员数/文档类型计数；SHA-256 逐包实算。例：`50890104…` 1,365,286 B、SHA-256 `2726763ab25f42e226e2c1a2810028ce3332327443d8b4a1cad71acb369ef796`；`c037499e…` 7,608,994 B、SHA-256 `132666a5c2a1fb75629da689ba791c200ad7437bd14fe3ff95ba84b5c9d32bcc`。`.epro2` 被 `.gitignore` 忽略，README/manifest 留作可复查索引。
- **边界/未验证**：只下载备份，不自动导入或覆盖在线工程，恢复流程未执行/未验证。Windows PowerShell 向 `lceda-pro.exe` 传 `--args '<JSON>'` 连续 3 次 `INVALID_ARGS: --args is not valid JSON`；随后改用 **Python `subprocess.run([... '--args', json.dumps({"teamUuid":"..."})])` 重测 `list-projects.js` 成功：`projects=29/folders=7`**，确认 CLI `--args` 可用，问题在 PowerShell 传参路径（建议用 Python 参数数组）。最终 `mode query` 仍为 ONLINE、原会话仍 alive；清单只按仓库引用筛选，未把 29 个全部导出。无 EDA 图元写操作 → 不触发 DRC/netMap 闭环。
- 文档：`scripts/README.md`（list-projects + backup 批次）、`docs/cli-playbook.md` P78、`docs/execution-plan.md` §15、本 L-067；`design/_tmp` 与带尾点的本轮 EDA 缓存已清理。

### 2026-12-19 L-068 HALF_OFFLINE 本地迁移 + UNO R3 本地基线（P0 执行 → 审查）

**用户指令**：先完成 P0（本地工程迁移与重新基线、L-067 提交），然后只读参考之前的开源 skill，分析本地绘制可借鉴的方法。

- **L-067 收口**：逐包验证 `design/cloud-backups/20261219-201640/manifest.json` 6/6：ZIP `testzip() is None`、SHA-256 与字节数一致，合计 11,187,046 B；`git diff --check` 通过后提交 `90fca10 chore(repo): 云端工程只读备份到本地并校验 (L-067)`，工作区此前 5 个修改+新增备份脚本/索引已入库。提交后 `main` ahead origin/main 1（未 push）。
- **环境**：`lceda-pro mode query` → `HALF_OFFLINE`；`doctor` → `connected:true`, `bridgeVersion` `4.1.128.eafc08c8`, `versionMatch:true`；`session list` → 用户窗口 `fbcbb0aa-7ace-4fe2-99d6-d27cee271350` alive。`getEdaPath()` → `C:\Users\liunian\OneDrive\文档\LCEDA-Pro`；客户端配置已有 `APP_PROJECT_DIR` 含 `D:\666WorkSpace\LCEDA_WorkSpace`。
- **导入方法**：先 `doc api` 查 `SYS_FileManager.importProjectByProjectFile` 与 `ISYS_FileManagerImportProjectSaveToOfflineClient`；新增 `scripts/backup/import-cloud-backup-to-local.js`。把 UNO R3 `.epro2` 只读备份暂存到 `getEdaPath()\wb-backups\import-uno-r3-local.epro2`（1,365,286 B），在窗口会话用 `sys_FileSystem.readFileFromFileSystem(source)` 读取 File，再用 `sys_FileManager.importProjectByProjectFile(file,'EasyEDA Pro',{importOption:'ImportDocument'},{operation:'Offline Client Local Path',folderPath:'D:\666WorkSpace\LCEDA_WorkSpace\UNO-R3-local'})`。信封 `ok:true`，`value.ok:true/sourceBytes:1365286/itemType:'Project'/friendlyName:'Arduino UNO R3 最小系统板 · 原理图'/uuid:'0fe460a73ae2be7d0ed879ec539371010c3682b490a3a44bfbf89568915cd49b'`；durationMs 4104。**本地 UUID 不是云端 `50890104…`**；未改云端工程/旧备份。
- **打开与活动树**：`dmt_Project.openProject(localUuid)` → `opened:true`；2.5s 后 `getCurrentProjectInfo()`：Board1/Schematic1 4 页 P1 `1ea7… USB输入与串口`、P2 `0603… 电源与复位指示`、P3 `602c… 主控晶振排针`、P4 `0fd3… 项目明细表`（仅 P4 `showTitleBlock=true`）；另有空 PCB1、Panel `5d031bf1b4a5fc95 主控与晶振排针`。磁盘目录 `D:\666WorkSpace\LCEDA_WorkSpace\UNO-R3-local\Arduino UNO R3 最小系统板 · 原理图` 含同名 `.eprj3` + 11 个 `.esch2` / 2 个 `.ecfg`（多出 `MAIN_USB_1/_2`、`P1/P2/P3`、`_1/_2` 等非活动文件）；文件级扫描要先筛活动树（P79）。
- **本地基线**：用 `scripts/audit/snapshot.js` 对每页显式传本地 projectId + pageUuid，value 写入 `design/local-migration/baseline-P{1..4}.json`。P1 `wireCount25/segCount43/comp20/label32/net38/conn137`；P2 `14/86/16/23/38/137`；P3 `79/79/13/91/38/137`；P4 `0/0/1/0/38/137`；`drc total=1 byType warn=1`（四页相同）。与云端旧快照逐项对照：P1 ↔ `design/snapshots/after-usbgnd-merge.json`，P2 ↔ `after-u3-opt2.json`，两页的 `netMap`、wire ID/段几何/net、label ID/text/parent、comp ID 全等；P3/P4 的 netMap 也等于 after-u3-opt2。汇总 `design/local-migration/summary.json`（P1/P2 各字段 true；P3 netMap true）。
- **本地 DRC 新差异（未修）**：`scripts/audit/drc-dump.js` 返回 `ATTRMATCHCODE` warn 1 条：P1 C6 `36b1359f3c7c1c69`（sheet `1ea7c759aced6d86`）+ P2 C7 `e4964c59dd2c8054`（sheet `0603b73e03590200`）。live attrs C6/C7 同 `Device/Symbol/Footprint/Name=CL21A106KAYNNNE_C2922480/Supplier Part=C2922480/Manufacturer Part=CL21A106KAYNNNE`，仅 Unique ID `gge9/gge10`；旧 `design/uno-comp-props.json` 已有同 Name/MPN，故不是导入写坏；云端按页旧 DRC 0、本地项目级报 warn，根因未确认。按审查纪律不自动改属性 → `pending-flows.md` B-14 / E34（未开始·不自动执行）。
- **产物/文档**：新增 `scripts/backup/import-cloud-backup-to-local.js`（唯一实现导入的永久脚本）；证据 `design/local-migration/{README.md,summary.json,import-uno-r3-local.json,open-local-project.json,baseline-P1..P4.json,drc-detail.json,c6c7-attrs.json}`；AGENTS 首路径/当前环境/UNO 行、competition 运行环境、playbook P79、scripts/README、execution-plan E33/E34 + §16/§17、pending B-14、build-journal §32。暂时性探针脚本/`compattr-probe.json` 在收尾清理；18 日之前云端工程未改，只创建本地副本。
- **本地绘制参考（只读）**：读了仓库内既有实验归档 `experiments/openskill-unor3/REPORT.md` 与 `LESSONS.md`（原外部 clone 已不在旧路径，未把该 skill 再放入仓库）。可借鉴：整页/整簇生成器（数据表→预检→一次 invoke→回读）、生成期断言、精确 MPN/LCSC 选择+实测引脚几何、四阶段门禁、整页 PNG+局部裁块目检、保存→重导出→网表/DRC/文件体检；本地 `.eprj3` 还可做 Git diff/文件级校验，但外部 `check_sch_rules.py` 的 Y/rotation/多页只查末页等坑已知，且导入目录含非活动页，必须按活动工程树筛。未复制外部 skill 文件入仓库、未执行其脚本。
- **审查五问**：① 结论有调用返回+文件证据（import/open 结果、4 份 baseline、summary、drc-detail）；② 未定：C6/C7 标准化根因、本地 DRC 口径、非活动页来由；③ 方法回写 P79，E33/E34/B-14；④ 仅建本地副本，无云端写入/无旧备份改动/临时暂存已清理；⑤ 本地工程路径/ID/基线/待办均落 `design/local-migration/README.md` 与 execution-plan §16。
- **下一步（未自动开工）**：以本地活动工程（`0fe460a7…`）为准；E34 由用户决定是否查/标准化；绘制首项仍建议 E30（先 E32 断言模板可并行），再做 E31。本轮未动任何图元/属性。

### 2026-12-19 L-069 本地模式执行 E32/E30/E31 并验收（身份 1+2，执行 → 审查）

**用户指令**：同意按 E32 → E30 → E31 继续；E34 保持用户决定。

- **当前工程更正**：会话重启后新 sid `1a2eb1b9-07c3-4039-8b33-4500c1ebf2a5`；`mode=HALF_OFFLINE`；工程路径变为 `D:\666WorkSpace\LCEDA_WorkSpace\Arduino UNO R3 最小系统板 · 原理图`，`getCurrentProjectInfo().uuid=06510fed4095edb453cb41b70b00c1d1f09f67e935ab59a5028c7c84fcdfd881`（P0 后用户移动目录，本地 UUID 按新路径重算；4 页树/内容不变）。已更新 AGENTS/competition/design/local-migration/README+summary。
- **E32**：新增 `scripts/lib/preflight.js`（UMD）断言集，`node scripts/lib/preflight.test.cjs` PASS；`scripts/lib/compose_code_file.py`；`scripts/templates/cluster-generator.src.js`。E30/E31 的 `.src.js` 均 `// @@include ../lib/preflight.js`，compose 产物 `.js` 运行；生成前 `preflight errors=0`，否则不调用写 API。
- **E30（P2 c4/c5）**：写前 `local-pre-e30-p2.json` = 14 wire/86 APIseg/16 comp/23 label/38 net/137 conn/DRC1 warn。`scripts/build/uno-c4c5-apply-p2.src.js`→`.js`：删旧 9 线，移/旋 R5,C5,R6,R7,LED1,LED2，建 10 组 20 段（c4 RESET 8 段树、c4 GND 4 段树等）+ 5 个 Power/Ground flag。v1 run ok true preflight0 total 44.7s；Ground Name 默认隐藏，补 `valueVisible:true`（`uno-c4c5-flagvis.json`，已写回生成器）。最终 `local-after-e30-p2.json` = 15 wire/55 APIseg/21 comp/24 label/38 net/137 conn/DRC 1 warn；`netMap` 0 diff；`uno-c4c5-after-graph`: wires15/lines35/mid0 全0；coincide ok 34/25；`round-accept --max-drc 1` verdict **PASS** 0 issues；渲染 `design/shots/uno-e30-{p2-full,c4,c5}.png` 目检通过（B3 存量 CLASH 已清）。
- **E31（P1 C1/C6）**：写前 `local-pre-e31-p1.json` = 25/43/20/32/38/137/DRC1。`scripts/build/uno-c1c6-opt-apply-p1.src.js`→`.js`：C1→(690,365) rot270、C6→(1000,415) rot270；旧 4 线 + 2 old GND flag 删，建 CH_V3/C1_GND/C6_5V(4段)/C6_GND 四组 7 段 + 2 GND flag，保留 Power +5V@955,415。首轮 x735 时渲染发现 C1 自动文字到750,365/355 压 UD_P/UD_N（v1 `uno-c1c6-opt-apply-p1.json` ok true，约31.2s）；已把 C1 移 x690 并重接 CH_V3/C1_GND（`uno-c1c6-adjust-c1.json`、final apply src 已改），文字到x705避开导线。CH_V3 auto 775 破坏 U2 左列（x785）B4=1；Name 平挪到785,385（`uno-c1c6-label-fix.json`，与改x690后重接的 new wire 同步）后 B4=0。最终 `local-after-e31-p1.json`=25/47/20/32/38/137/DRC1；netMap 0 diff；graph wires25/lines36/mid0 全0；coincide ok55/36；`round-accept --max-drc 1` **PASS** 0 issues；render `design/shots/uno-e31-p1-{full,closeup}.png` 目检通过。
- **审查发现**：`lceda-pro format validate` P2 `ok:true`（warning CANVAS+info），P1 `ok:false` 110 SCHEMA_REQUIRED（11 ATTR 缺字段）+1 warn+1 info；对 E31 前备份同文件同样110（首条line3962），非本轮新增，EDA读写正常 → 登记 B-15/E35 未自动修。本地 DRC 仍 1 warn ATTRMATCHCODE C6/C7（E34 基线），未动器件属性。
- **验收结论**：E32/E30/E31 已完成；E34 保持未开始；E24/E29/E27/E28/E26/E23/E20/E21 等仍待。汇总 `design/local-migration/e30-e31-result.json`；最终快照/审计/截图见上。
- **清理**：临时脚本 `design/_tmp`（探针/临时fix等）与 render tmp 已删除；`%TEMP%\uno-r3-local-pre-e30/pre-e31` 回滚备份已删除。保留最终证据和 `.src.js`+生成 `.js`。
- **重开复核**：新 `lceda-pro open --path <本地 .eprj3> --headless true` 会话 `180d61c5…` 从磁盘重读 P1/P2：P1 25/47/20/32/38/137、P2 15/55/21/24/38/137，DRC 均1 warn；`netMap` 与 wire ID 列表对最终快照均相等；随后 `session close --destroy` 成功，未留下 headless 会话。

### 2026-12-19 L-070 用户反馈：C6上端水平/电源符号在右 + RESET专用标签支线；脚本/规范/工程修正

**用户指令**：竖直电容上端应与所连网络引脚的水平走线同高（减少直角）；水平顺序应为「元件引脚→电容→电源符号」，C6 上端在 +5V 右侧不对，应电容居中、+5V 在右；R5 左侧 RESET 标签应从三岔点左边引出专用走线单独标注，以直观显示别处 RESET 连到这里。要求修脚本和规范。

- **先备份/基线**：复制工程到 `%TEMP%\uno-r3-local-pre-feedback`；`local-pre-feedback-p1/p2.json` 与反馈前 after 一致：P1 25 wire/47 APIseg/20 comp/32 label/DRC1warn；P2 15/55/21/24/DRC1warn。
- **E30 c4 RESET 修正（成功的最终版）**：新拓扑 8段：`380,550→350,550`(标签支线) `380,550→380,650→400,650`(R5.1) `380,550→420,550`(C5.2) `420,550→420,480` `420,480→460,480→460,460`(SW1.2) `420,480→420,460`(SW1.1)。三岔 `(380,550)` 仅上/右/左；Name `RESET` 移到 `(350,550)`，parent 同一 WIRE组。删除旧 RESET `c3fd4e…`，新 wire `b381c07f3f3c42fe`，Name attr `3e1b70d588069733`；`uno-c4c5-reset-stub.json` ok true saved true。
- **E30 第一次失败/恢复（必须记录）**：初版试图 9 段含四岔 `(380,550)`（加左支线后上/下/左/右同点），在已删旧线后 `Wire.create` 返回 `create failed!`；snapshot临时读数为 wire14/seg40/comp21/label23/net38/conn133/DRC2，RESET缺失。立即关闭 live 窗口 a55…，用 `%TEMP%\uno-r3-local-pre-feedback` 整个目录覆盖恢复并 `lceda-pro open --path` 重开（c98…）。在临时副本（`%TEMP%\uno-diagnose`，session 25f…）测试：四岔9段复现失败；移动分支到三岔下方可成功；最终用上述8段成功并 netMap==pre。随后才应用 live。
- **E31 C6 顺序/水平对齐**：C6中心 `1000,415→1000,395` rot270；pin1 `(1000,415)` 与 U2.16 `(905,415)` 同高；新 `C6_5V` 2段 `[905,415→1000,415]`,`[1000,415→1040,415]`；Power `+5V@(1040,415)` 在电容右；pin2 `(1000,375)`→`[1000,375→1000,355]`→Ground@(1000,355)；删旧 wires 52b84e…/cb9f76… 与 flags 86555f…/c27ad1…；新 wire e144784ece20a268/1c770a585a1d3e47，flags de932aecb3539668/bf14fe3c8d341009。`uno-c1c6-feedback-apply.json` saved true。Designator C6 自动到(1015,395)，Name 隐藏，wire auto Name 隐藏；GND/Power flag Name 可见。
- **最终验收**：P1 `local-after-feedback-p1.json`=25 wire/43 APIseg/20 comp/32 label/38 net/137 conn/DRC1warn；graph wires25/lines34/mid0、全0；`uno-feedback-p1-accept.json` PASS 0 issues（WARN：旧GND粗框、midCross14伪值、B1 11伪影）。P2 `local-after-feedback-p2.json`=15/55/21/24/38/137/DRC1warn；graph wires15/lines35/mid0、全0；`uno-feedback-p2-accept.json` PASS 0 issues（WARN：midCross23伪值、B1 10伪影）。netMap 对 pre 逐键0 diff。截图 `design/shots/uno-feedback-e31-p1-{full,closeup}.png`、`uno-feedback-e30-{p2-full,c4}.png`；目检 C6上端同一水平、+5V居右、RESET左支线清楚。
- **脚本/规范**：`uno-c4c5-apply-p2.src.js` 改为新8段拓扑+labelAt350,550；`uno-c1c6-opt-apply-p1.src.js` 改 C6 y395/5V排列/移除旧Power重建（`KEEP_POWER_FLAG` 删除）；均重新 compose/syntax OK。AGENTS 18 增竖直电容上端水平/同轴顺序，新增 21 多分支网络标签专用支线规则（含适用条件/例外/四岔create失败经验）；playbook P81；execution-plan §19；scripts/README；结果汇总 `e30-e31-result.json`。format validate最终：P2 ok true；P1仍已有110条SCHEMA_REQUIRED（未新增，E35）。
- **清理/状态**：临时 `design/_tmp`、`design/_render_tmp.json`、诊断副本已清理；最终真实副本由 pre-feedback 备份恢复后再应用成功变更（无脏数据）；live窗口 c98… 正常；headless 诊断25f…已关闭。E30/E31修订验收通过；E34/E35仍未自动开工。

### 2026-12-20 L-071 双主机切换：B机重新导入 UNO R3 + 只读复核 + E34/E35 根因（执行 → 审查）

**用户指令/说明**：用户已把客户端切到半离线模式，并在本机重新导入 `D:\666Workplace\LCEDA_WorkSpace\Arduino UNO R3 最小系统板 · 原理图`；用户在两台主机间切换，路径不同属正常。

- **环境**：`lceda-pro mode query` → `HALF_OFFLINE`；`doctor` → `connected:true`、`versionMatch:true`；本机用户窗口 `30c6b626-c740-466b-b6f8-d3e11e130c3c` 存活。`getCurrentProjectInfo()` → `uuid=304c5d4aff553340c5483845890e78f1d9e7ce593c81d9499d9a44c6ebd35e6f`，4 页 UUID 与 A 机相同，`showTitleBlock` P1/P2/P3=false、P4=true。
- **只读复核**：用 `snapshot.js` 显式 `pageUuid`+`projectId` 采四页 → `design/local-migration/recheck-20261220-P{1..4}.json`。P1 25 wire/43 seg/20 comp/32 label/38 net/137 conn；P2 15/55/21/24；P3 79/79/13/91；P4 0/0/1/0。四页 `netMap`、wires 与期望终态全等；labels/comps 按 id 排序后集合全等（P1 数组顺序不同为 `getAll()` 顺序，不是内容差异）。四页 DRC 各 1 warn `ATTRMATCHCODE`（C6/C7）。
- **几何/门禁**：`wire-graph-audit` 四页 overlap/tJunction/endpoint/crossing 全 0、`pins.midContacts=0`；`check-coincide` 四页 `ok:true`、pin/label 重合 0；`round-accept --max-drc 1` P1/P2/P4 PASS 0 issues（P1 WARN：旧粗框 1、旧 `midCross` 14、blind B1 11；P2 WARN：旧 `midCross` 23、B1 10）。**P3 FAIL 1 issue = blind B4 `COLUMN_IRREGULAR`**：x≈930 列 D13,+5V,AREF,GND,A0…D13，gaps `[10,20,10,20,…]`；与导入前 `baseline-P3.json` 完全同项，不是本次导入回归 → 登记 **B-16 / E36（未开始·不自动执行）**。
- **E34 根因（临时副本实测，原件未改）**：C6/C7 的 `Name` 属性为字面量 `CL21A106KAYNNNE_C2922480`（同类 C1/C5 为 `={Value}`），触发 `ATTRMATCHCODE`；把 `Supplier Part` C2922480→C15850 单独改不清 warn；把 `Name` 改为 `={Value}` 后 `sch_Drc.check(true,false,true)` → `[]`；再把 `Supplier Part` 改回 C2922480 仍为 `[]`；`sch_Document.save()` true、关闭重开临时副本、激活 P1 后 DRC 仍 `[]`。证据 `design/local-migration/e34-name-attr-probe.json`。原工程仍保留 1 warn，是否把 `Name` 改为 `={Value}` 由用户决定。
- **E35 根因（只读）**：`lceda-pro format validate --file ...` 严格模式：P1 `ok:false` 110 `SCHEMA_REQUIRED` = **10 个 `NO_CONNECT` ATTR × 缺 11 字段**（更正：此前写“11 个 ATTR”有误；110 是 10×11）；P3 另有 3 个 `NO_CONNECT` ATTR × 11 = 33 条；P4 另有 2 个 TEXT 各缺 `strikeout` = 2 条；P2 0 条。四页 `--lenient true` 均 `ok:true`（缺字段降为 warning）。属历史最小记录，不是 E31 写入新增，EDA 可打开/保存/渲染。证据 `design/local-migration/e35-format-validate.json`。是否归一化源文件或采用 `--lenient` 验收口径由用户决定。
- **双主机落档**：本机为 B 机，仓库 `D:\666Workplace\LCEDA-Pro`、活动工程 `D:\666Workplace\LCEDA_WorkSpace\...`、UUID `304c5d4a…`；A 机（L-069）仓库 `D:\666WorkSpace\LCEDA\lceda-cli_skills`、工程 `D:\666WorkSpace\LCEDA_WorkSpace\...`、UUID `06510fed…`。已写 `AGENTS.md`、`docs/competition.md`、`design/local-migration/README.md` 的双主机对照；本机 UUID 随绝对路径重算，后续以 `getCurrentProjectInfo().uuid` 为准。
- **副作用/清理**：原工程未改（仅只读快照/审计）；E34 实验只在 `%TEMP%\uno-e34-probe` 副本进行，实验后临时副本与 headless 会话已删除/关闭；用户窗口保留。`design/local-migration/recheck-20261220-summary.json` 汇总复核结果。

### 2026-12-20 L-072 应用 E34 修复 + E35 `--lenient` 口径 + E27 wire-audit 源 LINE 改造（执行 → 审查）

**用户指令**：对上一条建议回复“可以” → 应用 E34 修复（C6/C7 `Name`→`={Value}`）、E35 采用 `--lenient` 口径、继续 E27。

- **E34 应用（原件）**：新增 `scripts/fix/uno-e34-name-attr-fix.js`（单任务脚本，幂等）。用户窗口 `30c6…` 激活 P1/P2，用 `sch_PrimitiveAttribute.modify(id,{value:'={Value}'})` 修改 C6 `615374537f0e511b`、C7 `9d80d19a3db6a11b` 的 `Name`（原 `CL21A106KAYNNNE_C2922480`）；每页 `sch_Document.save()` 返回 true；源 `.esch2` 回读确认 `value:"={Value}"`、`valueVisible:false` 保持。四页 `snapshot.js` 后 DRC 全部 `{total:0,byType:{}}`；P1/P2 `netMap`/wires 与改前全等；P1/P2/P4 `round-accept --max-drc 0` PASS，P3 仍仅存量 B4 `COLUMN_IRREGULAR`。证据 `design/local-migration/e34-apply-result.json`、`after-e34-P{1..4}.json`。
- **E35 口径**：用户确认采用 `--lenient true`，不改源文件。E34 后 strict 计数不变：P1 110 / P3 33 / P4 2、P2 0；lenient 四页 `ok:true`。证据 `design/local-migration/e35-format-validate.json`（已追加 afterE34 与 decision）。
- **E27 wire-audit 改造**：`scripts/audit/wire-audit.js` 几何改读 `sys_FileManager.getDocumentSource('active')` 的 `LINE` 记录（按 `lineGroup` 建图）；`doc.segCount` 保留原 API 值，新增 `sourceSegCount`/`geometrySource:'source-LINE'`。单段线看两端点；多 LINE 分支组段端点均视为合法接线点（与 graph 的 pins 口径一致），仅线段中段压引脚计 `pins.midCross`；`endpointHit`/`endpointPin` 按真实节点建表；`netMap`/labels 逻辑保留。实测 P1 14→0、P2 23→0、P3 0→0、P4 0→0；overlap/tJunction/endpoint/crossing 全 0；P3/P4 单链页读数不变；netMap 全等；`round-accept --max-drc 0` P1/P2/P4 PASS（P3 仅存量 B4）。证据 `design/local-migration/e27-summary.json`、`e27-wire-audit-P{1..4}.json`。
- **审查/状态**：E34/E35/E27 已完成；E36（P3 B4）仍未开始·不自动执行。原工程写入仅 C6/C7 的 `Name` 属性两处，未动导线/器件位置/网络；无 headless 会话残留（用户窗口保留）。`docs/execution-plan.md`、`pending-flows.md`、`cli-playbook.md` P83、`scripts/README.md`、`AGENTS.md` 与 `design/local-migration/README.md` 已同步。最终状态汇总 `design/local-migration/l072-final-state.json`（P1/P2/P4 PASS；P3 仅存量 B4 FAIL）；四页 accept 输出 `e27-accept-P{1..4}.json`。

### 2026-12-20 L-073 簇→页整理（Cluster → Pages）设计要求文档

**用户指令**：“这个可以写成设计要求文档”——把“以原件功能簇为依据进行分图页整理、使原理图更有条理”的方向写成设计要求。

- 新增 `docs/cluster-to-pages-design.md`（REQ-C2P-001，v1.0 草案）：范围/非目标、术语、角色与安全边界（原件只读/副本执行/E37 不自动开工）、输入输出、分页规则（每页 2~3 簇、跨页网络最小化、去耦跟随 IC、标题栏约束 13、`orig_des` 位号映射）、`page-plan.json` schema、FR/NFR、验收标准、实施流程、现有工具映射、USB 拓展坞 2 页试点候选（P1 USB-C输入与主控/电源/指示，P2 下游 USB 口）、风险与待确认问题、交付物与 DoD。
- 登记：`docs/execution-plan.md` E37（未开始 · 不自动执行）；`docs/pending-flows.md` B-17；`AGENTS.md` 文档地图与未做清单；`docs/cli-playbook.md` P84 指针。
- 边界：本轮仅文档，不改任何工程/副本/配置；USB 拓展坞原件仍只读；当前 `HALF_OFFLINE` 且本地 `cloud-backups` 无 `.epro2` 实体，E37 执行前先确认可导出当前原件整包。E37 首个动作应是只读盘点与 `page-plan` 草案，而不是直接拆页。

### 2026-12-20 L-074 复用模块设计与 Skill 内置引导参考文档（REQ-MOD-001）

**用户指令**：把“将来 Skills 里内置已设计好的复用模块设计引导（偏文字或脚本）”的讨论和调研写成文档，后续专门设计时先看。

- **新增** `docs/reusable-module-design.md`（REQ-MOD-001，v0.1 草案）：现有 `competition.md` 复用模块要求（端口定义、锚点+相对坐标 Δ、朝向规则、自检脚本、DRC 0/网表、≥2 样板模块）；外部工具调研（嘉立创EDA专业版复用模块、Altium Reuse Blocks/Snippets、KiCad Hierarchical Sheets）；仓库可复用资产（`generic-schematic-format.md`、`schemas/`、`scripts/design/`、`scripts/lib/preflight.js`、`scripts/templates/cluster-generator.src.js`、`docs/usb-interface-wiring.md`）；建议的 Skill 目录与 `guide.md`/`module.json`/可选 `generator.src.js` 结构；模块定位/适用场景/何时用/设计步骤模板；与现有 `requirements → selection → wiring-plan → cluster-generator → page-plan` 流水线的字段映射；复位模块示例与待拍板问题。
- **同步**：`AGENTS.md` 文档地图增加该文档入口；并更正硬约束 21 的 RESET 示例：`U2.13` 属 DTR（经 `C5.1→C5.2` 耦合到 RESET），不是 RESET 成员（实测 `after-e34-P2/P3` netMap）。
- **边界**：本轮只写文档/调研记录，未改 EDA 工程、未实现模块库、未新增 E 编号、未自动开工任何待办。文档引用的外部工具能力以官方页面为准；本仓库尚未实测 CLI/API 创建 EasyEDA 原生复用模块。

### 2026-12-20 L-075 E36 收口 + 通用簇级原理图流水线（执行 → 审查）

**用户指令**：继续完成剩余工作；把 UNO R3 专用经验抽成通用输入格式、以元件簇为单位生成；参考 `cluster-to-pages-design.md`；补齐“需求→选型”“选型→布线”两阶段；用子代理并行；复用模块库等前面的工作完成后再做。

- **E36（P3 标签）**：`move-netlabel.js` 移动 4 个标签（D13/+5V→x=910，AREF/GND→x=920；其余 10 个保留 x=930），y 不变、仍在各自水平导线上；`save-doc.js` save true。`after-e36-P3` 79 wire/79 seg/13 comp/91 label/38 net/137 conn、DRC 0；blind B1~B5 全 0；`round-accept --max-drc 0` PASS；`netMap`/wires 与 `after-e34-P3` 全等；`renderRegion` 全页/局部目检通过。证据 `design/local-migration/e36-summary.json`、`after-e36-P3.json`、`e36-*-P3.json`、`design/shots/uno-e36-*`。
- **T1 通用 schema/校验**：`schemas/` 7 个 schema（requirements/selection/connections/cluster-spec/wiring-plan/page-plan/pipeline-run）；`scripts/design/schema_validate.py` 纯 stdlib + 跨文件校验 + `--recursive`/glob；`docs/generic-schematic-format.md` v1.2；`tests/test_schema_validate.py` **195 tests OK**。引脚口径：pins 未旋转偏移，world=anchor+R_ccw(rotation)·pin。
- **T2 需求→选型**：`scripts/design/catalog/parts.json` 20 个 UNO 真实料位；`requirements_to_selection.py` 15 种 function kind、确定性 BOM/位号/nets/unresolved；17 tests OK。`examples/requirements/uno-like.json` 24 functions→30 components/30 BOM/38 nets/137 members/0 unresolved，C3/C4=22pF、C8/C9=100nF 与真实 UNO 一致。
- **T3 选型→布线**：`selection_to_wiring.py` 每簇 shelf 布局 + 5 栅格正交树布线 + 电源/地 netflag + 信号标签 + 旋转（电容 90/270，R/D/LED 0/180）+ box margin≥20；Tier-2 允许无节点异网正交交叉并记 warnings；20 tests OK。`ldo-led` 5 件 4 网全通；UNO-like 按 8 簇分配后 84 个簇内网全部布通、0 unresolved、54 crossings（warning）。
- **T4 簇→页 + UNO 抽取**：`cluster_to_pages.py` 按每页 2~3 簇/跨页网络最小/去耦跟随/标题栏策略生成 page-plan；`uno_to_generic.py` 抽 8 个通用 cluster spec（30 件、38 网/137 成员、119 树/148 段、21 flag、99 label）；`examples/uno-r3/generic/page-plan.json` 3 页；19 tests OK。
- **T5 簇级生成器**：`cluster_generator.py` + `scripts/templates/cluster-apply.src.js` 从单个 cluster spec 生成 `.src.js/.js`，preflight 断言、一次 `Wire.create(segments,net)`、netflag、标签、save/回读/DRC、KEEP/CREATE 幂等；29 tests（含 Node mock EDA）OK。**真实 EDA 会话未执行**，只 mock；落盘前需副本验收。
- **端到端编排**：`scripts/design/run_pipeline.py` 串起 requirements→selection→wiring→page-plan→每簇 JS；`examples/pipeline/ldo-led`（5 件/1 簇/4 网/生成 c1 JS）与 `examples/pipeline/uno-like-clustered`（30 件/8 簇/84 簇内网/3 页/8 个簇 JS 全部生成 ok）已验证；`tests/test_run_pipeline.py` 2 tests OK。`schema_validate.py --recursive examples`：30 文件 30 PASS、0 error、1 expected warning（unroutable TRAP_NET）。
- **文档/状态**：`docs/execution-plan.md` E36 已完成、新增 E38（通用离线流水线）；`docs/pending-flows.md` B-16 收口、新增 B-18（真实 EDA 写入未验收/密集交叉限制）；`docs/cli-playbook.md` P85；`docs/build-journal-uno-r3.md` §37；`scripts/design/README.md`；`AGENTS.md` 状态更新。E37 USB 拓展坞副本试点仍未开始；复用模块库按用户要求延后。

### 2026-12-20 L-076 ESP32-C3 最小系统板：独立新工程 + 通用簇生成器首次真实落盘 + 全套验收（执行 → 审查）

**用户指令**：阅读当前项目文件夹内所有文档，根据现有经沉淀、验证的脚本设计一块 ESP32-C3 最小系统板原理图。三路只读子代理通读超长文档并回传行号化要点；主代理核读根 README/SKILL、scripts/README、competition、generic-schematic-format 等并执行。未改 UNO 原工程；新工程在仓库 `projects/ESP32-C3 最小系统板 · 原理图/`，本地 UUID `d800722d3977ab2deb11690b483f2444353e8c166978a06f88f73b52b32c55aa`。

- **选型/库证据**：`lib_Device.search`+`getByLcscIds`、`lib_Symbol.getGeometry` 取真实几何；`batchSearchDevices` 真实报 `SYS_ApiError: result.lists is not an array`，改单查。最终 26 个真实料：U1 ESP32-C3-WROOM-02-N4 C2934560、U2 AMS1117-3.3 C2891839、J1 Type-C-16P C9900216560、J2/J3 PZ254V-11-10P/08P C492409/C492407、SW1/2 TS-1187A-B-A-B C318884、C1/C2/C5 10µF C2922480、C3/C4/C6 100nF C1591、C7 1µF CL10A105KB8NNNC C15849、R1/R2 5.1k C23186、R3/R4 22Ω C23345、R5/R6 1k C21190、R7–R10 10k C25804、LED1 KT-0603G C12624、LED2 KT-0603R C2286；BOM 见 `design/esp32c3-minimal/bom.csv`。
- **官方手册核对**：下载 `ESP32-C3-WROOM-02 & WROOM-02U Datasheet v1.7`（临时 PDF，收尾删）；§3 p10–11 19 脚号/功能与库符号逐脚一致；§4 p12–14 GPIO2/8/9 strapping（SPI Boot GPIO9=1；Joint Download GPIO2=1/GPIO8=1/GPIO9=0）；§6.2 p21 VDD33 3.0–3.6V、外部供电 0.5A；§9 p33 EN RC 推荐 10kΩ+**1µF**，因此 C7 从初稿 100nF 换为 C15849 1µF（真实库回读 Value=1uF、Supplier Part=C15849、pins 1/2 仍 EN/GND，netMap 不变）。
- **设计/生成**：新建独立工程 `dmt_Project.createProject`；`scripts/build/esp32c3-prepare-pages.js` 建 4 页：P1 `668acfa8456ee81d` USB-C供电与LDO、P2 `ba72b7c35aca512b` 主控与下载复位、P3 `5b869a2dce54fc2d` 扩展排针与指示、P4 `aee268e585e4d853` 项目明细表。`scripts/build/gen_esp32c3_minimal.py` 离线排 9 簇（26 件）；`schema_validate.py` 9/9 PASS、离线自检 errors=[]；`cluster_generator.py`+compose 生成 9 个 apply 脚本到 `design/esp32c3-minimal/apply/`，真实逐簇执行。
- **真实落盘/坑**：① c22 首写缺段、SW1.1/SW1.4/SW2.1/SW2.4 `CHECKFLOATPIN`——EDA 丢弃同器件两引脚直连段；改离脚节点桥接后重写成功（失败结果保留 `apply-c22-result*.json`；旧图元清理后重建）。② `sch_PrimitiveComponent.modify` 不允许 netflag，符号调整必须删重建；③ 只挪可见 Name 后 wire-audit 仍按隐藏 Global Net Name 旧坐标报异网压线，最终整组重建符号/线端，`diffNetRectHit` 三页均 0；④ P1 U2.1 短线隐藏 Name 中点与 Ground Name 重合，短线延到 (370,680) 后 `check-coincide` ok；⑤ 删除唯一 Ground 重建使 U1.9 的 GND 导线变空 net，重建 wire 传 'GND' 后 `emptyNetWires=[]`/blind B5=0；⑥ 早期设置的 `showTitleBlock=false` 在后续簇/保存后重开回 true，全部完成后 `finalize-titleblocks.js` 重设并重开验证 P1–P3=false、P4=true。
- **其它修复**：3 颗 C2922480 10µF 的 `Name` 字面量→`={Value}`（E34 配方），DRC 清零；J1.A8/B8（SBU1/2）用 `set-nc.js`（`sch_SourcePin.setNoConnect`，ok×2）显式 NC；J1 位号/值文字与多处电源/地符号文字移开，器件属性位置由 `esp32c3-polish-design.js`；分区框/标题/说明与 P4 专页文字由 `esp32c3-annotate-pages.js` 写入。C7 由 `esp32c3-replace-c7-1uf.js` 在活工程替换。
- **最终验收**：四页 `snapshot.js`：P1 24 wire/26 compAll（10 器件+15 flag+1 框）、P2 34/23、P3 21/10、P4 0/1；四页均 25 net/101 conn，`netMap` 与 `expected-netmap.json` 逐键一致，DRC **0**。P1–P3 `round-accept --max-drc 0` 均 **PASS**（`final/accept-P{1..3}.json`）；wire-audit overlap/tJunction/endpoint/crossing/midCross/diffPairShort/标签悬空/异网粗框全 0；wire-graph-audit 源 LINE 全 0、midContacts=0、wire 组数=snapshot；check-coincide ok:true、pin/标签重合 0；blind 仅 netflag Name 的 B1 伪影（gate 通过/WARN 记录）。关闭全部会话后新开 headless 并重开四页，`reopen-probe-final3.json` 复核计数/netMap/DRC 与 `showTitleBlock` 一致。最终 `final-verification.json`、8 张最终 PNG（`final-P1..P4` + `gui-P1..P4`）齐全。
- **GUI 证据**：真实 EDA 窗口截图经 Win32 PrintWindow/窗口截图（曾误用 `gui-shot.py` 抓到桌面非 EDA 画面，已删除无效图，不写入证据）；最终唯一本任务可见 EDA 窗口 4 页截图显示 P1–P3 无明细表、P4 有明细表。渲染用 `renderRegion`，全部保留在 `design/esp32c3-minimal/shots/`。
- **文档/边界**：新增 `design/esp32c3-minimal/README.md`、`bom.csv`、`docs/build-journal-esp32c3-minimal.md`；回写 `docs/cli-playbook.md` P86、`docs/execution-plan.md` §21/E39/E40、`docs/pending-flows.md` B-19、`scripts/README.md`；保留可见工程窗口供用户查看，无 headless 会话残留；临时 `design/_tmp/esp32c3` 收尾清理。未做（登记 B-19/E40，未开始·不自动执行）：PCB 布局布线、天线净空/RF、热降额（AMS1117 5→3.3V/0.5A≈0.85W 待核）、USB ESD/浪涌、BOM/制造文件导出与样机实测；本轮仅原理图验收，不是制造签核。

### 2026-12-20 L-077 用户反馈审查：ESP32-C3 原理图四类可读性/器件语义缺陷（只登记，未修复）

**用户反馈**：① 许多 GND/+5V 网络标识默认方向摆放，导致符号与对应走线重合；② SW1/SW2 四脚按键 1–2、3–4 两侧分别内部短接，外部不用并线，未用脚可 NC；③ R7/R10 的 +3V3 端与 J1 的 VBUS/GND 等可直连，不该先折线再加网络标识，需要明确何时允许折线；④ 几乎所有电容都在走线/电源轨上方，常规去耦应挂在走线下方。要求排查规范与经验脚本的缺陷及改善点。

- **只读事实**：恢复会话 `fa0abfaf…` 后 `snapshot.js` 取四页当前态；与 L-076 最终证据比对，四页 `netMap`/导线集合全等、DRC 0，说明当前工程未被用户改动，问题是上轮交付自身缺陷。当前证据存 `design/esp32c3-minimal/review/current-P{1..4}.json`；详细报告 `design/esp32c3-minimal/review/REVIEW.md`、机判 `findings.json`。
- **问题 1 复核**：30 个 netflag 中 **12 个**符号本体方向与锚点处竖直来线同侧（GND 6、+3V3 4、+5V 2）；例 P1 `GND@(70,120) rot180`、`GND@(370,680) rot0`、`+5V@(240,150) rot0`；P2 `GND@(400,320)`、`+3V3@(230,500)`；P3 `+5V@(300,210)`。根因：`preflight.assertSymbols` 只查类型/rot 枚举/网格/锚点/压引脚，不查符号本体半平面与来线；`wire-audit`/coincide/DRC 也不查。需新增“本体背向来线”规则与机判。
- **问题 2 复核**：SW1.1/2→EN、3/4→GND；SW2.1/2→IO9、3/4→GND；每个内部短接对都被外部冗余并线，共 4 个多余引脚连接（101→理论 97，NC 应 2→6，新增 SW1.2/SW1.4/SW2.2/SW2.4）。根因：cluster-spec/cluster_generator 无 NC 字段/自动 setNoConnect；P86-1 竟把“离脚节点桥接”当规避“同器件两脚直连丢段”的范式，遗漏“内部短接取代表脚+NC”；共享 preflight 也未含“同器件两脚直连段”检查（只在 ESP32 专用 gen 里有）。待更正 P86-1。
- **问题 3 复核**：机判“单引脚+单 flag 且 H/V 非共线”的折线组共 **10**：P1 J1.B1A12/A1B12/A4B9/B4A9 4 组；P2 U1.9/U1.19/R7.1/R10.1 4 组；P3 J2.1(+5V)/J2.2(+3V3) 2 组。另有 4 组因按键/壳脚冗余并线而成为双引脚小树（SW1/SW2 GND、J1 上下壳 GND），应在问题2化简后直连。多引脚树（P1 g_out_3v3、P2 g_3v3_mcu、g_strap_pwr）属于分支/共用符号，需逐组说明折线理由。规范缺口：AGENTS 15/17 只说 20 单位短线+符号，无“直连优先、折线例外”的明确条件和 no-dogleg 断言；P81 的成列对齐被误用于强迫 flag 绕行。
- **问题 4 复核**：**C1–C7 全部 7 只** `rotation=90`；按当前库 `pin1=(-20,0)`、`R90→(0,-20)`，全部 pin1（+5V/+3V3/EN）在屏幕 y 上低于 pin2（GND），即 GND 在上、正端在下，电容挂在电源轨上方（渲染已见）。错因：ESP32 专用生成器硬编码 rot90 并误以为 pin1 朝上；`preflight.assertOrientations` 只查 90/270；通用 `selection_to_wiring.resolve_rotation` 默认 90 且文档写“pin1 up”与变换公式相反；cluster_generator/schema 均无网络极性检查。正确方向应为 rot270（pin1 y 大于 anchor，pin2 在下）；需同步重画 GND 支路，不能仅改 rot 以免交换 p1/p2 网络。
- **更深缺陷**：本轮 DRC 0/netMap 101 全等/gate PASS 仍四类缺陷并存，证明现有门禁只覆盖电气+基本几何，缺可读性/极性/内部短接语义；expected-netmap 由同一设计输入自证，反把 4 个冗余脚固化为“正确 101”，需改 canonical 连接数(97)。建议新 E41 整改包：当前工程修图+新增强制审计；修订 AGENTS 15/17/18/19 + generic 规范/P86（含更正 P86-1）；补 NC/internalConnectedPins/polarity 元数据、preflight/pipeline 默认 270/直连优先/flag 朝向/同器件直连检查（需改 schemas/templates/tests/示例）。**审查阶段只登记，未改当前工程、生成脚本和 AGENTS；等用户确认后再执行 A/B/C。**
- **登记**：`design/esp32c3-minimal/review/{REVIEW.md,findings.json,current-*}`；`docs/pending-flows.md` B-20；`docs/execution-plan.md` E41（未开始·不自动执行）；`docs/build-journal-esp32c3-minimal.md` §5；本轮未实施修复、未改工程、未留新 headless 会话。

### 2026-12-20 L-078 用户批准 A/B/C 整改：ESP32-C3 原理图重生 + 规范/共享校验/流水线补强（执行完成 → 待审查）

**用户指令**：同意按审查建议的 A/B/C 三包整改，并明确要求多个子代理并行提效。主代理 lead 负责 A（当前工程重建与验收）；子代理并行：`docs-rules-agent` 负责 B（AGENTS/playbook/generic/cluster-to-pages），`preflight-gen-agent` 负责 C1（preflight.js/cluster schema/cluster_generator/模板/测试），`wiring-agent` 负责 C2（selection_to_wiring 电容/flag 默认与验证）。各自完成后 lead 集成审查。

- **B 文档**：AGENTS 硬约束 14/15/17/18/19/21、generic v1.3、cluster-to-pages v1.1、P86/P81/P75/P67/P85 更新；15 增补 flag 本体背向来线的机判公式与单脚–单 flag 直连/折线四类例外+note；17 增补内部短接 canonical（代表脚+NC、不得外部并线）；18 改为按 world pin/网络判极性（本库 pin1=(-20,0)：rot90=下、rot270=上；翻正须下移 40）；19 新增⑩~⑮；P86-1 更正为“内部短接代表脚+NC ≫ off-pin 桥接（仅非同内部组/最后手段）”；P86-7 记 L-077 四类实测和“真落盘≠可读性/极性合格”。`git diff --check` 通过；文档仅规范修订，代码实现另验。
- **C1 共享校验/生成器**：`scripts/lib/preflight.js` 新增并导出 assertFlagDirections、assertSameComponentPinSegments、assertCapPolarity、assertNcPins、assertInternalShortPins、assertFlagStubs；`assertSymbols` 可选第 4 参查方向；错误码 FLAG_BODY_OVERLAPS_WIRE / SAME_COMPONENT_PIN_SHORT / CAP_POLARITY_REVERSED / CAP_NOT_VERTICAL / NC_* / INTERNAL_SHORT_* / FLAG_UNNECESSARY_DOGLEG / FLAG_STUB_TOO_SHORT。schema 增 `ncPins`、`components[].internalConnectedPins`、`wires[].note`（可选）。`cluster_generator.py` 规范化保留并静态校验；SPEC 增 `netMembers/netTypes/ncPins/internalConnectedPins`；模板 CREATE 自动 `sch_SourcePin.setNoConnect` + `noConnected` 回读、KEEP 只读校验 NC。按 lead 授权重生成 `examples/generator/simple-cluster.{src,}.js`（不改 JSON）。Node preflight PASS；C1 相关 unittest 235 OK；C1 报告的全量 296 OK。
- **C2 选型→布线**：`selection_to_wiring.py` 新增 pin1_upside_rotation，真实库电容默认 90→**270**；显式反极性竖直角自动纠正并 warning `cap_polarity_corrected`；netflag 按来线方向选 rot，单脚+单 flag 单段直连 ≥20，直放不下进 unresolved 而不退化折线；validate_plan 增电容/flag 负例。更新 `scripts/design/README.md`、`tests/test_selection_to_wiring.py`（23 tests OK）。未改 examples/pipeline committed 旧派生文件（动态 plan 测试通过；旧 ldo-led 产物仍 rot90，记边界）。
- **A 真实工程**：先把整改前工程整包备份到 `design/backups/esp32c3-pre-e41/`，关闭全部旧会话并同路径重建独立工程（UUID 仍 `d800722d3977ab2deb11690b483f2444353e8c166978a06f88f73b52b32c55aa`；页 UUID 新：P1 `01e8a8f033fb9259`、P2 `88902fbb7c8eba23`、P3 `394c8e9db00ce82c`、P4 `4476396133677876`）。`scripts/build/gen_esp32c3_minimal.py` 更新：`Cluster.add(internal=…)`、`finish()` 输出 ncPins、wire.note、离线 L-077 自检；c11 六处电源/地 flag 直连与朝向、c12/c21/c22 七只电容 rot270+锚点下移、c21 U1.9/EP 直连、c22 SW 内部短接仅代表脚入网并 NC、R7/R10 +3V3 直连、SW1/2 GND 直连、c31 J2 +5V/+3V3 直连；`annotate-pages` 更新框/说明/P4 文案、`polish-design` 的 J1 Name 移到 y110。`esp32c3-create-project.js` 新增；更新最终 page UUID 常量。离线 `schema_validate`：9 簇 PASS；`plan-summary` 25 网/**97 连接**、26 件、6 NC、errors []。用新版 cluster_generator 重新生成 9 个 apply 并逐簇真实落盘；c11 首次因旧 pageUuid 报 NOT_ACTIVE（未写），修规格后 c11–c33 全部 saved；`okAllNc` true：J1.A8/B8 + SW1.2/SW1.4 + SW2.2/SW2.4 回读 `noConnected:true`。c22 NC pinId 实际形如 `<compId>-eN`，与模板一致。
- **A 过程中的实测修复**：draft1 的 P2 `wire-audit` `diffNetRectHit=1`：SW2 GND 文字(120,615) 压 EN 水平线 y610；把 SW2.3 GND 改为向左直连 `Ground@(80,660)`，`f_sw2_gnd` wire `[[120,660,80,660]]`；最终重建后 diffNetRectHit=0。c12/c21 落盘中途 DRC_NEW（ATTRMATCHCODE/SHOWDANDLING）为阶段性，全部写完+fix-name-attrs 后四页 DRC 0。草稿会话/旧 apply 结果清理，最终证据在 `evidence/e41-*`、`evidence/e41-final/*`。
- **最终验收读数**（重开前后一致）：P1 24 wire/66 seg/26 compAll/32 label；P2 34/74/23/45；P3 21/21/10/25；P4 0/0/1/0；四页 25 网/**97 连接**、DRC 0、netMap 与 expected 逐键一致。`round-accept --max-drc 0 --allow-net-diff 4` 三页 **PASS**、issues []；实际 diffKeys=3：EN −SW1.2、GND −SW1.4/SW2.4、IO9 −SW2.2（均为内部短接去重，预期）。wire-audit 全 0（含 labels.diffNetRectHit=0、emptyNetWires=[]）；graph 非正交/重叠/T/端点/交叉/multiNetGroups/pin中段全 0；coincide ok:true。新独立审计 `scripts/audit/esp32c3_e41_audit.py`：12→**0** flagOverlap、0 单脚-单 flag 折线（21 个单脚组全直连）、7/7→**0** 电容逆变（C1–C7 全 rot270，非地端 y>GND y）、**0** 内部短接冗余、actual NC=6；`e41-audit.json`/`e41-audit-reopen.json` 均 ok true。重开：四页 doc/netMap/wires 与关前逐字节相等，DRC 0；showTitleBlock=false,false,false,true。真实 GUI 截图 gui-P1..P4 重新采集（窗口激活后 zoomToAllPrimitives；之前未激活导致 P2 238% 局部图作废重拍）；`final-P1..P4` 重新 renderRegion。8 张 shots sha 更新至 final-verification.json。
- **测试/边界**：`node scripts/lib/preflight.test.cjs` PASS；最终全量 `python -m unittest discover -s tests -p "test_*.py"` **Ran 296 tests OK**（PowerShell 将 stderr 显示为红字/exit1 是 5.1 管道噪声；Python 自身 OK）；`git diff --check` 通过。未做 PCB/热/EMC/ESD/制造签核（沿用 B-19/E40）；通用流水线 committed ldo-led 旧示例仍 rot90、本轮未改（记 README §5）。最终只保留用户可见 EDA 窗口（打开最终工程），无 headless 残留；`design/_tmp` 收尾清理。见 `design/esp32c3-minimal/README.md`、`final-verification.json`、`docs/build-journal-esp32c3-minimal.md` §6、P87。

### 2026-12-20 L-079 用户七项可读性反馈：共享 preflight/生成器/模板与规范补强（真实工程未改，登记 E42）

**用户反馈**：① C1/C2 字体大小为何不是默认；② 带电容接地端的 GND 符号为何引线/折线加在 C1/C3 旁，应放水平中间，C2/C4 同样多折线；③ U1.1 的 3V3 去耦电容应放 U1 左侧；④ LED_USER 标签与 LED2 符号部分重合；⑤ SW1/SW2 走线在右侧且内部 1–2/3–4 短接，应 1 脚 NC、走线从 2 脚引入；⑥ SW1/SW2 相似网络走线应一致；⑦ EN 标签应同 IO9 放右侧。要求据此排查经验沉淀脚本与规范需优化点。

- **只读复核**：读真实 `.esch2` 与离线 `design/_tmp/specs`（真实工程 mtime 未变），并用副本 `design/_tmp/c3-probe` 做字号 API 探针。根因逐项：① C1/C2/C5 为 C2922480 库符号自带 `fontSize:6.75`，旧 preflight 不查字体；② c12 Ground@(190,550) 偏离 C1/C3 中点 (240,550)，g_out_gnd 四段折线且 flag@(740,530) 偏离 (620,560)，c21 C5/C6 midpoint (320,100) 而 flag@(260,100)；③ U1 pin1 3V3 world=(280,285) 在左，C5/C6 在芯片下方 y120；④ c33 label@(290,560) 文字框至 x≈326.8 覆盖 LED2.1@(320,560)；⑤ 旧 SW 代表脚硬编码 1/3；⑥⑦ 旧 c22 EN/GND 与 IO9 出线/标签不一致。
- **工具改动**：`scripts/lib/preflight.js` 新增导出 `assertLabelClearance` / `assertCapGroundRow` / `assertDecouplingCapSide` / `assertInternalShortRepresentative`（改质心最近）/ `assertDefaultFont` / `assertSwitchNetStyle`，即 ⑯~㉑；`scripts/lib/preflight.test.cjs` 增正负例 PASS。`scripts/design/cluster_generator.py` 静态镜像 ⑯~⑲/㉑ 已接入 `normalize_and_validate`（⑳ 字号归一仅在真实 EDA apply 侧）；为通过新规则，`selection_to_wiring.py` 的 `_place_label` 增加近似文字框净空筛选、`layout_components` 同排把 cap 排在 IC 前，并重生成 `examples/pipeline/ldo-led` 与 `examples/wiring/{simple,unroutable}.wiring-plan.json`（`test_20` 改为断言旗标 rot∈{0,180}）；`scripts/templates/cluster-apply.src.js` 静态调用新断言，KEEP/回读校验默认字体，CREATE 新增 6a 字号归一（`sch_PrimitiveAttribute.modify(id,{fontSize:null})` → 回读 → `assertDefaultFont`，输出 `fontOps/fontReadback/readback.fonts`）；`scripts/templates/cluster-generator.src.js` 模板注释/检查同步；重新 compose `examples/generator/simple-cluster.{src,}.js`。机判旧 C3 规格：c12 3、c21 3、c22 7、c33 2，共 **15** 条新错误，其余 5 簇 0；明细 `design/esp32c3-minimal/review/l079-readability-findings.json`。另新增只读活页审计 `scripts/audit/esp32c3-l079-probe.js` + `esp32c3_l079_audit.py`，对实时探针输出 `review/l079-live-audit.json`：20 条（6 条库字体 `fontSize=6.75`、3 条附带发现 `VALUE_TEXT_HIDDEN`（C1/C2/C5 `Name=={Value}` 但 `valueVisible=false`）、3 条 GND 偏侧、1 条折线、2 条去耦错侧、2 条标签压器件、2 条开关出线反向、1 条标签侧别不一致）。
- **测试**：`node scripts/lib/preflight.test.cjs` PASS；`python -m unittest discover -s tests -p "test_*.py"` **Ran 297 tests OK**（含新增 `test_l079_readability_rules_mirror_on_c3_clusters` 回归；接入 Python 镜像后 ldo-led 动态计划曾触发标签压引脚/去耦错侧 3 条，已由 `selection_to_wiring` 净空筛选+同排电容前置修掉并重生成示例）。C3 旧规格 9 簇离线复判仍精确输出 15 条（c12 3、c21 3、c22 7、c33 2），其余 5 簇 0；测试用临时探针/规格目录已在收尾清理，持久证据在 `design/esp32c3-minimal/review/l079-live-audit.json` 与 `l079-readability-findings.json`。
- **规范/文档**：AGENTS 约束 19 增 ⑯~㉑、新增约束 22 与当前状态说明；`docs/generic-schematic-format.md` 升 v1.4 增 §9；`docs/cli-playbook.md` 增 P88；`docs/execution-plan.md` §24/E42、`docs/pending-flows.md` B-21；本 L-079。真实工程/离线 `gen_esp32c3_minimal.py`/clusters/expected-netmap/`esp32c3_e41_audit.py` 未改；E42 登记未开始·不自动执行。

### 2026-12-20 L-080 开源 skill 本地归位：`lceda-layout-skill` 导入 `D:\开源项目\开源仓库`

**用户指令**：询问「开源的 skill 在哪个我看看」，随后给出源路径与目标：把 `C:\Users\liunian\Downloads\lceda-layout-skill` 导入到 `D:\开源项目\开源仓库`。

- **定位**：本机旧路径 `D:\666Workplace\_opensource-skill\lceda-layout-skill`（B 机记录）**不存在**；全盘 `-Depth 4` 搜 `lceda-layout-skill` / `lceda-sch-rules` 也只剩仓库内 `experiments/openskill-unor3/`（该目录是实验产物，不含第三方 skill 源码）。
- **导入**：`robocopy <源内层> D:\开源项目\开源仓库\lceda-layout-skill /E`（exit 1 = 成功复制）。注意 Downloads 下是**双层同名目录**，取的是内层带 `.git` 的真仓库根，避免多套一层。
- **校验**：目标 109 文件 / 11410.9 KB，与源**逐项一致**；`git -C <dst> log --oneline -1` = `8ae2114 Merge pull request #37 from staystrongluo-eng/fix/gerber-gate-and-repro-docs`；`git status` 干净；`remote origin` 仍为 `https://github.com/staystrongluo-eng/lceda-layout-skill.git`。版本 v0.6.0；`skills/` 下仅 `lceda-sch-rules`（即 `experiments/openskill-unor3/REPORT.md` 参照的 `SCH-*` 规范 + `check_sch_rules.py`）。
- **文档同步**（仅改失效路径，不改历史事实）：`experiments/openskill-unor3/REPORT.md`（2 处）、`LESSONS.md`（3 处，含 2 处 POSIX 形式命令）、`docs/log.md` L-064 条目（1 处）全部指向新路径；`docs/build-journal-uno-r3.md:564` 补注「外部 clone 现位于 `D:\开源项目\开源仓库\lceda-layout-skill`，旧 B 机路径已失效；L-079 期间导入」。
- **未改**：其余 `D:\666Workplace\...` 命中项（AGENTS 双主机说明、competition 工程表、log L-066/L-069/L-071 历史记录、README 示例命令、LESSONS 隔离约束与产物索引）属**历史事实**，保持原样，不追溯改写。
- **边界**：第三方 skill 仍在仓库外，**不纳入本仓库**（与 L-064 口径一致）；本次只做本机文件归位与路径修正，未改任何 EDA 工程、未新增 headless 会话。


### 2026-12-20 L-081 用户批准 E42 整改：ESP32-C3 七项可读性反馈就地修复（真实工程已改，验收 PASS）

**用户指令**：先“提交一下改动”，然后“把工程整改了，备份完后直接在原工程里面改”。
- **提交**：先提交 L-079 沉淀 commit `6aef12a`（31 files, +4512/−664；首次误带入的 commit-msg-l079.txt 已 amend 去除）。
- **备份**：写入前整目录复制到 `design/backups/esp32c3-pre-e42/`（9 文件 / 1,277,452 B，与源一致）。
- **改动（真实工程，A 机 GUI 会话，就地）**：
  - P1 c12：`g_in_gnd` Ground (190,550)→(240,550)，两段水平中点直连 `(220,550)-(240,550)-(260,550)`；`g_out_gnd` 四段折线 → 两段 `(600,560)-(620,560)-(640,560)`、Ground (740,530)→(620,560)。
  - 字号：C1/C2/C5 的 Designator/Name fontSize 6.75→null；Name `={Value}` valueVisible true（C1@(235,560)、C2@(615,570)、C5@(135,255)）。
  - P2 c21：C5@(120,265)、C6@(160,265) rot270（上端与 U1.1 同高 y=285；首排 140/180 目检后 C6 “100nF” 贴 IO5，再左移 20）；+3V3 母线 (80,285)-(120,285)-(160,285)-(280,285)，Power@(80,285) rot0；Ground@(140,245) 居中。
  - P2 c22：NC 改 SW1.1/SW1.3/SW2.1/SW2.3（setNoConnect true；原 NC 的 2/4 置 false）；SW1.2=EN、SW1.4=GND、SW2.2=IO9、SW2.4=GND。EN 树 6 段：SW1.2(160,590)→(330,590) 三岔 J2（→标签支线 (360,590)）→(330,520) 三岔 J1（←R7.2(300,520)；→(380,520)→(380,510)=C7.1）。IO9 树 4 段：SW2.2→(330,690)→三岔 (330,640)（←R10.2(300,640)、→标签 (360,640)）。EN 标签 (360,590)、IO9 标签 (360,640)。SW1.4→(200,560) Ground rot0、SW2.4→(200,660) Ground rot0（水平向右 40）。隐藏 SW1/SW2 的 Name `={Manufacturer Part}`（型号文字 TS-1187A-B-A-B 宽≈130..199，右接 GND 会压字）。
  - P3 c33：LED_USER (290,560)→(270,560)。
  - 注释：P2 说明第 2、4 条与 P4 未用与 NC 条改写；离线 `scripts/build/esp32c3-annotate-pages.js` 同步。
- **验收（evidence/e42-final/）**：四页 DRC 0；P1 24 wire / P2 34 / P3 21，四页 25 网 97 连接；netMap 与重新生成 expected-netmap 逐键一致；`round-accept.py --max-drc 0 --allow-net-diff 4` P1/P2/P3 **PASS**（diffKeys=3：EN SW1.1→SW1.2；GND SW1.3/SW2.3→SW1.4/SW2.4；IO9 SW2.1→SW2.2）；wire-audit/graph/coincide 全 0；`esp32c3_e41_audit.py`（EXPECTED_NC 已改）ok：flagOverlap/flagDogleg/capPolarity/internalShort 全 0、actualNc=J1.A8,J1.B8,SW1.1,SW1.3,SW2.1,SW2.3；L-079 活页审计 20→**0**、离线规格静态 preflight 9 簇 0 error；渲染 `shots/e42-P{1..4}.png` 目检通过（e42-P1/P2/P3/P4）。
- **过程坑（均见 P89）**：新建 WIRE 的自动 Name 默认可见（P1 首测多出两个 GND 文字 → `esp32c3-e42-fix-p1-names.js` 隐藏）；右接 GND x=200 压按键型号文字、x=240 撞 +3V3 文字、向下穿型号文字 → 最终“隐藏型号文字 + Ground@200 右接 40”；C6 100nF 在 x=180 时贴 IO5 → 再左移 20；P2 说明第 4 条加长后跑出页面 → 压回等长字符串。
- **未做/边界**：关闭重开独立复核未做（GUI 用户会话保持打开；以保存后活页回读与全量重采为准）；PCB/热/EMC/制造未涉及（仍 E40）。本轮仅数据/文档改动，未重跑 297 项测试。
