/**
 * E42 补丁 · P1：新建 WIRE 组自动生成的 Name 属性默认 valueVisible=true（会在锚点处多画一个 "GND"）→ 隐藏。
 * 作用于 E42 在 P1 新建的 g_in_gnd (86e26635eec941ec) 与 g_out_gnd (c20ba3e7de29fb89)。
 */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PAGE_UUID = '01e8a8f033fb9259';
const out = { ok: false, script: 'esp32c3-e42-fix-p1-names', errors: [], ops: [], readback: [] };
const err = (m) => out.errors.push(String(m));
const WIRE_IDS = { '86e26635eec941ec': 'g_in_gnd', 'c20ba3e7de29fb89': 'g_out_gnd' };
try {
  const info = await eda.dmt_Project.getCurrentProjectInfo();
  const PID = String(info.uuid);
  const tab = PAGE_UUID + '@' + PID;
  await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch(() => null);
  let ready = await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000).catch(() => false);
  if (ready === false) err('DOCUMENT_NOT_READY');
  await eda.dmt_EditorControl.activateDocument(tab).catch(() => null);
  await sleep(900);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo().catch(() => null);
  if (!cur || String(cur.uuid) !== PAGE_UUID) { err('NOT_ACTIVE_PAGE'); return out; }
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  await sleep(250);
  const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  const have = new Set(ws.map((w) => String(w.primitiveId ?? w.id ?? '')));
  for (const id of Object.keys(WIRE_IDS)) if (!have.has(id)) err('WIRE_MISSING ' + WIRE_IDS[id] + ' ' + id);
  if (out.errors.length) return out;
  let attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  for (const id of Object.keys(WIRE_IDS)) {
    const names = attrs.filter((a) => String(a.parentPrimitiveId ?? '') === id && a.key === 'Name');
    if (names.length !== 1) { err('WIRE_NAME_COUNT ' + WIRE_IDS[id] + ' = ' + names.length); continue; }
    const a = names[0];
    if (a.valueVisible !== false) {
      let r = null, e = null;
      try { r = await eda.sch_PrimitiveAttribute.modify(String(a.primitiveId), { valueVisible: false }); } catch (ex) { e = String((ex && ex.message) || ex); }
      out.ops.push({ key: WIRE_IDS[id], attrId: String(a.primitiveId), from: a.valueVisible, to: false, err: e });
      if (e) err('NAME_HIDE_EXC ' + WIRE_IDS[id] + ': ' + e);
      await sleep(180);
    }
  }
  await sleep(600);
  attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  for (const id of Object.keys(WIRE_IDS)) {
    const names = attrs.filter((a) => String(a.parentPrimitiveId ?? '') === id && a.key === 'Name');
    const rec = names.map((a) => ({ attrId: String(a.primitiveId), value: a.value, vis: a.valueVisible }));
    out.readback.push({ key: WIRE_IDS[id], rec });
    if (!rec.length || rec.some((x) => x.vis !== false)) err('NAME_STILL_VISIBLE ' + WIRE_IDS[id] + ' ' + JSON.stringify(rec));
  }
  if (out.errors.length) return out;
  let sv = null;
  try { sv = await eda.sch_Document.save(); } catch (ex) { err('SAVE_EXC ' + String((ex && ex.message) || ex)); }
  out.saved = sv === true || (sv && sv.ok === true);
  await sleep(800);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  let drc = [];
  try { drc = (await eda.sch_Drc.check(true, false, true)) || []; } catch (ex) { err('DRC_EXC ' + String((ex && ex.message) || ex)); }
  out.drc = drc.length;
  if (!out.saved) err('SAVE_FAILED');
  if (drc.length) err('DRC_NOT_ZERO ' + drc.length);
  out.ok = out.errors.length === 0;
} catch (e) { err(String((e && e.stack) || e)); }
return out;
