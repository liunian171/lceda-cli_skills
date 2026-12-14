/**
 * remove-orphan-wires.js —— 按 ID 删除导线（参数化版，带安全闸）
 *
 * 安全闸：**默认只删 net 为空的线**（`allowNamed: true` 才放行有网络名的线）。
 * 这条闸门存在的原因：本板的三次事故都是「删了不该删的线 → 连接数下降」，
 * 而删除是不可逆的（只能整体重导入）。删除前后必须用 wire-audit.js 比 netMap。
 *
 * remove 的必填参数坑（2026-12-15 实测）：
 *   只传 id → `{ok:false, error:{code:'PARAM_REQUIRED', message:'remove 缺少必填参数：options'}}`
 *   而随后 add 仍会成功 → 变成「新旧两条线并存」的重叠脏数据。
 *   所以本脚本逐个回读确认线真的消失，没消失就记为失败，不往下走。
 *
 * 用法: --code-file scripts/fix/remove-orphan-wires.js --args '{"ids":["e998"]}'
 *      可选 projectId / schematicName / pageName / allowNamed
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const PROJECT = args.projectId || 'c963cd8148dc4a7d808dea894826967b';
const SCH = args.schematicName || 'Schematic1';
const PAGE = args.pageName || 'P1';
const IDS = args.ids || [];
const ALLOW_NAMED = args.allowNamed === true;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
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

const out = { removed: [], skipped: [], errors: [], before: 0, after: 0 };

out.before = ((await eda.sch_PrimitiveWire.getAll()) || []).length;

for (const id of IDS) {
  const w = await find(id);
  if (!w) { out.skipped.push({ id, reason: 'not-found' }); continue; }
  if (w.net && !ALLOW_NAMED) { out.skipped.push({ id, reason: 'has-net:' + w.net }); continue; }
  try {
    const r = await eda.sch_SourcePrimitiveWire.remove({ projectId: PROJECT, schematicName: SCH, pageName: PAGE, primitiveId: id });
    if (r && r.ok === false) { out.errors.push({ id, stage: 'remove', ret: JSON.stringify(r).slice(0, 200) }); continue; }
  } catch (e) { out.errors.push({ id, stage: 'remove', err: String(e).slice(0, 200) }); continue; }
  await sleep(1200);
  const still = await find(id);
  if (still) out.errors.push({ id, stage: 'verify', err: 'STILL_PRESENT' });
  else out.removed.push({ id, net: w.net, segs: w.segs });
}

await sleep(1200);
try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}
out.after = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
out.remainingEmptyNet = ((await eda.sch_PrimitiveWire.getAll()) || [])
  .filter((x) => !String(x.getState_Net() || ''))
  .map((x) => x.getState_PrimitiveId());
return out;
