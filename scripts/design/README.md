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
- 电容（`kind=cap`）旋转 90/270，电阻/二极管/LED 0/180；`cluster_generator` 会在落盘前断言。

## 已实测与未实测

- 已实测（离线）：`tests/test_schema_validate.py` 174、`tests/test_requirements_selection.py` 17、
  `tests/test_selection_to_wiring.py` 20、`tests/test_cluster_to_pages.py` 19、
  `tests/test_cluster_generator.py` 29（含 Node mock EDA 状态机）。
- `examples/pipeline/ldo-led` 与 `examples/pipeline/uno-like-clustered` 由 `run_pipeline.py` 生成并通过 schema 校验。
- **未实测**：`cluster_generator` 产出的 apply JS 尚未在真实 `lceda-pro` 会话执行（只做了离线
  mock EDA）；实际落盘前必须在副本上按 `snapshot → apply → 回读 → DRC → gate` 验收。
- `selection_to_wiring` 的密集布线允许在 Tier-2 使用无节点的异网正交交叉（记录为 `wiringCrossings`），
  不保证零交叉；对可读性有要求的工程应拆小簇或人工调整。
- 元件目录当前只含 UNO R3 已有 20 个料位；`package/footprint` 缺证据时为 `null`，不编造。
