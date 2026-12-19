const res = await eda.lib_Device.search(__CLI__.args.q);
const d = res && res[0];
if (!d) return { err: "not found" };
const g = await eda.lib_Symbol.getGeometry(d.symbolUuid, d.libraryUuid);
return { name: d.name, sym: d.symbolName, symUuid: d.symbolUuid, lib: d.libraryUuid, fp: d.footprintName, g };
