# LESSONS：只用开源 skill + lceda-pro CLI 从零画原理图，会踩哪些坑

> 来源：2026-12-19 的「Arduino UNO R3 最小系统板」实验——**仅依据**开源仓库 `D:\666Workplace\_opensource-skill\lceda-layout-skill` 里的 `skills/lceda-sch-rules`（`SKILL.md` + `scripts/check_sch_rules.py`），在独立隔离的 `lceda-pro` 会话里从零建工程、选器件、画图、体检、导出。
> 本文只写这次**实际做过、且在 `D:\666Workplace\uno-r3-by-openskill\` 产物里能找到依据**的经验；过程细节见同目录 `REPORT.md`，可复现脚本在 `scripts/`，原始输出在 `export/`，截图在 `shots/`。
> 环境：lceda-pro `4.1.128.eafc08c8`，Windows，CLI 会话 `a8b87d72-60e9-4fb7-9476-c738e2a0cdbc`（headless）。
> 隔离约束：全程未读 `D:\666Workplace\LCEDA-Pro\`、未动现有工程、未碰 `77d9d02c` 会话。后来者若没有同样的隔离要求，可忽略这条；有的话，**新建工程 + 新建会话**是唯一安全的起手式。

---

## 0. 先看结论（10 条）

1. 开源 skill 给的是**规范 + 体检脚本**，不是绘图 SDK：没有器件选型、没有 API 封装、没有出图脚手架；`SKILL.md` 的 63 个规则编号（SH 8 / BX 9 / PL 12 / WR 10 / NF 8 / LB 9 / AP 7）里，`check_sch_rules.py` 实际只会报 24 个。
2. `check_sch_rules.py` 的 Y 轴约定（上正下负）与编辑器落盘（本页图元 Y 取负）**相反**：`SCH-SH-03`、`SCH-BX-07` 会系统性误报；判真假要看几何数值本身，不能只看 `[FAIL]`。
3. 体检必须拿**工程包解包后的完整负载**（含 `SYMBOL` 文档）去跑，并按页名命名文件；直接拿 `getDocumentSource()` 的纯页面源去跑，会多报 `SCH-SH-01`，且大部分器件相关规则被**静默跳过**（看起来"0 违例"其实是没查）。
4. 器件搜索别用自然语言关键词（"16MHz crystal" 第一条是 12MHz），用**精确 MPN / LCSC 编号**再按 `d.name === 目标名` 精确命中；命中后先看 `lib_Symbol.getGeometry` 的包围盒和引脚名，再决定用不用。
5. 引脚坐标不是猜的：`getAllPinsByPrimitiveId()` 在放置后能直接读到**世界坐标**；符号几何 + 「正角度=顺时针」就是旋转规律。LED 红/绿两颗料的 pin1/pin2 与 A/K 对应是**反的**，极性必须用网表复核。
6. `sch_PrimitiveWire.create` 一次一条线段，传颜色/线宽即可着色；编辑器保存时会按电气连通**自动合并/拆分** WIRE（本次 155 段 → 89 条 WIRE / 162 段实线），所以「创建数」和「读回数」永远对不上是正常的，验收要读落盘统计。
7. 落盘的 `.esch2`/`.epru` 是 zip 套 zip；`getDocumentFile()` / `getProjectFile()` 返回的 blob 自带文件名是 `<name>.epro2`。真正喂给体检脚本的是 zip 里那一层文本负载。
8. 先跑通最小链路（1 个工程 → 1 个器件 → 1 根线 → 1 个符号 → 1 次导出 → 1 次截图）再写 31 个器件的批量脚本；构建脚本要「先清后画 + 自带断言 + 末尾回读」。
9. 审图靠「整页 PNG（2338px 宽）+ 按分区裁块放大」；v1 的所有问题（标签互压、侧挂地符叠字、排针过挤、AVCC 走线绕）都是看图发现的，脚本和体检脚本都没报。
10. 交付前四件套：`save()` 返回 true → 保存后重新导出 → 解包跑体检 + 读网表/DRC → 截图归档；三者结论不一致时，**以落盘负载为准**并在报告里写清裁定理由。

---

## 1. 开源 skill 的边界：它给什么、不给什么

### 1.1 它能直接给你的

| 产出 | 内容 | 实测用法 |
|---|---|---|
| `SKILL.md` §0 | 四阶段闭环：Phase 1 图框+分区框定稿 → Phase 2 器件流向排布 → Phase 3 正交布线+符号化网络 → Phase 4 属性清理+脚本体检 | 当**施工顺序**用；`b02_build.js` 的步骤 3–8 与之一一对应 |
| `SKILL.md` §1–§6 | 63 个 `SCH-*` 规则编号（SH 8 / BX 9 / PL 12 / WR 10 / NF 8 / LB 9 / AP 7 反例），全部量化成数值 | 直接抄进脚本的数据表：框色 `#4A7EBB`/`SHORT_DASH`/宽 1/圆角 6/填充 `none`；标题 `#1F4E79`/字号 12/加粗/相对框左上 `(+12,-18)`；电源线 `#D90000` 宽 2、信号线默认色宽 1；安全区 `X∈[35,1140]`、`Y≤785`；标题栏 `X∈[460,1160],Y∈[10,190]`，右下框底 `Y≥230`（净距 ≥40），左下框 `X_right≤445`；页名 `^\d+_[A-Z0-9_]+$` |
| `SKILL.md` §2.2 | 3 套 A4 宫格坐标模板（四模块均衡页 / 大主控+3 辅 / 左右双模块） | 本次四分区直接取「四模块均衡页」的变体：`[35,440]×[470,785]`、`[455,1140]×[470,785]`、`[35,440]×[80,455]`、`[455,1140]×[230,455]`，框缝 15 |
| `SKILL.md` §8.1 | 图元 ↔ `.esch2` 记录字段映射表 | 写"落盘后自查"脚本时当字典用（`RECT.dotX1..`、`TEXT.x/y/fontWeight/align`、`LINE.lineGroup`、`ATTR.valueVisible`） |
| `scripts/check_sch_rules.py` | 单文件、无依赖的 `.esch2` 体检器，输出 `[PASS]/[FAIL]` + 规则编号，有 ERROR 时 exit 1 | 见 §2；**能跑，但要先懂它的 5 个坑** |

### 1.2 它不提供、必须自己补的

| 缺失 | 本次自己补的东西 |
|---|---|
| **任何绘图脚手架**：没有"怎么调 API 放器件/画线"的示例代码、没有 JS 模板、没有数据表格式 | `scripts/t01…t14` 探索脚本 + `scripts/run.py`（invoke 包装）+ `scripts/b02_build.js`（数据表+生成器+断言+回读，356 行） |
| **API 指引**：`SKILL.md` 只描述 `.esch2` 字段和语义，不给 `eda.sch_*` 方法签名、参数顺序、返回值 | 用 CLI 自带 `doc api`（见 §3.3）查，再用 `t10`–`t13` 三个小实验把签名/返回值/坐标规律全部实测出来 |
| **器件选型**：不告诉你哪个 LCSC 料的符号适合画图 | 自己搜、自己量：`_s1…_s5.json`、`_geom_all*.json`、`_g_final.json`、`r01_resolve.json`（候选 → 几何 → 定稿三段） |
| **多页模板 / 工程初始化** | `t02`–`t04`：建工程 → 建图页 → 改页名 → 打开文档；以及清理无用默认页的自觉 |
| **校验工具化**：只覆盖 24 条规则，文字压线、标题文案同步、走向合理性、布线拓扑全不管 | 构建脚本里的栅格断言 `seg()`；网表对照脚本 `parse_netlist.py`；DRC 解读脚本 `drc.js`；导出/截图脚本 `v01_export.js`；候选过滤脚本 `show_search.py`/`print_geom.py`/`grep_search.py` |
| **页面/符号/网络名的"术语表"**：`Netport-BI`、`Power-5V`、`Ground-GND`、`Drawing-Symbol_A4` 在 `SKILL.md` 出现，但没写它们对应 API 里的哪个参数 | 实测：`createNetFlag('Power','5V',x,y,rot,false)`、`createNetFlag('Ground','GND',…)`、`createNetPort('BI',net,x,y,rot,false)`；A4 图框是新建图页时自带的，不用自己放 |
| **审图手段**：没有截图/裁块工具 | `getPngFile(name,{width:2338})` + 手工裁块（`shots/_crop_*`、`shots/_z_*`、`shots/_z_b02_*`） |

### 1.3 规则的落地难度分级（按本次实际工作量）

- **一条 `if` 就能查**：`SCH-SH-01/02/03/04/05`、`SCH-BX-01/02/05/06/07`、`SCH-PL-01/04/05`、`SCH-WR-01/02/03/09`、`SCH-NF-01/02/04/07`、`SCH-LB-01/02/07` —— 体检脚本已实现，**照着报错改就行**（注意 §2 误报）。
- **需要自己写校验/工具**：`SCH-PL-06/07/08/10`（节距/对齐：本次靠数据表人工对齐 + 截图复核）、`SCH-WR-04/05`（直出长度/齐平扇出：靠坐标约定 + 目视）、`SCH-NF-05/06/08`（端口类型/朝向/复用：靠数据表约定）、`SCH-LB-05/08/09`（编号/命名：靠命名表）。
- **只能靠人眼 + 截图**：`SCH-LB-04` 零压线、`SCH-BX-04` 框内留白、`SCH-BX-09` 标题与内容同步、`SCH-WR-06` 重 T 轻十、`SCH-WR-07` 少跨线、`SCH-NF-07` 竖挂叠字、`SCH-PL-12` 文字防撞。**v1 的全部分区可见问题都属于这一类，脚本一条都不会报。**

---

## 2. `check_sch_rules.py`：好用，但五个坑必须先知道

### 2.1 它的基本行为（读源码 + 实测）

```bash
python <repo>/skills/lceda-sch-rules/scripts/check_sch_rules.py <工程目录 | 单张.esch2>
```

- 参数是目录时递归收集 `**/*.esch2`；是文件时只查这一个。
- 页名 `sname` 取**文件名去扩展名**（不是文档里的 `META.title`），拿去匹配 `^\d+_[A-Z0-9_]+$` 做 `SCH-SH-04`。→ 解包出来的文件必须存成 `1_UNO_R3.esch2` 这种名字（本次存于 `export/check_b02_final/1_UNO_R3.esch2`）。
- 有 ERROR 时退出码 1，否则 0。
- 解析规则：按 `DOCHEAD` 切文档；`SYMBOL` 文档按 `uuid` 建 `symbols` 表（只取 `META` 和 `PIN`）；`SCH_PAGE` 文档赋给 `sch`（**后出现的覆盖先出现的**）；记录按 `(type,id)` 取 `ticket` 最大者；`LINE` 只保留 `lineGroup` 指向已存在 `WIRE` 的那些。
- 会报的规则：`SCH-SH-00/01/02/03/04/05`、`SCH-BX-01/02/05/06/07`、`SCH-PL-01/04/05`、`SCH-WR-01/02/03/09`、`SCH-NF-01/02/04/07`、`SCH-LB-01/02/07`（`SH-00` 是"缺 SCH_PAGE"的内部码，不算规则）。

### 2.2 坑 1：Y 轴符号约定相反 → `SCH-SH-03` / `SCH-BX-07` 系统性误报

**现象**（`export/b02_check_final.txt`，对最终 b02 的真实输出）：

```text
[FAIL] 1_UNO_R3: 2 ERROR(s), 4 WARN(s)
  ERROR [SCH-SH-03] Box [455,1140]x[-785,-470] overlaps A4 title block (X>=460.0, Y<=190.0) [SCH-AP-01]
  ERROR [SCH-SH-03] Box [455,1140]x[-455,-230] overlaps A4 title block (X>=460.0, Y<=190.0) [SCH-AP-01]
  WARN  [SCH-BX-07] Title '1. 电源与指示 (L7805 + AMS111' offset (+12,-297) != (+12,-18)
  WARN  [SCH-BX-07] Title '2. 主控模块 (ATmega328P-PU +' offset (+12,-297) != (+12,-18)
  WARN  [SCH-BX-07] Title '3. 串口与复位 (CH340G + 12MHz' offset (+12,-357) != (+12,-18)
  WARN  [SCH-BX-07] Title '4. 接口排针 (D0-D13 / A0-A5 ' offset (+12,-207) != (+12,-18)
SUMMARY: 1 sheet(s) checked | 2 ERROR(s), 4 WARN(s)
```

**机理**（两边各自自洽，只是符号相反）：

| | 编辑器 API 空间（`_t11.json` 实测） | 落盘 `.esch2`（`check_b02_final` 实测） | 脚本假设 |
|---|---|---|---|
| Y 方向 | 向上为正：框 1 放在 `y=785..470`、标题 `y=767` | 取负写出：`dotY1=-785, dotY2=-470`、标题 `y=-767` | 上正下负：标题栏 `Y≤190`、净距线 `Y=230`、标题偏移 `(+12,-18)` |
| X | 不变 | 不变（`dotX1=35, dotX2=440`） | 同 |
| rotation | 脚本/API 传的角度 | `(360 − API 角度) % 360`（90↔270 互换，0/180 不变；证据见 §2.6） | 直接当量用 |

由此产生的判定失真是**只对两个规则**：

- `SCH-SH-03`：判据是 `x2 > 460 and y1 < 190`（`y1=min(dotY1,dotY2)`）。负 Y 的框 `y1=-470 < 190` 恒成立，于是右半页两个原本合规的框被判"压标题栏"。同一几何的真实值：框 4 底边（API 空间 `Y=230`）距标题栏顶 `Y=190` 净距 40，恰为 `SCH-SH-03` 要求的 ≥40；左下框右边界 `X=440 ≤ 445`。
- `SCH-BX-07`：脚本在框内找标题后算 `dx=x-b[0]; dy=y-b[3]`（`b[3]=max(dotY1,dotY2)`）。框 1 标题 `-767` 相对框顶 `-785`：脚本算 `-767-(-470) = -297`（实际应为 `+18`）；框 4 标题 `-437` 相对脚本认作"框顶"的 `-230`：脚本算 `-437-(-230) = -207`。四条 WARN 全是这么来的。
- 落盘原文（供对照）：4 个 `RECT` 为 `(35,440)×(-785,-470)`、`(455,1140)×(-785,-470)`、`(35,440)×(-455,-80)`、`(455,1140)×(-455,-230)`；4 个 `TEXT` 为 `(47,-767)`、`(467,-767)`、`(47,-437)`、`(467,-437)`，均为 `#1F4E79 / 12 / fontWeight=true / LEFT_BOTTOM`。

**怎样判真假（四步，别只看 `[FAIL]`）**：

1. 先看报错里的数值对不对得上你自己下的坐标：把脚本打印的 `Box [x1,x2]x[y1,y2]` 与保存态对比，若**全部 Y 为负**而你的设计值是正，立即怀疑符号约定而非几何。
2. 到落盘负载里直接读原始记录，做一次"符号归一"心算：`Y_up = -Y_file`。框 4：`dotY1=-455, dotY2=-230` → `Y_up∈[230,455]` → 底边 230，与标题栏 `[10,190]` 净距 40 ✔；标题落盘 `(467,-437)` → `Y_up=437 = 455-18`，即相对框左上 `(+12,-18)` ✔；框 2 同理 `(467,-767)` → `Y_up=767=785-18` ✔。
3. 用图验证：`shots/b02_full.png` 目视右下框底边在标题栏上方、四条标题都贴在各自框左上角；`grep` 一下 `TEXT` 记录确认 `color:#1F4E79, fontSize:12, fontWeight:true, align:LEFT_BOTTOM`（脚本未报 `SCH-BX-06`，说明样式项是它认得出来的）。
4. 看其余规则是否 0 违例且**非空洞**：`SCH-BX-01/02/05/06`、`SCH-PL-01/04/05`、`SCH-WR-01/02/03/09`、`SCH-NF-01/02/04/07`、`SCH-LB-01/02/07` 全部通过 → 说明脚本能正常读到本页的 `RECT/TEXT/COMPONENT/LINE/ATTR` 记录，不是解析失败导致的"假通过"。

**正确报告方式**（本次 `REPORT.md` §6 就是这么写的）：

- 原样贴脚本输出（不改工程去迁就脚本，不手工翻转 Y 伪造 `PASS`）；
- 紧跟着写"**均为序列化 Y 符号约定差异，不是真实几何违例**"，并把 ① 编辑器 API 值、② 落盘值、③ 脚本阈值、④ 归一后的真实几何四条证据列出来；
- 明确写出受影响的两条规则编号和未受影响的其他规则，附一句"若脚本侧把 Y 符号归一或换同约定导出的源可清零"。

### 2.3 坑 2：拿 `getDocumentSource()` 的纯页面源去跑 → 多报 `SCH-SH-01`，且大部分规则被静默跳过

- `getDocumentSource()` 返回的只是**本页**的纯文本（只有 1 个 `SCH_PAGE` 文档，无任何 `SYMBOL` 文档），本次 355 478 B；而工程包负载 930 804 B（含 22 个 `SYMBOL` 文档）。
- 实测（今天复跑）：`python check_sch_rules.py export/b02_page_src.esch2` → `3 ERROR + 5 WARN`：多了 `ERROR [SCH-SH-01] Missing standard Drawing-Symbol_A4 frame at (0,0)`（脚本找不到图框的 `docType=20` 符号定义），还多了 1 条 `WARN [SCH-SH-04]`（因为文件名 `b02_page_src` 不合页名规范；改存为 `1_UNO_R3.esch2` 就不会有这条，得到 `REPORT.md` 里记的 3 ERROR + 4 WARN）。
- **更危险的是静默跳过**：脚本对每个 `COMPONENT` 都要先用属性 `Symbol` 去 `symbols` 表查 `docType`；查不到就 `continue`。纯页面源里 `symbols` 为空 → `SCH-PL-04/05`、`SCH-BX-05(器件越框)`、`SCH-NF-01/04/07`、`SCH-LB-01/02/07` 全部**不执行**。你看到的"零违例"是没查，不是合规。
- 结论：**体检只认工程包/文档包解包后的那层文本负载**（含 `SYMBOL`），本次用 `scripts/extract_epru.py` 从 `export/UNO_R3_b02.epru` 里取内层 `*.epru` 成员落盘成 `export/check_b02_final/1_UNO_R3.esch2`。

### 2.4 坑 3：一份负载里有多个 `SCH_PAGE` 时只查最后一个

- 最终负载里有 2 个 `SCH_PAGE` 文档：`Schematic1` 下的空页 `P1`（仅 1 个 `COMPONENT`+32 个 `ATTR`，即一张 A4 框）和 `Schematic2` 下的 `1_UNO_R3`（113 `COMPONENT`/834 `ATTR`/89 `WIRE`/4 `RECT`/4 `TEXT`/44 `ELE_PLACEHOLDER`，另有 502 条 `LINE` 记录——其中 340 条是空壳，真实几何 162 条，见 §3.7）。
- 脚本的 `elif dt == "SCH_PAGE": sch = recs` 是覆盖式赋值，**只查流里最后一个**。这次刚好最后一个是 `1_UNO_R3`（payload 行 1767 起，共 67 个文档），所以结果有效；如果那张未用的 `P1` 排在后面，你会得到一份对空页的"体检报告"（大概率报"无分区框"之类）。
- 建议：建工程后把不用的默认图页删掉；或者自己按 `SCH_PAGE` 的 `uuid/title` 拆成单页负载再喂脚本（脚本本身不做筛选）。

### 2.5 坑 4：`SCH-SH-02` 在负 Y 负载下是"假通过"

- 判据：`if x1 < 30 or x2 > 1145 or y2 > 790`（`y2 = max(dotY1, dotY2)`）。负 Y 时 `y2` 永远是负数，`>790` 永不成立 → 纵向越界检查形同虚设，本次该条 0 违例不能当作"顶边没超 785"的证据。
- 同理，任何形如 `y < 常量` 的检查在负 Y 下都会退化成恒真或恒假。用 §2.2 的四步法自己核对一遍顶部/底部数值更稳妥。

### 2.6 坑 5：落盘 rotation 与 API rotation 互补（90↔270）

- 统计证据：`b02_build.js` 里 API 角度 90 的器件 13 个（C1–C13 所有竖放电容）、270 的 2 个（C14、R3）；落盘负载 `COMPONENT.rotation` 分布为 `{0:55, 180:43, 270:13, 90:2}`。v1 负载里另有 3 个 API 270° 的侧挂地符，落盘分布是 `{270:13, 90:5}`。即：**落盘 = (360 − API) % 360**（90↔270），0/180 不变；同时所有 Y 取负。
- 同一个"角度口径"也体现在 API 读回上：`t10_place_test.js` 里用 `create(..., rotation=90)` 放的电容，从 `create` 返回的对象上读 `getState_Rotation()` 得 90（`_t13.json`），但用 `sch_PrimitiveComponent.getAll()` 遍历同一批对象时读到的 `rotation` 是 270（`_t10.json` 的 `all` 列表）——与落盘口径一致。所以**批量清理/判向脚本若要按角度筛选，不能假设 `getAll()` 拿到的角度等于你传入的角度**（本次 cleanup 只用 `rot===0` 识别 A4 框，不受影响）。
- 影响范围：脚本用落盘的 `rotation` 做 `transform_point(px,py,cx,cy,rot,mirror)`（数学正向旋转）来算器件引脚点。对本次的 90°/270° 器件（全是关于原点对称的二端阻容），算出的引脚点**集合**与 API 实测一致（只是 pin1/pin2 归属对调），而 `SCH-NF-01`（贴脚）、`SCH-WR-01`（电源着色靠网络符号点落在线上）只依赖点位集合与符号中心点 → 结论不受影响。但若将来有**非对称多引脚器件被旋转**，不要依赖脚本自己算的引脚点，用 `getAllPinsByPrimitiveId()` 实测坐标来核对。

### 2.7 官方 `format validate` 的附带发现（非阻塞）

对最终负载跑 `lceda-pro format validate` 只报了编辑器自身写出的格式瑕疵（见 `REPORT.md` §6 第 5 条）：4 条页面 `TEXT` 缺 `strikeout` 字段、两条 `SCH_PAGE` 及默认 PCB/PANEL 缺 `CANVAS`；无结构/引用错误，渲染与保存均正常。也就是说：**官方校验通过 ≠ 排版合规，排版只能靠 `SCH-*` 体检 + 截图；`SCH-*` 体检的误报则要靠几何数值裁定。**

---

## 3. lceda-pro CLI / API 实战经验

> 本节所有签名、参数、返回值均来自 `scripts/t*.js`、`scripts/b02_build.js`、`scripts/finalize.js` 及其输出 `export/_t*.json`、`export/b*_out.json`、`export/b02_finalize.json`。

### 3.1 会话与 `invoke` 调用约定

```bash
lceda-pro invoke --session <sessionId> --code-file <file.js> --timeout <ms> [--args '<json>']
# stdout: {"ok":true,"value":<脚本 return 的东西>,"logs":[],"durationMs":...}
```

- 代码文件是**函数体**：可以直接写顶层 `await`，用 `return` 把结果带出来；命令行参数在 `__CLI__.args`（`const q = __CLI__.args.q;`）。`run.py` 用 `json.dumps(args, ensure_ascii=False)` 传 `--args`。
- **把 JS 写成独立文件用 `--code-file` 传**，不要把代码或含中文/引号的 JSON 内联到 shell 命令行里——这是本次所有脚本一致的写法，也是避免引号地狱的唯一可靠办法。
- stderr 每次都有一行 Electron 噪声：`Most NODE_OPTIONs are not supported in packaged apps...`（见各 `*_err.txt`），**无害**，只看 stdout 的 JSON 即可；`run.py` 正是只打印 stdout。
- 每次 invoke 是一次独立冷调用：读状态 2.2 s 左右（`_open_bare.json` durationMs 2237），放 2 个器件+读回 3.8 s（`_t10`），建 16 个关键词搜索 9.1 s（`_s2`），全量重建 44.4 s（`b02_out.json` durationMs 44374）。`run.py` 默认 `--timeout 240000` 且外层 `subprocess.run` 再多给 60 s；**批处理脚本要给足超时**（可用 `durationMs` 做预算：每条 `create/modify` 约 0.1 s）。
- 本次产物里**没有** invoke 超时或 API 卡死的记录，所以不对"哪条路径会挂"下结论。可靠做法是：任何没用过的 API 先写 `tNN_*.js` 放 1–2 个图元试一次（见 §4.1），确认返回结构和耗时后再进批量脚本。

### 3.2 工程 / 图页生命周期（`t01`–`t04`、`_api1.json`）

| 步骤 | 调用 | 坑 |
|---|---|---|
| 读现状 | `eda.dmt_Project.getCurrentProjectInfo()`、`getAllProjectsUuid()` | 用来确认当前会话绑的是哪个工程，避免误改 |
| 建工程 | `dmt_Project.createProject(friendlyName, projectName, teamUuid?, folderUuid?, description?)` → 返回工程 UUID（失败为 `undefined`） | ① `friendlyName` 可中文（本次 `Arduino UNO R3 最小系统板`），② `projectName` 只允许 `a-zA-Z0-9-`，**必须显式给一个 ASCII 名**（本次 `uno-r3-openskill-<时间戳>`），省略时按友好名自动生成有风险；③ 新工程**不初始化任何文档**；④ 建完等 1.5–2.5 s 再 `getProjectInfo(uuid)` 回读；⑤ 返回的工程名带所有者前缀：`流年171/Arduino UNO R3 最小系统板` |
| 打开 + 建图页 | `dmt_Project.openProject(uuid)` → `waitForReady()` → `dmt_Schematic.createSchematic()` → `getSchematicInfo(schUuid)` | 工程树异步更新，创建/改名后一律 `waitForReady()` 再读 |
| 改页名 | `dmt_Schematic.modifySchematicPageName(pageUuid, "1_UNO_R3")` | 先改名再导出，否则体检 `SCH-SH-04` 不好过 |
| 打开文档 | `dmt_EditorControl.openDocument(pageUuid)` → `waitForDocumentReady(tabId)` → 等 1.5 s 再读图元 | 不打开文档直接读 `sch_Primitive*` 可能拿不到当前页 |
| 遗留页 | 工程里留下了 `Schematic1/P1`（仅 1 个 A4 框 + 32 条 ATTR）和一个 `Schematic2/1_UNO_R3` | 先规划好"只建一张图页"，或建完把多余的删掉；否则负载里多一份 `SCH_PAGE`（见 §2.4） |

本次实际对象：工程 `aa2731c417644e8da2796cf3268d75e0`（描述 `opensource-skill-experiment`）；`Schematic2`=`466e0d5c8d7a543e`，页 `1_UNO_R3`=`d7f0fc1377c039d0`；空页 `Schematic1`=`40ddd82daf90ec9b` / `P1`=`6c42ffb4461bc026`。

### 3.3 先查文档再写代码

CLI 自带静态 API 查询：`doc api`（`_api_all.json` 的说明：类/接口/枚举都走 `doc api --class-name <名字>`，方法再加 `--method-name <方法>`；返回 params/returns/example/visibility 的 Markdown，如 `_api1.json` 里 `DMT_Project.createProject` 的完整说明和示例代码）。`_api_all.json` 共 714 个类型、`callConventions.classToProperty` 给出 `类名 → eda.属性名` 的映射（`DMT_Schematic → dmt_Schematic`、`SCH_PrimitiveWire → sch_PrimitiveWire`、`LIB_Device → lib_Device`、`SYS_FileSystem → sys_FileSystem`…）。**先 `doc api` 查签名，再用 `tNN` 小脚本实测返回值**，比照着相似 API 猜参数快得多。

### 3.4 器件搜索与选型

**搜索 API**：`eda.lib_Device.search(q)` 返回数组，每条用得到的字段：`name, uuid, libraryUuid, supplierId(=LCSC 编号如 C21190), manufacturer, footprintName, symbolName, symbolUuid, …`。

**坑（`_s1`–`_s5.json` 实录）**：

- 自然语言关键词非常不可靠：`"16MHz crystal"` 第一条是 `12MHz`；`"10k 0603"` 返回排阻/BGA/可调电阻；`"100nF 0603 50V"` 返回一堆直插电解；`"LED green 0603"` 前 6 条没有 `KT-0603G`；`"USB-B"` 返回 MICRO/USB-A。
- **精确 MPN 或 LCSC 编号**才稳：`"0603WAF1001T5E"`、`"CL10B104KB8NNNC"`、`"0603WAF1002T5E"`、`"CH340G"`（只有 1 条）都是精确命中；`"C25804"` 也能命中 `0603WAF1002T5E`，而 `"0603WAF1002T5E_C25804"` 返回 `[]`。
- 同名多料：`"CL21A106KAYNNNE"` 返回 4 条（C2980800 / C9900069401 / C2922480 / **C15850**），必须按完整 `name` 精确挑（本次要的是 `CL21A106KAYNNNE_C15850`）。`"AMS1117-3.3"` 返回 10 条不同品牌/封装。
- 选型代码模式（`r01_resolve.js`）：先按候选表逐个 `search`，`res.find(d => d.name === pick)`，未命中就打印候选 `names` 供人工改表；结果落盘成 `r01_resolve.json`，构建脚本里直接引用同一张 `Q` 表。
- 名称不等于库内符号名：搜索名 `KT-0603G` 的库内 symbol 名是 `0603 Green 509-620mcd`；`轻触开关,6*6*5塑头,...` 落盘 symbol 名是 `SWITCH,6*6*5PLASTIC HEAD,260G, 0.25MM,DIP2`；`CL21A106KAYNNNE_C15850` 的 symbol 名是 `CL21A106KAYNNNE`。**别人写脚本核对符号名时别拿搜索名当符号名。**

**符号几何**：`eda.lib_Symbol.getGeometry(symbolUuid, libraryUuid)` 返回 `{pins:[{pinNumber, pinName, x, y, side, length, rotation}], bodyBBox, fullBBox, textAnchors}`（`_geom_all*.json`；`textAnchors` 本次全为空数组）。`pins[].x/y` 是相对器件中心的符号局部坐标。

**选型时必须做的几何体检**（都是这次真踩到的）：

| 料 | 观察 | 处理 |
|---|---|---|
| `AMS1117-3.3-YJLTY` (C9900003397) | `bodyBBox {minX:-260,minY:-223.36,maxX:30,maxY:20}` —— 符号原点偏得离谱 | 弃用；选 `AMS1117-3.3V(LX)` (C9900203976)，3 脚 SOT-89：`ADJ/GND(-50,5) VOUT(50,0) VIN(-50,-10)`，`fullBBox ±50×±15` |
| `AMS1117-3.3` (C2891839) / 其他 AMS | 4 脚（含 TAB 脚），有的 bbox 偏移 | 想要 3 脚就挑 3 脚的料；这次最终用 3 脚 LX 版 |
| `L7805CV_C519074` (C519074) | 引脚不对称：`1 IN(-50,0)`、`3 OUT(50,0)`、**`2 GND(0,-40)` 在正下方** | 布局时 GND 从底部出线（`150,665` 那条横轨），不能按"三脚都在左右"想当然 |
| `KT-0603R` (C2286) | pin2=K 在左(-20,0)、pin1=A 在右(+20,0) | 见下 |
| `KT-0603G` (C12624) | pin2=**A** 在右(+20,0)、pin1=**K** 在左(-20,0) | **红/绿两颗 LED 的 pin1/pin2 与 A/K 对应相反**；极性必须用网表（`LED1-2=A`、`LED2-1=A`）或符号 pinName 复核，不能按编号推断 |
| `ATMEGA328P-PU` (C33901) | 28 脚，`fullBBox ±80×±105`；Pin1 `PC6 RESET#`(-80,95)，Pin9 `PB6 XTAL1`(-80,45)，Pin10 `PB7 XTAL2`(-80,35)，Pin7 `VCC`(-80,15)，Pin20 `AVCC`(-80,5)，Pin21 `AREF`(-80,-5)，Pin8 GND(-80,-65)，Pin22 GND(-80,-85)；右侧 Pin23…Pin19 从 +95 到 -95 每 10 一格 | 右列 18 个口按 y=735…545 每 10 一根与 `RPorts` 一一对应；左侧非连续脚的间距要按几何读，不能按"每脚 10 格"排 |
| `CH340G` (C14267) | 左 1..8（y +35…-35），右 9..16（y -35…+35）；pin16 VCC 在右上、pin13 `DTR#` 在右中；悬空脚 9/10/11/12/14/15 | DRC 的 `CHECKFLOATPIN` 会点这 6 个脚，是设计意图，不用改 |
| 轻触开关（`C71845`，2 脚直插） | pin2(-30,0)、pin1(30,0)，`0.25mm` 行程 | 搜索词就是那串中文长名，精确匹配才选中 |
| 排针 `PZ254V-11-06P/08P` | 所有引脚在左侧 `x=-20`，y 从 `+25/+35` 每 `-10` 递增到 `-25/-35` | 竖排连接器一列挂端口，间距 10，正好配 `SCH-WR-08` 的并行线距 10 |

### 3.5 放置器件、旋转与引脚坐标（实测）

```js
const c = await eda.sch_PrimitiveComponent.create(DEV[p.dev], p.x, p.y, undefined, p.rot, false, true, true);
// 参数：device 对象（search 返回的原始对象，不是 uuid 字符串）、x、y、undefined、rotation、mirror=false、addIntoBom=true、addIntoPcb=true
```

- 刚放下的器件读回 `Designator` 为 `R?`/`C?`，`Name` 为 `={Value}`（`_t10.json` 的 `all`），必须随后用属性 modify 改成正式位号和精简值。
- 引脚世界坐标：`eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(compId)` 返回**普通对象数组**（不是带 `getState_*` 的实例），字段 `x,y,pinNumber,pinName,rotation,pinLength,pinType,primitiveId,noConnected,…`（`_t10.json` 的 `pins1/pins2`）。放置后等 ~1.2 s 再读。
- **坐标系**：API 空间单位 `0.01 inch`，Y 向上；`rotation` 取 `{0,90,180,270}`，**正角度在 Y-up 屏幕上是顺时针**（等价于把符号局部坐标按 −θ 数学旋转再加中心）。

实测坐标表（`_t13.json`，器件中心在括号里）：

| 器件 | 局部引脚（符号几何） | API rot | 实测世界坐标 |
|---|---|---|---|
| R 0603WAF1001T5E @(100,700) | pin1(-20,0) pin2(+20,0) | 270 | pin2 (100,720)↑，pin1 (100,680)↓ |
| C CL10B104KB8NNNC @(160,700) | pin1(-20,0) pin2(+20,0) | 90 | pin1 (160,720)↑，pin2 (160,680)↓ |
| LED KT-0603R @(220,700) | pin1=A(+20,0) pin2=K(-20,0) | 270 | pin1(A) (220,720)↑，pin2(K) (220,680)↓ |
| Power flag @(100,600) | pin (0,0) | 90 | pin (100,600)（中心不变） |
| Ground flag @(100,520) | pin (0,0) | 90 / 270 | 均在中心 |
| Netport-BI @(300,740) / @(500,740) | pin (0,0) | 0 / 180 | 均在中心 |

经验公式（用于布局前心算）：引脚世界坐标 = 器件中心 + R(−θ)·局部坐标；0° 右端在 `x+20`、180° 右端跑到 `x−20`、90° 时 pin1 在上、270° 时 pin1 在下（电阻）；LED 因 pin1/pin2 定义不同要单独查表。

**落盘与 API 的差异**（自查脚本会用到）：落盘 `COMPONENT.y = -API y`，`rotation = (360 − API rotation) % 360`；`RECT` 存 `dotX1/dotY1/dotX2/dotY2`（同样 Y 取负）；`TEXT` 存 `x,y`（Y 取负）。bbox 就此对得上：框 1 API `(35,440,470,785)` → 落盘 `dotX1=35, dotX2=440, dotY1=-785, dotY2=-470`。

### 3.6 属性（Designator / Name）的显示与摆位

```js
await eda.sch_PrimitiveAttribute.modify(attrId, {
  value: p.des, valueVisible: true, keyVisible: false,
  x, y, rotation: 0, alignMode: 2 /*LEFT_MIDDLE*/ | 8 /*RIGHT_MIDDLE*/
});
// 其余 valueVisible===true 的属性：modify(id, { valueVisible:false, keyVisible:false })
```

- 取属性的办法：`eda.sch_PrimitiveAttribute.getAll()`，按 `a.getState_ParentPrimitiveId()` 分组，用 `getState_Key()` 找 `'Designator'`/`'Name'`。每个器件几十条属性（`LCSC Part Name`、`Supplier Part`、`3D Model`…），只有 `Designator` 与 `Name` 默认 `valueVisible=true` 的部分需要保留。
- 本次 31 个器件 ×2 条 = 62 次 modify，全部成功（`attr modify ok=62 err=0`）。`alignMode`：2 = 左对齐（文字从锚点向右展开），8 = 右对齐（文字向左展开，用于竖放电容左侧/右侧避让）。
- 文字定位经验（配合 `SCH-LB-02` 的两条位姿模板）：竖放二端件（rot 90/270）位号/Name 放器件右侧上下两行（`x+12`，`y` 与 `y-10`，左对齐），需要避让时换到左侧用右对齐；水平二端件（rot 0/180）位号在正上方（`y+15` 附近）、Name 在正下方（`y-17` 起）；IC 位号在左上外侧、Name 在左下外侧；排针位号在顶边上方、Name 紧随其下（本次 `d=404, n=392` 这种两行）。
- **统计口径坑**：构建脚本末尾用 API 统计 `visibleAttrKeys` 得到 `Name:201, Pin Name:83, Pin Number:86, Designator:31, Drawed/Reviewed/Part Number:1…`，但落盘后真正 `valueVisible:true` 的只有 `Designator 31`、`Name 106`、`NET 89（值全为空串 ""）`。引脚名/引脚号、图框的 `Drawed` 等是符号/图框内部属性，API 层面"可见"但落盘不是图纸属性，**不要拿 API 统计去对 `SCH-LB-02` 的账，以落盘负载为准**（`NET` 89 条因值为空串，脚本 `SCH-NF-02` 要求 `value` 非空才告警，所以安全）。
- 属性文字最终是否压线，脚本查不了：v1→b02 里 LED 的 Name 下移 11、C3 的标签从"器件右侧左对齐（292）"改到"器件左侧右对齐（268）"、灯支路标签避让，都是看截图后改的。

### 3.7 画导线：`create` 行为、合并、统计陷阱

```js
const w = await eda.sch_PrimitiveWire.create([[x1, y1, x2, y2]], /*net*/ null, /*color*/ pwr ? '#D90000' : null, /*width*/ pwr ? 2 : null, /*?*/ null);
```

- 一次调用创建**一条**导线（单段 `[x1,y1,x2,y2]`）；本次 155 次顺序 await 全部成功（`wires created: 155/155`）。读回 `getState_Line()` 为 `[[150,740,100,740]]` 形式（端点顺序会被规范化成"从大到小"），`strokeColor` 默认 `null`、`strokeWidth` 默认 `null`（落盘也是 null），电源线为 `#D90000`/2。
- 第二个参数传字符串会写成裸网络标签（`_t11.json` 的 `w1`: `net:"SIG_A"`）——正是 `SCH-NF-02` 禁止的用法；**一律传 `null`**，网络名靠 Power/Ground/NetPort 符号表达。
- **自动合并/拆分**：API 创建 155 段，`getAll()` 读回 89 条 WIRE；落盘 89 个 `WIRE` + 162 条有几何的 `LINE`（69 条 WIRE 只含 1 段，最长的 1 条合并了 12 段；162 = 去重后的无向线段数，无重复、无零长）。所以：
  - 不要用"创建段数"当"导线数"；也不要用 `getAll().length` 与创建数对比来断言丢线——它只是合并了。
  - 合并会**按连通域**把同一网络的多段并成一条 WIRE（最长那条 `69ef5db71efcd9c6` 串起了 U1 的 VCC/AVCC/C7/C8/C9 与 5V 旗，12 段），分段点落在 T 节点/引脚处。
- **统计陷阱（`LINE` 记录里有 340 条空壳）**：在 `1_UNO_R3.esch2` 的页面文档段（payload 第 1767–3358 行）里，`grep -c '"type":"LINE"'` 得 502，但其中 **340 条 payload 为空**（形如 `{"type":"LINE","ticket":472,"id":"78e5…","firstTicket":438}|||`，是反复"删除重画"后残留的空壳），只有 162 条带 `startX/startY/endX/endY/strokeColor/strokeWidth/lineGroup`。`REPORT.md` §4 的"502 段"是按原始记录类型的朴素计数，**真实导线几何是 162 段**。自查脚本解析时要过滤 `isinstance(v, dict)` 或按 `LINE.lineGroup ∈ WIRE.id` 归组（`check_sch_rules.py` 正是这么做的，所以它不受空壳影响）。
- 颜色/线宽落盘：162 条里 `('#D90000',2)` 32 条、`(None,None)` 130 条 —— 对应 `SCH-WR-01/02`。

### 3.8 电源 / 地 / 网络端口符号

```js
await eda.sch_PrimitiveComponent.createNetFlag('Power', '5V',  x, y, rot, false);   // 5V/3V3 都用 Power，改 Net 名
await eda.sch_PrimitiveComponent.createNetFlag('Ground','GND', x, y, rot, false);   // 地统一 Ground-GND
await eda.sch_PrimitiveComponent.createNetPort('BI', 'NRST',   x, y, rot, false);   // 统一 BI；'IN'/'OUT' 也可用
```

- 三种符号的引脚都在组件中心 `(x,y)`，`rotation` 只改图形朝向不改锚点（`_t13.json` 实测）。所以坐标就是"导线末端点"，挂符位置 = 导线终点。
- 读回：flag 的 `getState_Net()`/`getState_Name()` 是网名、`getState_ComponentType()` 是 `netflag`；端口 `getState_Name()` 是网名。落盘 `Symbol` 属性值是符号 uuid（`Power-5V`=1f8d2114ead16d20、`Ground-GND`=a1c92054372702df、`Netport-BI`=aa0f90cca12a0c8d），`Net`/`Name` 属性带网名。
- 朝向约定（`SCH-NF-06`）：挂左侧用 180°（文字向左伸）、挂右侧用 0°。`SCH-NF-07` 禁止 90°/270° 竖挂端口；地符/电源符标准 0°，仅密集侧边允许 90°/270°。v1 在排针 J4/J5 用了 3 个 270° 侧挂地符，截图显示文字叠在引脚号上，b02 全部改成"0° 短桩 + 汇流 + 单颗地符"（J4 的 GND 两脚并到 `x=880` 竖线下、J5 的 GND 经 `x=1040` 下引）。
- 端口类型 `BI`/`IN`/`OUT` 都能建（v1 用了 `IN` 给 VIN、`OUT` 给 D13；b02 全改 `BI`）。注意：即使 b02 不再用 IN/OUT，负载里仍留着 `Netport-IN`、`Netport-OUT` 两个 `SYMBOL` 文档（22 个 SYMBOL 里包含未使用的符号），**别把负载里的 SYMBOL 数当"用到的器件种类数"**。
- 本次数量：Power 6 个（5V×5、3V3×1）、Ground 14 个、NetPort 61 个，"零贴脚"靠 `SCH-WR-04` 的 10–65 引出线保证（`SCH-NF-01` 通过）。

### 3.9 分区框与标题文本

```js
await eda.sch_PrimitiveRectangle.create(x1, y2top, w, h, 6, 0, '#4A7EBB', 'none', 1, 1, null, null);
//  实测：x,y=左上角(top-left)，w=x2-x1，h=top-bottom，第5个=圆角6，第6个=rotation 0，
//  第9个=线宽1，第10个=线型（传 1 → 落盘 strokeStyle "SHORT_DASH"）
await eda.sch_PrimitiveText.create(x1 + 12, y2top - 18, title, 0, '#1F4E79', null, 12, true, false, false, 3);
//  参数：x, y, 文本, rotation=0, color, fontFamily=null, fontSize=12, bold=true, italic=false, underline=false, alignMode=3（落盘 align "LEFT_BOTTOM"）
```

- `_t11.json` 回读：`tl:[35,785], w:505, h:295, cr:6, rot:0, color:"#4A7EBB", fill:"none", lw:1, lt:1`；`text.align=3`、`bold=true`、`fontSize=12`。落盘 `RECT` 还带一个嵌套的 `text` 子对象（全 null，可忽略）和 `zIndex`。
- 落盘 `TEXT` 会带 `fillColor:"#1F4E79"`、`strikeout` 缺失（官方 format validate 的那 4 条提示即来源于此）。
- 框内放东西的坐标都是 API 正值（Y 向上），例如框 1 `[35,440]×[470,785]` 的标题在 `(47,767)`。

### 3.10 导出、渲染与保存校验

| API | 返回 | 实测 |
|---|---|---|
| `eda.sys_FileManager.getDocumentSource()` | 单页源文本（string） | 355 478 B（b02），只含 1 个 `SCH_PAGE`，**不含 SYMBOL 文档**；仅够做文本 grep/对比，不能拿来体检 |
| `eda.sys_FileManager.getDocumentFile('UNO_R3_b02')` | Blob，`name` 为 `UNO_R3_b02.epro2`，`size` 253 855 | 实为 zip：`IMAGE/d7f0fc1377c039d0.webp`、`project2.json`、内层 `UNO_R3_b02.epru`(908 167 B) |
| `eda.sys_FileManager.getProjectFile('UNO_R3_b02')` | Blob，`name` `UNO_R3_b02.epro2`，`size` 259 269 | zip：`IMAGE/…webp`、`project2.json`、内层 **`Arduino UNO R3 最小系统板.epru`(930 804 B)** ← 体检用的就是它 |
| `eda.sys_FileSystem.saveFileToFileSystem(absPath, blob)` | `true` | 绝对路径、正斜杠可用（`D:/666Workplace/...`）。落盘扩展名自己定（本次把 zip 存成了 `.esch2`/`.epru`），**别被 blob 自带的 `.epro2` 名字误导** |
| 文本落盘 | `new Blob([text], {type:'text/plain;charset=utf-8'})` | 用于保存 `getDocumentSource()`、网表文本、`JLCEDA` JSON |
| `eda.sch_ManufactureData.getPngFile(name, {width})` | Blob PNG | 不传分辨率时整页输出 **1191×846**（`shots/_rot_test.png`/`_tmp_test.png`）；传 `{width: 2338}` 得 **2338×1667**（`shots/b02_full.png` 707 467 B、`v1_full.png` 701 872 B）。渲染前无需额外参数，文件名随手给（如 `'UNO_R3_b02'` → `UNO_R3_b02.png`） |
| `getSvgFile(name)` / `getSchematicFile(name)` | Blob | t12 实测可用，落盘为 `shots/_tmp_svg`(63 646 B)、`_tmp_schfile`(41 700 B)；本次交付未用 SVG |
| `eda.sch_Document.save()` | `true` | 保存后负载 `DOCHEAD.updateTime` 为 `1797638759447`（`check_b02_final` 实测）；**保存后再导出一次**才算最终产物：保存前 `v02_out.json` 的 `getDocumentFile` 为 255 446 B，保存后重新导出的 `v02_out_final.json` 为 253 855 B |

导出脚本模板见 `scripts/v01_export.js`：一个 invoke 里依次做 ① `getDocumentSource` → ② `getDocumentFile` → ③ `getProjectFile` → ④ `getPngFile`，每步 try/catch 并把 `{name,size,ok}` 记入返回值（`export/v02_out_final.json`）。

### 3.11 DRC 与网表回读

```js
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 20000 })  // → {ok:true, timeout:false, startTime, endTime}
const list = await eda.sch_Drc.check(true, false, true);   // 详细：返回数组 [{type:'warn', rule, net, primitives:[{primitiveId, sheet, name|designator}]}]
const pass = await eda.sch_Drc.check(true, false, false);  // 布尔：本次 false
```

- 本次详细模式 5 条全为 `warn`（`export/b02_drc.json`）：`SHOWDANDLING`×4（导线图元，网 `$1N277/$1N284/$1N239/$1N238`，分别对应只有一个器件脚+一个 NetPort 的 `IOREF`/`NC`/`USB_DM`/`USB_DP`——NetPort 不计入网表引脚数，所以端口端被判悬空）+ `CHECKFLOATPIN`×1（U2 的 6 个未用脚 9/10/11/12/14/15）。`fatalError`/`error` 为 0。
- `strict=true` 时 warning 也计入失败 → 布尔 `false` 不代表有错，**要给报告看的是详细模式的按 `type` 计数**。
- 网表：`eda.sch_Netlist.getNetlist('Protel2')` 返回文本（33 120 字符），结构是若干个 `( \n 网名 \n 脚... \n )` 块；`getNetlist('JLCEDA')` 返回 JSON 字符串（106 010 字符），顶层键 `version, projectId, components(dict, 31 项), designRule, differentialPair, netClass, equalLengthNetGroup, differentialPairGroups`。本次 Protel2 解析出 **38 个网络 / 122 条引脚连接**；用网表复核了 5V 14 脚、GND 24 脚、VIN 3 脚、3V3 3 脚、NRST 6 脚、DTR 2 脚、LED 极性（`LED1-2=A`、`LED2-1=A`）以及 4 个单脚网络。`scripts/parse_netlist.py` 可直接复跑。

---

## 4. 绘图工作流：从最小链路到可交付

### 4.1 阶段化推进（`scripts/t01…t14` → 正式构建）

| 脚本 | 目的 | 结论/产出 |
|---|---|---|
| `t01_state.js` | 看当前工程、工程列表、图页信息 | 确认会话是空的、拿到会话隔离基线 |
| `t02_create.js` | `createProject` 试验 | 返回 uuid；延时 2.5 s 后 `getProjectInfo` 回读 |
| `t03_open.js` | `openProject` + `createSchematic` | 拿到 `schUuid`（`Schematic2`） |
| `t04_prep.js` | 改页名 + `openDocument` + `waitForDocumentReady` + 读图元/源 | 拿到 page uuid、tabId；基线源长 11 651 字符（`_baseline_src.esch2`） |
| `t05_dumpsrc.js` | dump `getDocumentSource()` | 看到裸页只有 1 个 `COMPONENT`（A4 框）+ 一堆 `ATTR`；确认 Y 全为正 |
| `t06`–`t07_search*.js` | 自然语言 vs 精确码搜索对比 | 得到"关键词噪声大"的教训（§3.4） |
| `t08`–`t09_geom*.js` | `lib_Symbol.getGeometry` 单件/批量 | 得到符号引脚表；批量脚本用 `it.pick` 过滤候选 |
| `t10_place_test.js` | 放 1 个 R(0°)+1 个 C(90°)，读引脚/属性 | 确认 `create` 签名、读回 `R?`/`={Value}`、引脚对象结构 |
| `t11_prim_test.js` | 1 个 RECT + 1 个 TEXT + 2 条 WIRE + 2 个 flag + 2 个 port，读回并清理 | 确认各图元 create 参数顺序与返回值；确认 wire 第 2 参数是裸 NETLABEL |
| `t12_export_test.js` | PNG/SVG/schFile/projFile/源文本落盘 | 确认导出 API 与默认 PNG 尺寸 1191×846 |
| `t13_rot_test.js` | 旋转矩阵实测（R270/C90/LED270 + flag/port 90/270/0/180）+ 读属性位置 + 截图 | 得到 §3.5 的表；测试件用完即删 |
| `t14_export_full.js` | 确认工程包 zip 结构 | `_t13_full.epru`、`_t13_sch.zip` |
| `r01_resolve.js` | 16 种料的选型落表 | `r01_resolve.json`（含 `_alt10k` 搜索对比） |
| `b01_build.js` | 第一次全量构建 | v1；首次运行捕获 `errors:["off-grid seg 72,525,100,525"]`，改起点后 v1 正式留档 |
| `_mk_b02.py` | 以字符串替换从 b01 派生 b02（带 `count` 断言，改不到唯一一处就 WARN） | `b02_build.js` |
| `b02_build.js` | 最终版构建（带 cleanup 可反复重跑） | `b02_out.json`：`errors:[]`，31/31 器件、155/155 线、20/20 flag、61/61 port、62 次属性修改 0 错 |
| `v01_export.js` / `drc.js` / `finalize.js` / `extract_epru.py` / `parse_netlist.py` / `inspect_docs.py` / `inspect_ports.py` / `inspect_attrs.py` | 导出、DRC、终检保存、解包、网表、负载自查 | 产出 `export/` 下全部证据 |

**顺序上的铁律**：先让 t10（器件）→ t11（图元）→ t12（导出）三连跑通，再写正式数据表；否则参数顺序猜错会一次性污染 31 个器件，排查成本远高于先做 1 个。

### 4.2 构建脚本的结构（`b02_build.js` 的实际骨架）

```
1) 解析器件：Q = {KEY:[query, exactName]}，逐个 search 后 find(name===pick) → DEV 表；任一失败 return（不半途画）
2) 清理：getAll() 所有 COMPONENT，保留 "x=0,y=0,rot=0" 的 A4 框，其余 delete(ids)；
        WIRE/RECT/TEXT 同样全删；等 300 ms
3) 框 + 标题：boxes[] 四元组 + titles[] 文本，各 4 次 create
4) 器件：parts[] = {dev, x, y, rot, des, name, d:[dx,dy,align], n:[dx,dy,align]} 共 31 条；循环 create 并记 compId[des]
5) 导线：W[] 由 seg(x1,y1,x2,y2,pwr) 与 path([[..],..],pwr) 生成；
        seg 内建断言：四个坐标任一 %5 !=0 就 errors.push('off-grid seg ...')
6) 符号：FLAGS[] = [kind, net, x, y]（默认 rot 0）；PORTS[] = [type, net, x, y, rot]（右挂 0 / 左挂 180）
7) 属性：按 parent 分组，改 Designator/Name 的 value+位置+对齐，隐藏其余可见项
8) 回读：components/wires/rects/texts 数量、位号列表是否有 '?' 、visibleAttrKeys
   返回 {steps:[], errors:[], counts:{...}, badDesignators, visibleAttrKeys}
```

要点：
- **可重入**：step 2 的清理让同一个脚本可以反复跑：b01 第一次运行清理了 8 个对象（探索期 t10–t13 的遗留测试件，见 `b01_out.json`），此后每次都是清理 113 个（b01 第二次、b02）；两次 b01 的最终计数一致（114 个 `COMPONENT` = 31 件 + 21 flag + 61 port + 1 图框）。清理时千万别把 A4 框删了（用 `x==0&&y==0&&rot==0` 识别，或按 `Symbol` 属性 = A4 图框 uuid `d5c002e2472780b2` 识别）。
- **数据与生成分离**：31 个器件的坐标、属性文字位置都在一个 `parts[]` 数组里；导线都是 `seg(...)` 调用列表。改版时改数据不改结构（`_mk_b02.py` 只做字符串替换）。
- **断言而不是期望**：`seg()` 的栅格断言在 `errors` 里报出具体坐标（b01 第一次的 `72,525,100,525` 就是这么抓到的）；`badDesignators` 抓带 `?` 的位号；每个 `create` 判 null/异常并带上下文（`'create '+des`、`'wire '+[x1,y1,x2,y2]`）。
- **不用模板字符串拼坐标以外的字符串**（中文标题、器件长名都放在数据里），避免转义问题。

### 4.3 坐标设计：几何先行、5 栅格、引脚驱动

- 单位是 `0.01 inch`，本次所有坐标都是 5 的倍数（`SCH-PL-01`），相邻引脚间距 10（正好一个 2.54 mm）。
- **先量几何再排坐标**：把 `_geom_all*.json` 用 `print_geom.py` 打印成"器件 | 引脚号 名称 x y side"清单，再在纸上排（本次排布值全在 `b02_build.js` 的 `parts[]`）。例如 U1 中心放 `(870,640)` 后，右列 pin23→pin19 落在 `y=735…545` 每 10 一格，于是 `RPorts` 18 根线从 `x=950` 拉到 `1015` 挂 0° 端口；左列实测脚位（735/715/705/685/675/655/645/635/575/555）不是等距，所以左侧的地脚走线在 `y=575/555` 各自引出、去耦电容排在芯片正下方 `y=550`（`SCH-PL-08`）、地轨 `y=530`。
- 排针：HDR8 引脚在 `x-20`、y 从 `+35` 到 `-35`；中心放 `(575,340)` → 引脚在 `x=555, y=375…305`（J1）；HDR6 中心 `(700,340)` → 引脚 `x=680, y=365…315`（J2）。导线从管脚向左出 35 到 `x=520/645` 挂 180° 端口。5 颗排针中心距 125，b02 把 J1 从 555 右移到 575 后文字不再压相邻器件的端口文字（见 §4.6）。
- 布局基线（偏移量约定，来自 `parts[]` 的 `d/n`）：
  - 竖放电容（rot 90）：位号 `(x+12, y)`、Name `(x+12, y-10)`，左对齐；需要换到左侧时 `(x-12, y)`、`(x-12, y-10)`、右对齐（`alignMode 8`，文字从锚点向左伸；本次 C2 `226`、C3 `268`、C4 `398`，C14 与 R3 也在左侧）。
  - 水平电阻/LED（rot 0/180）：位号 `(x-12, y+15)`、Name `(x-12, y-17)`，左对齐（电阻 1K/10K 的 Name 落在 `508`）。LED 多两条发光箭头图形，Name 要再往下：`(x-12, y-28)` 即 `497`（b02 把 v1 的 `508` 下移 11）。
  - L7805 这种不对称大件：位号放左上外侧 `(115,738)`、Name 放左下 `(112,650)`。
- 导线布法：每个引脚先直出 10–15（`SCH-WR-04`）再拐；同一模块的并联件顶部/底部拉成一条贯通横轨（`SCH-WR-10`）；电源支路整条 `pwr=true`（红粗）。`path([...], pwr)` 用来把一根拐了几次的支路展开成逐段 `seg`，便于栅格断言逐段生效。

### 4.4 器件/符号查询缓存

- 搜索与几何查询都慢（16 个关键词 8–9 s），且结果要反复看。做法：把每次 `search`/`getGeometry` 的返回原样存成 `export/_s*.json`、`export/_geom_all*.json`，再用 `show_search.py`/`print_geom.py`/`grep_search.py` 离线翻；`r01_resolve.json` 是最终定稿的"键 → name/lcsc/symUuid/fp"映射表。
- `lib_Symbol.getGeometry` 一次调用要几百毫秒；批量时一个 invoke 里循环 N 个 `(query, pick)`，单个失败只记 `{err}` 不中断（`t09_geom_batch.js`）。到 b02 定稿时构建脚本里**只保留 16 次 search**（不再查几何，坐标已经量好写进数据表）。

### 4.5 审图：整页 PNG + 裁块放大 + 迭代

1. `getPngFile(name, {width: 2338})` → 整页 `shots/v1_full.png` / `shots/b02_full.png`（2338×1667，约 700 KB）。先看整页：分区是否均衡、有没有大片空白/拥挤、红粗线是否成网成轨、端口是否成列。
2. 按分区裁块放大（1.15×–2.2×）：v1 用 `shots/_crop_A_power.png`、`_crop_B_mcu.png`、`_crop_C_ch340.png`、`_crop_D_hdr.png` 和 10 张 `_z_A_*…_z_D_*`；b02 用 7 张 `shots/_z_b02_*.png`。只看整页会漏掉"文字压引脚号/地符"这类 1–2 mm 级问题，必须放大看。
3. 每个问题都落回数据表改数值（不是手动画），重建 → 重新导出 → 对比。本次 b02 与 v1 整页逐像素差异 2.08%（`REPORT.md` §7），说明是局部修订而非推倒重来。
4. 看截图时的检查清单：标题是否贴框左上；位号/Name 是否压在导线、引脚号、相邻器件文字上；地符/电源符文字是否与端口文字重叠；导线是否贴框边或越框；排针区引脚号是否被端口箭头盖住；IC 电源/地去耦电容是否成行居中。

### 4.6 v1 → b02：实际发现的问题与修正（全部来自截图 + 对比脚本）

| 位置 | v1 的问题（`_crop_*.png` 可见） | b02 的改法（`_mk_b02.py` / `b02_build.js`） |
|---|---|---|
| 电源区 C1 | x=90，标签（左对齐 102）紧贴 L7805 的 IN 引脚端（x=100），"C1"几乎顶到引脚号 | C1 整体 +5：x→95、位号 `(107,685)`、Name `(107,675)`；地轨起点 90→95 |
| 电源区 C2/C3 | C2 x=240 标签右对齐于 `231`（向左外伸的"10uF/25V"压到 GND 横轨/地符区）；C3 x=280 标签左对齐于 `292`（"C3 / 0.1uF"直接压在 5V 红色竖线 x=295 上、并贴住 U4 的 pin1）；C2 与 C3 间距仅 40，两串字挤在一起（`_z_A_right.png`） | C2 x 240→235、标签 `(226,685)/(226,675)` 右对齐；C3 标签改为右对齐 `(268,685)/(268,675)`，文字落到 C2 与 C3 之间；地轨分段同步 95/235（`_z_b02_A_power.png` 中 C2/C3 文字已在各自器件左侧） |
| 电源区 LED1/LED2 | Name（Green/Red）在 `y=508`，压在 LED 发光箭头图形上；LED1 右侧的 GND 地符又与紧邻的 D13 端口文字/图形互相压盖（`_z_A_leds.png`） | Name 下移到 `y=497`（落到箭头下方；位号仍在 540） |
| 电源区 VIN 与 5V 轨 | VIN 线起点 80、5V 轨经 240（不是引脚点） | 起点改 70（端口 `(70,705)`）；5V 轨分段改 95/235 对齐引脚 |
| 主控区晶振地 | 地轨 540→600、地符在 `(550,625)`；而 5V 馈线的 `y=630` 红色横线（x=500→680）贴着地轨下方 10 单位横穿晶振区，并在地符引线 x=550 处形成十字交越（`_z_B_crystal.png` 里红线穿过地符竖线） | 地轨左延 `(510,640)→(540,640)`，地符移到 `(520,625)` 并接 `(520,640)→(520,625)`；5V 改走 y=590/y=575 双轨（见下行），与地轨拉开 ≥50、不再交叉 |
| 主控区 VCC/AVCC/AREF | 5V 馈线走 `y=630` 长横线跨到 `x=500`，紧贴晶振地轨、折点凌乱（`_crop_B_mcu.png` 可见 U1 左侧红绿三线挤在一起，且 VCC/AVCC 两条红线的节点都堆在 x≈680/690） | 重排为双轨：AVCC 经 `(675,655)→(675,590)→(520,590)→(485,590)` 上到 `(485,650)` 挂 5V；VCC 走 `(690,645)→(690,575)→(580,575)`；AREF 单独 `(700,635)→(700,570)→(640,570)`，三线层次清楚（`_z_b02_B_mcu.png`） |
| 串口区 C12/C14/R3/SW1 | C12 在 x=300 与 U2-VCC 垂线/复位区近；R3 在 x=340 标签朝右伸向 C14；SW1 x=340 | C12 x 300→310；R3 x 340→345 并把位号/Name 改到左侧（右对齐、`332`）；SW1 x→345；对应 D13 复位支路 `(345,305)…` 整体右移 5；DTR 端口线 255→250 |
| 排针区 J1–J5 | 5 颗排针中心 555/675/790/905/1025 过挤：J3 的 Name（`A0-A5`，x=780）与 J4 的 `IOREF`/`NRST` 端口文字（x=850 向左伸）挤在一起甚至重叠，J1 的位号/Name（`388/378`）紧贴顶端引脚与 D0 端口箭头，相邻排针的端口文字几乎连成一片；J4/J5 的 GND 用了 3 个 270° 侧挂地符，文字竖排叠在引脚号上（`_crop_D_hdr.png`） | 右移并等距：575/700/825/950/1075；位号/Name 抬到排针顶上方两行（`y+64/y+52` 或 `+54/+42`）；J4 的 GND 两脚 `(930,335)/(930,325)` 收拢到 `x=880` 下行到 `(880,290)` 挂 0° 地符，J5 的 GND 经 `(1040,315)→(1040,290)` 挂 0° 地符；取消全部 270° 侧挂 |
| 端口类型 | VIN 用 `IN`、D13 用 `OUT` | 全部改 `BI`（`SCH-NF-05` 默认值），并在 `(70,705)` 补 VIN 端口 |
| 构建期 | 第一次 b01 报 `off-grid seg 72,525,100,525` | 起点改 75（b01 留档时已清）；b02 `errors:[]` |

经验：**v1 不要删**，留作对照（`UNO_R3_v1.*`、`v1_full.png`、`_crop_*`）。改版后用同一套导出脚本出 `b02_*`，逐项对照 REPORT 的 v1→b02 表，评审的人能直接看出"改了什么、为什么改"。

---

## 5. Checklist

### 5.1 开工前

- [ ] 确认会话与工程隔离：用 `getCurrentProjectInfo()` 看当前工程，**新建**自己的会话与工程；不打开、不写入别人的工程。
- [ ] 先 `doc api` 查要用的类/方法（`createProject`、`sch_PrimitiveComponent`、`sch_PrimitiveWire`、`sch_PrimitiveAttribute`、`sch_Drc`、`sch_Netlist`、`sys_FileSystem`），记下参数顺序与返回类型。
- [ ] 通读 `SKILL.md` 的 Phase 1–4 与 §1–§6，把要用的量化值抄成脚本常量（框色/圆角/缝 15/标题色字号加粗与 `(+12,-18)`/电源红粗/安全区/标题栏尺寸/页名正则）。
- [ ] 建工程时给 ASCII `projectName` + 中文 `friendlyName` + 描述；记住返回的工程 UUID；建完等待并回读。
- [ ] 只建一张图页并改好页名（`1_XXX`）；规划并清理多余默认页。
- [ ] 列 BOM 候选：每种料用**精确 MPN/LCSC** 搜，`find(name===pick)` 命中；每个候选看 `getGeometry` 的 `bodyBBox/fullBBox` 是否正常、引脚数与 pinName 是否符合预期（LED 的 A/K、LDO 的 GND 位置）。
- [ ] 把 `check_sch_rules.py` 的 5 个坑（§2）先记在报告草稿里：Y 相反、纯页面源不可用、多页只查最后、SH-02 假通过、rotation 互补。

### 5.2 做图中

- [ ] 先用 `t10/t11/t12` 式的最小脚本验证：1 个器件 + 1 条线 + 1 个 flag/port/rect/text 的 create 参数、返回值、落盘字段、PNG 导出，再写批量。
- [ ] 构建脚本：数据表（parts/seg/path/FLAGS/PORTS）+ 清理（保留 A4 框）+ 断言（5 栅格、位号无 `?`）+ 回读（数量/可见属性）。
- [ ] 坐标一律 5 的倍数；引脚坐标来自实测（`getAllPinsByPrimitiveId`）或几何表心算并抽检；IC 一律 rot 0、不镜像。
- [ ] 导线：`create([[x1,y1,x2,y2]], null, color, width, null)`；电源 `#D90000`/2，其余默认；网络名只靠符号，不传字符串 net。
- [ ] 符号：Power 用 `'Power'` + 网名（5V/3V3），地统一 `'Ground','GND'`，端口统一 `'BI'`；左挂 180°、右挂 0°；绝不 90°/270° 竖挂端口；符号与引脚之间保持 10–65 的引线。
- [ ] 属性：只显示 `Designator` + `Name`，位置按 `SCH-LB-02` 模板并给相邻器件留 25 以上文字空间。
- [ ] 跑到一半看 `errors` 数组：任何非空先修再跑导出。
- [ ] 导出整页 PNG（`{width:2338}`），按分区裁块放大看文字/符号是否压线、越框、叠字。

### 5.3 交付前

- [ ] `sch_Document.waitForAllDocsConsistent()` → `ok:true`；`sch_Drc.check(true,false,true)` 统计 `fatalError/error/warn`，逐条给出解释（不是"忽略"）。
- [ ] `sch_Document.save()` 返回 `true`；**保存后重新导出** `getDocumentFile`/`getProjectFile`/`getDocumentSource`/PNG，确认负载 `updateTime` 已更新、大小与内容为最新。
- [ ] 解包最终工程包（zip 里内层 `*.epru`，本次 930 804 B）→ 存成 `export/check_xxx/1_UNO_R3.esch2` → 跑 `check_sch_rules.py`；确认负载里含 `SYMBOL` 文档、`SCH_PAGE` 只有一个有效页。
- [ ] 体检报错逐条裁定：几何数值归一（`Y_up=-Y_file`）核对；误报写清证据，真违例改数据表重跑。报告里原样贴输出。
- [ ] 网表核对：`getNetlist('Protel2')` 的网络数与关键网络引脚数；`JLCEDA` JSON 的 `components` 数=器件数；重点核对极性件（LED、二极管、电解）、单脚网络、跨区网络同名。
- [ ] 用落盘负载统计规模（COMPONENT/WIRE/LINE/RECT/TEXT/ATTR），过滤空壳 `LINE`；用网表或自查脚本确认 `WIRE` 合并未改变连通性。
- [ ] 留档：最终 `esch2/epru/png`、v1 对照件、全部原始 JSON 输出、复现脚本、`REPORT.md`（含 DRC 遗留、与目标产品的差距、体检误报论证）。
- [ ] 清单式复核 `SKILL.md` §7 的 7 条反例（AP-01..07）在截图里逐条目视通过。

---

## 6. 附：产物索引与复现命令（`D:\666Workplace\uno-r3-by-openskill\`）

| 路径 | 内容 |
|---|---|
| `REPORT.md` | 最终报告（规则落实、规模、DRC、体检输出与裁定、v1→b02 对比、未完成项） |
| `scripts/run.py` | invoke 包装：`python scripts/run.py scripts/t10_place_test.js '{"q":"..."}'` |
| `scripts/t01…t14_*.js` | 探索/实测脚本（§4.1） |
| `scripts/b01_build.js`、`b02_build.js`、`_mk_b02.py` | 构建脚本与派生补丁 |
| `scripts/v01_export.js`、`drc.js`、`finalize.js`、`r01_resolve.js` | 导出、DRC、终检、选型落表 |
| `scripts/extract_epru.py`、`parse_netlist.py`、`inspect_*.py`、`print_geom.py`、`show_search.py`、`grep_search.py` | 解包与离线分析 |
| `export/UNO_R3_b02.esch2`、`UNO_R3_b02.epru`、`UNO_R3_b02.epru` 内层、`b02_page_src.esch2` | 最终交付与中间导出 |
| `export/check_b02_final/1_UNO_R3.esch2` | 喂给体检脚本的负载 |
| `export/b02_out.json`、`b02_drc.json`、`b02_finalize.json`、`b02_check_final.txt`、`b02_netlist_*` | 原始输出 |
| `shots/b02_full.png`、`_z_b02_*.png`、`v1_full.png`、`_crop_*.png`、`_z_A_*…` | 整页与局部截图 |

复跑体检（两条，对比着看）：

```bash
# 1) 正确对象：工程包内层负载（存为规范页名）
python "D:/666Workplace/_opensource-skill/lceda-layout-skill/skills/lceda-sch-rules/scripts/check_sch_rules.py" export/check_b02_final/1_UNO_R3.esch2
#    → 2 ERROR(SCH-SH-03 误报) + 4 WARN(SCH-BX-07 误报)，见 §2.2

# 2) 反面教材：纯页面源（无 SYMBOL 文档，名字也不合页名规范）
python "D:/666Workplace/_opensource-skill/lceda-layout-skill/skills/lceda-sch-rules/scripts/check_sch_rules.py" export/b02_page_src.esch2
#    → 3 ERROR(+SCH-SH-01) + 5 WARN(+SCH-SH-04)，且器件类规则被静默跳过，见 §2.3
```
