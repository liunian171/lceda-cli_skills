const P = __CLI__.args.projectId;
const target = __CLI__.args.name;
const cur = await eda.dmt_Project.getCurrentProjectInfo();
const ret = await eda.dmt_Project.modifyProjectFriendlyName(P, target);
await new Promise(r => setTimeout(r, 1500));
const back = await eda.dmt_Project.getCurrentProjectInfo();
return { from: cur.friendlyName, to: target, ret, readback: back.friendlyName };
