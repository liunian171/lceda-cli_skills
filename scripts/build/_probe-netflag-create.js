// 探针（视觉）：在 P4 上摆 GND/+5V/+3V3 网络标识（0°/180°）各一个（保留，供渲染；随后用 _probe-netflag-clean.js 清理）
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PID = '50890104b60a4ad58b9ec7504028c606';
const P4 = '0fd386047b36706a';
const out = {};
try {
  await eda.dmt_EditorControl.openDocument(P4);
  await eda.dmt_EditorControl.waitForDocumentReady(P4 + '@' + PID, 20000).catch(() => null);
  await eda.dmt_EditorControl.activateDocument(P4 + '@' + PID).catch(() => null);
  await sleep(800);
  out.before = ((await eda.sch_PrimitiveComponent.getAll()) || []).map((c) => c.primitiveId);
  const specs = [
    ['Ground', 'GND', 200, 400, 0],
    ['Ground', 'GND', 300, 400, 180],
    ['Power', '+5V', 400, 400, 0],
    ['Power', '+5V', 500, 400, 180],
    ['Power', '+3V3', 600, 400, 0],
  ];
  const made = [];
  for (const s of specs) {
    const c = await eda.sch_PrimitiveComponent.createNetFlag(s[0], s[1], s[2], s[3], s[4], false);
    made.push({ id: c.primitiveId, spec: s });
    await sleep(300);
  }
  out.made = made;
  await sleep(800);
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 80));
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 500); }
return out;
