/**
 * fix-e1202-p2.js —— 补齐被「梳子」合并掉的另外两根命名桩
 *
 * 事实：USB1 的 B5/B6/B7 引脚端点都在 x=145，y 分别为 635/645/655。
 * 基线每根脚各有一根 [115,y,145,y] 的命名桩（携带 Name 属性）。
 * 用户的竖线把三根桩连成一根，并只留下 3 个 Name 属性挂在这一根上。
 * 前一步已恢复 y=645 (DP)，本步补 y=635 (CC2) 与 y=655 (DM)。
 *
 * 命名依据：引脚定义 B5=CC2、B6=DP2、B7=DN2 —— 网络的归属由引脚决定，
 * 不采信梳子上 Name 属性的位置（它把 DM/CC2 贴反了）。
 */
const PROJECT = '460ca6057dbd4eb98d4ab3bd9b4e5908';
const SCH = 'Schematic1';
const PAGE = 'P1';
const NEED = [
  { line: [[115, 635, 145, 635]], net: 'CC2', pin: 'USB1.B5' },
  { line: [[115, 655, 145, 655]], net: 'DM', pin: 'USB1.B7' },
];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const out = { added: [], skipped: [], errors: [] };

// 已存在则跳过（幂等）
const existing = (await eda.sch_PrimitiveWire.getAll()).map((w) => w.primitiveId);
for (const n of NEED) {
  const want = n.line[0].join(',');
  const hit = (await eda.sch_PrimitiveWire.getAll()).find((w) => {
    const l = Array.isArray(w.line[0]) ? w.line[0] : [w.line[0], w.line[1], w.line[2], w.line[3]];
    return l.join(',') === want;
  });
  if (hit) { out.skipped.push({ net: n.net, id: hit.primitiveId }); continue; }
  try {
    const r = await eda.sch_SourcePrimitiveWire.add({
      projectId: PROJECT, schematicName: SCH, pageName: PAGE, line: n.line, net: n.net,
    });
    const nid = r && r.value ? r.value.primitiveId : null;
    out.added.push({ net: n.net, id: nid, pin: n.pin });
  } catch (e) { out.errors.push({ net: n.net, err: String(e).slice(0, 250) }); }
  await sleep(1200);
}

await sleep(1500);
try { out.consistent = await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) { out.consistErr = String(e).slice(0, 150); }
await sleep(2000);
out.wireCount = (await eda.sch_PrimitiveWire.getAll()).length;
return out;
