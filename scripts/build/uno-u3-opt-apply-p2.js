/**
 * uno-u3-opt-apply-p2.js —— UNO R3 P2「5V / 3.3V 电源 · U3」簇按硬约束 15/16/17 重建
 *
 * 背景：首轮调用 scripts/fix/apply-netflag-groups.js 逐段 create 时请求超时（240s），
 * 留下 3 根不完整新线（b4cd87a700259c61 / 47a5977a16a71779 / e8c23b03407e75d9）且未建符号。
 * 本脚本先清理这 3 根残线，再用「每组一次 create(完整折线, net)」重建 3 个连通组并补 netflag：
 *   - +3V3：U3.2(VOUT) — C7.1 — U3.4(VOUT)，共享 1 个 Power +3V3；
 *   - +5V ：D1.2 — U3.3(VIN)，共享 1 个 Power +5V；
 *   - GND ：U3.1(GND/ADJ) — C7.2，共享 1 个 Ground。
 * 保留其它 10 根线（含 VIN stub 9d251ca119eab07a）与全部器件不动。
 */
const PAGE_UUID = '0603b73e03590200';
const PID = '50890104b60a4ad58b9ec7504028c606';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const t0 = Date.now();
const out = { pageUuid: PAGE_UUID, steps: [] };
const mark = (k, extra) => { out.steps.push({ k, ms: Date.now() - t0, ...(extra || {}) }); };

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
const near = (a, b) => Math.abs(Number(a) - Number(b)) <= 0.01;

const PARTIAL = ['b4cd87a700259c61', '47a5977a16a71779', 'e8c23b03407e75d9'];
const GROUPS = [
  {
    key: 'U3_OUT_+3V3', net: '+3V3', flag: { type: 'Power', x: 225, y: 460, rot: 0 },
    segs: [[100, 460, 60, 460], [60, 460, 60, 300], [60, 300, 130, 300], [130, 300, 130, 330], [130, 330, 225, 330], [225, 330, 225, 460], [225, 460, 210, 460]],
  },
  {
    key: 'U3_IN_+5V', net: '+5V', flag: { type: 'Power', x: 185, y: 400, rot: 0 },
    segs: [[170, 370, 185, 370], [185, 370, 185, 400], [185, 400, 85, 400], [85, 400, 85, 450], [85, 450, 100, 450]],
  },
  {
    key: 'U3_GND', net: 'GND', flag: { type: 'Ground', x: 45, y: 270, rot: 0 },
    segs: [[100, 470, 45, 470], [45, 470, 45, 270], [45, 270, 190, 270], [190, 270, 190, 300], [190, 300, 170, 300]],
  },
];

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
  mark('activated');

  // 1. 清理超时遗留的残线（幂等）
  const ws0 = (await eda.sch_PrimitiveWire.getAll()) || [];
  const havePartial = PARTIAL.filter((id) => ws0.some((w) => String(w.primitiveId) === id));
  out.before = { wires: ws0.length, partialPresent: havePartial };
  if (havePartial.length) {
    out.delPartialRet = await eda.sch_PrimitiveWire.delete(havePartial);
    await sleep(1500);
  }
  mark('cleanedPartial', { removed: havePartial });

  // 2. 每组一次 create(完整折线, net)
  const created = [];
  for (const g of GROUPS) {
    for (let attempt = 0; attempt < 2; attempt++) {
      let r = null, err = null;
      try { r = await eda.sch_PrimitiveWire.create(g.segs, g.net); } catch (e) { err = String(e).slice(0, 200); }
      const id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null;
      created.push({ key: g.key, id, err, retKeys: r ? Object.keys(r).slice(0, 12) : null });
      if (id) break;
      await sleep(800);
    }
    await sleep(600);
  }
  out.created = created;
  await sleep(1500);
  mark('createdWires');

  // 3. 校验源 LINE/NET + 关联 wire 对象
  const st1 = await readState();
  out.afterWires = { wires: st1.ws.length, comps: st1.cs.length };
  let verOk = true;
  const gOut = [];
  for (let i = 0; i < GROUPS.length; i++) {
    const g = GROUPS[i];
    const c = created[i];
    let gid = c && c.id;
    // 若 create 返回 id 不在源组，按线集合反查
    if (!gid || !st1.srcGroups[gid]) {
      const hit = Object.entries(st1.srcGroups).find(([, sg]) => segsKey(sg.lines) === segsKey(g.segs));
      if (hit) gid = hit[0];
    }
    const sg = gid ? st1.srcGroups[gid] : null;
    const wireObj = gid ? st1.ws.find((w) => String(w.primitiveId) === gid) : null;
    let extraGroups = Object.entries(st1.srcGroups)
      .filter(([id, sg2]) => id !== gid && sg2.lines.some((l) => g.segs.some((s) => segKey(s) === segKey(l))))
      .map(([id]) => id);
    const wireOk = !!sg && sg.lines.length === g.segs.length && segsKey(sg.lines) === segsKey(g.segs)
      && sg.nets.length === 1 && sg.nets[0] === g.net;
    if (!wireOk || extraGroups.length) verOk = false;
    gOut.push({
      key: g.key, net: g.net, groupId: gid, wireNet: wireObj ? (wireObj.net || '') : null,
      srcNets: sg ? sg.nets : null, srcLineCount: sg ? sg.lines.length : 0, expectSegs: g.segs.length,
      wireOk, extraGroups,
    });
  }
  out.groups = gOut;
  if (!verOk) out.verifyIssue = 'wire verify failed (see groups)';
  mark('verifiedWires', { wireOk: gOut.every((g) => g.wireOk && !g.extraGroups.length) });

  // 4. 建 netflag 符号（幂等：已有同位置同朝向同网符号则复用）
  const cs1 = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const flagOut = [];
  for (let i = 0; i < GROUPS.length; i++) {
    const g = GROUPS[i];
    let exist = cs1.find((c) => c.componentType === 'netflag' && String(c.net || '') === g.net && near(c.x, g.flag.x) && near(c.y, g.flag.y) && Number(c.rotation || 0) === g.flag.rot);
    let id = exist ? String(exist.primitiveId) : null;
    let err = null;
    if (!id) {
      try {
        const r = await eda.sch_PrimitiveComponent.createNetFlag(g.flag.type, g.net, g.flag.x, g.flag.y, g.flag.rot, false);
        id = r && r.primitiveId ? String(r.primitiveId) : null;
      } catch (e) { err = String(e).slice(0, 200); }
      await sleep(400);
    }
    flagOut.push({ key: g.key, flagId: id, reused: !!exist, err });
  }
  out.flags = flagOut;
  await sleep(1500);
  mark('createdFlags');

  // 5. 隐藏新组自动 Name（恰 1 条）
  const st2 = await readState();
  const hideOps = [];
  for (const go of gOut) {
    if (!go.groupId) continue;
    const names = st2.attrs.filter((a) => String(a.parentPrimitiveId) === go.groupId && a.key === 'Name');
    for (const a of names) {
      let act = 'VISIBLE';
      if (a.valueVisible !== false) {
        try { await eda.sch_PrimitiveAttribute.modify(a.primitiveId, { valueVisible: false }); act = 'HIDDEN'; }
        catch (e) { act = 'ERR ' + String(e).slice(0, 120); }
        await sleep(220);
      } else act = 'ALREADY_HIDDEN';
      hideOps.push({ key: go.key, attrId: a.primitiveId, val: String(a.value), beforeVis: a.valueVisible, action: act });
    }
    go.nameCount = names.length;
  }
  out.hideOps = hideOps;
  await sleep(1000);

  // 6. 回读 + flag 校验 + DRC + save
  const st3 = await readState();
  for (let i = 0; i < GROUPS.length; i++) {
    const g = GROUPS[i];
    const fo = flagOut[i];
    const fc = fo.flagId ? st3.cs.find((c) => String(c.primitiveId) === fo.flagId) : null;
    let pins = [];
    if (fc) { try { pins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(fo.flagId)) || []; } catch (e) {} }
    const ok = !!fc && fc.componentType === 'netflag' && String(fc.net) === g.net
      && near(fc.x, g.flag.x) && near(fc.y, g.flag.y) && Number(fc.rotation || 0) === g.flag.rot
      && pins.length === 1 && near(pins[0].x, g.flag.x) && near(pins[0].y, g.flag.y);
    fo.flagOk = ok;
    fo.pin = pins[0] ? { x: pins[0].x, y: pins[0].y, len: pins[0].pinLength, rot: pins[0].rotation } : null;
  }
  for (const go of gOut) {
    const names = go.groupId ? st3.attrs.filter((a) => String(a.parentPrimitiveId) === go.groupId && a.key === 'Name') : [];
    go.nameAttrsAfter = names.map((a) => ({ id: a.primitiveId, val: String(a.value), vis: a.valueVisible, x: a.x, y: a.y }));
  }
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 120));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 140);
  out.drc = Array.isArray(drc) ? drc.slice(0, 20).map((e) => ({ type: e.type, rule: e.rule, net: e.net, detail: e.detail || e.message || null })) : null;
  mark('drcChecked', { drcN: out.drcN });
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 150));
  await sleep(800);
  const st4 = await readState();
  out.after = { wires: st4.ws.length, comps: st4.cs.length };
  out.wiresFinal = st4.ws.map((w) => ({ id: w.primitiveId, net: w.net || '' }));
  out.flagsFinal = st4.cs.filter((c) => c.componentType === 'netflag').map((c) => ({ id: c.primitiveId, net: c.net, x: c.x, y: c.y, rot: c.rotation }));
  mark('saved');
} catch (e) {
  out.err = String((e && e.stack) || e).slice(0, 800);
}
out.totalMs = Date.now() - t0;
return out;
