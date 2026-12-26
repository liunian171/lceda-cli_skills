# UNO R3 原理图审计记录（L-240）

> 对象：`Arduino UNO R3 最小系统板 · 原理图`（会话 `cb6ed294`，origin=user）
> 日期：2026-12-26　方式：**全程只读**，未修改工程
> 规则来源：`rules/sch-rules.yaml`（33 条）｜正文 `docs/sch-rules.md`

---

## 1 输入证据

| 文件 | 内容 |
|---|---|
| `L240-uno-brief-detail.json` | `schematic-brief --detail`，4 页，324 KB |
| `L240-uno-frame.json` | `sch-frame-check.py` 输出（`SCH-SH-*`） |
| `L240-uno-rules.json` | `schematic-page-rules-audit.py` 输出（几何 + 原生 DRC） |

```bash
python scripts/audit/sch-frame-check.py --brief design/uno-improve/evidence/L240-uno-brief-detail.json \
  --out design/uno-improve/evidence/L240-uno-frame.json
python scripts/audit/schematic-page-rules-audit.py --brief design/uno-improve/evidence/L240-uno-brief-detail.json \
  --out design/uno-improve/evidence/L240-uno-rules.json
```

页面规模：

| 页 | 名称 | 器件 | 线组 | 可见图元 | 标题栏 |
|---|---|---|---|---|---|
| P1 | USB输入与串口 | 15 | 40 | 293 | 隐藏 |
| P2 | 电源与复位指示 | 13 | 19 | 168 | 隐藏 |
| P3 | 主控晶振排针 | 21 | 84 | 458 | 隐藏 |
| P4 | 项目明细表 | 0 | 0 | 15 | 显示 |

---

## 2 本轮修掉的工具缺陷（4 项）

这一轮的主要产出其实是**工具修复**：UNO R3 一次暴露了 4 个判据/实现错误。

| # | 缺陷 | 修前命中 | 修后 | 依据 |
|---|---|---|---|---|
| 1 | `texts[]` 实际用 `content` 字段，代码读 `text` → 名称 `None` 且 `visible` 过滤失效 | 22 条 `SCH-SH-02` error | 0 | 真实 brief 字段实测 |
| 2 | 安全区阈值照抄 ref `x≥35 y≤785` 并判 error | 同上 22 条 | 0 | UNO 页标题在 (28~30, 795) 属正常排版 |
| 3 | `SCH-SH-03` 在标题栏隐藏时仍判（降为 warn） | 58 条 warn | 0 | **用户确认：标题栏隐藏后该区域自由** |
| 4 | `LOCAL_NET_NOT_SHARED_TREE` 只认导线树，不认「标签分段连接」 | 31 条 error | 1 条 | `USB_DN` 4 个脚各拉短线接同名 label，合法画法 |

对应改动：

- `sch-frame-check.py`：`texts.content` 兼容；`SCH-SH-02` 改为「出图框 = error（x∈[0,1170] y∈[0,825]）」；新增 `SCH-SH-07`「建议留白 = warn」；`SCH-SH-03` 在 `showTitleBlock=false` 时**整条跳过**。
- `schematic-page-rules-audit.py`：`LOCAL_NET_NOT_SHARED_TREE` 增加「≥2 个同名可视连接点（旗标/可见标签）即豁免」。
- 规则总数 32 → **33**（新增 `SCH-SH-07`）。

合计命中：**141 → 53**，其中 error：**43 → 15**。

---

## 3 当前结果

### 3.1 图框层（`SCH-SH-*`）—— 已全绿

```
SCH-SH-07 warn 22   （建议留白不足，仅提示）
SCH-SH-04 warn  4   （页名中文）
SCH-SH-06 warn  3   （P1/P2/P3 标题栏隐藏）
SCH-SH-05 info  1   （P4 空页）
error: 0            → sch-frame-check 退出码 0
```

`SCH-SH-04`（页名写成中文）与 `SCH-SH-06`（标题栏隐藏）属**待你确认是否采纳**的规范项，不影响判定。

### 3.2 几何层 —— 15 error + 8 warn

| 规则 | 数量 | 级别 | 判定 |
|---|---|---|---|
| `SINGLE_PIN_FLAG_FOLDED` | 12 | error | **待定**：折线接旗标，是错还是风格？ |
| `CAP_GND_FLAG_NOT_SHARED` | 1 | error | 真问题 |
| `CAP_GND_FLAG_NOT_CENTERED` | 1 | error | 真问题 |
| `LOCAL_NET_NOT_SHARED_TREE` | 1 | error | 待查 |
| `DECOUPLING_CAP_TOO_FAR` | 6 | warn | 启发式 |
| `LABEL_OVER_PIN` | 2 | warn | 真问题 |

---

## 4 需要处理的具体问题

### 4.1 P1 同排两颗电容地旗标未共用/未居中（error ×2）

```
y=285  caps=2  gndFlags=2  x=990..1060
center=1025.0  flags=[990, 1060]
```

两颗同排电容各挂一个地旗标，且没有一个落在中心 1025。规范要求同排共用一颗居中地旗标。

### 4.2 P1 标签压引脚（warn ×2）

```
PWR_LED  @760,480  压 LED1.2
D13_LED  @995,310  压 LED2.1
```

### 4.3 P1 `CH_V3` 可视连接不足（error ×1）

```
net=CH_V3 pins=2   （C1.1 与 U2.4）
```

现有 1 个 group：`(640,320)` 空端 + label `CH_V3`，另一端接 `U2.4`。`C1.1` 侧没有挂到任何线或标签 → 可视连接只有 1 处，达到「≥2 才行」的下限之外。需人工确认 C1.1 是否漏连。

### 4.4 晶振负载电容离引脚过远（warn ×6 中的 3 条）

```
P3  C3.1 → XTAL1  曼哈顿 525
P3  C4.1 → XTAL2  曼哈顿 380
P1  C7.1 → +3V3   曼哈顿 190
```

晶振负载电容按惯例应贴近 MCU 的 XTAL 脚，525/380 单位偏大，值得目检确认是不是布局问题。

### 4.5 待你拍板：`SINGLE_PIN_FLAG_FOLDED`（12 条 error）

`GND segs=2/5`、`+5V segs=3`、`VBUS_IN segs=2` —— 单脚到单旗标用了折线而非一段直线。ref 规范要求直线，属可读性项。

- 保留 error：这页会有 12 条必须在报告里解释的硬错
- 降为 warn：与 `CAP_POLARITY_INVERTED` 的处理一致（可读性项不阻断）

---

## 5 结论

- 图框层：**干净**（0 error）。
- 几何层：15 error 中 **12 条是同一个待定风格项**；去掉它后只剩 3 条确定性错误（2 条电容地旗标 + 1 条 CH_V3）。
- 本轮没有对工程做任何写操作；以上全部可由 `L240-*.json` 复算。
