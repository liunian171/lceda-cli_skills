// 探针B：Source 放置 2 个 10k + 引脚几何 + 同名 net 的 4 根桩，检验跨组合并
const A = __CLI__.args;
const LIB = '0819f05c4eef4c71ace90d822a990e87';
const base = { projectId: A.projectId, schematicName: 'Schematic1', pageName: 'P1' };
const out = { tag: 'probeB' };
const L = 20;

const add = async (name, des, x, y) => {
  const r = await eda.sch_SourcePrimitiveComponent.add({ ...base, libraryUuid: LIB, name, x, y, designator: des, rotation: 0, mirror: false });
  if (!r.ok) return { err: r.error };
  const g = await eda.sch_SourcePin.getGeometry({ ...base, primitiveId: r.value.primitiveId });
  return { id: r.value.primitiveId, pins: g.ok ? g.value : g.error };
};

const r1 = await add('0603WAF1002T5E', 'R1', 200, 200);
const r2 = await add('0603WAF1002T5E', 'R2', 400, 200);
out.r1 = r1; out.r2 = r2;

const dir = (side) => side === 'left' ? [-1, 0] : side === 'right' ? [1, 0] : side === 'top' ? [0, -1] : [0, 1];
const stubs = [];
for (const pair of [[r1, 'NA', 'NB'], [r2, 'NA', 'NB']]) {
  const r = pair[0], netA = pair[1], netB = pair[2];
  if (!r.pins || !Array.isArray(r.pins)) continue;
  r.pins.forEach((p, i) => {
    const d = dir(p.side);
    stubs.push({ net: i === 0 ? netA : netB, line: [[p.x, p.y, p.x + d[0] * L, p.y + d[1] * L]] });
  });
}
out.stubsIn = stubs;
out.stubRes = [];
for (const s of stubs) {
  const w = await eda.sch_SourcePrimitiveWire.add({ ...base, line: s.line, net: s.net });
  out.stubRes.push(w.ok ? { id: w.value.primitiveId, net: w.value.net } : w.error);
}
await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
await eda.sch_SourceDocument.waitForPersistReady().catch(() => null);

const nl = JSON.parse(await eda.sch_Netlist.getNetlist());
const netMap = {};
for (const k of Object.keys(nl.components || {})) {
  const p = nl.components[k].props || {}, des = p['Designator'] || '?';
  for (const [pin, info] of Object.entries(nl.components[k].pinInfoMap || {})) {
    const n = info.net; if (n) (netMap[n] = netMap[n] || []).push(des + '.' + (info.number || pin));
  }
}
out.netMap = netMap;
return out;
