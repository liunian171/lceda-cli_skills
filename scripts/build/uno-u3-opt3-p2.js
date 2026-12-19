/**
 * uno-u3-opt3-p2.js —— P2 U3 簇二轮完善（2026-12-19）：
 *   1) VIN 桩线+文本标签 → 导线 net VIN + Power 符号 @(110,370)（自动 Name 隐藏）；
 *   2) C7 竖直摆放（rotation 270；pin1 +3V3 @(150,320) 朝上、pin2 GND @(150,280) 朝下）；
 *   3) GND 改「就近/同侧共享」：U3.1 左侧单独 Ground @(45,470)、C7.2 单独 Ground @(150,260)，
 *      不再用长导线把 U3.1 与 C7.2 串成一组共享 1 个 Ground；
 *   4) +3V3 组按 C7 竖直重排（U3.2—C7.1—U3.4，Power @(225,460)）；
 *      +5V 组保持 D1.2—U3.3（Power @(185,400)）。
 * 写前删：旧 4 根线（+3V3/+5V/GND/VIN stub）与旧 3 个 netflag；每组一次 create(完整折线, net)。
 */
const PAGE_UUID = '0603b73e03590200';
const PID = '50890104b60a4ad58b9ec7504028c606';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const t0 = Date.now();
const out = { steps: [] };
const mark = (k, extra) => out.steps.push({ k, ms: Date.now() - t0, ...(extra || {}) });

const OLD_WIRES = ['57ec1bf615bbe4ef', '2a5ac1735a4c56f0', 'bc1a533a5161a312', '9d251ca119eab07a'];
const OLD_FLAGS = ['37c91f5d768f22be', '261c1145c75273be', '9fb6cdeddbbfe069'];
const C7_ID = 'e4964c59dd2c8054';
const GROUPS = [
  {
    key: 'VIN_FLAG', net: 'VIN',
    segs: [[130, 370, 110, 370]],
    flag: { type: 'Power', x: 110, y: 370, rot: 0 },
  },
  {
    key: 'U3_+5V', net: '+5V',
    segs: [[170, 370, 185, 370], [185, 370, 185, 400], [185, 400, 85, 400], [85, 400, 85, 450], [85, 450, 100, 450]],
    flag: { type: 'Power', x: 185, y: 400, rot: 0 },
  },
  {
    key: 'U3_+3V3', net: '+3V3',
    segs: [[100, 460, 60, 460], [60, 460, 60, 340], [60, 340, 150, 340], [150, 340, 150, 320], [150, 320, 225, 320], [225, 320, 225, 460], [225, 460, 210, 460]],
    flag: { type: 'Power', x: 225, y: 460, rot: 0 },
  },
  {
    key: 'GND_U3', net: 'GND',
    segs: [[100, 470, 45, 470]],
    flag: { type: 'Ground', x: 45, y: 470, rot: 0 },
  },
  {
    key: 'GND_C7', net: 'GND',
    segs: [[150, 280, 150, 260]],
    flag: { type: 'Ground', x: 150, y: 260, rot: 0 },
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
const near = (a, b) => Math.abs(Number(a) - Number(b)) < 0.01;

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
  out.before = { wires: st0.ws.length, comps: st0.cs.length, labels: st0.attrs.filter((a) => a.key === 'Name').length };
  out.present = {
    oldWires: OLD_WIRES.filter((id) => st0.ws.some((w) => String(w.primitiveId) === id)),
    oldFlags: OLD_FLAGS.filter((id) => st0.cs.some((c) => String(c.primitiveId) === id)),
    c7: (() => { const c = st0.cs.find((c) => String(c.primitiveId) === C7_ID); return c ? { x: c.x, y: c.y, rot: c.rotation } : null; })(),
  };
  mark('read0');

  // 1) 删旧线 + 旧 netflag
  if (out.present.oldWires.length) {
    try { out.delWiresRet = await eda.sch_PrimitiveWire.delete(out.present.oldWires); } catch (e) { out.delWiresErr = String(e).slice(0, 200); }
    await sleep(1200);
  }
  if (out.present.oldFlags.length) {
    try { out.delFlagsRet = await eda.sch_PrimitiveComponent.delete(out.present.oldFlags); } catch (e) { out.delFlagsErr = String(e).slice(0, 200); }
    await sleep(1200);
  }
  mark('deletedOld');

  // 2) C7 旋到 270（竖直：pin1 上/朝 U3，pin2 下）
  try {
    out.c7mod = await eda.sch_PrimitiveComponent.modify(C7_ID, { x: 150, y: 300, rotation: 270 });
  } catch (e) { out.c7modErr = String(e).slice(0, 200); }
  await sleep(800);
  const pinsC7 = ((await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(C7_ID)) || []).map((p) => ({ n: String(p.pinNumber), x: p.x, y: p.y, rot: p.rotation }));
  out.c7Pins = pinsC7;
  mark('c7Rotated');

  // 3) 每组一次 create(完整折线, net)
  const created = [];
  for (const g of GROUPS) {
    let r = null, err = null;
    try { r = await eda.sch_PrimitiveWire.create(g.segs, g.net); } catch (e) { err = String(e).slice(0, 200); }
    const id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null;
    created.push({ key: g.key, net: g.net, id, err });
    await sleep(500);
  }
  out.created = created;
  await sleep(1200);
  mark('createdWires');

  // 4) 回读源 LINE/NET 校验
  const st1 = await readState();
  const groups = [];
  let okAll = true;
  for (let i = 0; i < GROUPS.length; i++) {
    const g = GROUPS[i];
    let gid = created[i].id;
    if (!gid || !st1.srcGroups[gid]) {
      const hit = Object.entries(st1.srcGroups).find(([, sg]) => segsKey(sg.lines) === segsKey(g.segs));
      if (hit) gid = hit[0];
    }
    const sg = gid ? st1.srcGroups[gid] : null;
    const extra = Object.entries(st1.srcGroups)
      .filter(([id, sg2]) => id !== gid && sg2.lines.some((l) => g.segs.some((s) => segKey(s) === segKey(l)))).map(([id]) => id);
    const wireOk = !!sg && sg.lines.length === g.segs.length && segsKey(sg.lines) === segsKey(g.segs)
      && sg.nets.length === 1 && sg.nets[0] === g.net && !extra.length;
    if (!wireOk) okAll = false;
    groups.push({ key: g.key, net: g.net, groupId: gid, srcNets: sg ? sg.nets : null, srcLines: sg ? sg.lines : null, segCount: sg ? sg.lines.length : 0, extra, wireOk });
  }
  out.groups = groups;
  out.okAllWires = okAll;
  mark('verifiedWires', { okAll });

  // 5) 建 netflag（幂等：同网同位置同朝向复用）
  const cs1 = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const flags = [];
  for (const g of GROUPS) {
    let exist = cs1.find((c) => c.componentType === 'netflag' && String(c.net || '') === g.net && near(c.x, g.flag.x) && near(c.y, g.flag.y) && Number(c.rotation || 0) === g.flag.rot);
    let id = exist ? String(exist.primitiveId) : null, err = null, reused = !!exist;
    if (!id) {
      try {
        const r = await eda.sch_PrimitiveComponent.createNetFlag(g.flag.type, g.net, g.flag.x, g.flag.y, g.flag.rot, false);
        id = r && r.primitiveId ? String(r.primitiveId) : null;
      } catch (e) { err = String(e).slice(0, 200); }
      await sleep(400);
    }
    flags.push({ key: g.key, flagId: id, type: g.flag.type, net: g.net, x: g.flag.x, y: g.flag.y, rot: g.flag.rot, reused, err });
  }
  out.flags = flags;
  await sleep(1300);
  mark('createdFlags');

  // 6) 隐藏新导线组自动 Name（各恰 1 条；不动 flag 的可见 Name）
  const st2 = await readState();
  const hideOps = [];
  for (const go of groups) {
    if (!go.groupId) continue;
    const names = st2.attrs.filter((a) => String(a.parentPrimitiveId) === go.groupId && a.key === 'Name');
    go.nameCount = names.length;
    for (const a of names) {
      let act = 'ALREADY_HIDDEN';
      if (a.valueVisible !== false) {
        try { await eda.sch_PrimitiveAttribute.modify(a.primitiveId, { valueVisible: false }); act = 'HIDDEN'; }
        catch (e) { act = 'ERR ' + String(e).slice(0, 120); }
        await sleep(200);
      }
      hideOps.push({ key: go.key, attrId: a.primitiveId, val: String(a.value), action: act });
    }
  }
  out.hideOps = hideOps;
  await sleep(800);
  mark('hidNames');

  // 7) 回读校验 + DRC + save
  const st3 = await readState();
  for (const fo of flags) {
    const fc = fo.flagId ? st3.cs.find((c) => String(c.primitiveId) === fo.flagId) : null;
    let pins = [];
    if (fc) { try { pins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(fo.flagId)) || []; } catch (e) {} }
    fo.flagOk = !!fc && fc.componentType === 'netflag' && String(fc.net) === fo.net
      && near(fc.x, fo.x) && near(fc.y, fo.y) && Number(fc.rotation || 0) === fo.rot
      && pins.length === 1 && near(pins[0].x, fo.x) && near(pins[0].y, fo.y);
    fo.flagNet = fc ? fc.net : null;
    fo.pin = pins[0] ? { x: pins[0].x, y: pins[0].y, rot: pins[0].rotation } : null;
    fo.nameAttr = st3.attrs.filter((a) => String(a.parentPrimitiveId) === fo.flagId && a.key === 'Name').map((a) => ({ id: a.primitiveId, val: String(a.value), x: a.x, y: a.y, vis: a.valueVisible }));
  }
  for (const go of groups) {
    go.nameAttrsAfter = go.groupId ? st3.attrs.filter((a) => String(a.parentPrimitiveId) === go.groupId && a.key === 'Name').map((a) => ({ id: a.primitiveId, val: String(a.value), vis: a.valueVisible, x: a.x, y: a.y })) : [];
  }
  out.flagsFinal = st3.cs.filter((c) => c.componentType === 'netflag').map((c) => ({ id: c.primitiveId, net: c.net, x: c.x, y: c.y, rot: c.rotation }));
  out.compCount = st3.cs.length;
  out.wiresFinal = st3.ws.map((w) => ({ id: w.primitiveId, net: w.net || '' }));
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 120));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc).slice(0, 140);
  out.drc = Array.isArray(drc) ? drc.slice(0, 20).map((e) => ({ type: e.type, rule: e.rule, net: e.net, detail: e.detail || e.message || null })) : null;
  mark('drcChecked', { drcN: out.drcN });
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 150));
  await sleep(700);
  mark('saved');
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 800); }
out.totalMs = Date.now() - t0;
return out;
