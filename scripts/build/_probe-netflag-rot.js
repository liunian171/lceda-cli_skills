// 探针（视觉2）：GND/+5V 的 90°/270° 旋转形态（保留供渲染；用 _probe-netflag-clean.js 清理）
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PID = '50890104b60a4ad58b9ec7504028c606';
const P4 = '0fd386047b36706a';
const out = {};
try {
  await eda.dmt_EditorControl.openDocument(P4);
  await eda.dmt_EditorControl.waitForDocumentReady(P4 + '@' + PID, 20000).catch(() => null);
  await eda.dmt_EditorControl.activateDocument(P4 + '@' + PID).catch(() => null);
  await sleep(800);
  const specs = [
    ['Ground', 'GND', 200, 400, 90],
    ['Ground', 'GND', 300, 400, 270],
    ['Power', '+5V', 400, 400, 90],
    ['Power', '+5V', 500, 400, 270],
  ];
  const made = [];
  for (const s of specs) {
    try {
      const c = await eda.sch_PrimitiveComponent.createNetFlag(s[0], s[1], s[2], s[3], s[4], false);
      const pins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId)) || [];
      made.push({ id: c.primitiveId, spec: s, rot: c.getState_Rotation && c.getState_Rotation(), pins: pins.map((p) => ({ x: p.x, y: p.y, rotation: p.rotation, pinLength: p.pinLength })) });
    } catch (e) { made.push({ spec: s, err: String(e).slice(0, 200) }); }
    await sleep(300);
  }
  out.made = made;
  await sleep(800);
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 80));
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 500); }
return out;
