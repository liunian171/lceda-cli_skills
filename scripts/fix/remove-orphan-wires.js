/**
 * remove-orphan-wires.js —— 删除用户加的两根悬空废线
 *
 * 83cbc4ca702c2ece  net=''  [[375,610,490,610]]        单段悬空横线
 * a4553e83adb8444e  net=''  [[495,660,480,660],[480,660,480,745]]  悬空折线
 *
 * 两根 net 都为空、未接触任何引脚/导线，只在 DRC 里产生 2 个 SHOWFLOATING。
 * 删除后 DRC 应回到 1 warn（CHECKFLOATPIN，基线值）。
 */
const PROJECT = '460ca6057dbd4eb98d4ab3bd9b4e5908';
const SCH = 'Schematic1';
const PAGE = 'P1';
const IDS = ['83cbc4ca702c2ece', 'a4553e83adb8444e'];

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

const out = { removed: [], skipped: [], errors: [], after: null };

for (const id of IDS) {
  const w = (await eda.sch_PrimitiveWire.getAll()).find((x) => x.primitiveId === id);
  if (!w) { out.skipped.push({ id, reason: 'not-found' }); continue; }
  // 安全闸：只删 net 为空的线，避免误删有网络名的线
  if (w.net) { out.skipped.push({ id, reason: 'has-net:' + w.net }); continue; }
  try {
    await eda.sch_SourcePrimitiveWire.remove({ projectId: PROJECT, schematicName: SCH, pageName: PAGE, primitiveId: id });
    out.removed.push({ id, segs: toSegs(w.line) });
  } catch (e) {
    out.errors.push({ id, err: String(e).slice(0, 200) });
  }
  await sleep(1500);
}

await sleep(1500);
const post = await eda.sch_PrimitiveWire.getAll();
out.totalWires = post.length;
out.remainingOrphans = post.filter((w) => !w.net).map((w) => w.primitiveId);
return out;
