// UNO R3 · 步骤3：补齐器件候选 + 实测符号坐标系（放一个 10k 再删）
const out = { tag: 'uno-step3' };
const A = __CLI__.args || {};

const qs = [
  '0603WAF220JT5E', '0603WAF5101T5E', 'KT-0603Y',
  'PZ254V-11-08P', 'PZ254V-11-06P', '16MHZ HC-49US',
  'SS14 SMA', 'TYPE-C 16PIN 贴片母座', '0603WAF1501T5E',
];
const groups = await eda.lib_Device.batchSearchDevices({ queries: qs.map(wd => ({ wd, limit: 3 })) });
out.search = groups.map(g => ({
  wd: g.wd, total: g.total,
  hits: (g.devices || []).map(d => {
    const a = d.attributes || {};
    return {
      uuid: d.uuid, title: d.displayTitle,
      fp: d.footprint && d.footprint.displayTitle,
      lcsc: a['Supplier Part'] || null, val: a['Value'] || null,
      cls: a['JLCPCB Part Class'] || null,
    };
  }),
}));

// 实测：放一个 10k 电阻，读引脚绝对坐标与符号几何
const R10K = A.r10kUuid;
if (R10K) {
  const dev = await eda.lib_Device.getByLcscIds('C25804');
  const comp = await eda.sch_PrimitiveComponent.create(R10K, 200, 200, undefined, 0, false, true, true);
  out.placed = { id: comp.getState_PrimitiveId(), des: comp.getState_Designator(), x: comp.getState_X(), y: comp.getState_Y() };
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(comp.getState_PrimitiveId());
  out.pins = (pins || []).map(p => ({ n: p.pinNumber, name: p.pinName, x: p.x, y: p.y, rot: p.rotation, nc: p.noConnected, keys: Object.keys(p) }));
  out.pinKeys = pins && pins[0] ? Object.keys(pins[0]) : null;
  try {
    const d = await eda.sch_PrimitiveComponent.delete(comp.getState_PrimitiveId());
    out.deleted = d;
  } catch (e) { out.delErr = String(e && e.message); }
}
return out;
