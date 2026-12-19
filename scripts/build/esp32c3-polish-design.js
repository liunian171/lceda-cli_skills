/**
 * ESP32-C3 最小系统板：收尾文字位置调整（可重复执行，不依赖图元 ID 的硬编码）。
 * 仅将 J1 连接器的 Designator 与 Name(Value) 文字放到紧邻本体且不压壳地符号的位置；
 * 不改导线、器件位置、参数或电气连接。由脚本按 Designator="J1" 动态查找属性 ID。
 */
const PID = 'd800722d3977ab2deb11690b483f2444353e8c166978a06f88f73b52b32c55aa';
const PAGE = '01e8a8f033fb9259';
const TARGET = { Designator: [150, 305], Name: [150, 110] };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { ok: false, changes: [], errors: [] };
if (String((await eda.dmt_Project.getCurrentProjectInfo()).uuid) !== PID) throw new Error('PROJECT_MISMATCH');
try {
  const tab = await eda.dmt_EditorControl.openDocument(PAGE);
  if (!(await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000))) throw new Error('NOT_READY');
  await eda.dmt_EditorControl.activateDocument(tab);
  await sleep(800);
  if (String((await eda.dmt_Schematic.getCurrentSchematicPageInfo()).uuid) !== PAGE) throw new Error('NOT_ACTIVE');
  const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const j1 = cs.find((c) => { try { return c.getState_Designator() === 'J1'; } catch (e) { return false; } });
  if (!j1) throw new Error('J1_NOT_FOUND');
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  for (const key of ['Designator', 'Name']) {
    const a = attrs.find((x) => x.parentPrimitiveId === j1.primitiveId && x.key === key);
    if (!a) { out.errors.push('ATTR_NOT_FOUND ' + key); continue; }
    const [tx, ty] = TARGET[key];
    if (Number(a.x) !== tx || Number(a.y) !== ty) await eda.sch_PrimitiveAttribute.modify(a.primitiveId, { x: tx, y: ty });
    const after = ((await eda.sch_PrimitiveAttribute.getAll()) || []).find((x) => x.primitiveId === a.primitiveId);
    const ok = after && Number(after.x) === tx && Number(after.y) === ty;
    out.changes.push({ key, id: a.primitiveId, from: [a.x, a.y], to: [tx, ty], ok: !!ok });
    if (!ok) out.errors.push('READBACK_FAILED ' + key);
    await sleep(220);
  }
  const sv = await eda.sch_Document.save();
  await sleep(600);
  const drc = await eda.sch_Drc.check(true, false, true);
  out.drc = (drc || []).map((e) => ({ type: e.type, rule: e.rule }));
  out.saved = sv;
  out.ok = out.errors.length === 0 && out.drc.length === 0 && sv === true;
} catch (e) { out.errors.push(String((e && e.stack) || e)); }
return out;
