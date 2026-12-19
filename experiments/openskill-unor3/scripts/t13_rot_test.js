const out = {};
// ---- cleanup previous test primitives ----
try { await eda.sch_PrimitiveWire.delete(["60f25724faeafc33", "2a4d28887fcdfaaa"]); } catch (e) { out.delW = String(e); }
try { await eda.sch_PrimitiveRectangle.delete(["7854e7fd72c73bc9"]); } catch (e) { out.delR = String(e); }
try { await eda.sch_PrimitiveText.delete(["71f0c135d0f13498"]); } catch (e) { out.delT = String(e); }
try { await eda.sch_PrimitiveComponent.delete(["36976375cff0b90e", "f1106e48a1e27dae", "a8d5fc3e9f9c6e6c", "e26e84f1df60547d"]); } catch (e) { out.delC = String(e); }
// ---- rotation test ----
const dR = (await eda.lib_Device.search("0603WAF1001T5E"))[0];
const dC = (await eda.lib_Device.search("CL10B104KB8NNNC"))[0];
const dLED = (await eda.lib_Device.search("KT-0603R"))[0];
const cR = await eda.sch_PrimitiveComponent.create(dR, 100, 700, undefined, 270, false, true, true);
const cC = await eda.sch_PrimitiveComponent.create(dC, 160, 700, undefined, 90, false, true, true);
const cL = await eda.sch_PrimitiveComponent.create(dLED, 220, 700, undefined, 270, false, true, true);
const fP1 = await eda.sch_PrimitiveComponent.createNetFlag('Power', '5V', 100, 600, 90, false);
const fP2 = await eda.sch_PrimitiveComponent.createNetFlag('Power', '3V3', 160, 600, 270, false);
const fG1 = await eda.sch_PrimitiveComponent.createNetFlag('Ground', 'GND', 100, 520, 90, false);
const fG2 = await eda.sch_PrimitiveComponent.createNetFlag('Ground', 'GND', 160, 520, 270, false);
await new Promise(r => setTimeout(r, 1200));
async function info(c) {
  const id = c.getState_PrimitiveId();
  const pins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)).map(p => [p.pinNumber, p.pinName, p.x, p.y, p.rotation]);
  return { id, rot: c.getState_Rotation(), x: c.getState_X(), y: c.getState_Y(), pins };
}
out.R = await info(cR); out.C = await info(cC); out.LED = await info(cL);
out.P1 = await info(fP1); out.P2 = await info(fP2); out.G1 = await info(fG1); out.G2 = await info(fG2);
// attributes of R/C for text placement
const attrs = await eda.sch_PrimitiveAttribute.getAll();
function attrsOf(id) { return attrs.filter(a => a.getState_ParentPrimitiveId() === id).map(a => ({ k: a.getState_Key(), v: String(a.getState_Value()).slice(0, 30), x: a.getState_X(), y: a.getState_Y(), vv: a.getState_ValueVisible(), kv: a.getState_KeyVisible(), al: a.getState_AlignMode(), fs: a.getState_FontSize() })); }
out.attrsR = attrsOf(out.R.id); out.attrsC = attrsOf(out.C.id); out.attrsL = attrsOf(out.LED.id);
out.attrsP1 = attrsOf(out.P1.id); out.attrsG1 = attrsOf(out.G1.id);
out.ids = { R: out.R.id, C: out.C.id, LED: out.LED.id, P1: out.P1.id, P2: out.P2.id, G1: out.G1.id, G2: out.G2.id };
const f = await eda.sch_ManufactureData.getPngFile("rot_test");
out.pngSaved = f ? await eda.sys_FileSystem.saveFileToFileSystem("D:/666Workplace/uno-r3-by-openskill/shots/_rot_test.png", f) : false;
return out;
