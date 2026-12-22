const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const page = '01e8a8f033fb9259';
const t = await eda.dmt_EditorControl.openDocument(page);
await eda.dmt_EditorControl.waitForDocumentReady(t, 20000);
await eda.dmt_EditorControl.activateDocument(t);
await sleep(500);
const rs = await eda.lib_Device.search('PESD5V0S1BL');
const dev = rs[0];
const out = [];
// Adopt the pre-created test device at (1000,300) if it still has the default designator.
{
  const all = await eda.sch_PrimitiveComponent.getAll();
  const stray = all.find((z) => z.getState_Component().name === 'PESD5V0S1BL' && String(z.getState_Designator()).startsWith('D?'));
  if (stray) {
    await eda.sch_PrimitiveComponent.modify(stray.getState_PrimitiveId(), { designator: 'D2' });
    await sleep(300);
  }
}
async function ensure(x, y, netL, designator) {
  let cs = await eda.sch_PrimitiveComponent.getAll();
  let c = cs.find((z) => z.getState_Designator() === designator);
  if (!c) {
    c = await eda.sch_PrimitiveComponent.create({ uuid: dev.uuid, libraryUuid: dev.libraryUuid }, x, y);
    await sleep(500);
    await eda.sch_PrimitiveComponent.modify(c.getState_PrimitiveId(), { designator });
    await sleep(300);
    c = await eda.sch_PrimitiveComponent.get(c.getState_PrimitiveId());
  }
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId());
  const rec = { designator, id: c.getState_PrimitiveId(), x: c.getState_X(), y: c.getState_Y(), pins: pins.map((p) => ({ n: p.pinNumber, x: p.x, y: p.y })), wires: [] };
  const p1 = pins.find((p) => String(p.pinNumber) === '1') || pins[0];
  const p2 = pins.find((p) => String(p.pinNumber) === '2') || pins[1];
  for (const [p, net, dir] of [[p1, netL, -1], [p2, 'GND', 1]]) {
    try {
      const w = await eda.sch_PrimitiveWire.create([p.x, p.y, p.x + dir * 50, p.y], net);
      rec.wires.push({ net, from: [p.x, p.y], to: [p.x + dir * 50, p.y], ok: !!w });
    } catch (e) {
      rec.wires.push({ net, err: String(e) });
    }
  }
  out.push(rec);
}
await ensure(1000, 300, '+5V', 'D2');
await ensure(1000, 380, 'USB_DP_IN', 'D3');
await ensure(1000, 460, 'USB_DM_IN', 'D4');
await ensure(1000, 540, 'CC1', 'D5');
await ensure(1000, 620, 'CC2', 'D6');
await sleep(1000);
const saved = await eda.sch_Document.save();
await sleep(700);
const after = (await eda.sch_PrimitiveComponent.getAll()).filter((c) => ['D2', 'D3', 'D4', 'D5', 'D6'].includes(c.getState_Designator())).map((c) => ({ des: c.getState_Designator(), id: c.getState_PrimitiveId(), comp: c.getState_Component().name, x: c.getState_X(), y: c.getState_Y() }));
let drc = null;
try { drc = await eda.sch_Drc.check(true, false, true); } catch (e) { drc = String(e); }
return { out, saved, after, drc: Array.isArray(drc) ? drc.length : String(drc) };
