const P = __CLI__.args.projectId;
const cur = await eda.dmt_Project.getCurrentProjectInfo();
const same = await eda.dmt_Project.modifyProjectFriendlyName(P, cur.friendlyName);
const back = await eda.dmt_Project.getCurrentProjectInfo();
return { ret: same, name: back.friendlyName };
