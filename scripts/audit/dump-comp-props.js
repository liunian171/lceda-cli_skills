// 只读：每器件关键属性（Designator/Name/Value/Manufacturer Part）与可见性/坐标
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PID = '50890104b60a4ad58b9ec7504028c606';
const PAGES = [['P1', '1ea7c759aced6d86'], ['P2', '0603b73e03590200'], ['P3', '602cb164be67eaef']];
const out = { pages: {} };
for (const [tag, uuid] of PAGES) {
  const tab = uuid + '@' + PID;
  await eda.dmt_EditorControl.openDocument(uuid).catch(() => null);
  await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000).catch(() => null);
  await eda.dmt_EditorControl.activateDocument(tab).catch(() => null);
  await sleep(800);
  const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const rows = [];
  for (const c of cs) {
    const id = c.primitiveId;
    let des = null, x = null, y = null, rot = null;
    try { des = c.getState_Designator(); x = c.getState_X(); y = c.getState_Y(); rot = c.getState_Rotation(); } catch (e) {}
    if (!des) continue;
    const aa = attrs.filter((a) => a.parentPrimitiveId === id).map((a) => ({ key: a.key, val: String(a.value).slice(0, 80), x: a.x, y: a.y, rot: a.rotation, vis: a.valueVisible }));
    const pick = {};
    for (const a of aa) if (['Designator', 'Name', 'Value', 'Manufacturer Part'].includes(a.key)) pick[a.key] = { val: a.val, x: a.x, y: a.y, vis: a.vis, rot: a.rot };
    rows.push({ des, x, y, rot, pick });
  }
  out.pages[tag] = rows;
}
return out;
