/**
 * set-wire-net.js —— 给已有导线设置网络名（**只改 net，不碰几何**）
 *
 * 为什么不用 remove + add：
 *   remove+add 是几何重建的可靠范式，但会自插零长段/回折段（P30），且 add 拒绝斜线（P31）；
 *   本板 e998/e1019 含斜线段，用 add 重建必须改路径 —— 能不动几何就不动。
 *
 * 本脚本先验证「modify 只传 net」的行为：改后等 2 秒回读，
 *   几何段数与坐标必须逐段一致（否则说明 modify 也动了几何 → 立即报 GEOMETRY_DRIFT 让上层停下）。
 *
 * 用法: --code-file scripts/fix/set-wire-net.js --args '{"items":[{"id":"e922","net":"VDD33"}]}'
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const items = args.items || [];
const WAIT = args.waitMs ?? 2000;

const toSegs = (line) => {
  if (!Array.isArray(line)) return [];
  if (Array.isArray(line[0])) return line.map((p) => [p[0], p[1], p[2], p[3]]);
  const out = [];
  for (let i = 0; i + 3 < line.length; i += 2) out.push([line[i], line[i + 1], line[i + 2], line[i + 3]]);
  return out;
};
const snap = async () => {
  const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  const m = {};
  for (const w of ws) m[w.getState_PrimitiveId()] = { net: String(w.getState_Net() || ''), segs: toSegs(w.getState_Line()) };
  return m;
};
const sameGeom = (a, b) => JSON.stringify(a) === JSON.stringify(b);

const before = await snap();
const applied = [];
for (const it of items) {
  const b = before[it.id];
  if (!b) { applied.push({ id: it.id, stage: 'pre', ok: false, err: 'WIRE_NOT_FOUND' }); continue; }
  try {
    const r = await eda.sch_PrimitiveWire.modify(it.id, { net: it.net });
    applied.push({ id: it.id, stage: 'modify', ok: r !== false, ret: typeof r === 'object' ? String(JSON.stringify(r)).slice(0, 120) : r, netBefore: b.net, netTarget: it.net });
  } catch (e) {
    applied.push({ id: it.id, stage: 'modify', ok: false, err: String(e).slice(0, 200), netBefore: b.net, netTarget: it.net });
  }
}

await new Promise((r) => setTimeout(r, WAIT));
try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}
const after = await snap();

const verify = applied.map((a) => {
  const b = before[a.id], n = after[a.id];
  if (!n) return { id: a.id, ok: false, err: 'WIRE_VANISHED_AFTER_MODIFY' };
  return {
    id: a.id,
    netBefore: b.net, netAfter: n.net, netOk: n.net === a.netTarget,
    segBefore: b.segs.length, segAfter: n.segs.length,
    geomSame: sameGeom(b.segs, n.segs),
    verdict: n.net === a.netTarget && sameGeom(b.segs, n.segs) ? 'OK' : 'CHECK',
  };
});

return {
  applied,
  verify,
  allOk: verify.every((v) => v.verdict === 'OK'),
  geomDrift: verify.filter((v) => v.geomSame === false).map((v) => v.id),
};
