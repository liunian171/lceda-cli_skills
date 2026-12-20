# scripts/design/ — 通用簇级原理图流水线

本目录把 UNO R3 项目内沉淀的绘图经验抽成**与具体工程无关**的输入格式和可执行阶段。
所有阶段都是离线 Python（不调用 EDA 写接口），生成结果再由 `cluster_generator.py` 转成单簇
`apply` JS，供人工 review 后在副本上执行。

## 阶段与入口

| 阶段 | 输入 → 输出 | 入口 |
|---|---|---|
| 需求 → 选型 | `lceda-requirements-v1` → `lceda-selection-v1` | `requirements_to_selection.py` |
| 选型 → 布线 | selection(+connections) → `lceda-wiring-plan-v1`（每簇一个 `lceda-cluster-spec-v1`） | `selection_to_wiring.py` |
| 簇 → 页 | clusters/wiring-plan → `lceda-cluster-to-pages-v1` | `cluster_to_pages.py` |
| 簇 → EDA apply | 一个 cluster spec → `.src.js`（可 compose 成 `.js`） | `cluster_generator.py` |
| 总编排 | requirements → 上述全部 + 每簇 spec/JS | `run_pipeline.py` |
| 格式校验 | 全部 JSON 文档 + 跨文件一致性 | `schema_validate.py` |

## 快速运行

```bash
# 端到端：需求→选型→布线→分页→每簇 apply JS
python scripts/design/run_pipeline.py \
  --requirements examples/pipeline/ldo-led/requirements.json \
  --out-dir examples/pipeline/ldo-led

# 簇→页 + 每簇生成（UNO-like，使用已抽取的簇分配）
python scripts/design/run_pipeline.py \
  --requirements examples/requirements/uno-like.json \
  --cluster-assign examples/uno-r3/generic/uno-r3.clusters.json \
  --out-dir examples/pipeline/uno-like-clustered

# 只校验一个文件/目录（目录不递归，可传多个路径）
python scripts/design/schema_validate.py examples/requirements examples/selection
```

## 输入约定（详见 `docs/generic-schematic-format.md`）

- `pins[].x/y` 是**未旋转**符号偏移；世界坐标 = 元件锚点 + R_ccw(rotation)·pin。
- 一个 `cluster` 的 `wires` 中每个条目是一棵连通树；`segments` 为 `[x1,y1,x2,y2]` 列表，端点落 5 栅格。
- `nets[].members` 用 `REF.pin`；每个 pin 只属于一个 net。
- 电源/地用 `flags`（`Power`/`Ground`/`AnalogGround`/`ProtectGround`），信号网用 `labels`。
- **电容极性按 world pin 判定（L-077）**：`selection_to_wiring` 对 `kind=cap` 保持竖直
  （`rotation` 90/270），并让 **pin 1 在屏幕上方（world y 更大）**：按未旋转符号的
  `pin1.x`/`pin2.x` 相对位置选——pin 1 在左（`pin1.x < pin2.x`，本库
  `pin1=(-20,0)`/`pin2=(20,0)`）用 **rot270**（`R270(-20,0)=(0,+20)`，pin 1 在上、pin 2 在下）；
  pin 1 在右（`pin1.x > pin2.x`）用 **rot90**。不再默认 rot90（旧默认会把本库电容 pin 1 放到
  `(0,-20)` 屏幕下方、GND 在上）。省略 rotation 或请求 0/180 都归一为正确的朝上竖直方向；
  显式请求 90/270 但方向反极性的（如本库电容请求 90）会被纠正为朝上方向，并在 `warnings[]`
  记一条 `cap_polarity_corrected`（含 `ref/requested/rotation`），不产生反极性输出、不进
  `unresolved`。缺 pin 1/2 或 `pin1.x == pin2.x`（如合成例子中本来已竖直的 `(0,-15)/(0,15)`）
  没有左右信息，保留兼容回退：显式 90/270 保留，否则 90。电阻/二极管/LED 0/180；
  `validate_plan` 会检查该 pin1-up 方向，`cluster_generator` 落盘前另有极性断言（见其实现）。
- **netflag 自动放置（L-077）**：特殊网每簇恰 1 个 flag。flag 的 `rot` 按锚点处**最后一段来线**
  选，使符号本体在来线反侧：竖直来线时 `Power` rot0 本体 +y（朝上）/ rot180 本体 −y（朝下）；
  `Ground`/`AnalogGround`/`ProtectGround` rot0 本体 −y / rot180 本体 +y；水平来线保持默认竖直
  rot0（本体与来线垂直）。即线在锚点下方→本体朝上（Power rot0 / Ground 类 rot180）；线在锚点
  上方→本体朝下（Power rot180 / Ground 类 rot0）。**单脚 + 单 flag** 的 WIRE 组固定为一条与引脚
  同 x 或同 y 的正交直线段（默认 20 单位，长度 ≥20，两端恰为引脚与 flag），不产生无理由折线；
  无法直放时该网进 `unresolved`（`flag_placement_failed`），不会退化成折线。多脚电源/地树由
  树上引一条直线 stub 挂 flag（必要时直接把 flag 放到已有空闲线端），同样按来线选 rot。`validate_plan` 对
  flag 本体同侧/水平来线非 rot0、单脚直连的多段或过短 stub 报错。
- **L-079 可读性静态检查**：`cluster_generator.py` 从 `scripts/lib/preflight.js` 同口径镜像 ⑯标签净空、⑰同排电容 GND 符号居中、⑱去耦电容同侧、⑲内部短接代表脚按余网质心最近、㉑开关同族出线/标签侧别；`cluster-generator` 模板注释同步，`cluster-apply.src.js` 另在真实 EDA 回读阶段做 ⑳字号归一。规格层无需新增字段（字体来自真实属性回读；开关标签关联用 `labels[].wire`）。示例 `examples/generator/simple-cluster.{src,}.js` 已按新版重生成，测试 36 OK。

## 已实测与未实测

- 已实测（离线）：`tests/test_schema_validate.py` 174、`tests/test_requirements_selection.py` 17、
  `tests/test_selection_to_wiring.py` 23、`tests/test_cluster_to_pages.py` 19、
  `tests/test_cluster_generator.py` 29（含 Node mock EDA 状态机）。
- `examples/pipeline/ldo-led` 与 `examples/pipeline/uno-like-clustered` 由 `run_pipeline.py` 生成并通过 schema 校验。
- **L-077 行为变化/示例状态**：`examples/wiring` 三份合成例子的电容引脚是已竖直的 `(0,-15)/(0,15)`，
  走 legacy 回退，输出保持不变；`examples/pipeline/ldo-led` 使用真实库电容 `(-20,0)/(20,0)`，重新
  生成后 C1/C2 为 rot270（旧 committed `wiring-plan.json` 是 rot90 的历史派生产物，需由 lead 授权
  后重生成），布线为 tier-2 允许交叉、`unresolved=0`。旧输入若显式写 `rotation:90` 会给电容带来
  `cap_polarity_corrected` warning；依赖“显式 90 保持 90”的调用方需按新语义调整。
- **未实测**：`cluster_generator` 产出的 apply JS 尚未在真实 `lceda-pro` 会话执行（只做了离线
  mock EDA）；实际落盘前必须在副本上按 `snapshot → apply → 回读 → DRC → gate` 验收。
- `selection_to_wiring` 的密集布线允许在 Tier-2 使用无节点的异网正交交叉（记录为 `wiringCrossings`），
  不保证零交叉；对可读性有要求的工程应拆小簇或人工调整。
- 元件目录当前只含 UNO R3 已有 20 个料位；`package/footprint` 缺证据时为 `null`，不编造。
