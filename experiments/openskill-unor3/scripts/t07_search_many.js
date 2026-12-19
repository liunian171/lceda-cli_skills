const qs = __CLI__.args.qs;
const out = {};
for (const q of qs) {
  try {
    const res = await eda.lib_Device.search(q);
    out[q] = (res || []).slice(0, 12).map(d => ({ name: d.name, uuid: d.uuid, lib: d.libraryUuid, lcsc: d.supplierId, fp: d.footprintName, sym: d.symbolName, symUuid: d.symbolUuid, mfr: d.manufacturer }));
  } catch(e) { out[q] = String(e); }
}
return out;
