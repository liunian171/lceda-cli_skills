const out = {};
const base = "D:/666Workplace/uno-r3-by-openskill/";
async function trySave(name, fn) {
  try {
    const f = await fn();
    if (!f) { out[name] = "undefined"; return; }
    const ok = await eda.sys_FileSystem.saveFileToFileSystem(base + name, f);
    out[name] = { fileName: f.name, size: f.size, saved: ok };
  } catch (e) { out[name] = "ERR: " + String(e && e.message || e).slice(0, 300); }
}
await trySave("export/_t13_sch.zip", () => eda.sys_FileManager.getSchematicFile("uno_t13"));
try {
  const src = await eda.sys_FileManager.getDocumentSource();
  const blob = new Blob([src], { type: "text/plain;charset=utf-8" });
  out.srcTextSaved = await eda.sys_FileSystem.saveFileToFileSystem(base + "export/_t13_src.esch2", blob);
  out.srcLen = src.length;
} catch (e) { out.srcErr = String(e && e.message || e).slice(0, 200); }
return out;
