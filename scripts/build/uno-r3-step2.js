// UNO R3 最小系统板 · 步骤2：画布探针 + 器件批量检索
const out = { tag: 'uno-step2' };

try {
  out.currentSch = await eda.dmt_Schematic.getCurrentSchematicInfo();
} catch (e) { out.currentSchErr = String(e && e.message); }

try {
  const comps = await eda.sch_PrimitiveComponent.getAll();
  out.compCount = comps.length;
  out.comps = comps.map(c => ({
    id: c.getState_PrimitiveId(),
    name: c.getState_Name(),
    des: c.getState_Designator(),
    x: c.getState_X(), y: c.getState_Y(),
    type: c.getState_ComponentType(),
  }));
} catch (e) { out.compErr = String(e && e.message); }

const keys = [
  'ATmega328P-AU', 'CH340C', 'AMS1117-3.3', '16MHz 3225', '22pF 0603',
  '100nF 0603', '10uF 0805', '10k 0603', '1k 0603', '22R 0603',
  '5.1k 0603', 'LED 0603 绿色', '轻触开关 6x6', 'Type-C 16P', 'SS14',
];
const groups = await eda.lib_Device.batchSearchDevices({
  queries: keys.map(k => ({ wd: k, limit: 4 })),
});
out.search = groups.map(g => ({
  wd: g.wd,
  total: g.total,
  devices: (g.devices || []).map(d => ({
    uuid: d.uuid,
    title: d.displayTitle,
    lcsc: d.supplierId || d.supplierPart || d.jlcId || null,
    sym: d.symbol ? d.symbol.displayTitle : null,
    fp: d.footprint ? d.footprint.displayTitle : null,
    keys: Object.keys(d),
  })),
}));

return out;
