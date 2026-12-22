# L-119（UNO 工作标签；日志登记 L-120）：同网局部支路“网络标识 → 电容 → 目标引脚”顺序规范与全页整改

> 说明：2026-12-23 并行还有一项 ESP32-C3 的 L-119（元件中心轴对齐）占用了日志/playbook 编号，本报告与脚本/证据沿用 UNO 侧工作标签 `L-119`（`scripts/build/uno-l119-apply.js`、`evidence/l119-*`），`docs/log.md` 登记为 **L-120**、playbook **P108** 以免重号。

用户 2026-12-23 追加要求：
> “完善一下规范，一个电路的同一个网络走线上如果同时出现连电容、电源网络标识（gnd、+5v 等电源）或者某个网络标签，以及另外一个需要连的元件的一端，那么电容一般接网络标识这个和另一个元件一端的中间；比如 u1 的 4 号一脚 vcc 连的电路形式，Y1 以及 F1 左边的电路都应该满足这个走线规范。”

## 1. 规则定义（先明确“中间”的判据）

对**同一网络上的局部简单支路**（电源去耦、基准/模拟滤波、晶振负载电容等；一个电容、一个网络标识、一个主要目标器件引脚）：

- 沿从网络标识到目标器件引脚的导线路径，应有顺序：**网络标识（Power/Ground 旗标或可见网络 Name 标签） → 电容接入脚 → 目标器件引脚**。
- 即：**电容在中间**；不得出现
  - `电容 — 旗标/标签 — 目标引脚`（标识夹在电容与目标之间，反例：旧 C10、旧 C1、旧 Y1、旧 C12、旧 C2、旧 C9）；
  - `目标引脚 — 旗标/标签 — 电容`（电容落在标识外侧，反例：旧 U1.18/C9、旧 C2、旧 C7）。
- 同一条母线上可有多个电容（如 U2.16 +5V 轨：`Power +5V(1105,325) — C6(1060) — C11(990) — U2.16(880)`）；只要每个电容的引脚都位于标识与目标引脚之间的路径上即可。
- **基准正例 U1.4 VCC**：`Power +5V@(410,645) — C8.1(440,645) — U1.4(560,645)`：+5V 旗标在左外侧、C8 中间、U1 pin4 在右，同一水平线。
- **例外/边界**：多分支复杂信号网（如 RESET 树上的滤波电容 C13，无单一“另一端”）、串联耦合电容（如 C5 DTR/RESET）不强行套用单一路径顺序；但简单局部去耦、基准/模拟滤波、晶振负载必须满足。地端 Ground 直接位于电容正下方，属电容另一脚，不参与该顺序两端。
- 机检：`assertCapBetweenIdentifierAndPin(items)`（`scripts/lib/preflight.js`）→ `CAP_NOT_BETWEEN_IDENTIFIER_AND_PIN` / `CAP_IDENTIFIER_OR_TARGET_MISSING`。输入 `{net, ref, capPin:{x,y}, identifiers:[{kind:'flag'|'label', name,x,y}], targets:[{ref,pin,x,y}], segs:[[x1,y1,x2,y2],...]}`；在 segs 构成同网图（在节点处切分线段）上，要求存在标识节点与目标引脚节点，使电容 pin 节点位于二者之间的路径上且不等于两端。

## 2. 最终 live 状态（L-120 流水）

| 项目 | L-118 终态 | L-119 后 |
|---|---:|---:|
| 实际器件 | 49（P1 15 / P2 13 / P3 21） | **49（未变）** |
| 组件对象（含 flags/图框） | 37 / 28 / 47 / 1 | **37 / 28 / 47 / 1（未变）** |
| netflag 数 | 21 / 14 / 25 | **21 / 14 / 25（未变）** |
| WIRE 数 | 40 / 19 / 84 / 0 | **40 / 19 / 84 / 0（未变）** |
| 网络 / 引脚连接 | 40 / 177 | **40 / 177（逐键完全相同）** |
| DRC | 0 | **四页 0** |
| format validate --lenient | 4/4 ok | **4/4 ok:true** |

live 最终态（headless 会话 `d499abbf…` 保存；可见窗口 `df872c74-e9ec-4d52-90d5-0cf3ca302089` 已重开并 probe 验证）：P1 37/40、P2 28/19、P3 47/84、P4 1/0，四页 DRC []。源文件 mtime 2026-12-23 01:44:21 / 01:44:54 / 01:45:16（P4 未改），大小 1119519 / 850191 / 1219568，哈希见 [evidence/l119-disk-final-files.json](evidence/l119-disk-final-files.json)。

## 3. 逐项整改（8 个局部电容支路 + 居中联动）

### P1
1. **C10 / F1 左侧（用户点名）**：原 `C10.1(110,560) — VBUS_IN旗标(150,560) — F1.1(180,560)`（旗标在中间）。把 Power `VBUS_IN` 旗标从 (150,560) 移到外侧左 **(75,560)**；新同组两段 `[75,560→110,560]`,`[110,560→180,560]`，最终顺序：**`VBUS_IN(75,560) — C10.1(110,560) — F1.1(180,560)`**。C10 保持 (110,540) rot270，GND@110,500 不变。近景：[evidence/l119-final-P1-c10.png](evidence/l119-final-P1-c10.png)。
2. **C1 / CH_V3（顺查发现）**：原 `C1.1(665,295) — CH_V3标签(760,295) — U2.4(790,295)`（标签夹在中间）。把 CH_V3 标签移到左外侧分支：(640,320) 为标签，经 `[640,295→640,320]` 接 rail 节点 (640,295)，rail `[640,295→665,295]`（C1.1）`→790,295`（U2.4）。最终顺序：**`CH_V3标签(640,320)/节点(640,295) — C1.1(665,295) — U2.4(790,295)`**。C1 竖直/极性/位置不变。近景：[evidence/l119-final-P1-c1.png](evidence/l119-final-P1-c1.png)。
3. C6/C11 +5V 轨原本已符合：`+5V(1105,325) — C6(1060) — C11(990) — U2.16(880)`，未改。

### P2（c1 整簇最后整体右移 +30 保持框居中）
4. **C7 / +3V3（顺查）**：原 `+3V3(240,460) — U3.4(210,460)`，C7 经 (210,320)/(150,320) 接在 U3.4 之外（电容落在标识外侧）。把唯一共享 Power `+3V3` 旗标从 (240,460) 移到左外侧 **(120,320)**，树 `[120,320→150,320]`（C7.1）`→210,320→210,460`（U3.4）。最终顺序（右移前）：**`+3V3(120,320) — C7.1(150,320) — (210,320) — U3.4(210,460)`**；U3.2 左侧局部 +3V3@(55,460) 不动。
5. **C12 / +5V（顺查）**：原 +5V flag (185,400) 经 (75,400)→junction(75,450) 接在 C12.1(50,450) 与 U3.3(100,450) 之间（旗标节点夹在中间）。把唯一 Power `+5V` 旗标移到外侧左上方 **(35,480)**，新树：`[35,450→35,480]`（旗标）、`[35,450→50,450]`（C12.1）、`[50,450→75,450]→[75,450→100,450]`（U3.3）、D1.2 支路 `[75,450→75,400]→[75,400→185,400]→[185,370→185,400]→[170,370→185,370]`。最终顺序（右移前）：**`+5V(35,480) — (35,450) — C12.1(50,450) — (75,450) — U3.3(100,450)`**，且到 D1.2 的路径也经 C12.1。C12 保持竖直/极性/位置。
6. **c1 整簇右移 +30（居中规则联动）**：因两个外旗标左移，电路 bbox 从 [x_min?] 变为 `[35,260,210,500]`，框 P2c1 `[20,20,300,760]` 中心 (160,390)，内容中心 (122.5,380) → dx=-37.5 超出容差 28（左移后左边距仅15）。按 23㉖ 将整个 c1 电路（D1/U3/C7/C12 四个实际器件、7 个 netflag、7 个 WIRE 组、全部器件属性坐标）**整体右移 +30 x**，自由注释 y740 不动；最终内容 bbox `[65,260,240,500]`，中心 (152.5,380)，dx=-7.5、dy=-10，均远小于容差 (28,74)，`framesOffCenter=0`。最终 live 坐标 = 上面 4/5/6 的所有 c1 坐标 **+30 x**：`+3V3@(150,320) — C7.1(180,320) — (240,320) — U3.4(240,460)`；`+5V@(65,480) — (65,450) — C12.1(80,450) — (105,450) — U3.3(130,450)`，D1.2 支路经 (105,400)-(215,400)-(215,370)-(200,370)；U3 @(190,460)、D1@(180,370)、C7@(180,300)、C12@(80,430)。近景：[evidence/l119-final-P2-u3.png](evidence/l119-final-P2-u3.png)。

### P3
7. **Y1 / 晶振（用户点名）**：
   - XTAL1 原 `C3.1(80,570) — 标签分支节点(115,570)/标签(115,600) — Y1.1(130,570)`（标签分支夹在电容与 Y1 间）。把标签分支移到电容左外侧节点 **(55,570)**，标签 **XTAL1@(55,600)**，导线 `[55,570→80,570]`（C3.1）`[80,570→130,570]`（Y1.1）+ 分支 `[55,570→55,600]`。顺序：**`XTAL1(55,600)/节点(55,570) — C3.1(80,570) — Y1.1(130,570)`**。
   - XTAL2 原 `Y1.2(170,570) — 标签分支节点(195,570)/标签(195,600) — C4.1(215,570)`（标签夹在中间）。把标签分支移到电容右外侧节点 **(230,570)**，标签 **XTAL2@(230,600)**，导线 `[170,570→215,570]`（Y1.2→C4.1）`[215,570→230,570]` + 分支 `[230,570→230,600]`。顺序：**`Y1.2(170,570) — C4.1(215,570) — XTAL2(230,600)/节点(230,570)`**。
   - C3/C4 仍竖直 rot270@(80/215,555)、上脚 y570、下脚 y540→Ground@(80/215,500)；Y1 水平@150,570 不变；U1 侧 stub 保留。近景：[evidence/l119-final-P3-crystal.png](evidence/l119-final-P3-crystal.png)。
8. **U1.18/C9 +5V（顺查）**：原 `U1.18(900,535) — +5V分支节点(970,535)/旗标(970,505) — C9.1(1000,535)`（旗标夹在 U1.18 与 C9 之间）。把 C9 左移到 **(970,515)**（pin1@970,535、pin2@970,495；标签 D@986,512、Name@986,470），Ground@970,465（线 [970,465→970,495]）；把 +5V 旗标移到 C9 外侧右方：树 `[900,535→970,535]`（U1.18→C9.1）`[970,535→1015,535]` + 竖段 `[1015,515→1015,535]`，Power +5V@(1015,515) rot180（本体朝下）。顺序：**`U1.18(900,535) — C9.1(970,535) — (1015,535)/(1015,515) — +5V@(1015,515)`**。近景：[evidence/l119-final-P3-c9c2.png](evidence/l119-final-P3-c9c2.png)。
9. **C2 / AREF（顺查）**：原 `U1.20(900,555) — AREF标签(975,555) — C2.1(1050,555)`（标签夹在 U1.20 与 C2 之间）。将 rail 延伸到 C2 右侧，标签移到外侧右端 **(1085,555)**：`[900,555→1050,555]`（U1.20→C2.1）`[1050,555→1085,555]` + 可见 Name AREF@(1085,555)。顺序：**`U1.20(900,555) — C2.1(1050,555) — AREF标签(1085,555)`**。C2 保持 (1050,535) rot270，GND@1050,485 不变。
10. P3 C8/U1.4 +5V 原本已符合：`+5V(410,645) — C8.1(440,645) — U1.4(560,645)`，未改。

## 4. 验收结果（live 最终态）

- **新顺序断言**（[evidence/l119-issue-findings.json](evidence/l119-issue-findings.json)）：
  - 对旧 L-118 live probe（[evidence/l118-after-probe.json](evidence/l118-after-probe.json)）运行同一审计得到 [evidence/l119-before-findings.json](evidence/l119-before-findings.json)：**`capOrder` 共 8 项错误**——P1 C1、C10；P2 C7、C12；P3 C2、C3、C4、C9，全部为 `CAP_NOT_BETWEEN_IDENTIFIER_AND_PIN`，证明机检能抓到旧画法（U1.4/C8、C6/C11 等正例当时即通过）。
  - L-119 后 live：`capOrder` **P1/P2/P3 全 0**；`specialNetSymbols=0`、`localCrystalTrees=0`、`framesOffCenter=0`、`isolatedPassives=0`、`nonDefaultFonts=0`、`capPowerFlagSharing=0`、`crystalLayout=0` 全三页；仅 P1 `wireCrossesBody=1` 仍为 J1 pin-hull 代理已知假阳性 `[345,180→345,200]`（非本次问题，需真实 symbol `bodyBBox`）。
- **既有审计**（[evidence/l119-final-P{1,2,3,4}-{snap,wire-audit,graph,coincide,drc}.json](evidence/l119-final-P1-snap.json)、`design/snapshots/uno-improve-after-L119-P*.json`）：
  - 四页 DRC 0（snapshot & drc-dump total 0）。
  - `wire-audit`：四页 overlap 0/0、tJunction 0、endpoint 0、midCross 0、crossing diff/same 0/0、dangling 0、diffPairShort 0；P1 `labelRectHit=1` 为基线既有隐藏 GND@715,300 与 CH_V3 同项（wire id 已随重画变化但数量/位置不变），P2/P3/P4=0。
  - `wire-graph-audit` 全 0（multiNetGroups []、nonOrthogonal []、overlap 0/0、tJunction 0/0、endpoint []、crossing 0/0、midContacts 0）；`check-coincide` 四页 ok true，pin/label coincidences []。
  - **netMap**：P1/P2/P3 与 `design/snapshots/uno-improve-after-L118-*.json` 逐键完全相同（40 网/177 连接；P1/P2/P3 均 True）。
  - 源文件 `format validate --lenient true` 4/4 ok:true；哈希/mtime 见 `evidence/l119-disk-final-files.json`。
- **渲染**（`sch_Document.renderRegion`，live 最终态）：[evidence/l119-final-P1.png](evidence/l119-final-P1.png)、[P2](evidence/l119-final-P2.png)、[P3](evidence/l119-final-P3.png)、[P4](evidence/l119-final-P4.png)；局部 [P1 C10](evidence/l119-final-P1-c10.png)、[P1 C1](evidence/l119-final-P1-c1.png)、[P2 U3/C7/C12](evidence/l119-final-P2-u3.png)、[P3 晶振](evidence/l119-final-P3-crystal.png)、[P3 C9/C2](evidence/l119-final-P3-c9c2.png)。目检：C10 `VBUS_IN—C10—F1`；CH_V3 标签在 C1 外侧；P2 `+5V—C12—U3.3`、`+3V3—C7—U3.4`；XTAL 标签在电容外侧、Y1 水平/电容竖直对称；U1.18 `—C9— +5V`；AREF 在 C2 外侧；无叠字/压线/交叉。
- **可见窗口重开 probe**：[evidence/l119-visible-reopen-probe.json](evidence/l119-visible-reopen-probe.json)：P1 37/40、P2 28/19、P3 47/84、P4 1/0，四页 DRC []，与 headless 一致；可见会话 `df872c74-e9ec-4d52-90d5-0cf3ca302089`。

## 5. 规范/约束补强（一般性）

| 内容 | 变更 |
|---|---|
| **AGENTS 23 新增 ㉛** | “同网局部支路顺序：网络标识 → 电容 → 目标引脚（L-119 增补）”：完整定义、正反例（U1.4/U2.16 基准；旧 C10/C1/C7/C12/C9/C2/C3/C4 反例；新 live 正例）、例外（多分支 RESET 树 C13、串联耦合 C5）、机检 `assertCapBetweenIdentifierAndPin`。 |
| **AGENTS 23 ㉚ 修订** | 晶振标签节点必须在电容外侧（标识侧）：XTAL1 标签节点(55,570)/label(55,600) — C3(80,570) — Y1.1(130,570)；XTAL2 对称在右外侧；禁止标签分支夹在电容与 Y1 间（旧 115/195 反例）。 |
| **AGENTS 23 落地说明** | 新增 L-119 断言落地条：哪些旧态被机检抓出（8 项）、新态全 0、仅 J1 代理误报。 |
| **`scripts/lib/preflight.js`** | 新增并导出 `assertCapBetweenIdentifierAndPin(items)`；错误 `CAP_NOT_BETWEEN_IDENTIFIER_AND_PIN`、`CAP_IDENTIFIER_OR_TARGET_MISSING`；支持同网多电容、分支路径、任意标识（flag/label）与目标脚；同步调整 `assertCrystalLoadLayout` 的标签分支检查：允许标签挂在电容外侧的 rail 节点，不再要求仅在 cap→Y1 路径之间（顺序由新断言负责）。 |
| **`scripts/lib/preflight.test.cjs`** | 新增 L-119 测试组：C10 正例/旧反例、新 Y1 正例/旧反例、新 C12 正例/旧反例、U1.4 基准正例、缺标识/目标负例；`node scripts/lib/preflight.test.cjs` **PASS**。 |
| **方法与坑（P108）** | ① 先看“标识→电容→目标脚”的顺序，而不是只看有没有共享旗标/DRC 0；② 移动标识后立即检查同名/异名旗标/标签碰撞（本轮 C12 +5V 原拟放 (50,480) 与 U3.2 的 +3V3@(55,460) 重叠→改走 (35,480)→(35,450)；C9 Name 原 (986,490) 与 +5V 文字相碰→下移 (986,470)）；③ 外移旗标会改变框内电路 bbox，须按 23㉖ 整体平移整个簇（本轮 P2 c1 全部电路右移 +30；自由注释不随移也不计入 bbox），否则 framesOffCenter；④ 电容量测按库符号实际 world pin，不凭锚点偏移。 |

## 6. 过程与边界

- 过程：备份 live L-118 终态至 `design/backups/uno-r3-pre-l119-20261223/`（17 文件 SHA 一致）；在 `design/_tmp/uno-l119-probe` scratch headless 迭代三轮（初版 P2 +5V 与 U3.2 +3V3 重叠、C9 Name 与 +5V 文叠、P2c1 居中偏移，均在副本发现并修正）；最终 live 自身路径 headless 会话 `d499abbf…` 执行 `uno-l119-apply.js`：P1 13.3s、P2 33.0s、P3 21.7s，均 `ok=True/errors=[]/drc=[]/save=True`；关闭 headless 重开可见 `df872c74…` 并 probe 验证。无 live 失败写/脏数据。
- **边界**：新断言尚未接入 generator 模板/Python 镜像；J1 pin-hull 代理误报 1 条仍需真实 `bodyBBox`；仅原理图级，未做样机/EMC/热/SPICE；未改 PCB/BOM；未 git commit；未拍真实 GUI 截图（renderRegion + 可见 probe 为证据）；P2 c1 已整体右移 +30 后最终 live 坐标见 §3.6；RESET 树 C13/串联 C5 不纳入局部顺序断言，保留原拓扑。
