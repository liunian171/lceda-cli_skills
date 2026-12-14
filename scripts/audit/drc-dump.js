/**
 * drc-dump.js —— DRC 条目明细 + 导线 net 全表（只读）
 *
 * 为什么不能只看数量：基线 1 warn（CHECKFLOATPIN，10 个悬空脚）是**已知可接受项**；
 * 若总数从 1 变 2，不看条目就分不清「新增问题」还是「旧问题拆成了两条」。
 * 判据一律是**条目集合 diff**（type + 关键字段），不是总数。
 *
 * 用法: --code-file scripts/audit/drc-dump.js
 */
await eda.sch_Document.waitForAllDocsConsistent();

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
await sleep(1200);

let drc = [];
try { const r = await eda.sch_Drc.check(true, false, true); if (Array.isArray(r)) drc = r; }
catch (e) { return { ok: false, err: String(e).slice(0, 200) }; }

const items = drc.map((e) => ({
  type: e.type, level: e.level, desc: e.description || e.message || e.desc || null,
  rule: e.ruleName || e.rule || null,
  pid: e.primitiveId || null,
  x: e.x, y: e.y,
  raw: Object.keys(e).length <= 12 ? e : undefined,
}));

const wires = ((await eda.sch_PrimitiveWire.getAll()) || []).map((w) => ({
  id: w.getState_PrimitiveId(), net: String(w.getState_Net() || ''),
}));

const byType = {};
for (const i of items) byType[i.type] = (byType[i.type] || 0) + 1;

return {
  total: items.length,
  byType,
  items,
  wireNets: wires,
  emptyNetWires: wires.filter((w) => !w.net).map((w) => w.id),
};
