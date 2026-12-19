const q = __CLI__.args.q;
let res, err = null;
try { res = await eda.lib_Device.search(q); } catch(e) { err = String(e); }
function slim(d) {
  return { name: d.name, uuid: d.uuid, libraryUuid: d.libraryUuid, lcsc: d.lcsc || d.supplierId || d.lcscId || d.jlcpcbPartNo || null,
           footprint: d.footprint && d.footprint.name, symbol: d.symbol && d.symbol.name, keys: Object.keys(d).slice(0,40) };
}
return { q, n: res ? res.length : 0, items: res ? res.slice(0, __CLI__.args.n || 8).map(slim) : null, firstRaw: res && res[0] ? JSON.stringify(res[0]).slice(0,1500) : null, err };
