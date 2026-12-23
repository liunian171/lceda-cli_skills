# PCB 摆放规范 v0.3（可机判版）

> 日期：2026-12-20（L-085 起草；L-086 v0.2 优先级/参数化；L-087 v0.3 C-01~C-04 参数冻结；L-088 E46 实现与 G4a-v2 验收）。  
> 来源：用户口述 5 条摆放要求（排针边距/丝印带、同功能就近、易用性可达可见、关键邻近距离、丝印不压他件焊盘）+ 实测基线；C-01~C-04 为用户逐条确认。  
> 定位：这是**规范 + 可机判规则来源**；具体实现与验收执行记录见 §4.7、`rules/pcb-placement-rules.yaml`、`scripts/lib/pcb-preflight.js`、`design/pcb-g4a/`，流程状态见 `docs/pending-flows.md` B-24 / `docs/execution-plan.md` §29（E46）。

> **丝印质量补充（2026-12-23）**：P-01/P-05/P-05b 的文档间隙、丝印带、压焊盘/钻孔/墨迹检查是必要的**可读性底线**，但不覆盖字号层级、方向/底层正读、引脚标签按脚距行对齐、品牌/版本区、功能标签视觉居中、隐藏位号需装配补偿。通用细则与梁山派实测见 [`pcb-silkscreen-and-via-layout.md`](pcb-silkscreen-and-via-layout.md)。另：`pcb-snapshot-probe`/`estimateTextBox` 的估算框不完整建模底层镜像/非等宽字形，底层需底视渲染/gerber/实物验证；P-05 为估算不替代真实丝印 DFM。

---

## 0. 为什么需要这一层

原理图侧已有 `scripts/lib/preflight.js`（22 组断言，落盘前 `errors[]` 非空即中止）。PCB 侧目前**没有对等物**：只有 apply 脚本里的计数/回读自检，和一次性 python 几何审计，**都不会在写盘前拦住“布局不合理”**。

因此本文把用户的 5 条口述规范转成 **规则号 + 判据 + 阈值 + 数据来源 + 分级**，供后续 `pcb-preflight.js` 实现。

---

## 1. 术语与判据口径（必须先统一，否则规则无法实现）

| 术语 | 定义 | 为什么必须定义 |
|---|---|---|
| **焊盘外缘间距** | 两个焊盘矩形（含旋转后 AABB）之间的最小分离距离；重叠为负 | 布局期唯一可离线、可复算的口径 |
| **中心距** | 两个器件锚点/质心的直线距离 | 只适合“簇紧密度”，不适合“去耦靠脚” |
| **曼哈顿布线长度** | 沿网络拓扑的正交路径长度（布局期用 `|Δx|+|Δy|` 近似，布线后用真实走线） | 电气距离的真实代理；布局期可估 |
| **功能簇（cluster）** | 一组承担同一功能、应就近布置的器件；**应继承原理图的功能簇划分** | 否则“同功能就近”无法机判 |
| **可及带（reachable band）** | 从交互件向最近板边延伸、宽度=交互件宽度、无其它器件本体的走廊 | 让“用户能按到/看到”变成几何判据 |
| **丝印包围盒** | 文字按其字号×字符数估算，或 EDA 返回的 string bbox；含器件属性文字与独立丝印 | 判“丝印压焊盘”的唯一办法 |

**严重度分级**（沿用原理图 preflight 的习惯）：

- `ERROR`：违反即判不合格，落盘前中止；
- `WARN`：需人工确认/记录理由后放行；
- `INFO`：仅报告数值，不阻断。

---

## 2. 规则表

### P-01 排针靠板边：丝印带按字体大小求解，无丝印时可贴边（v0.2 修订）

> 用户原话（v0.2 补充更正）：“排针距离板边的距离最短情况下可以是和板上的丝印和板边重合，这个是属于排针和板中间没有引脚丝印的情况；然后实际具体离板边多远，如果间距要放丝印的话主要是看丝印的字体大小；如果没丝印的话，主要看到时候用的时候离板边多远合适，或者考虑有什么元件在边上。”
>
> 也就是说：**丝印带不是固定 1.5 mm，而是由“该侧是否需要脚名丝印 + 丝印字体高度”反解出来的**；不需要丝印时，约束退化为“使用便利性/邻近元件”约束。

**判据（机判，参数化）**

设该侧（排针所在板边一侧）的**丝印模式** `silk_mode ∈ {names, none}`：

| `silk_mode` | 含义 | `d_pin_edge` 下界 |
|---|---|---|
| `names` | 该侧要放逐脚脚名丝印（如 `+3V3`/`IO10`/`G`） | `≥ silk_text_height × k_clear + copper_to_edge_min` |
| `none` | 该侧不放脚名丝印（脚名移到背面/文档/另一侧） | `≥ copper_to_edge_min`（可贴边，允许“丝印带=0”） |

其中：

- `silk_text_height` = 该侧脚名丝印的**字高**（不是固定值；本板建议 0.8–1.0 mm，按板厂能力与可读性定）；
- `k_clear` = 文字上下留白系数，建议 **1.4**（即丝印带 ≈ 1.4×字高，含字本身与上下净空）；
- `copper_to_edge_min` = 板厂铜到板边最小距离（当前预设约 **0.30 mm**）；
- 上界 `d_pin_edge ≤ d_max`，`d_max` 由“使用便利性”决定（见下），**不再固定 3.5 mm**。

**`d_max` 怎么定（不再拍脑袋）**：取以下三者的**最小可行值**，并记录依据：

1. **面包板跨插约束**（见 P-01b）：两排针中心距必须匹配面包板跨槽；
2. **邻近元件约束**：该侧板边 X mm 内是否有连接器/按键/天线 keepout（有则要为其让位）；
3. **板面利用率**：排针内缩过多会挤压中间布线通道（本板中间通道需容纳 26 器件+四层布线）。

**P-01b 面包板跨插约束（用户补充：排针间距要考虑插面包板）**

| 参数 | 值 | 说明 |
|---|---|---|
| 面包板标准孔距 | 2.54 mm | 排针节距必须匹配 |
| 面包板中央槽宽 | 约 7.6 mm（3 孔距） | 跨槽时两排针分列槽两侧 |
| 跨槽可用排距 | **15.24 mm（6×2.54）** 最常见；也见 17.78（7×2.54） | 本板当前用 15.24 |
| 判据 | `|row_pitch − 15.24| ≤ 0.2 mm`（若声明“可跨插标准面包板”） | 超差则插不进或强行撑开 |
| 附加 | 排针针长/塑胶座高度、板厚需与面包板孔深匹配 | 3D/结构确认 |

> **本板现状**：J2 锚点 x=5.08、J3 锚点 x=20.32 → 排距 **15.24 mm**，**满足跨插面包板**。这一点不能为了“贴边”而破坏：若把两排都外移，排距会变大。所以 P-01 与 P-01b 存在**真实冲突**，必须按 §2.5 优先级裁决。

**数据来源**：板框折线；排针焊盘 bbox；该侧丝印文字的 `fontSize`；面包板规格（常量）。

**当前基线（G4a，实测）**

| 器件 | 焊盘外缘到板边 | 排距 | 判定 |
|---|---:|---:|---|
| J2（1×10，左长边） | 4.23 mm | 15.24 mm | 按 `silk_mode=names`、字高 1.0、k=1.4 → 下界 1.70 mm，**上界取决于面包板**；当前偏内属 WARN，不是 ERROR |
| J3（1×8，右长边） | 4.33 mm | 15.24 mm | 同上 |
| J1（USB-C，底短边） | 0.385 mm | — | 连接器不适用本条（另有过伸/插拔规则） |

> v0.1 曾写“d_max=3.5 mm、J2/J3 必须外移到 x≈3.2/22.2”。**v0.2 更正**：外移会把排距从 15.24 改掉，破坏面包板兼容；正确做法是**优先保 15.24 排距**，再在不破坏排距的前提下把排针整体平移（两排同向平移可保排距），或用 `silk_mode=none` + 背面丝印把该侧丝印带降到 0。这条更正本身说明“约束有优先级”。

---

### P-02 同功能/同方向元件就近成簇，电源部分集中

> 用户原话：“同一个性质或者同一个作用方向的元件之间一般距离上更近，电源部分的一般放在一起。”

**判据（机判）**

1. 每个功能簇内，成员质心到簇质心的最大距离（**簇半径** `R_cluster`）≤ `R_max`；
2. 任意两簇质心距离 ≥ `R_a + R_b + clearance`（簇不交错）；
3. 电源簇（LDO + 输入/输出电容 + 相关电阻）必须**单簇且连续**，不得被主控/排针割裂；
4. 电源簇内“源→容→负载”的排列顺序与电流流向一致（`WARN` 级，需人工看图）。

| 参数 | 建议值 | 说明 |
|---|---|---|
| `R_max`（小簇 ≤5 件） | **8 mm** | 超过说明器件散落 |
| `R_max`（电源簇） | **10 mm** | 电源簇允许稍大，但必须连续 |
| `clearance` | 2 mm | 簇间最小空隙 |

**数据来源（关键）**：功能簇划分**必须从原理图继承**（本板 E42 已有 9 个功能簇：c11 USB-C、c12 LDO、c21 主控、c22 复位/BOOT、c31/c32/c33 排针与指示等）。PCB 侧若无此标注，本规则无法机判——这是实现前提，见 §4。

**当前基线（G4a，实测）**

| 簇 | 成员 | 簇半径（直径/2） | 判定 |
|---|---|---:|---|
| 电源（LDO） | U2,C1,C2,C3,C4 | 6.08 mm | ✅ 连续，但 C2/C4 偏左（见 P-04） |
| USB 接口 | J1,R1,R2 | 6.41 mm | ✅ |
| 主控/去耦 | U1,C5,C6 | **7.57 mm** | ⚠️ 接近上限；C5/C6 被拉到 x=1.5 贴左边 |
| 复位/BOOT | SW1,SW2,R7,C7,R10 | **9.19 mm** | **WARN**：超过 8 mm，R8/R9/R10 与 SW 分散 |
| 指示 LED | R5,LED1,R6,LED2 | 2.10 mm | ✅ |
| strapping | R8,R9 | 1.35 mm | ✅ |

**簇间问题**

- `复位/BOOT ↔ 指示LED` 质心仅 **2.21 mm**：两簇交错，视觉与走线会打架（**WARN**）；
- `电源 ↔ 排针` 4.73 mm：电源簇紧贴 J3 排针，去耦/散热铜会被排针通道挤压（**WARN**）。

---

### P-03 易用性元件：可达、可见、不被遮挡

> 用户原话：“用户在使用时会接触到的一些元件，通常需要放在用户容易接触到的地方，或者用户在使用时会看到的指示灯或者 OLED 等元件。”

**判据（机判，分两级）**

**2D 可判（布局期）**

1. **可及带**：从交互件（按键/拨码/USB/复位）质心向最近板边作走廊（宽度=交互件宽度），走廊内**不得有其它器件本体**（排针允许，因其是插接件但需另行评估）；
2. **贴边度**：交互件质心到最近板边 ≤ `edge_max`（建议 **≤ 板短边/3**，本板 25.4/3≈8.5 mm）；
3. **可见性**：指示件（LED/OLED/显示屏）不得被高度 > 该件顶面的器件遮挡 → 需**封装高度**数据（3D/`props` 高度），布局期可用“同侧 ±X mm 内不得有更高器件”近似。

**3D 才能判（G4b/G5）**

4. 按键按压行程、手指空间、铜柱/外壳避让；
5. LED 视角、OLED 开窗与外壳对齐。

| 参数 | 建议值 | 说明 |
|---|---|---|
| `edge_max` | min(8.5 mm, 短边/3) | 本板 25.4 宽 → 8.5 mm |
| 走廊内禁入 | 其它器件本体 | **排针例外：允许半包围**（用户 2026-12-20 确认，见 §7.1） |
| 遮挡高度阈值 | > 指示件顶面 + 1 mm | **本轮不判 3D**：用户确认先按 2D 判，3D/外壳开窗留 G5 |
| 可见性判据 | **2D only** | 判“同侧 ±X mm 内无更高器件/不被排针完全遮挡”；封装高度字段不统一，暂不做 3D |

**当前基线（G4a，实测）**

| 器件 | 质心到最近板边 | 判定 |
|---|---:|---|
| SW1（RESET） | 8.00 mm（左） | ⚠️ 正好在 `edge_max` 边界；且左侧是 J2 排针走廊 |
| SW2（BOOT） | 8.80 mm（右） | **WARN**：略超 8.5 mm，右侧是 J3 排针 |
| LED1（PWR） | 10.20 mm | **WARN**：偏内，插面包板后可能被排针/杜邦线遮挡 |
| LED2（USER） | 10.20 mm | **WARN**：同上 |

> 现状：按键/LED 被夹在两侧排针之间（x≈8–10），**“不被遮挡”靠的是高度差，不是几何位置**。按本条应把 LED 往 USB 端或板边方向再靠，或明确记录“由外壳开窗/侧视可见”作为理由。

---

### P-04 有距离要求的元件必须邻近（电气距离优先）

> 用户原话：“对于两个元件之间有距离要求的需要考虑；比如对于滤波电容与目标元器件之间的要求距离小。”

**判据（机判）**

对每一类“必须邻近”关系给 **焊盘外缘间距上限**（布局期）+ **曼哈顿布线长度上限**（布线后）：

| 关系类别 | 布局期上限（焊盘外缘） | 布线后上限（曼哈顿） | 依据 |
|---|---:|---:|---|
| 高频去耦（100 nF）→ 目标电源脚 | **2 mm** | 3 mm | 官方“紧邻电源脚”，ESL 主导 |
| 大容量去耦（10 µF）→ 目标电源脚 | **5 mm** | 8 mm | 允许稍远，仍需短回路 |
| 输入/输出滤波电容 → LDO 对应脚 | **5 mm** | 8 mm | AMS1117 输入/输出电容靠近引脚 |
| USB 串阻 → 模组 USB 脚 | **3 mm** | 5 mm | Espressif “靠芯片侧预留串阻” |
| EN RC（R+C）→ EN 脚 | **5 mm** | 8 mm | 复位抗扰 |
| CC 下拉 → 连接器 CC 脚 | **5 mm** | 8 mm | 受电识别 |
| strapping 上拉 → 对应脚 | **5 mm** | 8 mm | 上电采样稳定 |
| LED 限流电阻 → LED | **3 mm** | 5 mm | 小电流，主要是整齐 |

**数据来源**：网络表（`pcb_Net.getNetlist` 的 `pinInfoMap`）+ 器件角色（从 BOM `Role`/原理图簇规格继承）+ 焊盘几何。

**当前基线（G4a，实测；`design/pcb-g4a/16-proximity-audit.json`）**

| 关系 | 实测 | 判定 |
|---|---:|---|
| C6 100nF → U1.1(+3V3) | 1.08 mm | ✅ |
| C5 10µF → U1.1 | 4.29 mm | ✅（≤5） |
| C3 100nF → U2.3(VIN) | 0.48 mm | ✅ |
| C1 10µF → U2.3 | 2.29 mm | ✅ |
| **C2 10µF → U2.2(VOUT)** | **6.51 mm** | **ERROR**：超 5 mm |
| **C4 100nF → U2.2(VOUT)** | **7.33 mm** | **ERROR**：超 5 mm（且 HF 应 ≤2） |
| R3/R4 22Ω → U1.14/13 | 1.09 / 0.90 mm | ✅ |
| R1/R2 5.1k → J1 CC1/CC2 | 4.79 / 4.32 mm | ✅（≤5，接近上限） |
| **C7 1µF → U1.2(EN)** | **28.65 mm** | **ERROR** |
| **R7 10k → U1.2(EN)** | **28.52 mm** | **ERROR** |
| **R9 10k → U1.16(IO2)** | **25.82 mm** | **ERROR** |
| **R10 10k → U1.8(IO9)** | **18.62 mm** | **ERROR** |
| **R8 10k → U1.7(IO8)** | **18.40 mm** | **ERROR** |
| R5/R6 → LED | 0.40 / 0.39 mm | ✅ |

**根因**：G4a 是按“功能分组从左到右排”摆的，**没有按“到目标脚距离”求解**。C2/C4 被放到 VOUT 左侧（中间隔着 U2 本体），C7/R7/R8/R9/R10 被排成一行左侧矩阵，离模组对应脚 18–29 mm。

---

### P-05 器件丝印不得与其它元件焊盘重合

> 用户补充：“原件的丝印不能与其他元件的焊盘在位置上重合。”

**判据（机判）**

1. 任一器件的**属性文字**（Designator / Name / Value）与**独立丝印文字**（Top/Bottom Silk 层的 `pcb_PrimitiveString`），其估算包围盒不得与**任何器件焊盘**（含其它器件的 SMD/TH 焊盘、开窗）相交；
2. 也不得与过孔、阻焊开窗、板边切割线相交；
3. 允许与本器件焊盘“共边但不相交”（贴边可接受，压盖不行）；
4. 同一器件内 Designator 与 Name 之间不得互相重叠（`WARN`）。

**丝印包围盒估算**（与原理图 `preflight` 的标签模型一致）

```
width  ≈ 0.60 × fontSize × charCount   （中文按 1.0 倍宽）
height ≈ fontSize
anchor 由 alignMode 决定（左下/居中/右上…）
rot 0/90/180/270 分别旋转该盒
```

**数据来源**

- 器件属性文字：`pcb_PrimitiveAttribute.getAll()`（`key=Designator/Name/Value`，含 `x/y/fontSize/alignMode/visible`）；
- 独立丝印：`pcb_PrimitiveString.getAll()`（`layer=3/4`）；
- 焊盘：`pcb_PrimitiveComponent.getAllPinsByPrimitiveId()`；
- 封装内丝印线：需读封装/图元（`pcb_PrimitiveLine` 在 silk 层），当前未探针 → `OPEN`。

**当前基线（G4a，实测）**

- 真实截图 `design/pcb-g4a/14-g4a-eda-crop.png` 可见：**位号/值文字大量压在本器件焊盘上、并互相重叠**（导入默认位置，未整理）。
- 按本条判定：**必然 ERROR**，且数量多。G4a 未清理丝印，故本条当前**未通过**。

---

## 2.5 约束优先级与冲突裁决（v0.2 新增，用户要求）

> 用户原话：“排针在放置时存在一些约束，然后约束和约束之间有优先级，这个需要考虑。”

### 2.5.1 为什么必须有优先级

约束之间**真实冲突**，不是理论问题：

| 冲突实例（本板） | 说明 |
|---|---|
| P-01（排针贴边）vs P-01b（面包板 15.24 排距） | 两排同时外移 → 排距变大 → 插不进面包板；必须二选一 |
| P-01（丝印带 1.5 mm）vs P-02（中间通道） | 排针内缩/外移会挤压中间 26 器件+四层布线通道 |
| P-03（按键贴边）vs P-01（排针占边） | 按键想贴边，但长边已被排针占用 → 只能走短边或让位 |
| P-04（去耦紧贴电源脚）vs P-02（电源簇集中） | 电源簇集中可能把电容拉离模组脚 → 电气优先于整齐 |
| P-05（丝印不压焊盘）vs P-01（丝印带） | 空间不足时，先保焊盘净空，再牺牲丝印字号/移背面 |

### 2.5.2 优先级（从高到低，不可越级让位）

| 级别 | 类别 | 规则 | 为什么最高/低 |
|---|---|---|---|
| **L0 安全与机械** | 不可协商 | 板框/安装孔/天线 keepout/连接器过伸/焊盘不越板边 | 违反即板子不能用或射频报废 |
| **L1 电气性能** | 强约束 | P-04（去耦/串阻/RC/CC 邻近）、电源回路、参考地连续 | 直接影响功能与 EMC，事后无法靠丝印补救 |
| **L2 使用兼容** | 强约束 | P-01b（面包板 15.24 排距）、P-03（可达可见）、连接器插拔方向 | 决定“能不能像 Blue Pill 那样用” |
| **L2b 元件放置密度**（L-092） | 元件摆放优先于丝印摆放；WARN/优化目标 | P-06：元件/丝印相对均匀分布，避免非强绑定小器件堆成单列；优先利用排针之间中部空间 | 在 L0–L2 满足后比丝印摆放/局部美观优先；但如无丝印空间，P-05b 否决当前布局，须调整元件位置/旋转提供空间 |
| **L3 可制造/可读** | 中约束 | P-01（排针边距/丝印带）、P-05（丝印不压焊盘）、阻焊桥、丝印字号 | 影响可读性与良率，但可通过移丝印/换面缓解 |
| **L4 美观/整齐** | 弱约束 | P-02（簇紧凑度）、对齐、等距、对称 | 可让位给 L0–L3 |

**裁决规则**

1. **高级别约束优先**：L1 与 L2 冲突时，先满足 L1；但**L2 的“面包板排距”一旦声明为需求，就升为不可破坏项**（因为改排距等于换产品形态）——本板属于这种情况。
2. **同级冲突走量化**：同级别冲突时比较“违规代价”，例如丝印字高从 1.0 降到 0.8 可解决 P-01 vs P-05，则降字高（L3 内部）。
3. **不得用高级别让位去换低级别**：不能为“排针更整齐”（L4）牺牲去耦距离（L1）。
4. **每次裁决必须留证**：`decisions[]` 记录 `{rule_a, rule_b, winner, reason, date}`，进 preflight 报告。
5. **L1 冲突无解时升级给用户**：不允许 AI 自行降低电气约束；必须列为 OPEN 并请用户决策（改器件/改拓扑/接受风险）。

### 2.5.3 本板的具体裁决（已应用）

| 冲突 | 裁决 | 结果 |
|---|---|---|
| P-01 贴边 vs P-01b 面包板 15.24 | **保 15.24 排距**；排针边距降为 L3 可调 | J2/J3 当前 4.23/4.33 mm 保留为 WARN，不强制外移；若未来要贴边，**两排必须同向平移**（保排距） |
| P-01 丝印带 vs 空间 | 允许 `silk_mode=none`：脚名移到**背面丝印 + 文档** | 该侧丝印带可为 0，排针可更贴边 |
| P-04 vs P-02 | **P-04 胜**：电容贴目标脚优先于“电源簇好看” | G4a-v2 需把 C2/C4 移到 VOUT 附近，即使电源簇形状变散 |
| P-03 vs P-01 | 按键/LED 优先走**短边**（USB 端）或排针两端空隙 | 不与长边排针抢位置 |
| P-05 vs P-01 | **P-05 胜**：先保焊盘净空；空间不足则降字号/移背面 | 不允许“丝印压焊盘换贴边” |

---

## 3. 规则汇总表

| 规则 | 主题 | 优先级 | 严重度 | 机判所需数据 | 当前 G4a 状态 |
|---|---|---|---|---|---|
| P-01 | 排针靠边；丝印带按字高反解，`silk_mode=none` 时可贴边 | **L3** | ERROR/WARN | 板框、排针焊盘 bbox、该侧丝印字高/模式 | ⚠️ J2/J3 外缘 4.23/4.33 mm（L3 可调，不强制） |
| **P-01b** | **面包板跨插：排距 15.24 mm ±0.2** | **L2（声明后不可破坏）** | ERROR | 两排针焊盘中心距 | ✅ 15.24 mm |
| P-02 | 同功能就近成簇 | **L4** | WARN | **功能簇标注（需继承原理图）** + 坐标 | ⚠️ 复位簇 9.19 mm；复位↔LED 交错 2.21 mm |
| P-03 | 易用性可达可见 | **L2** | WARN | 交互件标注 + 板边 + 高度 | ⚠️ LED 10.2 mm；SW2 8.8 mm |
| P-04 | 关键邻近距离 | **L1** | ERROR | 网表 + 角色 + 焊盘几何 | ❌ C2/C4/C7/R7/R8/R9/R10 超限 |
| P-05 | 丝印不压他件焊盘 | **L3** | ERROR | 属性文字/字符串 bbox + 焊盘 | ❌ 大量重叠（未清理） |

> 表中“当前 G4a 状态”是 **v1 基线（L-085）的历史快照**，用于说明规则动机；E46 落地后的 v1 preflight（16 ERROR）与 v2 实际回读（0 ERROR/15 条 P-02 L4 WARN）见 §4.7。

**优先级覆盖（§2.5.2）**：L0 安全机械 > **L1 电气（P-04）** > **L2 使用兼容（P-01b、P-03）** > **L3 制造可读（P-01、P-05）** > **L4 美观（P-02）**。

> 注意：P-01 从 v0.1 的“ERROR 强制贴边”降为 **L3 可调**，因为与 L2 的面包板排距冲突；P-02 从 WARN 明确为 **L4 最弱**，可让位给任何 L0–L3。

---

## 4. 程序怎么实现（这是关键，用户问的“能否在程序中体现”）

### 4.1 现状差距

原理图能“生成前拦”，是因为链路是：**spec(JSON) → 断言(preflight) → apply(只读 spec)**。  
PCB 现在缺中间层：我直接 `modify` 坐标写 EDA，规格只在临时脚本里 → 断言无输入、无法复现、无法回归。

### 4.2 目标架构（与原理图同构）

```
placement-spec.json          # 事实+意图：ref/x/y/rot/簇/角色/交互件/邻近关系
        │
        ├──> geometry-snapshot.json   # 从 EDA 只读导出：真实焊盘 bbox/板框/丝印
        │
        └──> pcb-preflight.js         # 纯函数，不依赖 EDA
                ├── P-01 assertHeaderEdgeBand
                ├── P-02 assertClusterCompactness
                ├── P-03 assertReachability / assertVisibility
                ├── P-04 assertProximity
                └── P-05 assertSilkClearance
                        │
                        └── errors[] ──> 非空即中止（apply 不执行）
```

**三条硬设计原则**

1. **断言纯函数、可离线**：输入 JSON（spec + snapshot），输出 `errors[]`，不调用 `eda.*`。这样能进 `tests/`、能 CI、能对历史快照回归。
2. **apply 只读 spec**：`esp32c3-pcb-g4a-apply.js` 不再内联坐标数组，改为 `require('../../design/pcb-g4a/placement-spec.json')`；坐标改 spec，不改脚本。
3. **先断言后写盘**：apply 第一步跑 preflight，`errors.length>0` 直接 `throw`，不调用任何 `create/modify/save`。

### 4.3 规则如何“数据化”

规则不能写死在 if 里，否则换板就废。建议规则表外置：

```yaml
# rules/pcb-placement-rules.yaml（示例，v0.2）
version: 2
priority_order: [L0_mechanical, L1_electrical, L2_usability, L3_readability, L4_aesthetics]
rules:
  P-01:                      # 排针边距/丝印带（L3）
    priority: L3
    severity: WARN
    silk_band:
      mode_per_side: {left: names, right: names}   # C-04 已冻结：两侧都放脚名
      text_height_mm: 1.0
      clearance_factor: 1.4                        # 丝印带 ≈ 字高×1.4
    copper_to_edge_min_mm: 0.30                    # 该侧无丝印时的下界
    max_edge_mm: null                              # 不设固定上界；由 L2 排距/邻近件决定
  P-01b:                     # 面包板跨插（L2，声明后不可破坏）
    priority: L2
    severity: ERROR
    row_pitch_mm: 15.24
    tolerance_mm: 0.20
    required: true            # C-01 已确认必须跨插面包板，不可改 false
  P-02:                      # 同功能就近（L4）
    priority: L4
    severity: WARN
    cluster_radius_max_mm: {small: 8.0, power: 10.0}
    cluster_gap_min_mm: 2.0
  P-03:                      # 易用性可达可见（L2）
    priority: L2
    severity: WARN
    edge_max_mm: min(8.5, short_side/3)
    reach_corridor_blocked_by: [component_body]   # C-02：排针允许半包围，不算阻挡
    visibility: two_d_only       # C-03：3D/壳内留到 G5
  P-04:                      # 关键邻近（L1）
    priority: L1
    severity: ERROR
    waiver: user_only            # AI 不得自行豁免
    classes:
      decoupling_hf:  {max_edge_gap_mm: 2.0, max_manhattan_mm: 3.0}
      decoupling_bulk:{max_edge_gap_mm: 5.0, max_manhattan_mm: 8.0}
      usb_series_r:   {max_edge_gap_mm: 3.0, max_manhattan_mm: 5.0}
      en_rc:          {max_edge_gap_mm: 5.0, max_manhattan_mm: 8.0}
      cc_pulldown:    {max_edge_gap_mm: 5.0, max_manhattan_mm: 8.0}
      strap_pullup:   {max_edge_gap_mm: 5.0, max_manhattan_mm: 8.0}
      led_series_r:   {max_edge_gap_mm: 3.0, max_manhattan_mm: 5.0}
  P-05:
    priority: L3
    severity: ERROR
    waiver: ai_allowed_with_evidence
    bbox_model: estimated        # estimated | eda_bbox
    char_width_ratio: 0.60
    cjk_width_ratio: 1.00
    allow_touch_same_component: true
    forbid_overlap_with: [pad_all_components, via, solder_mask_opening, board_outline]
```

### 4.4 功能簇从哪来（P-02 的前提）

PCB 侧没有“这个电阻属于复位簇”的信息。两条路：

1. **从原理图簇规格继承**（推荐）：`design/esp32c3-minimal/clusters/*.json` 已有 9 个簇与成员，导出 `cluster → refs` 映射进 placement-spec；
2. **在 spec 里显式声明**：`clusters: [{id, refs, kind}]`。

没有这一步，P-02 只能退化成“按网络名猜”，不可靠。

### 4.5 分级与放行机制（v0.2：按优先级区分 waiver 权限）

**决定（AI 代定，用户授权“由你决定”）：ERROR 不统一允许 waiver，按优先级分权。**

| 级别 | 规则 | 是否允许 waiver | 理由 |
|---|---|---|---|
| **L0** | 板框/孔/天线 keepout/越界 | **绝对不允许** | 违反即板子不能用；没有“风险接受”空间 |
| **L1** | P-04 电气邻近 | **不允许 AI 自行 waiver；只能上报用户决策** | 降电气约束属产品级取舍，必须用户签字，AI 不得自证通过 |
| **L2** | P-01b 排距、P-03 可达性 | **允许 waiver，但需用户批准 + 记录形态变更** | 例如“不做面包板兼容”是合法产品选择，但必须显式声明 |
| **L3** | P-01 边距、P-05 丝印 | **允许 AI 自行 waiver，但必须写理由+渲染证据** | 属可读性/工艺，可用背面丝印/降字号/文档替代 |
| **L4** | P-02 簇紧凑度 | 仅 WARN，不需 waiver | 默认放行，打印即可 |

**waiver 记录格式**（进 `preflight.json` 与 `decisions[]`）：

```yaml
waivers:
  - rule: P-01
    refs: [J2, J3]
    measured: "4.23mm / 4.33mm"
    reason: "保 15.24mm 面包板排距（L2）优先于贴边（L3）"
    approved_by: ai | user
    date: 2026-12-20
    evidence: design/pcb-g4a/14-g4a-eda-crop.png
```

**硬规则**：

1. **L1 未清零且未获用户决策 → apply 必须 throw**，不得写入；
2. waiver 不得“批量默认”覆盖，必须逐条列 refs；
3. 每次 apply 输出 `preflight.json`（通过/命中/waiver/优先级裁决），作为证据留存；
4. `WARN` 默认放行但必须打印，G5 审查逐条看。

### 4.6 负例回归（必须有）

把本轮实测的违规固化成夹具，证明断言**真的会报错**：

实际实现（L-088）：负例以内联夹具形式固化在 `scripts/lib/pcb-preflight.test.cjs`，并在 `tests/test_pcb_placement_rules.py` 做回归：

| 夹具（`pcb-preflight.test.cjs`） | 实际断言/结果 |
|---|---|
| 真实 `geometry-snapshot-v1` + `placement-spec-v1` | `P04_PROXIMITY_TOO_FAR` ×7（C2/C4→VOUT、C7/R7→EN、R8/R9/R10→IO8/IO2/IO9）+ P-05 导入文字错误；`ok:false` |
| 真实 `geometry-snapshot-v2-actual` + `placement-spec-v2` | `errors.length===0`；仅 P-02 L4 WARN 15 条；17 个 P-04 关系全部 ≤ limit；`ok:true` |
| J2 左移 3 mm | `P01_HEADER_BAND_TOO_NARROW` |
| J3 右移 0.5 mm | `P01B_ROW_PITCH_OUT_OF_RANGE`（15.74 mm） |
| `spec.breadboard.required=false`（C-01 冻结 true） | `P01B_BREADBOARD_NOT_DECLARED` |
| C1 移出板外 / C6 移入天线 keepout | `L0_PAD_OUTSIDE_BOARD` / `L0_PAD_IN_ANTENNA_KEEPOUT` |
| C6 下移 6 mm；P-04 尝试 AI waiver / 用户 waiver | `P04_PROXIMITY_TOO_FAR`；AI waiver 被拒 `rejected_waivers`；user waiver 才可 waive |
| 在 C1 焊盘上放可见丝印文字；P-05 尝试 AI waiver（带 reason+evidence） | `P05_SILK_OVERLAPS_PAD`；无证据拒绝，有证据允许（L3） |

### 4.7 E46 落地实现与 G4a-v2 验收（L-088，2026-12-20/21）

- **规则来源**：[`rules/pcb-placement-rules.yaml`](../rules/pcb-placement-rules.yaml)（canonical，version 3）+ 脚本生成 [`rules/pcb-placement-rules.json`](../rules/pcb-placement-rules.json)；`python scripts/lib/pcb_rules_to_json.py` 同步，Python 回归逐一比对。
- **spec/schema**：[`schemas/pcb-placement-spec.schema.json`](../schemas/pcb-placement-spec.schema.json)、[`placement-spec-v1.json`](../design/pcb-g4a/placement-spec-v1.json)、[`placement-spec-v2.json`](../design/pcb-g4a/placement-spec-v2.json)（26 器件/8 簇/4 交互件/17 个邻近关系；C-01~C-04 冻结值内嵌）。
- **纯函数断言**：[`scripts/lib/pcb-preflight.js`](../scripts/lib/pcb-preflight.js) 实现 L0 机械、P-01、P-01b、P-02、P-03（2D）、P-04（布局期焊盘外缘 AABB）、P-05（估算框）；`resolveConflicts()` 输出 `decisions[]`；waiver 分权按 `waiver_permissions` 执行。
- **计划/实际几何**：`scripts/lib/pcb_plan_snapshot.py` 离线从 spec+imported footprint 生成计划快照；EDA 只读探针输出实际快照（`geometry-snapshot-v1.json`、`geometry-snapshot-v2-actual.json`，26 件/111 焊盘）。
- **apply 接线**：`scripts/build/esp32c3-pcb-g4a-v2-apply.js` 由 `gen_esp32c3_pcb_g4a_v2_apply.py` 从 `.src.js` 生成；把 spec/计划 snapshot/rules/preflight 内联，**先执行 preflight，errors 非空直接 return（不写任何 EDA 对象）**；通过后才移动器件、隐藏导入位号/值，保存回读。
- **当前 G4a-v1 报告**：[`design/pcb-g4a/preflight-v1.json`](../design/pcb-g4a/preflight-v1.json) → `ok:false, errors:16`（P-04 7 + P-05 9：8 压焊盘 +1 出板），P-02 warnings 14，P-03 warnings 3（SW2/LED1/LED2），P-01b PASS 15.24mm，P-01 通过（4.23/4.33mm ≥1.70mm），decisions 3。**仅几何/网表基线，不算布局合格**。
- **G4a-v2 改动**：C6/C5/C7/R7/R8/R10 移至 U1 左侧近脚（C6 横放但 pin1 +3V3 朝右；C5 竖放 rot270；C7/R7/R8/R10 横向 pin2/EN/IO 朝右）；C1–C4 移 U2 右侧（C1/C2 竖放 rot270；C3/C4 横向 rot0，+VIN/VOUT pin1 靠 U2）；R9 移至 U1.16 右侧 rot180；LED1/LED2 移至 x=7.6mm rot0、R5/R6 x=10.2mm rot180 保持同网焊盘相邻；SW2 移至 x=17.0mm（距右边 8.4mm）；其余机械/排针/USB/模块/孔/叠层不变。
- **G4a-v2 实际验收**：[`preflight-v2-actual.json`](../design/pcb-g4a/preflight-v2-actual.json) → `ok:true, errors:0, warnings:15`（全部 P-02 L4：2 个簇半径 +13 个簇间距；不阻断），`waived:0, decisions:3`；17 个 P-04 全部通过（C6 0.351/2、C5 1.11/5、C3 0.723/2、C1 3.886/5、C4 0.533/2、C2 0.276/5、C7 3.172/5、R7 4.579/5、R10 0.638/5、R8 0.471/5、R9 0.293/5、R3 1.089/3、R4 0.895/3、R1 4.794/5、R2 4.317/5、R5 0.293/3、R6 0.293/3 mm）。P-01b=15.24mm；P-01 两侧 names/1.0mm 下界1.70mm，实际4.23/4.33mm；P-03 4 个交互件均在 edge_max 8.467mm 内；P-05 `NO_VISIBLE_TEXT`（导入 26 个可见 Designator 全部隐藏，当前无独立丝印串；**真实使用丝印/脚名仍是 G4b**）。
- **实际回读/安全审计**：[`geometry-snapshot-v2-actual.json`](../design/pcb-g4a/geometry-snapshot-v2-actual.json)；[`22-v2-geometry-audit.json`](../design/pcb-g4a/22-v2-geometry-audit.json)：26 件/111 焊盘；焊盘重叠 0；不同器件最小焊盘外缘间距 **0.182mm**（C4.1 vs U2.3，>0.15 筛查值）；最小焊盘到板边 **0.343mm**（R7.1，>0.30）；孔到最近焊盘 H1 2.596、H2 2.596、H3 1.759、H4 1.761mm；全部焊盘在板内/不在天线 keepout。
- **网表/DRC**：[`20-pcb-netmap-v2.json`](../design/pcb-g4a/20-pcb-netmap-v2.json) 25 网/97 连接/26 件与 E42 expected 逐键 diff=0；[`21-drc-after-v2.json`](../design/pcb-g4a/21-drc-after-v2.json) 原生严格 DRC 仍只有 **105 个 Connection Error（111 焊盘−6 NC）**，无其他 errorType；因为未布线，**不是 DRC 0**。第 19 号 apply 结果 `ok:true,saved:true,mismatches:0,visibleAttrCount:0,stringCount:0`；源文件 513,780 B（2026-12-21 00:06:25）。
- **测试**：`node scripts/lib/pcb-preflight.test.cjs` PASS；`python -m unittest tests.test_pcb_placement_rules -v` PASS。负例覆盖 P-01/P-01b/L0/P-04/P-05/waiver 分权/几何边界。
- **边界**：未布线、未铺铜、未新增/修改电气网络；G4b 未启动；E45 四层物理叠层（默认≈1.694mm）仍 OPEN；2 层派生未开始。G4a-v2 可作为下一阶段候选，但本文件不把它写成“制造签核”。

---

## 5. 实现顺序（S1–S8；E46 已由 L-088 落地）

| 步 | 内容 | 前置 | 产出 |
|---|---|---|---|
| S1 | 定 `placement-spec` 字段（含簇/角色/交互件/邻近类/`silk_mode`/面包板声明） | 本文 §1–§2、§2.5 | schema + 当前板 spec 草案 |
| S2 | 写 `scripts/lib/pcb-preflight.js` 6 条断言（P-01/P-01b/P-02/P-03/P-04/P-05）+ 纯函数测试 | S1 | 断言库 + `pcb-preflight.test.cjs` |
| S3 | 规则表外置 `rules/pcb-placement-rules.yaml`（含 `priority_order`/`waiver` 权限） | S1 | 可换板配置 |
| S4 | 实现优先级裁决器（L0–L4，同级比代价，L1 不许自豁免） | S2/S3 | `resolveConflicts()` + `decisions[]` |
| S5 | apply 改为读 spec + 先断言后写盘 | S2–S4 | 改造后的 G4a 脚本 |
| S6 | 用 S2 跑当前 G4a 快照，输出违规清单 | S2 | `preflight.json`（预期：P-04 7 项 ERROR、P-05 多项 ERROR、P-01b PASS、P-01/02/03 若干 WARN） |
| S7 | 按清单修布局（G4a-v2），直到 L0–L2 ERROR=0；L3 允许 waiver，L1 需用户决策 | S6 | 新布局 + 新证据 |
| S8 | 负例回归入 `tests/`，纳入 gate | S2 | CI 可跑 |

**S5 的预期结论**：当前 G4a 候选**不满足**这 5 条规范，尤其 P-04（7 处超限）与 P-05（丝印未清理）。这意味着 **G4a 不应被视为“布局合格”**，只应视为“几何/网表基线已建立”。

> **L-088 执行结果**：S1–S8 均已完成。S1 schema+spec v1/v2；S2 `pcb-preflight.js` + Node tests；S3 实际 `rules/pcb-placement-rules.yaml`（canonical）+ JSON；S4 `resolveConflicts()` + 3 条 decisions；S5 `esp32c3-pcb-g4a-v2-apply.js`（生成器内联 spec/preflight/rules，先断言后写盘）；S6 `preflight-v1.json`（16 ERROR，复现基线）；S7 G4a-v2 实际回读 `preflight-v2-actual.json`（0 ERROR，15 条仅 P-02 L4 WARN）；S8 负例/权限/回归在 Node+Python tests。**当前状态：E46 完成至 G4a-v2 仅摆放；G4b 布线、E45 物理叠层仍不自动做。**

---

## 6. 与既有文档的关系

| 文档 | 关系 |
|---|---|
| `docs/pcb-design-process.md` | R4/G4a 门禁应引用本文规则号；G4a 通过条件补充“preflight ERROR=0 或全 waiver” |
| `docs/pcb-design-brief.md` | §9 丝印计划、§3 机械表需补 `silk_band`、`edge_max`、邻近类 |
| `design/pcb-g4a/README.md` | §4 检查表需加“本文 5 条规则”一行，当前状态标注不合规项 |
| `scripts/lib/preflight.js` | 原理图版；PCB 版应复用其 errors 结构/测试风格，但不共用文件（PCB 判据完全不同） |
| `docs/pending-flows.md` B-24 / `docs/execution-plan.md` §29（E46） | 本文的执行登记与状态 |

---

## 7. 已决定项（AI 代定）与用户已确认项（4 项已全部关闭）

### 7.1 已决定（用户授权“由你决定”，v0.2）

| 项 | 决定 | 理由 |
|---|---|---|
| **距离口径** | **接受双口径**：布局期判“焊盘外缘间距”（可离线、可复算、无需布线）；布线后判“曼哈顿长度”（真实电气长度）。两者**分别设阈值**，不混用；布局期通过 ≠ 布线后通过，G4b 必须重判 | 布局期还没有铜，只能用几何代理；布线后铜是真相。用一个口径必然有一端失真 |
| **waiver 权限** | **按优先级分权**（§4.5）：L0 绝不允许；L1 只能上报用户；L2 用户批准；L3 AI 可自行但须写理由+渲染证据；L4 仅 WARN | 电气约束不能由 AI 自我豁免；工艺/可读性可自决但须留证 |
| **丝印包围盒模型** | **接受 `0.6×fontSize×字数` 估算 + 渲染目检兜底**，但**必须标注为估算模型**，并在 `preflight.json` 里给 `model: estimated`；中文按 1.0 倍宽；若 EDA 能返回 string bbox 则优先用真实 bbox | 与原理图 `preflight` 的标签模型一致，避免两套口径；估算会有假阳性/假阴性，所以必须配渲染目检，不能只靠估算判死 |
| **P-01 丝印带** | 参数化：`names` 模式按 `字高×1.4 + 0.30` 反解；`none` 模式可贴边（丝印带=0） | 用户 v0.2 更正：丝印带不是固定值，取决于是否需要脚名丝印与字高 |
| **P-01 与面包板冲突** | **保 15.24 mm 排距（L2）优先于贴边（L3）**；J2/J3 当前 4.23/4.33 mm 记为 L3 waiver | 改排距等于改产品形态；贴边只是美观/利用率 |
| **P-02 级别** | 降为 **L4 美观**，可让位给 L0–L3 | 簇紧凑是整理问题，不应压过电气与可用性 |

### 7.2 用户已确认（2026-12-20，L-087）

| 编号 | 问题 | 用户决定 | 生效影响 |
|---|---|---|---|
| **C-01** | 是否声明“必须跨插标准面包板”？ | **确认：前提就是会插面包板** | **P-01b 升为 L2 不可破坏**：排距锁 `15.24 ± 0.2 mm`；两排只能**同向平移**，不得为贴边改变排距；J2/J3 当前 15.24 → **PASS** |
| **C-02** | 按键是否允许被排针“半包围”？ | **允许** | P-03 的“可及走廊”**不要求完全无阻挡**；排针不计入阻挡物；SW1/SW2 现状（夹在两排针之间）**可接受，不再算违规** |
| **C-03** | LED 可见性是否先按 2D 判？ | **可以** | P-03 可见性**只判 2D**（同侧 ±X 内无更高器件/不被完全遮挡）；**3D 高度、外壳开窗留到 G5**；封装高度字段缺失不阻塞 G4a |
| **C-04** | 长边两侧 `silk_mode` 都用 `names`？ | **确认：都用 `names`** | 两侧都放逐脚脚名丝印；下界 = `字高×1.4 + 0.30`（字高 1.0 → **1.70 mm**）；J2/J3 当前 4.23/4.33 mm **不违规**，仅通道偏窄（L3 可调）；**保留后续降字高（0.8 mm→1.42 mm）或改单侧 `none` 的权利**，改前需记录 |

**C-04 的取值理由（记录用）**：Blue Pill 的核心使用体验就是“排针外侧逐脚标名”，插面包板/杜邦线不用翻文档；4.23 mm 缝只是浪费约 2.5 mm 通道，而 `none` 省下的约 3.9 mm 会牺牲最直观的易用性。若 G4a-v2 通道实在不够，优先**降字高**，再考虑单侧 `none`。

### 7.3 参数冻结表（G4a-v2 直接可用）

| 参数 | 冻结值 | 来源 |
|---|---|---|
| `P-01b.row_pitch_mm` | **15.24**（±0.20） | C-01 |
| `P-01b.required` | **true** | C-01 |
| `P-01.silk_band.mode_per_side` | **{left: names, right: names}** | C-04 |
| `P-01.silk_band.text_height_mm` | **1.0**（可降至 0.8，需记录） | C-04 + 板厂能力 |
| `P-01.silk_band.clearance_factor` | 1.4 | 规范默认 |
| `P-01.copper_to_edge_min_mm` | 0.30 | 板厂能力 |
| `P-03.reach_corridor_blocked_by` | **{component_body}**（排针不算） | C-02 |
| `P-03.visibility` | **two_d_only** | C-03 |
| `P-03.edge_max_mm` | min(8.5, 短边/3) | 规范默认 |
| `P-04.waiver` | **user_only** | §4.5 |
| `P-05.bbox_model` | **estimated** + 渲染目检 | §7.1 |

> 以上参数在 E46 的 `rules/pcb-placement-rules.yaml` 中直接作为初始值；未经用户重新确认不得放宽。


---

## 8. L-089 更正与待确认：P-05 不能只看“位号文字”，必须覆盖封装内置丝印

**背景（用户 2026-12-21 反馈）**：G4a-v2 隐藏了 26 个可见 Designator、`pcb_PrimitiveString.getAll()=0`，但实际板上仍有“丝印压丝印、丝印压焊盘”。核查确认：这是 **FOOTPRINT 内部自带的 Top Silkscreen（layerId=3）POLY 图形**（电阻/电容外框、开关圆、连接器/模组轮廓等），不是可见属性文字，也不是 `pcb_PrimitiveLine.getAll()` 能读出的独立走线。现有 P-05 实现只检查可见文字估算框，**漏检封装自带丝印**；`P05_NO_VISIBLE_TEXT` 不能写成“丝印合格”。

**实测（`scripts/audit/pcb-footprint-silk-audit.py` → `design/pcb-g4a/29-footprint-silk-audit.json`）**：从当前 `.epcb2` 的嵌入 FOOTPRINT 文档解析 layerId=3 的 POLY（L/ARC/CIRCLE），按器件 `(x,y,angle)` 变换到板 mm；线宽 0.15/0.1524/0.2/0.254/0.5mm；570 段；以实际回读焊盘 AABB 为铜焊盘外包络（保守），`clearance = 丝印中心线到焊盘的最短欧氏距离 − 丝印线宽/2`。结果：**36 组“丝印 POLY × 它件焊盘”重叠**（61 段对；15 个丝印归属器件、10 个被压焊盘归属器件）；最差 C4 丝印→U2.3 +5V **−0.127mm**、J3 丝印→C3/C4 GND **−0.127mm**、LED2 丝印→R6.2 **−0.127mm**、C6→U1.1 **−0.0667mm**、C7→U1.5 **−0.0667mm**、R7/R8/R9/R10 丝印→U1 相邻脚约 **−0.011mm**。**不同器件丝印互压：225 段对，13 对归属器件**，最差 −0.254mm（C3/J3、C4/J3、J2/LED2 等）。自身封装内丝印到自身焊盘没有负值，典型 0603/0805 约 0.12–0.15mm；LED1 0.0535、U1 0.0526、J1 0.0716 —— 说明是**器件摆得过密，封装外框越出自身焊盘后压到邻件**，不是自身封装画错。

**判定口径（用户 2026-12-21 调整阈值；暂定试算，后续可能再改）**：
1. **检查对象**：同一面真实会印出的丝印墨迹 = 封装 layerId=3（底面对应 layerId=4）的 POLY/FILL/ARC/CIRCLE + 独立丝印字符串 + 可见 Designator/Name/Value 文字；忽略不可见文字、装配层/器件外形层(48/49/50)、阻焊/锡膏/铜层。
2. **几何距离**：线状丝印按“中心线 ⊕ 线宽/2”的胶囊计算；对焊盘用真实铜形状（矩形/圆角/椭圆/旋转），**不能拿整块器件丝印 bbox 当实体，也不能拿中心距当净距**；有填充的丝印用填充多边形边界。定义 `c = 丝印墨迹外缘到焊盘铜外缘的最短欧氏距离`；`c<0` = 重叠（负值大小=压入深度），`c=0` = 相切，`c>0` = 净空。文字用字高×字宽估算框或真实字形框（标注 bbox_model），保守判定。
3. **分级（当前试算值）**：**跨器件**丝印墨迹↔其他器件焊盘铜、以及不同器件丝印墨迹互相之间：**`c < 0.15 mm` → ERROR（底线）**；`0.15 ≤ c < 0.20 mm` → WARN（临近绿区）；`c ≥ 0.20 mm` → 绿区/推荐。负值仍是重叠、0 为相切，均落在底线 ERROR 内。**同一封装自身丝印**一般是嘉立创库自带（除非自行改器件/封装），**不作为摆放违规判据**；只记录库图形数值（供库审查/改库参考），不反向判死自身库图形。若以后自行修改 footprint 或板厂要求，再另立库规则。
4. **掩膜开窗**：更严格时把焊盘铜外扩阻焊开窗（如 2mil）一起当障碍；先以铜焊盘为准，板厂 DFM 规则再收口。
5. **修复原则**：优先在封装丝印层**裁剪/缩短伸出段**（如 0603/0805 长边外框只保留两端短竖线/中间无长线；J2/J3 外框避开邻近 LED/SW/C 焊盘），或给相邻器件让出丝印带；不能把“隐藏 Designator”当作丝印清干净。若保持 P-04 的紧耦合距离，通常需要改 footprint 的丝印几何而非单纯移远器件。
6. **当前状态/试算**：规则 YAML 已加入 **`P-05b`（status: provisional_trial_user_2026-12-21，min_clearance_mm: 0.15，green_clearance_mm: 0.20，self_footprint: library_intrinsic_informational_only）**；`pcb-footprint-silk-audit.py` 已按此阈值分类。**当前仅审计/试算，尚未接入 `pcb-preflight.js`，也未改 EDA/布局**；待看结果后再决定 P-05b 正式接线与 G4a-v3 修复。
7. **新阈值 0.15/0.20 下当前 G4a-v2 结果**（`29-footprint-silk-audit.json`）：跨器件丝印→其他器件焊盘（唯一 POLY×pin 对）**共 65 个低于 0.15mm ERROR**（36 个已重叠 + 29 个 0–0.15mm 净距不足）；另有 **11 个 0.15–0.20mm WARN**；其余≥0.20mm 绿区。低于底线的典型新增：C2→U2.1/U2.2 仅 0.0013mm、C2.e13→U2.2 0.023mm、C1.e5→C3.2 0.063mm、C4.e6→U2.3 0.074mm、R8→U1.7 0.078mm、C6.e8→U1.2 0.080mm、C7.e8→U1.4 0.081mm、C7/R7 互相 0.13mm、C5 丝印→C6/C7 焊盘约 0.111mm。跨器件丝印→丝印：**13 对归属器件重叠 + 2 对 0–0.15mm（C1/J3、C2/J3 0.0432mm）=15 对低于底线 ERROR**；0.15–0.20mm 无；R10/R8 0.2264mm 已在绿区。自身封装库丝印→自身焊盘保持不变（0603/0805 约0.122–0.152、LED1 0.0535、U1 0.0526、J1 0.0716mm），仅信息记录、不计违规。
8. **方向性约束对象（用户 2026-12-21 追加规则；L-091 试算）**：不再把“某丝印→任意其他焊盘”全部混在一起；对两个器件，先由锚点主导方向确定接近轴（x/y），在两者**垂直方向的投影重叠带**内，分别取各自朝对面的**最外侧丝印墨迹或焊盘铜**作为“朝向面物体”：
   - 两侧朝向面都是丝印 → 比较**丝印墨迹↔丝印墨迹**；
   - 只有一侧有朝向丝印、另一侧朝外的是焊盘 → 比较**丝印墨迹↔该侧焊盘**（相反侧同理）；
   - 两侧朝向面都是焊盘 → 比较**焊盘↔焊盘**（用既有铜间距口径）。
   “有丝印”不等于整侧任意位置有丝印线：必须在该器件对之间的投影带内、且比焊盘更向外；例如 U1 左侧模组外框在其引脚内侧，面向左侧外围电阻时最外侧是焊盘，不能被 U1 的 pin1 圆点/内部轮廓误判为有朝向丝印。
9. **方向性试算结果（`scripts/audit/pcb-interface-clearance.py` → `30-interface-clearance-v2.json`）**：全部 325 器件对，阈值仍 0.15/0.20：**ERROR 23 对**（20 个重叠 + 3 个 0–0.15mm 净距不足）；按接口类型 **silk-silk 15 对 + silk-pad 8 对**；`0.15–0.20mm` WARN **0**；`≥0.20mm` 绿区 302 对。15 个 silk-silk ERROR：C3/C4↔J3(-0.254)、J2↔LED2(-0.254)、C1↔C3(-0.2032)、C5↔C6(-0.2032)、C5↔C7(-0.2032)、LED2↔R6(-0.2032)、J2↔LED1(-0.202)、C2↔C4(-0.1768)、C7↔R7(-0.1739)、J2↔SW1(-0.1658)、LED1↔R5(-0.1512)、R3↔R4(-0.0226)、C1↔J3(0.0432)、C2↔J3(0.0432) mm。8 个 silk-pad ERROR：C4→U2(-0.127)、C6→U1(-0.0667)、C7→U1(-0.0667)、R10/R7/R8→U1(-0.0111)、R9→U1(-0.0111)、C2→U2(0.0013) mm。**当前 P-05b 仍为试算（YAML provisional，未接入 preflight）；本轮未改 EDA/布局。**


---

## 10. L-092 用户追加：元件/丝印放置密度优先级 + G4a-v3 重排实际验收

**用户要求**：继续重排芯片两端的电容电阻（可移到排针中间），新增“元件和丝印在板上的密度相对均匀”的放置优先级：元件摆放优先级高于丝印摆放；但若该放丝印处没空间，元件位置需调整以提供丝印空间；与前多条优先级冲突时需权衡。

### 10.1 新优先级与制衡（已写入 `rules/pcb-placement-rules.yaml`）

`priority_order` 更新为：**L0_mechanical > L1_electrical > L2_usability > L2b_placement_density > L3_readability > L4_aesthetics**；新增 `P-06`（WARN，优化目标/布局指导，非硬性数值门槛；`status: L-092_user_priority`）。

- **L0/L1/L2 不可让**：板框/孔/天线 keepout；P-04 电气邻近（17 关系）；P-01b 面包板15.24mm、P-03 可达。任何布局调整都先满足这些。
- **L2b 元件放置密度（新增）**：先放置元件并尽量均匀分布；非强绑定的小器件不要在单一狭窄列堆叠；可利用两排针之间的中部空间。**元件摆放优先于丝印摆放/绿区美观**——不为了把丝印从0.16追到0.20而把元件挤回端部或牺牲密度。
- **P-05b 是可行性否决而非同级美观**：若某布局让 P-05b 低于当前底线0.15mm（没有丝印空间），必须在 L0–L2 允许范围内优先移动/旋转/重排元件（必要时改封装），不能靠隐藏文字/裁丝印来“合格”。若在 P-04/P-01b 内确实无解，再上报用户；AI 不得自豁免 P-04/P-01b。0.15–0.20mm 只是 WARN/绿区偏好，可在密度需要时接受。
- **与 L4/P-02 关系**：簇美观仍最低；为密度/丝印调整导致簇半径/间距 WARN 时记录不阻断。`waiver_permissions.L2b_placement_density=warn_only`。

### 10.2 G4a-v3 实际改动（`placement-spec-v3.json`，写前备份 `design/backups/esp32c3-pre-pcb-g4a-v3/` 9文件哈希）

- 板框25.4×53、4层图元、4×M2 NPTH、天线6mm过伸、J2/J3 15.24mm排距、R1/R2、J1/U2 均未变；未改任何封装/库图形，未布线铺铜。
- **把 U2 两端大电容移出拥挤竖列、放进排针之间中部**：C1 `(12.80,33.585) rot180`（中部、U2上方）；C2 `(15.70,24.417) rot180`（中部、U2下方）；C3 `(17.93,33.24) rot90`、C4 `(17.93,30.0) rot90`（U2右侧竖放，仍靠 VIN/VOUT）。原 x≈17.5–18.5 的 4 个电容竖列 → 2 个（C3/C4）；C1/C2 占据中部，缓解右侧拥挤。
- **U1 模组整体右移0.56/下移0.025**：`(13.26,45.875) rot0`（天线区仍过伸板外6mm，板框未变）；R7随之外移 `(1.89,44.465) rot0` 维持 EN 邻近距离。左侧去耦/上拉 `C6(1.49,52.245,180)、C5(1.50,49.218,270)、C7(1.50,46.191,180)、R8(1.60,41.6,0)、R10(1.60,39.9,0)`；左侧6个仍受 P-04 强绑定（U1.1/1.2/1.7/1.8），密度优化在此让位。
- **易用性/排针旁**：LED1 `(8.20,15.2,0)`、R5 `(11.34,15.2,180)`、LED2 `(8.46,18.4,0)`、R6 `(11.73,18.4,180)`、SW1 `(10.20,9.8,0)`、SW2 `(17.60,9.8,180)`；为避开 J2 丝印并给按键让位，SW1 右移导致2条 P-03 WARN（见下），这是 L2b/L3 与 L2 可达的权衡。
- **右侧电阻**：R3 `(23.95,46.65,90)`、R4 `(23.95,43.57,90)`、R9 改竖向 `(24.20,49.73,270)`（IO2 脚仍靠 U1.16）；R9 不再向板右越丝印。R4比v2下移0.23mm减小R3/R4丝印互压。
- 所有导入的26个可见 Designator 继续隐藏；0独立丝印串；**真实使用丝印/脚名/板名/警告仍未做（G4b）**。

### 10.3 G4a-v3 实际回读验收（全部真实 EDA 状态，非计划态）

- **apply**：`31-g4a-v3-apply-result.json` → `ok:true,stage:done,wrote:true,saved:true,preflight.ok:true,preflight.errors:0,preflight.warnings:18,mismatches:0,visibleAttrCount:0,stringCount:0,componentCount:26,outline:1,mech:2,holes:4`；源文件 **513,793 B**（2026-12-21 13:21:01）。
- **原 E46 preflight（文字/机械/邻近距离）**：`34-preflight-v3-actual.json` → `ok:true, errors:0, warnings:18`（P-02 16条 + P-03 2条：SW1边距9.8>8.467 WARN；SW1可达走廊被J1阻挡 WARN）；`waived:0,decisions:3`；17 个 P-04 全部通过（C6→U1.1 0.921/2、C5→U1.1 1.412/5、C7→EN3.36/5、R7→EN4.999/5、R10→IO9 0.929/5、R8→IO8 0.829/5、R9→IO2 0.759/5、C4→U2.2 0.559/2、C2→U2.2 3.359/5 等）。
- **P-05b 方向性丝印试算（实际回读，阈值0.15/0.20）**：`33-interface-clearance-v3.json` → **ERROR 0**；WARN 12（全部0.15–0.20：silk-silk 10 + silk-pad 2），绿区313对。V2 的23个ERROR全部清除；仍有12个“接近底线”的WARN：C5↔C6 0.1501、C5↔C7 0.1502、C7↔R7 0.1521、C6↔U1 0.1524、C3/C4↔J3 0.156、J2↔LED2 0.156、R3↔R4/R9 0.1574、J2↔LED1 0.1584、R7→U1 pad0.1602、C4→U2 pad0.174mm。这些是L3 WARN，按P-06不再为追0.20而牺牲密度；若后续提高底线需再重排。
- **实际几何**：`36-v3-geometry-audit.json`：26件/111焊盘；焊盘重叠0、<0.15mm对0；最小不同器件焊盘间距 **0.399mm**（SW1.2 EN vs SW2.4 GND）；最小焊盘到板边 **0.305mm**（C6.1 顶边，DRC要求≥0.30）；孔净距 H1/H2 2.596、H3 1.759、H4 1.761mm。注意：C6封装丝印顶端约越板顶0.082mm、C6/C7左侧约0.03mm内，属库丝印伸出，未改封装；板厂会自动裁切/需处理。
- **网表**：`35-pcb-netmap-v3.json` 25网/97连接/26件，与E42 expected **逐键diff=0**。
- **原生严格DRC**：首次v3候选因C6顶焊盘0.28<0.30出现2条Board Outline Clearance Error；整体下移0.025后最终 `37-drc-after-v3.json` 仅 **105个Connection Error**，无Clearance/Safe Spacing Error（未布线，不是DRC0）。
- **截图**：`38-g4a-v3-gui.png`、`39-g4a-v3-eda-crop.png`（真实GUI；可见C1/C2在U2上下中部、C3/C4右侧竖放、U1右移、左侧链、LED/SW/R均调整，飞线保留）。
- **边界**：P-05b仍为试算审计脚本（未接入pcb-preflight.js）；G4b布线/铺铜/真实丝印未开始；E45四层物理叠层仍OPEN（≈1.694mm默认非板厂签核）；2层派生/G5/G6未开始；本轮未改任何封装库/未布线。


---

## 11. L-099 G4a-v5 验收结果与口径修订

- **机械/排针**：板框25.4×49.8mm；J2/J3 均为 1×9 2.54mm 排针（功能脚位见 G4a README §9），对称中心 x=12.7mm、y=23.89mm；U1 及其上方左右链/串阻整体下移3.2mm；双M2孔(3,3)/(22.4,3)保持；天线过伸保持6mm（keepout y49.8..55.8）。
- **实际结果**：preflight `ok:true,0 errors,22 warnings,0 waiver`；P-04 17/17；P-05b 方向性试算 `0 ERROR / 0 WARN / 325 绿`；几何审计重叠0、<0.15对0、最小异器件焊盘间距0.334mm、最小板边0.302mm、孔净距1.778mm；PCB/原理图/expected-v5 网表25网/97连接逐键0 diff；原生DRC仅105未连接；原理图DRC 0。证据见 `design/pcb-g4a/60…69`。
- **探针口径更正**：`pcb-snapshot-probe.js` 修复 `ELLIPSE/OVAL` 焊盘混合单位与 `pin.rotation` 交换；旧 v2–v4 快照对此类焊盘宽度有低估（v2–v4保留为历史证据，不再作为最终几何依据；v5起使用修正口径）。
- **边界**：P-05b 仍是独立试算未接js；P-03 四条按钮可达 WARN 未变；未布线/铺铜、真实使用丝印、E45叠层、2L派生/G5/G6 仍 OPEN。


---

## 12. L-105 规范补缺：G4b 布线约束（从用户反馈反推）

用户指出“USB未设差分对、DM_IN中途上下换层、焊盘中心未对齐产生折线、尽量不穿同器件两焊盘间隙”，复核后发现这不是单纯布线手艺问题，而是我们此前只有**摆放规则**（`rules/pcb-placement-rules.yaml`），没有项目级**布线约束**；参考 skill 虽有 RT-03/04/11/16/17/33、CU-13、PW-01，但未被项目化为可验收条目。新增 `rules/pcb-routing-rules.yaml`（`g4b-routing-rules-v1`），补齐：

- **R-01 差分对必须先实体建组**：EDA `createDifferentialPair` 两组（USB_IN_DIFF/USB_OUT_DIFF），默认长度容差≤0.254mm；创建后 DRC 会实测报 `Differential Pair Error`，不能把两网当普通独立网络布完就算。
- **R-02 同层优先/限制中途换层**：差分长段尽量同一层；每个网络尽量只保留源端与负载端换层；禁止 Bottom→Top→Bottom 为绕阻容而中途换层。USB_DM_IN 已由4 via简化成2 via长段Bottom。
- **R-03 不穿同器件两焊盘间隙**：若可从器件外侧/背面绕行，不在同一元件两焊盘间穿线；USB_DM_IN原Top y4.4穿R2两焊盘间隙，已改为外侧绕行（现Bottom长段，底层无R2焊盘冲突）。
- **R-04 焊盘中心对齐启发式**：连接焊盘直连或≤2折线时，优先小幅平移无源器件使一坐标相等（P100）；已落盘 R4/R8/R10/R9/C4/C6/C7/R5/R6。
- **R-05 圆弧拐角**：优先四分之一圆弧90°（r0.15–0.5mm），禁止无圆弧/45°倒角的硬直角；当前65直线+43圆弧。
- **保护/ESD**：USB入口需ESD/TVS保护；D2/D3/D4（PESD5V0S1BL）已加入原理图并导入PCB，D2/D3/D4翻到底层J1近端并接入+5V/USB_DP_IN/USB_DM_IN与GND（见L-105）。PTC/防倒灌/CC保护仍为待补项。
- **四层叠层与GND**：参考skill建议L2地/L3电源，当前四层均SIGNAL、E45 OPEN；GND应按CU-13铺铜+就近地孔，不能当普通信号满板拉线；这是后续待完善约束。

**结论：用户指出的确有真实规范缺陷**——此前项目规则只覆盖摆放，未覆盖差分对实体、同层/换层次数、圆弧、焊盘对齐、避穿同器件焊盘间隙、保护ESD及叠层；现以 `rules/pcb-routing-rules.yaml` + P99/P100/P101 及 L-101/L-102/L-104/L-105 补记。


---

## 13. L-109 流程规范补缺：原理图变更生命周期、保护器件批量添加、单/双面默认

用户 2026-12-22 指出三项流程缺陷，均属实：

1. **原理图从“已完成”被修改后状态应回到未完成**：此前 D2–D4、D5–D6 分两轮加入已冻结的原理图，每轮只做了 `sch_Drc`/`sch_Netlist` 局部检查，没有重跑最初绘制原理图时的完整验收流程（改前快照/备份、网表逐键 diff、wire-audit/check-coincide、渲染目检、round-accept/等效闸门、文档状态重开→重新冻结）。新增 `schematic_change_lifecycle`：任何原理图编辑都重新打开状态；必须跑完整原理图验收闭环后才能导入 PCB/重新冻结，禁止只凭局部 `sch_Drc=0` 关闭。
2. **保护器件应一次性全部加到原理图，再改 PCB**：此前 D2–D4 导入 PCB 后又加 D5–D6 再导入，属于分批增量。新增 `protection_batch_policy`：所有计划保护（ESD、PTC、VBUS 防倒灌/阻断、USB 对地小电容预留）先在原理图一次补齐，再做一次 PCB 导入/布局；禁止保护批次之间反复导入 PCB。
3. **单/双面放置默认单面，需在 PCB 开始前问清**：此前未询问就把 D2–D6 放到 Bottom，是未授权偏差。新增 `placement_side_policy`：PCB 开始前必须确认并记录单面/双面；用户未明确说双面时默认 **Top 单面**；Bottom SMD 放置需用户明确同意。当前 D2–D6 在 Bottom 属待解决偏差，需用户确认保留双面或改回 Top 单面。

以上已写入 `rules/pcb-routing-rules.yaml`（R-06/R-07/R-08 及三个 policy 段）与 `docs/log.md` L-109；后续按此执行。

---

## 14. L-116 范围纠正与四类问题归因（2026-12-22）

> 用户纠正：本轮只要求完成原理图和**元件摆放**，布线/铺铜/制造丝印尚未授权。L-115 的“连续执行”不等于可以自行推进到下一阶段；AI 在 L-110~L-115 超范围写入的布线已全部删除，当前 PCB 为 **36 器件全部 Top、0 走线、0 过孔、0 铺铜、0 板级丝印、四层均 SIGNAL、未布线布局态**。以下为问题归类、规范缺口与整改。

| 用户反馈 | 规范类别 | 原规范状态/缺口 | 本轮处置 |
|---|---|---|---|
| 两按键旋转后可放两排针中间；对应几个 ESD 与按键互换位置 | 布局·换位授权 + L1/L2 权衡 | 只有 P-04 邻近/优先级，没有“用户明确授权功能换位”的记录；G4a 旧 layout 把按键与后加保护当成不可换位 | 新增 `P-07`：SW1 rot90/SW2 rot270 放入两针中间；D2–D6 下移到 J1 与排针下端之间；C8/C9 另起一排靠近数据 ESD；仍先满足焊盘/丝印/钻孔与 P-04 |
| 布线禁止直角，至少 45° 或 90° 圆弧 | 布线几何·拐角工艺/信号完整性 | `pcb-routing-rules.yaml corners` 已有禁令，但只是人工参考；既有脚本/DRC 无拐角机判，导致旧布线及本次自动折线仍大量硬直角 | 新增 `enforcement_L116`：全网络/全层禁止直线直接正交，只允许等边45°倒角或与两段直线相切的90°圆弧；标注 corner audit 为必须补齐的机判缺口（入待办），不得再以 DRC0 代替 |
| F1 焊盘/封装丝印压排针丝印与钻孔；D7 与 U2 丝印重叠 | 布局 DFM·封装自带丝印 + 钻孔净距 + pad-pad | P-05 原先只查可见文字；P-05b 也只是 trial 审计，未接 preflight，且只比焊盘/丝印，漏钻孔；新增保护器件后未重跑封装丝印审计 | P-05b 增补钻孔/槽孔净距（silk ink→drill wall 0.15 ERROR /0.20 绿）与 pad-pad 方向性口径；新增 `scripts/audit/pcb-silk-drill-audit.py`；布局移开 F1/D7/按键/U2 等并复跑；所有 P-05b 接口 630/630 绿，钻孔 0 ERROR（仅 J1 自身库丝印4条 0.197–0.198 WARN，属封装库固有） |
| 布线前未权衡每层走什么网络，L3 仅一根 EN 不合适 | 布线架构·层分配规划 | 只有参考 skill 的 RT-04/PW/CU 建议，没有“布线前逐网层计划+层利用率复核”的交付物/门禁 | 新增 `layer_assignment_plan_L116`：布线前逐网列主层/换层次数/参考平面原因，内层须为完整平面或成组总线，禁止单网孤例占整层；布线后统计每层网络/长度/过孔/平面完整性。当前四层内层均未布线，EN 临时内层线已删除 |
| 布局改完不得新增布线；高优先走线可先于次要元件 | 流程边界·阶段授权 | L-115 连续执行容易被误解为可越过用户阶段边界；缺少 layout-only 状态与例外 | 新增 `layout_scope_policy_L116`：当前仅布局；可删不可增；只有用户点名的高优先走线才可在次要元件之前安排。已删 313 直线/125 圆弧/56 过孔/4 铺铜/32 新增板级丝印 |

### 14.1 布局结果与降高（实测-read，`layout-final*.json`）

- **Top-only**：36 件全部 layer1；SW1 `(9.35,16.5) rot90`、SW2 `(16.05,16.5) rot270`；D2–D6 `(7.8/9.9/12.0/14.1/16.2,8.8) rot0`；C8 `(11.2,11.1) rot0`、C9 `(14.2,11.1) rot0`；F1 `(8.8,24.6)`，D7 `(13.9,24.35)`，D8 `(13.0,21.9)`；C2 `(17.55,21.906) rot270`，C1 `(17.85,25.52)`，C4 `(17.85,28.55)`，C3 `(17.85,31.05)`。
- **降高**：U1 及两侧随动件（R10/R8/R7/C7/C5/C6/R4/R3/R9）整体下移 3.0mm，U1 `(12.7,39.7)`；J2/J3 同步下移3.0mm 至 y=20.89，行距仍15.24mm。板框 **25.4×46.8mm**（原49.8，高−3.0mm），机械模块体与天线参考同步下移，天线仍过伸6.0mm、keepout y=46.8..52.8。只移 U1 不动排针会撞 J2/J3 丝印（实测Δ3.2时 −0.227mm），故新增耦合平移规则 `P-08`。
- **净距**：P-05b 跨器件丝印↔焊盘 21156 对全绿；丝印↔丝印8对全绿；方向性接口630/630绿（含 pad-pad）；钻孔跨器件/板孔0 ERROR、4 WARN 全为 J1 自身库丝印↔自身槽孔；顶层异器件焊盘最小间隙约0.201mm（C3–C4 等）；板边最小铜余量0.302mm、最大焊盘顶46.259 < 板顶46.8；孔位不变且在板内。P-04 17/17 通过（C2 左移0.3mm 后 Manhattan 7.973≤8、边距4.839≤5）；离线 `pcb-preflight` `ok:true, errors:0`（25 条仅 P-02 审美旧簇 WARN）。
- **未布线边界**：原生 DRC 仅 125 条 Connection Error / No Connection，**不是 DRC0**；零走线/零过孔/零铺铜/零板级文字。无新增布线、无新增铺铜。下一步布线需用户再次授权，并先补层计划、修正角机判。

---

## 15. L-119 / P-107：元件中心轴对齐经验与可执行断言（2026-12-23）

### 15.1 现有经验的边界

- 之前并非完全没有对齐经验：`docs/cli-playbook.md` P100（L-102）及 `rules/pcb-routing-rules.yaml pad_alignment`（R-04）记录了“**相连焊盘**走直线/≤2折弯时，可小幅平移无源件使焊盘中心同 x 或同 y”。那属于 **L1 电学/走线驱动**，只用于消掉走线折弯。
- 缺口：它没有回答“没有直接互连同轴要求的元件，如何为了排布整洁/读图与后续走线走廊而对齐”；`pcb-preflight.js` 也没有任何对齐断言。R3/R9 是右侧同向竖放电阻，F1/D7 是 USB 输入串联功率链路上横排的两件，旧规则不会检查它们的中心轴，故本次需要一般化为**布局整理层的对齐规则**。

### 15.2 经验规则：三层对齐理由 + 高优先级否决（P-09）

1. **L1 焊盘轴线优先（电学）**：相连焊盘能直连/≤2折弯时，先按 R-04/P100 对齐焊盘中心，消掉折弯；该层优先于纯视觉。
2. **L2 功能链/轨道中心轴**：同一电源/信号链路横排的相邻器件共用水平中心线（y），同向竖排的相邻无源件共用竖直中心线（x）。例：USB_VBUS→F1→VBUS_FUSED→D7 串联链，F1/D7 共用 y=24.351mm；右侧竖放 R3/R4/R9 共用 x=23.9497mm。它使读图方向与未来的水平/垂直通道连续，但不替代差分布线或电气邻近。
3. **L3 外观整齐**：可让同向同角色且相邻的小件成列/成行；不强制等距，不移动结构/主芯片/接口/排针去凑对齐。
4. **约束优先级不变**：L0 板内/天线 keepout → L1 P-04/走线关键度 → P-05b 焊盘/丝印/钻孔净距 → 布局密度/美观。若对齐会压焊盘、丝印、钻孔、板边、破坏 P-04 或散热/天线，**保留原位置或只走不越界的最接近位置并记录 waiver**；不得为对齐牺牲净距，更不得改旋转/极性/网络。
5. **小步可回读**：只对自由小器件平移（本次 R9 x −0.251mm，F1 y −0.25mm）；保存后重开，从焊盘包络而非库锚点计算几何中心，重跑 P-05b/接口/钻孔/preflight/DRC。

### 15.3 断言与落地（已接 `pcb-preflight.js`）

- `componentAlignmentCenter(comp)`：取该器件全部铜焊盘 AABB 并集的中心 `(cx,cy)`，避免非对称封装锚点偏差造成假不齐。
- `assertComponentAxisAlignment(groups, snap, opts)`：`axis:'x'` 检查各成员中心同 x（竖直中心线），`axis:'y'` 检查同 y（水平中心线）；返回 `{ok,groups,violations}`，违规码 `COMPONENT_AXIS_MISALIGNED`；成员缺失/轴非法/少于两件分别报错，绝不静默跳过。
- `runPcbPreflight()` 自动消费 `spec.alignmentGroups`：在 `rules/pcb-placement-rules.yaml P-09` 下输出 `P09_COMPONENT_AXIS_ALIGNED`（info）或 `P09_COMPONENT_AXIS_MISALIGNED`（ERROR，L4，可用有理由+证据的 AI waiver；不得压过 L0–L2）。默认中心轴容差 **0.01mm**；只检查显式声明组，不假装能自动判定所有“应该对齐”的关系。
- `schemas/pcb-placement-spec.schema.json` 已新增 `alignmentGroups[{id,refs[],axis,max_deviation_mm?,rationale?}]`；`rules/pcb-placement-rules.json` 同步生成；`scripts/lib/pcb-preflight.test.cjs` 覆盖正例/偏移0.111mm负例/非法axis/缺失ref；`tests/test_pcb_placement_rules.py` 覆盖真实布局读数与审计证据。

### 15.4 本次实测

- `align-l119-apply.json`：首跑只改 R9/F1，保存成功；再次运行 `changes:[]` 幂等，`before={lines:0,arcs:0,vias:0,pours:0,strings:0}`。保存→重开后 `layout-final-align.json`：36件全Top，R3/R4/R9 实际中心 x 全为 **23.9497mm**，F1/D7 实际中心 y 为 **24.35095 / 24.351mm**（差0.00005mm）。
- `layout-final-align-preflight.json`：`ok:true, errors:0`，两个 P-09 组均 `P09_COMPONENT_AXIS_ALIGNED`，P-04 仍17/17；25条 WARN 均 P-02/P-03非电学非净距。`layout-final-align-interface.json` 630/630 绿；`layout-final-align-silk.json` 跨器件丝印↔焊盘21156对、丝印↔丝印7对全绿；丝印↔钻孔0 ERROR/4 WARN仅J1自身库；顶层异器件最小焊盘间隙0.2019mm。
- `layout-final-align-drc.json`：只有125未布线Connection Error，0走线/0过孔/0铺铜/0板级文字；**不是 DRC0，未进入布线阶段**。Node预检 PASS；Python 17 tests OK。

---

## 16. P-10 相邻元件焊盘近轴候选对齐（通用化）

- 当两个元件放置方向相同（rotation 取模归一后一致；相反朝向不自动候选）且相邻焊盘在 X 或 Y 方向非常接近时，先评估能否沿该轴对齐。经验候选阈值约 1.0 mm，另轴超过阈值，按项目密度/板厂调整。
- 对齐前先核对板边/keepout、本体/焊盘/丝印/钻孔净距、电气邻近与热/可测试性；主要器件/结构/接口锚点不得随意移动；不同网不得为对齐改网表。
- 对齐后必须重布受影响网络、同步移动对应位号丝印、重建铺铜，并重跑原生 DRC、几何与丝印/位号审计；不能为对齐制造硬角或间隙违规。
- 通用机判：`scripts/audit/pcb-pad-axis-alignment-audit.py`（同向同网近轴候选 WARN、声明对齐组偏差 ERROR、反向朝向排除）；`--expect REF1:REF2:x|y` 可声明已对齐组。机械摘要见 `docs/pcb-general-practices.md` §6，项目实例见 `docs/pcb-actual-routing-lessons-L120-L150.md` §11。


## 17. L-172 布局质量硬断言（UNO 用户反馈）
- 新增通用审计 `scripts/audit/pcb-layout-quality-audit.py`：封装丝印↔焊盘/silk、STRING墨迹bbox碰撞、默认字高、功能标签覆盖、同面近位号、对称、目标尺寸、对齐组、GND独立via、等边孔距、同数排针同轴、placementOrder/priorityClass。问题→代码→旧板实测见 `docs/pcb-layout-quality-assertions.md`。
- P-05b 的 `pcb-footprint-silk-audit.py` 结果必须进入 release gate 的 `layoutQualityChecks` 硬项，不得只输出信息；布局优先级必须写进 placement plan 的每件 `placementOrder`(1..N唯一连续) + `priorityClass`，由审计验证不逆序。
- 用户反馈的12项均已有ERROR断言与单测；旧UNO板FAIL 279 errors、原releaseReady=true作废。


## 18. L-179 修复也必须遵循优先级
- 摆放与修复均按 `placementOrder/priorityClass`；布线按 `routingOrder/routingPriorityClass`。关键接口/电源/差分网优先；修复时先拆低优先级占位网，再布关键网，之后依次布其余网；不得把关键网留到最后补。
