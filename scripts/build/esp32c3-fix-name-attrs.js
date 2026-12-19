/**
 * ESP32-C3 新工程属性收口：3 颗 10uF 电容 C2922480 的 Name 字面量 -> ={Value}
 * 依据 E34 的已验证根因；只改属性，不改金属连接/几何/其他字段；逐页保存并复验 DRC。
 */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const pi = await eda.dmt_Project.getCurrentProjectInfo();
if (!pi || !pi.uuid) throw new Error('NO_CURRENT_PROJECT');
const pid = String(pi.uuid);
if (pid !== 'd800722d3977ab2deb11690b483f2444353e8c166978a06f88f73b52b32c55aa') throw new Error('UNEXPECTED_PROJECT ' + pid);
const targets = [
  { tag: 'P1', uuid: '01e8a8f033fb9259', des: 'C1' },
  { tag: 'P1', uuid: '01e8a8f033fb9259', des: 'C2' },
  { tag: 'P2', uuid: '88902fbb7c8eba23', des: 'C5' },
];
const out = { pid, steps: [], saved: [], drc: [] };
for (const t of targets) {
  const tab = t.uuid + '@' + pid;
  await eda.dmt_EditorControl.openDocument(t.uuid);
  const ready = await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000);
  if (!ready) throw new Error('NOT_READY ' + t.tag);
  await eda.dmt_EditorControl.activateDocument(tab);
  await sleep(800);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  if (!cur || String(cur.uuid) !== t.uuid) throw new Error('NOT_ACTIVE_PAGE ' + t.tag);
  const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const c = cs.find((x) => {
    try { return x.getState_Designator() === t.des; } catch (e) { return false; }
  });
  if (!c) throw new Error('COMPONENT_NOT_FOUND ' + t.des);
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const a = attrs.find((x) => x.parentPrimitiveId === c.primitiveId && x.key === 'Name');
  if (!a) throw new Error('NAME_ATTR_NOT_FOUND ' + t.des);
  const before = String(a.value);
  if (before === '={Value}') {
    out.steps.push({ tag: t.tag, des: t.des, attrId: a.primitiveId, action: 'KEEP', value: before });
  } else if (before === 'CL21A106KAYNNNE_C2922480') {
    const ret = await eda.sch_PrimitiveAttribute.modify(a.primitiveId, { value: '={Value}' });
    out.steps.push({ tag: t.tag, des: t.des, attrId: a.primitiveId, action: 'MODIFY', before, ret: ret && ret.value });
  } else {
    throw new Error('UNEXPECTED_NAME ' + t.des + ' ' + before);
  }
  await sleep(850);
  const attrs2 = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const after = attrs2.find((x) => x.primitiveId === a.primitiveId);
  if (!after || String(after.value) !== '={Value}') throw new Error('READBACK_FAILED ' + t.des);
  const sv = await eda.sch_Document.save();
  out.saved.push({ tag: t.tag, des: t.des, save: sv });
  if (sv !== true) throw new Error('SAVE_FAILED ' + t.tag);
}
await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
await sleep(1400);
const drc = await eda.sch_Drc.check(true, false, true);
out.drc = (drc || []).map((e) => ({ type: e.type, rule: e.rule, primitives: (e.primitives || []).map((x) => x.name) }));
out.ok = out.drc.length === 0;
return out;
