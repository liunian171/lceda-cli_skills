const items = __CLI__.args.items;
const out = {};
for (const it of items) {
  try {
    const res = await eda.lib_Device.search(it.q);
    let d = (res || []).find(x => !it.pick || (x.name || '').toLowerCase().includes(it.pick.toLowerCase()));
    if (!d && it.uuid) d = (res || []).find(x => x.uuid === it.uuid);
    if (!d) { out[it.key] = { err: 'not found', candidates: (res || []).slice(0, 5).map(x => x.name) }; continue; }
    const g = await eda.lib_Symbol.getGeometry(d.symbolUuid, d.libraryUuid);
    const pins = g ? g.pins.map(p => [p.pinNumber, p.pinName, p.x, p.y, p.side, p.length, p.rotation]) : null;
    out[it.key] = { name: d.name, uuid: d.uuid, lcsc: d.supplierId, symUuid: d.symbolUuid, lib: d.libraryUuid, fp: d.footprintName,
      body: g && g.bodyBBox, full: g && g.fullBBox, pins, textAnchors: g && g.textAnchors };
  } catch (e) { out[it.key] = { err: String(e) }; }
}
return out;
