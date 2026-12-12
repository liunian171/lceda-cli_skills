// rebuild-wires.js —— 删除被改坏的导线并按备份几何重建（写操作）
// 为什么不用 modify：实测 modify 是「合并段」语义——旧段保留、新段叠加，
//   会出现重复段、残留支线，甚至丢失垂直段（e1302）。setState_Line 在 Source 层无效。
// 唯一精确的方式：SCH_SourcePrimitiveWire.remove + add
const PROJECT = 'd458c680c8f14b8eac6d55df59e80e9a';
const SCH = 'Schematic1';
const PAGE = 'P1';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const REBUILD = [
 {
  "id": "e687",
  "line": [
   [
    895,
    315,
    895,
    320
   ],
   [
    895,
    320,
    850,
    320
   ],
   [
    850,
    320,
    805,
    320
   ]
  ],
  "net": "+5V"
 },
 {
  "id": "e927",
  "line": [
   [
    900,
    365,
    900,
    350
   ],
   [
    900,
    350,
    805,
    350
   ]
  ],
  "net": ""
 },
 {
  "id": "e998",
  "line": [
   [
    805,
    360,
    895,
    360
   ],
   [
    895,
    360,
    895,
    375
   ],
   [
    895,
    375,
    889,
    375
   ]
  ],
  "net": ""
 },
 {
  "id": "e1019",
  "line": [
   [
    830,
    375,
    810,
    375
   ],
   [
    810,
    375,
    810,
    370
   ],
   [
    810,
    370,
    805,
    370
   ]
  ],
  "net": ""
 },
 {
  "id": "e1302",
  "line": [
   [
    145,
    665,
    100,
    665
   ],
   [
    100,
    665,
    100,
    615
   ],
   [
    100,
    615,
    145,
    615
   ]
  ],
  "net": "VCC+5V"
 },
 {
  "id": "e1320",
  "line": [
   [
    145,
    695,
    140,
    695
   ],
   [
    140,
    695,
    140,
    725
   ],
   [
    140,
    725,
    200,
    725
   ],
   [
    200,
    725,
    265,
    725
   ],
   [
    265,
    725,
    265,
    695
   ],
   [
    265,
    695,
    255,
    695
   ]
  ],
  "net": ""
 },
 {
  "id": "e1381",
  "line": [
   [
    255,
    665,
    310,
    665
   ],
   [
    310,
    665,
    310,
    615
   ],
   [
    310,
    615,
    255,
    615
   ]
  ],
  "net": "VCC+5V"
 },
 {
  "id": "e1546",
  "line": [
   [
    400,
    630,
    420,
    630
   ],
   [
    420,
    630,
    445,
    630
   ]
  ],
  "net": "VCC+5V"
 },
 {
  "id": "e2177",
  "line": [
   [
    320,
    315,
    265,
    315
   ],
   [
    265,
    315,
    265,
    340
   ],
   [
    265,
    340,
    320,
    340
   ]
  ],
  "net": "+5V"
 },
 {
  "id": "e2185",
  "line": [
   [
    360,
    315,
    425,
    315
   ],
   [
    425,
    315,
    425,
    260
   ],
   [
    425,
    260,
    385,
    260
   ]
  ],
  "net": "GND"
 },
 {
  "id": "e2332",
  "line": [
   [
    125,
    165,
    75,
    165
   ],
   [
    75,
    165,
    75,
    195
   ],
   [
    75,
    195,
    125,
    195
   ]
  ],
  "net": "+5V"
 },
 {
  "id": "e2340",
  "line": [
   [
    165,
    165,
    235,
    165
   ],
   [
    235,
    165,
    235,
    115
   ]
  ],
  "net": "GND"
 },
 {
  "id": "e2487",
  "line": [
   [
    315,
    195,
    265,
    195
   ],
   [
    265,
    195,
    265,
    165
   ],
   [
    265,
    165,
    315,
    165
   ]
  ],
  "net": "+5V"
 },
 {
  "id": "e2495",
  "line": [
   [
    355,
    165,
    425,
    165
   ],
   [
    425,
    165,
    425,
    115
   ]
  ],
  "net": "GND"
 },
 {
  "id": "e2512",
  "line": [
   [
    125,
    315,
    75,
    315
   ],
   [
    75,
    315,
    75,
    340
   ],
   [
    75,
    340,
    125,
    340
   ]
  ],
  "net": "+5V"
 },
 {
  "id": "e2643",
  "line": [
   [
    505,
    720,
    530,
    720
   ],
   [
    530,
    720,
    530,
    690
   ],
   [
    530,
    690,
    505,
    690
   ]
  ],
  "net": "GND"
 },
 {
  "id": "3ebc239364f9cf3d",
  "line": [
   [
    165,
    315,
    235,
    315
   ],
   [
    235,
    315,
    235,
    260
   ],
   [
    235,
    260,
    195,
    260
   ]
  ],
  "net": ""
 },
 {
  "id": "30966c8fde0aa07a",
  "line": [
   [
    145,
    585,
    145,
    555
   ],
   [
    145,
    555,
    255,
    555
   ],
   [
    255,
    555,
    255,
    585
   ]
  ],
  "net": ""
 }
];

const NEW = [
  { line: [[285, 645, 255, 645]], net: 'DM' },   // 原 e1220 -> USB1.A7 (DN1)
  { line: [[255, 625, 285, 625]], net: 'CC1' },  // 原 e2529 -> USB1.A5 (CC1)
];

const log = { removed: [], addFailed: [], added: [] };

for (const r of REBUILD) {
  try {
    await eda.sch_SourcePrimitiveWire.remove({ projectId: PROJECT, schematicName: SCH, pageName: PAGE, primitiveId: r.id });
    log.removed.push(r.id);
  } catch (e) {
    log.addFailed.push({ id: r.id, stage: 'remove', err: e.message });
  }
}
await sleep(2000);

for (const r of REBUILD) {
  try {
    const x = await eda.sch_SourcePrimitiveWire.add({
      projectId: PROJECT, schematicName: SCH, pageName: PAGE, line: r.line,
      net: r.net ? r.net : undefined,
    });
    if (x && x.ok === false) log.addFailed.push({ id: r.id, stage: 'add', err: JSON.stringify(x.error) });
    else log.added.push({ was: r.id, now: x && x.value ? x.value.primitiveId : null });
  } catch (e) {
    log.addFailed.push({ id: r.id, stage: 'add', err: e.message });
  }
}
for (const n of NEW) {
  try {
    const x = await eda.sch_SourcePrimitiveWire.add({ projectId: PROJECT, schematicName: SCH, pageName: PAGE, line: n.line, net: n.net });
    if (x && x.ok === false) log.addFailed.push({ net: n.net, stage: 'add-new', err: JSON.stringify(x.error) });
    else log.added.push({ was: 'new', now: x && x.value ? x.value.primitiveId : null, net: n.net });
  } catch (e) {
    log.addFailed.push({ net: n.net, stage: 'add-new', err: e.message });
  }
}

try { await eda.sch_SourceDocument.waitForPersistReady(); } catch (e) {}
try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}
await sleep(2000);

const ws = await eda.sch_PrimitiveWire.getAll();
return { removedCount: log.removed.length, addedCount: log.added.length, failures: log.addFailed, wireCount: ws ? ws.length : null };
