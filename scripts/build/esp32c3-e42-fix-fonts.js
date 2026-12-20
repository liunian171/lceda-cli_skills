/**
 * E42 / L-079 原工程就地修复 · 字号归一（P1 的 C1、C2；P2 的 C5 已在 p2 脚本中随移动一并处理）
 *  - Designator / Name 的 fontSize 6.75（C2922480 库模板自带）→ null（继承默认）
 *  - Name `={Value}` 原本 valueVisible=false 被隐藏 → 显示；对齐到常规电容的位置（与 C3/C4/C6 同款）：
 *      C1 anchor(220,570): Designator(235,570) Name(235,560)
 *      C2 anchor(600,580): Designator(615,580) Name(615,570)
 * 运行：lceda-pro invoke --session <sid> --code-file scripts/build/esp32c3-e42-fix-fonts.js
 */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PAGE_UUID = '01e8a8f033fb9259';
const PAGE_NAME = 'USB-C供电与LDO';
const out = { ok: false, script: 'esp32c3-e42-fix-fonts', page: null, steps: [], errors: [], warnings: [], ops: [], readback: {} };
const err = (m) => out.errors.push(String(m));
const numv = (v) => (v && typeof v === 'object' && 'value' in v) ? Number(v.value) : Number(v);

// attr ids from L-079 live probe (P1)
const TARGETS = [
  { ref: 'C1', key: 'Designator', id: '91494ceee885e1a4', patch: { fontSize: null } },
  { ref: 'C1', key: 'Name', id: '8f27fea6a5ba6751', patch: { fontSize: null, valueVisible: true, x: 235, y: 560, alignMode: null } },
  { ref: 'C2', key: 'Designator', id: '193a70b8eebdaa63', patch: { fontSize: null } },
  { ref: 'C2', key: 'Name', id: 'c63234aff74fcf52', patch: { fontSize: null, valueVisible: true, x: 615, y: 570, alignMode: null } },
];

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
  const getComps = async () => (await eda.sch_PrimitiveComponent.getAll()) || [];
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  await sleep(300);
  const attrs0 = await getAttrs();
  const cs0 = await getComps();
  const compByRef = {};
  for (const c of cs0) { if (String(c.componentType ?? '') === 'netflag') continue; try { compByRef[String(c.designator ?? '')] = c; } catch (e) {} }
  out.before = {};
  for (const t of TARGETS) {
    const a = attrs0.find((x) => String(x.primitiveId) === t.id);
    const c = compByRef[t.ref];
    out.before[t.ref + '.' + t.key] = a ? { x: a.x, y: a.y, fs: a.fontSize ?? null, vis: a.valueVisible ?? null, value: a.value, parentOk: !!c && String(a.parentPrimitiveId) === String(c.primitiveId ?? c.id) } : null;
    if (!a) err('ATTR_MISSING ' + t.ref + '.' + t.key + ' ' + t.id);
    if (a && c && String(a.parentPrimitiveId) !== String(c.primitiveId ?? c.id)) err('ATTR_PARENT_MISMATCH ' + t.ref + '.' + t.key);
  }
  if (out.errors.length) return out;

  for (const t of TARGETS) {
    let r = null, e = null;
    try { r = await eda.sch_PrimitiveAttribute.modify(t.id, t.patch); } catch (ex) { e = String((ex && ex.message) || ex); }
    out.ops.push({ ref: t.ref, key: t.key, id: t.id, patch: t.patch, err: e, r: e ? null : (typeof r === 'object' ? 'obj' : String(r).slice(0, 60)) });
    if (e) err('ATTR_MODIFY_EXC ' + t.ref + '.' + t.key + ': ' + e);
    await sleep(220);
  }
  await sleep(700);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);

  const attrs2 = await getAttrs();
  for (const t of TARGETS) {
    const a = attrs2.find((x) => String(x.primitiveId) === t.id);
    const rec = a ? { x: a.x, y: a.y, fs: a.fontSize ?? null, vis: a.valueVisible ?? null, alignMode: a.alignMode ?? null, value: a.value } : null;
    out.readback[t.ref + '.' + t.key] = rec;
    if (!rec) { err('ATTR_READBACK_MISSING ' + t.ref + '.' + t.key); continue; }
    if (t.patch.fontSize === null && rec.fs !== null) err('FONT_NOT_NULL ' + t.ref + '.' + t.key + ' = ' + rec.fs);
    if (t.patch.valueVisible === true && rec.vis !== true) err('NOT_VISIBLE ' + t.ref + '.' + t.key);
    if (t.patch.x !== undefined && (numv(rec.x) !== t.patch.x || numv(rec.y) !== t.patch.y)) err('POSITION_MISMATCH ' + t.ref + '.' + t.key + ' ' + rec.x + ',' + rec.y);
    if (t.patch.alignMode === null && rec.alignMode !== null) out.warnings.push('alignMode not cleared for ' + t.ref + '.' + t.key + ' = ' + rec.alignMode);
  }
  if (out.errors.length) return out;

  let sv = null;
  try { sv = await eda.sch_Document.save(); } catch (ex) { err('SAVE_EXC ' + String((ex && ex.message) || ex)); }
  out.saved = sv === true || (sv && sv.ok === true);
  await sleep(900);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  let drc = [];
  try { drc = (await eda.sch_Drc.check(true, false, true)) || []; } catch (ex) { err('DRC_EXC ' + String((ex && ex.message) || ex)); }
  out.drc = drc.map((d) => ({ type: d.type, rule: d.rule, names: (d.primitives || []).map((p) => p.name || p.primitiveId).slice(0, 3) }));
  if (!out.saved) err('SAVE_FAILED');
  if (out.drc.length) err('DRC_NOT_ZERO ' + out.drc.length);
  out.ok = out.errors.length === 0;
} catch (e) { err(String((e && e.stack) || e)); }
return out;
