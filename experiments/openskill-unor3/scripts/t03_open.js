const uuid = "aa2731c417644e8da2796cf3268d75e0";
const opened = await eda.dmt_Project.openProject(uuid);
await new Promise(r => setTimeout(r, 2000));
try { await eda.dmt_Project.waitForReady(); } catch(e) {}
const info = await eda.dmt_Project.getCurrentProjectInfo();
let schUuid = null, err = null;
try {
  schUuid = await eda.dmt_Schematic.createSchematic();
  await eda.dmt_Project.waitForReady();
  const si = schUuid ? await eda.dmt_Schematic.getSchematicInfo(schUuid) : null;
  return { opened, info: info ? {uuid: info.uuid, friendlyName: info.friendlyName, description: info.description} : info, schUuid, si };
} catch(e) { err = String(e && e.stack || e); return { opened, err }; }
