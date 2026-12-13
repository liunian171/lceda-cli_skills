// 最终验收：回读 器件/导线/网络/网络成员/DRC，逐键输出可存档
const P = __CLI__.args.projectId;
const sch = await eda.dmt_Schematic.getCurrentSchematicInfo(P);
const page = await eda.dmt_Schematic.getCurrentSchematicPageInfo(P);
const base = { projectId: P, schematicUuid: sch.uuid, pageUuid: page.uuid };

const comps = await eda.sch_PrimitiveComponent.getAll('part', false);
const wires = await eda.sch_PrimitiveWire.getAll(base);
const texts = await eda.sch_PrimitiveText.getAll(base);

const nl = JSON.parse(await eda.sch_Netlist.getNetlist());
const netMap = {};
for (const k of Object.keys(nl.components || {})) {
  const des = (nl.components[k].props || {})['Designator'] || '?';
  for (const [pin, info] of Object.entries(nl.components[k].pinInfoMap || {})) {
    if (info.net) (netMap[info.net] = netMap[info.net] || []).push(des + '.' + (info.number || pin));
  }
}
const pinCount = Object.values(netMap).reduce((a, v) => a + v.length, 0);
for (const k of Object.keys(netMap)) netMap[k].sort();

const drcRaw = await eda.sch_Drc.check(base);
const drc = Array.isArray(drcRaw) ? drcRaw : (drcRaw && drcRaw.items) || [];
return {
  sch: { uuid: sch.uuid, name: sch.name },
  page: { uuid: page.uuid, name: page.name },
  comps: comps.length,
  wires: wires.length,
  texts: texts.length,
  nets: Object.keys(netMap).length,
  pinCount,
  netMap,
  drcCount: drc.length,
  drcItems: drc.slice(0, 20).map(d => ({ t: d.type, r: d.rule, m: String(d.message || '').slice(0, 90) })),
  des: comps.map(c => c.getState_Designator()).sort(),
};
