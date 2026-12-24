# UNO R3 最小系统板 · PCB 进度记录（当前以 L-193 为准）

## L-193 当前进度（2026-12-24 17:57）

- **实际工程文件最后写入时间 15:50:53**（`pcb/PCB1.epcb2` 与 `.eprj3`）；15:56 可见会话 `b5a0af8c…` 曾 alive；**17:57 `lceda-pro session list` 返回空，尝试 invoke 该会话得到 `SESSION_NOT_FOUND`**。即 EDA 会话已结束/应用已关，当前不能活读；需重新打开实际工程后才能继续验证或修改。
- **按 15:51 最后证据的状态**：实际工程 native DRC `passed 0`（`_tmp/actual-after-widen-drc.json`）；**445 线 / 97 孔 / 4 铺铜 / 49 件**；TP1–TP6 已移到 Bottom 并电气重连（`_tmp/44…47` 脚本、`actual-tp-widen.json` lines=445）；+5V 重连线宽 0.4mm、+3V3 0.3mm；更早已完成 J3 与 J2 同排、A5 绕行（candidate11）。
- **当前硬失败（15:47–15:48 证据，15:50 后未复跑）**：geometry audit → 6 个 `ROUTE_SHARP_LINE_CORNER`：D1 (47.2,2.8) 66.04°、D0 (38.0,2.8) 66.04°、RESET (28.8,2.8) 66.04°、+5V (27.0,2.8) 51.34°、A5 (34.6,34.0)/(36.4,34.0) 各 90°。policy audit 15:48 尚报 2 个 `ROUTE_TRACK_WIDTH_BELOW_MIN`（+5V 0.2<0.4、+3V3 0.2<0.3），15:50 已改宽且 DRC0，但**尚无改后 policy/geometry/release gate 的新审计证据**。
- **尚未完成**：6 角倒角；SW1 挪开 J6；C7/C9/LED2 外部位号；U3(LDO) 移约 (24,12) 并重布 +3V3/+5V/GND；TP 背面用户丝印；完整 LQ15 103 条丝印重排；最终 release gate；README/brief 等收尾同步。
- **唯一下一步**：重新打开实际工程 → 读 `handoff-2026-12-24.md` → 只倒角这 6 个角 → 重导 geometry/audit/DRC/铺铜 → 更新 handoff。**candidate10 的旧 release PASS 已作废，不能再说当前可发布。**
- 证据：`_tmp/actual-after-widen-drc.json`、`actual-tp-widen.json`、`actual-tp-geometry-audit.json`、`actual-tp-policy.json`、`pcb-requirements-summary.md`、本目录 `handoff-2026-12-24.md`。

## 历史记录（已作废）

### L-187 candidate10（被 L-190–L-193 取代；旧 PASS 不再代表当前）
- **实际工程现为 r2 紧凑四层候选10：原生 DRC passed0，统一 release gate PASS / releaseReady=true（failedChecks=[]；policy/geometry/viaPlacement/referenceSilk/padAxisAdvisory/layoutQualityChecks 六项全 ok）。** 可见会话 `928429ca-8648-48f4-816a-0c5bfd4a3670`。
- 实测：58×42mm、4层 Top/Bottom/Inner1/Inner2、49件、**442条线**（319原线经123个直角45°切角）、**91个过孔**（29个GND via，其中4个0.5/0.3 via-in-pad）、4块GND solid铺铜、**91条Top丝印字符串**（49位号+42接口逐脚标签，font 1.0mm）。
- 45°切角：`r2-candidate9-chamfer-plan.json`，CAP=0.25mm；202条原线端点内缩、新增123条对角线，几何审计 `r2-candidate10-geometry-audit.json` → 0 error。
- 丝印：离线布置 `r2-candidate10-silk-plan.json`（49 refs + 42 functional labels），全部按 `text_bbox` 模型避开焊盘和彼此；实写后快照 `strings=91`；`r2-candidate10-layout-quality.json` PASS（0 error，29 info：LQ09 已清零）。`workflow.silkCoDesign.stage=placement` + `plan` 已写进 placement plan（LQ13）。
- 布线优先级：项目声明为两级 `routingPriority.classes=[critical_interface, standard]`，critical=USB_DP/USB_DN/CC1/CC2/VBUS_IN，实际 routingOrder 中这5网最先；其余顺序为 router 调度记录（LQ14 通过）。这是对早先七级类别方案的**有意收窄**：七级类别曾让同一实际顺序报22项 inversion，且未重布线。
- routing-policy.yaml v0.4 四层：所有类 layers [1,2,15,16]、GND pour 四层；via_in_pad=restricted 只允 U1.3/U1.5/C8.2/D2.2 四个0.5/0.3盘中孔；USB_FS tolerance=10mm（12Mbit/s FS偏好，非阻抗签核）。
- **仍 OPEN**：4个 via-in-pad 需板厂树脂塞孔/填平能力与SMT工艺确认（restricted 是电气闭环的具名例外，不是 filled/plugged 批准）；受控阻抗/热/载流/EMC/DFM/Gerber/坐标/3D 未签核。
- 证据：`evidence/actual-candidate10-geometry.json`、`actual-candidate10-drc.json`、`actual-candidate10-snapshot.json`、`actual-candidate10-release-gate.json`；改动前备份 `design/backups/uno-r3-actual-pre-candidate10/`。

## 1. 结论（历史旧gate，已作废）
- **实际 EDA 工程现已包含最终 PCB。** L-171 写回后从实际工程活API重读：49件/192pad/448线/87过孔/2实填GND pour/102 strings，`actual-project-drc.json` passed0，`actual-project-release-gate.json` PASS/releaseReady=true五项全ok；与工作副本final geometry/snapshot逐对象相等（仅projectUuid/generatedAt不同）。
- **工作副本 PCB 已完成离线 release gate 全项：`verdict=PASS, releaseReady=true, failedChecks=[]`。** 同时 `policy`、低层 `geometry`、`viaPlacement`、`referenceSilk`、`padAxisAdvisory` 五项全部 ok；原生 DRC `passed / 0 violations`，关闭重开新会话后再跑 DRC/导出仍通过。
- 这块板现在是 **49 件、Top 单面、双层布线、双面 GND 实填、45° 切角、带 Top 功能丝印与 Bottom 位号索引的 DRC0/Gate PASS 样机稿**。
- **但它仍不等于可直接下单制造的最终板**：没有 Gerber/钻孔/BOM/坐标/3D/板厂 DFM，没有阻抗、热、载流、EMC/ESD 实测；机械板框/孔位仍是 AI 工作版候选。release gate 明确只覆盖其列出的离线规则，不替代这些专项。
- L-170先在 `design/uno-r3-pcb/workcopy/UNO-R3-PCB/` 完成；**L-171已把最终 PCB 写回实际 EDA 工程** `D:\666WorkSpace\LCEDA_WorkSpace\Arduino UNO R3 最小系统板 · 原理图\` 并以可见会话重开验证。原件写前完整备份 `design/backups/uno-r3-actual-original-before-writeback/`（原PCB仅400字节空板）；只回了 `pcb/PCB1.epcb2` 与项目 `.eprj3` 保存元数据，原理图13个sch文件逐一哈希不变。

## 2. 最终实测读数（重新打开后的 final-* 证据）
| 项目 | 最终值 |
|---|---|
| 原理图/PCB 网络 | 40 网 / 177 连接；49 个器件、192 个 component pads |
| 布线铜线段 | **448** 条（由 322 条正交/斜线段把 126 个 90° 拐角切角后生成；切角新增126条，原线段端点内缩）；**0 弧** |
| 过孔 | 87：84×Ø0.6/孔0.3mm + 3×Ø0.5/孔0.3mm；无盲埋孔/填平；重复孔/钻孔重叠/via-in-pad=0；底部18个 GND  stitch/trunk via 是远程并网，不在同网pad边（advisory18） |
| 线宽 | Top 0.2/0.3/0.4/0.25mm；Bottom 0.2/0.3/0.4mm，符合 policy v0.3 |
| 铺铜 | Top `GND_TOP` 94 fills；Bottom `GND_BOTTOM` 37 fills；均 solid+preserveSilos=false，重开后仍 filled |
| 板框/孔 | 68.58×53.34mm 矩形 Board Outline；4×Ø3.2mm NPTH H1(4.0,4.5) H2(64.58,4.5) H3(4.0,48.8) H4(64.58,48.8) |
| 原生 DRC | 重开 `final-drc-reopened.json`: state=passed,totalCount=0,violations[] |
| 低层几何 | 0 error：126 个原 `ROUTE_SHARP_LINE_CORNER` 全转为45° chamfer；0长斜线/弧相切错误（无弧）。切角CAP=0.25mm；多数0.25，短段自适应0.18/0.09/0.225mm |
| 路由 policy | v0.3 PASS：0 error/0 warning/1 info/无waiver；40 nets classified；DRC passed；stackup 1.6mm；TP missing=[]；USB_DP21.0008/USB_DN25.5607mm→差4.5599mm<项目FS偏好5mm |
| 丝印 | 102 条 board-level `strings`：Top47/Bottom55；49/49 元件有可见位号（全部在 Bottom 参考索引表） |

## 3. 丝印（L-170）
- **Top Silk layer3，47条**：
  - J2 顶部逐脚：`NC +5V RST 3V3 +5V GND GND VIN`（x8.11..25.89,y49.6，0.8mm字高）
  - J3 顶部逐脚（物理左→右 A5,A4,A3,A2,A1,A0）；J4 底部 D0..D7；J5 底部 D8 D9 D10 D11 D12 D13 GND AREF A4 A5（0.8mm）
  - J7右侧逐脚 GND/+5V/A5/A4（0.7mm）；LED组右标 `PWR / D13 / TX / RX`（0.8mm）；SW1下 `RESET`（0.8mm）；TP1–6旁标 `+5V RESET +3V3` 与 `D0 GND D1`（0.7mm）。
- **Bottom Silk layer4，55条**：
  - 49 个元件位号排成参考索引表：10列×5行，起点(8.0,25.6)，列距3.2mm、行距1.9mm、字高0.72mm；顺序按 C1..C13,D1..D3,F1,J1..J7,LED1..4,R3..R11,SW1,TP1..6,U1,U2,U3,U5,Y1。位于底层，从底面正读（源 mirror=false，按本版EDA实测）。
  - 6条说明：`UNO R3 MINIMAL`、`REV 1.0 2026-12-23`、`VIN ONLY 5V-CLASS <=5.5V`、`+5V: USB OR VIN, NOT BOTH`、`ICSP 1:D12 2:+5V 3:D13 4:D11 5:RST 6:GND`、`OLED 1:GND 2:+5V 3:A5(SCL) 4:A4(SDA)`。
- **视图/净空检查**：`silk-plan.json`；用实际 geometry 的 TH pads/vias/NPTH 做放置前碰撞检查，所有 labels（Top 47 + Bottom refs/notes）通过；最终 Top render `shots/final-top-silk.png` 目检可见逐脚名/LED/RESET/TP。Bottom索引表未用实体翻转视图/1:1打印逐字确认，也没有实际板厂丝印裁切/盖油/阻焊桥 DFM 报告：OPEN。
- **advisories**：referenceSilk 49个 `REF_SILK_NOT_AXIS_ALIGNED` 是因为 Bottom 索引表不放在各元件中心轴附近，属于有意的装配索引方案（不是缺位号）；viaPlacement18个 `VIA_NOT_AT_SAME_NET_PAD` 是GND trunk/remote stitching过孔，属于设计用途。门禁允许 warnings-only；没有 waiver 掩盖错误。

## 4. 45°切角与复验（L-170）
- 输入：上一轮原生DRC0的322条线/87孔/2铺铜。`scripts/24-chamfer-geometry.py` 只处理低层审计报出的126个degree-2 90°硬角：每条相邻线在端点处内缩 c=min(0.25,0.45×邻线长度)，新增一条同net/layer/width的对角线，使每端转角45°。分支节点（degree≥3）/via端点不动；不新增/移动器件，不重布其他网。
- `scripts/25-apply-chamfer.js`：删除旧322条 Line→写入448条新 Line（87个 via保持不变）→save→rebuild pours→wait→save；回读448/87/2 pours filled。备份 `design/backups/uno-r3-pcb-pre-chamfer/`。
- 重开后原生DRC仍 passed0；geometry 0 errors；policy PASS；切角使各网长度略减（USB DP 21.200→21.0008mm，DN26.000→25.5607mm），差4.5599mm仍<5mm项目偏好；policy v0.3已回写最终说明。
- 总结：126个硬角全部消除；没有使用弧或放宽阈值；沿用默认紧档半径/斜线参数也通过（geometry audit仅线切角，无弧）。

## 5. 最终验收证据（`design/uno-r3-pcb/evidence/`）
- **实际工程写回验证**：`actual-project-geometry.json`（projectUuid `06510fed…`，drc passed）、`actual-project-snapshot.json`（102 strings/49 refs）、`actual-project-drc.json`、`actual-project-release-gate.json`及子报告 → PASS/releaseReady=true；实际可见会话 `8ade1ee9-1698-47ab-8d3b-8debc99571a4`（origin cli, headless=false）保留打开。
- `final-geometry.json`：重开后 geometry；448 lines/87 vias/2 filled pours/49 comps/192 pads；由 `scripts/23-final-geometry.js` 从 EDA 活读导出。
- `final-snapshot.json`：重开后 legacy snapshot；102 strings（49 refs全部 found）、151 hidden attrs、无板级可见自动属性；由`02-pcb-snapshot.js`导出。
- `final-drc-reopened.json`：原生DRC passed0（`getDrcResult`）；关闭了写入会话，重开 `6d2f06d3…` 后再跑。
- `release-gate-final.json` 及同 stem 子报告：`verdict=PASS, releaseReady=true, failedChecks=[], snapshotChecks=RAN`；5项全 ok、0 errors；warnings仅 advisory（viaPlacement18, referenceSilk49轴对齐警告）。
- `policy-audit-v0.3.json`、`routing-policy-audit-reopened.json`（旧态留档）、`geometry-style-audit.json`（旧126硬角留档）、`26-drc-silk-chamfer.json`、`27-drc-silk-chamfer.json`、`26-apply-silk-result.json`、`25-apply-chamfer-result.json`。
- `shots/final-top-silk.png`：最终EDA canvas顶视截图（`getCurrentRenderedAreaImage(tab)`，仅可视记录，非电气证据）；`shots/placement-full.png`、`shots/final-routed.png`为历史阶段图。

## 6. 产物/脚本
- 最终工程：`workcopy/UNO-R3-PCB/`（PCB1.epcb2 已保存）；最终路由计划：`evidence/final-route-plan.json` + `evidence/chamfer-plan.json` + `evidence/silk-plan.json`；`.gitignore`已忽略备份/临时目录。
- 项目脚本：`scripts/01-import.js`、`02-pcb-snapshot.js`、`03-place.js`、`04-drc.js`、`06a-clear-routes.js`、`06-apply-routes.js`、`07-diagnose-drc.js`、`09-move-r4.js`、`12-resize-a1-via.js`、`14-gnd-pour.js`、`16-gnd-stitch.js`、`17-rebuild-pour.js`、`23-final-geometry.js`、`24-chamfer-geometry.py`、`25-apply-chamfer.js`、`26-apply-silk.js`、`route_uno.py`、`gnd-stitch-plan.py`。
- 设计输入：`pcb-design-brief.md`、`placement-plan.json`、`routing-policy.yaml/json` v0.3。

## 7. 仍未完成/不可夸大的边界
- **写回实际工程的范围**：只复制完成后的PCB与项目元数据，不覆盖任何原理图/面板文件；实际工程目前是 L-171 最终状态。Kickoff项（机械/层叠/验收）仍未全部用户确认，制造/热/SI未做，见下。
- **制造包/DFM OPEN**：未导出 Gerber、钻孔、BOM、Pick-and-Place、3D；未板厂叠层/阻焊/钢网/孔到边/字符线宽等独立 DFM 签核。
- **电气专项 OPEN**：USB 90Ω差分受控阻抗、眼图、EMC/ESD、LDO热、载流/压降、整板电源完整性、安规均未做；设计宽度仅政策/估算，不是实测。
- **机械/装配 OPEN**：68.58×53.34尺寸、4孔位是AI候选，未用户/结构确认；USB-C插拔/壳体/3D净空未验；Bottom ref map需实际翻转/1:1打印确认。
- **通用工具缺口**：placement schema/preflight仍偏ESP32；无通用EDA导出器；无自动丝印/自动布线/自动GND stitch；本板靠项目脚本+人工迭代。详见 `skill-pcb-gap-review.md`。
- **本次 release gate PASS 不是整板可投板许可**：它只覆盖离线 policy/style/silk/via/axis，scope明确不替代原生DRC/DFM/热/电流/SI；原生DRC我们另行实测passed0。真正下单/打样仍需工程负责人确认。
- 相关 skill 更新记录：L-167 通用实践/收紧/初版 gate；L-168 release gate snapshot必查与显式PARTIAL（提交 b4fcdb7，已推 origin/main）；本板最终结果 L-170。
