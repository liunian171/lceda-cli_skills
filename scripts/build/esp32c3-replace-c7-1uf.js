/**
 * 把 P2 的 C7 从 100nF（C1591）替换为真实系统库 1uF/50V/X5R/0603（C15849，CL10A105KB8NNNC）。
 * 依据：ESP32-C3-WROOM-02 数据手册 §9：EN 的 RC 延迟推荐 R=10kΩ、C=1µF。
 * 器件 pin 几何与 C1591 相同（1(-20,0)/2(20,0)），保持原锚点 (380,530) rot90，导线/网络不动；
 * 删除旧器件后在同一坐标放置新器件，回读引脚、网络与 DRC。
 */
const PID = 'd800722d3977ab2deb11690b483f2444353e8c166978a06f88f73b52b32c55aa';
const PAGE = 'ba72b7c35aca512b';
const PAGENAME = '主控与下载复位';
const LCSC = 'C15849';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const idOf = (r) => r && (r.primitiveId || r.id || (typeof r === 'string' ? r : null));
const out = { ok: false, steps: [], errors: [] };
if (String((await eda.dmt_Project.getCurrentProjectInfo()).uuid) !== PID) throw new Error('PROJECT_MISMATCH');
try {
  const tab = await eda.dmt_EditorControl.openDocument(PAGE);
  if (!(await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000))) throw new Error('NOT_READY');
  await eda.dmt_EditorControl.activateDocument(tab);
  await sleep(800);
  if (String((await eda.dmt_Schematic.getCurrentSchematicPageInfo()).uuid) !== PAGE) throw new Error('NOT_ACTIVE');
  const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const c7 = cs.find((c) => { try { return c.getState_Designator() === 'C7'; } catch (e) { return false; } });
  if (!c7) throw new Error('C7_NOT_FOUND');
  const old = { id: c7.primitiveId, x: Number(c7.getState_X()), y: Number(c7.getState_Y()), rot: Number(c7.getState_Rotation()) };
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const supplier = attrs.find((a) => a.parentPrimitiveId === c7.primitiveId && (a.key === 'Supplier Part' || a.key === 'SupplierPart'));
  const oldValue = attrs.find((a) => a.parentPrimitiveId === c7.primitiveId && a.key === 'Value');
  out.steps.push({ k: 'before', old, supplier: supplier && supplier.value, value: oldValue && oldValue.value });
  if (old.x !== 380 || old.y !== 530 || old.rot !== 90) throw new Error('UNEXPECTED_C7_POSE ' + JSON.stringify(old));
  await eda.sch_PrimitiveComponent.delete(old.id);
  await sleep(1000);
  const dev = await eda.lib_Device.getByLcscIds(LCSC);
  if (!dev) throw new Error('DEVICE_NOT_FOUND');
  const ret = await eda.sch_SourcePrimitiveComponent.add({
    projectId: PID, schematicName: 'Schematic1', pageName: PAGENAME,
    libraryUuid: dev.libraryUuid || dev.symbol.libraryUuid,
    name: dev.name, x: old.x, y: old.y, designator: 'C7', rotation: old.rot, mirror: false,
  });
  out.steps.push({ k: 'add', ok: ret && ret.ok, ret: ret && (ret.value || ret.error || ret) });
  if (!ret || !ret.ok) throw new Error('ADD_FAILED ' + JSON.stringify(ret).slice(0, 300));
  const newId = (ret.value && (ret.value.primitiveId || ret.value.id)) ? String(ret.value.primitiveId || ret.value.id) : null;
  await sleep(1500);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  await sleep(500);
  const cs2 = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const c7b = (newId && cs2.find((c) => c.primitiveId === newId)) || cs2.find((c) => { try { return c.getState_Designator() === 'C7'; } catch (e) { return false; } });
  if (!c7b) throw new Error('NEW_C7_NOT_FOUND');
  const newCompId = c7b.primitiveId;
  let pins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(newCompId)) || [];
  out.steps.push({ k: 'pinsRaw', pins: pins.map((p) => ({ keys: Object.keys(p), n: p.pinNumber ?? p.number, name: p.pinName ?? p.name, x: p.x, y: p.y, noConnect: p.noConnected })) });
  const attrs2 = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  const c7attrs = attrs2.filter((a) => a.parentPrimitiveId === newCompId && ['Value', 'Supplier Part', 'Manufacturer Part', 'Name', 'Designator'].includes(a.key));
  out.steps.push({ k: 'attrs', attrs: c7attrs.map((a) => ({ id: a.primitiveId, key: a.key, value: String(a.value), vis: a.valueVisible })) });
  // 与 E34 同源的属性规范化：Name 若为字面量则改为 ={Value}。
  const na = attrs2.find((a) => a.parentPrimitiveId === newCompId && a.key === 'Name');
  if (na && String(na.value) !== '={Value}') {
    await eda.sch_PrimitiveAttribute.modify(na.primitiveId, { value: '={Value}' });
    out.steps.push({ k: 'normalizeName', from: String(na.value) });
    await sleep(600);
  }
  const sv = await eda.sch_Document.save();
  out.steps.push({ k: 'save', r: sv });
  await sleep(1400);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  await sleep(600);
  // 回读 C7 两个引脚所属网络与 DRC
  const nl = JSON.parse(await eda.sch_Netlist.getNetlist());
  const pinNet = {};
  for (const k of Object.keys(nl.components || {})) {
    const c = nl.components[k]; const des = (c.props && c.props.Designator) || k;
    if (des !== 'C7') continue;
    for (const [p, info] of Object.entries(c.pinInfoMap || {})) pinNet[String((info || {}).number ?? p)] = (info || {}).net || '';
  }
  const drc = await eda.sch_Drc.check(true, false, true);
  out.steps.push({ k: 'after', newCompId, pinNet, drc: (drc || []).map((e) => ({ type: e.type, rule: e.rule, primitives: (e.primitives || []).map((x) => x.name) })) });
  out.ok = sv === true && (drc || []).length === 0 && pinNet['1'] === 'EN' && pinNet['2'] === 'GND';
} catch (e) { out.errors.push(String((e && e.stack) || e)); }
return out;
