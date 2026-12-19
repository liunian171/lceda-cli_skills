const desc = "opensource-skill-experiment";
const name = "uno-r3-openskill-" + Date.now();
const uuid = await eda.dmt_Project.createProject("Arduino UNO R3 最小系统板", name, undefined, undefined, desc);
await new Promise(r => setTimeout(r, 2500));
const brief = uuid ? await eda.dmt_Project.getProjectInfo(uuid) : null;
return { uuid, name, brief };
