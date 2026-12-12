# USB 拓展坞 · AI 硬件工具生态赛（AI Agent 赛道）

用 **嘉立创 EDA 专业版 CLI** 驱动 AI 完成原理图 / PCB 的真实修改，并把每一步做成可核验、可复现的过程记录。

> 赛事硬性要求：交付平台为 **GitHub 公开仓库**，且**从项目启动起保留真实、连续的 commit / PR 记录**，
> 不得临近截止一次性上传。本仓库即为此而建。

---

## 一、这个仓库里有什么

| 路径 | 内容 | 为什么值得提交 |
|---|---|---|
| `AGENTS.md` | 协作契约：双身份、固定动作、硬约束 | 让任何模型/人接手都不跑偏 |
| `docs/cli-playbook.md` | CLI 能力矩阵 + 已知坑 P1~P25 + 组合范式 | **踩过的坑都在这**，含每条结论的实测依据 |
| `docs/eda-cli-map.md` | GUI 对象 ↔ CLI 实体反查表 | "EDA 里这个东西对应哪个接口"的速查 |
| `docs/execution-plan.md` | E0~E12 执行表（阶段/动作/验收/证据） | 进度与验收标准 |
| `docs/log.md` | 追加式流水 L-001~L-018 | **过程记录本体**，只追加不改历史 |
| `scripts/` | 审计 / 修复 / 备份 / 渲染脚本 | 可复现的最小操作单元 |
| `design/shots/` | 关键画面证据（PNG） | 图与数据互证 |
| `design/snapshots/` | 四件套快照（netMap + 导线 + 标签 + DRC） | 改动前后的硬证据 |
| `design/backups/<ts>/docs/*.jsonl` | 工程源数据按文档拆分 | **可 diff 的工程状态** |

不进的：`online-projects-backup/`（EDA 客户端本地库，23MB）、`*.epro2`（哈希每次都变）、临时 JSON。

---

## 二、一次改动的标准闭环

```bash
# ① 快照（3 秒，只读）—— 记 netMap / 导线 / 标签 parent / DRC
lceda-pro invoke --session <sid> --code-file scripts/audit/snapshot.js \
  --args '{"tag":"before"}' > design/snapshot-raw.json
python -c "..."   # 提取 value 落到 design/snapshots/before.json

# ② 改（只读之外的任何写操作，逐条记 log）

# ③ 再快照 + 语义 diff
python scripts/audit/diff-snapshot.py design/snapshots/before.json design/snapshots/after.json

# ④ 判据：netMap 逐键一致 / 连接数不减 / diffPairShort=0 / DRC 不增

# ⑤ 备份工程（整包 + 可 diff 源数据）
lceda-pro invoke ... --code-file scripts/backup/backup-project.js --args '{"tag":"after"}'
python scripts/backup/postprocess.py <epro2> design/backups/<ts>

# ⑥ commit（见 docs/git-workflow.md）
```

**跳过 ③④ 直接说"改好了"，就是上一轮踩坑的开始**（详见 `docs/log.md` L-018 的三次迭代）。

---

## 三、当前状态

| 项 | 值 |
|---|---|
| 工程 | `USB拓展坞-AI修复验证` · `460ca6057dbd4eb98d4ab3bd9b4e5908` |
| 原理图 | 57 导线 / 173 段 / 20 网络 / 86 引脚连接 / 25 器件 |
| DRC | 0 error + 1 warn（`CHECKFLOATPIN`，10 个悬空脚，属已知标识问题） |
| 已知未闭合 | 见 `docs/log.md` 末尾的 O-1 ~ O-9 |

---

## 四、许可与声明

原理图/PCB 源数据为本人参赛作品；`docs/` 与 `scripts/` 为本次开发的工具与方法沉淀。
赛事要求仓库公开，故全部内容以公开形式提供。
