/**
 * apply-netflag-groups.js —— 共享网络标识组（一个 WIRE 连通组 + 一个 netflag 符号）通用写入
 *
 * 适用：多脚同网/器件引脚与电源符号共享，需要「实线导线连成一棵树 + 只保留 1 个 Ground/Power 符号」。
 * 规范：AGENTS.md 硬约束 11/15/16/17；playbook P63/P67/P69/P70。
 *
 * 输入（--args JSON）：
 * {
 *   "pageUuid": "1ea7c759aced6d86",            // 可选；给了就必须同时给 projectId，脚本会打开并激活该页
 *   "projectId": "50890104b60a4ad58b9ec7504028c606",
 *   "grid": 5,                                 // 默认 5；符号/线段端点必须落在该网格
 *   "dryRun": false,                           // true 只读预检 + 幂等判定，不写工程
 *   "save": true,                              // 写后是否 sch_Document.save()
 *   "allowCrossing": false,                    // true 允许新线与既有线纯中段十字交叉（默认拒绝）
 *   "remove": { "wires": ["..."], "components": ["..."] },   // 可选：先删旧线/旧符号（已不存在视为已应用，不报错）
 *   "groups": [
 *     {
 *       "key": "VCC_C6",
 *       "net": "+5V",
 *       "flag": { "type": "Power", "x": 955, "y": 415, "rot": 0 },
 *       "segments": [[905,415,955,415],[955,415,980,415]]
 *     }
 *   ]
 * }
 *
 * 语义：
 *  - 一组 segments 必须构成「按共享端点连通的一棵树」，按连通顺序落盘：首段 create([seg], net)，
 *    其余段 create([seg]) 不传 net（P69：同组再次传 net 会叠加 Name → DRC ONENETNAME）；
 *  - flag 锚点必须是某段端点，且不得与任何器件/既有符号引脚坐标重合（硬约束 11）；
 *  - 新组不得与任何既有导线端点接触/重叠（避免静默并入旧组并叠加 Name）；需替换旧线时用 remove.wires；
 *  - 每组落盘后回读源数据 LINE（分支组 getAll().line 不可信，P69）：线段集合与 net 必须精确匹配，
 *    Name 属性必须恰有 1 条并隐藏（valueVisible=false）；
 *  - flag 回读：componentType=netflag、net/x/y/rotation 匹配、引脚锚点=(x,y)；
 *  - 幂等：已有「同线集合同网」WIRE 组 + 同位置同朝向 netflag → EXISTS，重跑不重复建。
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const GRID = Number.isFinite(Number(args.grid)) ? Number(args.grid) : 5;
const FLAG_TYPES = ['Power', 'Ground', 'AnalogGround', 'ProtectGround'];
const out = { tag: 'apply-netflag-groups', dryRun: !!args.dryRun, grid: GRID };
const errs = [];
const fail = (code, detail) => { errs.push({ code, detail: String(detail) }); };
const near = (a, b, tol = 0.01) => Math.abs(Number(a) - Number(b)) <= tol;
const onGrid = (v) => Math.abs(Number(v) / GRID - Math.round(Number(v) / GRID)) < 1e-6;
const ptKey = (x, y) => `${Number(x).toFixed(4)},${Number(y).toFixed(4)}`;

const canonSeg = (s) => {
  const x1 = Number(s[0]), y1 = Number(s[1]), x2 = Number(s[2]), y2 = Number(s[3]);
  const swap = (x1 > x2) || (x1 === x2 && y1 > y2);
  return swap ? [x2, y2, x1, y1] : [x1, y1, x2, y2];
};
const segKey = (s) => canonSeg(s).join(',');
const segsKey = (segs) => segs.map(segKey).sort().join('|');

function pointOnSeg(px, py, s, tol = 0.01) {
  const [x1, y1, x2, y2] = s;
  if (near(x1, x2, tol)) return near(px, x1, tol) && py >= Math.min(y1, y2) - tol && py <= Math.max(y1, y2) + tol;
  if (near(y1, y2, tol)) return near(py, y1, tol) && px >= Math.min(x1, x2) - tol && px <= Math.max(x1, x2) + tol;
  return false;
}
function endpointContact(a, b) {
  const A = [[a[0], a[1]], [a[2], a[3]]], B = [[b[0], b[1]], [b[2], b[3]]];
  for (const p of A) if (pointOnSeg(p[0], p[1], b)) return true;
  for (const p of B) if (pointOnSeg(p[0], p[1], a)) return true;
  return false;
}
function crossInner(a, b) {
  const ah = near(a[1], a[3]), av = near(a[0], a[2]);
  const bh = near(b[1], b[3]), bv = near(b[0], b[2]);
  if (ah && bv) {
    const y = a[1], x = b[0];
    return x >= Math.min(a[0], a[2]) - 0.01 && x <= Math.max(a[0], a[2]) + 0.01
      && y >= Math.min(b[1], b[3]) - 0.01 && y <= Math.max(b[1], b[3]) + 0.01;
  }
  if (av && bh) {
    const x = a[0], y = b[1];
    return y >= Math.min(a[1], a[3]) - 0.01 && y <= Math.max(a[1], a[3]) + 0.01
      && x >= Math.min(b[0], b[2]) - 0.01 && x <= Math.max(b[0], b[2]) + 0.01;
  }
  return false;
}
function chainOrder(segs) {
  const rem = segs.map((s, i) => ({ s: s.slice(), i }));
  const first = rem.shift();
  const ord = [first];
  const verts = new Set([ptKey(first.s[0], first.s[1]), ptKey(first.s[2], first.s[3])]);
  while (rem.length) {
    const idx = rem.findIndex((o) => verts.has(ptKey(o.s[0], o.s[1])) || verts.has(ptKey(o.s[2], o.s[3])));
    if (idx < 0) return null;
    const p = rem.splice(idx, 1)[0];
    ord.push(p);
    verts.add(ptKey(p.s[0], p.s[1]));
    verts.add(ptKey(p.s[2], p.s[3]));
  }
  return { ord: ord.map((o) => o.s), verts };
}

const parseSrc = (src) => {
  const recs = [];
  for (const ln of String(src || '').split(/\r?\n/)) {
    const p = ln.indexOf('||');
    if (p < 0) continue;
    try {
      const head = JSON.parse(ln.slice(0, p).trim());
      const bs = ln.slice(p + 2).trim().replace(/\|+\s*$/, '').trim();
      recs.push({ type: head.type, id: head.id, body: JSON.parse(bs) });
    } catch (e) { /* skip malformed line */ }
  }
  return recs;
};

async function readState() {
  const ws = (await eda.sch_PrimitiveWire.getAll().catch(() => [])) || [];
  const cs = (await eda.sch_PrimitiveComponent.getAll().catch(() => [])) || [];
  const attrs = (await eda.sch_PrimitiveAttribute.getAll().catch(() => [])) || [];
  const srcGroups = {};
  try {
    await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
    const src = await eda.sys_FileManager.getDocumentSource('active');
    for (const r of parseSrc(src)) {
      if (r.type === 'LINE' && r.body && r.body.lineGroup) {
        const g = String(r.body.lineGroup);
        (srcGroups[g] = srcGroups[g] || { lines: [], nets: [] }).lines.push([
          Number(r.body.startX), -Number(r.body.startY), Number(r.body.endX), -Number(r.body.endY),
        ]);
      }
      if (r.type === 'ATTR' && r.body && r.body.key === 'NET' && r.body.parentId) {
        const g = String(r.body.parentId);
        (srcGroups[g] = srcGroups[g] || { lines: [], nets: [] }).nets.push(r.body.value);
      }
    }
  } catch (e) { out.srcErr = String(e).slice(0, 200); }
  return { ws, cs, attrs, srcGroups };
}

async function collectPins(cs) {
  const pins = [];
  for (const c of cs) {
    const cid = String(c.primitiveId);
    let ps = [];
    try { ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(cid)) || []; } catch (e) {}
    for (const p of ps) {
      if (p.x === undefined || p.y === undefined) continue;
      pins.push({ comp: cid, type: c.componentType || '', pin: String(p.pinNumber), x: Number(p.x), y: Number(p.y) });
    }
  }
  return pins;
}

// ---------- 1. 参数与几何预检 ----------
const groupsIn = Array.isArray(args.groups) ? args.groups : [];
if (!groupsIn.length) fail('NEED_GROUPS', 'args.groups 为空');
const groups = [];
const seenSeg = new Map(), seenFlagPt = new Map(), seenKey = new Set();
groupsIn.forEach((g, gi) => {
  const key = String(g.key || `G${gi}`);
  if (seenKey.has(key)) fail('DUP_KEY', key);
  seenKey.add(key);
  const net = String(g.net || '');
  const f = g.flag || {};
  const type = String(f.type || '');
  const fx = Number(f.x), fy = Number(f.y), rot = Number(f.rot === undefined ? 0 : f.rot);
  const segs = (Array.isArray(g.segments) ? g.segments : []).map((s) => [Number(s[0]), Number(s[1]), Number(s[2]), Number(s[3])]);
  const gerr = [];
  if (!net) gerr.push('empty net');
  if (!FLAG_TYPES.includes(type)) gerr.push(`flag.type 必须是 ${FLAG_TYPES.join('/')}`);
  if (![0, 90, 180, 270].includes(rot)) gerr.push('flag.rot 必须是 0/90/180/270');
  if (!Number.isFinite(fx) || !Number.isFinite(fy)) gerr.push('flag x/y 非法');
  else if (!onGrid(fx) || !onGrid(fy)) gerr.push(`flag (${fx},${fy}) 不在 ${GRID} 网格`);
  if (!segs.length) gerr.push('segments 为空');
  segs.forEach((s, si) => {
    if (s.some((v) => !Number.isFinite(v))) { gerr.push(`seg#${si} 非数字`); return; }
    const horiz = near(s[1], s[3]), vert = near(s[0], s[2]);
    if (!horiz && !vert) gerr.push(`seg#${si} 斜线 ${JSON.stringify(s)}`);
    if (horiz && vert) gerr.push(`seg#${si} 零长 ${JSON.stringify(s)}`);
    if (!s.every(onGrid)) gerr.push(`seg#${si} 不在 ${GRID} 网格 ${JSON.stringify(s)}`);
    const k = segKey(s);
    if (seenSeg.has(k)) { gerr.push(`seg#${si} 与其他段重复 ${k} (${seenSeg.get(k)} / ${key})`); }
    else seenSeg.set(k, key);
  });
  const chain = segs.length ? chainOrder(segs) : null;
  if (!chain) gerr.push('segments 不能按共享端点连成一棵树（T 接处请先把段拆到端点）');
  if (chain && Number.isFinite(fx) && Number.isFinite(fy) && !chain.verts.has(ptKey(fx, fy))) {
    gerr.push(`flag 锚点 (${fx},${fy}) 不是任何线段端点`);
  }
  const fk = `${type}:${fx},${fy},${rot}`;
  if (seenFlagPt.has(fk)) gerr.push(`flag 与 ${seenFlagPt.get(fk)} 同位置同朝向`);
  else seenFlagPt.set(fk, key);
  if (gerr.length) fail('BAD_GROUP', `${key}: ${gerr.join('; ')}`);
  groups.push({ key, net, flag: { type, x: fx, y: fy, rot }, segs, order: chain ? chain.ord : segs });
});

// ---------- 2. 激活目标页（可选） ----------
async function activateTarget() {
  if (!args.pageUuid) return true;
  if (!args.projectId) { fail('NEED_PROJECT_ID', '给了 pageUuid 必须同时给 projectId'); return false; }
  const TAB = String(args.pageUuid) + '@' + String(args.projectId);
  await eda.dmt_EditorControl.openDocument(args.pageUuid).catch(() => null);
  await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch(() => null);
  out.act = await eda.dmt_EditorControl.activateDocument(TAB).catch((e) => 'ERR ' + String(e).slice(0, 80));
  await sleep(1000);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo().catch(() => null);
  out.page = cur && cur.name; out.pageUuid = cur && cur.uuid;
  if (!cur || cur.uuid !== args.pageUuid) {
    fail('NOT_ACTIVE_PAGE', JSON.stringify(cur && { uuid: cur.uuid, name: cur.name }));
    return false;
  }
  return true;
}

const rmW = args.remove && Array.isArray(args.remove.wires) ? args.remove.wires.map(String) : [];
const rmC = args.remove && Array.isArray(args.remove.components) ? args.remove.components.map(String) : [];

function filterState(st) {
  const wSet = new Set(rmW), cSet = new Set(rmC);
  const srcGroups = {};
  for (const [id, g] of Object.entries(st.srcGroups)) if (!wSet.has(id)) srcGroups[id] = g;
  return {
    ws: st.ws.filter((w) => !wSet.has(String(w.primitiveId))),
    cs: st.cs.filter((c) => !cSet.has(String(c.primitiveId))),
    attrs: st.attrs,
    srcGroups,
  };
}

async function classify(st) {
  const pins = await collectPins(st.cs);
  const plans = [];
  for (const g of groups) {
    let matchGroup = null;
    const conflicts = [], touches = [];
    for (const [gid, sg] of Object.entries(st.srcGroups)) {
      if (!sg.lines || !sg.lines.length) continue;
      if (segsKey(sg.lines) === segsKey(g.segs)) {
        if (sg.nets.length === 1 && sg.nets[0] === g.net) matchGroup = { id: gid, nets: sg.nets, lines: sg.lines };
        else conflicts.push({ id: gid, nets: sg.nets });
        continue;
      }
      let hit = false;
      for (const a of g.segs) {
        for (const b of sg.lines) {
          if (endpointContact(a, b) || (!args.allowCrossing && crossInner(a, b))) { hit = true; break; }
        }
        if (hit) break;
      }
      if (hit) touches.push({ id: gid, nets: sg.nets });
    }
    if (conflicts.length) fail('WIRE_GROUP_NET_MISMATCH', `${g.key} 同几何既有组网名不符 ` + JSON.stringify(conflicts));
    if (!matchGroup && touches.length) fail('TOUCHES_EXISTING_WIRE', `${g.key} 与既有导线接触/交叉 ` + JSON.stringify(touches));
    let flagMatch = null;
    for (const c of st.cs) {
      if (c.componentType !== 'netflag') continue;
      if (String(c.net || '') === g.net && near(c.x, g.flag.x) && near(c.y, g.flag.y) && Number(c.rotation === undefined ? 0 : c.rotation) === g.flag.rot) {
        flagMatch = c; break;
      }
    }
    const flagId = flagMatch ? String(flagMatch.primitiveId) : null;
    const pinHits = pins.filter((p) => near(p.x, g.flag.x) && near(p.y, g.flag.y) && !(flagId && p.comp === flagId));
    if (pinHits.length) fail('FLAG_PIN_COINCIDES', `${g.key} 符号锚点与引脚重合 ` + JSON.stringify(pinHits));
    plans.push({
      key: g.key, net: g.net, flag: { type: g.flag.type, x: g.flag.x, y: g.flag.y, rot: g.flag.rot },
      segs: g.segs, order: g.order,
      existingGroupId: matchGroup ? matchGroup.id : null,
      existingFlagId: flagId,
      willCreateWire: !matchGroup,
      willCreateFlag: !flagMatch,
      groupId: matchGroup ? matchGroup.id : null,
      flagId,
    });
  }
  return plans;
}

let st0 = null, drcBefore = null;
try {
  if (await activateTarget()) {
    await sleep(400);
    try {
      const d0 = await eda.sch_Drc.check(true, false, true);
      drcBefore = Array.isArray(d0) ? d0.length : null;
    } catch (e) { out.drcBeforeErr = String(e).slice(0, 120); }
    st0 = await readState();
    out.before = { wires: st0.ws.length, comps: st0.cs.length };
    const wIds = new Set(st0.ws.map((w) => String(w.primitiveId)));
    const cIds = new Set(st0.cs.map((c) => String(c.primitiveId)));
    out.removeCheck = {
      wiresMissing: rmW.filter((id) => !wIds.has(id)),
      compsMissing: rmC.filter((id) => !cIds.has(id)),
    };
    if (!errs.length) {
      const plan0 = await classify(filterState(st0));
      if (!errs.length && out.dryRun) {
        out.groups = plan0.map((p) => ({
          key: p.key, net: p.net, flag: p.flag, segCount: p.segs.length,
          action: p.willCreateWire ? (p.willCreateFlag ? 'CREATE_GROUP' : 'CREATE_WIRE') : (p.willCreateFlag ? 'CREATE_FLAG' : 'EXISTS'),
          existingGroupId: p.existingGroupId, existingFlagId: p.existingFlagId,
        }));
        out.summary = {
          groups: plan0.length,
          exists: plan0.filter((p) => !p.willCreateWire && !p.willCreateFlag).length,
          createWire: plan0.filter((p) => p.willCreateWire).length,
          createFlag: plan0.filter((p) => p.willCreateFlag).length,
        };
        out.drcBefore = drcBefore;
        out.ok = errs.length === 0;
        out.errors = errs;
        out.err = errs.length ? `${errs[0].code} ${errs[0].detail}` : null;
        return out;
      }
      if (!errs.length) {
        // 写入分支
        out.removed = { wires: rmW, components: rmC, missing: out.removeCheck };
        if (rmW.length) {
          try { out.removed.wiresRet = await eda.sch_PrimitiveWire.delete(rmW); } catch (e) { fail('REMOVE_WIRE_ERROR', String(e).slice(0, 200)); }
          await sleep(1200);
        }
        if (rmC.length) {
          try { out.removed.compsRet = await eda.sch_PrimitiveComponent.delete(rmC); } catch (e) { fail('REMOVE_COMP_ERROR', String(e).slice(0, 200)); }
          await sleep(1200);
        }
        const st1 = (rmW.length || rmC.length) ? await readState() : st0;
        const plan = await classify(st1);
        if (!errs.length) {
          // 建导线：首段带 net，后续段不传 net
          for (const p of plan) {
            if (!p.willCreateWire) continue;
            const ids = [];
            for (let i = 0; i < p.order.length; i++) {
              const seg = p.order[i];
              let r = null, e = null;
              try {
                r = i === 0 ? await eda.sch_PrimitiveWire.create([seg], p.net) : await eda.sch_PrimitiveWire.create([seg]);
              } catch (err) { e = String(err).slice(0, 160); }
              const id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null;
              ids.push(id);
              if (e || !id) fail('CREATE_WIRE_FAILED', `${p.key}#${i} ${e || 'no id'} ret=${JSON.stringify(r).slice(0, 120)}`);
              await sleep(350);
            }
            p.createdIds = ids;
            p.groupId = ids[0] || null;
            if (ids.some((id) => id && id !== p.groupId)) fail('SPLIT_WIRE_GROUP', `${p.key} ids=${JSON.stringify(ids)}`);
          }
          await sleep(1200);
          // 建符号
          for (const p of plan) {
            if (!p.willCreateFlag) continue;
            let r = null, e = null;
            try {
              r = await eda.sch_PrimitiveComponent.createNetFlag(p.flag.type, p.net, p.flag.x, p.flag.y, p.flag.rot, false);
            } catch (err) { e = String(err).slice(0, 160); }
            const id = r && r.primitiveId ? String(r.primitiveId) : null;
            p.flagId = id;
            if (e || !id) fail('CREATE_FLAG_FAILED', `${p.key} ${e || 'no id'} ret=${JSON.stringify(r).slice(0, 140)}`);
            await sleep(300);
          }
          await sleep(1500);

          // 回读校验（源 LINE / flag 引脚 / Name 属性）
          const st2 = await readState();
          for (const p of plan) {
            const sg = st2.srcGroups[p.groupId] || { lines: [], nets: [] };
            p.srcLines = sg.lines; p.srcNets = sg.nets;
            p.wireOk = !!p.groupId && sg.lines.length > 0 && segsKey(sg.lines) === segsKey(p.segs)
              && sg.nets.length === 1 && sg.nets[0] === p.net;
            if (!p.wireOk) fail('WIRE_VERIFY_FAILED', `${p.key} group=${p.groupId} nets=${JSON.stringify(sg.nets)} lines=${JSON.stringify(sg.lines)}`);
            const fc = st2.cs.find((c) => String(c.primitiveId) === p.flagId);
            let fpins = [];
            if (fc) { try { fpins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(p.flagId)) || []; } catch (e) {} }
            p.flagPinOk = !!fc && fc.componentType === 'netflag' && String(fc.net) === p.net
              && near(fc.x, p.flag.x) && near(fc.y, p.flag.y)
              && Number(fc.rotation === undefined ? 0 : fc.rotation) === p.flag.rot
              && fpins.length === 1 && near(fpins[0].x, p.flag.x) && near(fpins[0].y, p.flag.y);
            p.flagPin = fpins[0] ? { x: fpins[0].x, y: fpins[0].y, len: fpins[0].pinLength, rot: fpins[0].rotation } : null;
            p.flagId = fc ? String(fc.primitiveId) : p.flagId;
            if (!p.flagPinOk) fail('FLAG_VERIFY_FAILED', `${p.key} id=${p.flagId} comp=${JSON.stringify(fc && { type: fc.componentType, net: fc.net, x: fc.x, y: fc.y, rot: fc.rotation })}`);
          }
          // 隐藏每组自动 Name（恰 1 条）
          for (const p of plan) {
            const names = st2.attrs.filter((a) => String(a.parentPrimitiveId) === p.groupId && a.key === 'Name');
            if (names.length !== 1) fail('NAME_ATTR_COUNT', `${p.key} group=${p.groupId} count=${names.length} values=${JSON.stringify(names.map((a) => a.value))}`);
            for (const a of names) {
              if (a.valueVisible === false) continue;
              try { await eda.sch_PrimitiveAttribute.modify(a.primitiveId, { valueVisible: false }); }
              catch (e) { fail('HIDE_NAME_FAILED', `${p.key} ${String(e).slice(0, 120)}`); }
              await sleep(180);
            }
          }
          await sleep(1000);
          const st3 = await readState();
          for (const p of plan) {
            const names = st3.attrs.filter((a) => String(a.parentPrimitiveId) === p.groupId && a.key === 'Name');
            p.nameAttrs = names.map((a) => ({ id: a.primitiveId, value: a.value, vis: a.valueVisible, x: a.x, y: a.y }));
            if (names.some((a) => a.valueVisible !== false)) fail('NAME_NOT_HIDDEN', `${p.key} group=${p.groupId}`);
          }
          try {
            const dr = await eda.sch_Drc.check(true, false, true);
            if (Array.isArray(dr)) {
              out.drcN = dr.length;
              out.drc = dr.slice(0, 20).map((e) => ({ type: e.type, rule: e.rule, net: e.net }));
              if (drcBefore !== null && dr.length > drcBefore) fail('DRC_INCREASED', `${drcBefore} -> ${dr.length}`);
            }
          } catch (e) { out.drcErr = String(e).slice(0, 150); }
          if (args.save !== false) {
            out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 120));
            await sleep(800);
          }
          const st4 = await readState();
          out.after = { wires: st4.ws.length, comps: st4.cs.length };
          out.groups = plan.map((p) => ({
            key: p.key, net: p.net, flag: p.flag, groupId: p.groupId, flagId: p.flagId,
            segCount: p.segs.length,
            action: p.willCreateWire ? (p.willCreateFlag ? 'CREATED_GROUP' : 'CREATED_WIRE') : (p.willCreateFlag ? 'CREATED_FLAG' : 'EXISTS'),
            wireOk: p.wireOk, flagPinOk: p.flagPinOk, flagPin: p.flagPin || null,
            srcNets: p.srcNets || null, nameAttrs: p.nameAttrs || [],
          }));
        }
      }
    }
  }
} catch (e) { fail('FATAL', String((e && e.stack) || e).slice(0, 600)); }
out.drcBefore = drcBefore;
out.errors = errs;
out.ok = errs.length === 0;
out.err = errs.length ? `${errs[0].code} ${errs[0].detail}` : null;
return out;
