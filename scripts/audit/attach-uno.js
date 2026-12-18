// attach-uno.js —— 打开/附着 UNO R3 工程（新会话用），返回工程信息与图页列表
const PID = '50890104b60a4ad58b9ec7504028c606';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = {};
try {
  out.ready0 = await eda.dmt_Project.getReadyState().catch((e) => String(e).slice(0, 100));
  out.open = await eda.dmt_Project.openProject(PID);
  await sleep(3000);
  const info = await eda.dmt_Project.getCurrentProjectInfo().catch((e) => null);
  out.proj = info && info.uuid ? { uuid: info.uuid, name: info.friendlyName } : String(info).slice(0, 100);
  out.pages = (await eda.dmt_Schematic.getCurrentSchematicAllSchematicPagesInfo().catch((e) => [])) || [];
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 400); }
return out;
