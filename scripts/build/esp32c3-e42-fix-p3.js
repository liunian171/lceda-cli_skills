/**
 * E42 / L-079 原工程就地修复 · P3（扩展排针与指示 · c33-user-led）
 *  LED_USER 标签锚点 (290,560) → (270,560)：8 字符文字框 [270..306.8]×[560..570]，
 *  不再覆盖 LED2.1(320,560)/LED2 引脚外接框；仍在本段导线 (260,560)-(320,560) 上、落 5 栅格。
 * 运行：lceda-pro invoke --session <sid> --code-file scripts/build/esp32c3-e42-fix-p3.js
 */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PAGE_UUID = '394c8e9db00ce82c';
const out = { ok: false, script: 'esp32c3-e42-fix-p3', page: null, steps: [], errors: [], warnings: [], ops: [] };
const err = (m) => out.errors.push(String(m));
const numv = (v) => (v && typeof v === 'object' && 'value' in v) ? Number(v.value) : Number(v);
const ATTR_ID = '3719ae6ecd16ff4f';
const WIRE_ID = '6649b805c2441224';
const FROM = [290, 560], TO = [270, 560];

try {
  const info = await eda.dmt_Project.getCurrentProjectInfo();
  const PID = String(info.uuid);
  out.projectId = PID;
  const tab = PAGE_UUID + '@' + PID;
  const openRet = await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch((e) => 'ERR ' + String(e));
  let ready = await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000).catch(() => false);
  if (ready === false && typeof openRet === 'string' && openRet && openRet !== tab) ready = await eda.dmt_EditorControl.waitForDocumentReady(openRet, 20000).catch(() => false);
  if (ready === false) err('DOCUMENT_NOT_READY ' + tab);
  await eda.dmt_EditorControl.activateDocument(typeof openRet === 'string' && openRet ? openRet : tab).catch(() => null);
  await sleep(900);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo().catch(() => null);
  out.page = cur ? { uuid: String(cur.uuid), name: String(cur.name) } : null;
  if (!cur || String(cur.uuid) !== PAGE_UUID) err('NOT_ACTIVE_PAGE ' + JSON.stringify(out.page));
  if (out.errors.length) return out;

  const getAttrs = async () => (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const getWires = async () => (await eda.sch_PrimitiveWire.getAll()) || [];
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  await sleep(300);
  const ws0 = await getWires();
  const w = ws0.find((x) => String(x.primitiveId ?? x.id) === WIRE_ID);
  if (!w || String(w.net ?? '') !== 'LED_USER') err('PRECONDITION wire ' + WIRE_ID + ' missing or net != LED_USER: ' + (w ? w.net : 'none'));
  const attrs0 = await getAttrs();
  const a0 = attrs0.find((x) => String(x.primitiveId) === ATTR_ID);
  out.before = a0 ? { id: ATTR_ID, value: a0.value, x: numv(a0.x), y: numv(a0.y), visible: a0.valueVisible, parent: String(a0.parentPrimitiveId ?? '') } : null;
  if (!a0 || a0.value !== 'LED_USER' || String(a0.parentPrimitiveId) !== WIRE_ID) err('PRECONDITION attr ' + ATTR_ID + ' mismatch: ' + JSON.stringify(out.before));
  if (out.errors.length) return out;

  if (numv(a0.x) === TO[0] && numv(a0.y) === TO[1]) { out.ok = true; out.alreadyFixed = true; return out; }
  if (numv(a0.x) !== FROM[0] || numv(a0.y) !== FROM[1]) err('PRECONDITION unexpected current anchor ' + a0.x + ',' + a0.y);
  if (out.errors.length) return out;

  let r = null, e = null;
  try { r = await eda.sch_PrimitiveAttribute.modify(ATTR_ID, { x: TO[0], y: TO[1] }); } catch (ex) { e = String((ex && ex.message) || ex); }
  out.ops.push({ id: ATTR_ID, from: FROM, to: TO, err: e });
  if (e) err('LABEL_MOVE_EXC ' + e);
  await sleep(800);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  const a2 = (await getAttrs()).find((x) => String(x.primitiveId) === ATTR_ID);
  out.after = a2 ? { x: numv(a2.x), y: numv(a2.y), visible: a2.valueVisible, value: a2.value, parent: String(a2.parentPrimitiveId ?? '') } : null;
  if (!out.after || out.after.x !== TO[0] || out.after.y !== TO[1] || out.after.visible !== true || out.after.parent !== WIRE_ID) err('LABEL_READBACK ' + JSON.stringify(out.after));
  if (out.errors.length) return out;

  let sv = null;
  try { sv = await eda.sch_Document.save(); } catch (ex) { err('SAVE_EXC ' + String((ex && ex.message) || ex)); }
  out.saved = sv === true || (sv && sv.ok === true);
  await sleep(900);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  let drc = [];
  try { drc = (await eda.sch_Drc.check(true, false, true)) || []; } catch (ex) { err('DRC_EXC ' + String((ex && ex.message) || ex)); }
  out.drc = drc.map((d) => ({ type: d.type, rule: d.rule }));
  if (!out.saved) err('SAVE_FAILED');
  if (out.drc.length) err('DRC_NOT_ZERO ' + out.drc.length);
  out.ok = out.errors.length === 0;
} catch (e) { err(String((e && e.stack) || e)); }
return out;
