const out = {};
try {
  const r = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 20000 });
  out.consistent = r;
} catch (e) { out.consistentErr = String(e).slice(0, 300); }
try {
  const doc = await eda.sch_Document.getCurrentDocumentInfo ? await eda.sch_Document.getCurrentDocumentInfo() : null;
  out.doc = doc;
} catch (e) { out.docErr = String(e).slice(0, 200); }
try {
  const list = await eda.sch_Drc.check(true, false, true);
  out.verboseIsArray = Array.isArray(list);
  if (Array.isArray(list)) {
    out.count = list.length;
    const byType = {};
    const byRule = {};
    const items = [];
    for (const v of list) {
      const o = (typeof v === 'string') ? { raw: v } : v;
      const t = o.type || 'unknown';
      const rule = o.rule || 'unknown';
      byType[t] = (byType[t] || 0) + 1;
      byRule[t + ':' + rule] = (byRule[t + ':' + rule] || 0) + 1;
      for (const p of (o.primitives || [])) {
        for (const k of ['value', 'designator', 'name']) {
          if (p && p[k]) { byRule[t + ':' + rule + '@' + p[k]] = (byRule[t + ':' + rule + '@' + p[k]] || 0) + 1; break; }
        }
      }
      if (items.length < 400) {
        items.push({ type: t, rule, net: o.net || null, prims: (o.primitives || []).map(p => { try { return JSON.stringify(p).slice(0, 140); } catch (e) { return String(p).slice(0, 140); } }) });
      }
    }
    out.byType = byType;
    out.byRule = byRule;
    out.items = items;
  } else {
    out.detail = list;
  }
} catch (e) { out.detailErr = String(e).slice(0, 400); }
try {
  out.passed = await eda.sch_Drc.check(true, false, false);
} catch (e) { out.boolErr = String(e).slice(0, 300); }
return out;
