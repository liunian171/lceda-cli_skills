/** L-078 重开持久化探针：只读标题栏/页面信息（snapshot.js 负责网表/计数/DRC）。 */
const PID = 'd800722d3977ab2deb11690b483f2444353e8c166978a06f88f73b52b32c55aa';
const PAGES = [['P1', '01e8a8f033fb9259'], ['P2', '88902fbb7c8eba23'], ['P3', '394c8e9db00ce82c'], ['P4', '4476396133677876']];
const out = { ok: false, project: null, pages: [], errors: [] };
try {
  const info = await eda.dmt_Project.getCurrentProjectInfo();
  out.project = { uuid: String(info.uuid), friendlyName: info.friendlyName };
  if (out.project.uuid !== PID) throw new Error('PROJECT_MISMATCH');
  await eda.dmt_Project.waitForReady().catch(() => false);
  await new Promise((r) => setTimeout(r, 1200));
  const ps = (await eda.dmt_Schematic.getAllSchematicPagesInfo()) || [];
  out.allPageNames = ps.map((p) => p.name);
  for (const [tag, uuid] of PAGES) {
    const infoPage = ps.find((p) => String(p.uuid) === String(uuid));
    if (!infoPage) throw new Error('PAGE_NOT_FOUND ' + uuid);
    out.pages.push({ tag, uuid, name: infoPage.name, showTitleBlock: Boolean(infoPage.showTitleBlock), pageNo: infoPage.pageNo ?? null });
  }
  out.ok = out.errors.length === 0 && out.pages.length === 4;
} catch (e) { out.errors.push(String((e && e.stack) || e)); }
return out;
