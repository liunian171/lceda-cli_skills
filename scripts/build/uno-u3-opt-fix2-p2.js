/**
 * uno-u3-opt-fix2-p2.js —— 清理 U3 簇并发/残留状态并重建 +5V、GND 导线组
 *
 * 现象：首轮 apply-netflag-groups.js 超时后仍在后台运行，与恢复脚本撞车：
 *   - 留下 2 个旧锚点符号：+5V @(140,400) 54f84819844c21e7、GND @(120,270) 48fd287ba3ec73a0；
 *   - +5V 组 431d3fe67aeed7ef 被旧符号锚点 (140,400) 拆成 6 段（期望 5 段）；
 *   - GND 组 75635aac6eab4f05 被旧脚本叠加第二 Name/NET（DRC ONENETNAME 1）并被拆成 6 段。
 * 处置：删 2 个旧符号 + 上述 2 组导线后，各自一次 create(完整折线, net) 重建；
 * 保留已正确的 +3V3 组 57ec1bf615bbe4ef（7 段/1 Name）与保留符号 +3V3@225,460、+5V@185,400、GND@45,270。
 */
const PAGE_UUID = '0603b73e03590200';
const PID = '50890104b60a4ad58b9ec7504028c606';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const t0 = Date.now();
const out = { steps: [] };
const mark = (k, extra) => out.steps.push({ k, ms: Date.now() - t0, ...(extra || {}) });

const STALE_FLAGS = ['54f84819844c21e7', '48fd287ba3ec73a0'];
const REBUILD_WIRES = ['431d3fe67aeed7ef', '75635aac6eab4f05'];
const KEEP_FLAGS = ['37c91f5d768f22be', '261c1145c75273be', '9fb6cdeddbbfe069'];
const GROUPS = [
  {
    key: 'U3_IN_+5V', net: '+5V', flagId: '261c1145c75273be', flagX: 185, flagY: 400,
    segs: [[170, 370, 185, 370], [185, 370, 185, 400], [185, 400, 85, 400], [85, 400, 85, 450], [85, 450, 100, 450]],
  },
  {
    key: 'U3_GND', net: 'GND', flagId: '9fb6cdeddbbfe069', flagX: 45, flagY: 270,
    segs: [[100, 470, 45, 470], [45, 470, 45, 270], [45, 270, 190, 270], [190, 270, 190, 300], [190, 300, 170, 300]],
  },
];

const parseSrc = (src) => {
  const recs = [];
  for (const ln of String(src || '').split(/\r?\n/)) {
    const p = ln.indexOf('||');
    if (p < 0) continue;
    try {
      const head = JSON.parse(ln.slice(0, p).trim());
      const bs = ln.slice(p + 2).trim().replace(/\|+\s*$/, '').trim();
      recs.push({ type: head.type, id: head.id, body: JSON.parse(bs) });
    } catch (e) {}
  }
  return recs;
};
const canon = (s) => {
  const x1 = Number(s[0]), y1 = Number(s[1]), x2 = Number(s[2]), y2 = Number(s[3]);
  const sw = (x1 > x2) || (x1 === x2 && y1 > y2);
  return sw ? [x2, y2, x1, y1] : [x1, y1, x2, y2];
};
const segKey = (s) => canon(s).join(',');
const segsKey = (arr) => arr.map(segKey).sort().join('|');

async function readState() {
  const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  const src = await eda.sys_FileManager.getDocumentSource('active');
  const srcGroups = {};
  for (const r of parseSrc(src)) {
    if (r.type === 'LINE' && r.body && r.body.lineGroup) {
      const g = String(r.body.lineGroup);
      (srcGroups[g] = srcGroups[g] || { lines: [], nets: [] }).lines.push([Number(r.body.startX), -Number(r.body.startY), Number(r.body.endX), -Number(r.body.endY)]);
    }
    if (r.type === 'ATTR' && r.body && r.body.key === 'NET' && r.body.parentId) {
      const g = String(r.body.parentId);
      (srcGroups[g] = srcGroups[g] || { lines: [], nets: [] }).nets.push(String(r.body.value));
    }
  }
  return { ws, cs, attrs, srcGroups };
}

try {
  const TAB = PAGE_UUID + '@' + PID;
  await eda.dmt_EditorControl.openDocument(PAGE_UUID).catch(() => null);
  await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch(() => null);
  out.act = await eda.dmt_EditorControl.activateDocument(TAB).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1000);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.cur = cur && { uuid: cur.uuid, name: cur.name };
  if (!cur || cur.uuid !== PAGE_UUID) throw new Error('NOT_ACTIVE ' + JSON.stringify(cur));

  const st0 = await readState();
  out.before = { wires: st0.ws.length, comps: st0.cs.length };
  out.present = {
    staleFlags: STALE_FLAGS.filter((id) => st0.cs.some((c) => String(c.primitiveId) === id)),
    rebuildWires: REBUILD_WIRES.filter((id) => st0.ws.some((w) => String(w.primitiveId) === id)),
    keepFlags: KEEP_FLAGS.filter((id) => st0.cs.some((c) => String(c.primitiveId) === id)),
  };
  mark('read0');

  if (out.present.staleFlags.length) {
    try { out.delFlagsRet = await eda.sch_PrimitiveComponent.delete(out.present.staleFlags); }
    catch (e) { out.delFlagsErr = String(e).slice(0, 200); }
    await sleep(1200);
  }
  if (out.present.rebuildWires.length) {
    try { out.delWiresRet = await eda.sch_PrimitiveWire.delete(out.present.rebuildWires); }
    catch (e) { out.delWiresErr = String(e).slice(0, 200); }
    await sleep(1500);
  }
  mark('deleted');

  // 重建 +5V / GND 导线组（各一次 create(完整折线, net)）
  const created = [];
  for (const g of GROUPS) {
    let r = null, err = null;
    try { r = await eda.sch_PrimitiveWire.create(g.segs, g.net); } catch (e) { err = String(e).slice(0, 200); }
    const id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null;
    created.push({ key: g.key, net: g.net, id, err });
    await sleep(700);
  }
  out.created = created;
  await sleep(1500);
  mark('createdWires');

  // 校验源 LINE/NET
  const st1 = await readState();
  out.groups = [];
  let okAll = true;
  for (let i = 0; i < GROUPS.length; i++) {
    const g = GROUPS[i];
    const c = created[i];
    let gid = c.id;
    if (!gid || !st1.srcGroups[gid]) {
      const hit = Object.entries(st1.srcGroups).find(([, sg]) => segsKey(sg.lines) === segsKey(g.segs));
      if (hit) gid = hit[0];
    }
    const sg = gid ? st1.srcGroups[gid] : null;
    const wireOk = !!sg && sg.lines.length === g.segs.length && segsKey(sg.lines) === segsKey(g.segs) && sg.nets.length === 1 && sg.nets[0] === g.net;
    if (!wireOk) okAll = false;
    out.groups.push({ key: g.key, net: g.net, groupId: gid, srcNets: sg ? sg.nets : null, srcLines: sg ? sg.lines : null, segCount: sg ? sg.lines.length : 0, wireOk });
  }
  mark('verifiedWires', { okAll });

  // 保留符号校验
  const st2 = await readState();
  out.keepFlags = [];
  for (const g of GROUPS) {
    const fc = st2.cs.find((c) => String(c.primitiveId) === g.flagId);
    let pins = [];
    if (fc) { try { pins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(g.flagId)) || []; } catch (e) {} }
    const ok = !!fc && fc.componentType === 'netflag' && String(fc.net) === g.net && Number(fc.x) === g.flagX && Number(fc.y) === g.flagY && Number(fc.rotation || 0) === 0 && pins.length === 1 && Number(pins[0].x) === g.flagX && Number(pins[0].y) === g.flagY;
    out.keepFlags.push({ key: g.key, flagId: g.flagId, ok, net: fc && fc.net, x: fc && fc.x, y: fc && fc.y, rot: fc && fc.rotation });
  }

  // 隐藏新组自动 Name（应各恰 1 条）
  for (const go of out.groups) {
    if (!go.groupId) continue;
    const names = st2.attrs.filter((a) => String(a.parentPrimitiveId) === go.groupId && a.key === 'Name');
    go.nameCount = names.length;
    go.nameBefore = names.map((a) => ({ id: a.primitiveId, val: String(a.value), vis: a.valueVisible }));
    for (const a of names) {
      if (a.valueVisible === false) continue;
      try { await eda.sch_PrimitiveAttribute.modify(a.primitiveId, { valueVisible: false }); }
      catch (e) { go.hideErr = String(e).slice(0, 120); }
      await sleep(220);
    }
  }
  await sleep(1000);
  mark('hidNames');

  const st3 = await readState();
  for (const go of out.groups) {
    const names = go.groupId ? st3.attrs.filter((a) => String(a.parentPrimitiveId) === go.groupId && a.key === 'Name') : [];
    go.nameAttrsAfter = names.map((a) => ({ id: a.primitiveId, val: String(a.value), vis: a.valueVisible, x: a.x, y: a.y }));
  }
  out.flagsFinal = st3.cs.filter((c) => c.componentType === 'netflag').map((c) => ({ id: c.primitiveId, net: c.net, x: c.x, y: c.y, rot: c.rotation }));
  out.compCount = st3.cs.length;
  out.wiresFinal = st3.ws.map((w) => ({ id: w.primitiveId, net: w.net || '' }));

  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 120));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 140);
  out.drc = Array.isArray(drc) ? drc.slice(0, 20).map((e) => ({ type: e.type, rule: e.rule, net: e.net })) : null;
  mark('drcChecked', { drcN: out.drcN });
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 150));
  await sleep(800);
  mark('saved');
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 800); }
out.totalMs = Date.now() - t0;
return out;
