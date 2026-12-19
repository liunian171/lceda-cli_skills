# 嘉立创EDA AI 驱动硬件开发工具生态热身赛 · AI Agent 赛道

让 AI 通过 **嘉立创 EDA 专业版 CLI/API** 真实操作原理图工程，并把“需求 → 选型 → 原理图 → 验收证据”的过程做成可复用、可核验的流水线。

> 赛事硬性要求：GitHub 公开仓库、中文 README + 目标验收表、从启动起保留真实连续 commit/PR、至少 3 个可运行测试案例、演示视频。本仓库按此持续记录。

## 当前状态（2026-12-20，L-075）

| 项 | 状态 |
|---|---|
| 活动工程 | UNO R3 最小系统板本地 `.eprj3` 副本（B机 `304c5d4a…`）；4 图页，38 网络 / 137 连接，四页 DRC 0 |
| 原理图 | E30/E31/E32/E34/E35/E27/E36 已完成；P1/P2/P3 布局、标签、属性已收口；只有原理图，无 PCB |
| 通用流水线 | **E38 已完成离线工具链**：7 个 schema、需求→选型、选型→布线、簇→页、簇级 EDA 生成器、端到端编排 |
| 测试 | `tests/` 6 个测试脚本，合计 282 个 unittest（含 Node mock EDA）；全部通过 |
| 复用模块库 | 按用户要求延后；设计参考见 [docs/reusable-module-design.md](docs/reusable-module-design.md) |
| 未完成 | E37 USB 拓展坞副本试点、真实 EDA 写入验收、E29/E28/E26/E23/E20/E24/E21、PCB/BOM/制造文件/视频等 |

> 说明：`cluster_generator.py` 生成的 apply JS 尚未在真实 `lceda-pro` 会话执行，只有离线 mock EDA 状态机测试；任何真实落盘前必须在副本上走 `snapshot → apply → 回读 → DRC → gate`。

## 快速开始

```bash
# 1) 校验通用输入/输出（目录递归）
python scripts/design/schema_validate.py --recursive examples

# 2) 端到端离线生成：需求→选型→布线→簇→页→每簇 apply JS
python scripts/design/run_pipeline.py \
  --requirements examples/pipeline/ldo-led/requirements.json \
  --out-dir examples/pipeline/ldo-led

# 3) UNO-like 全流程（按已抽取的 8 个簇分配）
python scripts/design/run_pipeline.py \
  --requirements examples/requirements/uno-like.json \
  --cluster-assign examples/uno-r3/generic/uno-r3.clusters.json \
  --out-dir examples/pipeline/uno-like-clustered

# 4) 运行全部离线测试
python -m unittest discover -s tests -p "test_*.py"
```

## 通用流水线

```text
requirements.json (lceda-requirements-v1)
  └─ requirements_to_selection.py → selection.json (lceda-selection-v1)
       └─ selection_to_wiring.py → wiring-plan.json (lceda-wiring-plan-v1)
            ├─ cluster_to_pages.py → page-plan.json (lceda-cluster-to-pages-v1)
            └─ 每簇 cluster-spec (lceda-cluster-spec-v1)
                 └─ cluster_generator.py → <cluster>.src.js / <cluster>.js
```

- 输入字段、引脚旋转口径、跨文件校验：[docs/generic-schematic-format.md](docs/generic-schematic-format.md)
- 入口与未实测边界：[scripts/design/README.md](scripts/design/README.md)
- 簇→页设计要求：[docs/cluster-to-pages-design.md](docs/cluster-to-pages-design.md)

## 真实 EDA 验收闭环（仍然必须）

1. `scripts/audit/snapshot.js` 存基线（`netMap` / 导线 / 标签 / DRC）。
2. 写入只在副本上；每次写前说明改什么。
3. 写后 `wire-audit.js` + `wire-graph-audit.js` + `check-coincide.js` + `round-accept.py`；`netMap` 逐键 diff。
4. `sch_Document.renderRegion` 出图目检（真实图框/明细表才用 GUI 截图）。
5. 记录到 `docs/log.md`，未验证项进 `docs/pending-flows.md`，状态回写 `docs/execution-plan.md`。

## 目录

| 路径 | 内容 |
|---|---|
| `schemas/` | 通用输入/输出 JSON Schema（7 个） |
| `scripts/design/` | 通用流水线（选型、布线、簇→页、生成器、编排、校验） |
| `scripts/audit/`、`scripts/fix/`、`scripts/build/` | UNO R3 实测的审计、修复、构建脚本 |
| `docs/` | 赛事事实、执行表、经验方法集、流水线格式、日志与审查记录 |
| `examples/` | 需求/选型/布线/生成器/UNO 通用抽取/端到端示例 |
| `tests/` | 离线测试与 mock EDA |
| `design/` | 快照、截图、迁移证据、计划 |
| `AGENTS.md` | 协作契约与硬约束（必须先读） |

## 许可与声明

原理图/PCB 源数据为本人参赛作品；`docs/`、`scripts/`、`schemas/`、`examples/`、`tests/` 为开发过程的方法与工具沉淀。赛事要求仓库公开，故全部内容以公开形式提供。
