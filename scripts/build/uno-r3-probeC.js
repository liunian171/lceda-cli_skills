// 探针C：清掉测试图形 + 检索剩余器件
const A = __CLI__.args;
const base = { projectId: A.projectId, schematicName: 'Schematic1', pageName: 'P1' };
const out = { tag: 'probeC' };

out.rmWire = [];
for (const id of ['9d89cdfae6c528d6', '67eb61c2f72654f6', 'f936d95ac417c421', 'd892bd5a9cb8ec92']) {
  const r = await eda.sch_SourcePrimitiveWire.remove({ ...base, primitiveId: id });
  out.rmWire.push(r.ok ? 'ok' : r.error.code);
}
out.rmComp = [];
for (const id of ['e304a7c2bd4ac0e5', '47cff8c6b9703bce']) {
  const r = await eda.sch_SourcePrimitiveComponent.remove({ ...base, primitiveId: id });
  out.rmComp.push(r.ok ? 'ok' : r.error.code);
}

const qs = ['0603WAF220JT5E', '0603WAF5101T5E', 'KT-0603Y', 'PZ254V-11-08P',
  'PZ254V-11-06P', 'PZ254V-11-10P', 'PZ254V-12-06P', 'HC-49US 16MHz', 'TYPE-C-16P'];
const groups = await eda.lib_Device.batchSearchDevices({ queries: qs.map(wd => ({ wd, limit: 3 })) });
out.search = groups.map(g => ({
  wd: g.wd, total: g.total,
  hits: (g.devices || []).map(d => {
    const a = d.attributes || {};
    return { uuid: d.uuid, title: d.displayTitle, fp: d.footprint && d.footprint.displayTitle, lcsc: a['Supplier Part'] || null, val: a['Value'] || null, cls: a['JLCPCB Part Class'] || null };
  }),
}));
await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
const comps = await eda.sch_PrimitiveComponent.getAll();
out.remainComp = comps.length;
out.remainWire = (await eda.sch_PrimitiveWire.getAll()).length;
return out;
