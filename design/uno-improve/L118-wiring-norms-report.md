# L-118：C10/C7 合并旗标、Y1 晶振基准布局与规范补强（2026-12-23）

用户对 E48 终态提出 3 条画法反馈：
1. C10 的 VBUS_IN 可以合并（与 F1.1 的 VBUS_IN 共用现有旗标，不再单独放一个 VBUS_IN flag）；
2. C7 的 +3V3 合并一下（与 U3.4 的 +3V3 共用旗标，不再给 C7 单独放 +3V3 flag）；
3. Y1 晶振区走线弯弯绕绕：电容默认竖直摆放、下方是 GND 标识、上端是水平走线。

并要求“规范和约束怎么补充和完善来实现一般得到上面的走线规范”。本轮已完成 **真实 live 整改 + 规范/约束/断言补强**。

## 1. 最终结果

| 项目 | E48 后（改前） | L-118 后 |
|---|---:|---:|
| 实际器件 | 49（P1 15 / P2 13 / P3 21） | **49（未变）** |
| 组件对象（含 flags/图框） | P1 38 / P2 29 / P3 47 / P4 1 | **P1 37 / P2 28 / P3 47 / P4 1** |
| netflag 数 | P1 22 / P2 15 / P3 25 | **P1 21 / P2 14 / P3 25** |
| WIRE 数 | P1 41 / P2 20 / P3 84 / P4 0 | **P1 40 / P2 19 / P3 84 / P4 0** |
| 网络 / 引脚连接 | 40 / 177 | **40 / 177（相对 E48 前逐键相同）** |
| DRC | 0 | **四页 0** |
| format validate --lenient | 4/4 ok | **4/4 ok:true** |

live 最终态（headless 会话 `9b230f8f…` 保存；可见窗口 `ec8bd39b-2903-4fdf-be20-a8be90cca765` 已重开并 probe 验证）：四页 37/40、28/19、47/84、1/0，DRC []。文件 mtime 2026-12-23 01:03:00 / 01:03:09 / 01:03:25（P4 未改 01:59:04），哈希见 [evidence/l118-disk-final-files.json](evidence/l118-disk-final-files.json)。

## 2. 三项整改细节

### 2.1 P1：C10 的 VBUS_IN 并入 F1.1 现有旗标
- C10 从 (110,550) 下移到 **(110,540) rot270**，使上端 pin1 落在 y=560，与 F1.1(180,560) 同一水平线。
- **删除**旧的独立 Power VBUS_IN@(75,570) 与其线 `[75,570→110,570]`；**保留**现有 Power VBUS_IN@(150,560) 及 F1.1。
- 新共享 WIRE 组：`C10.1(110,560) → Flag(150,560) → F1.1(180,560)`（两段 `[110,560→150,560]`、`[150,560→180,560]`），该组只有一个 VBUS_IN Power 旗标。
- C10 下端 pin2 随移到 (110,520)，GND 线改为 `[110,500→110,520]`，**保留** Ground@(110,500)，下方 GND 位置不变；C10 标签为 Designator(125,540)、Name「100nF」(125,530)。
- 近景图：[evidence/l118-final-P1-c10.png](evidence/l118-final-P1-c10.png)：C10 竖直、上端水平线与 F1 串联、VBUS_IN 单旗标落节点、GND 在 C10 下方、无文字叠压。
- 电气：VBUS_IN 成员不变（C10.1、F1.1、D2.5、J1.A4B9/B4A9）；P1 netMap 与 E48 逐键相同。

### 2.2 P2：C7 的 +3V3 并入 U3.4 现有旗标
- **删除** C7 独立的 +3V3@(190,350) 和旧折线 `[150,320→190,320→190,350]`；**删除**旧 U3.4 单段 `[210,460→240,460]` 以重建整树。
- **保留** Power +3V3@(240,460)。新 +3V3 树：`C7.1(150,320) → (210,320) → U3.4(210,460) → Power +3V3(240,460)`（三段 `[150,320→210,320]`、`[210,320→210,460]`、`[210,460→240,460]`），只共享这一个 +3V3 旗标。
- U3.2（左侧 VOUT）仍保留自己的局部 Power +3V3@(55,460)：U3 两侧输出脚，按修订后规则 17 不绕半圈，左右各自就近标识；总 +3V3 旗标由 3 个减为 2 个。
- C7 保持竖直 rot270（pin1 上=+3V3，pin2 下=GND@(150,260)），位置与标签不变。
- 近景图：[evidence/l118-final-P2-u3.png](evidence/l118-final-P2-u3.png)：C7 上端水平线向右、沿 x210 上行至 U3.4，再横向到 +3V3 旗标；C7 下方 GND 旗标在正下方；无叠压。
- 电气：+3V3 成员不变；P2 netMap 与 E48 逐键相同。

### 2.3 P3：Y1 晶振区按默认竖直电容 + 顶部水平走线重画
- **C3（XTAL1 负载）**：原横放 `(150,640) rot0` → **(80,555) rot270**；实际引脚（本库 22pF 为 ±15 world）pin1 上 `(80,570)` = XTAL1、pin2 下 `(80,540)` = GND；Ground@(80,500) 正下方，线 `[80,500→80,540]`；标签 Designator(95,555)、Name「22pF」(95,535)。
- **C4（XTAL2 负载）**：原横放 `(150,500) rot0` → **(215,555) rot270**；pin1 上 `(215,570)` = XTAL2、pin2 下 `(215,540)` = GND；Ground@(215,500) 正下方，线 `[215,500→215,540]`；标签 Designator(230,555)、Name「22pF」(230,535)。
- **Y1** 保持水平 `(150,570)`：Y1.1(130,570)、Y1.2(170,570)。
- **XTAL1 本地树**（一水平主干 + 一短分支）：`[80,570→115,570]`（C3.1→节点）、`[115,570→130,570]`（节点→Y1.1）、`[115,570→115,600]`（节点向上短分支，末端唯一可见 Name **XTAL1@(115,600)**）。
- **XTAL2 本地树**：`[170,570→195,570]`（Y1.2→节点）、`[195,570→215,570]`（节点→C4.1）、`[195,570→195,600]`（节点向上短分支，末端唯一可见 Name **XTAL2@(195,600)**）。
- 旧的两套弯绕树（Y1→右/下绕到电容、左侧长竖线等）及旧横放电容 GND 线/旗标全部删除；U1 侧 XTAL1/XTAL2 标签短支线保留（`@530,615/@530,605`）。
- 近景图：[evidence/l118-final-P3-crystal.png](evidence/l118-final-P3-crystal.png)：Y1 居中水平，两侧 C3/C4 竖直对称挂在 y=570 水平线下，GND 符号分别正对电容下方，XTAL1/XTAL2 标签在节点向上的短分支末端；无绕圈、无弯折。
- 电气：XTAL1/XTAL2 成员不变；P3 netMap 与 E48 逐键相同。

## 3. 验收结果（live 最终态）

- **新断言**（[evidence/l118-issue-findings.json](evidence/l118-issue-findings.json)）：
  - P1：`specialNetSymbols 0 / localCrystalTrees 0 / wireCrossesBody 1 / framesOffCenter 0 / isolatedPassives 0 / nonDefaultFonts 0 / capPowerFlagSharing 0 / crystalLayout 0`；
  - P2、P3：以上全部 **0**，`localCrystalTrees` P3 两条为 0。
  - 唯一 `wireCrossesBody` 仍为 P1 J1 pin-hull 代理已知假阳性 `[345,180→345,200]`（非本次问题；需真实 symbol `bodyBBox` 才能消除）。**新规则 `assertCapPowerFlagSharing` 对 C6/C10/C11/C7/C12/C8/C9 全部 0 错误；`assertCrystalLoadLayout` 对 XTAL1/C3、XTAL2/C4 均 0 错误。**
- **既有审计**（`evidence/l118-final-P{1,2,3,4}-{snap,wire-audit,graph,coincide,drc}.json`、`design/snapshots/uno-improve-after-L118-P*.json`）：
  - 四页 DRC 0（snapshot & drc-dump total 0）。
  - `wire-audit`：四页 overlap 0/0、tJunction 0、endpoint 0、midCross 0、crossing diff/same 0/0、dangling 0、diffPairShort 0；P1 `labelRectHit=1` 为基线同项（隐藏 GND@715,300 与 CH_V3，数量不变），P2/P3/P4=0。
  - `wire-graph-audit` 全 0（multiNetGroups []、nonOrthogonal []、overlap 0/0、tJunction 0/0、endpoint []、crossing 0/0、midContacts 0）；`check-coincide` 四页 ok true。
  - **netMap**：P1/P2/P3 的最终 netMap 与 `design/snapshots/uno-improve-after-E48-*.json` 逐键完全相同（40 网/177 连接，True/True/True）。
  - 源文件 `format validate --lenient true` 4/4 ok:true；哈希/mtime 见 [evidence/l118-disk-final-files.json](evidence/l118-disk-final-files.json)。
- **渲染**：`renderRegion` live 最终态 [evidence/l118-final-P1.png](evidence/l118-final-P1.png)、[P2](evidence/l118-final-P2.png)、[P3](evidence/l118-final-P3.png)、[P4](evidence/l118-final-P4.png) + 局部 [P1 C10](evidence/l118-final-P1-c10.png)、[P2 U3/C7](evidence/l118-final-P2-u3.png)、[P3 晶振](evidence/l118-final-P3-crystal.png)；目检通过。
- **可见窗口**：最终已关闭 headless、重开可见窗口 `ec8bd39b-2903-4fdf-be20-a8be90cca765`，只读 probe [evidence/l118-visible-reopen-probe.json](evidence/l118-visible-reopen-probe.json) 返回 P1 37/40、P2 28/19、P3 47/84、P4 1/0，四页 DRC []，与 headless 一致。

## 4. 规范与约束如何补强（用户追加问题的回答）

| 本次问题 | 根因/规范缺口 | 已补规范 | 已补机检（`scripts/lib/preflight.js` + `preflight.test.cjs`） |
|---|---|---|---|
| C10 自己一个 VBUS_IN@75,570，F1.1 已有 VBUS_IN | 17 只写“优先共享 1 个符号”，未强制**局部同网电容必须并入目标脚同树同旗标**；E48 把 C10 作为“另一局部组”给了独立 flag（虽然 proximity 通过） | **AGENTS 17 新增“同网就近合并共享旗标（L-118 修订）”**：局部同簇同网电容非地端必须与目标器件脚同一 WIRE 树、共享唯一 Power 旗标；只有异网交错阻挡（U1 pin3..6 等）才可分组并注明；**AGENTS 23 ㉙** 同步 | `assertCapPowerFlagSharing(caps, groups, opts)` → `CAP_POWER_FLAG_NOT_SHARED`（组内无同网 Power flag）、`CAP_POWER_TARGET_NOT_SHARED`（组内只有电容自己/或未包含 opts.targets 指定目标器件脚） |
| C7 自己一个 +3V3@190,350，且走线绕 D1 右侧 | 同上；另外 C7 是 U3 的输出滤波/负载电容，其 +3V3 应与 U3 VOUT 脚同树共享；不能因“每脚一个 flag 也能通过 DRC”而放任重复 | 同上 17/23㉙；正例记入规范：C7.1(150,320)—U3.4(210,460)—Flag(240,460)；U3.2 对侧单独 flag 属跨两侧不绕圈的允许例 | 同上；live 审计 capItems 含 P1 C6/C10/C11、P2 C7/C12、P3 C8/C9，全部 pass |
| C3/C4 横放、Y1 走线弯弯绕绕 | 18 原只泛称“滤波/去耦电容一般竖直”，未点名**晶振负载/模拟滤波电容**，E48 保留历史横放；23㉓只要求本地共享树，未约束**主干平直/标签短分支/电容方向** | **AGENTS 18 新增“晶振负载/模拟滤波电容也默认竖直（L-118）”**：rot270、非地端（信号）在上、GND 端在下；GND 标识在电容正下方，上端在水平信号线上；重画簇必须一并整改历史横放；注明库引脚偏移差异（本库 22pF ±15 vs 普通 ±20），按 world pin 验证。**AGENTS 23 ㉚ 晶振 Pierce 基准布局**：Y1 水平；电容竖直、上端与 Y1 对应脚同一水平 rail 直连，下端正下方 Ground；可见 XTAL 标签仅 1 个，放水平节点引出的短垂直分支末端；禁止绕圈/多折弯环线 | `assertCrystalLoadLayout(items)` → `CRYSTAL_LOAD_CAP_NOT_VERTICAL`、`CRYSTAL_LOAD_GND_NOT_BELOW`、`CRYSTAL_LOAD_NOT_ON_HORIZONTAL_RAIL`、`CRYSTAL_LOAD_ROUTE_NOT_HORIZONTAL`、`CRYSTAL_LABEL_NOT_ON_BRANCH`；输入含 `{net,y1Pin,cap:{ref,signal,gnd},gndFlag,segs,labels}`；测试覆盖正例（本次布局）及反例（横放、GND 不在下、不在同 y、绕行路径、标签在主干中点） |
| 通用落地 | 仅写规范仍会再犯 | `scripts/lib/preflight.test.cjs` 已增 L-118 两组测试；`node scripts/lib/preflight.test.cjs` PASS；`design/uno-improve/L118-wiring-norms-report.md`、`scripts/README.md`、playbook P106、log L-118、pending B-28、execution-plan §35、build-journal §41 已回写 | 新审计脚本按活页真实器件引脚/树/flag 组装输入；`evidence/l118-issue-findings.json` 两规则全 0 |

**通用原则（从这 3 条反馈提炼）**：
1. **同网共享优先于局部各放旗标**：只要目标脚与电容在同一局部且无阻挡，旗标必须合并到目标脚同树同旗标；“DRC 0 + 每脚都有旗标”不是可读性合格。
2. **默认元件朝向/极性是硬规则，不是“新画才遵守”**：竖直电容（非地端在上）、GND 正下方、上端水平信号线，存量/重画簇一并整改；按世界引脚坐标核验（库符号引脚偏移可不同）。
3. **模拟/晶振簇优先用标准几何范式**：Y1 水平居中、两负载电容竖直对称、顶部水平 rail、底部 GND 旗标、XTAL 标签走短分支；避免为了连电容绕外围。
4. **规范必须配机检**：新增 `assertCapPowerFlagSharing`/`assertCrystalLoadLayout` 并接入活页审计，防止下次再靠肉眼；`wire-audit/graph/coincide/DRC` 只作必要条件。

## 5. 过程与边界

- 过程：L-118 先在 `design/_tmp/uno-l118-probe` scratch 副本 headless 验证（P1/P2/P3 三次 `ok=True/errors=[]/drc=[]/save=True`，仅 10–19s/页）；备份 live E48 终态到 `design/backups/uno-r3-pre-l118-20261223/`（17 文件 SHA 一致）；关闭旧的可见会话 `ad46999d…`（避免 E48 轮的长 invoke/可见窗口超时问题），`lceda-pro stop` 重启服务后以 live 自身路径 headless 会话 `9b230f8f…` 应用（P1 10.7s、P2 9.0s、P3 15.9s，均 save true、drc[]）；关闭 headless，重开可见窗口 `ec8bd39b…` 并 probe 验证。没有失败写或脏数据；最终盘文件由 live 自身 headless 保存。
- 边界：L-118 新断言尚未接入 `cluster-generator.src.js`/`cluster_generator.py` 镜像；`assertWireBodyClearance` 的 J1 pin-hull 代理仍报 1 项已知假阳性（需真实 `bodyBBox`）；仅原理图级，未做样机/EMC/热/SPICE；未改 PCB/BOM；未 git commit；未拍真实 GUI 截图（renderRegion + 可见窗口 probe 为证据）；P2 U3.2 左侧 +3V3 仍保留一个局部 flag（对侧 U3.4/C7 共用另一个，符合“不绕半圈、就地就近”）。
