---
name: lceda-cluster-pipeline
description: 用嘉立创EDA专业版 CLI 进行可核验的簇级原理图流水线：需求→选型→布线→簇→页→单簇 apply JS，以及 netMap/DRC/几何验收。
---

# 嘉立创EDA 簇级原理图流水线 Skill

当用户要“从硬件需求生成/改造原理图”“把 UNO R3 的经验复用到别的工程”“按功能簇分图页”时使用本 Skill。

## 先读

1. `AGENTS.md`：协作契约与硬约束。
2. `docs/generic-schematic-format.md`：7 个 schema、引脚旋转口径、跨文件校验。
3. `docs/cluster-to-pages-design.md`：簇→页设计规则。
4. `scripts/design/README.md`：阶段入口与离线/真实 EDA 边界。

## 离线流水线

```bash
python scripts/design/run_pipeline.py \
  --requirements examples/pipeline/ldo-led/requirements.json \
  --out-dir <out-dir>
```

输出：`selection.json`、`wiring-plan.json`、`page-plan.json`、`clusters/<id>.json`、
`clusters/<id>.src.js`、`clusters/<id>.js`、`pipeline-summary.json`。
字段与示例见 `docs/generic-schematic-format.md`。

## 生成后必须做的真实 EDA 验收

1. 只在**副本**上执行；写前说明改动并 `snapshot.js` 存基线。
2. 用 `lceda-pro invoke --session <sid> --code-file <clusters/id.js>` 执行单簇 apply。
3. 回读 `netMap`（逐键 diff）、`wire-audit.js`、`wire-graph-audit.js`、`check-coincide.js`、`round-accept.py`、`renderRegion`。
4. 将结果追加到 `docs/log.md`，未验证项登记 `docs/pending-flows.md`，状态回写 `docs/execution-plan.md`。

## 硬边界

- 不修改原件；生成器的 `CREATE/KEEP` 状态机只保证不重复创建，不等于真实落盘验收。
- 引脚 `pins[].x/y` 是未旋转符号偏移；世界坐标 = anchor + R_ccw(rotation)·pin。
- 电容 90/270，电阻/二极管/LED 0/180；电源/地用 netflag；5 栅格、正交、每组一棵连通树。
- `cluster_generator` 的真实 EDA 写入尚未实测；不要把 mock 通过说成已落盘。
- 复用模块库暂未实现；设计参考 `docs/reusable-module-design.md`。
