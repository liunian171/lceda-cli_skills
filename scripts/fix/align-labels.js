/**
 * align-labels.js —— 网络标签成列/成行批量对齐（硬约束 14）
 *
 * 只挪导线上 Name 标签的锚点（Attribute.modify 改 x/y）：不改导线、不挪器件、不改 parent；
 * 写后回读校验坐标 + parent 不变 + netMap 逐键 0 diff + 可见标签坐标不重合 + DRC 不增。
 *
 * 输入（--args JSON）：
 * {
 *   "pageUuid": "1ea7c759aced6d86",       // 可选；给了必须同时给 projectId
 *   "projectId": "50890104b60a4ad58b9ec7504028c606",
 *   "grid": 5, "dryRun": false, "save": true,
 *   "columns": [ { "x": 285, "y0": 370, "gap": 10, "ids": ["id_top", "id_next", ...] } ],
 *   "rows":    [ { "y": 340, "x0": 250, "gap": 10, "ids": ["id_left", "id_next", ...] } ],
 *   "targets": [ { "id": "id", "x": 285, "y": 410 } ]
 * }
 *  - columns：固定 x，ids 按 y 从 y0 起每 gap 一个（自上而下）；rows：固定 y，ids 按 x 从 x0 起每 gap 一个；
 *  - 标签 id 是 Attribute 图元的 primitiveId（snapshot.json 的 labels[].id 或 dump 出来的 Name 属性 id）；
 *  - 坐标必须落 grid 网格（默认 5）；同一标签不能重复出现在多个目标里。
 *
 * 幂等：已在目标坐标的标签 KEEP；重跑不产生新写入。
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const GRID = Number.isFinite(Number(args.grid)) ? Number(args.grid) : 5;
const out = { tag: 'align-labels', dryRun: !!args.dryRun, grid: GRID };
const errs = [];
const fail = (code, detail) => { errs.push({ code, detail: String(detail) }); };
const near = (a, b, tol = 0.01) => Math.abs(Number(a) - Number(b)) <= tol;
const onGrid = (v) => Math.abs(Number(v) / GRID - Math.round(Number(v) / GRID)) < 1e-6;

// ---------- 1. 目标清单 ----------
const targets = new Map();
const addTarget = (id, x, y, from) => {
  const key = String(id);
  if (!key) { fail('EMPTY_ID', from); return; }
  if (targets.has(key)) { fail('DUP_TARGET_ID', `${key} (${targets.get(key).from} / ${from})`); return; }
  targets.set(key, { id: key, x: Number(x), y: Number(y), from });
};
if (Array.isArray(args.columns)) {
  for (const col of args.columns) {
    const x = Number(col.x), y0 = Number(col.y0), gap = Number(col.gap === undefined ? 10 : col.gap);
    const ids = Array.isArray(col.ids) ? col.ids.map(String) : [];
    if (!Number.isFinite(x) || !Number.isFinite(y0) || !Number.isFinite(gap) || gap <= 0 || !ids.length) {
      fail('BAD_COLUMN', JSON.stringify(col));
      continue;
    }
    if (!onGrid(x)) fail('OFF_GRID', `column x=${x} 不在 ${GRID} 网格`);
    ids.forEach((id, i) => addTarget(id, x, y0 + i * gap, `column@x=${x}`));
  }
}
if (Array.isArray(args.rows)) {
  for (const row of args.rows) {
    const y = Number(row.y), x0 = Number(row.x0), gap = Number(row.gap === undefined ? 10 : row.gap);
    const ids = Array.isArray(row.ids) ? row.ids.map(String) : [];
    if (!Number.isFinite(y) || !Number.isFinite(x0) || !Number.isFinite(gap) || gap <= 0 || !ids.length) {
      fail('BAD_ROW', JSON.stringify(row));
      continue;
    }
    if (!onGrid(y)) fail('OFF_GRID', `row y=${y} 不在 ${GRID} 网格`);
    ids.forEach((id, i) => addTarget(id, x0 + i * gap, y, `row@y=${y}`));
  }
}
if (Array.isArray(args.targets)) {
  for (const t of args.targets) addTarget(t.id, t.x, t.y, 'targets');
}
if (!targets.size) fail('NEED_TARGETS', 'columns / rows / targets 至少给一个');
for (const t of targets.values()) {
  if (!Number.isFinite(t.x) || !Number.isFinite(t.y)) fail('BAD_TARGET', `${t.id} -> (${t.x},${t.y})`);
  else if (!onGrid(t.x) || !onGrid(t.y)) fail('OFF_GRID', `${t.id} -> (${t.x},${t.y}) 不在 ${GRID} 网格`);
}

// ---------- 2. 激活目标页 ----------
async function activateTarget() {
  if (!args.pageUuid) return true;
  if (!args.projectId) { fail('NEED_PROJECT_ID', '给了 pageUuid 必须同时给 projectId'); return false; }
  const TAB = String(args.pageUuid) + '@' + String(args.projectId);
  await eda.dmt_EditorControl.openDocument(args.pageUuid).catch(() => null);
  await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch(() => null);
  out.act = await eda.dmt_EditorControl.activateDocument(TAB).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1000);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo().catch(() => null);
  out.page = cur && cur.name; out.pageUuid = cur && cur.uuid;
  if (!cur || cur.uuid !== args.pageUuid) {
    fail('NOT_ACTIVE_PAGE', JSON.stringify(cur && { uuid: cur.uuid, name: cur.name }));
    return false;
  }
  return true;
}

const netMapNow = async () => {
  const raw = await eda.sch_Netlist.getNetlist();
  const nl = typeof raw === 'string' && raw.length ? JSON.parse(raw) : { components: {} };
  const m = {};
  for (const k of Object.keys(nl.components || {})) {
    const c = nl.components[k];
    const des = (c.props && c.props.Designator) || k;
    for (const [pin, info] of Object.entries(c.pinInfoMap || {})) {
      const net = (info || {}).net;
      if (!net) continue;
      (m[net] = m[net] || []).push(des + '.' + String((info || {}).number ?? pin));
    }
  }
  for (const n of Object.keys(m)) m[n].sort();
  return m;
};
const diffMap = (a, b) => {
  const outDiff = [];
  for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) {
    if ((a[k] || []).join(',') !== (b[k] || []).join(',')) {
      outDiff.push({ net: k, before: a[k] || [], after: b[k] || [] });
    }
  }
  return outDiff;
};

function plannedCollisions(attrs, wireIds, movesMap) {
  const items = [];
  for (const a of attrs) {
    if (a.key !== 'Name' || a.valueVisible === false) continue;
    if (!a.parentPrimitiveId || !wireIds.has(String(a.parentPrimitiveId))) continue;
    const id = String(a.primitiveId);
    const mv = movesMap.get(id);
    items.push({ id, text: String(a.value || ''), x: mv ? mv.x : Number(a.x), y: mv ? mv.y : Number(a.y) });
  }
  const hits = [];
  for (let i = 0; i < items.length; i++) {
    for (let j = i + 1; j < items.length; j++) {
      if (near(items[i].x, items[j].x) && near(items[i].y, items[j].y)) {
        hits.push({ at: [items[i].x, items[i].y], a: `${items[i].text}#${items[i].id}`, b: `${items[j].text}#${items[j].id}` });
      }
    }
  }
  return hits;
}

try {
  if (await activateTarget()) {
    const attrs0 = (await eda.sch_PrimitiveAttribute.getAll().catch(() => [])) || [];
    const wires0 = (await eda.sch_PrimitiveWire.getAll().catch(() => [])) || [];
    const wireIds = new Set(wires0.map((w) => String(w.primitiveId)));
    const byId = new Map(attrs0.map((a) => [String(a.primitiveId), a]));
    const plans = [];
    for (const t of targets.values()) {
      const a = byId.get(t.id);
      if (!a) { fail('LABEL_NOT_FOUND', t.id); continue; }
      if (a.key !== 'Name') fail('NOT_NAME_LABEL', `${t.id} key=${a.key} value=${a.value}`);
      if (!a.parentPrimitiveId || !wireIds.has(String(a.parentPrimitiveId))) {
        fail('LABEL_NOT_ON_WIRE', `${t.id} parent=${a.parentPrimitiveId}`);
      }
      plans.push({
        id: t.id, text: String(a.value || ''),
        from: { x: Number(a.x), y: Number(a.y) }, to: { x: t.x, y: t.y },
        parent: String(a.parentPrimitiveId || ''), valueVisible: a.valueVisible,
        changed: !near(a.x, t.x) || !near(a.y, t.y), verified: null,
      });
    }
    out.before = { labels: attrs0.filter((a) => a.key === 'Name').length, wires: wires0.length };
    const moveMap = new Map(plans.map((p) => [p.id, p.to]));
    const planCollisions = plannedCollisions(attrs0, wireIds, moveMap);
    if (planCollisions.length) fail('LABEL_COINCIDENCE_PLAN', JSON.stringify(planCollisions.slice(0, 5)));
    if (out.dryRun) {
      out.moves = plans.map((p) => ({ ...p, action: p.changed ? 'MOVE' : 'KEEP' }));
      out.summary = { targets: plans.length, toMove: plans.filter((p) => p.changed).length, keep: plans.filter((p) => !p.changed).length };
      out.ok = errs.length === 0;
      out.errors = errs;
      out.err = errs.length ? `${errs[0].code} ${errs[0].detail}` : null;
      return out;
    }
    if (!errs.length) {
      const nmBefore = await netMapNow();
      let drcBefore = null;
      try {
        const d0 = await eda.sch_Drc.check(true, false, true);
        drcBefore = Array.isArray(d0) ? d0.length : null;
      } catch (e) {}
      for (const p of plans) {
        if (!p.changed) { p.verified = true; continue; }
        try { await eda.sch_PrimitiveAttribute.modify(p.id, { x: p.to.x, y: p.to.y }); }
        catch (e) { fail('MOVE_ERROR', `${p.id} ${String(e).slice(0, 140)}`); }
        await sleep(180);
      }
      await sleep(1200);
      await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
      const attrs1 = (await eda.sch_PrimitiveAttribute.getAll().catch(() => [])) || [];
      const a1 = new Map(attrs1.map((a) => [String(a.primitiveId), a]));
      for (const p of plans) {
        const b = a1.get(p.id);
        const ok = !!b && b.key === 'Name' && String(b.value || '') === p.text
          && near(b.x, p.to.x) && near(b.y, p.to.y)
          && String(b.parentPrimitiveId || '') === p.parent
          && b.valueVisible === p.valueVisible;
        p.verified = ok;
        if (!ok) fail('VERIFY_FAILED', `${p.id} ${p.text} want=(${p.to.x},${p.to.y}) got=${b ? `(${b.x},${b.y}) parent=${b.parentPrimitiveId} key=${b.key} vis=${b.valueVisible}` : 'MISSING'}`);
      }
      const collisions = plannedCollisions(attrs1, wireIds, new Map());
      if (collisions.length) fail('LABEL_COINCIDENCE', JSON.stringify(collisions.slice(0, 5)));
      const nmAfter = await netMapNow();
      out.netDiff = diffMap(nmBefore, nmAfter);
      out.netCount = Object.keys(nmAfter).length;
      out.connCount = Object.values(nmAfter).reduce((s, x) => s + x.length, 0);
      if (out.netDiff.length) fail('NET_CHANGED', JSON.stringify(out.netDiff.slice(0, 3)));
      try {
        const dr = await eda.sch_Drc.check(true, false, true);
        if (Array.isArray(dr)) {
          out.drcN = dr.length;
          out.drc = dr.slice(0, 20).map((e) => ({ type: e.type, rule: e.rule, net: e.net }));
          if (drcBefore !== null && dr.length > drcBefore) fail('DRC_INCREASED', `${drcBefore} -> ${dr.length}`);
        }
      } catch (e) { out.drcErr = String(e).slice(0, 150); }
      if (args.save !== false) {
        out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 120));
        await sleep(800);
      }
      out.drcBefore = drcBefore;
      out.moves = plans.map((p) => ({
        ...p,
        action: p.changed ? 'MOVED' : 'KEEP',
        to: p.changed ? p.to : p.from,
      }));
      out.summary = { targets: plans.length, moved: plans.filter((p) => p.changed).length, kept: plans.filter((p) => !p.changed).length };
    }
  }
} catch (e) { fail('FATAL', String((e && e.stack) || e).slice(0, 600)); }
out.errors = errs;
out.ok = errs.length === 0;
out.err = errs.length ? `${errs[0].code} ${errs[0].detail}` : null;
return out;
