/**
 * L-078 只读探针：给 e41-audit.py 提供活页的组件/极性/NC 真相。
 * 只调用 getAll / getAllPinsByPrimitiveId，不做任何写操作。
 * 用法：lceda-pro invoke --session ... --file scripts/audit/esp32c3-e41-probe.js
 * 返回：{pages:{P1:{pageUuid,name,flags:[...],components:[...]},...}}
 */
const PID = 'd800722d3977ab2deb11690b483f2444353e8c166978a06f88f73b52b32c55aa';
const PAGES = [['P1', '01e8a8f033fb9259'], ['P2', '88902fbb7c8eba23'], ['P3', '394c8e9db00ce82c']];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const num = (v) => (v && typeof v === 'object' && 'value' in v) ? Number(v.value) : Number(v);
const state = (obj, name, getter) => {
  try { const v = obj[name]; if (v !== undefined) return v; } catch (e) {}
  try { if (typeof obj[getter] === 'function') return obj[getter](); } catch (e) {}
  return undefined;
};
const pinN = (p) => String(p.pinNumber ?? p.number ?? p.n ?? p.name ?? '');
const pinId = (p) => String(p.primitiveId ?? p.id ?? '');
const out = { ok: false, projectId: PID, pages: {} };
try {
  const info = await eda.dmt_Project.getCurrentProjectInfo();
  if (String(info.uuid) !== PID) throw new Error('PROJECT_MISMATCH ' + String(info.uuid));
  for (const [tag, uuid] of PAGES) {
    const tab = await eda.dmt_EditorControl.openDocument(uuid);
    if (!(await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000))) throw new Error('NOT_READY ' + uuid);
    await eda.dmt_EditorControl.activateDocument(tab);
    await sleep(500);
    const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
    if (String(cur.uuid) !== uuid) throw new Error('NOT_ACTIVE ' + uuid);
    const comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
    const page = { tag, pageUuid: uuid, pageName: cur.name, flags: [], components: [] };
    for (const c of comps) {
      const ctype = String(state(c, 'componentType', 'getState_ComponentType') ?? '');
      const cid = String(c.primitiveId ?? c.id ?? '');
      const x = num(state(c, 'x', 'getState_X') ?? state(c, 'x', 'getState_X'));
      const y = num(state(c, 'y', 'getState_Y') ?? state(c, 'y', 'getState_Y'));
      const rot = num(state(c, 'rotation', 'getState_Rotation') ?? 0);
      if (ctype === 'netflag') {
        page.flags.push({ id: cid, x, y, rot, net: String(state(c, 'net', 'getState_Net') ?? '') });
        continue;
      }
      const ref = String(state(c, 'designator', 'getState_Designator') ?? '');
      if (!/^[A-Z]+\d+$/.test(ref)) continue;
      let pins = [];
      try {
        const ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(cid)) || [];
        pins = ps.map((p) => {
          let nc = null;
          const raw = state(p, 'noConnected', 'getState_NoConnected');
          if (raw === true || raw === false) nc = raw;
          else if (raw && typeof raw === 'object' && 'value' in raw) nc = !!raw.value;
          return { n: pinN(p), name: String(p.name ?? ''), x: num(p.x), y: num(p.y), pinId: pinId(p), nc };
        });
      } catch (e) { pins = []; }
      page.components.push({ ref, id: cid, x, y, rot, pins });
    }
    out.pages[tag] = page;
  }
  out.ok = true;
} catch (e) {
  out.ok = false; out.error = String((e && e.stack) || e);
}
return out;
