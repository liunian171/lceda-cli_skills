const s = await eda.sys_FileManager.getDocumentSource();
const pinfo = await eda.dmt_Schematic.getSchematicPageInfo("d7f0fc1377c039d0");
const sinfo = await eda.dmt_Schematic.getSchematicInfo("466e0d5c8d7a543e");
return { len: s ? s.length : 0, src: s, pageName: pinfo && pinfo.name, schName: sinfo && sinfo.name };
