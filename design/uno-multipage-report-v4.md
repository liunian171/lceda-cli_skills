# UNO R3 多图页布局第四版（v4）—— 修正右下标题栏避让

- 工程：`Arduino UNO R3 最小系统板 · 原理图`（`50890104b60a4ad58b9ec7504028c606`，ONLINE）
- 日期：2026-12-18 ｜ 流程：E22 第四版 ｜ 日志：`docs/log.md` L-045（发现）/ L-046（修复）
- 上一版：`design/uno-multipage-report-v3.md`（§9 已记录 v3 的标题栏压线问题）

## 1. 问题与依据

- v3 视觉验收只用 `sch_Document.renderRegion`，而该接口**不绘制 A4 图框与右下标题栏**，导致审计全 0 却漏掉压线。
- 真实客户端截图（`design/shots/uno-mp-v3-p3-gui.png`，L-045）显示：标题栏实际位于**右下角** `x 561..1170 / y 0..190`（页面坐标 y 向上）；v3 预留的「右上角 `[880,20,1150,180]`」方位错误。
- v3 压线对象：P1 `c1=[20,20,690,760]`、P2 `c4=[380,20,610,760]` 与 `c5=[640,180,1150,760]`、P3 `c8=[20,20,870,350]` 及排针 J2–J6。

## 2. v4 布局参数

| 项 | v3 | v4 |
|---|---|---|
| 可用页区 | `x 20~1150 / y 20~760` | 不变 |
| 标题栏硬避让区 `KEEP` | `[880,20,1150,180]`（错） | **`[550,0,1170,200]`**（实测 561..1170 × 0..190，左/上各留 10 余量） |
| 避让规则 | — | 框 `x1<=550` 可落到底边；`x>550` 的框 `y0>=200` |
| 簇间距 | 30 | 30（不变） |
| 框内边距（min_clearance） | 24 | **20**（P2 窄列 c3/c4 需要；其余 ≥30） |
| 桩线长度 | 60 | 60（不变） |

### 框几何（页面坐标，y 向上）

| 页 | 簇 | 框 `[x0,y0,x1,y1]` | 尺寸 |
|---|---|---|---|
| P1 | c1 USB-C 输入 | `[20,20,550,760]` | 530×740 |
| P1 | c2 CH340C USB-UART | `[580,200,1150,760]` | 570×560 |
| P2 | c3 5V / 3.3V 电源 | `[20,20,300,760]` | 280×740 |
| P2 | c4 复位电路 | `[330,20,550,760]` | 220×740 |
| P2 | c5 状态指示 | `[580,200,1150,760]` | 570×560 |
| P3 | c6 16MHz 晶振 | `[20,380,270,760]` | 250×380 |
| P3 | c7 ATmega328P-AU 主控 | `[300,380,1150,760]` | 850×380 |
| P3 | c8 UNO R3 排针 | `[20,20,550,350]` | 530×330 |

覆盖率（框面积/页面积）：P1 85.1% / P2 82.4% / P3 70.9%；最小框内边距 100 / 20 / 40；所有簇对最小间隙 ≥30；生成器 0 issues。

## 3. 落盘与验收

| 检查 | 结果 |
|---|---|
| apply（逐页） | P1 moved 8 / texts 2 / rects 2 / stubs 34；P2 10/3/3/24；P3 12/3/3/79；moveErr/stubErr/rectErr/textErr 全空；DRC 0 |
| 重开持久化 `mp-reopen-verify.js` | P1 9 器件/34 线/2 框/3 文本/DRC 0；P2 11/24/3/4/0；P3 13/79/3/4/0；页名 `USB输入与串口` / `电源与复位指示` / `主控晶振排针` 保持 |
| `netMap` 逐键 diff（`pre-layout4` → `after-layout4`） | 38 网络 / 137 连接，**逐键 0 diff** |
| 逐页 `check-coincide` | 44/34、24/24、82/79 引脚/标签，重合 0 |
| 逐页 `wire-audit` | overlap / tJunction / endpoint / crossing / midCross / suspectMerge / diffPairShort / 标签悬空 / 标签压线 / 网络声明缺失 全 0 |
| 实际对象 vs 标题栏（`TB=[561,0,1170,190]`） | 三页 labels 最小距离 172.9 / 139.4 / 121.0；TB 内 wires 0、comps 0、texts 0；rect 与 plan 框逐一吻合 |
| 真实 GUI 截图像素检查 | 以每张截图重新定位的标题栏矩形检测：三页 `orange_in_TB=0`、`green_in_TB=0`；框线距标题栏最小 12 / 12 / 14 px（≈11 页单位）；导线最小 170.7 / 144.0 / 111.8 px |
| 目视 | `design/shots/uno-mp-v4-p{1,2,3}-gui.png` 无框/线压标题栏 |

> 注意：客户端每个标签页各自的画布平移可能不同（P1/P2 标题栏像素位置 933..1610 × 842..1054，P3 为 966..1643 × 883..1050），像素核对必须按同一张图重新测量，不能沿用上一张的坐标。

## 4. 产物

- 计划/报告：`design/uno-multipage-plan-v4.json`、`design/uno-multipage-report-v4.md`
- 核验：`design/uno-multipage-v4-verify.json`、`design/uno-multipage-v4-reopen.json`、`design/snapshots/{pre-layout4,after-layout4}.json`、`design/uno-mvp4-p{1,2,3}-{coincide,wire-audit}.json`、`design/uno-mv4-apply-p{1,2,3}-result.json`
- 画面：`design/shots/uno-mp-v4-p{1,2,3}.png`（renderRegion）、`design/shots/uno-mp-v4-p{1,2,3}-gui.png`（真实桌面截图）
- 脚本：`scripts/build/uno_mp_layout_v4.py`、`scripts/build/uno-mv4-apply-p{1,2,3}.js`

## 5. 仍未做（待用户主导）

- 框/标题导出 PDF 是否保留（E11）；
- P3 页名 `主控晶振排针` 与页内标题 `ATmega328P 主控 / 晶振 / 排针` 的措辞是否统一；
- 项目文档里的旧数字同步（`AGENTS.md` / `README.md`）。
