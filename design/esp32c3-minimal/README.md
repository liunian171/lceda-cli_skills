# ESP32-C3 最小系统板 · 原理图（E42 七项可读性整改后终版）

> 状态：**原理图 v1.2 完成**（2026-12-20）：L-078 整改验收通过后，按用户 L-079 七项可读性反馈执行 **E42 就地整改**并全套复验通过。仅原理图；PCB、BOM 导出与制造签核不在本轮范围。
> 工程（A 机）：`D:\666WorkSpace\LCEDA_WorkSpace\ESP32-C3 最小系统板 · 原理图\ESP32-C3 最小系统板 · 原理图.eprj3`
> 本地 UUID：`dad59a994a48f87cea7094578c647cf351858a20a64bc0af1e9ed17b89a035b4`（A 机路径派生；B 机文档旧值 `d800722d…` 为另一台机器的同路径工程）
> 整改前备份：E41 `design/backups/esp32c3-pre-e41/`；**E42 `design/backups/esp32c3-pre-e42/`**（9 文件 / 1,277,452 B，与当时源目录逐文件一致）。
> 反馈证据：[review/l079-readability-findings.json](review/l079-readability-findings.json)（离线规格机判 15 条）、[review/l079-live-audit.json](review/l079-live-audit.json)（E42 前活页审计 20 条）；E42 后活页审计 0 条。

![P1 USB-C供电与LDO](shots/e42-P1.png)

## 1. 交付结果（E42 终态）

| 指标 | 结果 |
|---|---|
| 实际器件 | 26 个（真实立创系统库 LCSC 料号；见 [bom.csv](bom.csv)） |
| 网络 / 引脚连接 | **25 网络 / 97 canonical 引脚连接**（与 E41 数量相同；仅 SW 代表脚由 1/3 迁移到 2/4） |
| 显式 NC | **6 个**：J1.A8、J1.B8（SBU1/2）、**SW1.1、SW1.3、SW2.1、SW2.3**（E42；原 E41 为 SW1.2/SW1.4/SW2.2/SW2.4） |
| 原理图页 | **P1 USB-C供电与LDO** `01e8a8f033fb9259`、**P2 主控与下载复位** `88902fbb7c8eba23`、**P3 扩展排针与指示** `394c8e9db00ce82c`、**P4 项目明细表** `4476396133677876` |
| 功能簇 | 9 个（每张电路页 3 个簇，框/标题/说明齐备） |
| DRC | **0**（四页 `sch_Drc.check(true,false,true)` 均 `[]`） |
| 预期网表对比 | 四页 `netMap` 与重新生成的 [expected-netmap.json](expected-netmap.json) **逐键完全一致** |
| 电气/几何闸门 | P1/P2/P3 `round-accept.py --max-drc 0 --allow-net-diff 4` 均 **PASS**；`diffKeys=3`：EN −SW1.1 +SW1.2；GND −SW1.3 −SW2.3 +SW1.4 +SW2.4；IO9 −SW2.1 +SW2.2（均为 E42 预期迁移） |
| E41 语义审计 | `flagOverlap=0`、`flagDoglegViolations=0`、`capPolarityViolations=0`、`internalShortViolations=0`、`actualNc` 6 个 = 新 EXPECTED_NC；21 个单引脚+单 flag 组全部直连（`evidence/e42-final/e42-audit.json`） |
| L-079 可读性审计 | 活页审计 **0 条错误**（E42 前 20 条：字体/隐藏值 9、GND 偏侧/折线 4、去耦错侧 2、标签压器件 2、开关出线/标签 3）；离线规格静态 preflight 9 簇 **0 error**（E42 前 15 条） |
| 测试 | Node `preflight.test.cjs` PASS；全量 Python unittest **297 tests OK** |
| 证据汇总 | `evidence/e42-final/`（snapshot P1–P4、wire-audit/graph/coincide P1–P3、accept P1–P3、e42-audit、l079-after-audit） |
| 渲染目检 | `shots/e42-P1..P4.png`（`renderRegion`，1900×1340；E42 后逐页看过 c12 共地、c21 去耦、c22 开关、c33 标签、P2/P4 注释） |

## 2. 电路方案与 E42 整改要点（相对 E41）

### P1 · USB-C供电与LDO

| 簇 | 器件 | 功能 / E42 变更 |
|---|---|---|
| 1 | U2、C1–C4 | `AMS1117-3.3`（C2891839）。E41：C1–C4 rot270、pin1 在电源轨上。**E42：`g_in_gnd` 的 Ground 从 (190,550) 移到 C1/C3 水平中点 (240,550)，线为 `(220,550)-(240,550)-(260,550)`；`g_out_gnd` 由 4 段折线改为 `(600,560)-(620,560)-(640,560)`，Ground@(620,560)。** |
| 2 | J1、R1、R2 | Type-C-16P（C9900216560）；VBUS→+5V，壳脚/GND 全接 GND；CC1/CC2 各 5.1kΩ 下拉；SBU1/SBU2 显式 NC。J1 的四个电源/地脚为单段直连 flag（E41 已改）。 |
| 3 | R5、LED1 | 绿色 LED1 作 3.3V 电源指示，R5=1kΩ 限流；两 flag 水平直连。 |

**字体（全工程）**：C1/C2/C5 的 `Designator` 与 `Name` 原继承库模板 C2922480 的显式 `fontSize=6.75` 且 `Name={Value}` 被隐藏。E42 把这 6 个属性的 `fontSize` 置 `null`（继承默认字号），并把 `Name` 的 `valueVisible` 设为 `true`、`alignMode` 保持 3：
- C1 Name @(235,560)、C2 Name @(615,570)（与 C3/C4 同位规则）；C5 Name @(155,255) 随 C5 移动后为 (135,255)。

### P2 · 主控与下载复位

| 簇 | 器件 | 功能 / E42 变更 |
|---|---|---|
| 4 | SW1、SW2、R7–R10、C7 | **SW1/SW2 内部短接 1–2、3–4：E42 改取右侧 SW1.2=EN、SW1.4=GND、SW2.2=IO9、SW2.4=GND；左侧 SW1.1/SW1.3/SW2.1/SW2.3 显式 NC**（`sch_SourcePin.setNoConnect`，回读一致）。EN 树：`SW1.2(160,590)→(330,590)` 三岔 J2（→标签支线 (360,590)）→ (330,520) 三岔 J1（←R7.2(300,520)；→(380,520)→(380,510)=C7.1）；EN 标签在 (360,590)。IO9 树：`SW2.2(160,690)→(330,690)→(330,640)` 三岔 J（←R10.2(300,640)；→标签 (360,640)）。两条同范式：2 脚向右出线、标签在分支节点右侧。SW1.4→(200,560) Ground rot0；SW2.4→(200,660) Ground rot0（水平向右 40）。**隐藏 SW1/SW2 的 `Name`（`={Manufacturer Part}` 型号文字）显示**：该文字宽约 69 单位（x≈130..199），右接的 GND 符号会压字尾；值保留。R7/R10 +3V3 单脚直连、C7 rot270、IO8/IO2 上拉与 R8/R9 共享 +3V3 小树不变。 |
| 5 | U1、C5、C6 | `ESP32-C3-WROOM-02-N4`（C2934560）。**E42：C5@(120,265)、C6@(160,265) rot270**，两电容移到 U1 左侧、pin1 与 U1.1(3V3)=(280,285) 同高；+3V3 母线 `(80,285)-(120,285)-(160,285)-(280,285)`，Power +3V3@(80,285) rot0；同排 pin2 (120/160,245)，Ground@(140,245) rot0 居中。C5 Designator(135,265)/Name(135,255)、C6 Designator(175,265)/Name(175,255)。U1.9/U1.19 GND 直连与右侧标签列未变。 |
| 6 | R3、R4 | 原生 USB D+/D− 各串 22Ω；未变。 |

### P3 · 扩展排针与指示

| 簇 | 器件 | 功能 / E42 变更 |
|---|---|---|
| 7 | R6、LED2 | `LED_USER` 8 字符长标签由 (290,560) 左移到 **(270,560)**：文字框 [270..306.8]×[560..570]，不再覆盖 LED2.1(320,560) 与其 pin hull。其余未变。 |
| 8 | J2（1×10） | 未变（E41：+5V/+3V3 同行直连 Power rot180，GND 水平直连）。 |
| 9 | J3（1×8） | 未变。 |

**页内说明文字**：P2 第 2 条改为“C5/C6 为 U1 的 3.3V 去耦，置于 U1 左侧、上端与 U1.1(3V3) 同高，同排 GND 居中。”；P2 第 4 条改为“SW1/SW2 为四脚内部短接按键（1–2、3–4）：走线接 2/4 脚，1/3 脚显式 NC。”；P4 未用与 NC 条改为“SW1/SW2 的 1/3 脚（开关内部 1–2、3–4 短接）显式 NC；2/4 脚接入 EN/IO9/GND。”。离线 `scripts/build/esp32c3-annotate-pages.js` 文本已同步。

### 关键设计依据（器件手册）

- [ESP32-C3-WROOM-02 & WROOM-02U Datasheet v1.7](https://documentation.espressif.com/esp32-c3-wroom-02_datasheet_en.pdf)
  - §3 Pin Definitions（p10–11）：19 脚定义与符号库逐脚核对一致。
  - §4 Boot Configurations（p12–14）：GPIO2、GPIO8、GPIO9 为 strapping；SPI Boot 需 GPIO9=1；Joint Download Boot 为 GPIO2=1、GPIO8=1、GPIO9=0。
  - §6.2（p21）：VDD33 推荐 3.0–3.6V、外部电源应能提供 0.5A；本板用 1A LDO。
  - §9（p33）：EN 的 RC 延迟推荐 **R=10kΩ、C=1µF**；C7=CL10A105KB8NNNC（C15849，1µF/50V/X5R/0603）。
- **SW1/SW2 内部短接**（1–2、3–4 为一组）依据用户明确说明，已固化到簇规格 `internalConnectedPins` 与 `ncPins`。E42 后代表脚：EN=SW1.2、GND=SW1.4/SW2.4、IO9=SW2.2。

## 3. 验收证据（E42 终态）

| 项目 | 结果 | 证据 |
|---|---|---|
| 四页终态快照 | P1 24 wire / 34 labels / DRC 0；P2 34 / 44 / 0；P3 21 / 25 / 0；P4 0 / 0 / 0；四页 25 网/97 连接 | `evidence/e42-final/snapshot-P{1..4}.json` |
| 全页网表 | 四页 `netMap` 与 `expected-netmap.json` 逐键一致 | 同上；[expected-netmap.json](expected-netmap.json) |
| 验收闸门 | P1/P2/P3 PASS，issues []；diffKeys=3（EN/GND/IO9 的 SW 代表脚迁移） | `evidence/e42-final/accept-P{1..3}.json` |
| 导线审计 | overlap/tJunction/endpoint/crossing/midCross/diffPairShort/labels dangling/异网粗框 diffNetRectHit/emptyNetWires 全 0（suspectMerge 5/3/1 与 E41 相同，为多脚正常汇树） | `evidence/e42-final/wire-audit-P{1..3}.json` |
| 源 LINE 图审计 | nonOrthogonal/multiNetGroups/overlap/tJunction/endpoint/crossing/midContacts 全 0 | `evidence/e42-final/graph-P{1..3}.json` |
| 引脚/标签重合 | `ok:true`，0 违规 | `evidence/e42-final/coincide-P{1..3}.json` |
| **E41 语义独立审计** | flagOverlap=0、flagDogleg=0、capPolarity=0、internalShort=0、actualNc=6（新 EXPECTED_NC） | `evidence/e42-final/e42-audit.json`；脚本 `scripts/audit/esp32c3_e41_audit.py`（EXPECTED_NC 已改） |
| **L-079 可读性审计** | 活页 0 条（前 20 条全部消除）；离线规格静态 preflight 9 簇 0 error | `evidence/e42-final/l079-after-audit.json`；`scripts/audit/esp32c3_l079_audit.py` |
| 渲染图（E42 终态） | `shots/e42-P{1..4}.png`（1900×1340） | 人工目检：共地居中/无折线、去耦在左、字体默认、标签不压件、SW 对称布线 |
| 单元/自测 | Node preflight PASS；全量 unittest 297 OK（L-079 轮；本轮仅数据/文档改动） | `docs/log.md` L-079/L-081 |
| 整改前证据 | 反馈机判 15 条 + 活页审计 20 条 | [review/l079-readability-findings.json](review/l079-readability-findings.json)、[review/l079-live-audit.json](review/l079-live-audit.json) |

### 失败/恢复与过程证据（E42）

- **备份**：写入前整目录复制到 `design/backups/esp32c3-pre-e42/`（9 文件 / 1,277,452 B，与源一致）。
- **就地脚本**（`scripts/build/`，仅针对本工程当前活动页；`lceda-pro invoke --session <GUI sid> --code-file …`）：`esp32c3-e42-fix-p1.js`（c12 GND 居中）→ `esp32c3-e42-fix-p2.js`（c21 电容/母线 + c22 SW 改脚/重布线/标签/NC）→ `esp32c3-e42-fix-p3.js`（LED_USER 标签）→ `esp32c3-e42-fix-fonts.js`（C1/C2 字号+值显示）→ `esp32c3-e42-fix-texts.js`（P2/P4 注释）→ 目检后精修：`esp32c3-e42-fix-p1-names.js`（隐藏新 WIRE 自动 Name）、`esp32c3-e42-fix-p2b.js`（C5/C6 左移 20 + SW GND 水平）、`esp32c3-e42-fix-p2c.js` / `-p2d.js` / `-p2e.js`（接地方案试排：x=240 撞 +3V3 文字、向下穿型号文字 → 最终“隐藏型号文字 + 向右 40 Ground@200”）。
- **渲染目检拦下的问题**（机判/DRC 均 0 仍存在）：① 新建 WIRE 的自动 Name 默认可见（多出 2 个 GND 文字，已隐藏）；② C5/C6 在 x=140/180 时 C6 的 `100nF` 贴住 `IO5`（再左移 20）；③ 向右 GND 符号压 `TS-1187A-B-A-B`（改隐藏型号文字、GND 统一 x=200）；④ 向下 GND 走线穿型号文字（弃）。全部重渲染确认。
- **保存/回读**：每个修复脚本 `save()` 返回 true、DRC 0；随后 `snapshot.js`/`wire-audit.js`/`wire-graph-audit.js`/`check-coincide.js`/`esp32c3-l079-probe.js` 全量重采并落盘 `evidence/e42-final/`。
- **备份位置**：`design/backups/esp32c3-pre-e42/`（如需回滚，整目录覆盖回工程路径即可）。

## 4. 可复现脚本（E42 后）

离线规划（25 网/97 连接/6 NC）：

```powershell
python scripts/build/gen_esp32c3_minimal.py
python scripts/design/schema_validate.py design/esp32c3-minimal/clusters
foreach ($s in Get-ChildItem design/esp32c3-minimal/clusters/*.json | Sort-Object Name) {
  $id = $s.BaseName
  python scripts/design/cluster_generator.py --spec $s.FullName `
    --out "design/esp32c3-minimal/apply/$id.src.js" --compose "design/esp32c3-minimal/apply/$id.js"
}
```

真实落盘（输出为 E42 终态的离线规格；`apply/*.js` 已重新 compose，静态 preflight 9/9 通过。若从空白工程整套重建，按 `esp32c3-create-project.js → esp32c3-prepare-pages.js → 9 个 apply → fix-name-attrs → polish-design → annotate-pages → finalize-titleblocks`；**另需**对 SW1/SW2 的 `Name` 置 `valueVisible=false`（E42 p2e 的改动不在 apply 模板内，可由任一 attr modify 脚本完成））。

验收：`snapshot.js` → `wire-audit.js` → `wire-graph-audit.js` → `check-coincide.js` → `round-accept.py --max-drc 0 --allow-net-diff 4` → `esp32c3-l079-probe.js` + `esp32c3_l079_audit.py`（应 0）→ `esp32c3-e41-probe.js`+`esp32c3_e41_audit.py`（EXPECTED_NC 新）→ `render-region.js`/shots。

## 5. 未验证与后续建议

- PCB 布局布线、射频/天线净空、参考平面、晶振/射频匹配、EMC/浪涌/ESD 实测尚未做。
- AMS1117-3.3 在 5V→3.3V、0.5A 时约 0.85W 热耗散；SOT-223 温升需在 PCB/热设计阶段核算。
- USB-C 输入未加 ESD/TVS、PTC 保险丝或 VBUS 防倒灌；D+/D− 22Ω 为常用取值，未做 USB 眼图。
- 未导出嘉立创 BOM、Gerber/坐标文件，也未逐项核验封装/3D/供应链；`bom.csv` 是工程 BOM，不是下单签核 BOM。
- 尚无样机测试（上电时序、EN RC 实测、USB 下载、射频、热像等）。
- 本轮未做“关闭重开”独立复核（GUI 用户窗口保持打开；所有读取来自保存后的活页回读与全量重采）。建议下次关闭重开后补一次 `esp32c3-reopen-pages-info.js` 式复核。
- 文本包围盒仍为近似模型（默认字号 10、4.6/字符、锚点左下）；rot≠0 标签与字形级像素仍以渲染目检为准；E42 的目检已按 `shots/e42-P*.png` 完成。

## 6. L-079 七项反馈处理结果（E42）

| # | 反馈 | 处理 | 结果 |
|---|---|---|---|
| 1 | C1/C2 字号非默认 | C1/C2/C5 的 Designator/Name fontSize 6.75→null；Name `={Value}` 显示（10uF/100nF 正常显示） | 审计 0；渲染见 e42-P1/P2 |
| 2 | 电容 GND 偏侧/折线 | C1/C3 Ground@(240,550)、C2/C4 Ground@(620,560)、C5/C6 Ground@(140,245)，水平中点直连 | 审计 0；渲染居中对齐 |
| 3 | U1 去耦应在左侧 | C5@(120,265)/C6@(160,265)，上端同高 y=285，+3V3 母线在左、Power@(80,285) | ⑱ 0；渲染确认 |
| 4 | LED_USER 压 LED2 | 标签移至 (270,560) | ⑯ 0；渲染净空 |
| 5 | SW 代表脚/NC | SW1.2/SW1.4/SW2.2/SW2.4 入网；SW1.1/SW1.3/SW2.1/SW2.3 NC（回读） | ⑲ 0；NC 审计一致 |
| 6 | SW1/SW2 布线一致 | 两开关同模板：2 脚右出线到 x=330 竖干→分支；4 脚右接 GND@200 | ㉑ 0；渲染对称 |
| 7 | EN 标签应在右 | EN 标签 (360,590) 位于分支节点右侧，与 IO9 (360,640) 一致 | ㉑ 0 |

> E42 已完成真实工程整改；登记 `docs/execution-plan.md` §25 / `docs/log.md` L-081。
