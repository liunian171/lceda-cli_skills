/**
 * fix-e1664.js —— 复原被一根竖线串起来的 4 根引脚引出线
 *
 * 故障：e1664 从基线的 [[105,260,75,260]] 被拉成 x=75、y250→340 的竖线，
 *       并把 GND(250) / DP4(260) / DM4(270) / +5V(315) 四个节点串在一起，
 *       导致 GND、DP4、DM4 三个网络整体并入 +5V（电源对地短路）。
 *
 * 基线拓扑（design/snapshots/baseline-after-fix.json）：
 *   e1767  net=GND  [[105,250,75,250]]
 *   e1664  net=DP4  [[105,260,75,260]]       ← 本次被改的就是它
 *   e1667  net=DM4  [[105,270,75,270]]
 *   e2512  net=+5V  9 段折线，(75,315)→(75,340)→(125,340)→…→(105,280)
 *
 * 铁律：modify 是合并段语义，不能用来精确还原 → 一律 remove + add。
 * 不猜引脚方向：几何与 net 全部照抄基线快照。
 */
const PROJECT = '460ca6057dbd4eb98d4ab3bd9b4e5908';
const SCH = 'Schematic1';
const PAGE = 'P1';
const TARGET = 'e1664';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const toSegs = (line) => {
  if (!Array.isArray(line)) return [];
  if (Array.isArray(line[0])) return line.map((p) => [p[0], p[1], p[2], p[3]]);
  const pts = [];
  for (let i = 0; i + 1 < line.length; i += 2) pts.push([line[i], line[i + 1]]);
  const out = [];
  for (let i = 0; i + 1 < pts.length; i++) out.push([pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]]);
  return out;
};

// 基线四根线的几何与网络名（逐字照抄快照）
const WANT = [
  { net: 'GND', line: [[105, 250, 75, 250]] },
  { net: 'DP4', line: [[105, 260, 75, 260]] },
  { net: 'DM4', line: [[105, 270, 75, 270]] },
  {
    net: '+5V',
    line: [
      [75, 315, 75, 340], [75, 340, 125, 340], [125, 340, 75, 340], [75, 340, 75, 315],
      [75, 315, 125, 315], [125, 315, 75, 280], [75, 280, 75, 315], [75, 315, 75, 280],
      [75, 280, 105, 280],
    ],
  },
];

const out = { before: null, removed: [], added: [], after: null, errors: [] };

// 1) 读改前状态
const pre = (await eda.sch_PrimitiveWire.getAll()).find((w) => w.primitiveId === TARGET);
if (!pre) {
  out.errors.push({ stage: 'find', err: `${TARGET} not found` });
  return out;
}
out.before = { id: TARGET, net: pre.net, segs: toSegs(pre.line) };

// 2) 删掉整根竖线（连带其 4 个 Name 属性，重建时会自动生成）
try {
  await eda.sch_SourcePrimitiveWire.remove({ projectId: PROJECT, schematicName: SCH, pageName: PAGE, primitiveId: TARGET });
  out.removed.push(TARGET);
} catch (e) {
  out.errors.push({ stage: 'remove', id: TARGET, err: String(e).slice(0, 200) });
  return out;
}
await sleep(2000);

// 3) 逐根重建
for (const w of WANT) {
  // 幂等：若几何+net 已存在则跳过
  const cur = await eda.sch_PrimitiveWire.getAll();
  const ok = cur.some((x) => x.net === w.net && JSON.stringify(toSegs(x.line)) === JSON.stringify(w.line));
  if (ok) { out.added.push({ net: w.net, skipped: 'already-exists' }); continue; }
  try {
    const r = await eda.sch_SourcePrimitiveWire.add({
      projectId: PROJECT, schematicName: SCH, pageName: PAGE,
      net: w.net, line: w.line,
    });
    out.added.push({ net: w.net, segs: w.line.length, result: JSON.stringify(r).slice(0, 120) });
  } catch (e) {
    out.errors.push({ stage: 'add', net: w.net, err: String(e).slice(0, 200) });
  }
  await sleep(1200);
}

await sleep(2000);

// 4) 回读该区域
const post = await eda.sch_PrimitiveWire.getAll();
out.after = post
  .map((w) => ({ id: w.primitiveId, net: w.net, segs: toSegs(w.line) }))
  .filter((w) => w.segs.some((s) => Math.min(s[0], s[2]) <= 130 && s[1] >= 240 && s[1] <= 360));
out.totalWires = post.length;

return out;
