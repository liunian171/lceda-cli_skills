// 临时探针：测试 sch_PrimitiveWire.create 折线 / T 接 / 自动标签，再清理恢复 P1
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const UUID = '1ea7c759aced6d86';
const PID = '50890104b60a4ad58b9ec7504028c606';
const out = { steps: [] };
const snapWires = async () => ((await eda.sch_PrimitiveWire.getAll()) || []).map((w) => ({ id: w.primitiveId, net: w.net || '', line: w.line }));
const snapLabels = async () => ((await eda.sch_PrimitiveAttribute.getAll()) || []).filter((a) => a.key === 'Name' && a.value === 'TSTX').map((a) => ({ id: a.primitiveId, x: a.x, y: a.y, rot: a.rotation, vis: a.valueVisible, parent: a.parentPrimitiveId }));
try {
  const tab = UUID + '@' + PID;
  await eda.dmt_EditorControl.openDocument(UUID);
  await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000).catch(() => null);
  await eda.dmt_EditorControl.activateDocument(tab).catch(() => null);
  await sleep(1000);
  const before = await snapWires();
  out.before = before.length;
  // 1) 多段折线
  let r1;
  try { r1 = await eda.sch_PrimitiveWire.create([[100, 100, 160, 100], [160, 100, 160, 140]], 'TSTX'); out.steps.push(['poly', String(r1 && (r1.primitiveId || r1))]); } catch (e) { out.steps.push(['polyErr', String(e).slice(0, 120)]); }
  await sleep(400);
  out.afterPoly = (await snapWires()).filter((w) => w.net === 'TSTX');
  out.labelsPoly = await snapLabels();
  // 2) T 接到第一段中点 (130,100)
  let r2;
  try { r2 = await eda.sch_PrimitiveWire.create([130, 100, 130, 130], 'TSTX'); out.steps.push(['branch', String(r2 && (r2.primitiveId || r2))]); } catch (e) { out.steps.push(['branchErr', String(e).slice(0, 120)]); }
  await sleep(500);
  out.afterBranch = (await snapWires()).filter((w) => w.net === 'TSTX');
  out.labelsBranch = await snapLabels();
  // 3) 再正交交叉测试：另一网 TSTY 垂直穿过 (120,80)-(120,150)
  try {
    const r3 = await eda.sch_PrimitiveWire.create([120, 80, 120, 150], 'TSTY');
    out.steps.push(['cross', String(r3 && (r3.primitiveId || r3))]);
  } catch (e) { out.steps.push(['crossErr', String(e).slice(0, 120)]); }
  await sleep(400);
  out.afterCross = (await snapWires()).filter((w) => w.net === 'TSTX' || w.net === 'TSTY');
  // 清理
  const delIds = (await snapWires()).filter((w) => w.net === 'TSTX' || w.net === 'TSTY').map((w) => w.id);
  out.delIds = delIds;
  out.delRet = await eda.sch_PrimitiveWire.delete(delIds).catch((e) => 'ERR ' + String(e).slice(0, 100));
  await sleep(800);
  out.afterClean = (await snapWires()).length;
  out.leftTest = (await snapWires()).filter((w) => w.net === 'TSTX' || w.net === 'TSTY');
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 100));
  await sleep(600);
  out.final = (await snapWires()).length;
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 400); }
return out;
