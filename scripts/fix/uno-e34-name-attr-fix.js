/**
 * uno-e34-name-attr-fix.js —— E34：C6/C7 的 Name 属性字面量 -> ={Value}
 *
 * 只改属性值，不改导线/器件位置/网络。用于本地 HALF_OFFLINE 工程；
 * 运行前必须有 snapshot 基线，运行后需复跑 snapshot/DRC/gate。
 * 用法：lceda-pro invoke --session <sid> --code-file scripts/fix/uno-e34-name-attr-fix.js
 */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const pi = await eda.dmt_Project.getCurrentProjectInfo();
if (!pi || !pi.uuid) throw new Error('NO_CURRENT_PROJECT');
const pid = String(pi.uuid);
const targets = [
  { tag: 'P1', uuid: '1ea7c759aced6d86', des: 'C6' },
  { tag: 'P2', uuid: '0603b73e03590200', des: 'C7' },
];

const out = { pid, steps: [], saved: [], drc: [] };
for (const t of targets) {
  const tab = t.uuid + '@' + pid;
  await eda.dmt_EditorControl.openDocument(t.uuid);
  const ready = await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000);
  if (!ready) throw new Error('NOT_READY ' + t.tag);
  await eda.dmt_EditorControl.activateDocument(tab);
  await sleep(1000);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  if (!cur || cur.uuid !== t.uuid) throw new Error('NOT_ACTIVE_PAGE ' + t.tag);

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
  await sleep(1200);

  const attrs2 = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const after = attrs2.find((x) => x.primitiveId === a.primitiveId);
  if (!after || String(after.value) !== '={Value}') throw new Error('READBACK_FAILED ' + t.des);
  const sv = await eda.sch_Document.save();
  out.saved.push({ tag: t.tag, save: sv });
  if (sv !== true) throw new Error('SAVE_FAILED ' + t.tag);
}

await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
await sleep(1500);
const drc = await eda.sch_Drc.check(true, false, true);
out.drc = (drc || []).map((e) => ({
  type: e.type, rule: e.rule,
  primitives: (e.primitives || []).map((x) => x.name),
}));
out.ok = out.drc.length === 0;
return out;
