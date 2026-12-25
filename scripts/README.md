# scripts/ —— 可复用操作集

本目录把「同一目的下的一系列操作」固化为脚本，避免每次对话重新拼 JS。
**所有脚本都用 `--code-file` 调用**，不用 `--code`（避免转义地狱、便于 review 和版本控制）。

```bash
cd "D:/Applications/IDEs/lceda-pro" && \
timeout 500 ./lceda-pro.exe invoke --session <sid> --timeout 450000 \
  --code-file "D:/666Workplace/LCEDA-Pro/scripts/audit/wire-audit.js" \
  2>&1 | grep -v NODE_OPTION > "D:/666Workplace/LCEDA-Pro/design/audit.json"
```

统一约定：

- 输出是信封 `{"ok":true,"value":{...}}`。**`ok:true` 只代表 JS 跑完了**，要检查 `value` 内容。
- 会话必须**已打开目标原理图页**（脚本内部会 `waitForAllDocsConsistent`，但不会自己 `openDocument`）。
- 会话选择：**以该文档为主的会话**。在 PCB 会话里读原理图网表会返回空串（见 playbook P1）。

---

## render/ · 取画面（**唯一可信的截图方式**）

### `design/analyze-overlap.py` —— 文字压图形判定（像素三态）★P45

CLI 没有字符包围盒，只能渲染后按固定配色分离图层再量接触。

```bash
python design/analyze-overlap.py design/shots/ov-led.png --dilate 2
# → {"touchPixels":{"wire":112},"intrusionRatio":0.015,"sides":{"right":112},"verdict":"OVERLAP"}
```

| 判定 | 条件 |
|---|---|
| `CLEAR` | 零接触 |
| `EDGE` | 只碰 `pin`（引脚端点灰点），正常 |
| `OVERLAP` | `sym`/`wire`/`fill` 接触 ≥ max(6, 文字像素×0.5%) |

纯 stdlib 解 PNG（不装 PIL）。`--dilate` 控制膨胀半径，默认 2。
配色表与局限（整图混算不能自动归属到具体标签）见 P45。

### `audit/render-region.js` —— 源数据直出区域渲染（主力）

```bash
... --code-file scripts/audit/render-region.js \
    --args '{"region":{"minX":60,"minY":560,"maxX":520,"maxY":800},"width":1600}'
# 落盘
python design/save-shot.py design/render1.json design/shots/xxx.png
```

- 走 `sch_Document.renderRegion`，**不经过 UI 光栅化**，永远反映当前数据。
- 返回 `{ok, value: File}` —— **和 CLI 信封同构，要再剥一层**。
- `region` 单位 10 mil；坐标是**原理图坐标**（不是屏幕像素）。
- 背景透明，深色主题下看着像黑底，不是失败。
- 默认 `projectId=460ca605…`、`Schematic1`、`P1`，换工程要传参。

> **不要用 `getCurrentRenderedAreaImage` 当证据**：会话失去前台焦点后它会**冻结**，
> 连截多帧字节完全相同（P23）。缩放接口的返回值会变，图像不会变 —— 极易误判。

### `audit/select-shot.js` / `shot2.js` / `shot3.js` —— 定位图元的中间产物

先 `doSelectPrimitives([id])` 再 `zoomToSelectedPrimitives()`，用来**拿 bbox**（返回值是
`{left,right,top,bottom}`，可直接喂给 `render-region.js`）。截图部分不可信，只取 bbox。

### `audit/locate-labels.js` —— 标签 ↔ 导线距离

给定标签名，列出锚点到最近导线的距离（`d=0` 才是"压住"）。

### `audit/dump-net-geom.js` —— 按网络导出完整几何

`--args '{"nets":["CC2","DP","DM"]}'`。用于回答"这根线到底怎么走的、挂了几个 `Name` 属性"。

### `audit/dump-all-wires.js` —— 全量导线几何

与 `design/orig-wires.json` 做逐根 diff，定位"哪几根被改过"。

> **注意**：段数只能用来发现「某根线被改过」，**不能**用来推断改动范围。
> `add` 与 EDA 存储都会插入零长段和回折段，段数天然偏多（playbook P30）。

### `audit/dump-wire-attrs.js` —— 单根线的全部属性 + 完整几何

```bash
... --code-file scripts/audit/dump-wire-attrs.js --args '{"ids":["e1664"]}'
```

回答「这根线上到底挂了几个网络名、分别叫什么、坐标在哪」，同时回读全部段。
修「一根线挂多个网名」前必跑——**名字不猜，全从属性里读**（playbook P29/P25）。

### `audit/dump-power-attr.js` —— 电源/地符号的属性归属

按 `GND / +5V / DPx / DMx / CCx` 聚合所有 Name 类属性 → `parent` 线 id，
直接输出 `multiNameWires`（一根线挂多个名字的清单）。

**这是「电源对地短路」最快的定位入口**：不用逐根看几何，先看谁挂两个电源名。

---

## audit/ · 只读检查

### `audit/dump-page-source.js` + `audit/sch-source-audit.py` —— 源记录通道：分区框 / 导线样式

`schematic-brief` 拿不到分区框（RECT）样式和导线 `strokeColor/strokeWidth`，这两类只在源记录里。

```bash
# 采集（只读）：先激活图页
lceda-pro invoke --session <sid> --code-file scripts/audit/dump-page-source.js \
  > design/<proj>/evidence/<page>-source.json
# 审计（离线）
python scripts/audit/sch-source-audit.py --source design/<proj>/evidence/<page>-source.json \
  --out design/<proj>/evidence/<page>-bx.json
```

**用途**：判 `SCH-BX-01`（分区框 2–4 个，0 个即 error）、`SCH-BX-02`（样式 `#4A7EBB`/`SHORT_DASH`/宽 1/圆角 6）、`SCH-BX-03`（器件须在某框内）、`SCH-BX-04`（框间距 ≥15）、`SCH-WR-STYLE-01`（非默认样式导线计数）。
**判据**：源记录每行 `{"type":"X",...}||{...payload...}|`；**源 y = −brief y**（实测 brief (470,455) ↔ 源 (470,−455)），本脚本只在源坐标内自洽比较，不跨通道拼。实测 H750 驱动板 P1/P2 两页 `RECT=0`，即 `SCH-BX-01` error 的直接依据。**限制**：RECT 样式字段名尚无真实样本 → 缺字段时输出 UNVERIFIABLE 而不是 PASS；源记录 `WIRE` 不含网络名，无法把 LINE 归到电源网。

### `audit/sch-frame-check.py` —— 原理图图框/安全区/标题栏禁布区审计（离线，只读 brief）


输入 `schematic-brief.js --args '{"detail":true}'` 的输出，判 6 条 `SCH-SH` 规则：图框存在与原点、安全区、标题栏禁布区（点 + 线段穿越双判）、页名格式、页密度、标题栏可见性。

```bash
python scripts/audit/sch-frame-check.py --brief design/<proj>/evidence/<x>-brief-detail.json \
  --out design/<proj>/evidence/<x>-frame.json
```

**用途**：补 `schematic-page-rules-audit.py` 不管的"页级/框级"几何；结果可作为 `schematic-lifecycle-gate.py --kind report` 的 `rules` 类证据。
**判据**：退出码 0 = 无 error（warn 允许）、1 = 有 error、2 = 输入不可读；`--strict` 让 warn 也算失败。图框尺寸用本项目实测 **1170×825**（ref 文档 1169×827 差 1~2 单位，以实测为准）。两条实现纪律：① **几何判定只取 `visible=true` 的图元**——隐藏属性标签会造成成批假阳性（H750 实测误报率 67%，见 `docs/log.md` L-232）；② **禁布区必须同时判点与线段穿越**，只判端点会漏掉两端在区外、中段横穿标题栏的导线。分区框（RECT）与图框规格（Border/Device）**无法从 brief 判定**，报告里须列 UNVERIFIABLE。规则正文见 `docs/sch-rules.md`，机读表见 `rules/sch-rules.yaml`。

### `audit/list-projects.js` —— 工程树盘点（工程 + 文件夹归属）

列出当前团队全部工程：uuid / 名称 / 描述 / `folderUuid` / 协作模式 / 是否当前工程，外加所有文件夹与层级。

```bash
lceda-pro invoke --session <sid> --code-file scripts/audit/list-projects.js
```

**用途**：清点同名工程（原件 / 副本 / 备份）、确认哪个能删、移动工程前后对照。
**判据**：`getAllProjectsUuid` 必须**位置传参**，传对象静默返回 0 条（P34）。未打开工程时可传 `--args '{"teamUuid":"..."}'`（本机 PowerShell 直接调用报 `INVALID_ARGS`，改用 Python `subprocess.run([... '--args', json.dumps({...})])` 实测成功）；`getProjectInfo.folderUuid` 可能为空，脚本已逐个调用 `getAllProjectsUuid(teamUuid, folderUuid)` 反查成员。2026-12-19 在线实测：团队 29 工程、7 文件夹（L-067）。

### `audit/probe-empty-wires.js` —— 无名导线（`net == ''`）普查

```bash
... --code-file scripts/audit/probe-empty-wires.js > design/empty-wires-probe.json
```

回答三件事：两端搭在哪些引脚（含 `pinName`）、是否已进网表（`$1N<wireId>` 形式）、`ORPHAN` 还是 `CONNECTED_UNNAMED`。

**关键认知**：`net` 为空 ≠ 悬空。EDA 给「已连通但未命名」的网络自动取名 `$1N<首根导线 id>`，
所以命名任务的真实范围是 `CONNECTED_UNNAMED`。本轮 7 根里 5 根属于这类；
另 2 根是**电源符号定网**的线（GND 符号通过 Global Net Name 定网），`net` 字段本就该空，也无法命名。

### `audit/region-dump.js` —— 矩形区域「导线段 + 引脚 + 器件」三联清单

```bash
... --args '{"region":{"minX":795,"minY":330,"maxX":905,"maxY":390}}'
```

每根线带 `segKinds`（`ORTHO / DIAGONAL / ZERO`）与 `badSegs`，引脚带 `pinName` 与网表归属。
**用途**：判定一根线是「正常接线 / 垃圾残留 / 重复接地」。斜线、零长、回折一眼可见。

### `audit/drc-dump.js` —— DRC 条目明细 + 导线 net 全表

```bash
... --code-file scripts/audit/drc-dump.js > design/drc-now.json
```

**为什么不能只看数量**：基线 1 warn 是 `CHECKFLOATPIN`（已知可接受）。总数 1→2 时，
不看 `type/rule` 分不清是新增问题还是旧问题拆条。判据一律是**条目集合 diff**。

### `audit/diff-nets.py` —— netMap 逐键比对（带重命名归一）

```bash
python scripts/audit/diff-nets.py design/snapshots/clean-baseline.json \
       design/snapshots/clean-after-naming.json \
       --rename '$1N922=VDD33,$1N927=VDD18,$1N998=XOUT,$1N1019=XIN,$1N2828=LED_A'
# → nets 20 vs 20 | pins 86 vs 86 | diff keys: 0
```

**为什么需要 `--rename`**：命名类改动会替换网络键，直接比键集合会把「纯改名」误判成「网络消失 + 新增」。
**shell 坑**：`$1N` 写在双引号里会被当位置参数展开 → `--rename` 的值必须用**单引号**。

### `audit/blind-check.py` —— 不看历史快照的「图纸自洽」盲检 ★P49

```bash
python scripts/audit/blind-check.py design/snapshots/after-blind-fix.json
```

只读当前快照，判 B1~B5：`ORPHAN`(父级失效) / `OFFWIRE`(标签脱线) / `CLASH`(异网标签过近) /
`COLUMN_IRREGULAR`(同列不齐) / `UNNAMED`(net 空)。**不加载任何基线**——模拟「不知道之前长什么样」。
B4 按 y 间隔 > 20 分「连续组」再判（整列混桶会误报，P49）。

### `audit/scan-overlap.sh` + `scan-overlap.py` —— 全页分块像素判重叠（盲检的定位步）

```bash
bash scripts/audit/scan-overlap.sh <sessionId> design/bc-blocks 4 3
python scripts/audit/scan-overlap.py design/bc-blocks
```

全页 `(50,90)-(960,740)` 分 4×3 块逐块 `renderRegion` → `analyze-overlap.py`，按 `touchPixels` 排序。
**判读分层**：`pin` 接触（标签锚点贴灰色引脚点）**正常**；`sym`/`wire` 接触才是真压图形。
最高分块缩 region 复看真实画面。

### `audit/wire-audit.js` —— 导线与网络标签综合审计（主力）

**一次调用回答 8 个问题**，改动后必跑。

| 检查项 | 输出字段 | 为什么重要 |
|---|---|---|
| 导线/段数量 | `doc.wireCount / segCount` | 与基线比，能立刻发现"少了/多了" |
| 共线重叠 | `overlap.same / diff` | 异网络重叠 ≈ 短路 |
| T 接（端点落中段） | `tJunction.diff` | 会产生意外连通 |
| 端点-端点重合 | `endpoint.diff` | 静默连通，最容易漏 |
| 异网络交叉 | `crossing.diff` | 视觉问题；无节点不连通，但埋隐患 |
| **引脚中段接触** | `pins.midCross` | E27 起读源 LINE：单段线看两端点，多 LINE 分支组的段端点均视为合法接线点；只有线段中段压引脚才计入（见下） |
| **差分极性短路** | `diffPairShort` | 硬判据：同一网络内同时有 D+ 与 D- |
| 导线 net 与网表背离 | `wireNetVsNetlist` | 导线标着 DP、网表里却没这个网络 |
| 标签悬空/压线 | `labels.dangling / diffNetRectHit` | 电气距离用父图元坐标；文字框为估算 |
| 网络→引脚映射 | `netMap` | **判断"逻辑连接变没变"的唯一依据** |

**折点压引脚为什么最危险**：导线端点接引脚是正常的；但一根折线**中间的拐点**落在引脚坐标上，该引脚就被并进这根线的网络。
`add` 接口文档明确说"导线从连接点上穿过不会连通"，但**拐点本身是某段的端点**，所以会连通——这是文档措辞与实测行为的差异，已记入 playbook P21。

> **E27 更新（2026-12-20 L-072）**：`wire-audit.js` 的几何已改读 `sys_FileManager.getDocumentSource('active')` 的 `LINE` 记录，不再使用分支 WIRE 组会拼出伪斜线的 `getAll().line`。多 LINE 分支组的段端点（含分支节点）按合法接线点处理，只有线段中段压引脚才计入 `pins.midCross`；单段线仍看两端点。`doc` 新增 `sourceSegCount` / `geometrySource`（`segCount` 保留原 API 值以兼容旧读数）。P1/P2 `midCross` 14/23→0，P3/P4 不变，netMap 不变。

**用法与判读**：

```bash
# 1) 改动前存基线（CLI 默认激活页可能不是目标页；建议显式指定 pageUuid+projectId，snapshot/wire-audit/check-coincide/wire-graph-audit 均支持）
... --code-file scripts/audit/wire-audit.js --args '{"pageUuid":"1ea7c759aced6d86","projectId":"50890104b60a4ad58b9ec7504028c606"}' > design/audit-base.json
# 2) 改动后重新跑
... --code-file scripts/audit/wire-audit.js --args '{"pageUuid":"1ea7c759aced6d86","projectId":"50890104b60a4ad58b9ec7504028c606"}' > design/audit-after.json
# 3) 比对：netMap 逐键 diff + 各类计数不增加（预期网络合并/迁移时用 round-accept.py --allow-net-diff N 并人工逐条解释）
```

`netMap` 的键是网络名、值是 `位号.引脚` 数组。**这是验收的唯一硬标准**：
网络数、引脚连接总数、每个网络成员，改动前后必须可逐项解释。

### `audit/check-coincide.js` —— 布局规范 P53 只读检查（引脚端点/网络标签坐标重合）

```bash
... --code-file scripts/audit/check-coincide.js [--args '{"tol":0.01,"pageUuid":"...","projectId":"..."}']
# → {ok, pinCount, labelCount, pinCoincidences:[], labelCoincidences:[], allowedAxisAligned:{pinSameXOnly,pinSameYOnly}}
# 传 pageUuid+projectId 时先激活目标页（L-060 实测 CLI 默认激活页可能是其他页）
```

判据：对所有元件引脚端点两两、对所有**网络标签**两两算 `(dx,dy)`，`|dx|<=tol && |dy|<=tol` 即违规（P53）；
仅共行/共列（单轴为 0）不算违规，只计数。网络标签口径：`key==='Global Net Name'` 或 `key==='Name' && parent ∈ 导线 id`
（器件自身的 `key=Name` 属性 x/y 可能是 0 占位，必须排除）。UNO R3 实测：150 引脚 / 137 网络标签 / 0 违规。

### `audit/verify-uno-cluster.js` —— 元件簇整理落盘复核（重开标签页/新会话）

```bash
# 在用户窗口 closeDocument(tabId) + openDocument(page) 后跑（同工程第二窗口受 P2 限制读不到）
... --code-file scripts/audit/verify-uno-cluster.js
# → {comps:31, wires:137, rects:8, texts:9, nets:38, conns:137, drcN:0, netMap:{...}}
```

判读：rects=8、texts=9（1 主标题 + 8 簇标题）、wires=137、DRC 0 且 netMap 对 `snapshots/pre-boxes.json` 逐键 0 diff。
注意：同一工程用户窗口开着时，新开 headless 会话复现 P2（`openProject` true 但 `openDocument` not ready / `getAll` 0），须重开用户窗口标签页验收。

### `audit/verify-uno-fresh.js` —— 独立新会话复核 UNO 落盘（P57 验收法）

```bash
# 在任何新开 headless 会话里跑（openProject UNO -> openDocument P1 -> 计数）
... --code-file scripts/audit/verify-uno-fresh.js
# → {open:true, comps:31, wires:137, nets:38, conns:137, drcN:0}
```

判读：新会话（新进程）重开工程后 wires/nets/conns/DRC 与落盘前一致才算持久化完成；同会话 `save()`/回读不算。

### `audit/e14-report.js` + `audit/e14_summarize.py` —— E14「器件相对坐标 + 网络相关性」核查

```bash
... --code-file scripts/audit/e14-report.js > design/uno-e14-data.json     # 数据采集（只读）
... --code-file scripts/audit/check-coincide.js > design/uno-coincide.json
... --code-file scripts/audit/wire-audit.js > design/uno-wire-audit.json
python scripts/audit/e14_summarize.py   # → design/uno-e14-report.json / .md
```

- `e14-report.js`：器件 x/y/引脚端点（SCH 图纸单位）、`checkComponentOverlaps()` 原始返回、`netMap`、每器件引脚网络归属、计数与 DRC。
- `e14_summarize.py`：以 U1 中心为**参考锚点**（同 `move-cluster.js` 的 anchor 语义）输出位置核查表（相对坐标/引脚包围盒）+ 去耦归属表（电源轨+GND / 非去耦功能电容 / 异常）+ 判据清单 + PCB 侧说明。
- 判据：无器件 AABB 重叠；每颗去耦电容两端分属电源网+GND；无悬空/同网；引脚/标签坐标无重合；DRC 0。
  注意 `checkComponentOverlaps()` 只查器件 AABB，不查导线/标签（E14 ②），所以要同时看 `wire-audit.js` 与 `check-coincide.js`。

### `audit/pin-endpoint.js` —— 引脚对位（已被 wire-audit 合并）

保留用于单独排查"某根线的端点到底搭在谁身上"。日常用 `wire-audit.js`。

---

## fix/ · 写操作

### 命名类三件套（2026-12-15）：先试 `modify`，不行再重建，零长线用标签

按「改动面从小到大」排序，**不要一上来就重建几何**：

| 脚本 | 适用 | 关键判据 |
|---|---|---|
| `fix/set-wire-net.js` | 几何全正交，只改网络名 | `modify(id,{net})` → 回读 `net` 对且**段数与坐标逐段不变** |
| `fix/rewire.js` | 含斜线段（`modify` 静默失败）或要改路径 | 删后 `find(id)===null`；新线端点与原线**首尾坐标一致**；**标签 id 会变，必须重读**（P48） |
| `fix/add-netlabel.js` | 零长导线（两脚坐标重合）、孤立线 | 网表里 `$1Nxxx` 消失、目标网络成员正确、网络/连接数不变 |
| `fix/move-netlabel.js` | **只挪标签锚点**（方向 1，电气零风险） | `netDiff = 0` + `parent` 不变；`onWireAfter` 为空也不影响网络（P46） |
| `fix/set-label-align.js` | 改文字展开方向（`alignMode` 1~9，`null` 写不进去） | 回读 `align === 目标`；渲染复判 `analyze-overlap.py` |
| `fix/move-component.js` | 移动器件（方向 2） | 引脚跟随 = true；**导线不跟随**、连接数会掉 → 必须配套重画导线（P47） |
| `fix/move-cluster.js` | **局部电路整体平移**：器件 + 导线 + 导线上标签同步移位 | 器件/引脚位移=目标；导线 `remove+add` 后几何=旧几何+位移；标签锚点/旋转/可见性复原；`netMap` 逐键 0；收尾自动 `sch_Document.save()`。**预检零长导线会拒绝**（`ZERO_LENGTH_WIRE`，不能 add 重建；零长线应改用「电源符号外移 10 + 显式 net 导线」而非空 net stub，见 P52）。参考坐标 `anchor`+`target` 必须成对给：`anchor` 支持 `bbox-min`/`bbox-center`/组件 id/`{x,y}`/`[x,y]`，`target` 支持 `{x,y}`/`[x,y]`，返回 `anchorInfo.relative` 与 `anchorCheck`；只给一个报 `ANCHOR_TARGET_BOTH_REQUIRED` |

```bash
... --code-file scripts/fix/set-wire-net.js    --args '{"items":[{"id":"e922","net":"VDD33"},{"id":"e927","net":"VDD18"}]}'
... --code-file scripts/fix/rewire.js          --args '{"id":"e998","segs":[[805,360,895,360],[895,360,895,375],[895,375,889,375]],"net":"XOUT"}'
... --code-file scripts/fix/add-netlabel.js    --args '{"net":"LED_A","x":890,"y":585}'
... --code-file scripts/fix/move-netlabel.js   --args '{"id":"e935","x":825,"y":350}'          # 或 dx/dy，加 "dryRun":true 只算落点
... --code-file scripts/fix/set-label-align.js --args '{"id":"58051299ed6cb3e9","align":1}'
... --code-file scripts/fix/move-component.js  --args '{"des":"R3","dx":-5}'                   # 实验后必须移回
... --code-file scripts/fix/move-cluster.js    --args '{"components":["e2654","e2719","e2733"],"wires":["e2730","e2744"],"dx":400,"dy":0}'  # 局部整体平移
... --code-file scripts/fix/move-cluster.js    --args '{"components":["e2654"],"wires":["..."],"anchor":"bbox-min","target":{"x":1220,"y":635},"dryRun":true}'  # 按参考锚点落位（dryRun 只算位移）
```

**组合范式：把一列网名排整齐**（`e1019` 的实战，P48）

```bash
# ① 重画成直角，端点落在两个引脚上（U1.16 → X1.2）
... --code-file scripts/fix/rewire.js        --args '{"id":"e1019","segs":[[805,370,830,370],[830,370,830,375]],"net":"XIN"}'
# ② 重读标签表拿新 id（旧 id 已随旧线删除），③ 平挪到对齐列
... --code-file scripts/fix/move-netlabel.js --args '{"id":"<新id>","x":815,"y":370}'
# ④ 渲染复判文字有没有压图形
python design/analyze-overlap.py design/shots/xxx.png --dilate 2
```

**注意事项（本轮全部踩过，详见 P39~P42）**：

- `set-wire-net.js` 的 `verify` 会做部分成功判定：批量里有的生效、有的静默失败是常态，**逐根看** `verdict`
- `rewire.js` 的 `remove` 必须带完整 options（只传 id 会 `PARAM_REQUIRED`，而 `add` 照常成功 → 新旧并存脏数据）
- **`rewire.js` 会换掉挂在旧线上的标签 id**：旧标签随旧线删除，EDA 自动重建一个同名标签挂到新线，
  初位 = **新线首段中点**（P48）。所以重画后**重新读标签表拿新 id**，不要拿旧 id 再操作；
  想让标签落在对齐列，要么设计首段长度、要么随后用 `move-netlabel.js` 平挪（零风险）
- `rewire.js` 后**一律跑一次 DRC**：`NETOBJECTONGRID` 与「首段中点是否 10 栅格」**不是简单对应**
  （中点 847 报过，817.5 没报），不能凭规则预判，报了再调首段长度（P42/P48）
- `add` 会自插零长段/回折段，段数小幅膨胀属正常（P30）；反过来，把回折线改直会让**段数下降**（`e1019` 173→171），
  段数变化本身不是判据，`netMap` 逐键才是

### `fix/save-doc.js` —— 显式 `sch_Document.save()` + 落盘回执 ★写后必做（P54）

```bash
... --code-file scripts/fix/save-doc.js
# → {saveRet:true, compCount, wireCount}
```

为什么需要：Source 写操作（`Wire.add/remove`、`removeNetLabel`、`setNoConnect`、`Component.update` 等）后不显式 save，
重载/重启可能丢改动——UNO 实测 build-b/c 从未 save，重载后 137 根导线全失、磁盘 `.epru` 只有 COMPONENT/ATTR/TEXT。
持久化证据看 `sys_FileManager.getDocumentSource(docUuid)` 里的对象计数（导线看 `WIRE`/`LINE`），不能只看内存 `getAll()`。
提交前/构建后：写操作 → `save-doc.js` → 重读源数据/网表/DRC。

> **云端（ONLINE）工程例外（P57）**：`ONLINE` 模式下 `sch_SourcePrimitiveWire.add/remove`、`removeNetLabel`
> 即使 `save()` 返回 true 也**不落盘**（换会话/重开标签页还原）。云端工程写导线/标签必须用前端
> `sch_PrimitiveWire.create/delete`、`sch_PrimitiveAttribute.modify`、`sch_SourcePrimitiveComponent.update`；
> 验收必须新开会话（`session close --destroy` 后 `open --headless true`）或重开标签页重读，同会话回读与 `getPersistState` 都是假阳性。

### `fix/remove-orphan-wires.js` —— 按 ID 删导线（参数化，带安全闸）

```bash
... --args '{"ids":["e998"]}'                   # 默认只删 net 为空的线
... --args '{"ids":[...],"allowNamed":true}'    # 有网络名的线必须显式放行
```

逐个回读确认线真的消失（没消失记 `STILL_PRESENT`，不往下走），回填删后 `wireCount` 与剩余空名线。
**删除不可逆**（只能整体重导入）→ 删完必须跑 `wire-audit.js` 比 `netMap`。

### `fix/set-nc.js` —— 悬空引脚打 / 取消 No-Connect（数据驱动）

```bash
... --args '{"fromDrc":true,"designators":["USB2","USB3","USB4"]}'
```

目标直接从 DRC 的 `CHECKFLOATPIN.primitives` 取（免手抄 10 个 id），自动跳过**已有网络**的脚。
判据只能是 **DRC 条目变化**：本轮 1 条（10 脚）→ 0 项；`netMap` 逐键不变（NC 不改电气，见 P43）。

### `fix/move-projects.js` —— 建文件夹 + 把工程移进去（可逆）

```bash
lceda-pro invoke --session <sid> --code-file scripts/fix/move-projects.js \
  --args '{"folderName":"USB拓展坞·AI副本","projectUuids":["d458c680…","460ca605…"]}'
```

- 幂等：同名文件夹已存在则复用，不重复创建
- 记录每个工程移动前的 `folderUuid`，便于移回
- **回退**：`moveProjectToFolder(uuid)` 省略第二个参数 = 移回团队根目录
- **判据（必须用这条）**：`getAllProjectsUuid(teamUuid, folderUuid)` 含目标工程 = 成功。
  `moveProjectToFolder` 的 `true` 与 `getProjectInfo().folderUuid` **都不可信**（P34）

### 铁律：`modify` 不能用来精确还原
实测结论（见 playbook P18）：

> **补充（2026-12-15，P40）**：铁律针对的是「用 `modify` 改**几何**」。
> `modify(id, {net})` **只传 net 不传 line** 时不会碰几何 —— 实测改后段数与坐标逐段一致，
> 是命名类改动的首选路径；只有导线含斜线段或为零长线时它才静默失败。

| 接口 | 行为 | 能否精确还原 |
|---|---|---|
| `sch_PrimitiveWire.modify(id,{line,net})` | **合并段**：旧段保留、新段叠加 | ❌ 会残留支线、产生重复段，甚至丢失垂直段 |
| `ISCH_PrimitiveWire.setState_Line()` | 在 Source 层**无效**，前后一致 | ❌ |
| `sch_SourcePrimitiveWire.remove` + `add` | 删除旧组、按段精确写入 | ✅ **唯一可靠** |

`line` 格式两种都接受，但含义不同：
- `Array<Array<number>>`（**推荐**）：每段一个数组，`[[x1,y1,x2,y2],[x2,y2,x3,y3]]`
- `Array<number>`：整个折线扁平传入，**会被当成单段**，多折线会写歪

相邻点必须水平或垂直。斜线段会报 `WIRE_GEOMETRY_INVALID`。

### `fix/fix-e1202*.js` —— 梳状短接的定点修复（2026-12-13，已完成）

三支脚本是同一次修复的三轮，按顺序连着跑，每轮后跑 `wire-audit.js` 比 `netMap`：

| 脚本 | 干什么 | 为什么需要 |
|---|---|---|
| `fix-e1202.js` | 删掉 15 段梳子，重建 `[[115,645,145,645]] net=DP` | 竖线在 CC2/DP/DM 三处造出 junction |
| `fix-e1202-p2.js` | 补 `[[115,635,…]]`、`[[115,655,…]]` 两根命名桩 | 梳子吃掉的是**三根**桩，只补一根 → 连接数少 2 |
| `fix-e1202-p3.js` | 两根桩 net 对调（635→DM、655→CC2） | 第一轮按图形顺序推断，B5/B7 贴反（P25） |

**这三支脚本的复用价值不在坐标，在于「迭代 + 每轮验收」的形态**：p1 让网络数回 20 但连接数 84，
p2 让连接数回 86 但成员互换，p3 才逐键一致。任何一轮停下都会留下一个"看起来好了"的坏工程。

### `fix/fix-e1664.js` + `fix-e1664-p2.js` —— 一根竖线串起 4 个网名（2026-12-13，已完成）

| 脚本 | 干什么 | 为什么需要 |
|---|---|---|
| `fix-e1664.js` | 删掉 `e1664`（21 段竖线），按基线 add `GND`/`DP4`/`DM4` 三根短桩 | 竖线把 GND/DP4/DM4/+5V 串成一条（电源对地短路） |
| `fix-e1664-p2.js` | `+5V` 改用**全直角**等效折线 | 基线几何含斜线 → `WIRE_GEOMETRY_INVALID`（P31） |

**两轮的差别只有一件事**：`add` 只能画正交线，基线里的斜线要换成直角路径，
只要**端点集合不变**就电气等价。修完用 `netMap` 逐键确认。

### `fix/restore-wires.js` —— 按备份几何还原（历史，勿再直接用）

v3 版。**已验证 `modify` 语义不可靠，此脚本产出的结果不正确**，保留作为反例与差分来源。
真正可用的几何来源是 `design/orig-wires.json`。

### `fix/rebuild-wires.js` —— remove + add 重建（正确范式）

用 `design/restore-list.json` 的段数组逐根删旧建新。**但注意**：它依赖的 `orig-wires.json`
从 `.epru` 的 `lineGroup` 解析而来，**只覆盖 57 根中的 53 根**，缺的 4 根会导致断线（实测 GND 少 8 脚、+5V 少 5 脚）。

因此脚本可用，但**必须在执行后用 `wire-audit.js` 对比 `netMap`**，连接数不能下降。

### 可靠的"整体回滚"手段

当手工改线已不可靠时，**从 `.epro2` 备份重新导入**是唯一 100% 正确的回滚：

```js
// 把备份 base64 传入，构造 File 后导入为新工程
const r = await eda.sys_FileManager.importProjectByProjectFile(
  file, 'EasyEDA Pro', undefined,
  { operation: 'New Project', newProjectOwnerTeamUuid: '<团队>',
    newProjectName: 'usb-hub-ai-restored',
    newProjectFriendlyName: 'USB拓展坞-AI修复验证' }
);
```

实测结果：导入后 `57 导线 / 173 段 / 20 网络 / 86 连接 / 8 交叉 / 0 短路`，与最初基线完全一致。

---

## repo/ · 推送与网络诊断

这台机器走 Clash TUN，**「上不去 GitHub」几乎每次都是节点问题，不是 git 配置问题**。
两个脚本配合用：先查节点真实存活，再推。

### `repo/mihomo.ps1` —— 直连代理内核（走命名管道）

Verge 的控制接口只开在命名管道 `\\.\pipe\verge-mihomo`，**TCP 9097 根本不监听**，
所以 `curl http://127.0.0.1:9097/version` 永远连不上。必须用 `NamedPipeClientStream`。
另外响应是 `Transfer-Encoding: chunked`，需要手写 chunk 解码，否则 `ConvertFrom-Json` 报「无效的 JSON 基元」。

```powershell
powershell -File scripts/repo/mihomo.ps1 -Action status
# 输出每个策略组的 now、每个节点的 alive 与 delay
```

典型故障长这样（这就是本次实际输出）：

```
[Proxies] type=Selector now=🇭🇰 香港01 Hysteria2 delay=0     ← 选中一个是死的
  5. alive=False delay=0      🇭🇰 香港01 Hysteria2
  6. alive=True  delay=55     🇭🇰 香港02 Hysteria2
  7. alive=True  delay=67     🇯🇵 日本01 CloudFront
```

切到活节点：

```powershell
powershell -File scripts/repo/mihomo.ps1 -Action switch -Group Proxies -Node '🇭🇰 香港02 Hysteria2'
```

单点测延迟：`-Action delay -Node '<节点名>'`

### `repo/push.sh` —— 等到可达再推

```bash
bash scripts/repo/push.sh 600     # 最多等 600 秒，每 5 秒探测一次
```

判据是「能拿到任意 HTTP 响应码」（含 301/403），不是 200——**403 说明链路通了、只是没带认证**。

---

## 从 `.epro2` / `.epru` 读原始几何

`.epro2` 是 zip；解包后 `.epru` 是**多个 JSON 用 `|` + 换行分隔**的文本（不是 zip、不是单个 JSON）。
分隔符不规则，**用括号平衡扫描**最稳：

```python
# 逐字符跟踪 {} [] 深度，处理字符串与转义，深度归零即一个对象
# 得到 7073 个对象；其中导线的几何在 {"startX","startY","endX","endY","lineGroup"} 上
# lineGroup 就是导线 id（如 e633），y 需取负（epru 与画布 Y 轴反向）
```

已知局限：`type:"WIRE"` 有 57 个，但带几何的 `lineGroup` 只有 53 个，**剩 4 根取不到**。
所以 epru 适合做**差分比对**（哪些线被改过），不适合做**完整重建**。

---

## 标准闭环（改动 → 验收 → 修复 → 复验）

```
① 基线    wire-audit.js  → 存 audit-base.json（含 netMap）
② 改动    任何写操作，逐条记 log
③ 复验    wire-audit.js  → 存 audit-after.json
④ 判据    网络数 / 引脚连接数 / 每个网络成员 三项逐项比对
          diffPairShort 必须为 0
          交叉、重叠、T接、端点重合 不增加
⑤ 修复    不一致 → rebuild-wires.js 或整体重导入
⑥ 再复验  回到 ③，直到与①一致
```

**跳过 ④ 直接说"改好了"，就是踩坑的开始。** 本轮实测中，手工重建把差分短路修好了，
却让 GND 少了 8 脚、+5V 少了 5 脚——只看"短路消失"会误判成功。

## build/ · 从零建图（新建工程专用，2026-12-14）

用于「没有副本基线、从空白图页画一张原理图」的场景。核心思路：**先在离线把坐标算完并做碰撞预检，
再一次性写盘**，不在画布上反复试错（茶布 `create` 路径在 CLI 下会卡死，见 P34 附近说明）。

| 文件 | 作用 | 判读 |
|---|---|---|
| `build/uno_layout.py` | 读 `design/uno-probeD.json`（符号几何普查）→ 排坐标 + 生成桩线 → 碰撞预检 → `design/uno-plan.json` | 输出 `问题数 0` 才可进下一步；**检查必须含文字带三类**（P38） |
| `build/uno_titles.py` | 读 `uno-plan.json`，在器件本体/位号值文字带/桩线之外**自动搜标题空位** → `design/uno-titles.json` | 每条 `OK @ (x,y)` 即可用；`FAIL` 说明该块附近没空地 |
| `build/uno_gen.py` | 由 `uno-plan.json` 生成 `uno-r3-build-a/b/c.js` 三段脚本 | 打印 `build-a 30 comps / build-b 137 stubs / build-c 13 nc, 38 nets` |
| `build/uno-r3-build-a.js` | 放全部器件（`sch_SourcePrimitiveComponent.add`） | `ok` 数组长度 = 器件数 |
| `build/uno-r3-build-b.js` | 画全部桩线（`sch_SourcePrimitiveWire.add`，每根带 net） | `ok:137 fail:[]`。**写完必须 `fix/save-doc.js` 并验磁盘 `getDocumentSource` 有 137 WIRE**（P54：脚本本身未 save） |
| `build/uno-r3-build-c.js` | 未用引脚标 NC + 网表逐键比对 + DRC | `diffs:0`、`drc.n:0` |
| `build/uno_cluster_layout.py` | **E22 元件簇布局生成器**：读 `design/uno-probeD.json` + `design/uno-plan.json` → 按 8 簇（核心+周边）离线排布 + 框/标题坐标 → 校验（体/文字带/桩线/框/P53）→ 生成 `design/uno-cluster-plan.json` 与 `uno-cluster-apply-a/b/c.js` | 输出 `issues 0` 才可执行；器件中心必须落 10 栅格（否则 DRC 48 条 `NETOBJECTONGRID`，P58） |
| `build/uno-cluster-apply-a.js` | 前端 `sch_PrimitiveWire.delete(ids)` 删旧导线 + `sch_PrimitiveComponent.modify` 按新坐标移全部器件 | `moved:30 moveErrors:[] wiresAfterDel:0` |
| `build/uno-cluster-apply-b.js` | 前端 `sch_PrimitiveWire.create([[x1,y1,x2,y2]], net)` 重建 137 桩线（自动生成网名标签） | `created:137 wireAfter:137 drcN:0`（约 4 分钟） |
| `build/uno-cluster-apply-c.js` | `sch_PrimitiveText.modify` 更新 8 个簇标题 + `sch_PrimitiveRectangle.create` 建 8 个框（`cornerRadius 6` / `#FFA500` / `fillColor none` / 线宽 2） | `rectCount:8 texts:8 drcN:0` |
| `build/uno_multipage_layout.py` | **E22 第二版多图页生成器**：读 `design/uno-cluster-plan.json` + `design/uno-probeD.json` + `design/uno-mp-state.json`；3 页（P1 1,2 / P2 3,4,5 / P3 6,7,8），桩线 60、框内边距 34、轴栅格吸附、副本位号映射（按初始 x,y）→ 校验（体/FP/桩线/框/P53/标题/页界）→ `design/uno-multipage-plan.json` + `uno-mp-apply-p{1,2,3}.js` | 输出 `issues 0` 才执行；副本页的位号必须先映射回原位号（copySchematicPage 会重排位号，P59） |
| `build/uno_mp_layout_v3.py` | **E22 第三版布局生成器**：读 `design/uno-multipage-plan-v3.json` 的约束（框外沿 `[20,20,1150,760]`、簇间距 30、min_clearance 24、标题栏保留 `[880,20,1150,180]`、桩线 60）生成三页新框/坐标 + `uno-mv3-apply-p{1,2,3}.js` | 输出 `issues 0` 才执行；跑完得到 `design/uno-multipage-plan-v3.json` |
| `build/uno-mv3-apply-p1.js` / `-p2.js` / `-p3.js` | 第三版每页流水（同 mp-apply 但用 v3 坐标/框）：delete 旧线框 → modify 移件 → Text.modify → Rectangle.create → Wire.create → save | 期望 comps 9/11/13、wires 34/24/79、rects 2/3/3、texts 3/4/4；P3 create 后当次 `wiresAfter=0/drc 7` 是延迟，以重开复核为准 |
| `build/uno_mp_layout_v4.py` | **v4 生成器**：KEEP=`[550,0,1170,200]` 避让真实右下标题栏 `[561,0,1170,190]`；显式 8 框；校验含框/器件/簇标题不进 TB；输出 `design/uno-multipage-plan-v4.json` 与 `uno-mv4-apply-p{1,2,3}.js` | `python scripts/build/uno_mp_layout_v4.py` → `issues: 0`，coverage 85.1/82.4/70.9%，minClear 100/20/40 |
| `build/uno-mv4-apply-p1.js` / `-p2.js` / `-p3.js` | v4 每页 apply 流水（同 v3 语义）：删旧线/框 → modify 器件 → Text.modify → Rectangle.create → Wire.create → save | 期望 moved 8/10/12、stubs 34/24/79、rects 2/3/3、texts 2/3/3、drcN 0/0/0；`design/uno-mv4-apply-p*.*-result.json` 里 moveErr/stubErr/rectErr/textErr 全空 |
| `build/uno_mp_layout_v5.py` | **v5 生成器**：明细表隐藏后取消标题栏避让（`KEEP=None`），版心 `[20,20]-[1150,760]` 全幅铺满；8 框显式坐标；簇整体居中吸 10 栅格 | `python scripts/build/uno_mp_layout_v5.py` → `issues: 0`，coverage 97.3/94.7/94.6%，minClear 100/20/40；输出 `design/uno-multipage-plan-v5.json` + `uno-mv5-apply-p{1,2,3}.js` |
| `build/uno-mv5-apply-p1.js` / `-p2.js` / `-p3.js` | v5 每页 apply：open+`activateDocument` 校验当前页 uuid → 删旧线/框 → modify 器件 → Text.modify → Rectangle.create → Wire.create → save | 期望 moved 8/10/12、stubs 34/24/79、rects 2/3/3、texts 3/4/4、drcN 0/0/0（P3 当次 wiresAfter=0/drc7 为延迟）；**DEL_RECTS 必须取当前页实际 rect id**（`design/uno-mp-state-v5base.json` 由 v4 verify 重建），残留时把全部现有 rect id 列入后重跑至 `rectDel=true/rectsAfterDel=0` |
| `build/uno-p4-detail.js` | P4「项目明细表」收尾：打开激活 P4 → 确认 `showTitleBlock=true` → 写页眉/说明文本（已存在则跳过）→ save | 返回 cur=项目明细表、headerId/noteId、comps 1（A4 图框）、texts 2、wires 0、rects 0、drcN 0；可重复执行不叠加文本 |
| `audit/gui-shot.py` | **真实桌面抓屏**（含图框/明细表；`renderRegion` 不画）：自动找「嘉立创EDA」可见窗口 → 最大化置前 → Pillow ImageGrab | `python scripts/audit/gui-shot.py <out.png> [--no-focus]` → `{out,size,focus,window}`；用于四页明细表可见性与压线核对（P60/P61） |
| `audit/` + 真截图验收（P60） | `mp-reopen-verify.js`、`snapshot.js`、`mp-verify.js`、`check-coincide.js`、`wire-audit.js`、`render-region.js`；桌面截图用 Pillow `ImageGrab`（`activateDocument` 切页；每张图重新定位标题栏矩形做像素核对） | 重开 9/34/2/3、11/24/3/4、13/79/3/4 DRC 0；netMap 38/137 逐键 0；三页 coincide/wire-audit 全 0；截图 TB 内 orange/green=0 |
| `build/uno-multipage-plan-v3.json` 关联验收 | 重开用 `audit/mp-reopen-verify.js`；逐页 `check-coincide.js` / `wire-audit.js`；整页 `render-region.js --args pageName=<新页名>` | 三页名 `USB输入与串口` / `电源与复位指示` / `主控晶振排针`；`netMap` 0 diff |
| `build/uno-mp-apply-p1.js` / `-p2.js` / `-p3.js` | 每页前端流水：删旧线/框/无关标题/无关器件 → `modify(x,y,+designator)` → `Text.modify` → `Rectangle.create` → `Wire.create` 重建本页桩线 → `save()` | 期望 comps 9/11/13（含图框）、wires 34/24/79、rects 2/3/3、texts 3/4/4、drcN 0、created 与 stubs 数一致；create 后回读有 1s 延迟 |
| `audit/mp-verify.js` | 逐页打开采集 comps/wires/labels/texts/rects/DRC → `design/uno-multipage-verify.json` | 供离线核对标签锚点=线中点、框内边距等；**PAGES 已含 P4 `0fd386047b36706a`** |
| `audit/mp-reopen-verify.js` | 关闭四页标签 → 逐页重开 → 读计数/位号/值/DRC → `design/uno-multipage-reopen.json` | 持久化复核；**PAGES 已含 P4**（1 图框/0 线/0 框/2 文本/DRC 0）；30 位号唯一、值一致、DRC 0 |
| `build/gen-uno-fe.py` + `build/uno-r3-fe-rebuild.js` | **前端** `sch_PrimitiveWire.create` 逐条重建全部桩线（由 `design/uno-plan.json` 生成，可持久化，替代 `build-b` 的 Source add） | 在目标会话 `--code-file scripts/build/uno-r3-fe-rebuild.js`；期望 `total:137 created:137 errors:[] wireAfter:137 drcN:0`。云端工程重建导线只能用此路径（P57） |
| `build/uno-r3-clear2.js` | 清空整页（导线/器件/文本）——**Source remove 路径** | `left` 三项全 0；`sch_Primitive*.delete` 无效（P35） |
| `build/uno-r3-titles.js` | 写功能块标题 + 样式（内容匹配，不依赖图元 id，可重复执行） | 先删旧文本再写，重跑不会叠加 |
| `build/uno-r3-verify.js` | 一次回读 器件/导线/文本/网络成员/DRC | `comps 30 wires 137 texts 9 nets 38 pinCount 137 drc 0` |
| `build/uno_verify_read.py` | 解析 verify 的 JSON 信封并打印网络→引脚清单 | 用于和上一轮 `netMap` 做逐键 diff |

### 重排后的等价性判据（本轮实测）

整页重排（间距 30→46）后必须证明「只是挪了位置」：

```
rebuild 前 nets/pins 38 137 | 后 38 137
netMap 逐键差异: 0
```

做法：重排前把 `design/uno-verify.json` 存一份，重排后再跑一次存 `uno-verify2.json`，用 `uno_verify_read.py`
各自导出 netMap 逐键 diff。**网络数相等不算等价，成员引脚集合相等才算**。



---

## E21 route-v1 / v6 走线脚本（2026-12-19，L-050 ~ L-052）

**route-v1（簇内同网改真实正交走线，P1/P2 已落盘、P3 未执行）**

| 文件 | 作用 | 判读 |
|---|---|---|
| `build/uno_route_layout.py` | 读 `design/uno-multipage-plan-v5.json` + `uno-probeD.json` → 每簇内同网 ≥2 引脚规划正交折线、单脚网保留 60 长桩+网名；约束：框内缩 5、5 栅格、不穿本体/文字带/异网引脚、异网仅中段直线穿越、同网允许 T 接 → `design/uno-route-plan-v1.json` + `uno-route-apply-p{1,2,3}.js` | 先 `uno_route_validate.py` 出 issues 0 再应用 |
| `build/uno_route_validate.py` | 校验 route 计划几何 | 输出 issues/crossings |
| `build/uno_route_label_plan.py` | 每组（路由网）选 1 个可见标签锚点 → `design/uno-route-label-plan-v1.json` | — |
| `build/uno_route_apply_gen.py` | 生成 `scripts/build/uno-route-apply-p{1,2,3}.js`（前端：读 wiresBefore → `sch_PrimitiveWire.delete(wids)` → 移件 modify → kept `create(segs,net)` → route 首条传 net、其余 `create(segs)` → 回读 wiresAfter → DRC → save） | P1 `design/uno-route-p1-apply.json` created 18 / keptCreated 7 / wiresAfter 16 / expected 25 / drcN 0；P2 `uno-route-p2-apply.json` 11 / 5 / 13 / 16 / 0；**create 次数 > wiresAfter 是同网并入同一 wire，正常** |

**v6（核心元件为主体重排；仅 P1 已应用）**

| 文件 | 作用 | 判读 |
|---|---|---|
| `build/uno_reflow_v6.py` | 按核心元件引脚朝向重排周边器件 → `design/uno-layout-v6-positions.json`（26 位号 x/y/rot，10 倍数）+ `design/uno-mp-geom-v6-virtual.json` | — |
| `build/uno_route_layout_v6.py` | v6 版走线规划 → `design/uno-route-plan-v6.json`（每簇含 kept_wires/route_calls/route_segs/kept_segs/all_segs） | `uno_route_validate_v6.py` → `design/_v6_validate.txt`：issues 0 / crossings 40 |
| `build/uno_route_apply_gen_v6.py` | 生成 `scripts/build/uno-v6-apply-p{1,2,3}.js` | 仅跑了 `uno-v6-apply-p1.js`：`design/apply-v6-p1.json` moved 8 / created 18 / keptCreated 7 / wiresAfter 16 / expected 25 / **drcN 10 ONENETNAME** / save true；**P2/P3 脚本未执行** |
| `build/_v7_analyze.py` | v6→v7 引脚/方向分析（临时） | v7 尚无 plan / apply 脚本 |

**探针与辅助**

| 文件 | 作用 |
|---|---|
| `audit/run_invoke.py` | 调 `lceda-pro` 会话 invoke 的封装（执行某 js 文件并落 JSON） |
| `audit/attach-uno.js` | 把会话附着到 UNO 工程并输出当前页信息 |
| `audit/dump-page.js` / `dump-all-pages.js` | 导出单页/全部页图元状态（comps/wires/labels/rects/texts） |
| `audit/dump-comp-attrs.js` / `dump-comp-props.js` / `dump-attrs-ids.js` | 器件属性/属性 id 列表 |
| `audit/wire-label-probe.js` | 导线 Name 标签探针（早期） |
| `audit/render_page.py` | 调 renderRegion 渲染某页（v6/v7 渲染） |
| `build/_probe-rot.js` | 符号旋转/朝向量测探针 |
| `build/_probe-netflag*.js`、`_cleanup-p4-netflag.js` | netflag（Ground/Power）创建/旋转/可见性探针 + 清理 |
| `build/_probe-label-move.js` | `sch_PrimitiveAttribute.modify` 挪 Name 标签探针 |
| `build/_probe-wirelabel{,2,3}.js` | `sch_PrimitiveWire.create` 带 net/不带 net/同网再建/T 接/删属性探针 |
| `build/_make_router_v6.py` / `_make_validator_v6.py` | v6 生成器/校验器的临时构造脚本 |

**判读要点（实测）**
- 同网多次 `create` → 并入同一 primitiveId 并叠加 Name 属性 → DRC ONENETNAME（P62）；一次 create 传完整多段折线 = 1 wire + 1 Name。
- 不带 net 的 `create(segs)` → wire.net `''` 但自动带一个空值 Name 属性；netflag 不会给无 net 导线定网。
- 电源/地用 `sch_PrimitiveComponent.create('Ground'|'Power', 网名, x, y, rot)`（netflag，锚点即引脚点）。

**K230D 参考工程只读勘察脚本（L-054 / P65，2026-12-19）**

| 脚本 | 作用 |
|---|---|
| `audit/k230d-probe1.js` | 工程/原理图/16 页元信息 → `design/k230d/proj-info.json` |
| `audit/k230d-dump.js` | 16 页逐页 getAll（comps/wires/buses/attrs/rects/texts/polygons/circles/arcs）→ `design/k230d/dump-all.json`（47s，只读） |
| `audit/k230d_render.py` | `--all --width 1800` 渲染 16 页 → `design/k230d/shots/p01..p16.png`（`--timeout` 单位毫秒，用 120000） |
| `audit/k230d-netlist.js` | `SCH_Netlist.getNetlist('JLCEDA'/'Protel2')` → `design/k230d/netlist.json` |
| `audit/k230d_analyze.py` | 按页归一化 parts/flags/ports/shorts/labels/texts/rects/wires → `design/k230d/analysis.json`（`--show Pxx` 打印单页） |
| `audit/k230d_stats.py` | 汇总报告数字 → `design/k230d/stats.json`（网表统计、TP、NC 件、0Ω、地桥、逐页计数、netflag 计数） |

**判读要点**：只读勘察不改工程；`short_symbol` 合并网络后旧网名在网表里消失（P08 `VDD_0V8`→`VDD0V8_CORE`、P10 `I2C4_SCL`→`CAM2_SCL`）；TP 的值在 `comps[].name` 不在 attr `Value`；报告见 `design/k230d/README.md`。

**UNO R3 P1 USB 优化（2026-12-19，L-058 / P69 / E27）**

| 脚本 | 作用 | 判读 / 输出 |
|---|---|---|
| `audit/wire-graph-audit.js` | 读 `sys_FileManager.getDocumentSource` 的 `LINE` 记录（`lineGroup` 分组）做真实几何审计：正交、overlap / tJunction / endpoint / crossing（same/diff）、组内多 NET、引脚中段接触；支持 `--args '{"pageUuid":"...","projectId":"..."}'` 先激活目标页 | `lceda-pro invoke --code-file scripts/audit/wire-graph-audit.js --args '{"pageUuid":"1ea7c759aced6d86","projectId":"50890104b60a4ad58b9ec7504028c606"}'` → `design/uno-usb-opt2-after-graph.json`（wires25/lines34/pins53 mid0）与 `design/uno-usbgnd-merge-after-graph.json`（L-060：wires25/lines34/pins55 endpoint45 mid0、全 0）。**分支 WIRE 组不能用写 `wire-audit.js` 的 `pins.midCross`（getAll().line 伪斜线假阳性，B-8/E27）** |
| **`fix/apply-netflag-groups.js` 首次实写（L-060）** | `USB_GND` 误读更正：`remove.wires` 删 2 根旧网线 → 同几何重建 2 组 `GND`+`Ground` rot0 | `design/uno-usbgnd-merge-apply-p1.json`：`ok true/errors[]/wireOk+flagPinOk true/DRC 0/save true`；新组 `5d3a0b6a1409f338`（B1A12，Ground@220,330）、`9086a4f28fcb36d4`（pin2/pin3，Ground@345,290）；netMap 预期差异 GND+3/USB_GND 删除（39→38 网，137 连接不变）；验收 `design/uno-usbgnd-merge-accept.json`（PASS，`--allow-net-diff 2`）；渲染 `design/shots/uno-usbgnd-merge-after-*.png` |
| `build/uno-usb-opt-apply-p1.js` | 首轮 USB 优化（幂等，接受 26/28 线两态）：删 7 文本桩线 → 建 9 根 20 单位短线 + 9 netflag（Ground×5/Power×4）→ 隐藏自动 Name → 移 10 个标签（两列对齐 + B2/B4）+ R4.Name 下移 | `design/uno-usb-opt-apply-p1.json`：wire28/comp21/DRC0/save true；`design/snapshots/after-usb-opt.json`、`uno-usb-opt-after-audit.json`（后续被 fix3 终态取代，布局冲突见 log） |
| `build/uno-usb-opt-fix2-p1.js` | 失败留证：按用户补充直连 C6—VCC、三 GND 脚相连，但同网 create 重复传 net 且坐标未落 5 栅格 | `design/uno-usb-opt-fix2-p1.json`：wire25/comp18 但 DRC6（ONENETNAME×2 + NETOBJECTONGRID×4）；R3 线 net 空；已由 fix3 覆盖 |
| `build/uno-usb-opt-fix3-p1.js` | 终态重建：删 fix2 的 5 组 + 2 离网符号 → 5 网格重建 R3（rot180）/R4 L 线（rot0 140,365）/B4A9 Power(165,340)；VCC/C6：W1 net +5V + W2 不传 net（同组 `3abcf0303c30916b`）+ Power(955,415)；J1 GND：A net GND + B + C 不传 net（同组 `ddfa5755c3de6511`）+ Ground rot180(390,480)；隐藏自动 Name | `design/uno-usb-opt-fix3-p1.json`：wire25/DRC0/save true/emptyNetWires []；`design/snapshots/after-usb-opt2.json`（netMap 0 diff）；`uno-usb-opt2-after-{audit,coincide,graph}.json`；渲染 `design/shots/uno-usb-opt-after-*.png` |

**分支 WIRE 组必读**：同一连通组首次 `create(segs, net)` 传 net，后续并入同组的 `create(segs)` **不传 net**（传了会追加 NET/Name → ONENETNAME）；`getAll().line` 对分支组序列化不可信，几何以源 `LINE` 为准；符号/线坐标落 5 网格；netflag rot0 Ground 文字 `y0−25`、rot180 Ground 文字 `y0+25`（P69）。

---

## 通用复用脚本（2026-12-19，L-059；经验 P70/P71；规范 AGENTS 14/15/16/17 + `docs/usb-interface-wiring.md`）

| 脚本 | 用途 | 调用 / 参数 | 判读 / 状态 |
|---|---|---|---|
| `fix/apply-netflag-groups.js` | **共享网络标识组**参数化写入：一棵连通导线树 + 1 个 netflag + 隐藏自动 Name；预检 5 网格/树连通/锚点在段端点/不与引脚重合/不与既有线接触；`remove` 清旧图元；源 LINE 回读；幂等 | `--args '{"pageUuid":"...","projectId":"...","dryRun":true,"grid":5,"save":true,"allowCrossing":false,"remove":{"wires":[],"components":[]},"groups":[{"key":"VCC_C6","net":"+5V","flag":{"type":"Power","x":955,"y":415,"rot":0},"segments":[[905,415,955,415],[955,415,980,415]]}]}'`；`flag.type` ∈ `Power/Ground/AnalogGround/ProtectGround`（后两者未实测 E26） | `ok:true` + `errors:[]`；`groups[].action` = `EXISTS`/`CREATED_GROUP`/`CREATED_WIRE`/`CREATED_FLAG`；`wireOk`/`flagPinOk` true；`nameAttrs` 恰 1 条 `vis:false`；`drcN<=drcBefore`；`save:true`。**先 dryRun**；P1 终态 9 组 dryRun 全 `EXISTS`（`design/uno-usb-opt-reuse-groups-dryrun.json`）；**写路径已实测（L-060，`remove` 2 线重建 2 组 GND，`design/uno-usbgnd-merge-apply-p1.json`）** |
| `fix/align-labels.js` | **网络标签成列/成行**批量对齐（硬约束 14）：只 `Attribute.modify(id,{x,y})`，不动线/器件；写后校验坐标/parent/可见性 + `netMap` 逐键 + 标签无重合 + DRC 不增 | `--args '{"pageUuid":"...","projectId":"...","dryRun":true,"columns":[{"x":285,"y0":370,"gap":10,"ids":["id1","id2"]}],"rows":[...],"targets":[{"id":"id","x":285,"y":410}]}'`；ids 取自 snapshot 的 `labels[].id`（Attribute primitiveId） | `moves[].action` = `KEEP`/`MOVE`；写后 `verified:true`、`netDiff:[]`、无 `LABEL_COINCIDENCE*`、`drcN` 不增；P1 终态 3 列 12 标签 dryRun 12/12 `KEEP`（`design/uno-usb-opt-reuse-align-dryrun.json`）；写路径仍待首次复用实测（E28） |
| `audit/round-accept.py` | **一轮改动离线验收闸门**：汇总 pre/post 快照、wire-audit、wire-graph-audit、check-coincide，并转调 blind-check，一次判 PASS/FAIL 落 JSON | `python scripts/audit/round-accept.py --pre ... --post ... --audit ... --graph ... --coincide ... --out design/xxx-accept.json [--max-drc 0] [--allow-net-diff 0] [--b1-fail] [--skip-blind]` | 退出码 0=PASS/1=FAIL；检查 netMap 逐键、DRC、audit 几何/短路/标签悬空/网表一致、graph 真几何 + wires 对账、coincide、blind B2~B5=0；B1 仅「父级为现存器件」放行并计数、陈旧残留 FAIL；粗框命中/旧 midCross 记 WARN；渲染目检仍须另跑 `render_page.py` 留图。P1 终态验出 `PASS`（`design/uno-usb-opt2-accept.json`） |

**标准组合**：`snapshot.js`（pre，带 `pageUuid`+`projectId`）→ `apply-netflag-groups.js`（先 dryRun）→ `align-labels.js`（先 dryRun）→ `snapshot.js`（post）+ `wire-audit.js` + `wire-graph-audit.js` + `check-coincide.js`（四者都带 `pageUuid`+`projectId`）→ `round-accept.py`（预期网络变化时 `--allow-net-diff N` + 逐条说明）→ `render_page.py` 目检。
**页上下文坑（L-060）**：CLI 调用默认激活页可能不是目标页（曾直接跑 `snapshot.js` 采到「电源与复位指示」13 wire/11 comp）；四个采集/审计脚本已支持可选 `pageUuid`+`projectId` 先激活目标页，勿省略。

**USB-C 16P 簇参数模板**（J1 引脚→网络、电阻按脚行对齐、共享符号组、列坐标、坑清单）：见 `docs/usb-interface-wiring.md`（P71）。

---

**P2 电源与复位指示 U3 簇优化（2026-12-19，L-061 / P74 / E29/E30）**

| 脚本 | 作用 | 判读 / 输出 |
|---|---|---|
| `build/uno-u3-opt-apply-p2.js` | 超时后的第一版恢复（删残线 → 每组一次 `create(整折线, net)` → createNetFlag → 隐藏 Name）；运行中与旧后台并发 | 被 `uno-u3-opt-fix2-p2.js` 取代（+5V/GND 被拆组叠 Name、旧符号残留） |
| `build/uno-u3-opt-fix2-p2.js` | **终态**：删 2 旧符号 + 2 被拆线 → 3 组整折线各一次 create + netflag + 隐藏 Name + 回读源 LINE 校验 + DRC + save | `design/uno-u3-opt-fix2-p2.json`：`ok true/err None/totalMs 62784`、`drcN 0`、`saved 62784`、`compCount 14`；组 `57ec1bf615bbe4ef`(+3V3,7段)、`2a5ac1735a4c56f0`(+5V,5段)、`bc1a533a5161a312`(GND,5段)；符号 `37c91f5d768f22be` Power@(225,460)、`261c1145c75273be` Power@(185,400)、`9fb6cdeddbbfe069` Ground@(45,270) |
| 验收产物 | `design/snapshots/{pre,after}-u3-opt.json`（13/99/11 → 13/93/14；net38/conn137 不变；DRC 0）；`design/uno-u3-opt-after-{audit,graph,coincide}.json`（几何 0 / lines53 mid0 / ok pin27 label16）；`design/uno-u3-opt-accept.json`（15 PASS/2 WARN/1 FAIL，FAIL=存量 c4 B3）；`design/shots/uno-u3-opt-after-{cluster3,closeup,full}.png` | 写前 `pre-u3-opt.json` 基线对照 |

**P74 坑（L-061）**：`apply-netflag-groups.js` 逐段 create+sleep，对活页 3 组就可能超过 invoke 240s 预算返回 `REQUEST_TIMEOUT`，且**后台仍会继续写**；超时后必须先用只读探针确认当前状态，不能立刻并发再写（并发会拆组叠 Name、留旧锚点符号）。多段折线优先一次 `create(完整 segs, net)`（1 个 Name、更快、无逐段叠加）。改造登记 **B-10 → E29**；P2 c4/c5 待重画及存量 B3 登记 **B-11 → E30**。

---

**P2 U3 簇二轮完善（2026-12-19，L-062 / P75 / 规范 15/17/18；E31）**

| 脚本 | 作用 | 判读 / 输出 |
|---|---|---|
| `build/uno-u3-opt3-p2.js` | 删旧 4 线/3 flag → `modify(C7,{rotation:270})` → 5 组整折线各一次 `create(segs, net)`（VIN/+5V/+3V3/GND_U3/GND_C7 五组）→ 5 netflag（Power×3+Ground×2）→ 隐藏导线 Name → DRC/save | `design/uno-u3-opt3-p2.json`：ok true/DRC 0/save true/totalMs 39267；VIN `d8e795e77b8c39c0`+Power@(110,370)；+5V `2e881f988cd86100`+Power@(185,400)；+3V3 `d7f18ba0488c4f3a`+Power@(225,460)；GND_U3 `1b26b9c10a3f7fae`+Ground@(45,470)；GND_C7 `bac56074a06e3c78`+Ground@(150,260)；C7 rot270 pin1(150,320)/pin2(150,280)、Designator 自动(165,300) |

**P75 坑**：① 电源类网络（含 VIN）统一 `Power`（20 单位短线 + 符号，短线 net=网名、自动 Name 隐藏；符号 Name 可见）。② GND 不追求整簇一个符号：同侧/就近共享、异侧/远处各自 Ground 靠 Global Net Name 连通（J1 上/下壳，U3.1@45,470 vs C7.2@150,260）。③ 滤波/去耦电容竖直摆（rot90/270，电源朝上、地朝下就近 Ground），电阻横向；`modify` 旋转后引脚/Designator 自动重排，须回读实际引脚再定线。④ 验收：`after-u3-opt2.json` 14/86/16/23/38/137/DRC0，netMap 0 diff；graph 全 0 pins29 mid0；coincide ok pin29/label19；gate 唯一 FAIL 仍为存量 c4 B3。

---

**生成器与生成期断言约定（2026-12-19，L-064 / P76 / P77 / 硬约束 19/20）**

写新脚本或重画簇时按以下约定，不再等事后审计暴露问题：

| 约定 | 做法 |
|---|---|
| 生成期断言（约束 19） | 落盘前用 `errors[]` 断言 5 栅格 / 正交非零 / 组语义 / 新线与既有线冲突 / 引脚与标签重合 / netflag 朝向与文字偏移 / 电容竖直电阻横向 / 标签成列 / 不越框；失败即 `return`，不 `create` 不 `save` |
| 回读校验 | `errors.length===0` 后回读源 LINE 段数、网名、Name 数、DRC、`save()`，与预期一致才算落盘成功（`ok:true` 不等于通过） |
| 整图/整簇生成器（约束 20） | 空白页、整簇重画（E30）、模块实例化用单脚本生成器：器件表→线段表→符号表→端口表→属性表，开头清理本簇旧物，整折线一次 `create(segs, net)`，可整脚本重跑 |
| 增量补丁边界 | 仅用于零网表小改（挪标签/改文字/单线替换），必须先 `snapshot.js` 存基线并 `netMap` 逐键比对 |
| 参考样板 | `scripts/build/uno-u3-opt3-p2.js`（整簇重建 + 5 组整折线）；外部对照 `experiments/openskill-unor3/scripts/b02_build.js`（`seg()` 5 栅格断言） |

共享断言模块已于 2026-12-19 L-069 落地：`scripts/lib/preflight.js`（E32 完成）；生成器源码用 `// @@include ../lib/preflight.js`，经 `scripts/lib/compose_code_file.py` 内联成单文件再 invoke。模板见 `scripts/templates/cluster-generator.src.js`。

## backup/ · 在线工程本地备份（2026-12-19，L-067）

| 脚本 | 用途 | 判读 / 实测 |
|---|---|---|
| `backup/export-cloud-projects.js` | 只读导出默认 6 个仓库引用工程到 EDA 的 `wb-backups`；每个工程一个 `.epro2`，不修改云端工程；`args.projects` 可覆盖清单（先重跑 `list-projects.js`） | 命令：`lceda-pro invoke --session <sid> --timeout 300000 --code-file scripts/backup/export-cloud-projects.js`。返回 `ok:true` 不够，须 `savedCount===results.length`、逐行 `savedOk:true`、`originalBytes` 等于本地字节数。2026-12-19：`savedCount 6/failedCount 0`，逐包 ZIP CRC、`project2.json` 标题、`.epru`、SHA-256 校验通过；成品在 `design/cloud-backups/20261219-201640/`（6 包 + `manifest.json` + `README.md`，11,187,046 B）。`.epro2` 被 `.gitignore` 忽略。**备份不等于恢复**：未自动导入或覆盖活动工程 |
| `backup/import-cloud-backup-to-local.js` | **HALF_OFFLINE 本地导入**：把已暂存到 `getEdaPath()` 内的 `.epro2` 用 `importProjectByProjectFile(..., {operation:'Offline Client Local Path', folderPath})` 创建新的 `.eprj3` 副本（不覆盖同名）；需 `--args {\"source\":...,\"folderPath\":...}`，PowerShell 传参用 Python 参数数组 | 2026-12-19 UNO R3：`sourceBytes 1365286` → 本地 UUID `0fe460a7…`、`folderPath D:\666WorkSpace\LCEDA_WorkSpace\UNO-R3-local`；随后 `openProject` true，4 活动页；基线见 `design/local-migration/README.md`（含 1 条本地 ATTRMATCHCODE warn，B-14/E34）。**导入目录有非活动页旧文件，文件级扫描须先筛活动工程树** |
| `audit/list-projects.js` | 工程/文件夹盘点；新增显式 `teamUuid` 与按文件夹反查成员。在线实测团队 `5dfafee35c5745c38792b26fb6191e2f`：29 工程、7 文件夹 | `getProjectInfo.folderUuid` 为空时，逐个 `getAllProjectsUuid(teamUuid, folderUuid)` 合并 `folders[].members`；本次据此确认 6 个引用工程所在文件夹，未导出另外 23 个无关工程 |

**P78 两个坑（实测）**：① 新脚本旧版时间戳 `toISOString().replace(/[-:T]/g,'').slice(0,15)` 会把毫秒前的 `.` 留在目录名尾部；Windows 资源管理器/PowerShell 常规路径无法稳定访问，已改 `slice(0,14)`，本次已生成目录用 Python `\\?\` 扩展路径复制后清理。② 本机 Windows PowerShell 向 `lceda-pro.exe` 传 `--args '<合法 JSON>'` 连续三次均返回 `INVALID_ARGS: --args is not valid JSON`；同一脚本用 Python `subprocess.run([... '--args', json.dumps({"teamUuid":"..."})])` 实测成功（`projects=29/folders=7`），故是 PowerShell 这条传参路径的问题，CLI `--args` 本身可用（P78）。

## lib/ · 生成期断言与整簇生成器（2026-12-19，L-069）

| 文件 | 用途 / 实测 |
|---|---|
| `lib/preflight.js` | UMD 共享断言模块（Node require 与 EDA code-file 内联两用）：5 栅格、正交非零/组连通树/无重复段、与现有线冲突、引脚/标签重合、netflag 类型与锚点、电容/电阻朝向、标签栅格、框内边界；L-077 ⑩~⑮ 与 L-079 ⑯~㉑（标签净空 `assertLabelClearance`、电容 GND 同排居中 `assertCapGroundRow`、去耦同侧 `assertDecouplingCapSide`、内部短接代表脚质心最近 `assertInternalShortRepresentative`、默认字号 `assertDefaultFont`、开关同族布线 `assertSwitchNetStyle`）；`errors[]` 为空才允许调用写 API。`node scripts/lib/preflight.test.cjs` → **PASS** |
| `lib/compose_code_file.py` | 把 src.js 里的 `// @@include <相对路径>` 递归内联生成单文件 apply JS（`lceda-pro invoke` 只读一个 code-file）；不改 .src.js、必须重新 compose 后再运行 |
| `templates/cluster-generator.src.js` | 整簇生成器模板：SPEC 数据表（remove/moves/expectedPins/flags/groups/boxes）+ buildPreflight 结构 + 必跑验收清单；实际工作样板见两份 build `.src.js` |
| `build/uno-c4c5-apply-p2.src.js` → `.js` | **E30** P2 c4/c5 整簇重画：移/旋 R5/C5/R6/R7/LED1/LED2，建 10 组 20 段线（RESET 8 段树、GND 4 段树等）+5 Power/Ground symbol；预检 errors=0；原 14→15 wire，netMap 不变，`round-accept --max-drc 1` PASS；截图 `design/shots/uno-e30-*` |
| `build/uno-c1c6-opt-apply-p1.src.js` → `.js` | **E31（含 L-070 反馈修正）** P1 C1/C6 竖放重排：C1→(690,365) rot270；C6→(1000,395) rot270，上端(1000,415) 与 U2.16(905,415) 同高成 `U2.16→C6.1→+5V@(1040,415)`，GND@(1000,355)；旧 4 线/3 旧 flag→4组5段线+3 flag；CH_V3 标签在 x785 列；最终 **25 wire/43 seg**，netMap 不变，`uno-feedback-p1-accept.json` PASS |

生成命令：`python scripts/lib/compose_code_file.py scripts/build/uno-c4c5-apply-p2.src.js scripts/build/uno-c4c5-apply-p2.js`；E31 同理。证据：`design/uno-c4c5-accept.json`、`design/uno-c1c6-accept.json`、`design/local-migration/e30-e31-result.json`；新发现/坑见 `docs/cli-playbook.md` P80。

## design/ · 通用簇级流水线（2026-12-20，L-075 / E38）

入口与用法见 `scripts/design/README.md`，格式见 `docs/generic-schematic-format.md`。

| 文件 | 用途 |
|---|---|
| `design/requirements_to_selection.py` | 需求→选型（20 料位目录、15 种 function kind、确定性 BOM/nets/unresolved） |
| `design/selection_to_wiring.py` | 选型→每簇布局/正交布线/flag/label（电容 90/270；5 栅格；Tier-2 允许交叉并记 warning） |
| `design/cluster_to_pages.py` | 簇→页 page-plan（每页 2~3 簇、跨页网络最小、去耦跟随） |
| `design/uno_to_generic.py` | UNO R3 现有资产→8 个通用 cluster-spec（119 树/148 段/21 flag/99 label） |
| `design/cluster_generator.py` + `templates/cluster-apply.src.js` | 单个 cluster spec → 可 review 的 `.src.js/.js`（preflight、CREATE/KEEP、save/回读/DRC；L-079 增字号归一 6a：`modify(id,{fontSize:null})`→回读并输出 `fontOps/fontReadback/readback.fonts`；真实 EDA 未实测） |
| `design/run_pipeline.py` | 四阶段编排 + 每簇 JS 生成 |
| `design/schema_validate.py` | 7 个 schema 的纯 stdlib 校验 + 跨文件检查（`--recursive`） |

## ESP32-C3 最小系统板（2026-12-20，L-076 / E39 → L-078 / E41 整改后终版）

项目文档与证据入口：[design/esp32c3-minimal/README.md](../design/esp32c3-minimal/README.md)、[final-verification.json](../design/esp32c3-minimal/final-verification.json)。以下脚本只针对新建的独立 ESP32-C3 工程（UUID `d800722d…`），不改 UNO R3。

| 文件 | 用途 / 状态 |
|---|---|
| `build/gen_esp32c3_minimal.py` | 离线规划：读真实 `library-geometry-probe.json`，生成 9 个 `lceda-cluster-spec-v1`、`expected-netmap.json`、`plan-summary.json`；内置网格/连通/同器件两脚直连段/引脚压线/框内断言外，**L-078 增** 电容 world-pin 极性、内部短接 canonical+NC、flag 本体-来线半平面、单脚-单 flag 必须单段直连、多段 note 自检。最终 **26 器件/25 网/97 连接/6 NC**，自检 errors=[] |
| `build/esp32c3-create-project.js` | 新建同名独立本地工程（`dmt_Project.createProject`；在 bare headless 里运行，随后用 `lceda-pro open --path` 打开）；L-078 同路径重建约 15s 内完成，原工程备份在 `design/backups/esp32c3-pre-e41/` |
| `build/esp32c3_invoke.py` | 用 `--args-file` 的 JSON 调 `lceda-pro invoke` 并保存原始信封；规避 PowerShell 剥引号导致的 `INVALID_ARGS` |
| `build/esp32c3-prepare-pages.js` | 新工程准备 4 页、中文页名、明细表初设（注意最终须再跑 finalize） |
| `build/esp32c3-fix-name-attrs.js` | 3 颗 10µF（C2922480）的 `Name` 字面量→`={Value}`（与 E34 同根因） |
| `build/esp32c3-polish-design.js` | 动态定位 J1，把 Designator/Name(Value) 文字放到 (150,305)/(150,110)（L-078 下移 Name 给新 GND 文字留空）；不依赖硬编码属性 id |
| `build/esp32c3-replace-c7-1uf.js` | 过程脚本（一次性）：把初稿 C7 100nF C1591 换成 C15849 1µF（官方 §9 推荐），同位置 rot90；回读 EN/GND；最终从零生成器直接选 CAP_1U，无需运行 |
| `build/esp32c3-finalize-titleblocks.js` | 全部写入完成后固化 `showTitleBlock`（P1–P3 false、P4 true）并逐页 save/回读；重开验证必需 |
| `build/esp32c3-annotate-pages.js` | 写矩形分区框、页/簇标题、设计说明与 P4 明细页文字（可重跑；删旧文本/框再建） |
| `build/esp32c3-zoom-page.js` | 可见窗口验收辅助：打开/激活页并 `zoomToAllPrimitives`（只视图，不写工程）；API 当前页回读与真实画面可能受多窗口/旧帧影响，需看返回与截图 |
| `build/esp32c3_window_capture.py` | 只截本任务 EDA 窗口：Windows 下用正确的 64 位 `SetWindowPos` argtypes 临时置顶后按窗口 bbox 抓取，避免 `gui-shot.py` 全屏抓到桌面其他应用；未授予仅窗口级截图时用此脚本（替代旧 `PrintWindow` 返回旧帧） |
| `audit/esp32c3-reopen-pages-info.js` | 重开持久化只读探针：`waitForReady` 后取 `getAllSchematicPagesInfo()` 的 name/showTitleBlock（L-078 实测：重开 headless 时直接按 uuid 调 `getSchematicPageInfo` 可能 undefined）；最终 false/false/false/true |
| `audit/esp32c3-e41-probe.js` + `audit/esp32c3_e41_audit.py` | L-078 新语义独立审计：只读活页组件/引脚/NC + snapshot，机判 flagOverlap（12→0）、单脚单 flag 折线（0；21 组全直连）、电容非地端在 GND 上方（7/7→0）、内部短接每组≤1 入网脚+6 NC，并核对 25 网/97 连接。输出 `evidence/e41-final/e41-audit*.json` |
| `audit/esp32c3-l079-probe.js` + `audit/esp32c3_l079_audit.py` | L-079 只读可读性审计：消费活页探针（器件/flag/ATTR fontSize/WIRE 源 LINE/netMap/DRC），机判默认字体、隐藏 Value 文本、GND 居中/折线、去耦同侧、标签压器件、开关代表脚/同族布线；产出 `design/esp32c3-minimal/review/l079-live-audit.json`（实时 20 项，含 15 条与离线规格一致 + 6 条字体 + 3 条隐藏值附带发现） |

对应簇规格/apply/证据在 `design/esp32c3-minimal/`；L-078 最终证据在 `design/esp32c3-minimal/evidence/e41-final/`。最终执行顺序与复现步骤见该目录 README §4（**同路径重建后页 UUID 会变化，PAGE 常量需同步；最终页 UUID 见 README §1**）。L-076 中间尝试（一次性清理 c22、早期文字 polish、固定 ID flag 重定位、修 a1b12/U2 GND/U1 GND 线、c22 首败等）的结果 JSON 保留作历史；失败原因见 P86。L-078 新增失败/修正（旧 pageUuid 致 c11 `NOT_ACTIVE`；draft P2 `diffNetRectHit=1` 后改 SW2 GND 向左直连；旧队列/缩放截图作废重拍）见 P87 与 `docs/build-journal-esp32c3-minimal.md` §6。


### E42（L-081）新增/更新脚本

- `scripts/build/esp32c3-e42-fix-p1.js` / `-p2.js` / `-p3.js` / `-fonts.js` / `-texts.js` / `-p1-names.js` / `-p2b.js` / `-p2c.js` / `-p2d.js` / `-p2e.js`：真实 C3 工程 E42 就地修复链（终态以 p2e 为准；p2c/p2d 为渲染目检淘汰的中间方案，保留为过程证据）。均以 `lceda-pro invoke --session <sid> --code-file ...` 执行，返回含 removed/created/attrOps/after/drc。
- `scripts/build/gen_esp32c3_minimal.py`：E42 布局（c12 GND 居中、c21 C5@120/C6@160,y=265 + 母线/中点 GND、c22 SW 2/4 入网 + EN/IO9 同构 + GND@(200,560)/(200,660)、c33 标签 (270,560)）；`esp32c3-annotate-pages.js` 文本同步；`clusters/`、`expected-netmap.json`、`plan-summary.json`、`apply/*` 已重生成；`design/backups/esp32c3-pre-e42/` 为整改前备份。
- `scripts/audit/esp32c3_e41_audit.py`：`EXPECTED_NC` 更新为 `J1.A8,J1.B8,SW1.1,SW1.3,SW2.1,SW2.3`（E42 后）。`esp32c3_l079_audit.py`：`VALUE_TEXT_HIDDEN` 只判 `={Value}`（`={Manufacturer Part}` 允许隐藏）。
- `design/esp32c3-minimal/evidence/e42-final/`：终态 snapshot-P1..P4、wire-audit/graph/coincide P1–P3、accept-P1..P3、e42-audit、l079-after-audit；`shots/e42-P1..P4.png` 渲染图。


### E46（L-088）新增/更新脚本

| 脚本 | 用途与验收 |
|---|---|
| `scripts/lib/pcb_rules_to_json.py` | 把 canonical `rules/pcb-placement-rules.yaml` 生成 `rules/pcb-placement-rules.json`（Node/EDA 无 YAML 依赖）；Python 回归断言二者等价。 |
| `scripts/lib/pcb-preflight.js` | **PCB 摆放纯函数断言库**：L0 板内/天线 keepout + P-01/P-01b/P-02/P-03(2D)/P-04/P-05 + `estimateTextBox`/`resolveConflicts`/`applyWaivers`；不依赖 EDA。输入 `placement-spec + geometry-snapshot + rules JSON`，返回 errors/warnings/infos/waived/rejected/decisions。 |
| `scripts/lib/pcb-preflight.test.cjs` | Node 负例/权限/基线回归：真实 v1→`ok:false`（P-04 7 + P-05 9），真实 v2 actual→`ok:true`（0 ERROR，15 条 P-02 L4 WARN）；P-01/P-01b/L0/P-04/P-05 负例；L1 AI waiver 被拒、user 可用；L3 AI 需 reason+evidence。命令 `node scripts/lib/pcb-preflight.test.cjs` → PASS。 |
| `scripts/lib/pcb_plan_snapshot.py` | 离线从 spec + `02-imported-geometry.json` + holes 生成 planned geometry snapshot（mm；按器件 rot 旋转局部焊盘并交换 90/270 的矩形宽高）；用于写前预判/负例；**不替代 EDA actual readback**。 |
| `scripts/build/esp32c3-pcb-g4a-v2-apply.src.js` + `scripts/build/gen_esp32c3_pcb_g4a_v2_apply.py` → `scripts/build/esp32c3-pcb-g4a-v2-apply.js` | **G4a-v2 唯一 apply**（生成式内联 spec/planned snapshot/rules/preflight）：先 preflight（不通过 return 不写）→ guard 当前 PCB/26 件/4层/1板框/2机械/4孔 → 写入 spec 的 26 器件坐标/旋转 → 隐藏所有可见属性文字 → save/回读。输出 `design/pcb-g4a/19-g4a-v2-apply-result.json`。 |
| `tests/test_pcb_placement_rules.py` | Python 回归 10 tests：YAML==JSON、C-01~C-04 冻结、v1/v2 JSON schema、实际几何重叠/间距/边/孔、v1/v2 preflight、PCB netmap 25/97/26 diff0、调用 Node tests、apply 结果、规范标题 v0.3。 |
| `scripts/audit/pcb-snapshot-probe.js`（只读探针，`lceda-pro invoke --code-file`） | 从 EDA 实际回读 pads(x/y/rot/pad shape)、attrs、strings、holes → mm geometry snapshot；**坑：按 `p.rot` 交换 90/270 的 w/h**。产出 `design/pcb-g4a/geometry-snapshot-v1.json` / `geometry-snapshot-v2-actual.json`。 |

E46 证据/规则：`rules/pcb-placement-rules.{yaml,json}`、`schemas/pcb-placement-spec.schema.json`、`design/pcb-g4a/{placement-spec-v1,placement-spec-v2,geometry-snapshot-v2-planned,geometry-snapshot-v2-actual,preflight-v1,preflight-v2-actual,19-g4a-v2-apply-result,20-pcb-netmap-v2,21-drc-after-v2,22-v2-geometry-audit}.json`、截图 `23/24`。状态：E46 完成至 G4a-v2 仅摆放；G4b/真实丝印/E45 叠层未开始。


### L-089 新增只读审计脚本

| 脚本 | 用途 |
|---|---|
| `scripts/audit/pcb-footprint-silk-audit.py` | 只读解析 `.epcb2` 嵌入 FOOTPRINT 的 Top Silk layerId=3 POLY（L/ARC/CIRCLE），按器件 x/y/angle 转 mm，算丝印墨迹（中心线±线宽/2）到实际焊盘 AABB 的净距及不同器件丝印互压；输出 `design/pcb-g4a/29-footprint-silk-audit.json`。当前：36 组丝印×它件焊盘重叠、225 段对不同器件丝印互压（13 对归属器件）。不替代 P-05b 正式断言；待用户确认阈值/规则后接入 preflight。 |


| `scripts/audit/pcb-interface-clearance.py` | L-091 方向性接口试算：读 `29-footprint-silk-audit.json` 的 silkSegments + 实际 geometry snapshot；按接近轴投影带内最外侧材料选 silk-silk / silk-pad / pad-pad；输出 `design/pcb-g4a/30-interface-clearance-v2.json`。当前 325 对：23 ERROR（15 silk-silk +8 silk-pad），0 WARN，302 green（阈值0.15/0.20，YAML P-05b provisional）。尚未接入 preflight。 |


### L-092 新增/更新（G4a-v3 重排）

| 脚本/产物 | 用途 |
|---|---|
| `scripts/build/esp32c3-pcb-g4a-v3-apply.src.js` + `gen_esp32c3_pcb_g4a_v3_apply.py` → `esp32c3-pcb-g4a-v3-apply.js` | G4a-v3 唯一 apply（生成式内联 v3 spec/planned snapshot/preflight/rules）；写前备份 `design/backups/esp32c3-pre-pcb-g4a-v3/`；实际结果 `design/pcb-g4a/31-g4a-v3-apply-result.json`。 |
| `design/pcb-g4a/32-footprint-silk-v3.json`、`33-interface-clearance-v3.json` | G4a-v3 实际回读的封装丝印与方向性 P-05b（0.15/0.20）审计：ERROR0/WARN12/绿区313；v2的23 ERROR 清零。 |
| `design/pcb-g4a/34-preflight-v3-actual.json`、`35-pcb-netmap-v3.json`、`36-v3-geometry-audit.json`、`37-drc-after-v3.json`、`38/39` 截图 | v3实际preflight（0 ERROR/18 WARN）、网表diff0、焊盘最小间距0.399/边0.305/孔≥1.759、严格DRC仅105未连、真实GUI。 |
| `rules/pcb-placement-rules.yaml/json` | 新增 `P-06`（L2b_placement_density，WARN/优化目标）与 `priority_order` 的 L2b 层；P-05b仍 provisional trial。 |


### L-095~L-097 新增（PCB 经验/丝印脚本）

| 脚本/产物 | 用途 |
|---|---|
| `scripts/build/esp32c3-pcb-passive-silk-markers.js` | 项目库 C0603/C0805/R0603 丝印标记 profile：电容竖短线（0603 16mil/3mil、0805 20mil/4mil）、电阻横短线（0603 16mil/3mil）；可重复执行的后读校验脚本。 |
| `scripts/build/esp32c3-pcb-g4a-v4-footprint-trim.js` | 最初把被动器件完整外框裁成中心 tick 的历史脚本（保留作可追溯）。 |
| `docs/cli-playbook.md` P96 | `openInEditor→getDocumentSource→updateDocumentSource` 的项目库封装改法、墓碑行坑、标记坐标/单位与新脚本说明。 |
| `docs/log.md` L-094~L-097 | A-plan 对称布局、孔位、阻容丝印形状、随封装增长参数与9P原理图器件定位。 |


### L-099 更新（G4a-v5 收尾）

| 脚本/产物 | 用途 |
|---|---|
| `scripts/audit/pcb-snapshot-probe.js` | 修正 ELLIPSE/OVAL 焊盘 mm/mil 混合单位与 pin.rotation 宽高交换；旧 v2–v4 证据保留历史。 |
| `design/pcb-g4a/60…69`、`placement-spec-v5.json`、`geometry-snapshot-v5-actual.json` | G4a-v5 实际证据：9+9 排针、49.8mm 板高、机械轮廓下移、P-05b 全绿 325、preflight 0err/22warn、几何审计、网表、DRC、原理图 DRC、GUI 截图。 |
| `design/esp32c3-minimal/expected-netmap-v5.json` | 排针功能迁移后的期望网表（25网/97连接；J2.10=IO5→J3.2）。 |
| `docs/cli-playbook.md` P97 | 板框 IPCB_Polygon 修改、快照探针单位/旋转坑、9+9 导入手顺。 |


### L-100 新增（G4b 布线启动）

| 脚本/产物 | 用途 |
|---|---|
| `scripts/build/esp32c3-pcb-g4b-route-usb.js` | Tier1 USB/CC 六网手工布线脚本（32段0.20mm线+6个Ø0.5/孔0.3过孔；可重跑清空重建）。 |
| `design/pcb-g4a/70-g4b-usb-route-result.json`、`71-g4b-drc-after-usb.json` | 布线结果与严格DRC：仅91未连接，无间距/尺寸错误。 |
| `design/pcb-g4a/74-g4b-routing-plan.json` | 布线优先级计划：Tier1 USB/CC已布；Tier2电源/EN；Tier3一般GPIO/UART/LED；Tier4 GND铺铜/地孔。 |
| `docs/cli-playbook.md` P98 | 走线/过孔API、本板DRC最小间距、viaSize 0.5/0.3、Bottom避TH焊盘/安装孔、优先级与坑。 |


### L-114 新增（UNO R3 最小系统板原理图完善，2026-12-22）

| 脚本/产物 | 用途 |
|---|---|
| `scripts/audit/lcsc-datasheet.py` | 由 LCSC 料号（经 EDA `lib_Device.getByLcscIds` 的 `otherProperty.Datasheet`）或手册页 URL 下载具体料号 PDF，输出 PDF+`index.json`；空链接记 `NO_DATASHEET_LINK` 并回退原厂。用法：`python scripts/audit/lcsc-datasheet.py --lcsc C2687116 --session <sid> --out-dir design/uno-improve/datasheets/lcsc` 或 `--url <page>`。 |
| `scripts/build/uno-v10-apply-p1.js` | P1 USB/串口：加 F1 PTC + U5 LM66100（CE=VOUT）+ D2 USBLC6 + C10/C11；删 R1/R2、USB_DP/DN 直连 U2.5/6；TX/RX 绿灯 LED3/LED4+R8/R9；C6 Name→={Value}；支持 `resumeAfterDelete` 续建。 |
| `scripts/build/uno-v10-apply-p2.js` | P2 电源/复位：加 C12 10µF、C13 100nF、D3 1N4148WS；重建 RESET 树（C5.2/R5.1/SW1.1/C13.1/D3.A）；SW1.1=RESET/SW1.3=GND，SW1.2/4 显式 NC；C7/C12/C13 属性修复。 |
| `scripts/build/uno-v10-apply-p3.js` | P3 主控/排针：C8/C9/C2 改竖直并直连 U1.4/18/20；J2–J5 换 2.54mm 排母（同坐标，J2.1 保留 NC）；加 J7 4P 排母 OLED + R10/R11 4.7k 上拉；TP1–TP6 测试点；标题与 ICSP/TP/J7 注释。 |
| `scripts/build/uno-v10-annotate.js` | 零网表注释：P1 USB 保护链/TX/RX 含义、P2 C12/C7 说明、P3 OLED 注释位置修正、P4 使用说明（13 条文本）；幂等。 |
| `design/uno-improve/README.md` / `selection-and-datasheets.md` | 本轮拓扑、变更/验收/未验证项、数据手册依据与 API 实测；`evidence/` 存 live 回读/netMap diff/审计/format validate/渲染，`datasheets/` 存 PDF。 |
| `docs/cli-playbook.md` P102 / P103 | LCSC 数据手册链路（无 API/SSR/空链接回退/手册救命）；apply 的 projectId 一致性、恢复模式、Text.modify 异步覆盖、TP Name 单独隐藏、wire-audit 隐藏 Global attr 位置等。 |


### L-115 补强（UNO R3 画后 7 条可读性反馈，2026-12-22；只读审计 + 规范/断言）

| 脚本/产物 | 用途 |
|---|---|
| `scripts/lib/preflight.js` 新增导出 | `assertSpecialNetSymbols(labels, flags, opts)`：可见普通 Name 不得承载 +5V/+3V3/GND/VIN 等特殊网 → `POWER_NET_USES_NAME_LABEL`；flag 类型匹配 → `SPECIAL_NET_WRONG_FLAG_TYPE`。`assertWireBodyClearance(segs, comps, opts)`：导线穿过器件本体/pin hull+pad → `WIRE_CROSSES_COMPONENT_BODY`（优先 `bodyBBox`，端点接该器件 pin 的段豁免；缺省代理对连接器耳可能误报）。`assertFrameCentering(points, frame, opts)`：内容 bbox 中心偏移 > max(25,10%×框尺寸) → `FRAME_CONTENT_NOT_CENTERED`。`assertClusterProximity(targets, {maxGap:80})`：从属小件与所服务 anchor pin-hull 间隙 >80 → `COMPONENT_CLUSTER_TOO_FAR`。`assertLocalNetSharedTree(net, localPins, groups, labels)`：本地同网引脚须同一 WIRE 组且恰 1 个可见 Name → `LOCAL_NET_NOT_SHARED_TREE` / `LOCAL_NET_LABEL_COUNT`。`assertDefaultFont` 已有，改为活页全量运行。 |
| `scripts/lib/preflight.test.cjs` | 新增 L-115 测试（P3 U1 +5V Name 场景、C11×DTR [905,385→965,385] 穿体、U5 CE→VOUT 绕脚豁免、P1 c1 偏上、C10→F1 gap、XTAL1 双独立桩/标签数等）；运行 `node scripts/lib/preflight.test.cjs` → PASS。 |
| `design/uno-improve/L115-post-drawing-review.md` | 7 条用户反馈 → 规范类别/现有条款/缺口/存量或本轮来源/修复建议的完整映射；`design/uno-improve/evidence/l115-live-probe.json`、`l115-issue-findings.json`、`l115-issue-facts.txt` 为 live 只读实读与机检结果。 |
| `docs/cli-playbook.md` P104 | 画后活页可读性审计清单：wire-audit/graph/coincide/DRC 0 ≠ 可读性通过；新断言用法/规则名/假阳性说明；修复 8 步（本轮未改图，登记 B-27/E48）。 |
| `AGENTS.md` 17（修订）、23（新增） | 同网跨主要元件两侧禁止绕半圈（U3 +3V3 反例，U5 CE→VOUT 少连接侧例外）；新增 ㉒~㉘ 七类可读性/簇归属/构图/活页审计规范。 |

### L-116 新增（布局阶段）
- `scripts/audit/pcb-silk-drill-audit.py`：只读封装丝印墨迹↔TH/NPTH钻孔/槽孔净距审计（0.15 ERROR/0.20绿）；配合 `pcb-footprint-silk-audit.py`、`pcb-interface-clearance.py` 可在布局态发现 F1丝印压J2.5钻孔等 P-05b 漏项。用法见脚本头；本轮证据 `design/esp32c3-pcb-final/layout-final-silk-drill.json`（0 ERROR/4 WARN均J1自身库）。


### L-117 / E48 新增（UNO R3 七条画后问题整改，2026-12-22）

| 脚本/产物 | 用途 |
|---|---|
| `scripts/build/uno-e48-apply.js` | E48 唯一 apply 脚本；args `{page:'P1'|'P2'|'P3'}`（projectId 默认当前工程；若传必须等于当前 UUID）。P1：两框整帧平移、C10→(110,550)、C11(990,305)/C6(1060,305)+延长 +5V 轨、隐藏特殊网 Name、字号归零；P2：c2/c3 平移、拆 U3 +3V3 环绕（U3.2/U3.4/C7.1 就近 Power flag）、C12→(50,430) 直接连 U3.3 +5V 树、U3.1 GND 改道(85,500)、C7 字号归零；P3：晶振 XTAL1/2 本地共享树+分支标签、U1/J2/J5/J6 全部特殊网 netflag、R10/R11→(915,185)/(915,225) rot180 直连 J7+共用 +5V。最终 live 由 live 自身 headless 会话执行三次 `v.ok True/errors []/drc []/save True`。 |
| `design/uno-improve/E48-remediation-report.md` | E48 执行/验收报告：逐项改动坐标、最终计数、审计、目检、事故与恢复、边界。 |
| `design/uno-improve/evidence/e48-final-P{1,2,3,4}-{snap,wire-audit,graph,coincide,drc}.json`、`e48-final-P*.png`、`e48-final-P2-u3.png`、`e48-final-P3-crystal.png`、`e48-final-P3-u1-left.png` | live 最终审计与 renderRegion 图像证据；`e48-after-probe.json`/`e48-issue-findings.json` 为新断言结果；`e48-disk-final-files.json` 为落盘哈希/mtime/validate；`e48-visible-reopen-probe.json` 为重开可见窗口只读回读。 |
| `docs/cli-playbook.md` P105 | 长 invoke 超时/并发 probe 导致内存跨页脏；`lceda-pro stop` + 备份回滚 + live 自身 headless apply；禁止跨路径复制 `.esch2`（path/UUID 绑定）；netflag 不可 modify 需删建；wire 重建方向归一/旧组定位用无序线匹配；居中外扩符号图形与排除注释；flag 放置避让 stub 列。 |
| `design/snapshots/uno-improve-after-E48-P{1,2,3,4}.json` | E48 后四页四件套快照；对比基线 `uno-improve-before-E48-P*.json`：netMap 逐键等同，四页 DRC 0。 |

### L-118 新增（C10/C7 旗标合并与 Y1 晶振基准布局，2026-12-23）

| 脚本/产物 | 用途 |
|---|---|
| `scripts/build/uno-l118-apply.js` | L-118 唯一 apply 脚本；args `{page:'P1'|'P2'|'P3'}`。P1：C10→(110,540)，删除独立 VBUS_IN@(75,570)，共享 F1.1 的 Power VBUS_IN@(150,560)（C10.1 110,560—Flag150,560—F1.1 180,560），C10 GND 线 [110,500→110,520]。P2：删除 C7 独立 +3V3@(190,350)，C7.1(150,320)—(210,320)—U3.4(210,460)—共享 Power +3V3@(240,460)，U3.2 左侧 flag 保留。P3：C3→(80,555) rot270、C4→(215,555) rot270（22pF ±15件→pin1上570/pin2下540）；GND flags(80,500)/(215,500) 正下方；XTAL1/XTAL2 水平 rail y570 + 节点上短分支标签@(115,600)/(195,600)。live headless 三次 ok/save/drc[]，10.7/9.0/15.9s。 |
| `scripts/lib/preflight.js` 新增导出 | `assertCapPowerFlagSharing(caps, groups, opts)`：`CAP_POWER_FLAG_NOT_SHARED` / `CAP_POWER_TARGET_NOT_SHARED`（局部同网电容必须与目标脚同组共享同网 Power flag）；`assertCrystalLoadLayout(items)`：`CRYSTAL_LOAD_CAP_NOT_VERTICAL` / `CRYSTAL_LOAD_GND_NOT_BELOW` / `CRYSTAL_LOAD_NOT_ON_HORIZONTAL_RAIL` / `CRYSTAL_LOAD_ROUTE_NOT_HORIZONTAL` / `CRYSTAL_LABEL_NOT_ON_BRANCH`。 |
| `scripts/lib/preflight.test.cjs` | 新增 L-118 两组正/反例测试：C10/C7 旧独立旗标判 `CAP_POWER_TARGET_NOT_SHARED`、共享正例 pass；晶振旧横放/ GND 不在下/不同 rail/绕行路径/主干中点标签均命中对应规则、本次基准布局 pass；`node scripts/lib/preflight.test.cjs` PASS。 |
| `design/uno-improve/L118-wiring-norms-report.md` | L-118 报告：三项改动坐标/近景/验收 + 规范与约束一般化映射（AGENTS 17/18/23 增补、两条新断言、四原则、边界）。 |
| `design/uno-improve/evidence/l118-*`、`design/snapshots/uno-improve-after-L118-P*.json` | live 最终审计/渲染/落盘哈希/重开可见 probe：`l118-final-P{1,2,3,4}-{snap,wire-audit,graph,coincide,drc}.json`、`l118-final-P1..P4.png`、`l118-final-P1-c10.png`、`l118-final-P2-u3.png`、`l118-final-P3-crystal.png`、`l118-issue-findings.json`、`l118-disk-final-files.json`、`l118-visible-reopen-probe.json`。 |
| `docs/cli-playbook.md` P106 | 局部同网电容共享唯一 Power 旗标；晶振负载/模拟滤波电容默认竖直 rot270、GND 正下方、上端水平 rail、短分支标签；world pin ±15/±20 偏移陷阱；规范化四条方法与新断言。 |

### L-119 元件对齐
- `scripts/build/esp32c3-l119-align-pcb.js`：幂等布局脚本（R9.x→23.95、F1.y→24.35），只 modify 后保存，不创建任何走线/过孔/铺铜/文字。
- `scripts/lib/pcb-preflight.js`：新增 `componentAlignmentCenter` 与 `assertComponentAxisAlignment`；`runPcbPreflight` 消费 placement-spec.alignmentGroups，按 P-09 输出 `P09_COMPONENT_AXIS_ALIGNED` / `P09_COMPONENT_AXIS_MISALIGNED`。示例 `design/pcb-g4a/placement-spec-v7-align.json`。


### L-119/L-120 新增（UNO R3 同网局部支路顺序“标识 → 电容 → 目标引脚”，2026-12-23）

> 编号说明：并行 ESP32-C3 任务占用了 L-119 日志号；本项 UNO 工作代码/证据用 `l119` 前缀，日志/playbook 用 L-120/P108。

| 脚本/产物 | 用途 |
|---|---|
| `scripts/build/uno-l119-apply.js` | L-119 唯一 apply 脚本；args `{page:'P1'|'P2'|'P3'}`；基线 L-118 终态（37/40、28/19、47/84）。P1 C10：VBUS_IN旗标→(75,560) 外侧左，rail `75→110(C10.1)→180(F1.1)`；C1：CH_V3标签→(640,320) 外侧左分支，rail `640,295→665→790`。P2 C7：+3V3旗标→(120,320) 外侧左，树 `120→150(C7.1)→210,320→210,460(U3.4)`；C12：+5V旗标→(35,480) 经(35,450)，树 `35,450→50(C12.1)→75,450→100(U3.3)`+D1.2支路；随后整个 c1 电路（D1/U3/C7/C12、7 flags、7 wires、属性）整体右移+30x 保持框居中（c1内容bbox [65,260,240,500]，P2c1 dx=-7.5/dy=-10 通过）。P3：XTAL1标签分支→外侧左节点(55,570)/标签(55,600)，rail `[55→80(C3.1)→130(Y1.1)]`；XTAL2→外侧右节点(230,570)/标签(230,600)，rail `[170(Y1.2)→215(C4.1)→230]`；C9→(970,515)（pin1@970,535/pin2@970,495，Name@986,470，GND@970,465线[970,465→970,495]），+5V旗标→(1015,515) rot180，树 `900(U1.18)→970(C9.1)→1015,535`+`1015,515→1015,535`；C2 AREF rail `900(U1.20)→1050(C2.1)→1085`，标签移至(1085,555)。`shiftClusterInFrame` 实现在脚本内：netflag 删除重建、wire组删除重建、实际器件move+属性偏移。live headless三次 13.3/33.0/21.7s，均 ok/save/drc[]。 |
| `scripts/lib/preflight.js` 新增导出 | `assertCapBetweenIdentifierAndPin(items)`：局部同网支路顺序（标识→电容→目标引脚）；错误 `CAP_NOT_BETWEEN_IDENTIFIER_AND_PIN`、`CAP_IDENTIFIER_OR_TARGET_MISSING`；输入 `{net,ref,capPin:{x,y},identifiers:[{kind,name,x,y}],targets:[{ref,pin,x,y}],segs}`；同网图按节点切段后要求存在标识节点与目标脚节点使 capPin 位于两者路径之间且不等于两端。`assertCrystalLoadLayout` 标签分支检查放宽为可挂轨道上电容外侧节点（顺序交新断言）。 |
| `scripts/lib/preflight.test.cjs` | 新增 L-119 测试组：C10 正例/旧旗标在中间反例、新 Y1 正例/旧标签夹中间反例、新 C12 正例/旧节点中间反例、U1.4基准正例、缺标识/目标负例；`node scripts/lib/preflight.test.cjs` PASS。 |
| `design/uno-improve/L119-routing-order-report.md` | L-119/L-120 报告：规则定义/基准/例外、8处旧问题→新坐标、P2整簇+30居中、验收、规范补强表、方法坑与边界。 |
| `design/uno-improve/evidence/l119-*`、`design/snapshots/uno-improve-after-L119-P*.json` | live最终证据：`l119-live-p1..p3.json`、`l119-after-probe.json`、`l119-issue-findings.json`（新态capOrder全0）、`l119-before-findings.json`（旧L-118态抓出8项）、`l119-final-P{1,2,3,4}-{snap,wire-audit,graph,coincide,drc}.json`、`l119-final-P1..P4.png`、`l119-final-P1-c10.png`/`l119-final-P1-c1.png`/`l119-final-P2-u3.png`/`l119-final-P3-crystal.png`/`l119-final-P3-c9c2.png`、`l119-disk-final-files.json`、`l119-visible-reopen-probe.json`。 |
| `docs/cli-playbook.md` P108 | 规则/反例/基准、最终坐标、落盘坑（异名旗标碰撞、C9 Name、外移后框居中需整簇平移+30、flag/wire重建、crystal断言放宽、旧probe对照）。 |

### L-120 首批受控布线/断言
- `scripts/build/esp32c3-l120-usb-out-pair.js`：专用 USB_OUT_DIFF 两网相切圆弧生成器（L1、w.20mm、0过孔、幂等、仅自身两网）。
- `scripts/audit/pcb-route-geometry-audit.py geometry out [--plan plan]`：离线检查纯直线硬直角、圆弧半径、弧线相切、计划允许层/单网内层/过孔上限。`tests/test_pcb_route_geometry_audit.py` 5例；实测首批 geom-audit2 ok/errors0。
- `design/esp32c3-pcb-final/layer-plan-L120.json`：逐网层分配计划（L1短关键/L2完整GND/L3电源/L4长线与总线）；仅计划，未做内层铺铜。


### L-121 USB_IN_DIFF 成对布线
- `scripts/build/esp32c3-l121-usb-in-diff.js`：仅USB_DP_IN/USB_DM_IN，保留已布USB_OUT；Bottom并行干线x24.20/x24.75、Top入口/保护分支、6显式过孔、DP等长绕线；幂等重跑。
- 实测几何审计42线25弧6孔全绿；原生DP_IN60.5360mm/DM_IN60.6389mm差.1028mm，DRC仅111未布线ConnectionError，两网无Clearance/DiffPair错误。


### L-122 VBUS_FUSED 粗直线（电源入口首段）
- `scripts/build/esp32c3-l122-vbus-fused.js`：F1.2→D7.2 Top直线w0.50mm、0孔/弧，幂等。实测几何审计ok，DRC仅109未布线ConnectionError；USB_VBUS/EXT_5V/+5V/+3V3仍未布。
- 圆弧半径规则见 `rules/pcb-routing-rules.yaml corners.radius_policy_L122`、P109：默认新弧.30-.50mm；已有紧空间.18-.32mm对USB Full-Speed够用，受控高速>=3×线宽目标未签核。


### L-124 USB_VBUS 外绕布线
- `scripts/build/esp32c3-l124-usb-vbus.js`：A4/B4向上出线避开J1槽区；Bottom经显式4孔与x7.00主干接D2/F1；B4支路绕行DP_IN底层ESD树（x15.10→y13.20→x8.70→y8.801）。实测55线30弧10孔几何审计ok，原生DRC仅105未布线ConnectionError。

---

## PCB 路由通用策略与审计（2026-12-23 新增）

> 规范：`docs/pcb-routing-policy.md`（通用层）与 `docs/pcb-domain-guidance.md`（大电流/精密模拟/开关电源/RF 高速等特定方向简报）。旧 `rules/pcb-routing-rules.yaml` 是 ESP32-C3 项目历史/战术规则，不把它当跨板默认值。

| 脚本/文件 | 用途 | 调用/输入 | 输出与边界 |
|---|---|---|---|
| `scripts/audit/pcb-routing-policy-audit.py` | 离线 policy 驱动路由审计：网络类层/线宽/过孔上限、宽度相关弧半径、长斜线、大电流铺铜/层覆盖/实填、多网分割平面实际网络、GND 缝合数量、via-in-pad 模式、**近同址重复过孔/钻孔重叠**、**蛇形等长组实际铜长极差**、单双面计划、测试点、叠层厚度、原生 DRC 门；支持具名 waiver；蛇形弧按 `arcRole:serpentine` 单独处理，teardrops 独立统计 | `--geometry geo.json --policy policy.yaml --out report.json`；mm JSON/YAML。输入：lines/arcs/vias + 可选 pours/teardrops/pads/components/testPoints/stackup/drc | JSON verdict PASS/FAIL、errors/warnings/infos/waived、per-net 统计、`checks.viaIntegrity/lengthTuning/teardrops/planeNetsByLayer`；退出码 0=无 active errors/1=FAIL。**只读离线静态审计**；不写 EDA、不替代原生 DRC/板厂 DFM；铜颈/热载流/SI/EMI/平面区域间距仍需专项/原生 DRC |
| `rules/pcb-routing-policy.yaml` + `schemas/pcb-routing-policy.schema.json` | 通用 starter policy 模板与机器 schema；`defaults`<`classes`<`nets` 合并；`nets:{}`、`assembly.plan:null` 故意要求项目填写 | `jsonschema.validate(policy, schema)`；复制到项目后填写 nets/工艺阈值 | 模板数值为评审起点，不是普适常数；`scope:generic_starter`。示例 `examples/pcb-routing/policy-example.yaml` 来自电源分析仪 review，不是出厂预设 |
| `examples/pcb-routing/smoke-*` | 合成最小 PASS 夹具（一条信号线+GND via+参考面+TP+DRC passed），用于学习 CLI/输出 | 见 `examples/pcb-routing/README.md` | `smoke-audit.json` PASS；只测试 schema/算法，无 EDA 操作 |
| `tests/test_pcb_routing_policy.py` | unittest 20 例：PASS、schema、宽度/层、铺铜缺/未填/缺层、弧半径比/abs、serpentine 跳普通弯且计长、teardrop 不计弯、长度组通过/超差/缺网、近同址过孔组/异网同址/钻孔重叠、斜线、过孔上限、via-in-pad forbid/filled/restricted、TP、plane/stitch、DRC 缺/未检查/violations/中间开放、单双面、叠层、未分类网/waiver、CLI、旧审计阈值覆盖 | `python -m unittest tests.test_pcb_routing_policy` | 20 tests OK（offline；不依赖 EDA）。测试中 `base_geo/base_policy` 是合成 fixture，不是实板读数 |
| `scripts/audit/pcb-route-geometry-audit.py`（更新） | 低层几何审计保持原默认（ESP32-C3 紧档 .15–.50 mm / 3.5 mm）；新增 `--arc-r-min-mm`、`--arc-r-max-mm`、`--max-long-diagonal-mm` 覆盖 | 旧调用不变；其他板按类别用新 policy 审计并/或显式覆盖旧器 | 旧测试 5 例仍兼容；**不再把旧默认半径当通用要求**；`ROUTE_SHARP_LINE_CORNER`/相切等仍由本器负责 |
| `design/power-analyzer-pcb-review/` | 复盘证据：`export_policy_geometry.py`→`target-geometry.json`（1042线/621弧/335孔/53个含plane的填充对象/524 pads/6 TP）；`policy-audit-example.json` 用示例 policy 跑出 FAIL 99（94 via-in-pad、1 叠层异常、1 LCD 长斜线、1 极小弧绝对半径+2 弧比）；原工程只读 | `python design/power-analyzer-pcb-review/export_policy_geometry.py` 后按 README 调用 | 真实证据但 policy 为 `project_example`；示例故意严格，不代表目标板全部不合格；完整分析见其 `REPORT.md` |
| `design/liangshan-pi-pcb-review/` | 立创·梁山派开发板复盘：`probe-output.json`/`pads-output.json` 只读副本回读；`export_policy_geometry.py`→`target-geometry.json`（2438线/164蛇形弧/1138 tears/429via/85件/stackup total1.600048mm）；`policy-audit-example.json` 用 `examples/pcb-routing/policy-liangshan-example.yaml` 得 FAIL 11（原生DRC 16违规：1平面间距+14 hole pairs+1netlist mismatch；10组近同址过孔多12个对应14 hole pairs；等长组A0-A5 spread1.284mm通过示例1.5mm；via-in-pad 0/429）；`analyze_wiring_logic.py`→`wiring-logic.json` 记录同网拓扑/异网间距/跨层交点近似（非DRC） | `python design/liangshan-pi-pcb-review/export_policy_geometry.py`、`analyze_wiring_logic.py`；完整 `REPORT.md` | 导入副本原生 DRC **failed**，只能当布局风格参考；未修改原工程/未waive DRC。连线逻辑结论：EXMC_D0点对3T树、RESET复位树、3V3/GND多局部去耦簇+平面、异网直段最小边距约0.1524mm/同层不交、Top-Bottom约1600异网交叉靠内层隔离 |
| `design/liangshan-pi-pcb-review/analyze_silk_vias.py` → `silk-via-evidence.json`、`SILK-VIA-REPORT.md` | 丝印：232 ATTR全隐藏、101可见STRING(Top21/Bottom80)、字号1.016–2.794mm/线宽0.254多数、Bottom79/80标签y对齐排针引脚行、Top功能字视觉居中/旋转组；过孔位置：429via=131直接同网SMD焊盘短线+163中途/分支+135平面/stitch，0盘中孔；短扇出线中位约1.07mm、p95约2.41mm、119/131沿行法向 | `python design/liangshan-pi-pcb-review/analyze_silk_vias.py` | 通用规范见 `docs/pcb-silkscreen-and-via-layout.md`；ATTR全隐藏但无装配图、原生DRC failed16，不能照抄为通用默认/签核；丝印估算框不等于真实字形/板厂DFM，via分类为近似几何 |

**实测口径补充**：新审计在离线合成 fixture + 电源分析仪/梁山派源数据导出上验证；**本轮未新增真实 EDA 写铺铜/改过孔脚本**，真实写入仍按原流程备份→写→重开→重铺→回读→原生 DRC。几何输入中 `pours[].filled`/`vias[].filled` 必须来自真实回读或明确 false，不可由 DRC passed 推断为已填。`pcb-route-geometry-audit.py` 原有 5 例 + 新路由策略 20 例 + 摆放17例一起回归；梁山派导入副本的原生 DRC 失败/重复孔/netlist mismatch 已如实记录，不当作通过。


## L-135~L-146 实板布线/铺铜/丝印脚本（ESP32-C3，2026-12-23）

- `esp32c3-l135-3v3-main.js`：+3V3整网，Top/Bottom局部+7显式过孔。`esp32c3-l136-io2.js`：IO2 R9→via→L3(layer16)绕TH到J2.7。
- `esp32c3-l137-p2-io8-io9.js`：IO8/IO9 Bottom并行通道及SW2.2顶层绕行。`esp32c3-l138-p2-en.js`：EN Top窄通道+L3主干。
- `esp32c3-l139-cc-esd-l3.js`：CC1/CC2 ESD分支L3小跳线（各2孔）。`esp32c3-l140-led-io4.js`：LED_PWR/LED_USER短直连；IO4移至L3 x3.2→J2.9。
- `esp32c3-l141-right-io-l3.js`：IO10/RXD/TXD右侧L3三通道入J3.7/8/9。`esp32c3-l143-inner1-io567.js`：IO5/6/7走Inner1(layer15)。`esp32c3-l144-inner1-io01.js`：IO0/IO1 Top弯引+L2直达J2.5/6。
- `esp32c3-l146-io3.js`：IO3 L3主干→J2.8 + Bottom x22.5 R6分支，2过孔。最终全部27信号/电源网连通；几何187线90弧38孔 audit ok，DRC仅GND39条。
- `esp32c3-l147-gnd-pour.js`：旧参数空填充复现记录（已被L150替代工作流）。`esp32c3-l150-gnd-finalize.js`：验证的铺铜API `solid+preserveSilos=true→save→rebuild`；Top/Bottom成功实填。**实填后GND DRC仍48条未整网连通，不得当完成**；GND stitch/tracks待做。
- `esp32c3-l149-silk-layout.js`：删除旧板级文字并生成Top19条（USB-C+J2/J3脚名，alignMode=5居中）/Bottom2条（标题版本，mirror=true）；已保存回读。证据与复盘见`docs/pcb-actual-routing-lessons-L120-L150.md`。

- `scripts/audit/pcb-reference-silk-audit.py`：L-155/156 全元件可见位号断言（36/36、字号≥阈值、居中轴对齐WARN）；`scripts/audit/pcb-gnd-via-placement-audit.py`：GND过孔相切优先/边压/焊盘内具名豁免分类；均只读离线估算，需真实渲染/DFM复核。

- `scripts/audit/pcb-pad-axis-alignment-audit.py` + `tests/test_pcb_pad_axis_alignment.py`：P-10同向元件近轴焊盘候选/预期轴对齐断言（advisory WARN；不改板）。

### L-163 新增：原理图现状只读摘要（`scripts/audit/schematic-brief.js`，2026-12-23）

| 脚本/产物 | 用途 |
|---|---|
| `scripts/audit/schematic-brief.js` | **通用只读原理图现状摘要**（首个入口，替代临时 probe/直接翻 .esch2）。自动发现当前 Schematic 所有页，逐页只读激活并恢复原页；输出 `schema:"schematic-brief/v1"`：project、pageOrder、netMap（`sch_Netlist.getNetlist()`，40网/177连接实测）、每页 counts（components/realComponents/netflags/wires/wireGroups/labels/visibleLabels/frames/texts/drc）、components（ref/value/name/x,y,rot + pins n/name/x/y/nc）、netflags、notes、drc{total,byType,items}；`args:{"detail":true}` 追加 wireGroups（活 API `getDocumentSource('active')` 源 LINE 真几何+Name 标签）、frames、labels、rawComponents（全部 attrs）。用法 `lceda-pro invoke --session <sid> --timeout 180000 --code-file scripts/audit/schematic-brief.js --args '{"detail":false}' > design/<project>-schematic-brief.json`；可选 `pages:['P1','USB输入与串口',uuid]` 过滤。实测 UNO 可见会话 007a5cc5… 14.0s/ok:true/24KB，证据 `design/uno-improve/evidence/uno-schematic-brief-final.json`。不替代 wire-audit/graph/coincide/preflight/renderRegion/round-accept 验收。 |

- 实测：PowerShell 直接 `lceda-pro invoke ... > out.json` 可能得 0 字节；用 Python `subprocess.run(capture_output=True)` 捕获 stdout 后 `json.loads` 写入正常（UNO 当前会话 14.0s、ok:true、24KB stdout）。只读调用可重试，写操作超时/空输出时按 P105 处理，不要盲目重发。

- **字段/稳定性说明**：`components[].value` 已解析为实际显示值（`Value` 属性或 Name 模板 `={Value}`/`={Manufacturer Part}`；同时给 `mpn`/`description`/`name`）。每页 `getAll` 内置最多4次重新 activate+等待重试（实测可见会话偶发 `SYS_ApiError: 获取所有器件失败`）；加固后 UNO 连续两次完整成功 19.4s/18.9s、4页无 error、netMap 40网/177连接。

## L-165 · UNO R3 PCB 工作副本项目脚本（2026-12-23）
目录 `design/uno-r3-pcb/scripts/`，不修改通用skill：`01-import.js`（导入）、`02-pcb-snapshot.js`（mm回读）、`03-place.js`（outline/NPTH/placement）、`04-drc.js`、`07-diagnose-drc.js`（native DRC→对象映射）、`route_uno.py`（两层网格A*试验+补丁重跑）、`06-apply-routes.js`/`06a-clear-routes.js`、`14-gnd-pour.js`/`17-rebuild-pour.js`、`23-final-geometry.js`（EDA→policy geometry导出）、`gnd-stitch-plan.py`。最终结果及缺口：`design/uno-r3-pcb/README.md`、`skill-pcb-gap-review.md`。


## 通用实践审计（2026-12-23，跨项目可复用）
- `docs/pcb-general-practices.md`：通用 LAYER/ROUTE/VIA/POUR/SILK/ALIGN/CHANGE 规则与参数化边界；`SKILL.md`、`docs/pcb-routing-policy.md`、`docs/pcb-placement-rules.md`、`docs/pcb-silkscreen-and-via-layout.md` 已接入。
- `scripts/audit/pcb-gnd-via-placement-audit.py --net <NET> [--allow-inside REF.PIN,...] [--contact-mm .03]`：通用同网过孔相对焊盘分层：外相切优先，其次边重叠，焊盘内必须具名豁免；输出 `VIA_*` 通用码（旧项目报告里的 `GND_VIA_*` 为历史版本）。AABB 圆近似，不替代原生 DRC/DFM。
- `scripts/audit/pcb-reference-silk-audit.py`：每元件有可见板级位号、字号下限、轴对齐警告（只查 board strings，原生 ATTR/封装图形另查）。
- `scripts/audit/pcb-pad-axis-alignment-audit.py`：P-10 同向同网焊盘近轴候选 WARN、声明对齐组偏差异常 ERROR、相反朝向自动排除；不自动改板。默认 near 1.0mm/span 5.0mm/tol .01mm 均为 advisory，可由参数覆盖。
- `tests/test_pcb_generic_practice_audits.py` + `tests/test_pcb_pad_axis_alignment.py`：通用断言正反例回归；与既有 placement/geometry/routing policy 测试共同运行。
- 通用化原则：本文/规范只保留判断顺序、约束形状与机检方法；坐标、网络名、层号、阈值数值、waiver 留在项目证据/项目 policy。


### 通用 release gate 与规范收紧（2026-12-23 L-167）
- `scripts/audit/pcb-release-gate.py`：统一离线门禁，强制同时运行 policy audit + 低层几何审计（含 `ROUTE_SHARP_LINE_CORNER`、弧相切/半径等）。**完整 release PASS 必须带 `--snapshot`**，同时执行 viaPlacement/referenceSilk/padAxisAdvisory；输出 `ok/verdict/failedChecks/snapshotChecks/missingChecks/releaseReady`。缺 snapshot 默认硬 FAIL `snapshotChecks`/`NOT_CHECKED`；仅开发 smoke 可显式 `--allow-partial`（`verdict=PARTIAL, releaseReady=false`，不用于发布）。参数：`--arc-r-min-mm --arc-r-max-mm --max-long-diagonal-mm`（低层默认紧档非通用）、`--net --allow-inside --allow-hidden --ref-min-mm --expect`。不执行原生 DRC/DFM/热/载流/SI。实测 UNO `final-geometry-reopened.json`+`routing-policy.yaml`：无 snapshot→FAIL `[snapshotChecks]`；带 snapshot→FAIL `[geometry,referenceSilk]`（126硬角+49缺位号）。
- `pcb-gnd-via-placement-audit.py`：`--allow-inside` 仅布局无外置空间风险接受；输出 `process_caveat` 明示不是填平/塞孔/SMT批准，也不能绕过项目 `via_in_pad` forbid/filled_only/restricted。`--net` 参数化、通用 `VIA_*` 码。
- `pcb-reference-silk-audit.py`：默认每元件可见位号；`--allow-hidden REF,...` 仅登记项目隐藏补偿豁免 WARNING，仍需装配图/BOM/坐标补偿证据。
- `tests/test_pcb_release_gate.py`、`tests/test_pcb_generic_practice_audits.py` 新增覆盖；相关测试套件通过。


### L-172 · 布局/丝印质量审计（2026-12-23 用户反馈）
- `scripts/audit/pcb-layout-quality-audit.py --geometry ... --snapshot ... --plan ... --spec ... [--footprint-silk-report ...] --out ...`：FAIL非零。`LQ01..LQ12`覆盖12类问题；旧UNO板实际 `layout-quality-old-fail.json` 279 errors。
- `scripts/audit/pcb-release-gate.py` 新增 `--layout-spec --placement-plan --pcb-file [--footprint-silk-report]`；full PASS需 snapshot+layoutQualityChecks都执行且ok。缺layout spec硬FAIL `layoutQualityChecks`；`--allow-partial`仅PARTIAL/releaseReady=false。
- `tests/test_pcb_layout_quality_audit.py` 14项（baseline PASS+12类问题+text bbox）；`tests/test_pcb_release_gate.py` 5项。规范/根因映射：`docs/pcb-layout-quality-assertions.md`。


### L-194 通用化新增（2026-12-24）
- `scripts/fix/pcb-route-chamfer-plan.py <geometry.json> <geometry-audit.json> <out-plan.json> [cap_mm]`：**共享任意角倒角规划器**（schema `pcb-route-chamfer-plan/v1`），读取 geometry audit 的 `ROUTE_SHARP_LINE_CORNER`，支持90°/锐角，输出 replaced（短化原线）与 added（同net/layer/width对角段）；离线不改板，apply后必须重跑 geometry/DRC/铺铜。项目薄包装 `design/uno-r3-pcb/scripts/60-chamfer-plan.py`；测试 `tests/test_pcb_route_chamfer_plan.py`。
- `scripts/audit/pcb-layout-quality-audit.py`：新增 **LQ16** 板级丝印净空：出板/NPTH/opt-in板边距为硬判；过孔与同面器件 pin-hull 默认 WARNING，可经 spec `silk.clearance.forbidViaOverlap/forbidComponentBodyOverlap` 升为 ERROR；测试在 `tests/test_pcb_silk_assertions.py`。
- `scripts/audit/pcb-footprint-silk-audit.py`：新增 `actual_silk_layer(component)` / `pad_exposed_on_side(pad_layer,silk_layer)` 通用 helper（库丝印按实际元件面映射Top3/Bottom4，同面焊盘+TH可见）；测试 `tests/test_pcb_footprint_silk_side.py`。
- 仍项目专用的：`design/_tmp/plan_silk_l194.py`（带UNO槽位约束的丝印规划），未提升为通用自动排版器。

### L-196 原理图生命周期门禁（2026-12-25）
- `scripts/audit/schematic-lifecycle-gate.py --kind report --file design/<project>/schematic-design-report.md --root . [--out ...]`：原理图完成报告门禁。检查 `lceda-schematic-design-report/v1`、`status: complete`、requirements 版本/路径、prepared/verified 来源、8 个必需章节非空无占位符、`evidence_types` 至少 netmap/drc/render、`evidence[]` 真实存在。模板 `docs/schematic-design-report-template.md`；流程 `docs/schematic-workflow.md` §4。
- `scripts/audit/schematic-lifecycle-gate.py --kind eco --mode plan|close --file design/<project>/eco/ECO-xxx.md --root . [--out ...]`：ECO 门禁。plan 检查 `approved/in_progress`、确认来源、9 节完整、change_class/requirements before-after/affects；`pcb_started: true` 且 `function/topology/part/ref` 时强制 `affects` 含 `pcb`（`PCB_IMPACT_NOT_DECLARED`）。close 还要求 `status: verified/closed`、`verification_result: pass`、真实 evidence；affects 含 pcb 时 evidence_types 至少 netmap/drc/pcb-drc/pcb-release-gate。模板 `docs/schematic-eco-template.md`；流程 `docs/schematic-workflow.md` §5。
- `tests/test_schematic_lifecycle_gate.py`：10 项（报告 draft 拦截/完整通过/缺证据或类型/缺章节；ECO draft 拦截/plan 通过/PCB 影响未声明拦截/close 验证与证据要求/PCB 未开始不强制 pcb；SKILL 接线）。
- 选型阶段说明与漂移防控：`docs/schematic-workflow.md` §2 + `scripts/design/requirements_to_selection.py`（目录匹配、unresolved 不得猜）；完成报告与 ECO 模板已登记。门禁只查文档结构/证据存在，不等于技术正确或实际 EDA 回读。

### L-197 原理图/PCB 绘制过程合规保障 + PCB 生命周期门禁（2026-12-25）
- 流程文档：`docs/pcb-workflow.md`（P0 要求概述 → Kickoff → G4a 布局冻结 → G4b 布线/铺铜 → 统一 release gate → 完成报告 → PCB ECO；§5 专门写“绘制过程中 AI 如何保证符合规范”）；`docs/schematic-workflow.md` 新增 §3.1 原理图绘制过程合规保障。
- PCB 完成报告门禁：`scripts/audit/pcb-lifecycle-gate.py --kind report --file design/<project>/pcb-design-report.md --root . [--out ...]`。检查 `lceda-pcb-design-report/v1`、status complete、requirements/policy/placement/layout-spec 路径、prepared/verified、9 节非空无占位符、evidence_types 至少 `pcb-drc/geometry/routing-policy/layout-quality/release-gate/render`、evidence 文件真实存在。模板 `docs/pcb-design-report-template.md`。
- PCB ECO 门禁：`scripts/audit/pcb-lifecycle-gate.py --kind eco --mode plan|close --file design/<project>/pcb-eco/PCB-ECO-xxx.md --root . [--out ...]`。plan 检查 approved/in_progress、确认来源、9 节、change_class（layout/routing/pour/silk/policy/footprint/mechanical/stackup/other）、requirements before/after、affects 含 pcb（other 例外）；mechanical/stackup 必须 `requires_kickoff: true`；`requires_schematic_change: true` 必须有 `schematic_eco` 文件且 close 时该 schematic ECO 已 verified/closed；close 要求 status verified/closed、verification_result pass、evidence 至少 `pcb-drc/geometry/release-gate`，涉及布局/布线/铺铜/丝印/封装加 `render`，跨域加 `netmap/drc`。模板 `docs/pcb-eco-template.md`。
- 测试：`tests/test_pcb_lifecycle_gate.py` 11 项（报告 draft 拦截、完整通过、缺证据类型/文件、缺依赖/章节；ECO draft、plan 通过、affects 缺 pcb 拦截、机械/叠层需 Kickoff、原理图 ECO 引用校验、close 状态/证据）+ 既有 `test_schematic_lifecycle_gate.py` 10 项、`test_pre_design_requirements_gate.py` 均 PASS。**门禁只查文档结构/证据存在/关联文件，不等于技术正确、原生 DRC 或制造签核；实际 release gate/EDA 回读另行执行。未改 EDA/PCB。**
