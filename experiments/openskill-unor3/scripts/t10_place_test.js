const out = {};
const resR = await eda.lib_Device.search("0603WAF1001T5E");
const resC = await eda.lib_Device.search("CL10B104KB8NNNC");
const dR = resR && resR[0], dC = resC && resC[0];
if (!dR || !dC) return { err: "device not found", resR: resR && resR.length, resC: resC && resC.length };
const c1 = await eda.sch_PrimitiveComponent.create(dR, 300, 200, undefined, 0, false, true, true);
const c2 = await eda.sch_PrimitiveComponent.create(dC, 300, 150, undefined, 90, false, true, true);
out.ids = [c1 && c1.getState_PrimitiveId && c1.getState_PrimitiveId(), c2 && c2.getState_PrimitiveId && c2.getState_PrimitiveId()];
function dumpComp(c) {
  if (!c) return null;
  const keys = ["PrimitiveId","ComponentType","X","Y","Rotation","Mirror","Designator","Name","Net","SupplierId","Manufacturer","Footprint","Symbol","AddIntoBom","AddIntoPcb"];
  const o = {};
  for (const k of keys) { try { o[k] = typeof c["getState_" + k] === "function" ? c["getState_" + k]() : "(no getter)"; } catch (e) { o[k] = "ERR:" + String(e).slice(0, 60); } }
  o.pins = (c.getAllPins ? c.getAllPins() : []).map(p => { const r = {}; for (const k of ["PrimitiveId","X","Y","PinNumber","PinName","Rotation","Net","Side"]) { try { r[k] = typeof p["getState_" + k] === "function" ? p["getState_" + k]() : undefined; } catch (e) {} } return r; });
  if (!o.pins.length && c.getAllPins) { try { o.pinsRaw = c.getAllPins().length; } catch (e) {} }
  return o;
}
await new Promise(r => setTimeout(r, 1200));
const all = await eda.sch_PrimitiveComponent.getAll();
out.all = all.map(c => ({ id: c.getState_PrimitiveId(), des: c.getState_Designator(), name: c.getState_Name(), x: c.getState_X(), y: c.getState_Y(), rot: c.getState_Rotation() }));
try { out.pins1 = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c1.getState_PrimitiveId())); } catch (e) { out.pins1err = String(e); }
try { out.pins2 = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c2.getState_PrimitiveId())); } catch (e) { out.pins2err = String(e); }
try {
  const attrs = await eda.sch_PrimitiveAttribute.getAll();
  out.attrs = attrs.filter(a => a.getState_ParentPrimitiveId && (a.getState_ParentPrimitiveId() === out.ids[0] || a.getState_ParentPrimitiveId() === out.ids[1])).map(a => ({ pid: a.getState_ParentPrimitiveId(), key: a.getState_Key(), value: String(a.getState_Value()).slice(0, 40), vv: a.getState_ValueVisible(), kv: a.getState_KeyVisible(), x: a.getState_X(), y: a.getState_Y() }));
} catch (e) { out.attrsErr = String(e); }
const src = await eda.sys_FileManager.getDocumentSource();
out.srcTail = src ? src.slice(-4000) : null;
return out;
