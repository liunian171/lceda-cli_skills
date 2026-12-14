/**
 * move-component.js —— 移动器件（方向 2 可行性实测）
 *
 * 要回答的问题：器件移动后
 *   ① 引脚坐标是否跟着走（器件内部联动）
 *   ② 导线端点是否跟着走（**这才是关键**：若不跟随，连接就断）
 *   ③ netMap 变化（真值）
 *
 * 接口：sch_SourcePrimitiveComponent.update({projectId,schematicName,pageName,primitiveId,x,y})
 * 用法: --args '{"des":"R3","dx":-5}'   或   --args '{"des":"R3","x":855}'  或  '{"des":"R3","dryRun":true}'
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const PID = args.projectId || 'c963cd8148dc4a7d808dea894826967b';
const SCH = args.schematicName || 'Schematic1';
const PAGE = args.pageName || 'P1';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const netMapNow = async () => {
  const raw = await eda.sch_Netlist.getNetlist();
  const nl = typeof raw === 'string' && raw.length ? JSON.parse(raw) : { components: {} };
  const m = {};
  for (const k of Object.keys(nl.components || {})) {
    const c = nl.components[k];
    const des = (c.props && c.props.Designator) || k;
    for (const [pin, info] of Object.entries(c.pinInfoMap || {})) {
      const net = (info || {}).net;
      if (!net) continue;
      (m[net] = m[net] || []).push(des + '.' + String((info || {}).number ?? pin));
    }
  }
  for (const n of Object.keys(m)) m[n].sort();
  return m;
};
const diffMap = (a, b) => {
  const out = [];
  for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) {
    if ((a[k] || []).join(',') !== (b[k] || []).join(',')) out.push({ net: k, before: a[k] || [], after: b[k] || [] });
  }
  return out;
};

// 定位器件：位号或 primitiveId
const all = await eda.sch_PrimitiveComponent.getAll();
const want = args.des || args.id;
let comp = null;
for (const c of all) {
  const des = (() => { try { return c.getState_Designator(); } catch (e) { return null; } })();
  if ((args.des && des === args.des) || (args.id && c.primitiveId === args.id)) { comp = { c, des }; break; }
}
if (!comp) return { ok: false, stage: 'find', want, total: all.length };

const pid = comp.c.primitiveId;
const px0 = (() => { try { return comp.c.getState_X(); } catch (e) { return comp.c.x; } })();
const py0 = (() => { try { return comp.c.getState_Y(); } catch (e) { return comp.c.y; } })();

// 引脚坐标（源数据引脚类）
const pinsOf = async () => {
  const p = await eda.sch_SourcePin.getGeometry({ projectId: PID, schematicName: SCH, pageName: PAGE, primitiveId: pid });
  const v = p && p.value !== undefined ? p.value : p;
  const arr = Array.isArray(v) ? v : (v && (v.pins || v)) || [];
  return Array.isArray(arr) ? arr.map((x) => ({ pin: x.pinId || x.name || x.number, x: x.x, y: x.y })) : [];
};
const wiresOf = async (ids) => {
  const ws = await eda.sch_PrimitiveWire.getAll();
  return ws.filter((w) => ids.includes(w.primitiveId)).map((w) => ({ id: w.primitiveId, net: w.net || '', line: w.line }));
};

const nmB = await netMapNow();
const pinsB = await pinsOf();
// 该器件相关的导线：两端落在引脚附近
const near = (v, t, tol = 0.6) => Math.abs(v - t) < tol;
const pinSet = new Set(pinsB.map((p) => `${p.x},${p.y}`));
const allWires = await eda.sch_PrimitiveWire.getAll();
const touchIds = allWires.filter((w) => {
  const l = w.line || [];
  const pts = Array.isArray(l[0]) ? l.flatMap((s) => [[s[0], s[1]], [s[2], s[3]]]) : [];
  for (let i = 0; i + 1 < l.length; i += 2) pts.push([l[i], l[i + 1]]);
  return pts.some(([x, y]) => pinsB.some((p) => near(x, p.x) && near(y, p.y)));
}).map((w) => w.primitiveId);
const wiresB = await wiresOf(touchIds);

const nx = args.x !== undefined ? args.x : px0 + (args.dx || 0);
const ny = args.y !== undefined ? args.y : py0 + (args.dy || 0);
const plan = { id: pid, des: comp.des, from: { x: px0, y: py0 }, to: { x: nx, y: ny }, pinsBefore: pinsB, touchWires: touchIds, wiresBefore: wiresB };
if (args.dryRun) return { ok: true, dryRun: true, ...plan };

let ret = null, err = null;
try {
  ret = await eda.sch_SourcePrimitiveComponent.update({ projectId: PID, schematicName: SCH, pageName: PAGE, primitiveId: pid, x: nx, y: ny });
} catch (e) { err = String(e).slice(0, 300); }
await sleep(2000);
try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}

const c2 = ((await eda.sch_PrimitiveComponent.getAll()) || []).find((x) => x.primitiveId === pid);
const pos2 = c2 ? { x: (() => { try { return c2.getState_X(); } catch (e) { return c2.x; } })(), y: (() => { try { return c2.getState_Y(); } catch (e) { return c2.y; } })() } : null;
const pinsA = await pinsOf();
const wiresA = await wiresOf(touchIds);
const nmA = await netMapNow();

const pinMoved = pinsB.map((p, i) => ({ pin: p.pin, from: [p.x, p.y], to: pinsA[i] ? [pinsA[i].x, pinsA[i].y] : null }));
const wireMoved = wiresB.map((w, i) => ({ id: w.id, net: w.net, before: w.line, after: wiresA[i] ? wiresA[i].line : null }));

return {
  ok: !!pos2 && near(pos2.x, nx, 0.01) && near(pos2.y, ny, 0.01),
  err, des: comp.des, id: pid, plan,
  after: { pos: pos2, pins: pinsA, wires: wireMoved, netDiff: diffMap(nmB, nmA) },
  verdict: {
    pinsFollowed: pinMoved.every((p) => p.to && near(p.to[0], p.from[0] + (nx - px0), 0.6) && near(p.to[1], p.from[1] + (ny - py0), 0.6)),
    wiresFollowed: wireMoved.every((w) => JSON.stringify(w.before) === JSON.stringify(w.after)),
    netChanged: diffMap(nmB, nmA).length > 0,
    conns: Object.values(nmA).reduce((s, x) => s + x.length, 0),
  },
  pinDelta: pinMoved,
};
