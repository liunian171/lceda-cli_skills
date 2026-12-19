# ESP32-C3 最小系统板原理图 · 用户反馈审查（2026-12-20）

> **L-078 收口（2026-12-20）**：用户已批准 E41 的 A/B/C 三包并已执行完成。本文件保留为整改前审查证据；整改后终态见 [../final-verification.json](../final-verification.json)、[../README.md](../README.md) 与 [../evidence/e41-final/e41-audit.json](../evidence/e41-final/e41-audit.json)。四类缺陷均清零（12→0、4→0、10→0、7→0），canonical 25 网/97 连接、6 NC。

> 角色：审查者（只读）。**本报告只登记，不修改当前工程、生成脚本或 AGENTS 规范。**  
> 审查对象：新工程 `projects/ESP32-C3 最小系统板 · 原理图/`（UUID `d800722d…`），只读会话 `fa0abfaf…`。  
> 当前工程与 L-076 终态一致：四页 `netMap`/导线集合未变、DRC 0，说明下面问题是**上轮交付自身的缺陷**，不是用户改图导致。  
> 机判明细：[findings.json](findings.json)。当前快照：[current-P1.json](current-P1.json) … [current-P4.json](current-P4.json)。  
> 原始截图/渲染仍看 [../README.md](../README.md) 与 [../shots](../shots)。

## 1. 结论摘要

用户四条反馈**全部成立**，且都能追到“规范写得不够可机判 + 生成器默认值/人工排布选错”的系统原因：

| # | 现象 | 本次复核读数 | 根因定位（审查结论） |
|---|---|---|---|
| 1 | 许多 GND/+5V 网络符号与走线重合 | 30 个 netflag 中 **12 个**的符号本体方向与最后一段竖直来线同侧（`+3V3` 4、`+5V` 2、`GND` 6）；见 findings.issue1 | `preflight.assertSymbols` 只查类型/rot 枚举/网格/锚点在端点，**不查来线方向与符号本体方向**；生成器统一用 rot0/人工猜测旋转，未按“符号本体背向来线”摆放 |
| 2 | 四脚按键 1/2、3/4 内部短接；外部不必并线，另一侧可 NC | SW1/SW2 每只都把 1、2 两脚和 3、4 两脚分别并入 EN/IO9/GND；共 101 连接中 **4 个是重复内部连接**；显式 NC 仅 J1.A8/B8 | `cluster-spec`/`cluster_generator` **没有 NC 字段**，要求引脚入网；P86-1 还把“同器件直连被 EDA 丢弃”的绕行（离脚节点桥接）当成推荐解法，**没有利用内部短接→取一个代表脚+其余 NC** |
| 3 | R7/R10 的 +3V3 端、J1 的 VBUS/GND 脚存在多余折线 | **10 个**“单引脚→单 netflag”导线组有折线（P1×4、P2×4、P3×2）；加上按键/壳地双引脚冗余组后另有 4 组，共 14 个简化机会；findings.issue3 | 规范和生成器没有“**直连优先**、折线例外”的规则/断言；为了对齐标签/躲文字手工加了直角。`AGENTS 15` 只写“20 单位短线+符号”，没定义何时允许折线 |
| 4 | 几乎所有电容在走线的上方（常规去耦应挂在电源轨下方） | **7/7** 电容（C1–C7）全部 `rot90`；每只 pin1（+5V/+3V3/EN）的屏幕 y 都**低于** pin2（GND），即 GND 在上、正端在下；见 findings.issue4 | 人工生成器把 `rot90` 误当“pin1 朝上”，实际该库符号 `pin1=(-20,0)`，`R90` 后 `(0,-20)` 是屏幕下方；`preflight.assertOrientations` 只接受 `rot∈{90,270}`，**不按网络判断上下极性**；通用 `selection_to_wiring` 默认也是 90 |

## 2. 逐条证据与范围

### 2.1 问题 1：netflag 默认方向与走线重合

复核方法：从 `current-flags.json` 取每个 netflag 的 `(x,y,rotation,net)`，从 `current-P*.json` 的源线段找与其锚点相接的“最后一段”；按库默认几何/文字偏移确定本体朝向（Power rot0 向 +y、Ground rot0 向 −y、Ground rot180 向 +y）。若竖直来线与本体在锚点同侧，判为重叠候选。共 **12 个唯一 netflag**：

- P1：`GND@(70,120) rot180`、`GND@(70,320) rot0`、`GND@(180,310) rot0`、`GND@(370,680) rot0`、`+5V@(240,150) rot0`。
- P2：`GND@(400,320) rot0`、`GND@(380,580) rot0`、`+3V3@(230,500) rot0`、`+3V3@(230,620) rot0`、`+3V3@(440,470) rot0`。
- P3：`+5V@(300,210) rot0`、`+3V3@(330,225) rot0`。

另有**水平来线**上默认 rot0 的 GND/+5V 不受此判据影响（本体在锚点上下方、线水平），所以用户说“许多”而非“全部”。这类缺陷 DRC、netMap、wire-audit 的现有几何项**都不会报**；只能靠坐标/图形或目检发现。  
**规范缺陷**：`AGENTS 15/17` 只要求“Power rot0 朝上、Ground rot0 朝下”和锚点在端点，没有要求“**最后一段来线从引脚/节点进入锚点时，不能进入符号本体所占半平面**”。`preflight.assertSymbols`（`scripts/lib/preflight.js:154-166`）无此检查；`wire-audit`/`check-coincide` 也不查符号本体几何覆盖走线。  
**修复方向（待批）**：按来线方向重摆/重建上述 12 个 flag：竖直来线时让本体朝外（例如 pin 在上、线向下时 Ground 用 rot180；pin 在下、线向上时 Power 用 rot180）；水平来线保持连接点在最外端。并在共享 preflight 新增 `FLAG_BODY_OVERLAPS_WIRE`。

### 2.2 问题 2：内部短接按键的外部并线

- 设计输入本应记录：TS-1187A-B-A-B 四脚轻触开关的 **1–2 内部短接、3–4 内部短接**（用户本轮确认）。
- 当前：SW1.1/SW1.2→EN，SW1.3/SW1.4→GND；SW2.1/SW2.2→IO9，SW2.3/SW2.4→GND。既把同一内部节点用两根线并起来，又为了绕开“同器件两脚直连被 EDA 丢弃”的坑，额外走了 off-pin 节点桥。用户指出这些**外部并线完全多余**。
- 建议采用代表脚：SW1.1=EN、SW1.3=GND、SW1.2=NC、SW1.4=NC；SW2.1=IO9、SW2.3=GND、SW2.2=NC、SW2.4=NC。这样网络数仍 25，引脚连接 **101→97**，显式 NC **2→6**（J1.A8、J1.B8、SW1.2/1.4、SW2.2/2.4）；同时可删掉 4 个按键侧桥接分支，避免后续“同器件直连段”问题。
- **规范/脚本缺陷**：`schemas/cluster-spec.schema.json`、`cluster_generator.py`、`templates/cluster-apply.src.js` 均无 `noConnect`/`ncPins` 支持；`gen_esp32c3_minimal.py` 的 `nc()` 只在本地检查，并未在真实 apply 中自动落 `setNoConnect`（我们靠事后 `set-nc.js` 补 J1）。因此流水线把“必须人工补 NC”的步骤藏在了后处理里，且设计者倾向“把四脚都接进网”来满足全引脚入网。共享 `preflight.js` 也未包含 P86-1 的“同器件两脚直连段”检查（该检查只在本项目的离线 `gen_esp32c3_minimal.py` 里，通用流水线仍可能复发）。
- **文档缺陷**：我们刚写进 playbook 的 **P86-1** 把“每脚引离脚节点再过桥”当成修复范例，没有提“内部短接脚先取代表脚+NC”这一更根本的减线规则。应立即在文档层把它标为**待更正**，不能继续作为推荐做法。

### 2.3 问题 3：可以直连的 netflag 却加折线

机判口径：一个 WIRE 组只含 1 个引脚 + 1 个 flag，全部线段不共线（有拐点）→ 视为“可直连”的明确简化候选。共 **10 组**：

| 页 | 引脚/网络 | flag | 现有折线 | 建议直连方向（审查建议，未实施） |
|---|---|---|---|---|
| P1 | J1.B1A12 / GND | GND@(180,310) rot0 | 130,270→180,270→180,310 | 从 pin 水平直线向右到 flag；或竖直到下方正确朝向的 Ground |
| P1 | J1.A1B12 / GND | GND@(200,145) rot0 | 130,160→200,160→200,145 | 水平向右直接接 Ground（wire 水平 → 符号在锚点一侧） |
| P1 | J1.A4B9 / +5V | +5V@(240,150) rot0 | 130,170→240,170→240,150 | 水平向右直连 +5V（或竖直向下把符号朝外） |
| P1 | J1.B4A9 / +5V | +5V@(230,310) rot0 | 130,260→200,260→200,310→230,310 | 水平向右直连 +5V |
| P2 | U1.9 / GND | GND@(250,190) rot0 | 280,205→250,205→250,190 | pin 水平向左直接接 Ground（或竖直向上后朝外） |
| P2 | U1.19 / GND | GND@(400,320) rot0 | 360,295→400,295→400,320 | pin 水平向右直接接 Ground |
| P2 | R7.1 / +3V3 | +3V3@(230,500) rot0 | 260,520→230,520→230,500 | 从 pin 水平向左直连 +3V3（同 y），或竖直向下直连且转朝向 |
| P2 | R10.1 / +3V3 | +3V3@(230,620) rot0 | 260,640→230,640→230,620 | 同上，水平直连 |
| P3 | J2.1 / +5V | +5V@(300,210) rot0 | 270,235→300,235→300,210 | pin 水平向右直连 +5V |
| P3 | J2.2 / +3V3 | +3V3@(330,225) rot0 | 270,245→330,245→330,225 | pin 水平向右直连 +3V3 |

**注意**：这些直连必须和问题 1 的朝向共同修复；只把折线去掉但保留 rot0 会造成更严重的符号压线。若竖直直连，Power 朝下（rot180）/Ground 朝下或上要与来线相反。  
**还要一起处理的 4 组**：删掉内部短接按键/连接器壳脚的多余并线后，`P1 g_shell_top/g_shell_bottom`（J1.1/J1.4、J1.2/J1.3）、`P2 g_sw1_gnd/g_sw2_gnd`（SW1.3/4、SW2.3/4）会从“双引脚小树”变成单脚—flag，也应当直连；这一轮要先做问题 2 的取舍，才可避免在旧的错误拓扑上改折线。  
**目前可维持折线的多引脚树（需写明理由）**：P1 `g_out_3v3`（U2.2/U2.4 两 VOUT + C2/C4 共网络）、P2 `g_3v3_mcu`（U1.1+C5/C6 去耦树）、P2 `g_strap_pwr`（R8/R9 共用一个 +3V3 符号）。这些是网络分支/共地去耦/共享标志的拓扑需要；但“共用一个符号”是否优于各自就近放独立符号，也应按硬约束 17 的“就近/同侧”原则逐组评估，不能仅因少一个符号而绕远线。

**建议明确成可执行规则**（供 AGENTS 15/17 与 `generic-schematic-format` 增补）：
1. **默认直连**：一个引脚只接一个 Power/Ground flag 时，必须用与引脚水平或竖直对齐的单段直线到 flag（长度≥20 栅格），不得加无功能拐点；也不得为了成列/避字在 flag 前加折线（应先换 flag 侧/旋转/挪无源文字）。
2. **允许折线的条件**：① 同一网络多脚汇树（分支、合流）；② 避开器件本体/异网引脚/既有异网导线；③ 需要共用电源符号且直连会让两个以上同网脚绕行时；④ 实际外框/页边限制经审查记录。以上必须在 `wires[].note`/审查清单说明，不能只为“美观对齐”。
3. **netflag 朝向**：以“锚点处的最后一段来线方向”为判据，符号本体必须朝来线的反侧；水平来线可用默认竖立符号但连接点在最外端。`Power rot0=朝上、Ground rot0=朝下`需与“来线从哪边来”一起判，不再只看默认旋转是 0。
4. **成列对齐**只适用于**信号 Name 标签**；Power/Ground 的符号位置以“直连+不压线”优先，不能被“标签成列”反向迫使加折线。

### 2.4 问题 4：电容整体上下颠倒

用最终簇规格（几何与当前工程一致）计算每个电容的锚点/旋转/world pin：

| 电容 | 页 | 锚点 | rot | pin1（网） | pin2（网） | pin1 是否在 pin2 上方（屏幕 y 大） |
|---|---|---|---|---|---|---|
| C1 | P1 | (220,610) | 90 | (220,590) +5V | (220,630) GND | 否 |
| C3 | P1 | (260,610) | 90 | (260,590) +5V | (260,630) GND | 否 |
| C2 | P1 | (600,620) | 90 | (600,600) +3V3 | (600,640) GND | 否 |
| C4 | P1 | (640,620) | 90 | (640,600) +3V3 | (640,640) GND | 否 |
| C5 | P2 | (300,160) | 90 | (300,140) +3V3 | (300,180) GND | 否 |
| C6 | P2 | (340,160) | 90 | (340,140) +3V3 | (340,180) GND | 否 |
| C7 | P2 | (380,530) | 90 | (380,510) EN | (380,550) GND | 否 |

这些库电容均 `pin1=(-20,0)`、`pin2=(+20,0)`；按 `world = anchor + R_ccw(rot)·pin`：
- `rot90` 把 pin1 放到 `(0,-20)` —— 在本工程 EDA 的 y-up 画布上是**下方**（rot90 电容 = pin1 朝下，pin2 朝上）；
- 要让 pin1（电源/信号）在**上方**、pin2（GND）在下方，应使用 **rot270**（`R270(-20,0)=(0,+20)`），而不是 rot90。

当前结果：电容在屏幕上位于电源轨**上方**，GND 符号在电容上方/更高，正端在下——与用户观察完全一致。全部 7 只电容都如此，不是个别。**注意**：仅把 rot90 改为 rot270 且保持锚点，会把 pin1/pin2 网络对调导致短路/断网；正确修法是把电容本体下移 40（例如 C1 锚点 (220,610) rot90 → (220,570) rot270，使 pin1 保持 (220,590) 在 +5V 轨上）并重画 GND 支路到下方，或整体下移该电容与其 GND 分支。修复后 C7 pin1 EN / pin2 GND 仍须保持。

**规范/脚本缺陷链**：
- `AGENTS 18` 只写“电容竖直（rot90/270）、电源脚朝上、地脚朝下”，未写“**以网络和坐标判定**、不可只看旋转值”；也未提醒 `rot90 ↔ pin1 朝下` 的库符号方向。
- `scripts/lib/preflight.js:168-175` 的 `assertOrientations` 只检查 `r in (90,270)`，所以 7 只反接全部通过。
- `scripts/design/selection_to_wiring.py:33-35,212-223` 默认 `cap → 90`，注释甚至写“rotation 90 (pin1 up, pin2 down for the usual left/right pin pair)”，**与坐标变换公式相反**；通用流水线新生成的去耦电容会天然犯同样错误。
- `scripts/design/cluster_generator.py:812-815` 只检查 kind=cap 的 rot∈(90,270)；不检查网络/引脚上下关系。
- `scripts/build/gen_esp32c3_minimal.py` 对 C1–C7 全部硬编码 `rot=90`，并且注释/布局假设 pin1 在上；没有 `pin1.y > pin2.y` 的信号断言。
- `docs/generic-schematic-format.md` 仅说“cap 宜 90/270”，无方向语义/极性校验；`docs/cli-playbook P81` 的实测样例 C6 用 rot270 才是正确方向（pin1=+5V 在 y415，C6 中心 y395，pin1 y 大于 anchor），但规则没有把“270=pin1上”固定成库符号默认/共享检查。

## 3. 更深层的规范/脚本缺陷（除四条的直接影响外）

1. **“DRC 0 + netMap 正确 + round-accept PASS”被误当成图纸合格**：本轮四页 DRC 0、25 网/101 连接与 expected 完全一致、P1–P3 gate PASS，却仍同时存在 12 个符号压线、7 只电容极性颠倒、10 个无意义折线、4 个冗余内部短接连接。验收体系目前缺“**可读性/符号方向/极性/内部连接**”这一层，必须在 preflight 与独立审计里补机判。
2. **expected-netmap 自证循环**：expected 来自同一设计输入/生成器；生成器把 SW 的 4 个冗余脚都写进 nets，expected 就要求 101 连接，netMap 逐键一致也不能证明设计精简正确。应补“**规范连接计数/可省略内部短接脚**”，让内部短接脚不被计入必需连接数；否则 gate 会奖励错误布线。
3. **缺少器件级 pin 语义元数据**：没有 `internalConnectedPins`（SW1 的 [[1,2],[3,4]]）、`polarized`（电容正端/信号端）、`flagBodyDirection`（Power/Ground 本体半平面）等字段；导致生成器只能做几何“竖直即可”，无法做电气/可读性校验。
4. **NC 未进通用输入/生成器**：cluster/selection schema 无 NC，`cluster_generator` 不会自动 `setNoConnect`；导致设计者强行把每个脚入网或用后处理补，内部短接按键被并线。
5. **共享 preflight 缺口**：① 不查 netflag 与来线/本体覆盖；② 不查电容网络-上下极性；③ 不查“同器件两脚直连段会被 EDA 丢弃”（只在 ESP32 专用脚本里有）；④ 不查内部短接脚的 canonical 连接/NC；⑤ 不查单脚到 flag 的多余折线/直连优先。`scripts/lib/preflight.test.cjs` 应新增负例。
6. **文档自相矛盾/过时**：`AGENTS 18`/P81 的 rot270 实测与 generic 默认 rot90 冲突；P86-1 的 off-pin 桥接建议遗漏“内部短接→取代表脚+NC”；`scripts/design/README.md` 与 `docs/generic-schematic-format.md` 中“电容 90/270”描述应改为“竖直且按极性/网络校验”。
7. **审计工具缺口**：`wire-audit` 只查导线重叠/标签悬空/粗框；`check-coincide` 只查引脚/标签坐标；`wire-graph-audit` 只查源 LINE 几何；没有 `netflag_graphic_vs_wire_overlap`、`capacitor_polarity`、`redundant_internal_short_wiring`、`flag_straight_stub` 检查。应新增只读审计脚本或在 `wire-audit`/`blind-check` 中增加 B7–B10。
8. **通用流水线影响面**：`selection_to_wiring.py` 的 90 默认意味着所有用 `kind=cap` 的自动 pipeline（`ldo-led`、`uno-like-clustered` 示例）可能均存在同类上下颠倒。这不只影响 ESP32-C3；需要重新生成/回归现有示例或明确示例只用于拓扑非极性基准。
9. **P86 记录本身要更正**：P86-1 把离脚节点桥接写为规避方式但未把“内部短接引脚取代表脚+NC”置前；P86 第六条“真实落盘经验”应升级为“真落盘 ≠ 视觉/语义合格”，并补记本次四类缺陷为后续 preflight 必查项。`docs/log.md` L-076 的“已完成”结论应按审查结论注明“已登记整改（未实施）”。

## 4. 建议的整改包（仅建议，未实施）

**给用户的选项（建议按 A→B→C 一次做）**：
- **A（当前工程场景修复）**：备份当前 `.eprj3`；对 P1–P3 修复：12 个 flag 按本体背向来线重建；10 个单脚 flag 直连并顺带检查/清理 J2 及壳脚；SW1/SW2 内部短接脚改代表脚+NC（101→97 连接，NC 2→6）；C1–C7 改 rot270/下移，使 power pin 朝上、GND 朝下、电容挂电源轨下方；按簇整组重画，重跑 DRC/netMap/新审计/渲染/GUI。
- **B（规范/文档）**：修订 `AGENTS` 硬约束 15/17/18/19（netflag 朝向、直连优先与折线例外界定、内部短接脚+NC、电容极性机判）；更新 `docs/generic-schematic-format.md`、`docs/cli-playbook.md` P86（含自查纠正）、`scripts/design/README.md`、本日志待办；收口 P86 错误建议。
- **C（脚本/测试）**：扩展 `schemas/cluster-spec.schema.json` / `selection.schema.json`（ncPins/internalConnectedPins）；更新 `scripts/lib/preflight.js` + `cluster_generator.py` + `templates/cluster-apply.src.js`（NC 落盘/极性/flag 朝向/折线）；修 `selection_to_wiring.resolve_rotation` 默认 90 的文档+行为；把 P86-1 同器件直连检查提升到共享 preflight；扩充 `cluster_generator`/preflight 单元测试；新增四项只读审计并重建 expected-netmap（内部短接 canonical 连接）和所有截图。

> 以上 A/B/C 为**待用户确认后才执行**的 E41 流程；本轮只在 `docs/pending-flows.md` B-20、`docs/execution-plan.md` E41、`docs/log.md` L-077、`docs/build-journal-esp32c3-minimal.md` 中登记，不自动修改工程/AGENTS/脚本。  
> 证据索引：本目录 `findings.json`、`current-P*.json`、`current-flags.json`；原始最终状态 `../evidence/final/*`、`../shots/*`。
