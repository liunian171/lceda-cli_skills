# ESP32-C3 最小系统板 · 原理图（L-078 整改后终版）

> 状态：**原理图 v1.1 已完成并通过 L-078 整改验收**（2026-12-20）。仅原理图；PCB、BOM 导出与制造签核不在本轮范围。  
> 工程：`projects/ESP32-C3 最小系统板 · 原理图/ESP32-C3 最小系统板 · 原理图.eprj3`  
> 本地 UUID：`d800722d3977ab2deb11690b483f2444353e8c166978a06f88f73b52b32c55aa`  
> 整改前备份：`design/backups/esp32c3-pre-e41/`；用户反馈审查与整改前快照：[review/REVIEW.md](review/REVIEW.md)。

![P1 USB-C供电与LDO](shots/final-P1.png)

## 1. 交付结果（最终）

| 指标 | 结果 |
|---|---|
| 实际器件 | 26 个（真实立创系统库 LCSC 料号；见 [bom.csv](bom.csv)） |
| 网络 / 引脚连接 | **25 网络 / 97 canonical 引脚连接**（整改前 101，内部短接按键去重 4 脚） |
| 显式 NC | **6 个**：J1.A8、J1.B8（SBU1/2）、SW1.2、SW1.4、SW2.2、SW2.4 |
| 原理图页 | **P1 USB-C供电与LDO** `01e8a8f033fb9259`、**P2 主控与下载复位** `88902fbb7c8eba23`、**P3 扩展排针与指示** `394c8e9db00ce82c`、**P4 项目明细表** `4476396133677876` |
| 功能簇 | 9 个（每张电路页 3 个簇，框/标题/说明齐备） |
| DRC | **0**（strict `sch_Drc.check(true,false,true)` 四页均为 `[]`） |
| 预期网表对比 | 四页 `netMap` 与 [expected-netmap.json](expected-netmap.json) **逐键完全一致** |
| 电气/几何闸门 | P1/P2/P3 `round-accept.py --max-drc 0 --allow-net-diff 4` 均 **PASS**；实际 diff **3 个键**且仅为预期移除的 SW 重复脚 |
| 新语义独立审计 | `flagOverlap=0`、`flagDoglegViolations=0`、`capPolarityViolations=0`、`internalShortViolations=0`；21 个单引脚+单 flag 组全部直连（[e41-audit.json](evidence/e41-final/e41-audit.json)） |
| 重开复核 | 关闭重开后四页 `doc`/`netMap`/`wires` 与关闭前逐字节相等，DRC 0；`showTitleBlock` = false/false/false/true |
| 测试 | Node `preflight.test.cjs` PASS；全量 Python unittest **296 tests OK**（离线） |
| 证据汇总 | [final-verification.json](final-verification.json) |

渲染图（`renderRegion`，不含图框）：[P1](shots/final-P1.png) · [P2](shots/final-P2.png) · [P3](shots/final-P3.png) · [P4](shots/final-P4.png)。  
真实 EDA 窗口截图（含图框；仅 P4 显示明细表）：[GUI P1](shots/gui-P1.png) · [GUI P2](shots/gui-P2.png) · [GUI P3](shots/gui-P3.png) · [GUI P4](shots/gui-P4.png)。

## 2. 电路方案与 L-078 整改要点

### P1 · USB-C供电与LDO

| 簇 | 器件 | 功能 / 整改 |
|---|---|---|
| 1 | U2、C1–C4 | `AMS1117-3.3`（C2891839）把 Type-C `+5V` 降为 `+3V3`；C1/C3 输入、C2/C4 输出去耦。**C1–C4 全部 rot270、锚点下移 40**：pin1 保持在电源轨上，pin2 到下方就近接地，电容挂在电源轨下方。 |
| 2 | J1、R1、R2 | Type-C-16P（C9900216560）；`VBUS` 两脚接 `+5V`，壳脚 1–4 与两 GND 脚全接 `GND`；`CC1/CC2` 各独立 5.1kΩ 下拉；SBU1/SBU2 显式 NC。J1 的 A1B12/A4B9/B4A9/B1A12 四个电源/地脚改**单段水平直连** flag（无折线）；`Power`/`Ground` 按来线方向选 rot0/180，壳体小树（多脚同网）flag 朝向已翻转；J1 值文字移到 (150,110)。 |
| 3 | R5、LED1 | 绿色 LED1 作 3.3V 电源指示，R5=1kΩ 限流；两 flag 水平直连。 |

### P2 · 主控与下载复位

| 簇 | 器件 | 功能 / 整改 |
|---|---|---|
| 4 | SW1、SW2、R7–R10、C7 | `RESET` 拉低 EN（R7 10kΩ 上拉、C7=1µF 对地）；`BOOT` 拉低 IO9（R10 10kΩ 上拉）；IO2/IO8 各 10kΩ 上拉。**SW1/SW2 为四脚内部短接（1–2、3–4 各一组）**：SW1.1=EN、SW1.3=GND、SW2.1=IO9、SW2.3=GND；**SW1.2/SW1.4/SW2.2/SW2.4 显式 NC**，外部不再并线。R7/R10 的 +3V3 端水平直连 Power@(230,520)/(230,640)。C7 **rot270**、锚点 (380,490)，EN pin1 y=510 保持在上，GND pin2 y=470 下接 Ground@(380,450)。C7 GND、SW1.3 GND 就近向下直连；SW2.3 GND 向左直连 Ground@(80,660)（避免压 y=610 的 EN 主干）。 |
| 5 | U1、C5、C6 | `ESP32-C3-WROOM-02-N4`（C2934560）；U1.1=`3V3`、U1.2=`EN`、U1.9/U1.19=`GND`；**C5/C6 rot270、锚点 y=120**：pin1 y=140 在 +3V3 轨上，pin2 y=100 下接 GND。U1.9 GND 改水平直连 Ground@(210,205) rot0；U1.19 EP 改水平直连 Ground@(400,295) rot180（本体/文字朝上避开右侧标签列）；+3V3 轨与标签列保持。 |
| 6 | R3、R4 | 原生 USB D+/D− 各串 22Ω：`USB_DP_IN→USB_DP`、`USB_DM_IN→USB_DM`；没有 netflag 改动。 |

### P3 · 扩展排针与指示

| 簇 | 器件 | 功能 / 整改 |
|---|---|---|
| 7 | R6、LED2 | 红色 LED2 用户指示：IO3 → R6 1kΩ → LED2 → GND；原水平直连保持。 |
| 8 | J2（1×10，PZ254V-11-10P） | `1=+5V，2=+3V3，3=GND，4=EN，5=IO0，6=IO1，7=IO2，8=IO3，9=IO4，10=IO5`。**+5V/ +3V3 改同行水平直连 Power@(330,235)rot180 / Power@(360,245)rot180**（无折线，本体朝下背向下方 GND 来线）；GND 水平直连原保持。 |
| 9 | J3（1×8，PZ254V-11-08P） | `1=GND，2=IO6，3=IO7，4=IO8，5=IO9，6=IO10，7=RXD，8=TXD`；GND 水平直连原保持。 |

### 关键设计依据（器件手册）

- [ESP32-C3-WROOM-02 & WROOM-02U Datasheet v1.7](https://documentation.espressif.com/esp32-c3-wroom-02_datasheet_en.pdf)
  - §3 Pin Definitions（p10–11）：19 脚定义与符号库逐脚核对一致。
  - §4 Boot Configurations（p12–14）：GPIO2、GPIO8、GPIO9 为 strapping；SPI Boot 需 GPIO9=1；Joint Download Boot 为 GPIO2=1、GPIO8=1、GPIO9=0。
  - §6.2（p21）：VDD33 推荐 3.0–3.6V、外部电源应能提供 0.5A；本板用 1A LDO。
  - §9（p33）：EN 的 RC 延迟推荐 **R=10kΩ、C=1µF**；C7=CL10A105KB8NNNC（C15849，1µF/50V/X5R/0603）。
- **SW1/SW2 内部短接**（1–2、3–4 为一组）依据用户 2026-12-20 明确，已固化到簇规格 `internalConnectedPins` 与 `ncPins`。
- 未用引脚：J1 SBU1/SBU2、SW1/SW2 的 2/4 脚均显式 NC，不计入 97 个连接。

## 3. 验收证据（最终）

| 项目 | 结果 | 证据 |
|---|---|---|
| 四页终态快照 | P1 24 wire/66 seg/26 compAll/32 label；P2 34/74/23/45；P3 21/21/10/25；P4 0/0/1/0；四页 25 网/97 连接、DRC 0 | `evidence/e41-final/snapshot-P{1..4}.json` |
| 全页网表 | 四页 `netMap` 与 expected 逐键一致 | 同上；[expected-netmap.json](expected-netmap.json) |
| 验收闸门 | P1/P2/P3 PASS，issues []；diffKeys=3，minus 仅 SW1.2/SW1.4/SW2.2/SW2.4 | `evidence/e41-final/accept-P{1..3}.json` |
| 导线审计 | overlap/tJunction/endpoint/crossing/midCross/diffPairShort/标签悬空/异网粗框（diffNetRectHit）/emptyNetWires 全 0 | `evidence/e41-final/wire-audit-P{1..3}.json` |
| 源 LINE 图审计 | 非正交/跨组重叠/T 接/端点重合/交叉/multiNetGroups/midContacts 全 0 | `evidence/e41-final/graph-P{1..3}.json` |
| 引脚/标签重合 | `ok:true`，0 违规 | `evidence/e41-final/coincide-P{1..3}.json` |
| **新语义独立审计** | 12→**0** flag 本体-来线同侧；10→**0** 单脚单 flag 折线；7/7→**0** 电容极性违例；4→**0** 内部短接冗余；实际 6 NC | `evidence/e41-final/live-probe.json`、`e41-audit.json`、`e41-audit-reopen.json`；脚本 `scripts/audit/esp32c3_e41_audit.py` |
| 重开持久化 | 四页 doc/netMap/wires 与关前全等，DRC 0；仅 P4 `showTitleBlock=true` | `evidence/e41-final/reopen-pages-info.json`、`reopen-snapshot-P{1..4}.json` |
| 真实窗口截图 | P1–P3 无明细表；P4 有明细表；均最终内容 | `shots/gui-P{1..4}.png` |
| 单元/自测 | Node preflight PASS；全量 unittest 296 OK（离线） | `docs/log.md` L-078；`scripts/lib/preflight.test.cjs` |
| 整改前审查证据 | 12 flag 压线、4 冗余内部连接、10+4 折线机会、7/7 电容颠倒 | [review/REVIEW.md](review/REVIEW.md)、[review/findings.json](review/findings.json)、`review/current-P*.json` |

### 失败/恢复与过程证据

- 整改前工程备份：`design/backups/esp32c3-pre-e41/`（9 个文件，整目录）。  
- 最后完整干净重建：同路径重建（UUID 仍 `d800722d…`；页 UUID 变化，见上）；每簇真实 apply 返回 `evidence/e41-apply-*-result.json`。首次 c11 因 pageUuid 仍是旧值报 `DOCUMENT_NOT_READY/NOT_ACTIVE_PAGE`，未写入；刷新簇规格后重跑成功。draft1 的 P2 `wire-audit.diffNetRectHit=1`（SW2 GND 文字压 EN 线）已通过 `f_sw2_gnd@(80,660)` 向左直连修复，之后最终重建并全套验收通过。  
- c12/c21 在落盘中途因未连接状态/未改名返回 `DRC_NEW`（ATTRMATCHCODE、SHOWDANDLING）是阶段性结果，全部簇写入 + `fix-name-attrs` 后四页 DRC 0，不作为最终错误。  
- 过程脚本/旧终态证据（L-076）保留：`evidence/apply-*-result.json`、`evidence/final/*` 等历史；最终以 `evidence/e41-final/*` 和本 README 为准。

## 4. 可复现脚本（最终顺序）

离线规划（最终 26 件/25 网/97 连接/6 NC）：

```powershell
python scripts/build/gen_esp32c3_minimal.py
python scripts/design/schema_validate.py design/esp32c3-minimal/clusters
foreach ($s in Get-ChildItem design/esp32c3-minimal/clusters/*.json | Sort-Object Name) {
  $id = $s.BaseName
  python scripts/design/cluster_generator.py --spec $s.FullName `
    --out "design/esp32c3-minimal/apply/$id.src.js" --compose "design/esp32c3-minimal/apply/$id.js"
}
```

真实落盘（最终顺序；全部脚本仅针对本项目 UUID `d800…`；**页面 UUID 每次彻底重建会变化，换页后需同步改 PAGE 常量/四页 UUID 表**）：

1. `scripts/build/esp32c3-create-project.js`（bare headless 中调用 `createProject`）→ 随后 `lceda-pro open --path <新的 .eprj3> --headless true`；
2. `scripts/build/esp32c3-prepare-pages.js`：创建四页，最终页 UUID 见 §1；
3. 依次执行 `design/esp32c3-minimal/apply/<9 个簇>.js`：新版 `cluster_generator.py`/模板会自动对 `ncPins` 调 `sch_SourcePin.setNoConnect` 并回读；不再需要事后手工 `set-nc.js`（旧 `scripts/fix/set-nc.js` 仍可用于一般场景）；
4. `scripts/build/esp32c3-fix-name-attrs.js`：3 颗 10µF 的 `Name`→`={Value}`（C1/C2/C5）；
5. `scripts/build/esp32c3-polish-design.js`：J1 位号/值文字到 (150,305)/(150,110)；
6. `scripts/build/esp32c3-annotate-pages.js`：框/标题/说明与 P4 文字（已含 SW 内部短接 NC 说明）；
7. `scripts/build/esp32c3-finalize-titleblocks.js`：**全部写入完成后**固化标题栏策略（P1–P3 false、P4 true）；
8. 验收：`snapshot.js`、`wire-audit.js`、`wire-graph-audit.js`、`check-coincide.js`、`blind-check.py`、`round-accept.py --max-drc 0 --allow-net-diff 4`；再运行 `esp32c3-e41-probe.js` + `esp32c3_e41_audit.py`（新语义）；再 `render-region.js` + 可见窗口截图；**关闭重开**后重复 snapshot + 页面级标题栏探针 `esp32c3-reopen-pages-info.js`。

说明：`scripts/build/esp32c3-replace-c7-1uf.js` 是旧一次性过程脚本（L-076 C7 从 100nF 改 1µF），最终从零生成器直接选 CAP_1U，不再需要运行；其旧证据仍在 `evidence/replace-c7-1uf-result.json`。工具小件：`esp32c3_invoke.py`、`esp32c3_window_capture.py`、`esp32c3-zoom-page.js`。

## 5. 未验证与后续建议

本轮完成的是**原理图数据、EDA 行为与可读性/极性/NC 规则的实测验收**，不等于可制造签核：

- PCB 布局布线、射频/天线净空、参考平面、晶振/射频匹配、EMC/浪涌/ESD 实测尚未做。
- AMS1117-3.3 在 5V→3.3V、0.5A 时约 0.85W 热耗散；SOT-223 温升需在 PCB/热设计阶段核算。
- USB-C 输入未加 ESD/TVS、PTC 保险丝或 VBUS 防倒灌；D+/D− 22Ω 为常用取值，未做 USB 眼图。
- 未导出嘉立创 BOM、Gerber/坐标文件，也未逐项核验封装/3D/供应链；`bom.csv` 是工程 BOM，不是下单签核 BOM。
- 尚无样机测试（上电时序、EN RC 实测、USB 下载、射频、热像等）。
- 通用流水线：`examples/pipeline/ldo-led`、`examples/wiring/{simple,unroutable}.wiring-plan.json` 已在 L-079 随 `selection_to_wiring` 可读性修正一并重生成。

## 6. L-079 用户七项可读性反馈（2026-12-20，只登记未整改）

用户对 L-078 终态工程再次指出 7 项：C1/C2/C5 字号非默认；并排电容 GND 符号偏侧/折线（C1/C3、C2/C4、C5/C6）；U1 的 3V3 去耦电容应在左侧而非下方；LED_USER 标签压 LED2；SW1/SW2 应右（2/4）脚入网、左（1/3）脚 NC；同族开关布线应一致；EN 标签应同 IO9 放右侧。

- 证据：`review/l079-readability-findings.json`（离线规格机判 15 条：c12 3 / c21 3 / c22 7 / c33 2）、`review/l079-live-audit.json`（真实活页只读审计 20 条，含 6 条 `ATTR_FONT_NOT_DEFAULT` 与 3 条 `VALUE_TEXT_HIDDEN`）；脚本 `scripts/audit/esp32c3-l079-probe.js` + `esp32c3_l079_audit.py`。
- 本轮只改共享工具/规范（`scripts/lib/preflight.js` ⑯~㉑、`cluster_generator.py` 静态镜像 ⑯~⑲/㉑、`selection_to_wiring.py` 标签净空与同排电容前置、`cluster-apply.src.js`、模板/示例重生成、AGENTS 19/22、P88），**未改真实工程、未改 `scripts/build/gen_esp32c3_minimal.py`、clusters/expected-netmap**；全量 297 测试 OK。
- 整改登记 **E42 / B-21（未开始 · 不自动执行）**，等用户批准后按“离线规格 → 备份副本 → 重建 → 四页验收”执行。
