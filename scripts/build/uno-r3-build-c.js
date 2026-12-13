// 自动生成：UNO R3 最小系统板 · C 段（标 NC + 网表/DRC 验收）
const PID = '50890104b60a4ad58b9ec7504028c606';
const base = { projectId: PID, schematicName: 'Schematic1', pageName: 'P1' };
const UNUSED = [["J1", "B8"], ["J1", "A8"], ["U2", "7"], ["U2", "8"], ["U2", "9"], ["U2", "10"], ["U2", "11"], ["U2", "12"], ["U2", "14"], ["U2", "15"], ["U1", "19"], ["U1", "22"], ["J2", "1"]];
const EXPECT = {"GND": ["C1.2", "C2.2", "C3.2", "C4.2", "C6.2", "C7.2", "C8.2", "C9.2", "J1.1", "J1.2", "J1.3", "J1.4", "J1.A1B12", "J1.B1A12", "J2.6", "J2.7", "J5.7", "J6.6", "LED1.1", "LED2.2", "R3.2", "R4.2", "SW1.3", "SW1.4", "U1.21", "U1.3", "U1.5", "U2.1", "U3.1"], "+5V": ["C6.1", "C8.1", "C9.1", "D1.2", "J1.A4B9", "J1.B4A9", "J2.2", "J2.5", "J6.2", "R5.2", "R6.1", "U1.18", "U1.4", "U1.6", "U2.16", "U3.3"], "+3V3": ["C7.1", "J2.4", "U3.2", "U3.4"], "VIN": ["D1.1", "J2.8"], "RESET": ["C5.2", "J2.3", "J6.5", "R5.1", "SW1.1", "SW1.2", "U1.29"], "DTR": ["C5.1", "U2.13"], "CH_V3": ["C1.1", "U2.4"], "AREF": ["C2.1", "J5.8", "U1.20"], "XTAL1": ["C3.1", "U1.7", "Y1.1"], "XTAL2": ["C4.1", "U1.8", "Y1.2"], "USB_DP": ["J1.A6", "J1.B6", "R1.1"], "USB_DN": ["J1.A7", "J1.B7", "R2.1"], "UD_P": ["R1.2", "U2.5"], "UD_N": ["R2.2", "U2.6"], "CC1": ["J1.A5", "R3.1"], "CC2": ["J1.B5", "R4.1"], "PWR_LED": ["LED1.2", "R6.2"], "D13_LED": ["LED2.1", "R7.2"], "D0": ["J4.1", "U1.30", "U2.2"], "D1": ["J4.2", "U1.31", "U2.3"], "D2": ["J4.3", "U1.32"], "D3": ["J4.4", "U1.1"], "D4": ["J4.5", "U1.2"], "D5": ["J4.6", "U1.9"], "D6": ["J4.7", "U1.10"], "D7": ["J4.8", "U1.11"], "D8": ["J5.1", "U1.12"], "D9": ["J5.2", "U1.13"], "D10": ["J5.3", "U1.14"], "D11": ["J5.4", "J6.4", "U1.15"], "D12": ["J5.5", "J6.1", "U1.16"], "D13": ["J5.6", "J6.3", "R7.1", "U1.17"], "A0": ["J3.1", "U1.23"], "A1": ["J3.2", "U1.24"], "A2": ["J3.3", "U1.25"], "A3": ["J3.4", "U1.26"], "A4": ["J3.5", "J5.9", "U1.27"], "A5": ["J3.6", "J5.10", "U1.28"]};
const DESIGN = {"J1": "C9900216560", "U2": "C84681", "R1": "C23345", "R2": "C23345", "R3": "C23186", "R4": "C23186", "D1": "C9900014631", "U3": "C2891839", "C6": "C2922480", "C7": "C2922480", "C1": "C1591", "C2": "C1591", "C8": "C1591", "C9": "C1591", "Y1": "C2449895", "C3": "C105620", "C4": "C105620", "R5": "C25804", "C5": "C1591", "SW1": "C318884", "LED1": "C12624", "R6": "C21190", "LED2": "C2287", "R7": "C21190", "U1": "C14877", "J2": "C492407", "J3": "C492405", "J4": "C492407", "J5": "C492409", "J6": "C41355731"};
const out = { tag: 'buildC' };

// 1) 未使用引脚打 NC：先取各器件 pinId
const comps = await eda.sch_PrimitiveComponent.getAll();
out.compCount = comps.length;
const compMap = {};
for (const c of comps) {
  const des = c.getState_Designator();
  if (des && DESIGN[des]) compMap[des] = c.getState_PrimitiveId();
}
out.missingComp = Object.keys(DESIGN).filter(d => !compMap[d]);

const pinIdMap = {};
for (const des of Object.keys(compMap)) {
  const g = await eda.sch_SourcePin.getGeometry({ ...base, primitiveId: compMap[des] });
  if (g.ok) for (const p of g.value) pinIdMap[des + '.' + p.pinNumber] = p.pinId;
}
out.ncDone = 0; out.ncFail = [];
for (const [ref, pin] of UNUSED) {
  const pinId = pinIdMap[ref + '.' + pin];
  if (!pinId) { out.ncFail.push([ref, pin, 'NO_PINID']); continue; }
  const r = await eda.sch_SourcePin.setNoConnect({ ...base, primitiveId: compMap[ref], pinId, noConnect: true });
  if (r.ok) out.ncDone++; else out.ncFail.push([ref, pin, r.error.code]);
}

await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
await eda.sch_SourceDocument.waitForPersistReady().catch(() => null);

// 2) 网表 netMap
const nl = JSON.parse(await eda.sch_Netlist.getNetlist());
const netMap = {};
for (const k of Object.keys(nl.components || {})) {
  const p = nl.components[k].props || {}, des = p['Designator'] || '?';
  for (const [pin, info] of Object.entries(nl.components[k].pinInfoMap || {})) {
    const n = info.net; if (n) (netMap[n] = netMap[n] || []).push(des + '.' + (info.number || pin));
  }
}
for (const n of Object.keys(netMap)) netMap[n].sort();

// 3) 与期望逐键比对
const diffs = [];
for (const n of Object.keys(EXPECT)) {
  const a = (EXPECT[n] || []).join(','), b = (netMap[n] || []).join(',');
  if (a !== b) diffs.push({ net: n, expect: a, actual: b });
}
for (const n of Object.keys(netMap)) if (!EXPECT[n]) diffs.push({ net: n, expect: null, actual: (netMap[n] || []).join(',') });
out.netCount = Object.keys(netMap).length;
out.expectNetCount = Object.keys(EXPECT).length;
out.diffs = diffs;
out.netMap = netMap;

// 4) DRC
const drc = await eda.sch_Drc.check(true, false, true);
out.drc = Array.isArray(drc) ? { n: drc.length, items: drc.map(d => ({ type: d.type, rule: d.rule, net: d.net })) } : { raw: drc };
out.wireCount = (await eda.sch_PrimitiveWire.getAll()).length;
return out;
