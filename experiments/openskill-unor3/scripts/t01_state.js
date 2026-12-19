const info = await eda.dmt_Project.getCurrentProjectInfo();
const all = await eda.dmt_Project.getAllProjectsUuid();
let docs = null;
try { docs = await eda.dmt_Schematic.getAllSchematicsInfo(); } catch(e) { docs = String(e); }
return { info, allCount: Array.isArray(all) ? all.length : all, allSample: Array.isArray(all)? all.slice(0,5): all, docs };
