/** 新建独立的 ESP32-C3 最小系统板本地工程（不修改 UNO）。L-078 整改后同路径重建。 */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const FRIENDLY = 'ESP32-C3 最小系统板 · 原理图';
const ASCII = 'esp32-c3-minimal-system';
const WS = 'D:\\666Workplace\\LCEDA_WorkSpace';
const ret = await eda.dmt_Project.createProject(FRIENDLY, ASCII, WS, undefined,
  'ESP32-C3-WROOM-02-N4 minimal system schematic; 4 pages; L-078 reviewed rebuild (97 canonical connections, 6 NC)');
await sleep(1800);
let info = null;
try { info = await eda.dmt_Project.getCurrentProjectInfo(); } catch (e) {}
return { ret, info };
