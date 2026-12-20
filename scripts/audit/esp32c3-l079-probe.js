/**
 * L-079 只读探针：ESP32-C3 当前活页态（不写）。
 * 输出每页：页面信息 / 器件(含 world pins)/ netflag / 全部 ATTR（含 fontSize 等样式） /
 *           WIRE 源 LINE 真几何 / netMap / DRC。
 */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const parseSrc = (src) => {
  const recs = [];
  for (const ln of String(src || '').split(/\r?\n/)) {
    const p = ln.indexOf('||');
    if (p < 0) continue;
    try {
      const head = JSON.parse(ln.slice(0, p).trim());
      const body = JSON.parse(ln.slice(p + 2).trim().replace(/\|+\s*$/, '').trim());
      recs.push({ type: head.type, id: head.id, body });
    } catch (e) { /* ignore */ }
  }
  return recs;
};
const num = (v) => (v && typeof v === 'object' && 'value' in v) ? Number(v.value) : Number(v);
const state = (obj, name) => { try { const v = obj[name]; if (v !== undefined) return v; } catch (e) {} return undefined; };
const out = { ok: false, project: null, pages: {} };
try {
  const info = await eda.dmt_Project.getCurrentProjectInfo();
  out.project = { uuid: String(info.uuid), friendlyName: info.friendlyName || null };
  await eda.dmt_Project.waitForReady().catch(() => false);
  await sleep(800);
  const infos = (await eda.dmt_Schematic.getAllSchematicPagesInfo()) || [];
  out.pagesInfo = infos.map((p) => ({ uuid: String(p.uuid), name: p.name, showTitleBlock: Boolean(p.showTitleBlock) }));
  for (let pi = 0; pi < infos.length; pi++) {
    if (pi >= 3) break; // 只查三张电路图页；P4 为明细表页
    const pg = infos[pi];
    const uuid = String(pg.uuid);
    const tag = 'P' + (pi + 1);
    const tab = uuid + '@' + out.project.uuid;
    await eda.dmt_EditorControl.openDocument(uuid);
    await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000).catch(() => null);
    await eda.dmt_EditorControl.activateDocument(tab).catch(() => null);
    await sleep(900);
    const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
    const page = { uuid, name: cur ? cur.name : pg.name, showTitleBlock: Boolean(pg.showTitleBlock), flags: [], components: [], attrs: [], wires: [], netMap: {}, drc: null };
    if (!cur || String(cur.uuid) !== uuid) throw new Error('NOT_ACTIVE ' + tag);
    const comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
    for (const c of comps) {
      const cid = String(c.primitiveId ?? c.id ?? '');
      const ctype = String(state(c, 'componentType') ?? '');
      const x = num(state(c, 'x')), y = num(state(c, 'y'));
      const rot = num(state(c, 'rotation') ?? 0);
      if (ctype === 'netflag') { page.flags.push({ id: cid, x, y, rot, net: String(state(c, 'net') ?? '') }); continue; }
      const des = String(state(c, 'designator') ?? '');
      if (!/^[A-Z]+\d+$/.test(des)) continue;
      let pins = [];
      try {
        const ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(cid)) || [];
        pins = ps.map((p) => {
          const raw = state(p, 'noConnected');
          let nc = raw === true ? true : (raw && typeof raw === 'object' && 'value' in raw ? !!raw.value : false);
          return { n: String(p.pinNumber ?? p.number ?? p.n ?? ''), name: String(p.pinName || p.name || ''), x: num(p.x), y: num(p.y), nc };
        });
      } catch (e) { pins = []; }
      page.components.push({ ref: des, id: cid, x, y, rot, pins });
    }
    const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
    page.wires = ws.map((w) => ({ id: String(w.primitiveId), net: String(w.net || '') }));
    const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
    page.attrs = attrs.map((a) => ({
      id: String(a.primitiveId), key: a.key, value: a.value == null ? null : String(a.value),
      x: a.x == null ? null : a.x, y: a.y == null ? null : a.y, rot: a.rotation ?? null,
      fontSize: a.fontSize ?? null, align: a.align ?? null, alignMode: a.alignMode ?? null,
      visible: a.valueVisible, keyVisible: a.keyVisible ?? null, parent: a.parentPrimitiveId || null,
      fontFamily: a.fontFamily ?? null, fontWeight: a.fontWeight ?? null, color: a.color ?? null,
    }));
    // 源 LINE 真几何
    try {
      const src = await eda.sys_FileManager.getDocumentSource('active');
      const recs = parseSrc(src);
      const netByGroup = {};
      for (const r of recs) {
        if (r.type === 'ATTR' && r.body && r.body.key === 'NET' && r.body.parentId) netByGroup[String(r.body.parentId)] = r.body.value;
      }
      page.sourceLines = recs.filter((r) => r.type === 'LINE' && r.body && r.body.lineGroup).map((r) => ({
        group: String(r.body.lineGroup), net: netByGroup[String(r.body.lineGroup)] || '',
        seg: [r.body.startX, r.body.startY, r.body.endX, r.body.endY],
      }));
    } catch (e) { page.sourceLinesErr = String(e).slice(0, 200); }
    try {
      const nl = JSON.parse(await eda.sch_Netlist.getNetlist());
      const nm = {};
      for (const k of Object.keys(nl.components || {})) {
        const c = nl.components[k]; const d = (c.props && c.props.Designator) || k; const pm = c.pinInfoMap || {};
        for (const p of Object.keys(pm)) { const inf = pm[p] || {}; if (!inf.net) continue; (nm[inf.net] = nm[inf.net] || []).push(d + '.' + (inf.number ?? p)); }
      }
      for (const n of Object.keys(nm)) nm[n].sort();
      page.netMap = nm;
    } catch (e) { page.netErr = String(e).slice(0, 200); }
    try { const r = await eda.sch_Drc.check(true, false, true); page.drc = Array.isArray(r) ? r.length : -1; } catch (e) { page.drcErr = String(e).slice(0, 120); }
    out.pages[tag] = page;
  }
  out.ok = true;
} catch (e) { out.ok = false; out.error = String((e && e.stack) || e); }
return out;
