/**
 * schematic-brief.js —— 只读原理图现状摘要（L-134）
 *
 * 目标：让 AI 不直接读 .eprj3/.esch2 文件，也能用一次只读调用了解当前原理图的
 *       “绘制情况（页面/器件/引脚/图框/注释/导线几何）+ 设计情况（网表/网络/DRC）”。
 * 数据源：当前活工程的 EDA API（实时内存/已保存态）；坐标已是原理图 world 坐标。
 * 用法：
 *   lceda-pro invoke --session <sid> --timeout 180000 --code-file scripts/audit/schematic-brief.js \
 *     --args '{"detail":false}' > design/xxx-brief.json
 * args（均可选）：
 *   detail: true 时额外返回 wireGroups（源 LINE 真几何）、attrs/labels、frames、texts、drcItems；默认 false 只返回摘要
 *   pages: ['P1','P2'] 或 ['USB输入与串口'] 或 [uuid] 过滤；省略=当前 Schematic 的所有页
 * 说明：
 *   - 本脚本只读：openDocument/activateDocument/getAll*，不 modify/create/delete/save。
 *   - 结束时恢复调用前激活页（若找到）。
 *   - 导线分支组真几何来自 sys_FileManager.getDocumentSource('active') 的源 LINE；
 *     wire.getAll().line 对分支组是伪几何（AGENTS 16），本脚本仅用它做 count，不用于几何摘要。
 *   - 更严格的验收（wire-audit / wire-graph-audit / check-coincide / preflight / renderRegion）仍按 AGENTS/docs 执行；
 *     本摘要是“先读状态”的入口，不替代写后验收。
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const safe = (fn, d = null) => { try { const v = fn(); return v === undefined ? d : v; } catch (e) { return d; } };

function parseSourceGroups(src) {
  const groups = {};
  for (const ln of String(src || '').split(/\r?\n/)) {
    const p = ln.indexOf('||'); if (p < 0) continue;
    let h, b;
    try { h = JSON.parse(ln.slice(0, p).trim()); b = JSON.parse(ln.slice(p + 2).trim().replace(/\|+\s*$/, '').trim()); } catch (e) { continue; }
    if (h && h.type === 'LINE' && b && b.lineGroup) {
      const g = String(b.lineGroup);
      (groups[g] = groups[g] || { segments: [], nets: [] }).segments.push([Number(b.startX), -Number(b.startY), Number(b.endX), -Number(b.endY)]);
    }
    if (h && h.type === 'ATTR' && b && b.key === 'NET' && b.parentId) {
      const g = String(b.parentId);
      (groups[g] = groups[g] || { segments: [], nets: [] }).nets.push(String(b.value));
    }
  }
  return groups;
}

const info = await eda.dmt_Project.getCurrentProjectInfo();
const project = { uuid: String(info.uuid), friendlyName: info.friendlyName || info.name || null };
const allPages = (await eda.dmt_Schematic.getAllSchematicPagesInfo().catch(() => [])) || [];
const initial = await eda.dmt_Schematic.getCurrentSchematicPageInfo().catch(() => null);
const wanted = Array.isArray(args.pages) ? args.pages.map(String) : null;
const selected = allPages.filter((p, i) => !wanted || wanted.includes('P' + (i + 1)) || wanted.some((w) => w === String(p.uuid) || w === String(p.name || '')));
const out = {
  schema: 'schematic-brief/v1', source: 'live-eda-api', generatedAt: new Date().toISOString(), project,
  detail: args.detail === true, pageOrder: allPages.map((p, i) => ({ tag: 'P' + (i + 1), uuid: String(p.uuid), name: p.name || null })),
  netMap: null, pages: [], notes: [],
};
let netMapFetched = false;

for (let idx = 0; idx < selected.length; idx++) {
  const pg = selected[idx];
  const order = allPages.indexOf(pg);
  const tag = 'P' + (order + 1);
  const uuid = String(pg.uuid);
  const tab = uuid + '@' + project.uuid;
  try {
    await eda.dmt_EditorControl.openDocument(uuid).catch(() => null);
    await eda.dmt_EditorControl.waitForDocumentReady(tab, 15000).catch(() => null);
    let cur = null;
    for (let k = 0; k < 12; k++) {
      await eda.dmt_EditorControl.activateDocument(tab).catch(() => null);
      await sleep(650);
      cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo().catch(() => null);
      if (cur && String(cur.uuid) === uuid) break;
      await eda.dmt_EditorControl.openDocument(uuid).catch(() => null);
    }
    if (!cur || String(cur.uuid) !== uuid) throw new Error('NOT_ACTIVE_PAGE ' + tag);
    await sleep(700);
    // Read retry: a visible/user session may be switching pages concurrently; re-activate and retry getAll before failing the page.
    let cs = null, lastReadErr = null;
    for (let attempt = 0; attempt < 4 && !cs; attempt++) {
      await eda.dmt_EditorControl.activateDocument(tab).catch(() => null);
      await sleep(800 + attempt * 400);
      try { const r = await eda.sch_PrimitiveComponent.getAll(); if (Array.isArray(r)) cs = r; } catch (e) { lastReadErr = e; cs = null; }
    }
    if (!cs) throw lastReadErr || new Error('GET_ALL_COMPONENTS_FAILED ' + tag);
    const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
    const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
    const texts = (await eda.sch_PrimitiveText.getAll().catch(() => [])) || [];
    const rects = (await eda.sch_PrimitiveRectangle.getAll().catch(() => [])) || [];
    let src = '';
    try { src = await eda.sys_FileManager.getDocumentSource('active'); } catch (e) {}
    const sourceGroups = parseSourceGroups(src);
    let drcRaw = null, drcErr = null;
    try { drcRaw = await eda.sch_Drc.check(true, false, true); } catch (e) { drcErr = String(e && e.message ? e.message : e).slice(0, 200); }
    const drcItems = Array.isArray(drcRaw) ? drcRaw.map((e) => ({ type: e.type || null, rule: e.rule || null, prims: (e.primitives || []).map((p) => p.name || p) })) : [];
    const drcByType = {}; for (const e of drcItems) drcByType[e.type || 'unknown'] = (drcByType[e.type || 'unknown'] || 0) + 1;

    const comps = [];
    for (const c of cs) {
      const pinsRaw = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId).catch(() => [])) || [];
      const ca = attrs.filter((a) => String(a.parentPrimitiveId) === String(c.primitiveId));
      // Resolve the human-visible value: Name may be a template such as "={Value}" or "={Manufacturer Part}".
      const amap = {}; for (const a of ca) amap[a.key] = String(a.value != null ? a.value : '');
      const resolveName = (s) => String(s || '').replace(/=\{([^}]+)\}/g, (m, k) => (amap[k] != null && amap[k] !== '' ? amap[k] : m));
      const rawName = amap.Name != null ? amap.Name : safe(() => c.getState_Name(), null);
      const displayValue = amap.Value != null && amap.Value !== '' ? amap.Value : resolveName(rawName);
      const comp = {
        id: String(c.primitiveId), ref: safe(() => c.getState_Designator(), null), componentType: c.componentType || null,
        x: Number(safe(() => c.getState_X(), null)), y: Number(safe(() => c.getState_Y(), null)), rot: Number(safe(() => c.getState_Rotation(), 0)),
        value: displayValue, name: resolveName(rawName), rawName,
        mpn: amap['Manufacturer Part'] || null, description: amap.Description ? amap.Description.slice(0, 200) : null,
        pins: pinsRaw.map((p) => ({ n: String(p.pinNumber != null ? p.pinNumber : (p.n != null ? p.n : (p.number != null ? p.number : ''))), name: p.pinName || p.name || null, x: Number(p.x), y: Number(p.y), nc: p.noConnected === true })),
        attrs: ca.map((a) => ({ key: a.key, value: String(a.value != null ? a.value : ''), x: a.x, y: a.y, visible: a.valueVisible !== false, fontSize: a.fontSize == null ? null : a.fontSize })),
      };
      if (c.componentType === 'netflag') comp.net = (ca.find((a) => a.key === 'Global Net Name') || {}).value || null;
      comps.push(comp);
    }

    if (!netMapFetched) {
      try {
        const nlRaw = await eda.sch_Netlist.getNetlist();
        const nl = typeof nlRaw === 'string' ? JSON.parse(nlRaw) : nlRaw;
        const nm = {};
        for (const k of Object.keys((nl && nl.components) || {})) {
          const c = nl.components[k]; const des = (c.props && c.props.Designator) || k;
          for (const p of Object.keys(c.pinInfoMap || {})) {
            const pi = c.pinInfoMap[p] || {}; if (!pi.net) continue;
            (nm[pi.net] = nm[pi.net] || []).push(des + '.' + (pi.number != null ? pi.number : p));
          }
        }
        for (const n of Object.keys(nm)) nm[n].sort();
        out.netMap = nm; netMapFetched = true;
      } catch (e) { out.notes.push('getNetlist failed: ' + String(e && e.message ? e.message : e).slice(0, 160)); }
    }

    const labels = attrs.filter((a) => a.key === 'Name' || a.key === 'Global Net Name').map((a) => ({ id: String(a.primitiveId), key: a.key, text: String(a.value || ''), x: a.x, y: a.y, visible: a.valueVisible !== false, parent: a.parentPrimitiveId || null }));
    const frames = rects.map((r) => ({ id: String(r.primitiveId), x: safe(() => r.getState_TopLeftX(), r.x), y: safe(() => r.getState_TopLeftY(), r.y), w: safe(() => r.getState_Width(), r.width), h: safe(() => r.getState_Height(), r.height) }));
    const wireGroups = Object.entries(sourceGroups).map(([id, g]) => {
      const wl = labels.filter((l) => String(l.parent) === id && l.key === 'Name');
      return { id, net: (g.nets || [])[0] || '', nets: g.nets || [], segments: g.segments, labels: wl.map((l) => ({ text: l.text, x: l.x, y: l.y, visible: l.visible })) };
    });
    const realComps = comps.filter((c) => c.componentType !== 'netflag' && c.ref);
    const netflags = comps.filter((c) => c.componentType === 'netflag');
    const page = {
      tag, uuid, name: cur.name || pg.name || null, showTitleBlock: cur.showTitleBlock !== undefined ? Boolean(cur.showTitleBlock) : Boolean(pg.showTitleBlock),
      counts: { components: comps.length, realComponents: realComps.length, netflags: netflags.length, wires: ws.length, wireGroups: wireGroups.length, labels: labels.length, visibleLabels: labels.filter((l) => l.visible).length, frames: frames.length, texts: texts.length, drc: drcItems.length, nets: out.netMap ? Object.keys(out.netMap).length : null, pinConnections: out.netMap ? Object.values(out.netMap).reduce((s, a) => s + a.length, 0) : null },
      drc: { total: drcItems.length, byType: drcByType, error: drcErr, items: drcItems },
      // compact design view (always): ref/value/footprint/位置/引脚名与NC；不含大属性表
      components: realComps.map((c) => ({ ref: c.ref, value: c.value, name: c.name, mpn: c.mpn, description: c.description, x: c.x, y: c.y, rot: c.rot, pins: c.pins.map((p) => ({ n: p.n, name: p.name, nc: p.nc, x: p.x, y: p.y })) })),
      netflags: netflags.map((c) => ({ net: c.net, x: c.x, y: c.y, rot: c.rot })),
      notes: texts.map((t) => ({ content: String(t.content != null ? t.content : ''), x: t.x, y: t.y, fontSize: t.fontSize == null ? null : t.fontSize })),
    };
    if (out.detail) Object.assign(page, { wireGroups, frames, labels, texts: page.notes, rawComponents: comps });
    else page.notes = page.notes.filter((n) => String(n.content || '').trim());
    out.pages.push(page);
  } catch (e) {
    out.pages.push({ tag, uuid, name: pg.name || null, error: String((e && e.stack) || e).slice(0, 500) });
  }
}

// restore original active page to minimize disturbance (best effort, read-only)
if (initial && initial.uuid) {
  const tab0 = String(initial.uuid) + '@' + project.uuid;
  await eda.dmt_EditorControl.activateDocument(tab0).catch(() => null);
}
return out;
