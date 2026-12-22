# ESP32-C3 Blue Pill-like PCB — G4a 布局证据（2026-12-20；v1 基线 + v2 E46 重排）

> 阶段：R4 / G4a（仅板框、机械轮廓、安装孔与 26 器件摆放；**不布线、不铺铜**）。  
> **状态：v1 是被 E46 判为不合格的几何/网表基线（仅历史证据）；当前候选为 G4a-v2，L-088 已按 v0.3 规范重排并通过实际回读 preflight（0 ERROR，仅 15 条 P-02 L4 WARN）**。见 §6。不是 DRC 0、不是制造签核。  
> 活动工程：`dad59a99…` / PCB1 `4945e25e…`；A 机用户 GUI 会话 `544655f2…`（V4.1.128）。

## 1. 写前保护与导入

- 写前整目录备份：[`design/backups/esp32c3-pre-pcb-g4a/`](../backups/esp32c3-pre-pcb-g4a/)（内层目录 `ESP32-C3 最小系统板 · 原理图`，9 文件）；清单 [`esp32c3-pre-pcb-g4a.manifest.json`](../backups/esp32c3-pre-pcb-g4a.manifest.json)，9/9 文件大小/哈希可核（`eprj3-intro.md` 被 EDA 读锁，备份哈希已存、长度一致）。
- 导入：`eda.pcb_Document.importChanges(undefined,true)` → `true`；`save()` → `true`；回读 26 器件/25 网络。见 [`01-import-result.json`](01-import-result.json)。
- 导入后器件落点几何：[`02-imported-geometry.json`](02-imported-geometry.json)；初始为 EDA 自动沿一条带排列，非最终布局。

## 2. R2 机械/天线方案（G4a 候选）

依据：Blue Pill 参考（[`bluepill-reference.md`](../pcb-research/bluepill-reference.md)）、ESP32-C3-WROOM-02 datasheet v1.7 p37 图 11-1 / p3 外形 18×20×3.2 mm、Espressif PCB Layout Design（天线优先伸出；否则两侧/前方 ≥15 mm + 切板；壳体各向 ≥15 mm）。

| 项目 | G4a 选择 |
|---|---|
| 板框 | **25.4 × 53.0 mm**，矩形；比经典 Blue Pill 宽 2.4 mm（为 18 mm 模组两侧留 2.95 mm 焊盘边距、C5/C6 去耦与 4 层布线）；长度参考 53 mm |
| 坐标口径 | 板左下 (0,0)，单位 mm；PCB 内部 mil；板边 Y 向上 |
| 叠层 | **4 层主版**：已调用 `setTheNumberOfCopperLayers(4)`，活动信号层 Top/Bottom/Inner1/Inner2；具体物理介质/铜厚叠层 **OPEN**（见 §4） |
| 模组 | U1 `ESP32-C3-WROOM-02-N4` 锚点 (12.7, 45.9) mm，rot=0；天线区朝板顶；**天线区 6 mm 过伸板外（y=53..59 mm）**；模块体 18×20 mm 覆盖 y=39..59 mm（板内 y=39..53、板外 y=53..59） |
| 天线/参考 | 天线区下方无基板（过伸）；全层/空气中 15 mm 净空在板外，不放置任何器件/走线/孔/铜；机械层画了 18×20 模组体与 18×6 天线区参考轮廓；壳体内 ≥15 mm 作为结构要求留下（OPEN） |
| 安装方式 | Blue Pill 经典板无专用孔、靠双排针插面包板；本板默认保留面包板安装，同时**增配** 4× M2.0 NPTH（孔径 2.2 mm）用于铜柱/外壳，属对 Blue Pill 的改进而非原貌 |
| 安装孔 | H1 (2.2,4.0)、H2 (23.2,4.0)、H3 (2.2,36.0)、H4 (23.2,36.0) mm；NPTH、无网络、无铜；孔边到板边 ≥1.1 mm；到铜焊盘最小约 0.93 mm（H3–J2.10） |
| USB-C | J1 位于底部短边中央 (12.7,3.65) mm，rot0；焊盘距下边 0.39 mm；连接器朝外/插拔方向为短边；具体外壳/3D 过伸以实物封装复核 |
| 长边排针 | J2 1×10 ← 左长边 (5.08,25.0) mm，rot90，pin1 在下；J3 1×8 → 右长边 (20.32,27.3) mm，rot90，pin1 在下；2.54 mm 节距；两排中心距 15.24 mm（Blue Pill 社区封装值；本项目作为候选/待实物或面包板复核） |
| 按键 | SW1 复位/EN (8.0,9.8)，SW2 BOOT/IO9 (16.6,9.8) rot180；均靠近 USB 端顶面，位于两侧排针内；有效焊盘朝内（用户可按） |
| LED | LED1=PWR (10.2,15.2) rot180；LED2=USER (10.2,18.4) rot0；均正面可见 |
| 其余 | R1/R2 CC 5.1k 在 J1 两侧；C5/C6 在 U1.1 左侧；R3/R4 22Ω 在 U1.13/14 右侧；U2/LDO 在中央 y=29 mm，C2/C4 在 VOUT 左、C1/C3 在输入右；详见 [`03-g4a-placement-plan.json`](03-g4a-placement-plan.json) |

> 说明：`pcb_Document` 绘制板框在 Board Outline 层(11)；模组体/天线区参考轮廓在 Mechanical 层(14)，不是铜/阻焊；未做铜皮/走线。

## 3. 实际落盘与回读

- 应用脚本：`scripts/build/esp32c3-pcb-g4a-apply.js`（幂等：4 层、板框、4 孔、机械轮廓、26 器件坐标/旋转；不改网表、不布线）。  
  - 首次执行在识别自由焊盘时误把组件焊盘计入 → `UNEXPECTED_FREE_PADS_111`，已修改为按 H1–H4 padNumber 识别；首轮已生效的 4 层/板框被复用，最终再执行 `ok:true`。未留下未知自由焊盘。  
  - 最终结果 [`04-g4a-apply-result.json`](04-g4a-apply-result.json)：`ok:true, saved:true, componentCount:26, outlineCount:1, mechanicalCount:2, freePadCount:4, readbackMismatches:0`。
- 回读几何 [`05-placed-geometry.json`](05-placed-geometry.json)：26 器件全部在顶层，111 个组件焊盘；坐标/旋转与计划一致（0 mismatch）。
- 图层/板框/孔 [`06-outline-layer-probe.json`](06-outline-layer-probe.json)：信号层 `Top Layer / Bottom Layer / Inner1 / Inner2`；Board Outline 层 1 条矩形（source `R,0,2086.6142,1000,2086.6142,0,0` mil = 25.4×53 mm）；4 个 NPTH `H1–H4`，`metallization:false`、层 12、无 net、圆孔 86.6142 mil = 2.2 mm。
- 板卡源文件真实更新：`…\pcb\PCB1.epcb2` 从 312 B → **513,741 B**（mtime 2026-12-20 21:55:03；含机械参考轮廓后的最终保存）。
- 真实 GUI 截图：[`13-g4a-gui.png`](13-g4a-gui.png)，EDA 窗口裁剪 [`14-g4a-eda-crop.png`](14-g4a-eda-crop.png)；可见天线 `ANTENNA` 区在板框上方过伸、四角/侧边孔位、排针与 26 器件。截图仅 G4a 候选，丝印/位号尚未整理。

## 4. 电气/几何检查与边界

| 检查 | 结果 | 判读 |
|---|---|---|
| PCB 网表 vs expected | **25 网 / 97 连接 / 26 器件；逐键 diff=0**（[`12-pcb-netmap.json`](12-pcb-netmap.json)） | 导入/摆放未改变网表；NC 未入网（PCB 网表按 net 汇总） |
| 自定义焊盘间距审计（回读坐标） | 111 个组件焊盘；不同器件任意焊盘 AABB 间距 **最小 0.177 mm**（C2.1 +3V3 vs C4.2 GND，均在左 lane 纵向排布，仍 >0.15 mm）；无 <0.15 mm 对 | 仅 G4a 几何预检；不等于最终走线/铜间距 DRC |
| 焊盘到板边 | 最小 **0.385 mm**（J1 底部焊盘） | 高于当前预设约 0.30 mm；最终以目标板厂规则 |
| 安装孔到焊盘 | 最小 **0.93 mm**（H3 到 J2.10）、其余 ≥1.0 mm | NPTH 无铜/无网络；孔边到板边 ≥1.1 mm |
| 原生 DRC（放置后） | **105 个 Connection Error，全部同类型“未连接”**；无其他类型（[`11-drc-after-placement.json`](11-drc-after-placement.json)）。105 = 111 个组件焊盘 − 6 个 NC，说明所有非 NC 焊盘都还没铜互连 | **因为尚未布线**；G4a 不是 PASS。G4b 布线/铺铜后才做最终 DRC 0 验收 |
| 叠层 | 4 层活动图元层已启用；**刚改层数后 `getStackup()` 仍返回旧 2 层模板（stale）**；保存→关闭→重新打开 PCB 后，`getStackup()` 返回 4 层默认数据：总 66.680465 mil ≈ **1.694 mm**（Top/Inner1/Inner2/Bottom 各约 1.378~1.379 mil ≈0.035 mm；Dielectric1 FR4 59.449 mil≈1.510 mm；Dielectric2/3 PP 各 0.4653 mil≈0.0118 mm）。见 [`15-reopen-stackup-probe.json`](15-reopen-stackup-probe.json)。alpha 叠层配置函数仍为 stub | **OPEN**：4 层图元与实际 4 层默认叠层已可回读，但该默认总厚≈1.694 mm、介质组合不符合我们候选 1.6 mm/板厂标准叠层；仍须在 EDA GUI/板厂选定四层物理叠层与阻抗叠层并回读。未编造/未签核具体板厂参数 |
| 丝印/使用标识 | 尚未排版；当前显示的是导入的位号/值（部分与焊盘/彼此重叠） | G4b 清理并实现 [`pcb-design-brief.md`](../esp32c3-minimal/pcb-design-brief.md) §9；当前截图不用于丝印验收 |
| 2 层派生版 | 未开始 | 4L 主版 G4a 确认后再派生；同源网表/BOM，独立 DRC/DFM/验收 |
| 其他 | 未布线、未铺铜、未做 keepout 铜区、未 3D/DFM、未导出 Gerber、未打样/上电 | 全部 OPEN |

## 5. 下一步（v1 时的记录；已由 §6 v2 取代）

1. 审阅本 G4a 候选：板框 25.4×53 mm、天线 6 mm 过伸、4×M2 孔、双排针/按键/LED/接口位置；如有结构/外观偏好，现在改布局比布线后改便宜。
2. 若确认：先补/核四层物理叠层与板厂阻抗叠层，然后进入 G4b（USB→电源→去耦/接地→低速线，铺铜/丝印/DRC）；2 层版随后派生。
3. 当前 **不是** DRC 0/Gerber/制造签核，也没有写任何走线、铜皮或额外器件。

---

## 6. E46 / L-088：规范 v0.3 落地、G4a-v1 违规与 G4a-v2 重排（当前状态）

### 6.1 规则/preflight 落地

- 规范：[`docs/pcb-placement-rules.md`](../../docs/pcb-placement-rules.md) 标题/元数据已同步 **v0.3**；C-01~C-04 关闭；实际实现见 §4.7。
- 外部规则：`rules/pcb-placement-rules.yaml`（canonical version 3）+ `rules/pcb-placement-rules.json`（由 `scripts/lib/pcb_rules_to_json.py` 生成）；含 L0–L4 优先级、waiver 分权、3 条冲突策略、6 条规则。
- spec/schema：`schemas/pcb-placement-spec.schema.json`；`placement-spec-v1.json` / `placement-spec-v2.json`（26 器件/8 簇/4 交互件/17 邻近关系；C-01 面包板 required=true、15.24±0.20；C-04 两侧 names/1.0mm）。
- 断言：`scripts/lib/pcb-preflight.js`（纯函数；L0 + P-01/P-01b/P-02/P-03(2D)/P-04/P-05 + `resolveConflicts` + waiver 权限）；测试 `scripts/lib/pcb-preflight.test.cjs`、`tests/test_pcb_placement_rules.py`。
- 几何快照：`geometry-snapshot-v1.json`（v1 实际）；`geometry-snapshot-v2-planned.json`（由 `scripts/lib/pcb_plan_snapshot.py` 生成）；`geometry-snapshot-v2-actual.json`（v2 实际回读，26 件/111 焊盘/0 可见文字/0 独立丝印串）。
- EDA apply：`scripts/build/esp32c3-pcb-g4a-v2-apply.js`（由 `gen_esp32c3_pcb_g4a_v2_apply.py` 内联 spec/计划 snapshot/rules/preflight；**先断言后写盘**）；写前整工程备份 `design/backups/esp32c3-pre-pcb-g4a-v2/`（9 文件，SHA-256 manifest）。

### 6.2 G4a-v1 判定（preflight-v1.json）

- `ok:false, errors:16`：**P-04 7 项 L1**（C2/C4→U2.2 VOUT 6.514/7.334；C7/R7→U1.2 EN 28.654/28.517；R10→U1.8 IO9 18.619；R8→U1.7 IO8 18.398；R9→U1.16 IO2 25.823 mm）+ **P-05 9 项 L3**（8 个压焊盘 +1 个 U1 位号出板）。
- P-02 14 条 WARN（含 reset_boot 半径 9.192mm>8、ldo↔headers 4.732mm 等）；P-03 3 条 WARN（SW2 8.8mm、LED1/LED2 10.2mm>8.467）；P-01b PASS 15.24mm；P-01 PASS（4.23/4.33mm≥1.70）；decisions 3 条。v1 不再算布局合格。

### 6.3 G4a-v2 重排（当前布局）

| 位置 | 变更（坐标 mm，PCB y 向上） |
|---|---|
| U1 左侧近脚 | C6 `(1.5,51.5) rot180`（pin1 +3V3 朝右靠 U1.1）；C5 `(1.5,48.9) rot270`（+3V3 上端）；C7 `(1.5,46.3) rot180`（EN pin1 朝右）；R7 `(1.5,44.9) rot0`（EN pin2 朝右）；R8 `(1.5,41.6) rot0`；R10 `(1.5,39.9) rot0` |
| U2 右侧 | C1 `(17.9,35.4) rot270`（+5V 上）、C2 `(17.9,27.8) rot270`（+3V3 上）、C3 `(18.2,33.0) rot0`（+5V 左近 U2.3）、C4 `(18.2,30.5) rot0`（+3V3 左近 U2.2）；U2 保持 `(12.7,29.0)` |
| U1 右侧 | R4/R3 保持 `(23.75,43.8/46.7) rot90`；R9 改 `(23.9,49.6) rot180`（IO2 pin2 朝左近 U1.16） |
| LED/按键 | LED1 `(7.6,15.2) rot0`、LED2 `(7.6,18.4) rot0`；R5/R6 `(10.2,15.2/18.4) rot180`（同网 pin2 朝左邻 LED）；SW1 保持 `(8.0,9.8) rot0`；SW2 改 `(17.0,9.8) rot180`（距右边 8.4mm） |
| 不变 | 板框 25.4×53、U1 `(12.7,45.9)`、J1 `(12.7,3.65)`、J2 `(5.08,25.0) rot90`、J3 `(20.32,27.3) rot90`（排距 **15.24mm**，C-01 保持）、R1/R2、4×M2 NPTH、Mechanical 轮廓、4 层图元 |
| 丝印 | 所有导入的 26 个可见 Designator 已隐藏（valueVisible=false）；当前 0 个可见文本/独立丝印串；**真实板名/脚名/按键/LED/警告丝印仍是 G4b**。P-05 因此是“无可见文字”的空通过 + 渲染目检仍待补，不是丝印已完成 |

### 6.4 G4a-v2 实际验收

- **preflight**：[`preflight-v2-actual.json`](preflight-v2-actual.json) → `ok:true, errors:0, warnings:15`（全部 P-02 L4：2 簇半径 +13 簇间距，不阻断；`waived:0`），`infos:10`，`decisions:3`；L0 机械 0 错误；P-01b 15.24mm PASS；P-01 PASS；P-03 4 交互件均 ≤8.467mm，无走廊阻挡；P-05 `P05_NO_VISIBLE_TEXT`；17 个 P-04 全过（见 `docs/pcb-placement-rules.md` §4.7 实测值）。
- **实际几何审计**：[`22-v2-geometry-audit.json`](22-v2-geometry-audit.json)：111 焊盘，不同器件焊盘最小外缘间距 **0.182mm**（C4.1 +3V3 vs U2.3 +5V）；最小焊盘到板边 **0.343mm**（R7.1）；孔净距 H1 2.596 / H2 2.596 / H3 1.759 / H4 1.761mm；焊盘重叠 0 对、<0.15mm 对 0；均通过当前筛查阈值（0.15/0.30/0.9mm，不是板厂 DFM 签核）。
- **网表**：[`20-pcb-netmap-v2.json`](20-pcb-netmap-v2.json) 25 网/97 连接/26 件，与 E42 expected **逐键 diff=0**。
- **DRC**：[`21-drc-after-v2.json`](21-drc-after-v2.json) 原生严格 DRC 仅 **105 个 Connection Error**（=111 焊盘−6 NC），无其他 errorType；**未布线，不是 DRC 0**。
- **apply 回读**：[`19-g4a-v2-apply-result.json`](19-g4a-v2-apply-result.json) `ok:true, stage:done, wrote:true, saved:true, preflight.ok:true, preflight.errors:0, mismatches:0, visibleAttrCount:0, stringCount:0, componentCount:26, outline:1, mech:2, holes:4`；源文件 513,780 B（2026-12-21 00:06:25）。
- **真实截图**：[`23-g4a-v2-gui.png`](23-g4a-v2-gui.png)（2560×1440）、[`24-g4a-v2-eda-crop.png`](24-g4a-v2-eda-crop.png)（板卡裁剪）。目检：天线区仍过伸板外；C5-C7/R7-R10 在 U1 左侧；C1-C4 在 U2 右侧；LED/按钮在左下；右侧 R3/R4/R9；无位号重叠；飞线保留。
- **测试**：`node scripts/lib/pcb-preflight.test.cjs` PASS；`python -m unittest tests.test_pcb_placement_rules -v` PASS。

### 6.5 仍未做（保持边界）

- **G4b**：未布线、未铺铜、未添加任何真实使用丝印/脚名/板名/警告；需先按 E45 处理四层物理叠层（当前默认≈1.694mm）与板厂规则/阻抗，才能进入布线；本轮不自动做。
- **E45/B-23**：四层图元/默认叠层可读，但默认总厚≈1.694mm 非 1.6mm 候选/非板厂签核；G4b/制板前必须配置并回读。此轮未改叠层。
- **2 层派生版**：未开始；G5/G6 验证、DFM/Gerber/打样/测试均未开始。


---

## 7. L-092：放置密度优先级（P-06）与 G4a-v3 重排实际验收（当前状态）

**用户追加**：重排芯片两端电容电阻（可移到排针中间）；新增“元件/丝印在板上密度相对均匀”的放置优先级，元件摆放优先于丝印摆放，但丝印没空间时元件位置需调整；与前有优先级冲突需权衡。

- **规则更新**：`rules/pcb-placement-rules.yaml` 的 `priority_order` 加 **L2b_placement_density**（位于 L2_usability 与 L3_readability 之间）；新增 `P-06`（WARN/优化目标/status L-092_user_priority，含元件密度优先、丝印可行性否决 P-05b、不得牺牲 P-04/P-01b 的裁决）。`rules/pcb-placement-rules.json` 已重生成。
- **实际改动**（`placement-spec-v3.json`；写前备份 `design/backups/esp32c3-pre-pcb-g4a-v3/` 9文件哈希；未改封装库/未布线）：U1→`(13.26,45.875) rot0`；C1→`(12.80,33.585) rot180` 中部U2上方；C2→`(15.70,24.417) rot180` 中部U2下方；C3→`(17.93,33.24) rot90`、C4→`(17.93,30.0) rot90`（U2右侧竖放）；左侧 C6 `(1.49,52.245,180)`、C5 `(1.50,49.218,270)`、C7 `(1.50,46.191,180)`、R7 `(1.89,44.465,0)`、R8 `(1.60,41.6,0)`、R10 `(1.60,39.9,0)`；LED1 `(8.20,15.2,0)`、R5 `(11.34,15.2,180)`、LED2 `(8.46,18.4,0)`、R6 `(11.73,18.4,180)`、SW1 `(10.20,9.8,0)`、SW2 `(17.60,9.8,180)`；R3 `(23.95,46.65,90)`、R4 `(23.95,43.57,90)`、R9 改竖向 `(24.20,49.73,270)`；J2/J3 未变（15.24mm）、J1/U2/R1/R2 未变；26可见位号继续隐藏，0独立丝印串。
- **密度权衡**：右侧 x≈17.5–18.5 的电容竖列由4个（C1–C4）降为2个（C3/C4）；C1/C2移到排针中间中部，右侧与中部更均衡。左侧6个仍被 P-04 的 U1.1/1.2/1.7/1.8 紧耦合约束，密度偏好让位 L1。
- **实际验收**：`31-g4a-v3-apply-result.json` `ok:true,saved:true,preflight.ok:true,errors:0,warnings:18,mismatches:0,visibleAttrCount:0,stringCount:0`；源文件513,793B（2026-12-21 13:21:01）。
  - `34-preflight-v3-actual.json`（E46原preflight）：`ok:true, errors:0, warnings:18`（P-02 16 + P-03 SW1边距9.8及SW1走廊被J1阻挡2条WARN）；P-04 17/17通过。
  - `33-interface-clearance-v3.json`（P-05b 方向性试算实际回读，0.15/0.20）：**ERROR 0**，WARN 12（silk-silk10 + silk-pad2，均0.1501–0.174mm），绿区313对；v2的23个ERROR清零。
  - `36-v3-geometry-audit.json`：26件/111焊盘；重叠0、<0.15对0；最小不同器件焊盘间距 **0.399mm**（SW1.2/SW2.4）；最小焊盘板边 **0.305mm**（C6.1顶边）；孔净距 H1/H2 2.596、H3 1.759、H4 1.761mm。C6封装丝印顶端约越板顶0.082mm/C6-C7左边约0.03mm，属库丝印，未改封装，板厂可裁切。
  - `35-pcb-netmap-v3.json`：25网/97连接/26件 vs expected 逐键diff=0。
  - `37-drc-after-v3.json`：原生严格DRC仅105个Connection Error，无Clearance/Safe Spacing；未布线，不是DRC0（曾因C6顶焊盘0.28<0.30出2条Board Outline Clearance Error，整体下移0.025后消除）。
  - 截图 `38-g4a-v3-gui.png`、`39-g4a-v3-eda-crop.png`。
- **边界**：P-05b仍为试算审计（尚未接入pcb-preflight.js），G4b布线/铺铜/真实使用丝印未开始；E45四层物理叠层仍OPEN；2层派生/G5/G6未开始。


---

## 8. L-094 / A-plan：主件对称 + 两孔 + LED 分列 USB 两侧 + 项目内被动器件丝印裁剪 → G4a-v4 实际验收

**用户指令**：按推荐 A 方案做；读第二个参考 skill `C:\Users\liunian\Downloads\pcb-layout-review`；做完后对比实际与期望差异。

- **参考 pcb-layout-review 已读**：`SKILL.md` 强调先列机械边界、两种有实际差别的试摆、保留锁定板框/接口/层数，截图只支持可见区域；`references/design.md` 的优先顺序为“板框/安装孔、外壳开孔 → 连接器/固定模块 → 功率回路与核心器件 → 普通外围和丝印”，机械验收先筛 bbox 再按 Z 高度、缺3D模型需注明；`references/lceda.md` 要求修改前保留原档/记录原始DRC、按对象ID和几何核验而非文件哈希、不通过清空错误/隐藏网络/放宽规则声称解决。与本板对照：本轮保留板框/接口/层数，按结构→主件→去耦→普通外围排序；未做3D/Z高度核验。
- **A 方案两项落地**：
  1. **项目内裁剪被动器件封装丝印副本**（不是改嘉立创系统库）。通过 `lib_Footprint.openInEditor` → `sys_FileManager.getDocumentSource` → `lib_Footprint.updateDocumentSource`，将工程库内 `C0603(dace…)/C0805(7832…)/R0603(d6bf…)` 的 Top Silkscreen(layerId3) POLY 由完整外框（10/10/6 段）裁剪为**一个约0.2mm中心短线**（width6mil path[-4,0,'L',4,0]）；焊盘/其他层不变。脚本 `scripts/build/esp32c3-pcb-g4a-v4-footprint-trim.js`。实际 silk 段数 570→261；被动器件自身仅中心 tick，LED/按键/J1/J2/J3/U1/U2 丝印保留。**主观差异：这比“只缩短伸出段”更激进，被动器件没有完整外框/位号；G4b需按PL-22补回最小可读丝印并复核0.30/0.50参考目标。**
  2. **G4a-v4 对称布局/机械**（`placement-spec-v4.json`；apply `scripts/build/esp32c3-pcb-g4a-v4-apply.js`，生成器 `gen_esp32c3_pcb_g4a_v4_apply.py`）：U1 `(12.70,45.90,0)`；J1 `(12.70,3.65,0)`；J2 `(5.08,25.665,90)`、J3 `(20.32,25.665,90)`（x关于12.7对称，排距15.24，两排纵向中心对齐）；SW1 `(9.00,9.80,0)`、SW2 `(16.40,9.80,180)`（关于12.7对称，d=3.7）；LED1 `(3.515,6.85,180)`、LED2 `(21.885,6.85,0)`（配对x和25.4，分列USB两侧）；R5 `(1.25,7.60,270)`、R6 `(24.15,7.60,270)`（对称，移至LED外侧）；R1/R2保持 `(6.3/19.1,4.4,90)`；U2 `(12.7,29.0,0)`、C1 `(12.8,33.585,180)`、C2 `(15.7,24.417,180)`、C3 `(17.93,33.24,90)`、C4 `(17.93,30.0,90)` 维持；R3/R4 `(23.95,46.65/43.57,90)`、R9 `(24.2,49.73,270)`；左侧 C6 `(1.49,52.22,180)`、C5 `(1.5,49.2,270)`、C7 `(1.46,46.7,180)`、R7 `(1.46,45.0,0)`、R8 `(1.46,42.0,0)`、R10 `(1.46,40.2,0)`。
  3. **孔位**：删除 H3/H4；H1/H2 保留 M2.0 NPTH Ø2.2mm，移动到 `(3.0,3.0)` / `(22.4,3.0) mm`（距左右板框3mm、距下板框3mm）；实际回读 H1(2.9997,2.9997)、H2(22.4003,2.9997)、直径2.2、metallization=false、无网络。top端不再有安装孔。
- **写前备份**：`design/backups/esp32c3-pre-pcb-g4a-v4/`（9文件SHA-256）+manifest；写前源文件513,793B（v3）。
- **实际回读验收**：apply `43-g4a-v4-apply-result.json` → `ok:true,saved:true,preflight:errors0,warnings22,mismatches0,visibleAttrCount0,stringCount0,components26,outline1,mech2,holes2`；源文件 **514,015 B**（2026-12-21 18:29:34）。
  - 原 E46 preflight：`46-preflight-v4-actual.json` → `ok:true, errors:0, warnings:22` = P02簇警告18（4 spread+14 gap）+ **P03 4条**（SW1/ SW2 edge9.0>8.467 WARN；SW1走廊被LED1/R5阻挡、SW2走廊被LED2/R6阻挡 WARN）；`waived:0,decisions:3`；**P-04 原阈值17/17全过**（C6→U1.1 0.361/2、C5→U1.1 0.910/5、C7→EN2.778/5、R7→EN4.480/5、R10→IO9 .427/5、R8→IO8 .334/5、R9→IO2 1.348/5、C3→U2.3 .656/2、C4→U2.2 .611/2、C2→U2.2 3.358/5、R3/R4 1.236/1.096/3、R1/R2 4.794/4.317/5、R5/R6 0.713/3mm）。
  - P-05b 方向性试算（0.15/0.20）：`44-footprint-silk-v4.json` + `45-interface-clearance-v4.json` → **ERROR0；WARN1**（仅 J2 top silk ↔ U1 bottom silk 0.1541mm）；**绿区324对**。v3的12个WARN也基本清零；被动器件无外框后不再产生 silk-silk。
  - 实际几何：`47-v4-geometry-audit.json`：26件/111焊盘；重叠0、<0.15对0；最小不同器件焊盘间距 **0.334mm**（R7.2 vs U1.5）；最小焊盘到板边 **0.302mm**（R10.1）；孔到最近焊盘 H1 1.804mm(R1.1)、H2 1.804mm(R2.1)。均通过DRC板边≥0.30。
  - 网表：`48-pcb-netmap-v4.json` 25网/97连接/26件 vs expected **逐键diff=0**。
  - 严格DRC：`49-drc-after-v4.json` 仅 **105个Connection Error**，无Clearance/Safe Spacing；未布线，不是DRC0。
  - 真实GUI：`50-g4a-v4-gui.png`、`51-g4a-v4-board-crop.png`：可见U1居中、J2/J3左右对称且纵向中心对齐、SW1/SW2对称、LED分列USB左右、H1/H2底两角、H3/H4消失；被动器件仅小中心tick；U2旁电容/左侧被动仍因P-04靠近芯片，视觉密度较v3更均衡但非完全散布。
- **与“实际希望”的差异（需下一步排查/完善）**：① 被动器件外框被剪至仅中心tick，缺失完整丝印框/位号/极性——需G4b按PL-22补回并重新评估0.30/0.50mm参考间距；② SW1/SW2对称后偏内、且LED/R5/R6占可达带，产生4条P-03 WARN；③ 主件对称完成，但C5在左侧、C1-C4围U2仍是P-04强邻近，非完全均匀铺开；④ U1/J2/J3均大幅贴近（J2↔U1 0.1541mm接近底线），后续若丝印框加回/阈值提高需再调；⑤ 仅2个底孔（去除H3/H4后顶部无固定孔），机械稳定性/铜柱支撑需用户确认；⑥ 无3D/高度/壳体验证；⑦ 未布线/铺铜/真实丝印、E45叠层、2L派生/G5/G6仍OPEN。


---

## 9. L-099 修复收尾：G4a-v5（9+9 排针 / 50→49.8 mm 板高 / 方向性丝印全绿）

- **排针**：原理图删除旧 J2(10P)/J3(8P) 与 18 根旧导线，新建两个 `PZ254V-11-09P` 并重接 18 根网络导线；`sch_Drc.check` 返回 `[]`（0 错）。PCB 通过 `pcb_Document.importChanges(undefined,true)` 同步为 `HDR-TH_9P-P2.54-V-M`（`d7fa6fb3f0571851`），最终对称放置 J2 `(5.08,23.89,90)`、J3 `(20.32,23.89,90)`（较初版 24.09 下移0.20mm 以让开丝印）。功能脚位：J2 pin1→9=`+5V,+3V3,GND,EN,IO0,IO1,IO2,IO3,IO4`；J3=`GND,IO5,IO6,IO7,IO8,IO9,IO10,RXD,TXD`。
- **板框与机械**：板框实际回读 `["R",0,1960.6299,1000,1960.6299,0,0]` = **25.4×49.8mm**（缩短3.2mm）；U1 `(12.7,42.7)`；左侧 C6 49.02/C5 46.0/C7 43.5/R7 41.8/R8 38.8/R10 37.0；右侧 R3 43.45/R4 40.37/R9 46.53；两条机械参考轮廓（模组体/天线区）同步下移3.2mm（y顶55.8mm），天线保持6mm过伸；H1/H2 保持 (3,3)/(22.4,3) Ø2.2 NPTH 两孔。
- **为什么板框一度没生效**：`modify({polygon:["R",...]})` 传裸数组会静默 no-op；必须用 `eda.pcb_MathPolygon.createPolygon([...])` 构造 `IPCB_Polygon`，再用 `pcb_PrimitivePolyline.modify` 并回读 `getSource()`。
- **探针修正**：`pcb-snapshot-probe.js` 修正 `ELLIPSE/OVAL` 混合单位（width_mm,height_mil）与 pin.rotation；9P 排针圆焊盘现在是正确 1.7mm 宽。旧 v2–v4 证据保留但当时椭圆宽被低估，v5 起重新验收。
- **实际验收**：`geometry-snapshot-v5-actual.json` 26 件/111 焊盘/2 孔/0 文本/0 字符串；`62-preflight-v5-actual.json` `ok:true, errors:0, warnings:22`（P-02 18+P-03 4）；P-04 17/17 通过；`61-interface-clearance-v5.json` **ERROR0/WARN0/绿325**；`64-v5-geometry-audit.json` 重叠0、<0.15对0、最小异器件焊盘间距0.334mm、最小板边0.302mm、孔净距1.778mm；`63/65` PCB/原理图网表与 `expected-netmap-v5.json` 三方逐键 diff0（25网/97连接）；`66-drc-after-v5.json` 仅105未连接、无Clearance/Safe Spacing；`67-sch-drc-v5.json` 原理图 DRC 0；`68/69` 截图。
- **边界**：未布线/铺铜，G4b/E45/四层物理叠层/2L派生/G5/G6 仍 OPEN；P-03 四条按钮可达 WARN 如旧；源文件 `PCB1.epcb2` 481,249B（2026-12-21 20:02:30）。


---

## 10. L-100 G4b 布线启动：Tier1 USB/CC 六网已布（Top/Bottom 手工布线，DRC 无间距错误）

- **参考 skill 结论**：`lceda-layout-skill` RT-03 顺序“时钟/差分/模拟→一般信号→电源→地（GND按CU-13铺铜+就近地孔，不按信号拉线）”；RT-04 四层板内层不走普通信号；RT-11 禁直角/锐角/非45°斜线；RT-16/17 禁via-in-pad；RT-33 小封装阻容腹下禁穿线/过孔压本体；CU-13 GND先铺铜+就近地孔；PW-01电源铺铜/加宽。`pcb-layout-review`：先列机械/供电/接口/层数，修改前留原档与原始DRC；USB D+/D-按物理层规划、核查正反插扇出/参考平面/叠层阻抗；DRC零错误只说明已启用规则通过。ESP32-C3原生USB为FS，不套USB2 HS 90Ω表；仍应短/对称/等长。
- **写前备份**：`design/backups/esp32c3-pre-pcb-g4b-routing/`（9文件SHA-256）+manifest；写前源481,249B。
- **实际布线**（`scripts/build/esp32c3-pcb-g4b-route-usb.js`；`70-g4b-usb-route-result.json`）：32条0.20mm直线段+6个Ø0.5/孔0.3mm过孔，保存成功。Tier1六网：`USB_DP_IN`（J1.A6/B6→Top→via13.449,7.1→Bottom x22.5→via24.8,42.697→R3.1；50.766mm）、`USB_DM_IN`（J1.B7/A7→Top→via11.951,7.1→Bottom绕H2→Top y4.4→via23.376,9.2→Bottom x23.376→via24.8,39.616→R4.1；58.728mm）、`USB_DP`（R3.2→Top x22.8→U1.14；4.004mm）、`USB_DM`（R4.2→Top x22.8→U1.13；2.578mm）、`CC1`（J1.A5→Top x11.45→y2.9→R1.1；9.012mm）、`CC2`（J1.B5→Top x14.45→y2.9→R2.1；8.512mm）。
- **DRC 迭代**：首次3 Clearance+4 Via Size（via0.45/0.25<规则0.5/0.3；DM_IN与DP_IN在(22.0,7.1)交叉；DM_IN底走线碰J1_2 GND TH pad）；改via0.5/0.3、DM_IN绕行后剩1 SMD Pad-Via（via23.376,8.0距R6.1 0.092<0.152）；上移via到y9.2后USB四网DRC仅Connection Error；追加CC1/CC2初版底走线与DM_IN交叉/距via0.151<0.152，改CC1/CC2全程Top独立走线后 **`71-g4b-drc-after-usb.json`：仅Connection Error 91 / No Connection 91，Clearance Error 0、Safe Spacing 0、Physical Error 0**（未连接错误105→91，已布6网14个焊盘不再报未连）。
- **边界/待办**：仅完成Tier1 USB/CC六网；其余19网（+5V/+3V3/EN/IO0-IO10/RXD/TXD/LED_PWR/LED_USER/GND）未布；未铺铜；USB输入对长度差约8mm、输出对差约1.43mm，尚未等长/阻抗/回流/热/3D验证；当前4层均SIGNAL、E45物理叠层仍OPEN（参考skill建议L2地/L3电源，需先确认叠层/层类型）；DRC仍有91未连接，不是DRC0。计划 `74-g4b-routing-plan.json`；截图 `72/73`（局部USB走线）。


### L-101 补记（G4b Tier1 整改最终态）

- 最终Tier1：**55直线段+40段90°圆弧+6过孔**；`USB_DM`改为R4.2→U1.13纯水平直线（R4上移0.078mm至y40.448）；USB差分对2组（USB_IN_DIFF、USB_OUT_DIFF）；长度USB_DP_IN58.120/USB_DM_IN57.948mm（差0.172≤0.254）、USB_DP3.746/USB_DM3.746mm、CC1 8.798/CC2 8.298mm；`77-g4b-drc-after-arcs.json`仅Connection Error91、无Clearance/Safe Spacing/Physical/Differential Pair Error；`62-preflight-v5-actual.json`仍ok/0err/22warn；`64-v5-geometry-audit.json`仍0重叠/最小间距0.334/边0.302/孔1.778；`79-g4b-routing-final-summary.json`为最终摘要；截图`80/81`。其余Tier2-4未布/未铺铜。


### L-102 补记（焊盘中心对齐实际落盘）

- 实际对齐：R8→(1.46,39.7)、R10→(1.46,38.199)、R9→(24.201,46.454)、C4→(17.93,29.7)、C6→(1.49,48.7)、C7→(1.513,43.5)、R5/R6→(1.25/24.15,7.604)；验证中心精确对齐：R8.2↔U1.7、R10.2↔U1.8、R9.2↔U1.16、C4.1↔U2.2、C6.1↔U1.1、C7.1↔R7.2（竖直）、R5.2↔LED1.2、R6.2↔LED2.1，以及R4.2↔U1.13。`82-g4b-align-components.json`；preflight仍0err/22warn，几何审计0重叠/<0.15对0/最小间距0.334/边0.302/孔1.778，DRC仅91未连接且无间距/物理/差分对错误；测试16/16 PASS。经验见 lceda-playbook P100。


---

## 11. 当前 PCB 记录与待办（2026-12-22 L-111 同步；v0.6 实际状态）

- **当前口径**：原理图 31 器件/25 网/107 连接、sch_Drc 0；PCB 31 器件/121 焊盘；76 直线+48 圆弧+7 过孔；D2–D6 五只 PESD5V0S1BL ESD 当前在 **Bottom**（D2 9.55,6.9；D3 15.5,5.8；D4 15.325,1.0；D5 10.2,1.8；D6 16.0,4.0）；DRC 仅 95 未连接，无 Clearance/Safe Spacing/Physical/Differential Pair Error；preflight ok/0err/25warn；几何最小同层间距 0.216mm；测试 16/16 PASS。
- **用户确认**：当前只允许 **Top 单面**放置元件；D2–D6 在 Bottom 是待纠正偏差，必须移到 Top 并重新布线。
- **保护待办**：PTC 自恢复保险丝、VBUS 防倒灌/防外供阻断、USB 对地小电容预留尚未加入；按 R-07 必须先在原理图一次补齐、完整验收后单次导入 PCB，不得再分批导入。
- **流程待办**：按 R-06，原理图从冻结态修改后必须重开状态并重跑完整原理图验收流程；按 R-08 单/双面开关必须在 PCB 开始前记录（本次已记录 Top-only）。
- **其余 PCB 待办**：排针中间区域整体重排（U2/C1–C4 等）尚未执行；Tier2–4 布线（+5V/+3V3/EN/IO0–IO10/RXD/TXD/LED/GND）未完成；GND 铺铜/地孔、E45 四层物理叠层仍 OPEN；最终 DRC 0 未达成，不能打样。
- **证据/规范**：`design/pcb-g4a/79-g4b-routing-final-summary.json`、`94-g4b-drc-after-cc-esd.json`、`95-sch-acceptance-after-esd.json`、`62-preflight-v5-actual.json`、`64-v5-geometry-audit.json`、`rules/pcb-routing-rules.yaml`、`docs/pcb-placement-rules.md` §13、`docs/execution-plan.md` §31、`docs/pending-flows.md` B-25。

## 12. L-116 当前布局态（2026-12-22；覆盖前文布线数字）
- 用户纠正本轮只做原理图+摆放，未授权布线。所有超范围布线/过孔/铺铜/新增板级丝印已删；当前36器件全Top、0走线/0过孔/0铺铜/0板级文字、四层未布线 SIGNAL。
- 布局与证据见 `docs/pcb-placement-rules.md` §14、`design/pcb-g4a/placement-spec-v6-layout.json`、`design/esp32c3-pcb-final/layout-final*.json`：按键旋转移入两针中间、D2–D6下移换位、F1/D7/U2等丝印冲突清零、板高49.8→46.8mm。
- 原生DRC仅125条未布线Connection Error，不是DRC0；布线与铺铜等待用户重新授权，先补层计划和直角机判。

