# UNO R3 多图页 · v5 布局报告（明细表隐藏并集中到 P4「项目明细表」）

日期：2026-12-18
工程：Arduino UNO R3 最小系统板 · 原理图（`50890104b60a4ad58b9ec7504028c606`，Schematic1 `eb8c348139fa9967`）

## 1. 本轮规范（用户要求）

1. 每张图纸（电路图页）的明细表（标题栏）一律隐藏；
2. 单独分配一张图页承载明细表（P4「项目明细表」）；
3. 按之前的三条要求重新调整：优化元件簇位置、扩大框铺满图页、保持图页名。

## 2. 做法

- **隐藏明细表**：逐页 `activateDocument` → `modifySchematicPageTitleBlock(false)` → `save()`；回读 `getSchematicPageInfo().showTitleBlock`。
  - P1 / P2 原为 `true`，改后 `false`；P3 原状态不一致（`showTitleBlock=false` 但画面仍画表、图框符号为 `Sheet-Symbol_A4`），再次调用 `false` + `save()` 后表消失。
  - 隐藏后红色 A4 图框仍在，明细表表格不再绘制。
- **新建专用页 P4**：`createSchematicPage(eb8c348139fa9967)` → `0fd386047b36706a`（默认名 `P1`）；关闭其标签页后 `modifySchematicPageName(..., '项目明细表')` 成功；`showTitleBlock=true`；补页眉/说明两条文本并保存。
- **布局 v5**：新增生成器 `scripts/build/uno_mp_layout_v5.py`（由 v4 派生）：
  - 删除标题栏硬避让区 `KEEP`（置 `None`），版心统一 `[20,20]-[1150,760]`（A4 1170×825）；
  - 簇内相对排布沿用 v2（已验收），整簇平移到所属框中心并落 10 栅格；
  - 显式 8 框铺满版心，框间距统一 30。

## 3. 四页结果

| 页 | UUID | 页名 | showTitleBlock | 框（页坐标） |
|---|---|---|---|---|
| P1 | `1ea7c759aced6d86` | USB输入与串口 | false | c1 `[20,20,550,760]` 530×740；c2 `[580,20,1150,760]` 570×740 |
| P2 | `0603b73e03590200` | 电源与复位指示 | false | c3 `[20,20,300,760]` 280×740；c4 `[330,20,550,760]` 220×740；c5 `[580,20,1150,760]` 570×740 |
| P3 | `602cb164be67eaef` | 主控晶振排针 | false | c6 `[20,380,270,760]` 250×380；c7 `[300,380,1150,760]` 850×380；c8 `[20,20,1150,350]` 1130×330 |
| P4 | `0fd386047b36706a` | 项目明细表 | **true** | 无框；仅 A4 图框 + 明细表 + 页眉/说明文本 |

- 覆盖率（对版心 1130×740）：P1 **97.3%**、P2 **94.7%**、P3 **94.6%**；生成器校验 `issues 0`，minClearance 100/20/40。
- 相对 v4 的位移：P1 c2 的 U2/C1/C6 下移 90（吸附到整页中心）；P2 c5 的 LED1/LED2/R6/R7 下移 90；P3 c8 的 J2~J6 整体右移 300（在整宽框内居中）；P3 c7 c6 不变。
- P4 明细表回读：`@Page Name=项目明细表`、`@Page No=4`、`@Page Count=4`、Version `V1.0`、Company `嘉立创EDA`；页眉 `Arduino UNO R3 最小系统板 · P4  项目明细表`，说明 `本页集中展示图框明细表；P1~P3 图页已隐藏明细表，整页版心用于电路布局。`

## 4. 验收证据

- **关闭重开（四页）**：`design/uno-multipage-v5-reopen.json`
  - P1：9 器件 / 34 导线 / 2 框 / 3 文本 / DRC 0
  - P2：11 / 24 / 3 / 4 / DRC 0
  - P3：13 / 79 / 3 / 4 / DRC 0
  - P4：1（A4 图框）/ 0 / 0 / 2 / DRC 0
  - `pageList` 四页页名与顺序：`USB输入与串口` → `电源与复位指示` → `主控晶振排针` → `项目明细表`
- **电气等价**：`design/snapshots/pre-layout5.json` → `after-layout5.json`，`netMap` 38 网络 / 137 连接**逐键 0 diff**；对 `after-layout4.json` 也逐键 0 diff。
- **逐页审计**：`check-coincide`（P1 44/34、P2 24/24、P3 82/79）coincidence 全 0；`wire-audit` 的 overlap、T 接、端点、crossing、折点压脚、差分短路、标签悬空/压线全 0。
- **明细表开关**：四页 `getSchematicPageInfo().showTitleBlock` = false / false / false / **true**（与 `others` 回读一致，重开后仍成立）。
- **真实 GUI 截图**（`scripts/audit/gui-shot.py`，Pillow ImageGrab 1920×1200）：
  - `design/shots/uno-mp-v5-p{1,2,3}-gui.png`：右下标题栏表格不再出现，框铺到版心边；
  - `design/shots/uno-mp-v5-p4-gui.png`：仅 P4 显示明细表（图页=项目明细表，页 4 共 4）。

## 5. 产物

- 报告：`design/uno-multipage-report-v5.md`（本文件）
- 布局：`design/uno-multipage-plan-v5.json`；状态基准：`design/uno-mp-state-v5base.json`
- 验收：`design/uno-multipage-v5-verify.json`、`uno-multipage-v5-reopen.json`、`uno-multipage-v5-p4-reopen.json`
- 审计：`design/uno-mvp5-p{1,2,3}-{coincide,wire-audit}.json`、`design/uno-mvp5-p{1,2,3,4}-open.json`
- 快照：`design/snapshots/{pre-tbsplit,after-layout5}.json` 等（`pre-layout4/after-layout4` 保留）
- 截图：`design/shots/uno-mp-v5-p{1,2,3,4}-gui.png`
- 脚本：`scripts/build/uno_mp_layout_v5.py`、`uno-mv5-apply-p{1,2,3}.js`、`uno-p4-detail.js`；`scripts/audit/gui-shot.py`；`mp-verify.js` / `mp-reopen-verify.js` 已纳入 P4

## 6. 踩坑与更正

- **新旧状态 id 混用**：v5 首轮误用 `uno-mp-state-v4base.json`（来自 v3 verify，矩形 id 已被 v4 替换）导致 P1 旧框 `delete` 返回 false、旧框残留 2 个 + 新框 2 个 = 4 个。重建 `uno-mp-state-v5base.json`（取自 `uno-multipage-v4-verify.json` 的实际 rect id）并把当前 4 个矩形全部纳入删除清单重跑，`rectDel=true / rectsAfter=2`。教训：`DEL_RECTS` 必须取**当前页实际** id，不能跨版本沿用。
- **新页改名**：新页标签页开着时 `modifySchematicPageName` 恒返回 false；`closeDocument` 关闭该标签页后再调用立即返回 true 并持久化。
- **P3 旧明细表状态**：v2/v3 历史遗留 `showTitleBlock=false` 但 `Sheet-Symbol_A4` 仍画表；再次调用 `modifySchematicPageTitleBlock(false)` + `save()` 后与其它页一致。

## 7. 仍留（不自动执行）

1. 框/标题导出 PDF 可读性待 E11 验证；
2. `AGENTS.md` / `README.md` 中工程状态表旧数字是否同步更新由用户定；
3. P4 明细表字段（绘制/审核/Part Number）如需填写，由用户提供内容后补。
