/**
 * e14-report.js —— E14「器件相对坐标 + 网络相关性」只读核查数据采集
 *
 * 只读，不改任何图元。输出：
 *   - comps：每个器件的 x/y/旋转/名称/引脚端点坐标（SCH 图纸单位）与引脚数
 *   - compPinNets：每个器件每个引脚的网络归属（来自网表 pinInfoMap）
 *   - netMap：网络 → [位号.引脚]
 *   - overlap：sch_Document.checkComponentOverlaps() 原始返回（只覆盖器件 AABB）
 *   - counts：器件/导线/标签/网络/连接/DRC
 * 说明：
 *   - SCH 坐标是图纸单位（10 mil 栅格），与 PCB mm 不可混比（E14 ①）。
 *   - checkComponentOverlaps 明写不查导线/标签（E14 ②），导线/标签另由 wire-audit.js /
 *     check-coincide.js / 像素分析补查。
 *
 * 用法：
 *   lceda-pro invoke --session <sid> --code-file scripts/audit/e14-report.js \
 *     [--args '{"projectId":"50890104b60a4ad58b9ec7504028c606"}']
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};

const info = await eda.dmt_Project.getCurrentProjectInfo().catch((e) => ({ err: String(e) }));
const compsRaw = (await eda.sch_PrimitiveComponent.getAll()) || [];

const pinsOf = async (id) => {
  let ps = [];
  try { ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || []; } catch (e) {}
  return ps.map((p) => ({
    n: String(p.pinNumber ?? p.number ?? ''),
    name: p.pinName ?? p.name ?? null,
    x: Number(p.x), y: Number(p.y), noConnected: !!p.noConnected,
  }));
};

const comps = [];
for (const c of compsRaw) {
  const id = (() => { try { return c.getState_PrimitiveId ? c.getState_PrimitiveId() : c.primitiveId; } catch (e) { return c.primitiveId; } })();
  const g = (fn, fb) => { try { return typeof c[fn] === 'function' ? c[fn]() : fb; } catch (e) { return fb; } };
  const des = g('getState_Designator', c.designator ?? null);
  const name = g('getState_Name', c.name ?? null);
  const x = Number(g('getState_X', c.x));
  const y = Number(g('getState_Y', c.y));
  const rot = g('getState_Rotation', c.rotation ?? null);
  const pins = await pinsOf(id);
  comps.push({
    id, des: des || null, name: name || null, x, y, rotation: rot,
    pinCount: pins.length,
    pins,
    isFrame: !des && !name,
    isSymbol: !des && !!name,
  });
}

// L2 电气：网表 → netMap + 每个器件引脚的 net
const nl = JSON.parse(await eda.sch_Netlist.getNetlist());
const netMap = {};
const compPinNets = {};
for (const k of Object.keys(nl.components || {})) {
  const c = nl.components[k];
  const des = (c.props && c.props.Designator) || k;
  const pins = c.pinInfoMap || {};
  compPinNets[des] = [];
  for (const pk of Object.keys(pins)) {
    const inf = pins[pk] || {};
    const num = String(inf.number ?? pk);
    const net = inf.net || null;
    compPinNets[des].push({ pin: num, name: inf.name ?? null, net });
    if (net) (netMap[net] = netMap[net] || []).push(des + '.' + num);
  }
  compPinNets[des].sort((a, b) => String(a.pin).localeCompare(String(b.pin), undefined, { numeric: true }));
}
for (const n of Object.keys(netMap)) netMap[n].sort();

// E14 ②：checkComponentOverlaps 只查器件 AABB
let overlap = null, overlapErr = null;
try { overlap = await eda.sch_Document.checkComponentOverlaps(); } catch (e) { overlapErr = String(e).slice(0, 200); }

// 导线 / 标签 / 文本 / DRC 计数
const wires = (await eda.sch_PrimitiveWire.getAll().catch(() => [])) || [];
const attrs = (await eda.sch_PrimitiveAttribute.getAll().catch(() => [])) || [];
const wireIds = new Set(wires.map((w) => { try { return w.getState_PrimitiveId ? w.getState_PrimitiveId() : w.primitiveId; } catch (e) { return w.primitiveId; } }));
const isNetLabel = (a) => ((a.key === 'Global Net Name') || (a.key === 'Name' && wireIds.has(a.parentPrimitiveId))) && a.value != null && String(a.value) !== '' && !String(a.value).startsWith('=');
const texts = (await eda.sch_PrimitiveText.getAll().catch(() => [])) || [];
let drc = null, drcErr = null;
try {
  const r = await eda.sch_Drc.check(true, false, true);
  drc = Array.isArray(r) ? r.map((e) => ({ type: e.type, rule: e.rule, names: (e.primitives || []).map((p) => p.name || p.primitiveId).slice(0, 4) })) : r;
} catch (e) { drcErr = String(e).slice(0, 200); }

const realComps = comps.filter((c) => !c.isFrame);

return {
  project: { uuid: info.uuid, friendlyName: info.friendlyName, name: info.name },
  counts: {
    componentObjects: comps.length,
    realComponents: realComps.filter((c) => !c.isSymbol).length,
    symbols: realComps.filter((c) => c.isSymbol).length,
    frames: comps.filter((c) => c.isFrame).length,
    wires: wires.length,
    labels: attrs.filter(isNetLabel).length,
    visibleNetLabels: attrs.filter((a) => isNetLabel(a) && a.valueVisible !== false).length,
    texts: texts.length,
    nets: Object.keys(netMap).length,
    connections: Object.values(netMap).reduce((s, x) => s + x.length, 0),
    drc: Array.isArray(drc) ? drc.length : null,
  },
  overlap, overlapErr, drc, drcErr,
  comps: realComps,
  netMap,
  compPinNets,
};
