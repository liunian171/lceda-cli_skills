/**
 * fix-e1664-p2.js —— 重建 +5V 那根线（基线几何含斜线段，add 不接受斜线）
 *
 * 基线 e2512 的 9 段里有一段斜线 [125,315,75,280]。
 * 但它的两端已被 [75,280,75,315] + [75,315,125,315] 竖直+水平路径连通，
 * 斜线是冗余捷径 → 去掉后电气完全等价。
 *
 * 端点集合必须与基线一致：
 *   (105,280) 引脚端、(75,280)、(75,315)、(125,315)、(75,340)、(125,340)
 */
const PROJECT = '460ca6057dbd4eb98d4ab3bd9b4e5908';
const SCH = 'Schematic1';
const PAGE = 'P1';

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

// 全水平/垂直的等效折线
const LINE = [
  [105, 280, 75, 280],
  [75, 280, 75, 315],
  [75, 315, 125, 315],
  [75, 315, 75, 340],
  [75, 340, 125, 340],
];

const out = { attempts: [], after: null, errors: [] };

// 幂等：已有 net=+5V 且覆盖这些端点的线则跳过
const pre = await eda.sch_PrimitiveWire.getAll();
const exists = pre.some((w) => w.net === '+5V' && toSegs(w.line).some((s) => s[0] === 105 && s[1] === 280));
if (exists) {
  out.skipped = 'already-exists';
} else {
  // 先试一次传全部段，失败则退化为逐段
  try {
    const r = await eda.sch_SourcePrimitiveWire.add({
      projectId: PROJECT, schematicName: SCH, pageName: PAGE, net: '+5V', line: LINE,
    });
    out.attempts.push({ mode: 'multi-segment', result: JSON.stringify(r).slice(0, 200) });
    if (r && r.ok === false) throw new Error(JSON.stringify(r.error || r).slice(0, 200));
  } catch (e) {
    out.errors.push({ mode: 'multi-segment', err: String(e).slice(0, 200) });
    for (const seg of LINE) {
      try {
        const r = await eda.sch_SourcePrimitiveWire.add({
          projectId: PROJECT, schematicName: SCH, pageName: PAGE, net: '+5V', line: [seg],
        });
        out.attempts.push({ mode: 'single', seg, result: JSON.stringify(r).slice(0, 120) });
      } catch (e2) {
        out.errors.push({ mode: 'single', seg, err: String(e2).slice(0, 160) });
      }
      await sleep(900);
    }
  }
}

await sleep(2000);

const post = await eda.sch_PrimitiveWire.getAll();
out.totalWires = post.length;
out.after = post
  .map((w) => ({ id: w.primitiveId, net: w.net, segs: toSegs(w.line) }))
  .filter((w) => w.segs.some((s) => Math.min(s[0], s[2]) <= 130 && s[1] >= 240 && s[1] <= 360));

return out;
