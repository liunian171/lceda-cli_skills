# E48 / L-117 执行报告：UNO R3 七条画后问题整改

用户 2026-12-22 回复“可以”，授权按 [L115-post-drawing-review.md](L115-post-drawing-review.md) §4/E48 修复原理图。本轮已完成真实 live 工程整改并重开可见窗口验证；最终 live 仍为 4 页、**49 个实际器件、40 网 / 177 连接、四页 DRC 0**，**netMap 与改动前逐键完全相同**（`bn == fn: True`）。

## 1. 最终状态

| 项目 | 改动前（L-114） | 改动后（E48） |
|---|---:|---:|
| 实际器件（有 Designator） | 49（P1 15 / P2 13 / P3 21） | 49（未变） |
| netflag 数 | P1 22 / P2 14 / P3 9 | **P1 22 / P2 15 / P3 25**（见证据 probe） |
| 导线 WIRE 数 | P1 41 / P2 19 / P3 89 / P4 0 | **P1 41 / P2 20 / P3 84 / P4 0** |
| 组件对象（含 flags/图框） | P1 38 / P2 28 / P3 31 / P4 1 | **P1 38 / P2 29 / P3 47 / P4 1** |
| 网络 / 引脚连接 | 40 / 177 | **40 / 177（逐键 0 diff）** |
| DRC | 0 | **0（四页）** |
| 源文件 format validate --lenient | 4/4 ok | **4/4 ok:true** |

证据：[evidence/e48-before-probe.json](evidence/e48-before-probe.json)、[evidence/e48-after-probe.json](evidence/e48-after-probe.json)、[evidence/e48-final-P1-snap.json](evidence/e48-final-P1-snap.json)…、[evidence/e48-disk-final-files.json](evidence/e48-disk-final-files.json)、[evidence/e48-live-p1.json](evidence/e48-live-p1.json)、`e48-live-p2.json`、`e48-live-p3.json`。实际器件数保持 49 不变（仅移动/旋转 R10/R11并加 flags）。

## 2. 逐项整改

### P1（USB / CH340C）
1. **框内居中（电路图元口径，不含自由注释）**：整帧平移 c1 `dy=-110`、c2 `dx=-25, dy=-90`；注释文字随帧移动但不计入居中 bbox。E48 新审计 `framesOffCenter=0`（P1/P2/P3 全部）。
2. **C10 归簇**：从 (80,690) 移到 **(110,550)**，在 F1/D2 左侧保护簇旁；`VBUS_IN` Power flag →(75,570) rot0（线 y570），`GND` Ground flag →(110,500) rot0；Designator=(125,550)、Name=(125,540)。C10→F1 pin hull gap=**70**（≤80）。
3. **DTR × C11 / 延长 +5V 轨**：C11 (955,395)→**(990,305)**，C6 (1000,395)→**(1060,305)**；+5V 轨重建 `U2.16(880,325) → C11.1(990,325) → C6.1(1060,325) → Power +5V(1105,325)`；C11/C6 GND flags 移到 (990,265)/(1060,265)。DTR stub `[880,295→940,295]` 不再接触 C11 本体（C11 pin hull x990 起，间隙≥50）。C11 标签 `Designator(1005,305)/Name(1005,295)`，C6 标签 `(1075,305)/(1075,285)`（脚本精确值见 `uno-e48-apply.js`）。
4. **特殊网 Name 清账**：隐藏全部可见普通 Name 电源/地文本（含自动生成的 flag 组线 Name；P1 共 7 个 ops），`assertSpecialNetSymbols`→0。
5. **默认字号全量**：归一 U2.Name(隐藏)/U2.Designator/C6.Designator 的 6.75→`null`（P1 2 个 op；C6 Designator 在移动时同步归零）；全页 `nonDefaultFonts=0`。

### P2（电源 / 复位 / LED）
1. **拆 U3 +3V3 半圈环绕**：删除旧 7 段大环；U3.2→Power +3V3 **(55,460)**；U3.4→Power +3V3 **(240,460)**；C7.1→Power +3V3 **(190,350)**（经 D1 右侧避障折线 `[150,320→190,320→190,350]`）。
2. **C12 就近 U3 VIN 并直接接入**：C12 (80,620)→**(50,430)**，pin1(50,450)=+5V 顶、pin2(50,410)=GND 底；+5V 树 `C12.1(50,450)—node75,450—U3.3(100,450)`，`node75,450→75,400→185,400(既有 +5V flag)→185,370→D1.2(170,370)`；C12 GND flag (50,380) rot0。C12 标签 `(65,430)/(65,420)`。C12→U3 gap=**50**。
3. 为避免 C12/GND 相撞：U3.1 GND 改道 `pin(100,470)→(85,470)→(85,500) Ground rot180`；旧 (45,470) GND flag 删除。
4. **框居中**：c2 `dy=-160`、c3 `dy=-140`；c1 保持原位（按电路图元口径原本已在容差内，不把顶部注释当配重）。E48 新审计 P2 `framesOffCenter=0`。
5. 字号：C7.Designator 6.75→`null`；P2 `nonDefaultFonts=0`。特殊网 Name 隐藏 6 ops → `specialNetSymbols=0`。

### P3（主控 / 晶振 / 排针）
1. **晶振本地共享树 + 分支末端标签**：
   - XTAL1：`Y1.1(130,570)—(100,570)—(100,640)—C3.1(135,640)`，分支 `(100,600)→(65,600)`，唯一可见 Name **XTAL1 @(65,600)**；C3.2→Ground @(225,640) rot0。
   - XTAL2：`Y1.2(170,570)→(245,570)→(245,460)→(100,460)→(100,500)→C4.1(135,500)`，分支 `(100,485)→(65,485)`，唯一可见 Name **XTAL2 @(65,485)**；C4.2→Ground @(225,500) rot0。绕行 x245 避开 C4 GND flag/文字（x≤232）；`localCrystalTrees` 2/2 通过。
   - U1.7/8 侧保留原有 XTAL1/XTAL2 标签短支线，作为“别处同名标签”的另一端。
2. **U1 电源/地全部改 netflag（不再用可见 Name）**：
   - C8.1—U1.4：`Power +5V@(410,645)` rot0，直连线 `410,645→440,645→560,645`。
   - U1.6：`Power +5V@(475,595)` rot180，线 `475,595→475,625→560,625`（与 C8/U1.4 分开是因为 pin5 GND 夹在中间，共享需跨线；实际符号/走线已渲染确认；x475/C8 图形净空）。
   - U1.3：`Ground@(450,655)` rot180，直线 `450,655→560,655`。
   - U1.5：`Ground@(460,635)` rot0，直线 `460,635→560,635`（x460 刚过 C8 极板右缘 ~452；渲染确认无叠压）。
   - U1.18：`Power +5V@(970,505)` rot180，树 `900,535→970,535→1000,535` + 分支 `970,505→970,535`（x970 > D13 stub 端 x960，不再交叉）。
   - U1.21：`Ground@(980,565)` rot180，直线 `900,565→980,565`（避开 AREF y555 与右侧 stub 端 x960）。
3. **J2 特殊网**：`+5V` pin2→Power@(350,255) rot0；pin5→Power@(350,225) rot180（两根 +5V 被 pin3/4 信号脚隔开，分别就近）；pin4→Power +3V3@(330,235) rot0；pin6/7→共地小树→Ground@(370,180) rot0；pin8 VIN→Power VIN@(410,170) rot180；J2.1 仍 NC（回读 noConnected=true）。J2 RESET 标签保留。
4. **J5.7 GND**→Ground@(700,215) rot0；**J6.2 +5V**→Power@(700,110) rot0；**J6.6 GND**→Ground@(700,90) rot0。
5. **R10/R11 归入 J7 OLED 簇**：R10→**(915,185) rot180**，R11→**(915,225) rot180**；旋转 180 保持 pin1=信号（R10.1=A4、R11.1=A5）、pin2=+5V，netMap 逐键不变。信号线直接连 J7：R11.1(935,225)—J7.3(1000,225) A5；R10.1(935,185)—(950,185)—(950,215)—J7.4(1000,215) A4；A4/A5 标签 @(970,215)/(970,225)。拉群 +5V：`R10.2(895,185)/R11.2(895,225)` 经 x880 总线 → `Power +5V@(850,205)` rot0。旧 J7 A4/A5 stubs 与旧 R10/R11 +5V flag/wires 全部删除。gap R10→J7=**71.6**、R11→J7=**65**（≤80）。
6. 字号全页已 null；visible special Name 隐藏后 `specialNetSymbols=0`。

## 3. 验收结果（live headless 最终态，证据均在 evidence/）

- `node scripts/lib/preflight.test.cjs` → **PASS**。
- 新断言对 live 最终 probe：[evidence/e48-issue-findings.json](evidence/e48-issue-findings.json)：
  - P1：`specialNetSymbols=0, localCrystalTrees=0, wireCrossesBody=1, framesOffCenter=0, isolatedPassives=0, nonDefaultFonts=0`；
  - P2：全 0；P3：全 0。
  - **唯一剩余** P1 `wireCrossesBody` = `J1` 的 `[345,180→345,200]` GND 耳环：`assertWireBodyClearance` 使用 pin-hull 代理（J1 pin hull 为整个连接器外接框），属已知误报（需要真实 symbol `bodyBBox` 才能判定；与 L-115 同项，不是 DTR×C11；最终 DTR×C11 已不再命中）。
- 既有审计（`evidence/e48-final-P{1,2,3,4}-*.json` + `design/snapshots/uno-improve-after-E48-P*.json`）：
  - 四页 **DRC 0**（snapshot & drc-dump 均 total 0，byType {}）。
  - `wire-audit`：四页 overlap 0/0、tJunction 0、endpoint 0、pins.midCross 0、crossing diff/same **0/0**、labels dangling 0、diffPairShort 0；P1 `labelRectHit=1` 为基线同项（原 GND@740,390/CH_V3 随帧平移为 GND@715,300；数量不变，且为隐藏 Name attr 与 CH_V3 线的既有 hit），P2/P3/P4=0。
  - `wire-graph-audit`：四页 multiNetGroups []、nonOrthogonal []、overlap 0/0、tJunction 0/0、endpoint []、crossing 0/0、pins.midContacts 0。
  - `check-coincide`：四页 ok true，pin/label coincidences 均 []。
  - **netMap 逐键相同**：`bn == fn` → True（40 网 / 177 连接；无任何网络/引脚迁移）。
  - 落盘源文件：`format validate --lenient true` 4/4 `ok:true`；mtime 2026-12-22 21:20:24 / 21:21:11 / 21:21:53（P4 未改，01:59:04）；大小/哈希见 `e48-disk-final-files.json`。
- **渲染目检**（`sch_Document.renderRegion`，live 最终态）：[evidence/e48-final-P1.png](evidence/e48-final-P1.png)、[e48-final-P2.png](evidence/e48-final-P2.png)、[e48-final-P3.png](evidence/e48-final-P3.png)、[e48-final-P4.png](evidence/e48-final-P4.png)；局部 [e48-final-P2-u3.png](evidence/e48-final-P2-u3.png)（C12/U3/D1/C7 +3V3 flags 清晰、无压字）、[e48-final-P3-crystal.png](evidence/e48-final-P3-crystal.png)（XTAL1/2 本地树+分支标签、GND flags、无交叉）、[e48-final-P3-u1-left.png](evidence/e48-final-P3-u1-left.png)（U1 左 +5V/GND flags、C8 net、避开信号标签）。目检未见导线穿符号/标签叠字；C10 与 F1 VBUS_IN 文字分开；R10/R11 紧邻 J7 +5V 簇，A4/A5 单标签。
- **可见窗口重开验证**：最终以 `lceda-pro open --path <live>` 打开可见窗口，只读 probe `evidence/e48-visible-reopen-probe.json` 返回 P1 38 comps/41 wires、P2 29/20、P3 47/84、P4 1/0，四页 DRC []（与 headless 最终态一致）。当前 live 可见会话 `ad46999d-bacd-4a4b-97bc-e009bf175136` 保持 alive。

## 4. 过程事故与恢复（必须记录）

1. **在旧可见用户窗口直接跑长脚本超时**：首次对用户可见会话 `09372a6d…` 运行 E48 脚本，540s 超时（budget 540000ms），代码仍在 render 中继续；随后我立即用只读 probe 查状态，probe 切换活动页与仍在运行的脚本交错，导致 live **内存**出现跨页脏数据（P1 23 comps/18 wire 等），但磁盘 `.esch2` 仍与 pre-E48 备份哈希 17/17 相同（未 save）。教训：**同一会话有长时间 invoke 未确认结束时，绝不能再发任何 invoke/探针（哪怕是只读）；`REQUEST_TIMEOUT` 的 `UNKNOWN_OR_STILL_RUNNING` 必须等待/重启，不可并行探测**。
2. **重新打开可见会话亦超时（1800s）**：判断旧进程/可见 UI 渲染长脚本异常。按 CLI 帮助用 `lceda-pro session close`/`lceda-pro stop` 终止旧服务；从 pre-E48 备份完整恢复 live 目录（哈希一致），再用 **`lceda-pro open --path <live> --headless true`** 在 live 自身路径上运行同一 apply 脚本。headless live 成功：P1 82.1s、P2 46.9s、P3 42.0s，三次 `v.ok=True, errors=[], drc=[], save=True`，写出真实 live 盘（21:20–21:21）。随后关闭 headless、用 `lceda-pro open --path <live>` 重开可见窗口并 probe 验证成功。
3. **禁止跨路径拷贝 `.esch2` 当写通道**：恢复时尝试把 scratch（路径不同，projectId `26bad…`）保存的 `.esch2`/目录拷到 live 路径，`format validate --lenient` 4/4 仍 `ok:true`，但 live 打开后页面报错/探针超时——本工程源文件含 path/UUID 绑定，跨路径复制会让图页无法加载。已从备份恢复并重新在 live headless 中真实 apply/保存；**最终 live 文件均由 live 自己的 headless 会话 c739… 写出**（哈希见 `e48-disk-final-files.json`）。以后只在目标路径同工程会话内写，不跨路径搬运源文件。
4. 磁盘与主会话最终无误：live baseline 变更前备份 `design/backups/uno-r3-pre-e48-20261222/` 保留；所有中间超时/失败探针已清理，只保留最终成功证据与基线。最终源文件 4/4 validate 通过、重开可见窗口 probe 正常。

## 5. 未验证/未做（不冒称）

- 仅原理图；未做样机/EMC/SPICE/热等实测（L-114 已登记的 LM66100/PTC/USBLC6/AMS1117/reset/OLED 等仍未样机）。
- `assertWireBodyClearance` 仍基于 pin hull 代理；J1 耳环 GND 线是已知代理误报（需要真实 symbol bodyBBox 复核）；未阻断其他真实符号可能存在的图形级微重叠，仅通过渲染目检覆盖本次页面。
- 新断言尚未接入 `cluster-generator.src.js` / `cluster_generator.py` 镜像；半圈环绕/分支语义等仍人工审。
- 未拍真实 GUI 截图（仅 renderRegion + 可见窗口 probe 回读）；未改 PCB/BOM；未跑 round-accept（本轮以 netMap 精确相等 + 原有 wire-audit/graph/coincide/DRC + 新断言 + format validate + 渲染目检作为完整证据）；未 git commit。
- P2 电源簇中 U1.6 +5V 与 C8/U1.4 +5V 分别使用两个就近 Power flag（pin5 GND 位于两者之间且 +5V/GND 行距 10，共用树需跨异网线；已按 17 就近/可读优先并渲染确认）；P2 U3.2/U3.4/C7.1 也各自就近 +3V3 flag，替代原违规环绕；属于修订后 17/23 允许的“各引脚组就近使用 Power 符号/标识”。
