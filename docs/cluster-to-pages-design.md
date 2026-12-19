# 簇→页整理（Cluster → Pages）设计要求

| 项 | 值 |
|---|---|
| 文档编号 | REQ-C2P-001 |
| 版本 | v1.1 草案（2026-12-20 L-077 规范修订同步：netflag 朝向/直连优先、内部短接代表脚+NC、电容按 world pin/网络判极性、真落盘≠可读性/极性合格） |
| 日期 | 2026-12-20 |
| 状态 | 待用户确认；对应 **E37**（未开始 · 不自动执行） |
| 首个试点 | USB 拓展坞原件 `c963cd81…` 的**副本**（不是原件本体） |
| 适用范围 | 嘉立创 EDA 专业版本地/云端原理图；单页或已有页的功能簇重排 |

> 本文是**设计要求**，不是执行授权。E37 的开工、分页方案和副本落地均须用户确认；在确认前只允许只读盘点。

## 1. 目的

把“原件中已经形成的功能簇”作为分页依据，将拥挤、单页或页间职责不清的原理图整理成**按功能/信号流/供电域分区**的多图页工程，并沉淀一套可复用的方法、数据格式和验收闸门。

目标不是单纯增加页数，而是同时满足：

1. **可读**：一页聚焦 2~3 个功能簇，阅读顺序与信号流一致；
2. **可验**：分页前后 `netMap` 逐键 0 diff，DRC 与几何审计不退化；
3. **可复用**：页面划分以 `page-plan` 数据表达，能复用于其他单页工程；
4. **可回滚**：原件不动，所有操作在副本上，失败可整体恢复。

## 2. 术语

| 术语 | 定义 |
|---|---|
| 原件 | 原始基线工程，本试点指 USB 拓展坞 `c963cd81…`；只读 |
| 副本 | 从原件/其完整备份导出的可写工程；所有写操作只允许发生在副本 |
| 功能簇 | 完成一个功能的一组器件、引脚、网络和标签，如 USB-C 输入、主控与晶振、电源、状态指示、下游 USB 口 |
| 页面 | 原理图图页；一页包含 2~3 个功能簇（允许单簇独占一页） |
| 跨页网络 | 成员分布在两个及以上页面的网络；必须用全局同名标签/netflag 保持连通 |
| page-plan | 描述页名、页序、簇归属、器件归属、跨页网络、标题栏策略的 JSON 计划 |
| 基线 | 分页前的四件套快照（netMap/导线/标签/DRC）和必要时的整包备份 |
| 原始位号 | `orig_des`，分页前器件的 Designator；副本位号被全局重排时必须映射回它 |

## 3. 范围

### 3.1 在范围内

- 盘点单页/多页原理图的活动树、器件、引脚、网络、标签、图框、标题栏；
- 从网络表和几何中识别功能簇，输出簇清单和簇→页分配；
- 定义页名、页序、跨页网络、全局标签/netflag 和标题栏策略；
- 在副本上执行分页：复制页、删/移/重排器件、重建连线、改页名、排序、保存；
- 分页后的 `netMap`、DRC、几何、标签、渲染、重开验收；
- 将方案、脚本、证据和坑回写到 `docs/`、`scripts/README.md`、`AGENTS.md`；
- 后续可把“簇→页整理”封装为通用生成器或可安装 Skill 的一部分。

### 3.2 不在范围内

- 不修改原件本体（包括原位号、原页、原网络名、原属性）；
- 不做电路功能重构、改选型、改 BOM、改封装、改电气参数；
- 不自动执行 E37；不自动把任何新 E 编号开工；
- 不做 PCB 布局/布线，不把分页当作 PCB 域工作；
- 不以“页数越多越好”为目标，不为了页数把单簇拆碎；
- 不把历史最小记录的 `format validate` 严格错误当作本轮新增缺陷（E35 已确认采用 `--lenient` 验收口径）。

### 3.3 首个试点边界

- 试点对象：USB 拓展坞原件 `c963cd81…` 的**新副本**；
- 先做 **2 页试点**；只有 P1 仍明显拥挤时，才评估 3 页；
- 原始页只有 52 器件 / 57 导线 / 20 网络 / 86 连接 / DRC 0（以现场 `snapshot.js` 为准；仓库已有 `after-blind-fix`、`after-restore` 等历史快照）；
- 若原件当前在云端而本机为 `HALF_OFFLINE`，必须先确认可导出当前原件整包；本地 `design/cloud-backups/` 只有 manifest、无 `.epro2` 实体时，**不得凭旧备份开工**。

## 4. 角色与安全边界

| 角色 | 职责 | 允许改产物？ |
|---|---|---|
| 用户 | 确认是否开工、选择页方案、确认副本落地 | 是（最终决定） |
| 执行者（身份 2） | 盘点、生成 page-plan、在副本执行、验收、记录 | 只允许改副本和文档/证据 |
| 审查者 | 检查证据链、未验证项、副作用、方法回写 | 不允许改产物；只登记 |

**必须遵守：**

1. 原件只读；写操作前必须说明改什么；写操作只能在副本上。
2. 写前必须有：原件/副本完整备份、`snapshot.js` 基线、`page-plan` 预检结果。
3. 单写者、串行执行；不得并发写同一工程。
4. 任何 `ok:true` 都只是 JS 跑完，不是业务成功；必须回读 `netMap`、DRC、源 LINE、保存结果。
5. 失败立即停止并从备份恢复，不在活工程上反复删建。
6. 用户发问/打断时立即停手回答，不边答边跑。
7. 本轮只写文档，不改原件、不改副本、不启动 E37 执行。

## 5. 输入

| 输入 | 要求 | 来源 |
|---|---|---|
| 原件工程 | 活动页树、器件/引脚/网络/标签、标题栏状态 | `getCurrentProjectInfo()`、`snapshot.js`、`dump-*` 只读脚本 |
| 完整备份 | 当前原件的 `.epro2` 或副本目录备份；必须与快照对应 | EDA 导出/本地副本；不是旧备份替代品 |
| 基线 | 分页前四件套快照 + DRC 条目 + 必要时的整页渲染 | `scripts/audit/snapshot.js`、`drc-dump.js`、`render-region.js` |
| 簇信息 | 功能簇名称、成员器件、边界网络、锚点/包围盒、置信度 | 只读盘点；先人工/规则生成，不凭编号猜 |
| 页规则 | 每页 2~3 簇、跨页网络最小、页名/页序、标题栏规则 | 本文第 7 节 |
| 现有经验 | E22 多图页、P59/P60/P61、E30/E31 生成器、E27 源 LINE 审计 | `docs/cli-playbook.md`、`docs/execution-plan.md`、`scripts/README.md` |

## 6. 输出

1. `page-plan.json`：分页计划（建议 schema 见第 9 节）；
2. `cluster-map.json`：功能簇→器件/网络/边界清单；
3. 副本工程：分页后的 `.eprj3`/云端副本（新建，不覆盖原件）；
4. 证据包：
   - `pre`/`post` 四页或逐页快照；
   - `wire-audit`、`wire-graph-audit`、`check-coincide`、`blind-check`、`round-accept` 输出；
   - `renderRegion` 图片、必要的真实 GUI 截图（仅用于图框/明细表核对）；
   - 重开复核结果；
5. 文档回写：`docs/log.md`、`docs/execution-plan.md`、`docs/pending-flows.md`（若有新问题）、`docs/cli-playbook.md` 或方法文档、`scripts/README.md`；
6. 可复用实现：通用生成器/校验器（如实现）和至少一个可复现案例。

## 7. 分页规则

### 7.1 划分原则（必须/应）

- **按功能簇分页**：优先按功能、信号流、供电域划分；不按坐标网格机械切页。
- **每页 2~3 簇**：单簇独占一页允许；不把单簇拆成多页；不超过 3 簇/页（除非用户明确要求）。
- **跨页网络最小化**：能用同页直连的就不跨页；跨页只保留必要的电源/地/总线/接口信号。
- **去耦跟随 IC**：去耦/滤波电容与对应 IC 同页，不单独拆走；电源符号/地符号遵循硬约束 15/17（Power/Ground、就近/同侧）。**电容极性按实际 world pin 与网络判定（AGENTS 18）**：非地端（+5V/+3V3/EN 等）在上、GND 在下；本库 `pin1=(-20,0)` 需 `rot270` 才 pin1 朝上，电容挂在电源轨下方。分页重排不得把电容翻成 GND 在上；翻正须同时下移本体 40 保持非地端引脚在电源轨上，不能只改 rot。
- **netflag 朝向与直连优先（AGENTS 15/17，L-077）**：单脚—单 flag 默认单段直线，flag 本体必须背向最后一段来线（竖直来线按来向选 `rot0/180`，不得一律 rot0）；折线仅用于同网多脚汇树/分支、避障、共用电源符号/母线且直连迫使绕行等情形，并须记录理由。分页时不得为标签成列/躲字/“整齐”加折线，也不得为共用 1 个符号把不同侧 GND 长绕线硬串。
- **内部短接引脚 canonical（AGENTS 17，L-077）**：四脚轻触按键 SW1/SW2 的 1–2、3–4 各自内部短接；每组只取一个代表脚入网（SW1.1=EN、SW1.3=GND；SW2.1=IO9、SW2.3=GND），同组余脚显式 NC（`ncPins` + 落盘 `setNoConnect` 回读），外部不得重复并线/桥接。分页复制/重排不得丢失 NC 属性，也不得把 NC 脚重新写入 `nets[]`；expected 连接数按 canonical 计（内部短接余脚不计入必需连接）。
- **网络名不变**：跨页不得重命名网络；不得通过改名“制造”连通；必须用全局同名标签/netflag。
- **页名唯一且可读**：功能名 + 对象，如 `USB-C输入与主控`、`下游USB口`；页序按阅读/信号流顺序。
- **标题栏**：电路页 `showTitleBlock=false`；只保留一张专用明细页 `showTitleBlock=true`（硬约束 13）。
- **原位号**：分页后位号唯一且与原件一致；`copySchematicPage` 的全局重排必须映射回 `orig_des`。
- **不改变电气设计**：分页是结构重构，不是重新设计；网表必须等价。

### 7.2 建议的簇清单（USB 拓展坞候选）

| 簇 | 候选器件（待只读核对） | 说明 |
|---|---|---|
| USB-C 输入 | `USB1`、`R1/R2`、CC1/CC2 相关 | Type-C 输入与 CC 电阻 |
| 主控与晶振 | `U1`、`X1`、`C1/C2` | Hub 控制器、晶振、VDD 去耦 |
| 电源 | `U2`、`C3/C4` | VCC+5V→+5V 电源级 |
| 状态指示 | `LED1`、`R3` | 电源/LED 指示 |
| 下游 USB 口 | `USB2~USB5` 及各自去耦电容 | 四口下游接口 |

> 上表是候选，不是执行清单；去耦电容的精确归属、`U2` 放哪页、`LED1/R3` 放哪页必须按真实网表核对后写入 page-plan。

### 7.3 试点页方案（建议）

**2 页优先：**

| 页 | 簇 | 候选器件 | 说明 |
|---|---|---|---|
| P1 `USB-C输入与主控` | USB-C 输入、主控与晶振、电源、状态指示 | `USB1`、`U1`、`X1`、`R1/R2`、`C1/C2`、`U2`、`C3/C4`、`LED1/R3` | 上游与主控集中；具体电容归属待核 |
| P2 `下游USB口` | 下游四口 | `USB2~USB5`、下游去耦电容 | 四口接口集中 |

预计跨页网络：`+5V`、`GND`、`DP1~DP4`、`DM1~DM4`，可能含 `VCC+5V`。最终以 `netMap` 为准；如果跨页网络过多，优先调整簇归属或改为 3 页，不得重命名网络。

**3 页条件：** P1 在 2 页方案下仍明显拥挤，或单页簇超过 3 个且无法通过留白/框解决时，才评估：

- P1 `USB-C输入与主控`：USB-C、U1、X1、CC、VDD 去耦；
- P2 `电源与指示`：U2、C3/C4、LED1/R3；
- P3 `下游USB口`：USB2~USB5 及各自去耦。

## 8. 功能要求

| 编号 | 要求 | 验收/证据 |
|---|---|---|
| FR-01 | 只读盘点当前工程活动树、页、器件、引脚、网络、标签、图框、标题栏 | 只读 JSON；`getCurrentProjectInfo()`；`snapshot.js` |
| FR-02 | 生成功能簇清单；每簇给出名称、器件、边界网络、锚点/包围盒、置信度 | `cluster-map.json`；人工/规则复核 |
| FR-03 | 生成 `page-plan`：页名、页序、每页簇/器件、跨页网络、标题栏、期望计数 | `page-plan.json`；schema 校验 |
| FR-04 | 写前生成副本并保存完整备份；原件保持只读 | 副本 UUID/路径、备份校验；原件快照对比 |
| FR-05 | 分页落地使用已实测的 E22 路径：`copySchematicPage` + 前端 Primitive 删除/移动/创建 + 保存；ONLINE 不得用不持久的 Source 写 | 应用 JSON、回读源数据、save true |
| FR-06 | 副本位号必须映射回 `orig_des`；位号全局唯一；值/封装/属性不被分页改动 | 位号清单对比；`orig_des` 映射表 |
| FR-07 | 跨页网络必须用全局同名标签/netflag；网络名不变；电源/地遵循 netflag 规则（单脚—单 flag 直连、本体背向来线、就近/同侧）；内部短接脚按代表脚入网+余脚显式 NC，外部不并线 | 跨页网络表；`netMap` 逐键 0 diff；AGENTS 15/17/19⑩⑪⑬ |
| FR-08 | 分页后页名/页序/标题栏符合约束 13；电路页隐藏明细表，专用明细页保留 | `getSchematicPageInfo().showTitleBlock`；重开复核 |
| FR-09 | 运行全量验收：`netMap`、DRC、`wire-audit`、`wire-graph-audit`、`check-coincide`、`blind-check`、`round-accept`、`renderRegion`、重开；**并叠加 L-077 可读性/极性/内部短接机判（AGENTS 19 ⑩~⑮）** | 证据 JSON/PNG；`round-accept` PASS 或仅登记已知存量；新机判 0 违例；**真落盘/DRC 0/netMap 一致 ≠ 可读性/极性合格** |
| FR-10 | 页面内标签成列/成行、无重合、不压字、不悬空；导线几何按源 LINE 审计；netflag 本体不压线、单脚—单 flag 为单段直线（折线有理由）；电容非地端在上、GND 在下 | `blind-check`、`wire-audit`、`graph`、`coincide`、新 preflight/审计、渲染目检 |
| FR-11 | 生成器/脚本可重复执行或明确前置检查；失败不落盘、可回滚；preflight 覆盖 5 栅格/正交/组语义/冲突/重合/符号朝向/电容极性/直连/内部短接+NC/折线理由 | `preflight errors=[]`；幂等/恢复记录；AGENTS 19 |
| FR-12 | 文档回写：方法、坑、案例、证据和待办编号 | `docs/log.md`、`execution-plan.md`、`cli-playbook.md`/方法文档、`pending-flows.md`、`scripts/README.md` |

## 9. `page-plan.json` 建议 schema

```json
{
  "schema": "lceda-cluster-to-pages-v1",
  "project": {
    "sourceProjectUuid": "c963cd81…",
    "sourcePath": "…",
    "copyProjectUuid": "…",
    "copyPath": "…"
  },
  "strategy": {
    "pageCount": 2,
    "maxClustersPerPage": 3,
    "titleBlockPolicy": "only-detail-page"
  },
  "pages": [
    {
      "id": "P1",
      "name": "USB-C输入与主控",
      "clusters": ["USB-C输入", "主控与晶振", "电源", "状态指示"],
      "components": ["USB1", "U1", "X1", "R1", "R2", "C1", "C2", "U2", "C3", "C4", "LED1", "R3"],
      "crossPageNets": ["+5V", "GND", "DP1", "DM1", "DP2", "DM2", "DP3", "DM3", "DP4", "DM4"],
      "showTitleBlock": false
    },
    {
      "id": "P2",
      "name": "下游USB口",
      "clusters": ["下游USB口"],
      "components": ["USB2", "USB3", "USB4", "USB5"],
      "crossPageNets": ["+5V", "GND", "DP1", "DM1", "DP2", "DM2", "DP3", "DM3", "DP4", "DM4"],
      "showTitleBlock": false
    }
  ],
  "expected": {
    "netCount": 20,
    "connCount": 86,
    "drcTotal": 0
  }
}
```

要求：

- `pages[].components` 是原始位号（`orig_des`），不是副本临时位号；
- `crossPageNets` 必须能在 `netMap` 中逐项找到；网络名不得新造；
- `expected` 为参考值，最终以基线快照和 `netMap` 逐键 diff 为准；
- 实际 schema 可在实现时增字段，但不得改变上述语义。

## 10. 非功能要求

| 编号 | 要求 |
|---|---|
| NFR-01 | 可重复：同一 `page-plan` + 同一基线 + 同一脚本，结果可复现 |
| NFR-02 | 可审计：每步有调用、返回、源数据回读和前后快照 |
| NFR-03 | 可恢复：失败可从备份整体恢复；不得只回滚一部分 |
| NFR-04 | 无副作用：不修改原件、不删除旧备份、不覆盖原页 UUID（如使用新副本） |
| NFR-05 | 单写者：同一工程串行；不并发写；超时先只读探测，不盲目重跑 |
| NFR-06 | 性能：按页执行，避免逐段长循环导致 240s `invoke` 超时；分支组用整折线一次 `create` |
| NFR-07 | 兼容：`format validate` 历史最小记录采用 `--lenient true` 口径；严格错误数不得因本轮增加 |

## 11. 验收标准

### 11.1 文档本身

- 本文覆盖目的、范围、术语、角色、输入输出、分页规则、功能/非功能要求、验收标准、试点、风险；
- 明确“原件只读、副本执行、E37 不自动开工”；
- 给出首个试点的候选页方案和待确认项；
- 与现有 E22/P59/P60/P61、硬约束 13/14/15/16/17/18/19/20/21 对齐。

### 11.2 后续试点（不是本文档的完成条件）

1. 分页前后 `netMap` 逐键 0 diff（20 网络 / 86 连接；或按基线现场值）；
2. 分页后 DRC 0；
3. `wire-audit` / `wire-graph-audit` / `check-coincide` 全 0（已知非缺陷按历史记录 WARN 并说明）；
4. `blind-check` B2~B5 为 0；B1 仅允许已知 netflag Name 伪影；
5. 页名/页序/标题栏符合约束 13；`showTitleBlock` 只有专用明细页 true；
6. `renderRegion` 目检无压线、标签成列/成行、页面留白足够；并逐项确认：netflag 本体背向来线、单脚—单 flag 直连无无理由折线、去耦/滤波电容非地端在上且 GND 在下（本库 `pin1=(-20,0)` 时 `rot270`）、四脚内部短接按键仅代表脚入网且余脚显式 NC、无外部并线；
7. 重开复核（新会话/重开页）计数、DRC、netMap 一致；
8. 原件未被修改；副本可回滚；证据完整；
9. 方法/坑/案例回写文档。

## 12. 实施流程（用户确认 E37 后）

1. **只读评估**：确认原件可读/可导出整包；读取活动页、器件、网络、标签；
2. **生成簇清单**：输出 `cluster-map-draft.json`，标注不确定项；
3. **生成 page-plan 草案**：先 2 页，输出跨页网络清单与风险；
4. **用户确认**：页名、页序、簇归属、2 页或 3 页；
5. **准备副本**：导出/导入新副本，保存完整备份，采 `pre` 快照；
6. **分页落地**：按 E22 的页复制 + 前端 Primitive 流程；一页一个操作阶段，单写者串行；
7. **逐页验收**：`snapshot` → `wire-audit` → `wire-graph-audit` → `check-coincide` → `round-accept` → `renderRegion`；
8. **重开复核**：关闭/重开页或新会话；核对 `netMap`、DRC、页树、标题栏；
9. **审查**：五问、回写 `log`/`playbook`/`pending-flows`/`execution-plan`；提交；
10. **整理为通用能力**：若试点成功，再抽 `scripts/build/cluster_to_pages.py` 或等效生成器、模板和测试案例。

## 13. 现有工具映射

| 阶段 | 复用现有 |
|---|---|
| 基线/快照 | `scripts/audit/snapshot.js`、`scripts/audit/drc-dump.js` |
| 几何/电气审计 | `scripts/audit/wire-audit.js`、`scripts/audit/wire-graph-audit.js`、`scripts/audit/check-coincide.js`、`scripts/audit/blind-check.py` |
| 门禁 | `scripts/audit/round-accept.py` |
| 渲染/截图 | `scripts/audit/render-region.js`、`scripts/audit/render_page.py`、`scripts/audit/gui-shot.py` |
| 多页流程参考 | `docs/cli-playbook.md` P59/P60/P61；`scripts/build/uno_mp_layout_v3.py`、`uno_mp_layout_v4.py`、`uno_mp_layout_v5.py`；`scripts/build/uno-mp-apply-p*.js`；`scripts/audit/mp-verify.js`、`mp-reopen-verify.js` |
| 生成期断言/组合 | `scripts/lib/preflight.js`、`scripts/lib/preflight.test.cjs`、`scripts/lib/compose_code_file.py`、`scripts/templates/cluster-generator.src.js` |
| 历史基线/报告 | `design/snapshots/after-blind-fix.json`、`after-restore.json`、`after-fe-fix.json`；`design/uno-multipage-report-v5.md` |

**不重复造轮子**：`wire-audit` 已读源 LINE（E27/L-072），几何判据以 `wire-graph-audit` 为准；`round-accept` 已汇总门禁；不要新建另一套等价审计。

## 14. 风险与待确认问题

| 风险/问题 | 影响 | 处理 |
|---|---|---|
| 原件在云端、本机 `HALF_OFFLINE`，本地无完整 `.epro2` | 无法安全复制/回滚 | 先确认导出当前原件整包；不得用旧备份替代 |
| `copySchematicPage` 全局重排位号 | 可能删错器件/位号错位 | 以 `orig_des` 为保留判据；modify 时改回原位号 |
| 跨页网络过多 | 页面更难读 | 调整簇归属；2 页→3 页；不重命名网络 |
| 去耦电容归属不清 | 可能拆散电源完整性布局 | 只读网表核对；同 IC 同页 |
| 标题栏/页名 API 限制 | 页名/排序失败 | 沿用 E22/P59 的临时改名/复制后重排方法；先探测 |
| 分支组伪几何 | 审计假阳性 | 用源 LINE 口径；E27 已修 |
| 写超时/并发 | 残线/叠 Name | 单写者、整折线一次 create、超时只读探测 |
| 历史 `SCHEMA_REQUIRED` | 误判写坏 | 采用 `--lenient true`；严格计数不得新增 |
| 过度分页 | 页数多、跨页标签多 | 每页 2~3 簇；先 2 页试点，不追求页数 |
| netflag 本体压来线 / 单脚加折线（L-077） | DRC 0、netMap 正确仍不可读 | 按 AGENTS 15/17：本体背向最后一段来线；单脚—单 flag 单段直线，折线须有拓扑/避障理由并记录 |
| 四脚按键内部短接脚被外部并线（L-077） | 冗余连接、桥接段被 EDA 丢弃风险 | 登记 `internalConnectedPins`；每组代表脚入网+余脚显式 NC；外部不并线；按 AGENTS 17/19⑬ 机判 |
| 电容 rot90 上下颠倒（L-077） | GND 在上、正端在下，极性不合格 | 按 world pin 与网络判极性；本库 pin1=(-20,0) 用 rot270，挂电源轨下方；翻正同时下移 40，不能只改 rot（AGENTS 18/19⑫） |
| `expected` 自证循环（L-077） | 生成器把内部短接余脚都写进 nets，gate 奖励错误布线 | expected 按 canonical 连接生成（内部短接余脚不计入必需连接）；独立审计四类缺陷 |

**待用户确认：**

1. 是否登记并启动 E37（先只读评估，不直接写副本）；
2. 原件当前完整备份从何处取得；
3. 首个试点采用 2 页还是直接 3 页；
4. `U2`、`LED1/R3`、各去耦电容的归属；
5. 是否要求把“簇→页整理”最终做成通用生成器/Skill 模块。

## 15. 交付物与完成定义

**本文档交付物：** `docs/cluster-to-pages-design.md`（本文）。

**E37 后续交付物：**

- `cluster-map.json` / `page-plan.json`；
- 副本工程与分页操作脚本；
- pre/post 快照、审计、门禁、渲染、重开证据；
- `docs/log.md` 记录、方法文档/playbook、`scripts/README.md` 登记；
- 若试点成功：通用生成器或模板 + 至少一个可复现案例。

**完成定义（DoD）：**

- 上述验收标准全部满足；
- 原件未改，副本可回滚；
- 新坑与未验证项明确登记；
- 结论有调用/返回/证据支撑，不是“看起来更整齐”。
