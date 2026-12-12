/**
 * fix-e1202-p3.js —— 修正两根命名桩的网络名（上一步按图形顺序推断，方向反了）
 *
 * 实测引脚坐标（sch_PrimitiveComponent.getAllPinsByPrimitiveId）：
 *   B7 DN2  x=145 y=635   → DM
 *   B6 DP2  x=145 y=645   → DP
 *   B5 CC2  x=145 y=655   → CC2
 * 该符号 B5 在 B7 下方（y 更大），与标准 USB-C 排布相反 —— 不能按图形顺序推断。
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

const out = { removed: [], added: [], errors: [] };

// 目标：y=635 → DM, y=655 → CC2
const WANT = [
  { y: 635, net: 'DM' },
  { y: 655, net: 'CC2' },
];

// 找出这两根桩（x 115→145）与当前 net 不符者
for (const w of WANT) {
  const hit = (await eda.sch_PrimitiveWire.getAll()).find((x) => {
    const s = toSegs(x.line);
    return s.length === 1 && s[0][0] === 115 && s[0][2] === 145 && s[0][1] === w.y && s[0][3] === w.y && x.net !== w.net;
  });
  if (!hit) continue;
  try {
    await eda.sch_SourcePrimitiveWire.remove({ projectId: PROJECT, schematicName: SCH, pageName: PAGE, primitiveId: hit.primitiveId });
    out.removed.push({ id: hit.primitiveId, was: hit.net, y: w.y });
  } catch (e) { out.errors.push({ stage: 'remove', id: hit.primitiveId, err: String(e).slice(0, 200) }); }
  await sleep(1500);
}
await sleep(1000);

for (const w of WANT) {
  const exists = (await eda.sch_PrimitiveWire.getAll()).find((x) => {
    const s = toSegs(x.line);
    return s.length === 1 && s[0][0] === 115 && s[0][2] === 145 && s[0][1] === w.y && x.net === w.net;
  });
  if (exists) continue;
  try {
    const r = await eda.sch_SourcePrimitiveWire.add({
      projectId: PROJECT, schematicName: SCH, pageName: PAGE,
      line: [[115, w.y, 145, w.y]], net: w.net,
    });
    out.added.push({ net: w.net, y: w.y, id: r && r.value ? r.value.primitiveId : null });
  } catch (e) { out.errors.push({ stage: 'add', net: w.net, err: String(e).slice(0, 200) }); }
  await sleep(1500);
}

await sleep(1500);
try { out.consistent = await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) { out.consistErr = String(e).slice(0, 150); }
await sleep(2500);
out.wireCount = (await eda.sch_PrimitiveWire.getAll()).length;
return out;
