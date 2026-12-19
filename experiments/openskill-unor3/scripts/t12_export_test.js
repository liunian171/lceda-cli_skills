const out = {};
const base = "D:/666Workplace/uno-r3-by-openskill/";
async function trySave(name, fn) {
  try {
    const f = await fn();
    if (!f) { out[name] = "undefined"; return; }
    const ok = await eda.sys_FileSystem.saveFileToFileSystem(base + "shots/_tmp_" + name, f);
    out[name] = { fileName: f.name, size: f.size, type: f.type, saved: ok };
  } catch (e) { out[name] = "ERR: " + String(e && e.message || e).slice(0, 200); }
}
await trySave("png", () => eda.sch_ManufactureData.getPngFile("uno_test"));
await trySave("svg", () => eda.sch_ManufactureData.getSvgFile("uno_test_svg"));
await trySave("schfile", () => eda.sys_FileManager.getSchematicFile("uno_test"));
await trySave("projfile", () => eda.sys_FileManager.getProjectFile("uno_test"));
try {
  const src = await eda.sys_FileManager.getDocumentSource();
  const blob = new Blob([src], { type: "text/plain;charset=utf-8" });
  out.srcTextSaved = await eda.sys_FileSystem.saveFileToFileSystem(base + "export/_t11_full.esch2", blob);
  out.srcLen = src.length;
} catch (e) { out.srcErr = String(e && e.message || e).slice(0, 200); }
return out;
