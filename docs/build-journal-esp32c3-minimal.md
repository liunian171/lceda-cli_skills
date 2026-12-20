# 构建日志 · ESP32-C3 最小系统板原理图（一个硬件项目一份）

> 本轮：2026-12-20，L-076。独立新工程，不改 UNO R3。只做原理图；PCB/制造不在本轮完成范围。  
> 工程：[projects/ESP32-C3 最小系统板 · 原理图](../projects/ESP32-C3%20最小系统板%20·%20原理图/ESP32-C3%20最小系统板%20·%20原理图.eprj3)  
> 结果与复现说明：[design/esp32c3-minimal/README.md](../design/esp32c3-minimal/README.md)

## 0. 任务与输入

**用户指令**：阅读当前项目文件夹内所有文档，根据现有经沉淀、验证的脚本设计一块 ESP32-C3 最小系统板的原理图。

开场实际读取/核对：根 `README.md`、`AGENTS.md`、`SKILL.md`、`docs/competition.md`、完整 `scripts/README.md`、`scripts/design/README.md`、`docs/generic-schematic-format.md`、`docs/cli-playbook.md`、`docs/eda-cli-map.md`、`docs/usb-interface-wiring.md`、`docs/execution-plan.md`、`docs/pending-flows.md`、`docs/log.md`、`docs/build-journal-uno-r3.md`、`docs/cluster-to-pages-design.md`、`docs/reusable-module-design.md`、`docs/git-workflow.md`，以及 examples/design/experiments 下 README/REPORT/LESSONS 类文档；三路只读子代理分别通读超长文档并回传行号化要点（不改文件）。实际 `session list`：用户会话已消失；`mode=HALF_OFFLINE`、客户端 4.1.128。`python -m unittest discover -s tests -p "test_*.py"`：**282 tests OK**（PowerShell 因 stderr 输出显示 exit 1，但 unittest 自身为 OK；后续只看业务结果不依赖退出码误判）。

**为什么不用 `run_pipeline.py` 全自动**：读文档已知 `requirements_to_selection` 的 catalog 只有 20 个 UNO 料位；ESP32-C3 会落 `unresolved`。`selection_to_wiring` / `cluster_to_pages` 对密集 MCU 只保证“不短/不重叠/连通”，不保证可读、且多簇同原点。`cluster_generator` 到本轮前只在 mock EDA 跑过，真实落盘未验收。故路线是：真实库选型取几何 → 离线手排 9 个簇（符合 14–19 硬约束）→ 通用 `cluster_generator.py` 生成/组合 apply JS → 在新建独立工程真实执行 → 全套审计 → 针对实测坑修复 → 重开验收。

## 1. 设计输入与器件决策（当时在想什么 → 依据 → 做什么）

- **为什么用模组而不是裸芯片**：最小系统板优先集成 Flash/晶振/射频；`ESP32-C3-WROOM-02-N4`（C2934560，19 脚含 EP/内置 4MB Flash/PCB 天线）在真实库搜索到符号与封装，引脚少；裸芯片需要 40MHz 晶振/RF 匹配，风险和布图工作大。
- **真实库证据**：`lib_Device.search('ESP32-C3')` 等得到候选（`evidence/library-search-probe.json`）；`getByLcscIds` + `lib_Symbol.getGeometry` 取回所有使用器件的 symbol UUID、引脚号/名/相对坐标（`evidence/library-geometry-probe.json`）。`batchSearchDevices` 在真实会话返回 `SYS_ApiError: result.lists is not an array`（见 `lib-probe.json` 早期记录），改用 `search` 单查 + `getByLcscIds` 精确取。
- **器件清单**（详见 [BOM](../design/esp32c3-minimal/bom.csv)）：U1 WROOM-02-N4；U2 AMS1117-3.3（沿用已验证真实库料 C2891839）；J1 Type-C-16P C9900216560；SW1/SW2 TS-1187A-B-A-B C318884；阻容均沿用 UNO 已验证真实料（C2922480 10µF、C1591 100nF、C23186 5.1kΩ、C23345 22Ω、C21190 1kΩ、C25804 10kΩ），另新增 C7=CL10A105KB8NNNC（C15849，1µF/50V/X5R/0603，`evidence/c15849-probe.json`）；LED1 KT-0603G C12624、LED2 KT-0603R C2286；J2 1×10 C492409、J3 1×8 C492407。
- **官方数据手册核对**（下载 `esp32-c3-wroom-02_datasheet_en.pdf` v1.7 到临时目录，只临时用；文本摘录见过程）：
  - §3 p10–11：引脚 1=3V3、2=EN、3–8=IO4–IO9、9=GND、10=IO10、11=RXD/GPIO20、12=TXD/GPIO21、13=IO18/USB_D−、14=IO19/USB_D+、15=IO3、16=IO2、17=IO1、18=IO0、19=GND/EP；与库符号逐脚一致。
  - §4 p12–14：GPIO2/8/9 为 strapping；SPI Boot 需 GPIO9=1，Joint Download Boot 为 GPIO2=1、GPIO8=1、GPIO9=0。故 IO2/IO8/IO9 各 10kΩ 上拉，BOOT 键拉低 IO9，RESET 键拉低 EN。
  - §6.2 p21：VDD33 3.0–3.6V，推荐外部电源能供 0.5A。AMS1117-3.3 1A 覆盖 345mA 峰值并留裕量。
  - §9 p33：EN 的 RC 推荐 **10kΩ + 1µF**；发现初稿把 C7 设为 100nF（复用 UNO 经验）不符合推荐后，更换为真实 1µF 器件 C15849，引脚同几何（1:−20,0；2:+20,0），EN/GND 网络不变，DRC 0、netMap 不变。
- **分页/分区**：3 张电路页各 3 簇（符合每页 2~3 簇、去耦跟随 IC、跨页只保留电源/地/IO 标签）+ P4 专用明细页（仅 P4 `showTitleBlock=true`），标题/框/设计说明见 P1–P4 渲染图与 GUI 截图。
- **网络规划**：25 个网络、101 个引脚连接；USB-C CC1/CC2 各独立 5.1k；原生 USB：J1 DP1/DP2(同 `USB_DP_IN`)→R3 22Ω→`USB_DP`→U1.14；DN1/DN2(同 `USB_DM_IN`)→R4 22Ω→`USB_DM`→U1.13；J2/J3 将全部 IO0–10、EN、RXD/TXD、5V/3.3V/GND 引出；SBU1/SBU2 显式 NC。

## 2. 真实执行过程（做了什么 → 拿到什么 → 因此下一步）

1. **创建独立工程**：`scripts/build/esp32c3_create-project.js`（临时脚本已删；结果 `evidence/create-project-result.json`）调用 `dmt_Project.createProject('ESP32-C3 最小系统板 · 原理图','esp32-c3-minimal-system','D:\\666Workplace\\LCEDA_WorkSpace',…)` 返回本地 UUID `d800722d…`；实际落盘在仓库 `projects/ESP32-C3 最小系统板 · 原理图/`（`getCurrentProjectInfo().data[0].schematic` 默认含 P1/PCB1；未改 UNO）。
2. **准备四页**：`scripts/build/esp32c3-prepare-pages.js` 调用 `modifySchematicPageName` / `createSchematicPage` / `modifySchematicPageTitleBlock`，得到 P1 `668acfa8456ee81d`、P2 `ba72b7c35aca512b`、P3 `5b869a2dce54fc2d`、P4 `aee268e585e4d853`，页名与标题栏策略见 `evidence/prepare-pages-result.json`。同时先存四页空基线 `evidence/pre-P{1..4}.json`（仅图框）。
3. **离线规划/预检**：`scripts/build/gen_esp32c3_minimal.py` 读真实几何，按 `kind` 规则摆放 26 器件（电容竖放 90°、电阻/LED 横向、按键 0°、连接器 J1 rot180/J2/J3 rot180），输出 9 个 `lceda-cluster-spec-v1` JSON 到 `design/esp32c3-minimal/clusters/` 与 `expected-netmap.json`；自检网格、连通、树、flags/labels/box、无同器件两引脚直连段。`schema_validate.py` 9/9 PASS。
4. **生成 apply JS**：每个簇调用 `python scripts/design/cluster_generator.py --spec … --out … --compose …`；9 簇全部生成成功。用 `scripts/lib/compose_code_file.py` 内联 preflight。
5. **小簇优先真实探针**：先写 P2 的 `c23-usb-series`（2 电阻 4 线 4 标签）。返回 `ok:false` 的唯一原因是 4 条 `SHOWDANDLING`（当时这些网络尚未连接到另一端；中间状态），但 `saved:true`、`netMap` 4 网 4 引脚正确 → 继续写其余簇。
6. **P2 主控/复位**：`c21-mcu` 创建 U1/C5/C6 成功；`netMap` 显示 `USB_DP/USB_DM` 已通过跨簇标签把 R3/R4 与 U1.13/14 连通。`c22-rst-boot` 首轮出现严重问题：生成器 `GROUP_READBACK` 报 `g_en`、`g_sw1_gnd`、`g_io9_boot`、`g_sw2_gnd` 读回缺段，DRC 4 个引脚 `CHECKFLOATPIN`；snapshot 显示 `SW1.1/SW1.4/SW2.1/SW2.4` 未进网表。
   - **根因（实测）**：同一 WIRE 树里存在“**同一器件两引脚之间的直接线段**”（SW1.2→SW1.1、SW1.3→SW1.4，均 10~40 单位横向）；EDA `sch_PrimitiveWire.create` 会丢弃这类段（交叉验证的其他树正常）。这不是网表短接，而是漏接。
   - **修复**：把 EN 树改为在 **y=610** 用离引脚节点连接 SW1.1/SW1.2（引脚各下引到 off-pin 节点，不画两脚直连段）；SW2 IO9 用 y=710；按键 GND 对在 y=540/640 各自离脚节点后接公共地；中间又发现 EDA 会把无分支的 y=540 两段共线并成一段，故去掉冗余节点 140，最终 c22 规格为 10 个导线组 / 35 段，重新生成并重新写入。首次失败的 c22 旧图元先由一次性清理脚本移除（结果 `cleanup-c22-result*.json`），不保留脏数据。最终 `apply-c22-result-v3.json`：`mode CREATE, saved true, errors [], ok true`；snapshot 45 引脚含 SW 四脚全部进网。
7. **第 1、3 页**：写入 `c11-usbc`、`c12-ldo`、`c13-pwr-led`、`c31-j2`、`c32-j3`、`c33-user-led`。初始因离散网络尚未连通出现阶段性 `SHOWDANDLING`；全部写完后消失。`c21/c12` 出现 3 颗 10µF (`C2922480`) `ATTRMATCHCODE`（与 UNO E34 同因）；`scripts/build/esp32c3-fix-name-attrs.js` 把 C1/C2/C5 的 `Name` 字面量 `CL21A106KAYNNNE_C2922480` 改为 `={Value}`，逐页 save，DRC → 0。
8. **NC**：`scripts/fix/set-nc.js` 从 `CHECKFLOATPIN` 取 `J1.B8`/`J1.A8`（primitiveId `a87a5a464f3dc150-e19/-e35`），`sch_SourcePin.setNoConnect` 返回 ok:true×2；`save-doc.js` 保存后 `DCHECKFLOATPIN` 消失，netMap 25/101 不变（`set-nc-result.json`）。
9. **文字/标签调整与一次错误路线**：
   - 初次渲染发现：J1 壳地 Ground 名与 J1 位号/值文字相叠；LDO 输出 +3V3/GND 名与 C4 的 100nF 叠字；MCU +3V3 名与 C6 的 100nF 叠字；U1.9 GND 名压 IO9 stub；SW2 GND 名压 EN 主干；另有 J1.A1B12 GND 的 Name 压 +5V 线。
   - 先尝试只挪可见 `Name` 属性坐标并用 `Attribute.modify`；`wire-audit` 的 `diffNetRectHit` 仍报旧位置，因为隐藏的 `Global Net Name` 仍在旧坐标；同步移动隐藏属性后多数消除。但这使部分标签视觉上“漂浮”离符号太远（如 +3V3/GND、GND(J1)）。
   - 随即改为**重定位符号 + 导线端**（删除相关旧 wire/flag，再 `create(segs,net)` + `createNetFlag`，显式隐藏 wire Name、显示 flag Name）：最终把 LDO 输出 +3V3/GND 真移到 (740,600)/(740,690)（GND 走下折，避免两者 Name 相撞）；MCU +3V3 到 (450,140)；U1.9 GND 用 rot0 在 (250,190) 使默认 Name 落 (250,165)；SW2 GND 离到 (60,640) 并把导线延到 x=60；J1 A1B12 GND 改 rot0 在 (200,145)，避免与 +5V 线交叉。
   - J1 的位号/值文字改为 (150,305)/(150,135)（动态 `scripts/build/esp32c3-polish-design.js`）。最终 `wire-audit` 的 `diffNetRectHit` 三页均 0。
   - **额外发现**：`sch_PrimitiveComponent.modify` 不支持 netflag（“仅当器件类型为元件时允许…”）；因此 netflag 调整不能用 modify，只能删重建。此坑已记入 playbook P86。
10. **P1 U2 GND 的隐藏标签重合**：P1 `check-coincide` 曾报 `GND @(370,635)` 同时属于 `Ground` 符号 Name 与 wire g_ldo_gnd 的隐藏 Name（wire midpoint 正好=flag Name）。将 `g_ldo_gnd` 延到 (370,680) 并把 Ground 移同点后，隐藏名中点 (370,645) 与可见名 (370,655) 分离，`check-coincide ok:true`。
11. **P2 U1.9 GND wire 空 net**：删除旧 Ground 重建 rot0 后，原 wire 的 `net` 变空（snapshot 见 `emptyNetWires:60570b84…`），blind B5 `UNNAMED`、gate FAIL。重建该 wire 为显式 `create([[280,205,250,205],[250,205,250,190]],'GND')` 并隐藏自动 Name → `net='GND'`，blind B5 0，gate PASS。
12. **标题栏策略持久化坑**：`prepare-pages` 当时已验证 false/false/false/true；全部簇写入后关闭重开发现四页 `showTitleBlock` 均回 true。原因：后续簇/保存把早期策略回到默认；在全部电气/注释完成后运行 `esp32c3-finalize-titleblocks.js` 再设一次并逐页 save；再关闭重开复核 P1–P3=false、P4=true（最终 `reopen-probe-final3.json`）。
13. **1µF 调整**：写完初版并验收后按官方 v1.7 数据手册 §9 把 C7 从 C1591 100nF 换为 C15849 1µF：`scripts/build/esp32c3-replace-c7-1uf.js` 删除旧 C7（id `c3ce24f…`），在 (380,530,rot90) 用 `sch_SourcePrimitiveComponent.add` 加新器件返回 `primitiveId 2e1f276aa311b4d1`；回读引脚 1=(380,510) 属 EN、2=(380,550) 属 GND；Supplier Part=C15849、Value=1uF、Name=`={Value}`；DRC []、netMap 保持 25/101。随后把生成器 c22 的 C7 改为 `CAP_1U` 并把此真实几何追加证据；重新 annotate 文案（P2/P4 备注“1µF（手册§9）”）并 finalize-titleblocks，重开复验。
14. **最终渲染/截屏**：`renderRegion` 四页；GUI 截图用 Win32 PrintWindow 最初遇 Electron 遮挡时返回旧帧、`gui-shot.py` 在全屏会只抓到桌面/游戏 overlay，不能当证据；后改为在唯一可见的、由本任务打开的 EDA 窗口上做 PrintWindow/窗口截图（并清理重复的可见 CLI 窗口）。最终 P1–P3 真实窗口截图无明细表；P4 有完整明细表（截图 sha 见 `final-verification.json`）。

## 3. 最终验收（新会话重开 + 全套）

- **新建工程最终状态**：4 页；P1 24 wire / 26 `getAll` components（10 实器件 +15 netflag +1 图框） / 25 net / 101 conn；P2 34 wire / 23 comps（12 实器件+10 flag+1 框）；P3 21 wire / 10 comps（4 实器件+5 flag+1 框）；P4 0 wire /1 comp（图框）。合计实际器件 26、netflag 30。
- **电气**：四页 `netMap` 全部等于 `expected-netmap.json`：25 网络、101 连接、2 个 NC（J1.A8/B8）不计；所有其他引脚均入网。
- **DRC**：四页 `sch_Drc.check(true,false,true)` 均为 `[]`（strict 0）。
- **几何**：三页 `wire-audit`: overlap/tJunction/endpoint/crossing/midCross/diffPairShort/labels dangling/diffNetRectHit 全 0；`wire-graph-audit`（源 LINE）几何全 0、midContacts=0、wire 组计数与 snapshot 一致；`check-coincide` ok:true、0 重合；`blind-check` 仅 netflag Name 的 B1 伪影（gate 以 PASS/WARN 记录）。
- **闸门**：P1/P2/P3 `round-accept.py --max-drc 0` 均 `verdict=PASS, issues=[]`；证据 `design/esp32c3-minimal/evidence/final/accept-P{1..3}.json`。
- **重开持久化**：`reopen-probe-final3.json`：P1–P3 `showTitleBlock=false`、P4 `true`；四页 `netCount=25, connCount=101`，DRC `[]`；网表与 expected 逐键一致。
- **GUI**：`shots/gui-P1.png`…`gui-P4.png`（P4 明细表可见，P1–P3 不可见）；`shots/final-P1.png`…`final-P4.png` 为源数据渲染。

## 4. 审查五问（第二段身份）

1. **结论站得住吗？** 是。核心结论均能指到真实调用结果：真实写盘 `apply-c11…c33` 返回及 `netMap`、四页最终 snapshot、`accept-P*`、`graph/coincide`、`reopen-probe-final3.json`、真实 GUI 截图；不是只凭 `ok:true` 或 DRC。
2. **哪些是推断而没实测？** 本设计仅在原理图数据层通过；PCB 布局/射频天线净空/EMC/浪涌、真实上电时序、USB 眼图、SOT-223 热性能、BOM 下单导出均未实测；已在 [README §5](../design/esp32c3-minimal/README.md) 与 `final-verification.json.unverified` 标明。AMS1117 5V→3.3V/0.5A 约 0.85W 是计算/推断，不是热实测。
3. **方法集缺什么？回写了吗？** 新坑：同器件两引脚直连段会被 `Wire.create` 丢弃；netflag 不能用 `sch_PrimitiveComponent.modify`；改 netflag 必须同步处理隐藏 `Global Net Name` 坐标；早期标题栏设置会被后续写盘重置；簇生成器真实写盘需要以 `netMap`/coincide 而非生成返回 `ok` 为准。已追加到 `docs/cli-playbook.md` P86，并在 `docs/log.md` L-076 记录。
4. **产物有副作用吗？** 只在新建独立工程写入；原 UNO 工程未改、未重新保存。过程中失败 c22 的图元已清理后重写（保留失败返回 JSON）；临时目录 `design/_tmp/esp32c3` 最终清理。曾因桌面截屏抓到非 EDA 画面而删除该无效截图，未写入正式交付；最终 GUI 截图来自唯一的本任务 EDA 窗口。还剩一个可见的本任务 EDA 窗口，供用户直接查看。
5. **留了什么给人？** `design/esp32c3-minimal/README.md`、BOM、9 簇规格/生成脚本、全部 apply/验收证据、最终渲染与 GUI 截图、`final-verification.json`；待办 B-19/E40 记录后续 PCB/热/制造签核未开始；不自动开工。

## 5. 用户反馈审查（2026-12-20，L-077；只登记，未修复）

用户指出四类问题：① GND/+5V 网络符号默认方向导致与走线重合；② SW1/SW2 四脚按键 1–2、3–4 各自内部短接，外部不用并线，余脚可 NC；③ R7/R10 的 +3V3 端、J1 的 VBUS/GND 等可直连，需明确何时允许折线；④ 几乎所有电容位于走线上方，常规去耦应挂在走线下方。要求排查规范、经验脚本的缺陷。

**只读复核结论：四条全部成立，且当前工程与 L-076 终态一致（不是用户改坏）。** 当前四页 snapshot 与 `evidence/final/snapshot-*` 的 `netMap`、wire 集合全等，DRC 0；详见 `design/esp32c3-minimal/review/REVIEW.md`、`findings.json`。

| 反馈 | 实测计数/例子 | 追到的根因 |
|---|---|---|
| 1 | 30 个 flag 中 **12 个**本体与锚点竖直来线同侧（GND 6、+3V3 4、+5V 2）；例 GND@(70,120) rot180、GND@(370,680) rot0、+5V@(240,150) rot0 | `preflight.assertSymbols` 只查类型/rot/网格/锚点，不查来线方向与符号本体半平面；`wire-audit`/coincide 也不查；生成器统一 rot0 |
| 2 | SW1.1/2→EN、3/4→GND；SW2.1/2→IO9、3/4→GND；4 个冗余连接（101 vs canonical 97），NC 应 2→6 | cluster-spec/generator 无 NC 字段；P86-1 推荐 off-pin 桥接而不是“代表脚+NC”；共享 preflight 无同器件直连段检查 |
| 3 | **10 个**单脚→单 flag 组有折线（J1 四脚、U1.9/U1.19、R7/R10 +3V3、J2 +5V/+3V3）；另有 4 个冗余并线组 | 没有“直连优先、折线例外”规则/断言；AGENTS 15/17 只写 20 单位短线+符号；P81 标签列对齐被误用于迫使 flag 绕行 |
| 4 | C1–C7 **7/7** 全 rot90；每只 pin1（+5V/+3V3/EN）的屏幕 y 都低于 pin2（GND）；应 rot270 才 pin1 在上 | ESP32 gen 硬编码 rot90；`preflight.assertOrientations` 只查 90/270 不查网络极性；通用 `selection_to_wiring` 默认 90 且注释“pin1 up”与 R90 公式相反 |

**系统性反思**：

- 上轮把 **DRC 0 + netMap 与 expected 全等 + round-accept PASS** 当成图纸合格；这只能证明电气连通与基础几何自洽，不能证明符号方向、可读性和器件内部短接语义正确。
- **expected-netmap 是自证循环**：期望由同一设计输入生成；我们把 SW 四脚都放进 nets，于是 101 连接变成“正确”，掩盖了 4 个冗余连接。应使用 canonical 连接（内部短接组取一个代表脚，其余 NC）作为 expected 口径。
- **P86-1 要更正**：同器件两脚直连段被 EDA 丢弃的发现本身真实，但“离脚节点桥接”不是首选修复；对内部短接脚应只选代表脚并把余脚显式 NC，对非同网/非同内部组则改拓扑。共享 preflight（而非仅 ESP32 专用 gen）应加检查。
- 规范缺口：AGENTS 18 未要求按库件的 pin 几何/网络极性校验朝上；P81 的 rot270 实测正确但没有沉淀为默认规则，反而通用 T3 的 `resolve_rotation` 默认 90 且注释错误。
- 经验脚本缺口：`preflight.js` 缺 flag 本体-来线方向、电容极性、内部短接/NC、直连优先检查；`selection_to_wiring.py` 默认 cap=90 会复制同类错误到其他工程；`cluster_generator.py`/schema 无 `noConnect`/`internalConnectedPins`，只能事后 `set-nc.js`；无审计项可检出这三类问题。
- 待办登记：`docs/pending-flows.md` B-20；`docs/execution-plan.md` E41（未开始·不自动执行）；`docs/log.md` L-077。建议整改包 A（当前工程按簇重画）、B（AGENTS 15/17/18/19 + generic/P86 修订）、C（schema/preflight/generator/T3/审计/测试）。**本轮未改工程、生成脚本或 AGENTS 规范，等待用户选择后实施。**

## 6. 用户批准 E41 整改与并行执行（2026-12-20，L-078；执行完成，待审查收尾）

用户回复“可以，然后多个子代理一起来提高效率”。Lead 负责 A（真实工程），并行启动：`docs-rules-agent`（B 规范）、`preflight-gen-agent`（C1 共享校验/生成器）、`wiring-agent`（C2 selection_to_wiring）；各自用共享 task 认领、完成汇报，lead 统一集成、真写与验收。

### 6.1 决策与动作怎么来的

1. **为什么同路径重建**：A 涉及全部 9 簇（7 只电容翻正、12 个 flag 重组、SW1/SW2 去冗余、多个直连），在旧工程上做增量补丁会留下旧图元/ID 风险；原工程是本任务上一轮交付，已整包备份 `design/backups/esp32c3-pre-e41/`。按“整簇/整图生成器优先”原则：关闭所有旧会话→同路径重建工程（UUID 仍 `d800722d…`，默认 P1 UUID 变化）→四页重建→重新生成 9 簇 apply→真实逐簇落盘。
2. **B 规范（docs-rules-agent）**：在 AGENTS 硬约束 14/15/17/18/19/21 增补 flag 本体背向来线机判公式、单脚–单 flag 直连与折线四类例外+note、内部短接 canonical、电容按 world pin/网络极性、`Vf` ⑩~⑮；generic 升 v1.3、cluster-to-pages v1.1；P86-1 更正（内部短接代表脚+NC 优先，off-pin 桥接仅最后手段），P86-7 记录审查实测；历史 P67/P75/P81/P85 加 L-077 更正。未改工程/脚本。
3. **C1 共享 preflight/generator（preflight-gen-agent）**：`preflight.js` 新增 assertFlagDirections、assertSameComponentPinSegments、assertCapPolarity、assertNcPins、assertInternalShortPins、assertFlagStubs（错误码见 P87/README）；schema 增 `ncPins`/`internalConnectedPins`/`wire.note`；cluster_generator 保留并静态校验；模板自动 `setNoConnect` + noConnected 回读、KEEP 校验。重生成 generator 示例产物；Node preflight PASS、相关 235 tests OK、全量 296 OK。
4. **C2 T3（wiring-agent）**：真实库电容默认 rot90→**270**（按 pin1/pin2 x 位置决定朝上），显式反极性请求自动纠正+warning；netflag 按来线方向选 rot0/180；单脚+单 flag 单段直连（直放不下 unresolved）；validator 增负例；tests 23 OK。未重生成 committed ldo-led 旧示例（动态 plan 测试通过）。
5. **A ESP32 专用生成器**：`Cluster.add` 支持 internalConnectedPins、finish 输出 ncPins、wire 自动 note 多段理由、离线断言加 CAP_POLARITY/INTERNAL_GROUP/FLAG_BODY/FLAG_DOGLEG/NC。c11：shell top flag rot0、shell bottom rot180；J1 A1B12/A4B9/B1A12 单段水平直连，B4A9 水平直连 Power rot180 让开关为下方 GND 让出空间；J1 Name 文字从 y135→110（polish-design）。c12：C1/C3 rot270 锚点570（pin1 保持590）、C2/C4 rot270 锚点580（pin1 600）；GND 支路迁到电容下方（550/560 rules），U2 GND rot180、输出 GND 树下挂 530。c21：C5/C6 rot270 锚点120（pin1 y140/pin2 y100），GND 下挂100；U1.9 水平直连 Ground@210,205 rot0；EP 水平直连@400,295 rot180；c21 框 y1=15/y2=380、c22 框 y1=410/y2=740。c22：SW1/SW2 `internal=[['1','2'],['3','4']]`、仅 1/3 入网、2/4 NC；删除两对并线及 off-pin 桥；EN/IO9 树从 x=100 左侧绕入 pin1 避开同器件 NC pin2；R7/R10 +3V3 单段水平直连；C7 rot270 锚点490（EN pin1 510、GND pin2 470）、GND 直下450；SW1.3 GND 下接540；SW2.3 GND 左接80,660（draft 中向下导致 GND 文字 y615 压 EN y610，wire-audit diffNetRectHit=1；改左直连后修复）；strap +3V3 共享树 flag 改 rot180。c31 J2 +5V/+3V3 单段直连 flags rot180；J3 不变。
6. **A 真实执行／恢复**：先重建的 draft 使用旧 pageUuid 导致 c11 `DOCUMENT_NOT_READY`/`NOT_ACTIVE_PAGE`，未写；刷新簇规格 pageUuid 后成功。draft1 发现 P2 diffNetRectHit=1 后改生成器并再次同路径重建（最终页 UUID `01e8a8f033fb9259…`，已同步 gen/annotate/finalize/fix-name/polish），最终 9 簇全部 saved；`ncReadback` 6 个 `noConnected=true`；c22 NC pinId 为 `<compId>-eN` 实际成功。c12/c21 中途 `DRC_NEW`（未改名/未全连的 ATTRMATCHCODE/SHOWDANDLING）是阶段性；`fix-name-attrs` 后 DRC[]。
7. **最终验证**：见 `final-verification.json`。四页 doc：P1 24/66/26/32、P2 34/74/23/45、P3 21/21/10/25、P4 0/0/1/0；25 网/**97 连接**、DRC0、netMap=expected。round-accept `--max-drc 0 --allow-net-diff 4` 三页 PASS（diffKeys=3，minus SW1.2/SW1.4/SW2.2/SW2.4 均预期）。wire-audit/graph/coincide 全 0（P2 labels.diffNetRectHit=0、emptyNetWires=[]）。新 `scripts/audit/esp32c3_e41_audit.py` 读 live probe+snapshot：12→0 flagOverlap、0 dogleg、7/7→0 电容逆变、0 内部短接冗余、NC=6；重开 `reopen-pages-info` 仅 P4 showTitleBlock=true，四页 Reopen snapshot doc/netMap/wires 与关闭前逐字节相等，e41-audit-reopen ok；最终 GUI 4 页重采、renderRegion 4 页重拍。Node preflight PASS；全量 unittest **296 OK**。

### 6.2 审查五问

1. **结论站得住吗？** 是。最终验收不靠“ok true”：有 9 个簇真实 apply 返回、6 个 NC noConnected 回读、四页最终 snapshot、round-accept PASS、独立 live audit、重开字节相等、最终 GUI 截图；生成器/preflight 另有 Node/Python 负例测试。
2. **哪些推断未实测？** 仅原理图与离线工具链；PCB/热/EMC/ESD/制造/样机未做（B-19/E40）。通用流水线 committed ldo-led 旧 rot90 示例未重生成，动态测试通过但不代表 committed 产物已是新极性。所有 296 测试为离线（模板写入是 mock，新 NC 路径真实落盘已由本次 A 实测补足；KEEP 的 live NC 未在工作流中重点触发，是代码测试范围）。
3. **方法集缺什么，回写了吗？** 本次新增 P87 记录实盘数据、修正“真落盘≠可读性”；P86-1 已更正；AGENTS 15/17/18/19 增补可机判断言。关键新坑：仅 `ok:true`/DRC/netMap 不足；expected 必须 canonical；rotate 90/270 的 pin 方向以库坐标为准；flag 方向必须按来线而非默认 rot；线/文字重叠可被 wire-audit 抓到而 pins 几何抓不到。
4. **产物有副作用吗？** 现工程在备份后同路径重建（旧页 UUID 作废，新 UUID 已记文档/脚本）；旧 pre-E41 工程备份在 `design/backups/esp32c3-pre-e41/`；临时 draft 会话/证据已清理，最终只保留一个可见 EDA 窗口。原 UNO 工程未改。`design/_tmp` 收尾删除。反复重建是本任务自有工程，不是用户既有资产。
5. **留了什么给人？** README、final-verification、evidence/e41-final/*、8 张最终 shots、`review/` 审查前后对比、备份、AGENTS/generic/P86/P87、审计脚本与测试。还剩 E40/B-19（PCB/热/EMC/ESD/制造）与 committed ldo-led 示例边界；不自动开工。

## 7. 用户七项可读性反馈与 L-079 规范/脚本沉淀（2026-12-20；只改共享工具/规范，C3 工程未改）

- **当时在想什么**：L-078 已让 DRC/netMap/gate/L-077 四项语义审计全过，为何用户还能一眼看出 7 个问题？结论是验收门禁仍停在电气+硬几何，未覆盖文字可读性、同排符号居中、去耦同侧、内部短接代表脚就近和同族布局一致性。
- **依据**：只读 `.esch2` 与离线归一规格 + 副本字号 API 探针（真实工程 mtime 未变）。七项一一对应到具体坐标/属性：C1/C2/C5 库符号 `fontSize:6.75`；c12 Ground@(190,550) vs 中点 (240,550)、g_out_gnd 折线+flag@(740,530) vs 中点 (620,560)；c21 C5/C6 在 U1 下而 3V3 脚在左；c33 标签文字框到 x≈326.8 压 LED2.1@(320,560)；SW 库 1/3 左、2/4 右而旧网表硬编码 1/3；旧 EN/IO9 出线与标签侧别不一致。
- **做了什么**：共享 preflight 增 ⑯~㉑ 并写正负例；`cluster_generator.py` 静态镜像 ⑯~⑲/㉑ 接入 `normalize_and_validate`；`selection_to_wiring.py` 增标签文字框净空筛选与同排电容前置，重生成 ldo-led/simple/unroutable 示例；cluster-apply.src.js 接静态检查与 CREATE 字号归一/KEEP/postSave 回读；模板注释/示例重生成；AGENTS 19/22、generic v1.4 §9、P88、L-079、E42/B-21 登记；机判明细 `review/l079-readability-findings.json`。
- **拿到什么**：旧 C3 规格复判 15 条（c12 3、c21 3、c22 7、c33 2），Node preflight PASS，Python 全量 **297 OK**（含 C3 9 簇镜像回归；`test_selection_to_wiring` ldo-led 用例改断言旗标 rot∈{0,180} 并放行，因为 C2 置于 U1 左侧后其 +3V3 旗标可合法 rot180）。无真实工程写操作；仅副本探针改写 `design/_tmp/c3-probe`，收尾清理 `design/_tmp`。
- **因此下一步**：C3 工程修复（E42）未开始、不自动执行；等用户批准后先改离线 `gen_esp32c3_minimal.py`/clusters/expected-netmap/审计 `EXPECTED_NC`，再备份重建并做四页验收。近似 bbox/旋转标签仍需渲染目检补足，机判 0 不是终点。


## E42（L-081）七项可读性整改：在原工程就地修复

- **当时在想什么**：用户批准“备份完后直接在原工程里面改”。不走整套重建（会换页 UUID/GUI），改为按页增量：删旧 WIRE/flag → 用 template 同款 `sch_PrimitiveWire.create`/`createNetFlag` 新建 → 补属性/NC → 每步 save+DRC+回读。
- **依据**：L-079 审查 15 条离线机判 + 20 条活页审计；渲染目检 `renderRegion`。
- **做了什么**：整目录备份 `design/backups/esp32c3-pre-e42/`。离线先改 `scripts/build/gen_esp32c3_minimal.py`（c12/c21/c22/c33）并重生成 clusters/expected-netmap/apply，9 簇静态 preflight 0 error；再对真实工程执行 `esp32c3-e42-fix-p1.js`（GND 居中）、`-p2.js`（去耦左移 + SW 2/4 脚入网 + EN/IO9 同构 + 标签右置）、`-p3.js`（LED_USER 左移）、`-fonts.js`（C1/C2 字号+值）、`-texts.js`（P2/P4 注释）；渲染后精修 `-p1-names.js`（隐藏自动可见 Name）、`-p2b.js`（C5/C6 再左移 20 + GND 水平右接）、`-p2c.js`（x=240 试排）、`-p2d.js`（回向下）、`-p2e.js`（终态：隐藏 SW 型号文字 + Ground@200 右接 40）。
- **拿到什么**：四页 DRC 0、25 网 97 连接、netMap==expected；round-accept P1–P3 PASS（diffKeys=3，允许 4）；wire-audit/graph/coincide 0；E41 语义审计 ok（actualNc=新6：J1.A8、J1.B8、SW1.1、SW1.3、SW2.1、SW2.3）；L-079 活页审计 20→0；离线静态 preflight 0；渲染 e42-P1..P4 目检通过。备份 `design/backups/esp32c3-pre-e42/`。
- **因此下一步**：本轮未做关闭重开复核（GUI 用户窗口保持）；PCB/热/EMC/制造仍待后续（E40）。真实工程新事实以 `design/esp32c3-minimal/README.md` 与 `evidence/e42-final/` 为准；旧 E41 证据保留为历史基线，round-accept 的 pre 即 e41-final 快照。
