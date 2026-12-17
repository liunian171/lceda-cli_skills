/**
 * hide-labels.js —— 隐藏指定属性标签（valueVisible:false），逐 id 回读确认
 *
 * 为什么需要：带 net 的 Wire.add 会自动生成 valueVisible=true 的竖排 Name 标签（P52）；
 * move-cluster 在源同步后也可能把隐藏标签重置回可见。源接口 updateNetLabel 没有 visibility 字段，
 * 只能用前端 sch_PrimitiveAttribute.modify(id, {valueVisible:false}) 恢复（P52 实测有效）。
 *
 * 用法: --code-file scripts/fix/hide-labels.js --args '{"ids":["e2732","e2746"]}'
 * 行为：只报告状态；不调用 save()（持久化由 scripts/fix/save-doc.js 负责，P54）。
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const IDS = args.ids || [];
if (!IDS.length) return { ok: false, err: 'NEED ids' };

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const readLabels = async () => {
  const attrs = (await eda.sch_PrimitiveAttribute.getAll().catch(() => [])) || [];
  const m = {};
  for (const a of attrs) m[a.primitiveId] = { id: a.primitiveId, key: a.key, value: String(a.value ?? ''), x: a.x, y: a.y, parent: a.parentPrimitiveId || null, valueVisible: a.valueVisible };
  return m;
};

const before = await readLabels();
const missing = IDS.filter((id) => !before[id]);
if (missing.length) return { ok: false, stage: 'pre', missing, have: Object.keys(before).length };

const steps = [];
for (const id of IDS) {
  try {
    const ret = await eda.sch_PrimitiveAttribute.modify(id, { valueVisible: false });
    steps.push({ id, value: before[id].value, parent: before[id].parent, wasVisible: before[id].valueVisible, ret: ret === undefined ? null : JSON.parse(JSON.stringify(ret)) });
  } catch (e) {
    steps.push({ id, err: String(e).slice(0, 200) });
  }
  await sleep(500);
}
await sleep(800);
await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
const after = await readLabels();
const check = IDS.map((id) => ({ id, value: after[id] ? after[id].value : null, parent: after[id] ? after[id].parent : null, valueVisibleBefore: before[id].valueVisible, valueVisibleAfter: after[id] ? after[id].valueVisible : null, ok: !!(after[id] && after[id].valueVisible === false) }));

return { ok: check.every((c) => c.ok), steps, check };
