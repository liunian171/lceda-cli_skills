const want = [
 {k:'MCU', q:'ATMEGA328P-PU', pick:'ATMEGA328P-PU'},
 {k:'XTAL16', q:'E49A16E00000DE10C0', pick:'E49A16E00000DE10C0'},
 {k:'XTAL12', q:'RB120001338', pick:'RB120001338'},
 {k:'C22P', q:'CL10C220JB8NNNC', pick:'CL10C220JB8NNNC'},
 {k:'C100N', q:'CL10B104KB8NNNC', pick:'CL10B104KB8NNNC'},
 {k:'C10U', q:'CL21A106KAYNNNE_C15850', pick:'CL21A106KAYNNNE_C15850'},
 {k:'R1K', q:'0603WAF1001T5E', pick:'0603WAF1001T5E'},
 {k:'R10K', q:'0603WAF1002T5E', pick:'0603WAF1002T5E'},
 {k:'R10K_B', q:'0603WAF1002T5E', pick:null},
 {k:'LED_R', q:'KT-0603R', pick:'KT-0603R'},
 {k:'LED_G', q:'KT-0603G', pick:'KT-0603G'},
 {k:'CH340G', q:'CH340G', pick:'CH340G'},
 {k:'L7805', q:'L7805CV_C519074', pick:'L7805CV_C519074'},
 {k:'AMS1117', q:'AMS1117-3.3V(LX)', pick:'AMS1117-3.3V(LX)'},
 {k:'HDR6', q:'PZ254V-11-06P', pick:'PZ254V-11-06P'},
 {k:'HDR8', q:'PZ254V-11-08P', pick:'PZ254V-11-08P'},
 {k:'SW', q:'轻触开关,6*6*5塑头,260G,行程0.25mm,直插中2脚', pick:'轻触开关,6*6*5塑头,260G,行程0.25mm,直插中2脚'},
];
const out = {};
for (const it of want) {
  if (it.k === 'R10K_B') continue;
  try {
    const res = await eda.lib_Device.search(it.q) || [];
    const names = res.slice(0, 6).map(d => d.name + '|' + d.supplierId + '|' + d.symbolUuid);
    const hit = res.find(d => d.name === it.pick) || null;
    out[it.k] = hit ? { ok: true, name: hit.name, lcsc: hit.supplierId, sym: hit.symbolUuid, fp: hit.footprintName } : { ok: false, names };
  } catch (e) { out[it.k] = { err: String(e) }; }
}
// try alternate 10k queries
const alt = {};
for (const q of ['0603WAF1002T5E', '10K 0603', '10kΩ ±1% 0603', '0603WAF1002T5E_C25804', 'C25804']) {
  try { const r = await eda.lib_Device.search(q) || []; alt[q] = r.slice(0, 5).map(d => d.name + '|' + d.supplierId + '|' + d.symbolUuid); } catch (e) { alt[q] = String(e); }
}
out._alt10k = alt;
const info = await eda.dmt_Project.getCurrentProjectInfo();
out._proj = { name: info && (info.name || info.friendlyName), uuid: info && info.uuid };
out._comps = (await eda.sch_PrimitiveComponent.getAll()).map(c => ({ id: c.getState_PrimitiveId(), des: c.getState_Designator(), x: c.getState_X(), y: c.getState_Y(), rot: c.getState_Rotation() }));
return out;
