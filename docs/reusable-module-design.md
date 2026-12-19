# 复用模块设计与 Skill 内置引导（Reusable Module Design Guide）

| 项 | 值 |
|---|---|
| 文档编号 | REQ-MOD-001 |
| 版本 | v0.1 草案（2026-12-20） |
| 状态 | 调研/设计参考；**不是执行授权**；未触发 EDA 写操作 |
| 用途 | 后续设计“可复用原理图模块库 + Skill 内置模块设计引导”时的总参考 |
| 相关文档 | [`competition.md`](competition.md)、[`generic-schematic-format.md`](generic-schematic-format.md)、[`cluster-to-pages-design.md`](cluster-to-pages-design.md)、[`usb-interface-wiring.md`](usb-interface-wiring.md)、[`AGENTS.md`](../AGENTS.md)、[`cli-playbook.md`](cli-playbook.md) |

> 本文回答四个问题：**文档现在要求什么、外部工具怎么做、仓库已有什么可复用经验、将来 Skill 里应该怎样内置模块设计引导。**
> 文中“建议/提议”均为待讨论方案，不等于已经实现或已经验收。

---

## 1. 结论先行

建议将来的 Skill 采用 **“文字引导 + 结构化规格 + 可选脚本”三层结构**：

1. **文字引导（`guide.md`）**：模块定位、适用/不适用场景、变体选择、设计步骤、参数计算、版图规则、验收清单、失败模式。**这是主体，不能只写脚本。**
2. **结构化规格（`module.json`）**：给检索、校验、实例化和生成器读取的机器可读契约，包含端口、参数、拓扑、布局、验收。
3. **可选脚本（`generator.src.js`）**：只对高频、稳定、需要参数化/批量实例化的模块提供；脚本是规格的实现，不是规格本身。

模块库应成为现有通用原理图流水线的“可复用积木层”，而不是另起一套流程。

---

## 2. 当前仓库已有的要求和经验

### 2.1 `docs/competition.md` 的目标要求

[`competition.md`](competition.md) 已把“复用模块库”列为能力 ③：

| 要求 | 文档位置/表述 |
|---|---|
| 定位 | 常见单元（LDO 电源、USB-C 输入、复位、LED 指示、TB6612 驱动…）→ **可检索、可实例化的模块** |
| 模块要素 | **端口定义、锚点 + 相对坐标(Δ)、朝向规则、自检脚本** |
| 实例化验收 | **DRC 0 + 网表符合预期** |
| 数量目标 | 至少 **2 个复用模块**可被检索并正确实例化到新工程 |
| 测试案例 | A：LDO 模块实例化；C：多模块拼装 + 增量连线 |
| 早期节奏 | 第 1~2 周：定复用模块格式，做 2 个样板模块（LDO、USB-C 或复位） |

这部分目前是**目标与验收口径**，还没有对应的模块规范/模块目录落地。

### 2.2 通用原理图流水线已经提供了骨架

当前工作区已有 [`generic-schematic-format.md`](generic-schematic-format.md) 及其配套 `schemas/`、`scripts/design/`、`tests/`、`examples/`（**这些文件属于并行工作，本文不修改它们**），主线是：

```text
requirements → selection → wiring-plan (cluster-spec) → cluster generator → EDA apply JS
                                      └──▶ page-plan（簇→页）
```

其中：

- `lceda-requirements-v1`：需求、电源轨、功能、接口、约束；
- `lceda-selection-v1`：器件、料号、引脚（相对符号偏移）、BOM、选型理由；
- `lceda-cluster-spec-v1`：单簇的器件/网络/导线/netflag/标签/分区框；
- `lceda-wiring-plan-v1`：多个 cluster-spec 的集合；
- `lceda-cluster-to-pages-v1`：簇→页计划；
- `scripts/design/cluster_generator.py` / `scripts/templates/cluster-apply.src.js`：簇级生成器；
- `scripts/design/schema_validate.py`：离线 schema/语义/跨文件校验。

**关键边界**：格式和校验通过 ≠ 可写入 EDA；写入仍需 preflight、用户确认、副本操作、写后验收。

### 2.3 现有可复用的原理图经验

| 资产 | 可借鉴内容 |
|---|---|
| [`AGENTS.md`](../AGENTS.md) 硬约束 14~21 | 标签成列、netflag、WIRE 组语义、电容朝向、生成期断言、生成器优先、多分支标签 stub |
| [`docs/usb-interface-wiring.md`](usb-interface-wiring.md) | 最接近“模块指南”：引脚→网络表、相对锚点 Δ、共享 netflag 组、标签列、复用流程、坑 |
| [`docs/cluster-to-pages-design.md`](cluster-to-pages-design.md) | 功能簇→多图页的边界、page-plan、验收；可作为模块边界/分页的参考，但不是模块规格 |
| [`scripts/lib/preflight.js`](../scripts/lib/preflight.js) | 落盘前断言库 |
| [`scripts/templates/cluster-generator.src.js`](../scripts/templates/cluster-generator.src.js) | 整簇生成器模板 |
| [`scripts/build/uno-c4c5-apply-p2.src.js`](../scripts/build/uno-c4c5-apply-p2.src.js)、[`uno-c1c6-opt-apply-p1.src.js`](../scripts/build/uno-c1c6-opt-apply-p1.src.js) | 实际整簇生成器样例（UNO 专用） |
| [`scripts/audit/snapshot.js`](../scripts/audit/snapshot.js)、[`wire-audit.js`](../scripts/audit/wire-audit.js)、[`wire-graph-audit.js`](../scripts/audit/wire-graph-audit.js)、[`check-coincide.js`](../scripts/audit/check-coincide.js)、[`round-accept.py`](../scripts/audit/round-accept.py) | 验收链 |

### 2.4 目前缺什么

- 没有 `modules/` 模块目录、`index.json`、`module.json` 规格；
- 没有 `SKILL.md` 主入口和模块设计引导；
- 没有模块实例化/模块级校验脚本；
- 没有跨工程实例化证据；
- 现有 UNO 生成器仍绑定 UNO 坐标/UUID/页面，不是参数化模块；
- 没有系统回答“模块定位、适用场合、何时使用、如何设计”的文档。

---

## 3. 外部工具做法与启发

以下为 2026-12-20 检索结果，只作为设计参考；工具能力以各自当前版本为准。

### 3.1 嘉立创EDA专业版：复用模块

官方文档：

- [复用模块（新建）](https://prodocs.lceda.cn/cn/reuse-block/file-new-reuse-block/index.html)
- [放置复用模块](https://prodocs.lceda.cn/cn/reuse-block/place-reuse-block/)

文档要点：

- 复用模块可把已完成设计的工程封装为**仅包含输入/输出引脚**的模块，使用者无需关注内部实现细节；
- 复用模块可包含原理图和 PCB；
- 顶部菜单栏放置的复用模块仅用于当前工程，底部元件库可调用已新建的复用模块；
- 放置后模块内器件会带有复用模块相关属性，用于后续 PCB 布局布线/模板更新。

启发：

1. 模块应以**端口/接口**为边界；
2. 模块需要**名称、描述、分类、版本、预览**等目录信息；
3. 需要区分“仅原理图模块”和“原理图+PCB 模块”；
4. **本仓库尚未验证** CLI/API 能否创建/读取/实例化 EasyEDA 原生复用模块；不能假设可直接自动化。可以先用自己的 `module.json` + 生成器，把 EasyEDA 原生复用块作为将来的可选后端。

### 3.2 Altium Designer：Reuse Blocks / Snippets

官方文档：

- [Working with Reuse Blocks & Snippets](https://www.altium.com/documentation/altium-designer/schematic/design-reuse/reuse-blocks-snippets)
- [Design Reuse 总览](https://www.altium.com/documentation/altium-designer/schematic/design-reuse)

要点：

- **Reuse Block** 可同时包含原理图与 PCB 物理实现；
- **Schematic Snippet / PCB Snippet** 是从已选电路保存的片段；
- 支持在 Design Reuse 面板中按名称/描述搜索、过滤、组织；
- 可查看描述、版本/作者/时间等元数据；
- 可将复用内容作为 Sheet Symbol 放入自动生成的子图页。

启发：

1. 模块目录应有**描述、标签、版本、成熟度**；
2. 区分“有接口、有验收的模块”与“原始片段”；
3. 模块的交付物可能不只是原理图，还可以带 PCB 参考布局；本项目当前先聚焦原理图。

### 3.3 KiCad：Hierarchical Sheets

官方文档：

- [KiCad Schematic Editor 文档](https://docs.kicad.org/9.0/en/eeschema/eeschema.html)

要点：

- 层次子图通过 **hierarchical labels / sheet pins** 定义对外接口；
- 子图可被多个地方复用，内部实现与上层接口分离。

启发：

- 模块的“端口”可以先映射为**全局同名网络标签/netflag**（本仓库当前扁平多图页工程没有层次图页）；
- 将来若接入层次图，模块端口可自然映射为 sheet pin/hierarchical label；
- 不管底层用哪种 EDA 表达，**端口契约**都应独立存在于 `module.json`。

### 3.4 行业资料的共同点

- 模块复用不仅是“复制图元”，还要有**接口、版本、验证、复用流程**；
- 复用块应有可检索的目录信息；
- 复用前要检查场景/条件，复用后要验证连接与电气约束。

---

## 4. 建议的 Skill 目录结构

```text
skills/
  schematic-design/
    SKILL.md
    references/
      module-authoring.md       # 如何编写新模块
      module-spec.md            # 模块字段/校验规则
    modules/
      index.json                # 模块目录：检索/筛选/成熟度
      reset/
        guide.md                # 文字设计引导（主体）
        module.json             # 机器可读规格
        generator.src.js        # 可选：参数化生成器
        tests/                  # 可选：模块级测试/fixture
      ldo/
        ...
      usb-c/
        ...
    scripts/
      module/
        validate-module.js      # 规格/字段校验（建议）
        search-modules.js       # 按场景/标签检索（建议）
        instantiate-module.js   # 端口映射/生成入口（建议）
```

> 上述 `scripts/module/*` 为建议命名，当前不存在。不要把它当成已实现能力。

### `SKILL.md` 应写清的使用协议

当用户提出一个原理图需求时，AI 按以下顺序工作：

1. 读需求，抽取功能、电源轨、接口、约束；
2. 在 `modules/index.json` 按 `category/tags/useWhen` 搜索候选模块；
3. 读取候选模块的 `guide.md`，检查 `useWhen/avoidWhen/prerequisites`；
4. 若没有合适模块，回退到通用原理图流程（`generic-schematic-format.md`）；
5. 选定变体与参数，读取 `module.json.ports` 做端口映射；
6. 若模块提供生成器，按生成器步骤执行；否则按通用流程生成；
7. 运行 schema 校验、preflight、写入副本、回读验收；
8. 把本次实例化结果/坑回写模块证据或 `docs/pending-flows.md`。

---

## 5. `guide.md` 模板（文字引导）

每个模块的 `guide.md` 建议使用以下结构：

```markdown
# <模块名>

## 一句话定位
用一句话说明：解决什么问题，适合谁。

## 适用场景
- 场景 A：...
- 场景 B：...

## 不适用场景
- ...

## 前置条件
- 供电/电压/电流
- MCU/接口/极性
- 器件库/封装
- 其他模块依赖

## 变体与选择
| 变体 | 何时使用 | 何时不用 | 关键参数 | 取舍 |
|---|---|---|---|---|

## 设计输入
- ...

## 拓扑与端口
- 端口表
- 必须连接
- 禁止连接

## 参数计算与选型
- 公式/依据
- 默认值/范围
- 器件选型要求

## 版图与可读性规则
- 锚点/相对坐标
- 器件朝向
- 标签成列/成行
- Power/Ground netflag
- 框/留白

## 生成/实例化步骤
1. ...
2. ...

## 验收清单
- 端口连接符合预期
- 期望 netMap
- DRC 0
- 几何/重合审计 0
- renderRegion 目检
- 跨工程实例化（可复用时）

## 失败模式与限制
- ...

## 参考与证据
- 数据手册/参考设计
- 本仓库实测记录
- 外部工具文档
```

### 写“定位/场合/何时使用”的规则

每个模块必须至少回答：

1. **它是什么**：一句话定位；
2. **给谁用/在哪用**：目标场景；
3. **什么时候用**：`useWhen`；
4. **什么时候不用**：`avoidWhen`；
5. **有什么变体**：不要把一个模块写成唯一电路；
6. **需要什么前置条件**；
7. **关键取舍**：成本、面积、功耗、精度、复杂度、风险；
8. **怎么验证**：验收清单。

---

## 6. `module.json` 建议字段

> 这是建议规格，尚未成为正式 schema；后续应单独讨论并落到 `schemas/module.schema.json`（文件名待定）。

### 6.1 身份与目录

```json
{
  "schema": "lceda-module-v1",
  "id": "reset.dtr_button",
  "name": "DTR 自动复位 + 按键复位",
  "category": "reset",
  "version": "0.1.0",
  "status": "draft",
  "tags": ["mcu", "reset", "dtr", "button"],
  "summary": "一句话定位",
  "source": {
    "origin": "UNO R3 复位簇 / 参考设计",
    "evidence": ["..."]
  }
}
```

`status` 建议取值：

- `draft`：只有文字/拓扑，未实测；
- `verified`：在至少一个真实工程中验证；
- `reusable`：至少在第二个工程/空白页成功实例化；
- `scripted`：有稳定生成器 + preflight + 测试。

### 6.2 定位与场景

```json
{
  "positioning": "为低电平复位 MCU 提供手动复位与串口 DTR 自动复位。",
  "useWhen": [
    "MCU 复位为低有效",
    "有 USB-UART 桥且 DTR 可用",
    "需要手动复位按键"
  ],
  "avoidWhen": [
    "MCU 复位为高有效且无外部反相",
    "需要精确掉电检测/电压监控",
    "系统对复位毛刺/延时要求严格且未做验证"
  ],
  "prerequisites": [
    "目标供电轨电压范围明确",
    "MCU 复位引脚极性/阈值明确",
    "下载器 DTR 极性/时序明确"
  ],
  "variants": ["dtr_button", "rc_power_on", "button_only", "supervisor"]
}
```

### 6.3 端口（Ports）

```json
{
  "ports": [
    {
      "name": "RESET",
      "direction": "output",
      "electricalType": "active-low-reset",
      "required": true,
      "description": "接到目标 MCU 的复位引脚",
      "defaultNet": "RESET"
    },
    {
      "name": "DTR",
      "direction": "input",
      "electricalType": "digital",
      "required": false,
      "description": "来自 USB-UART 的 DTR/自动复位控制"
    },
    {
      "name": "+5V",
      "direction": "power",
      "electricalType": "power",
      "required": true
    },
    {
      "name": "GND",
      "direction": "ground",
      "electricalType": "ground",
      "required": true
    }
  ]
}
```

端口至少要写清：**名称、方向、电气类型、是否必需、说明、默认网络名**。可选字段：`anchor`、`maxCurrent`、`voltageRange`、`note`。

### 6.4 参数

```json
{
  "parameters": [
    {
      "name": "R_pullup",
      "symbol": "R_pullup",
      "unit": "Ω",
      "default": "10k",
      "allowed": ["4.7k", "10k", "47k", "100k"],
      "rationale": "按 MCU 复位引脚电流/抗噪要求与数据手册确定",
      "source": "datasheet/application note"
    },
    {
      "name": "C_coupling",
      "symbol": "C_dtr",
      "unit": "F",
      "default": "100nF",
      "allowed": ["10nF", "100nF", "1uF"],
      "rationale": "DTR→RESET 脉冲耦合，按目标复位脉宽/下载时序验证"
    }
  ]
}
```

参数必须有**依据**，不能只给一个默认值。无证据时写 `unresolved`。

### 6.5 拓扑、网络与器件

```json
{
  "topology": {
    "summary": "R5 上拉 RESET 到 +5V；C5 串接 DTR→RESET；SW1 按键 RESET→GND",
    "expectedNets": {
      "RESET": ["R5.1", "C5.2", "SW1.1", "SW1.2"],
      "DTR": ["C5.1"]
    },
    "constraints": [
      "C5 是串联耦合，不是 RESET 对地电容",
      "按键与上拉/耦合电容的拓扑按变体区分"
    ]
  },
  "components": [
    {
      "role": "pull-up",
      "partKey": "RES_10K",
      "quantity": 1,
      "selection": "10kΩ，0603/0805 视功耗/布局",
      "alternatives": []
    }
  ]
}
```

### 6.6 布局与可读性

```json
{
  "layout": {
    "anchor": "模块基准点（建议用主要器件中心或端口中心）",
    "coordinateSystem": "relative",
    "components": {
      "R5": {"x": 0, "y": 80, "rotation": 0},
      "C5": {"x": 0, "y": 0, "rotation": 270}
    },
    "orientationRules": [
      "去耦/滤波电容竖直",
      "电阻横向",
      "Power/Ground netflag 按硬约束 15/17"
    ],
    "labelRules": [
      "同列/同行等距",
      "多分支标签用专用 stub",
      "标签不压器件/导线"
    ],
    "boxRule": "模块内容在分区框内留边距"
  }
}
```

注意：现有 `lceda-cluster-spec-v1` 的坐标是**绝对坐标 + 5 栅格**；模块规格应保存**相对坐标**，由实例化层转换到目标锚点，并保持 5 栅格。

### 6.7 生成与验收

```json
{
  "generation": {
    "targetSchema": "lceda-cluster-spec-v1",
    "emits": ["selection", "wiring-plan"],
    "refPrefix": "RESET_",
    "portBinding": "ports[].defaultNet 可被目标工程网络覆盖",
    "collisionPolicy": "ref/网络冲突先报错，不自动改名",
    "idempotent": true
  },
  "acceptance": {
    "portCheck": "每个必需端口已连接且方向/类型符合",
    "netMap": "与 expectedNets 一致",
    "drc": 0,
    "geometry": "overlap/tJunction/endpoint/crossing/midCross=0",
    "coincide": "ok",
    "render": "renderRegion 目检无压线/压字",
    "crossProject": "reusable 级别至少一个第二工程实例"
  }
}
```

---

## 7. 与现有通用原理图流水线的关系

### 7.1 建议的分层

```text
需求（requirements）
   ↓
模块库（module guide + module.json）
   ↓ 选择模块/变体、绑定端口、填参数
选型（selection） + 布线计划（wiring-plan / cluster-spec）
   ↓
簇级生成器 → EDA apply JS
   ↓
schema 校验 → preflight → 写盘 → 回读/DRC/几何/渲染验收
```

模块库不是替代 `requirements → selection → wiring-plan`，而是为这些阶段提供**可复用的模板/约束/知识**。

### 7.2 字段映射建议

| 模块字段 | 现有流水线落点 |
|---|---|
| `ports` | `selection.nets` / `cluster.nets` 的网络名与成员映射 |
| `components` 模板 | `selection.components`（ref/role/partKey/pins/name/reason/source） |
| `components` + `layout` | `cluster-spec.components`（ref/partKey/name/x/y/rotation/pins） |
| `topology.expectedNets` | `cluster-spec.nets` |
| `wires/flags/labels` 模板 | `cluster-spec.wires/flags/labels`（相对坐标 → 目标锚点绝对坐标） |
| `parameters` | selection 的器件值/料号选择、cluster 的器件属性 |
| `acceptance` | `schema_validate` + `preflight` + `wire-audit`/`wire-graph-audit`/`check-coincide`/`round-accept`/`renderRegion` |

### 7.3 两个必须遵守的边界

1. **模块规格校验通过 ≠ 可写入 EDA**：仍需 `scripts/lib/preflight.js` 生成期断言、副本操作、用户确认、写后回读验收；
2. **不要绕过已有审计**：`schema_validate.py` 是离线格式/语义闸；`wire-audit.js`/`wire-graph-audit.js`/`round-accept.py` 等仍是写入后的硬证据。

---

## 8. 示例：复位模块（用于说明写法，不是唯一方案）

当前 UNO R3 的 P2 第 4 簇是“复位电路 · SW1”，成员 `SW1/R5/C5`。当前实现是 **DTR 自动复位 + 手动按键 + 上拉** 的组合：

| 项 | 当前 UNO 实现 |
|---|---|
| R5 | 10kΩ，`R5.2 → +5V`，`R5.1 → RESET` |
| C5 | 100nF，`C5.1 → DTR`，`C5.2 → RESET`（串联耦合） |
| SW1 | TS-1187A-B-A-B；`SW1.1/1.2 → RESET`，`SW1.3/1.4 → GND` |
| RESET 成员 | `C5.2`、`R5.1`、`SW1.1`、`SW1.2`、`U1.29`、`J2.3`、`J6.5` |
| DTR 成员 | `C5.1`、`U2.13` |

> **L-077 更正（2026-12-20）**：本节 SW1.1/SW1.2 两臂并线来自 UNO R3 历史实测，只作历史参考；四脚轻触按键 1–2、3–4 各为内部短接组，新的内部短接按键规范按 AGENTS 17 每组只取一个代表脚入网、余脚显式 NC，不得外部并线或照抄本节两臂拓扑。ESP32-C3 的最小系统板实例与实测见 `docs/build-journal-esp32c3-minimal.md`。

> 注意：`U2.13` 属于 **DTR**，不是 RESET；它通过 `C5.1 → C5.2` 耦合到复位网络。当前 `AGENTS.md` 约束 21 的示例句把 `U2.13` 混入 RESET 列举，后续应更正。模块规格以实测 `netMap` 为准。

### 复位模块可讨论的变体

| 变体 | 典型场景 | 何时用 | 何时不用 |
|---|---|---|---|
| 按键 + 上拉 | 简单 MCU 手动复位 | 只需人工复位、对掉电检测无要求 | 需要精确阈值/掉电检测 |
| RC 上电复位 | 简单 MCU 上电复位 | 电源上升可控、复位时序要求不严 | 电源缓慢/噪声大、需要精确阈值 |
| DTR 耦合自动复位 | Arduino 类 USB-UART 下载 | 下载器有 DTR、bootloader 支持 | MCU 不支持自动复位/下载器无 DTR |
| 专用 Supervisor/复位 IC | 高可靠 MCU 系统 | 需要精确阈值、掉电检测、延时 | 成本/面积敏感、简单场景 |

**以上变体是后续讨论建议，不是当前文档已经规定的唯一设计。** 模块设计时应把“变体选择树”写进 `guide.md`，把每个变体的拓扑/参数/端口/限制写清。

### 复位模块的端口示例

| 端口 | 方向 | 说明 |
|---|---|---|
| `+5V` | power | 上拉电源（具体电压按变体/目标系统） |
| `GND` | ground | 参考地 |
| `RESET` | output | 到 MCU 复位脚，低有效/高有效按变体声明 |
| `DTR` | input | 可选；来自 USB-UART 的自动复位输入 |

具体是否把按键、指示灯、去抖电容作为端口，取决于变体和模块边界；应在 `guide.md` 中明确。

---

## 9. 模块成熟度与验收

建议用成熟度而不是“写完就完成”：

| 级别 | 定义 | 最低证据 |
|---|---|---|
| `draft` | 文字/拓扑/参数草案 | `guide.md` + `module.json` |
| `verified` | 在真实工程中验证过一次 | 快照/netMap/DRC/几何/渲染 |
| `reusable` | 在第二个工程/空白页成功实例化 | 端口映射 + 第二工程证据 |
| `scripted` | 有稳定生成器 + preflight + 测试 | 生成器、测试、重复运行证据 |

模块级验收至少包括：

1. **端口检查**：必需端口都已连接，方向/类型符合；
2. **网表**：`netMap` 与 `expectedNets` 一致，或差异可逐条解释；
3. **DRC**：0 或仅允许项；
4. **几何**：overlap/tJunction/endpoint/crossing/midCross 0；
5. **重合**：引脚/标签无重合；
6. **渲染**：`renderRegion` 目检无压线/压字；
7. **跨工程**：`reusable` 级别至少一个第二工程实例；
8. **文档回写**：参数、失败模式、证据、版本变更记录。

---

## 10. 建议的落地顺序

1. **先定规格，不急着写很多脚本**：确定 `module.json` 字段、`guide.md` 模板、模块目录结构；
2. **做一个试点模块**：复位模块最合适，因为已有 UNO R3 实测实现、E30 生成器和验收证据；
3. **再做第二个样板**：LDO 或 USB-C，满足“至少 2 个复用模块”的目标；
4. **最后脚本化**：当模块规格稳定、有跨工程实例后，再把高频模块做成 `generator.src.js`；
5. **接入 Skill**：写 `SKILL.md` 和 `references/module-authoring.md`，让 AI 按“搜索 → 读 guide → 检查条件 → 绑定端口 → 生成/实例化 → 验收”使用。

### 建议的最小交付物（后续任务）

- `docs/reusable-module-design.md`（本文）
- `modules/index.json`（目录/标签/成熟度）
- `modules/reset/guide.md`
- `modules/reset/module.json`
- 可选：`modules/reset/generator.src.js`
- 可选：`schemas/module.schema.json` + `scripts/module/validate-module.js`
- 测试：至少一个模块的 schema/端口/实例化验收案例

---

## 11. 待讨论/待拍板问题

1. **模块粒度**：一个模块 = 一个功能簇，还是允许一个模块包含多个 cluster/多页？
2. **与现有 schema 的关系**：`module.json` 是新 schema，还是 `cluster-spec` 的扩展？建议先独立 `lceda-module-v1`，实例化后再产出 `lceda-cluster-spec-v1`。
3. **变体表达**：一个模块多个 `variants`，还是每个变体单独 ID（如 `reset.dtr_button`、`reset.rc_power_on`）？建议用 `module.id + variant` 组合，避免一个 JSON 过胖。
4. **首个试点**：复位、LDO 还是 USB-C？建议复位。
5. **脚本化时机**：第一版先只做文字 + JSON，还是复位直接带生成器？建议先文字 + JSON，稳定后再脚本化。
6. **底层后端**：先用自己的 `module.json` + 生成器，还是研究 EasyEDA 原生复用模块 API？建议先自有格式，原生复用模块作为可选后端。
7. **跨工程验证目标**：空白工程、UNO 副本，还是 USB 拓展坞副本？需要用户确认。
8. **模块版本/兼容性**：模块升级后，旧工程实例如何记录版本和迁移？
9. **器件目录/选型证据**：模块参数如何引用 `scripts/design/catalog/parts.json` 与真实立创料号，缺证据如何标 `unresolved`？
10. **文档更正**：`AGENTS.md` 约束 21 中 `U2.13` 归入 RESET 的示例句应按实测网表更正。

---

## 12. 参考

### 仓库内

- [`docs/competition.md`](competition.md)：复用模块库的目标/验收/案例/节奏
- [`docs/generic-schematic-format.md`](generic-schematic-format.md)：通用原理图流水线数据格式
- [`docs/cluster-to-pages-design.md`](cluster-to-pages-design.md)：簇→页整理设计要求
- [`docs/usb-interface-wiring.md`](usb-interface-wiring.md)：最接近模块指南的现有文档
- [`AGENTS.md`](../AGENTS.md)：硬约束 14~21
- [`scripts/README.md`](../scripts/README.md)：审计/生成/修复脚本清单
- [`docs/execution-plan.md`](execution-plan.md)、[`docs/pending-flows.md`](pending-flows.md)、[`docs/cli-playbook.md`](cli-playbook.md)：执行表/问题登记/经验方法

### 外部

- [嘉立创EDA专业版 · 复用模块（新建）](https://prodocs.lceda.cn/cn/reuse-block/file-new-reuse-block/index.html)
- [嘉立创EDA专业版 · 放置复用模块](https://prodocs.lceda.cn/cn/reuse-block/place-reuse-block/)
- [Altium Designer · Working with Reuse Blocks & Snippets](https://www.altium.com/documentation/altium-designer/schematic/design-reuse/reuse-blocks-snippets)
- [Altium Designer · Design Reuse](https://www.altium.com/documentation/altium-designer/schematic/design-reuse)
- [KiCad Schematic Editor 文档](https://docs.kicad.org/9.0/en/eeschema/eeschema.html)

---

## 13. 状态

- 本文只做调研/设计参考，**未改 EDA 工程、未实现模块库、未新增 E 编号**；
- 后续若开始实现，应先由用户选定试点模块与规格方案，再按“执行 → 审查”流程推进；
- 若与 `generic-schematic-format.md` 的 schema 发生冲突，以通用格式的现有契约为准，并在本文件记录差异。
