/**
 * rewire.js —— 单根导线「删旧 + 按新段数组写入」（几何重建的唯一可靠路径）
 *
 * 什么时候必须用本脚本（而不是 set-wire-net.js 的 modify）：
 *   - 导线含斜线段：EDA 的 add 几何校验只收水平/垂直段，斜线是历史遗留的非法段，
 *     `modify({net})` 对它**静默失败**（返回异步对象 ok，但回读 net 仍为空）。
 *     实测：e998（5 段含 2 斜线）设 XOUT 无效；同批 e927（全直角）一次成功。
 *   - 需要真的改路径。只改网络名且几何全正交时，优先用 set-wire-net.js（不动几何更安全）。
 *
 * 铁律：modify({line}) 是「合并段」语义（旧段保留、新段叠加），永远不要用它还原几何（P18）。
 *
 * 用法: --code-file scripts/fix/rewire.js --args '{"id":"e998","segs":[[805,360,889,360],[889,360,889,375]],"net":"XOUT"}'
 *      可选 {"dryRun":true} 只打印将要写入的内容
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const PID = args.projectId || 'c963cd8148dc4a7d808dea894826967b';
const SCH = args.schematicName || 'Schematic1';
const PAGE = args.pageName || 'P1';
const ID = args.id;
const SEGS = args.segs || [];
const NET = args.net || '';
const WAIT = args.waitMs ?? 2000;

const toSegs = (line) => {
  if (!Array.isArray(line)) return [];
  if (Array.isArray(line[0])) return line.map((p) => [p[0], p[1], p[2], p[3]]);
  const out = [];
  for (let i = 0; i + 3 < line.length; i += 2) out.push([line[i], line[i + 1], line[i + 2], line[i + 3]]);
  return out;
};
const find = async (id) => {
  const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  const w = ws.find((x) => x.getState_PrimitiveId() === id);
  return w ? { net: String(w.getState_Net() || ''), segs: toSegs(w.getState_Line()) } : null;
};

// ---- 入参自检：每段必须正交，且相邻居中首尾相接 ----
const problems = [];
SEGS.forEach((s, i) => {
  if (s.length !== 4) problems.push({ i, err: 'SEG_NOT_4' });
  else if (s[0] !== s[2] && s[1] !== s[3]) problems.push({ i, err: 'DIAGONAL', seg: s });
  else if (s[0] === s[2] && s[1] === s[3]) problems.push({ i, err: 'ZERO_LEN', seg: s });
});
for (let i = 1; i < SEGS.length; i++) {
  const p = SEGS[i - 1], c = SEGS[i];
  if (p[2] !== c[0] || p[3] !== c[1]) problems.push({ i, err: 'NOT_CONTIGUOUS', prev: p, cur: c });
}
if (!ID || !SEGS.length || problems.length) return { ok: false, stage: 'validate', ID, problems };

const old = await find(ID);
if (!old) return { ok: false, stage: 'pre', err: 'WIRE_NOT_FOUND', ID };
if (args.dryRun) return { ok: true, stage: 'dryRun', ID, old, willWrite: { segs: SEGS, net: NET } };

// ---- 删旧 ----
// 注意：remove 必须带完整 options（projectId/schematicName/pageName/primitiveId），
// 只传 id 会返回 PARAM_REQUIRED，而 add 仍会照常写入 → 变成「新旧两条线并存」的重叠脏数据。
let delRet;
try {
  delRet = await eda.sch_SourcePrimitiveWire.remove({ projectId: PID, schematicName: SCH, pageName: PAGE, primitiveId: ID });
} catch (e) { return { ok: false, stage: 'remove', err: String(e).slice(0, 200), old }; }

await new Promise((r) => setTimeout(r, 800));
if (await find(ID)) return { ok: false, stage: 'remove', err: 'OLD_WIRE_STILL_THERE', old, delRet };

// ---- 写新 ----
let addRet;
try {
  addRet = await eda.sch_SourcePrimitiveWire.add({
    projectId: PID, schematicName: SCH, pageName: PAGE, line: SEGS, net: NET,
  });
} catch (e) { return { ok: false, stage: 'add', err: String(e).slice(0, 300), old, delRet }; }

await new Promise((r) => setTimeout(r, WAIT));
try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}

// ---- 回读 ----
const newId = (addRet && (addRet.primitiveId || addRet.value?.primitiveId)) || null;
const after = newId ? await find(newId) : null;
const bbox = (segs) => {
  const xs = segs.flatMap((s) => [s[0], s[2]]), ys = segs.flatMap((s) => [s[1], s[3]]);
  return { minX: Math.min(...xs), minY: Math.min(...ys), maxX: Math.max(...xs), maxY: Math.max(...ys) };
};

return {
  ok: true,
  oldId: ID, oldNet: old.net, oldSegs: old.segs, oldBbox: bbox(old.segs),
  newId, addRet: typeof addRet === 'object' ? JSON.parse(JSON.stringify(addRet)) : addRet,
  newNet: after ? after.net : null, newSegs: after ? after.segs : null, newBbox: after ? bbox(after.segs) : null,
  endpointSame: after ? (
    (old.segs[0][0] === after.segs[0][0] && old.segs[0][1] === after.segs[0][1]) &&
    (old.segs[old.segs.length - 1][2] === after.segs[after.segs.length - 1][2] &&
     old.segs[old.segs.length - 1][3] === after.segs[after.segs.length - 1][3])
  ) : null,
  deleteRet: typeof delRet === 'object' ? String(JSON.stringify(delRet)).slice(0, 120) : delRet,
};
