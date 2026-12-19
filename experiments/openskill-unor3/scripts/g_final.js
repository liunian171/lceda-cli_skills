const qs = __CLI__.args.qs;
const out = {};
for (const it of qs) {
  try {
    const res = await eda.lib_Device.search(it.q);
    const simple = (res || []).slice(0, 8).map(d => ({ name: d.name, lcsc: d.supplierId, mfr: d.manufacturer, fp: d.footprintName, sym: d.symbolName, symUuid: d.symbolUuid,
      desc: d.description || d.lcscPartName || d.productName || d.value || null }));
    let pick = null;
    if (it.pick) pick = (res || []).find(d => (d.name || '') === it.pick) || null;
    if (it.pick && !pick) pick = (res || []).find(d => (d.name || '').toLowerCase().includes(it.pick.toLowerCase())) || null;
    let detail = null;
    if (pick) {
      detail = {};
      for (const k of Object.keys(pick)) {
        const v = pick[k];
        if (typeof v !== 'object' || v === null) detail[k] = v;
      }
    }
    out[it.key] = { n: (res || []).length, cands: simple, detail };
  } catch (e) { out[it.key] = { err: String(e) }; }
}
return out;
