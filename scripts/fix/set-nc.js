/**
 * set-nc.js —— 给悬空引脚打 / 取消 No-Connect 标记（数据驱动）
 *
 * 为什么从 DRC 取目标而不是手抄 id：
 *   CHECKFLOATPIN 的 `primitives` 里就有精确的 `designator + name + primitiveId`，
 *   手抄 10 个 `xxx-eN` 极易出错；DRC 也是唯一能"证明还剩几个没打"的接口。
 *
 * 参数格式（实测）：DRC 给的 `primitiveId` 形如 `e393-e3` —— 前半是**器件**图元 id，
 *   整串才是 **pinId**；`setNoConnect` 要求两个都传且保持一致。
 *
 * 语义提醒：这是**声明「该脚不用」**，不是「接好了」。给已接网络的脚打 NC 不会断线，
 *   只会让图纸出现「有网络叉了 NC」的矛盾，所以本脚本默认跳过有网络的脚。
 *
 * 用法: --code-file scripts/fix/set-nc.js --args '{"fromDrc":true,"designators":["USB2","USB3","USB4"]}'
 *      --args '{"pins":[{"primitiveId":"e393","pinId":"e393-e3"}],"noConnect":true}'
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const PID = args.projectId || 'c963cd8148dc4a7d808dea894826967b';
const SCH = args.schematicName || 'Schematic1';
const PAGE = args.pageName || 'P1';
const NC = args.noConnect !== false;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ---- 目标引脚 ----
let targets = args.pins || [];
if (args.fromDrc !== false && !targets.length) {
  let drc = [];
  try { const r = await eda.sch_Drc.check(true, false, true); if (Array.isArray(r)) drc = r; } catch (e) {}
  const floatItems = drc.filter((e) => e.rule === 'CHECKFLOATPIN');
  const want = args.designators || null;
  targets = floatItems.flatMap((e) => (e.primitives || []))
    .filter((p) => !want || want.includes(p.designator))
    .map((p) => ({ primitiveId: String(p.primitiveId).split('-')[0], pinId: String(p.primitiveId), designator: p.designator, pin: p.name }));
}

// ---- 打了 NC 的脚不该有网络（除 allowWired）----
const raw = await eda.sch_Netlist.getNetlist();
const nl = typeof raw === 'string' && raw.length ? JSON.parse(raw) : { components: {} };
const pinNet = {};
for (const k of Object.keys(nl.components || {})) {
  const c = nl.components[k];
  const des = (c.props && c.props.Designator) || k;
  for (const [pin, info] of Object.entries(c.pinInfoMap || {})) {
    const net = (info || {}).net;
    if (net) pinNet[des + '.' + String((info || {}).number ?? pin)] = net;
  }
}

const results = [];
for (const t of targets) {
  const key = t.designator ? t.designator + '.' + t.pin : null;
  if (NC && !args.allowWired && key && pinNet[key]) {
    results.push({ ...t, status: 'SKIP_HAS_NET', net: pinNet[key] });
    continue;
  }
  try {
    const r = await eda.sch_SourcePin.setNoConnect({ projectId: PID, schematicName: SCH, pageName: PAGE, primitiveId: t.primitiveId, pinId: t.pinId, noConnect: NC });
    results.push({ ...t, status: (r && r.ok === false) ? 'FAIL' : 'OK', ret: JSON.stringify(r).slice(0, 160) });
  } catch (e) {
    results.push({ ...t, status: 'THROW', err: String(e).slice(0, 200) });
  }
  await sleep(250);
}

await sleep(1500);
try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}

// ---- 复验：DRC 与 netMap ----
let drcAfter = [];
try { const r = await eda.sch_Drc.check(true, false, true); if (Array.isArray(r)) drcAfter = r; } catch (e) {}
const byType = {};
for (const e of drcAfter) byType[e.rule || e.type] = (byType[e.rule || e.type] || 0) + 1;

const raw2 = await eda.sch_Netlist.getNetlist();
const nl2 = typeof raw2 === 'string' && raw2.length ? JSON.parse(raw2) : { components: {} };
const netMap = {};
for (const k of Object.keys(nl2.components || {})) {
  const c = nl2.components[k];
  const des = (c.props && c.props.Designator) || k;
  for (const [pin, info] of Object.entries(c.pinInfoMap || {})) {
    const net = (info || {}).net;
    if (!net) continue;
    (netMap[net] = netMap[net] || []).push(des + '.' + String((info || {}).number ?? pin));
  }
}
for (const n of Object.keys(netMap)) netMap[n].sort();

return {
  tried: targets.length,
  ok: results.filter((r) => r.status === 'OK').length,
  skipped: results.filter((r) => r.status === 'SKIP_HAS_NET').length,
  failed: results.filter((r) => r.status === 'FAIL' || r.status === 'THROW').length,
  results,
  drcAfter: { total: drcAfter.length, byType },
  netCount: Object.keys(netMap).length,
  connCount: Object.values(netMap).reduce((s, x) => s + x.length, 0),
  netMap,
};
