/**
 * cluster-apply.src.js — lceda-cluster-spec-v1 通用簇级 apply 模板（T5，2026-12-20）
 *
 * 本文件是通用 runtime（不针对具体簇）。scripts/design/cluster_generator.py 会把下面
 * `const SPEC = <占位符>;` 里的占位符替换成具体簇 JSON，并把 preflight 内联指令改写成
 * 相对输出文件路径可解析的 include 路径。请勿手工执行模板本身（SPEC 为 null 时直接返回 BAD_SPEC）。
 *
 * 生成的 apply 脚本行为（AGENTS 硬约束 15/16/19/20）：
 *   1. 解析 projectId/pageUuid：有 pageUuid 时 openDocument → waitForDocumentReady →
 *      activateDocument → 校验当前活动页 uuid/pageName；无 pageUuid 时要求当前活动页 pageName 匹配。
 *   2. 读 live components/wires/attrs + getDocumentSource 的源 LINE/NET 组（几何以源 LINE 为准）。
 *   3. 若本簇 ref 已存在：进入 KEEP 只读校验（位置/旋转/LCSC、源 LINE 组、Name 可见性/位置、netflag、DRC），
 *      不创建、不修改、不 save；只存在部分 ref 时记 PARTIAL_EXISTING_REFS 并返回。
 *   4. 否则 CREATE：静态 preflight（5 栅格、组连通树/正交/无重复段、计划内组间冲突、与既有源 LINE 冲突、
 *      引脚/标签重合、netflag 类型/锚点/不压引脚/本体背向来线、单脚—单 flag 直连、朝向与电容极性、
 *      同器件两脚直连段、内部短接 canonical + ncPins、框内边界）→ errors 非空直接返回，不写不 save。
 *   5. 先解析全部 LCSC 器件（dev 为 null 立即中止，不创建任何器件）→ 逐个 add → 回读 id/位置/引脚并
 *      对照生成器写入的 worldPins（= 器件锚点 + R_ccw(rotation)·未旋转符号引脚偏移）；不一致则中止（不建线、不建 flag、不 save）。
 *   5a. 字号归一（L-079）：器件创建回读后，把本簇器件 Designator/Name 属性上继承自符号库的显式 fontSize
 *      （如 C2922480 的 6.75）用 sch_PrimitiveAttribute.modify(id,{fontSize:null}) 还原为默认继承，等待后回读
 *      assertDefaultFont（fontSize 必须为 null）；失败则中止（不建线、不建 flag、不 save）。
 *   5b. 有 ncPins 时，在引脚校验通过后逐个调用 eda.sch_SourcePin.setNoConnect({
 *      projectId, schematicName, pageName, primitiveId: 器件 id, pinId: 引脚 primitiveId, noConnect: true })；
 *      实测 pin.primitiveId 已是 "<compId>-<pinSuffix>" 全串（与 set-nc.js / DRC 的 primitives[].primitiveId 同格式），
 *      若只拿到后缀则补 "<compId>-"；拿不到时回退 sch_SourcePin.getGeometry。等待后回读 noConnected：
 *      false/缺失 → NC_READBACK_MISMATCH；pin 对象两种字段都没有 → warning NC_READBACK_UNAVAILABLE（仅依赖返回值 ok）。
 *      NC 脚不建网、不连线、不计入 nets。
 *   6. 每组导线只调用一次 eda.sch_PrimitiveWire.create(完整 segments 数组, net)；
 *      每个 netflag 调用一次 eda.sch_PrimitiveComponent.createNetFlag(type, net, x, y, rot, false)。
 *   7. 导线自动 Name：有 label 的组按 labels 的 {x,y,rot} 用 Attribute.modify 显示并挪位，其余隐藏；
 *      netflag 的 Name 按 showName 显式显示/隐藏（Ground 默认隐藏，由生成器写入显式布尔）。
 *   8. 回读 Name → save() → 等待 → 回读 source LINE 段数/网名、Name 数量与可见性、netflag 位置/引脚、
 *      器件回读、NC 脚 noConnected、DRC（与写前对比，新增 DRC 记 DRC_NEW）→ 返回结构化结果 out。
 *
 * 返回结果：{ ok, mode:'CREATE'|'KEEP'|'PREFLIGHT_FAILED', aborted, saved, errors[], warnings[],
 *   cluster, page, before, existing, created, nameOps, flagNameOps, ncOps, ncReadback, fontOps, fontReadback,
 *   readback{components,groups,flags,labels,ncPins,fonts},
 *   keep?, preflight, drc, steps, totalMs }。errors[] 非空即未通过；ok:true 仅当 CREATE 已 save 且回读一致，
 *   或 KEEP 校验全部通过。
 */
// @@include ../lib/preflight.js

const SPEC = /*__CLUSTER_SPEC__*/null;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const t0 = Date.now();
const out = {
  kind: 'cluster-apply',
  generator: 'scripts/design/cluster_generator.py',
  schema: SPEC ? SPEC.schema : null,
  cluster: SPEC ? { id: SPEC.id, name: SPEC.name } : null,
  mode: 'PREFLIGHT',
  aborted: false,
  saved: false,
  errors: [],
  warnings: [],
  steps: [],
};
const mark = (k, extra) => out.steps.push({ k, ms: Date.now() - t0, ...(extra || {}) });

if (!SPEC || SPEC.schema !== 'lceda-cluster-spec-v1') {
  out.errors.push({ rule: 'BAD_SPEC', msg: 'embedded SPEC missing or schema != lceda-cluster-spec-v1' });
  out.ok = false;
  out.totalMs = Date.now() - t0;
  return out;
}

const pf = __lcedaPreflight.createPreflight();
out.errors = pf.errors;
out.warnings = pf.warnings;

const num = (v) => Number(v);
const near = (a, b) => Math.abs(Number(a) - Number(b)) < 0.01;
const normRot = (r) => ((Number(r || 0) % 360) + 360) % 360;

const val = (obj, key, getter) => {
  try { if (obj && obj[key] !== undefined && obj[key] !== null) return obj[key]; } catch (e) {}
  try { if (obj && typeof obj[getter] === 'function') return obj[getter](); } catch (e) {}
  return null;
};
const compId = (c) => { const v = val(c, 'primitiveId', 'getState_PrimitiveId'); return v == null ? '' : String(v); };
const compDes = (c) => {
  let d = null;
  try { if (c && typeof c.getState_Designator === 'function') d = c.getState_Designator(); } catch (e) {}
  if (d == null || d === '') { try { d = c && c.designator; } catch (e) {} }
  return d == null || d === '' ? null : String(d);
};
const compType = (c) => { const v = val(c, 'componentType', 'getState_ComponentType'); return v == null ? '' : String(v); };
const compNet = (c) => { const v = val(c, 'net', 'getState_Net'); return v == null ? '' : String(v); };
const compX = (c) => num(val(c, 'x', 'getState_X'));
const compY = (c) => num(val(c, 'y', 'getState_Y'));
const compRot = (c) => normRot(val(c, 'rotation', 'getState_Rotation'));

const attrId = (a) => { const v = val(a, 'primitiveId', 'getState_PrimitiveId'); return v == null ? '' : String(v); };
const attrKey = (a) => { const v = val(a, 'key', 'getState_Key'); return v == null ? '' : String(v); };
const attrParent = (a) => { const v = val(a, 'parentPrimitiveId', 'getState_ParentPrimitiveId'); return v == null ? '' : String(v); };
const attrVal = (a) => { const v = val(a, 'value', 'getState_Value'); return v == null ? '' : String(v); };
const attrVis = (a) => { const v = val(a, 'valueVisible', 'getState_ValueVisible'); return v === undefined ? null : v; };
const attrX = (a) => num(val(a, 'x', 'getState_X'));
const attrY = (a) => num(val(a, 'y', 'getState_Y'));
const attrRot = (a) => normRot(val(a, 'rotation', 'getState_Rotation'));
const attrFont = (a) => { const v = val(a, 'fontSize', 'getState_FontSize'); return v === null || v === undefined ? null : Number(v); };
const FONT_KEYS = ['Designator', 'Name'];
const isFontAttr = (a) => FONT_KEYS.indexOf(attrKey(a)) >= 0;
const namesFor = (st, parentId) => (st.attrs || []).filter((a) => attrParent(a) === parentId && attrKey(a) === 'Name');
const nameRec = (a) => ({ id: attrId(a), value: attrVal(a), vis: attrVis(a), x: attrX(a), y: attrY(a), rot: attrRot(a) });
const expectedWireName = (g, lab, names) => {
  if (!names || names.length !== 1 || names[0].value !== g.net) return false;
  if (lab) return names[0].vis !== false && near(names[0].x, lab.x) && near(names[0].y, lab.y) && names[0].rot === normRot(lab.rot);
  if (g.showName === true) return names[0].vis !== false;
  return names[0].vis === false;
};

const parseSrc = (src) => {
  const recs = [];
  for (const ln of String(src || '').split(/\r?\n/)) {
    const p = ln.indexOf('||');
    if (p < 0) continue;
    try {
      const head = JSON.parse(ln.slice(0, p).trim());
      const bs = ln.slice(p + 2).trim().replace(/\|+\s*$/, '').trim();
      recs.push({ type: head.type, id: head.id, body: JSON.parse(bs) });
    } catch (e) { /* blank LINE shells etc. */ }
  }
  return recs;
};
const canon = (s) => {
  const x1 = num(s[0]), y1 = num(s[1]), x2 = num(s[2]), y2 = num(s[3]);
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
  let src = '';
  try { src = await eda.sys_FileManager.getDocumentSource('active'); } catch (e) { src = ''; }
  const srcGroups = {};
  for (const r of parseSrc(src)) {
    if (r.type === 'LINE' && r.body && r.body.lineGroup) {
      const g = String(r.body.lineGroup);
      (srcGroups[g] = srcGroups[g] || { lines: [], nets: [] }).lines.push([
        num(r.body.startX), -num(r.body.startY), num(r.body.endX), -num(r.body.endY),
      ]);
    }
    if (r.type === 'ATTR' && r.body && r.body.key === 'NET' && r.body.parentId) {
      const g = String(r.body.parentId);
      (srcGroups[g] = srcGroups[g] || { lines: [], nets: [] }).nets.push(String(r.body.value));
    }
  }
  return { ws, cs, attrs, srcGroups };
}

const pinRawId = (p) => { const v = val(p, 'primitiveId', 'getState_PrimitiveId'); return v == null ? '' : String(v); };
const pinNcState = (p) => {
  const v = val(p, 'noConnected', 'getState_NoConnected');
  return v === true ? true : (v === false ? false : null);
};
// Real EDA getAllPinsByPrimitiveId() returns pin.primitiveId already as "<compId>-<pinSuffix>" (e.g. "280e05fd932d6c8c-e3"),
// the same full string that set-nc.js feeds to setNoConnect as pinId. Be tolerant if only the suffix is exposed.
const pinIdFor = (componentId, pin) => {
  const raw = pinRawId(pin);
  if (!raw) return null;
  return raw.indexOf(componentId + '-') === 0 ? raw : (componentId + '-' + raw);
};
const splitPinRef = (s) => {
  const k = String(s == null ? '' : s);
  const i = k.indexOf('.');
  return i < 0 ? [k, ''] : [k.slice(0, i), k.slice(i + 1)];
};

async function readPins(componentId) {
  const ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(componentId)) || [];
  return ps.map((p) => ({
    n: String(p.pinNumber ?? p.number ?? p.n ?? ''),
    x: num(p.x),
    y: num(p.y),
    primitiveId: pinRawId(p),
    nc: pinNcState(p),
  }));
}

const drcSig = (d) => JSON.stringify({
  type: d && d.type,
  rule: d && d.rule,
  net: d && d.net,
  primitives: (d && d.raw && d.raw.primitives) || (d && d.primitives) || null,
});
const drcItems = (arr) => arr.map((d) => ({
  type: d && d.type,
  rule: d && d.rule,
  net: d && d.net,
  primitives: (d && d.raw && d.raw.primitives) || (d && d.primitives) || null,
}));
async function runDrc() {
  try {
    const r = await eda.sch_Drc.check(true, false, true);
    if (Array.isArray(r)) return { ok: true, items: r };
    return { ok: false, items: [], raw: String(r).slice(0, 200) };
  } catch (e) {
    return { ok: false, items: [], raw: String((e && e.message) || e).slice(0, 200) };
  }
}

function finish() {
  out.preflight = pf.summary();
  out.errors = pf.errors;
  out.warnings = pf.warnings;
  if (out.mode === 'KEEP') out.ok = out.keepVerified === true && pf.errors.length === 0;
  else if (out.mode === 'CREATE') out.ok = out.saved === true && out.aborted !== true && pf.errors.length === 0;
  else out.ok = false;
  out.totalMs = Date.now() - t0;
  return out;
}

try {
  // ---------- 0. projectId / page activation ----------
  let pid = SPEC.projectId ? String(SPEC.projectId) : null;
  let projectInfo = null;
  try { projectInfo = await eda.dmt_Project.getCurrentProjectInfo(); } catch (e) { projectInfo = null; }
  const curPid = projectInfo && projectInfo.uuid ? String(projectInfo.uuid) : null;
  if (!pid) pid = curPid;
  if (SPEC.projectId && curPid && curPid !== String(SPEC.projectId)) {
    pf.err('PROJECT_MISMATCH', `spec.projectId ${SPEC.projectId} != current project ${curPid}`);
  }
  if (!pid) pf.err('PROJECT_ID_UNRESOLVED', 'spec.projectId missing and getCurrentProjectInfo().uuid unavailable');
  out.projectId = pid;
  if (pf.errors.length) { out.mode = 'PREFLIGHT_FAILED'; return finish(); }

  let pageUuid = SPEC.pageUuid ? String(SPEC.pageUuid) : null;
  let pageName = SPEC.pageName ? String(SPEC.pageName) : null;
  if (pageUuid) {
    const tab = pageUuid + '@' + pid;
    let openRet = null, ready = null, actRet = null;
    try { openRet = await eda.dmt_EditorControl.openDocument(pageUuid); } catch (e) { pf.warn('OPEN_DOC_THROW', String((e && e.message) || e).slice(0, 160)); }
    try { ready = await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000); } catch (e) { pf.warn('WAIT_READY_THROW', String((e && e.message) || e).slice(0, 160)); }
    if (ready === false && typeof openRet === 'string' && openRet && openRet !== tab) {
      try { ready = await eda.dmt_EditorControl.waitForDocumentReady(openRet, 20000); } catch (e) { /* keep false */ }
    }
    if (ready === false) pf.err('DOCUMENT_NOT_READY', `waitForDocumentReady(${tab}) returned false`);
    try { actRet = await eda.dmt_EditorControl.activateDocument(tab); } catch (e) { pf.warn('ACTIVATE_THROW', String((e && e.message) || e).slice(0, 160)); }
    await sleep(900);
    const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo().catch(() => null);
    out.page = cur ? { uuid: cur.uuid, name: cur.name } : null;
    out.activation = { tab, open: openRet, ready, activate: actRet };
    if (!cur) pf.err('NO_ACTIVE_PAGE', 'getCurrentSchematicPageInfo() returned empty after activation');
    else {
      if (String(cur.uuid) !== pageUuid) pf.err('NOT_ACTIVE_PAGE', `active page uuid ${cur.uuid} != spec.pageUuid ${pageUuid}`, out.page);
      if (pageName && String(cur.name) !== pageName) pf.err('PAGE_NAME_MISMATCH', `active page name ${cur.name} != spec.pageName ${pageName}`);
    }
  } else {
    const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo().catch(() => null);
    out.page = cur ? { uuid: cur.uuid, name: cur.name } : null;
    if (!cur) pf.err('NO_ACTIVE_PAGE', 'spec has no pageUuid and getCurrentSchematicPageInfo() is empty');
    else if (!pageName) pf.err('MISSING_PAGE', 'spec needs pageUuid or pageName');
    else if (String(cur.name) !== pageName) pf.err('NOT_ACTIVE_PAGE', `spec has no pageUuid; active page is "${cur.name}", expected pageName "${pageName}" — activate/open the target page first or add pageUuid`);
    pageUuid = cur && cur.uuid ? String(cur.uuid) : null;
  }
  if (!pageName) pageName = out.page && out.page.name ? String(out.page.name) : null;
  if (!pageName) pf.err('PAGE_NAME_UNRESOLVED', 'cannot resolve pageName for sch_SourcePrimitiveComponent.add');
  out.page = { ...(out.page || {}), projectId: pid, uuid: pageUuid, pageName };
  if (pf.errors.length) { out.mode = 'PREFLIGHT_FAILED'; return finish(); }

  // ---------- 1. read current state ----------
  const st0 = await readState();
  const existingDesignators = {};
  for (const c of st0.cs) {
    if (compType(c) === 'netflag') continue;
    const des = compDes(c);
    if (des) (existingDesignators[des] = existingDesignators[des] || []).push(c);
  }
  const specRefs = SPEC.components.map((c) => String(c.ref));
  const existingRefs = specRefs.filter((r) => Array.isArray(existingDesignators[r]) && existingDesignators[r].length > 0);
  out.before = { components: st0.cs.length, wires: st0.ws.length, attrs: st0.attrs.length };
  out.existing = { refs: existingRefs, count: existingRefs.length, total: specRefs.length };

  const drcBeforeRun = await runDrc();
  out.drcBefore = drcBeforeRun.ok ? drcBeforeRun.items.length : null;
  const beforeSigs = new Set(drcBeforeRun.ok ? drcBeforeRun.items.map(drcSig) : []);

  const labelByWire = {};
  for (const l of (SPEC.labels || [])) if (l.wire) labelByWire[l.wire] = l;

  // ---------- 2. static preflight (pure plan; runs for both KEEP and CREATE) ----------
  const plannedPins = [];
  for (const c of SPEC.components) for (const p of (c.worldPins || [])) plannedPins.push({ x: p.x, y: p.y, label: `${c.ref}.${p.n}` });
  const plannedLabels = (SPEC.labels || []).map((l) => ({ x: l.x, y: l.y, net: l.net, text: l.net, wire: l.wire }));
  const wireEndpoints = SPEC.wires.flatMap((g) => g.segments.flatMap((s) => [{ x: s[0], y: s[1] }, { x: s[2], y: s[3] }]));
  // preflight 的组结构字段名是 segs（schema 的 wires[].segments 在这里做一次适配）
  const pfGroups = SPEC.wires.map((g) => ({ key: g.key, net: g.net, segs: g.segments, note: g.note }));
  const netsDetailed = Object.keys(SPEC.netMembers || {}).map((nm) => ({ name: nm, members: SPEC.netMembers[nm] || [] }));
  const netTypes = SPEC.netTypes || {};
  const groundNets = [...new Set([
    ...(SPEC.flags || []).filter((f) => f && f.type !== 'Power').map((f) => f.net),
    ...Object.keys(netTypes).filter((nm) => ['ground', 'gnd', 'earth', 'power_ground'].indexOf(String(netTypes[nm]).toLowerCase()) >= 0),
  ])];
  const ncList = Array.isArray(SPEC.ncPins) ? SPEC.ncPins : [];
  const allPlannedPoints = [
    ...SPEC.components.map((c) => ({ x: c.x, y: c.y, label: c.ref })),
    ...plannedPins,
    ...wireEndpoints,
    ...SPEC.flags.map((f) => ({ x: f.x, y: f.y, label: f.key })),
    ...plannedLabels,
  ];
  pf.assertGridPoints(allPlannedPoints, 'planned');
  pf.assertWireGroups(pfGroups);
  for (const g of pfGroups) {
    const others = pfGroups.filter((o) => o.key !== g.key).flatMap((o) => o.segs);
    pf.assertWireConflicts([g], others);
  }
  pf.assertOrientations(SPEC.components.map((c) => ({ des: c.ref, rot: c.rotation, kind: c.kind })));
  pf.assertSameComponentPinSegments(pfGroups, SPEC.components);
  pf.assertCapPolarity(SPEC.components, netsDetailed, groundNets);
  pf.assertNcPins(SPEC.components, netsDetailed, ncList, pfGroups);
  pf.assertInternalShortPins(SPEC.components, netsDetailed, ncList, pfGroups);
  pf.assertFlagStubs(SPEC.flags, pfGroups, SPEC.components);
  pf.assertCoincidence(plannedPins, []);
  pf.assertLabels(plannedLabels);
  pf.assertLabelClearance(plannedLabels, SPEC.components);
  pf.assertCapGroundRow(SPEC.flags, pfGroups, SPEC.components);
  pf.assertDecouplingCapSide(SPEC.components, netsDetailed, SPEC.flags);
  pf.assertInternalShortRepresentative(SPEC.components, netsDetailed);
  pf.assertSwitchNetStyle(pfGroups, plannedLabels, SPEC.components, netsDetailed);
  pf.assertSymbols(SPEC.flags, wireEndpoints, plannedPins, pfGroups);
  pf.assertInsideBox(allPlannedPoints, SPEC.box, SPEC.margin, SPEC.id);
  {
    const pk = new Set(plannedPins.map((p) => `${p.x},${p.y}`));
    for (const l of plannedLabels) if (pk.has(`${l.x},${l.y}`)) pf.err('LABEL_PIN_COINCIDENT', `label ${l.net} @(${l.x},${l.y}) coincides with a component pin`);
  }
  out.preflight = pf.summary();
  mark('preflightStatic', { errors: pf.errors.length });
  if (pf.errors.length) { out.mode = 'PREFLIGHT_FAILED'; return finish(); }

  // ---------- 3. KEEP: cluster refs already exist -> read-only verification, never duplicate ----------
  if (existingRefs.length > 0) {
    out.mode = 'KEEP';
    out.created = { components: [], wires: [], flags: [] };
    if (existingRefs.length < specRefs.length) {
      pf.err('PARTIAL_EXISTING_REFS', `only ${existingRefs.length}/${specRefs.length} cluster refs already exist (${existingRefs.join(',')}); refusing to create duplicates — resolve the partial cluster manually`);
    }
    const keepComponents = [];
    for (const c of SPEC.components) {
      const live = existingDesignators[c.ref] || [];
      if (live.length === 0) { keepComponents.push({ ref: c.ref, present: false }); continue; }
      const lc = live[0];
      const cid = compId(lc);
      const posOk = near(compX(lc), c.x) && near(compY(lc), c.y) && compRot(lc) === normRot(c.rotation);
      let lcscLive = null;
      for (const a of st0.attrs) {
        if (attrParent(a) !== cid) continue;
        if (attrKey(a) === 'Supplier Part' || attrKey(a) === 'SupplierPart' || attrKey(a) === 'LCSC Part') { lcscLive = attrVal(a); break; }
      }
      const lcscOk = lcscLive == null || lcscLive === '' ? null : (lcscLive === String(c.lcsc));
      if (!posOk) pf.err('EXISTING_COMPONENT_MISMATCH', `existing ${c.ref} at (${compX(lc)},${compY(lc)}) rot ${compRot(lc)} != spec (${c.x},${c.y}) rot ${normRot(c.rotation)}`);
      if (lcscOk === false) pf.err('EXISTING_COMPONENT_LCSC_MISMATCH', `existing ${c.ref} Supplier Part ${lcscLive} != spec ${c.lcsc}`);
      if (live.length > 1) pf.err('DUPLICATE_EXISTING_REF', `${live.length} existing components use designator ${c.ref}`);
      keepComponents.push({ ref: c.ref, present: true, id: cid, x: compX(lc), y: compY(lc), rot: compRot(lc), posOk, lcsc: lcscLive, lcscOk, duplicateCount: live.length });
    }
    out.keep = { components: keepComponents, wires: [], flags: [], labels: [], ncPins: [], fonts: [] };
    {
      const keepIds = new Set(keepComponents.filter((c) => c.present && c.id).map((c) => String(c.id)));
      const keepFontAttrs = st0.attrs.filter((a) => keepIds.has(String(attrParent(a))) && isFontAttr(a));
      pf.assertDefaultFont(keepFontAttrs, { scope: 'KEEP' });
      out.keep.fonts = keepFontAttrs.map((a) => ({ attrId: attrId(a), parent: attrParent(a), key: attrKey(a), value: attrVal(a), fontSize: attrFont(a), ok: attrFont(a) === null }));
    }

    const srcEntries = Object.entries(st0.srcGroups);
    for (const g of SPEC.wires) {
      const matches = srcEntries.filter(([, sg]) => sg.lines.length === g.segments.length && segsKey(sg.lines) === segsKey(g.segments) && sg.nets.length === 1 && sg.nets[0] === g.net);
      const ok = matches.length === 1;
      const wid = ok ? matches[0][0] : null;
      const names = wid ? namesFor(st0, wid).map(nameRec) : [];
      const lab = labelByWire[g.key] || null;
      const nameOk = expectedWireName(g, lab, names);
      if (!ok) pf.err('KEEP_WIRE_MISMATCH', `KEEP: wire group ${g.key} (${g.net}) not found exactly once in existing source LINE groups (found ${matches.length})`);
      if (ok && !nameOk) pf.err('KEEP_NAME_MISMATCH', `KEEP: wire group ${g.key} (${g.net}) Name readback mismatch (expected ${lab ? `visible@(${lab.x},${lab.y}) rot${normRot(lab.rot)}` : (g.showName === true ? 'visible(auto)' : 'hidden')})`, names);
      out.keep.wires.push({ key: g.key, net: g.net, ok, id: wid, nameOk, names });
      if (lab) {
        const labelOk = ok && nameOk;
        if (!labelOk) pf.err('KEEP_LABEL_MISMATCH', `KEEP: label ${lab.net} for wire ${g.key} at (${lab.x},${lab.y}) not matched in existing attrs`, names);
        out.keep.labels.push({ net: lab.net, wire: g.key, x: lab.x, y: lab.y, rot: normRot(lab.rot), ok: labelOk, names });
      }
    }
    for (const f of SPEC.flags) {
      const hits = st0.cs.filter((c) => compType(c) === 'netflag' && compNet(c) === f.net && near(compX(c), f.x) && near(compY(c), f.y) && compRot(c) === normRot(f.rot));
      const ok = hits.length === 1;
      const fid = ok ? compId(hits[0]) : null;
      const names = fid ? namesFor(st0, fid).map(nameRec) : [];
      const nameOk = !!f.showName ? (names.length >= 1 && names.some((n) => n.vis !== false)) : names.every((n) => n.vis === false);
      if (!ok) pf.err('KEEP_FLAG_MISMATCH', `KEEP: flag ${f.key} (${f.type} ${f.net} @${f.x},${f.y} rot${normRot(f.rot)}) not found exactly once (found ${hits.length})`);
      if (ok && !nameOk) pf.err('KEEP_FLAG_NAME_MISMATCH', `KEEP: flag ${f.key} (${f.type} ${f.net}) Name visibility mismatch (showName=${!!f.showName})`, names);
      out.keep.flags.push({ key: f.key, type: f.type, net: f.net, ok, nameOk, id: fid, names });
    }
    // KEEP: read-only verification of explicit No-Connect pins (pin.noConnected / getState_NoConnected()).
    for (const refPin of ncList) {
      const parts = splitPinRef(refPin);
      const ref = parts[0], pinNo = parts[1];
      const live = (existingDesignators[ref] || [])[0];
      const cid = live ? compId(live) : null;
      let pin = null;
      if (cid) {
        try { const ps = await readPins(cid); pin = ps.find((p) => p.n === pinNo) || null; } catch (e) { pin = null; }
      }
      const state = pin ? pin.nc : null;
      let ok;
      if (!cid || !pin) {
        ok = false;
        pf.err('KEEP_NC_MISMATCH', `KEEP: NC pin ${refPin} not found on existing component ${ref}`, { ref, pin: pinNo });
      } else if (state === true) {
        ok = true;
      } else if (state === false) {
        ok = false;
        pf.err('KEEP_NC_MISMATCH', `KEEP: existing pin ${refPin} has noConnected=false; expected explicit NC`);
      } else {
        ok = true;
        pf.warn('NC_READBACK_UNAVAILABLE', `KEEP: NC pin ${refPin}: pin object exposes neither noConnected nor getState_NoConnected; NC state cannot be read back`);
      }
      out.keep.ncPins.push({ pin: refPin, componentId: cid, noConnected: state, ok });
    }
    out.keepVerified = pf.errors.length === 0;
    out.drc = {
      before: out.drcBefore,
      after: drcBeforeRun.ok ? drcBeforeRun.items.length : null,
      items: drcItems(drcBeforeRun.items || []),
      newItems: [],
    };
    mark('keepVerified', { ok: out.keepVerified, errors: pf.errors.length });
    return finish();
  }

  // ---------- 4. CREATE: live-state conflict preflight (nothing written yet) ----------
  out.mode = 'CREATE';
  out.created = { components: [], wires: [], flags: [] };
  const existingSegs = [];
  for (const [, sg] of Object.entries(st0.srcGroups)) existingSegs.push(...sg.lines);
  pf.assertWireConflicts(pfGroups, existingSegs);

  const existingPins = [];
  for (const c of st0.cs) {
    const cid = compId(c);
    if (!cid) continue;
    let ps = [];
    try { ps = await readPins(cid); } catch (e) { ps = []; }
    const label = compDes(c) || (compType(c) === 'netflag' ? `netflag:${cid}` : cid);
    for (const p of ps) existingPins.push({ x: p.x, y: p.y, label: `${label}.${p.n}` });
  }
  const existingPinKeys = new Map(existingPins.map((p) => [`${p.x},${p.y}`, p.label]));
  for (const p of plannedPins) {
    const hit = existingPinKeys.get(`${p.x},${p.y}`);
    if (hit) pf.err('PIN_COINCIDENT_EXISTING', `planned pin ${p.label} @(${p.x},${p.y}) coincides with existing pin ${hit}`);
  }
  for (const l of plannedLabels) {
    const hit = existingPinKeys.get(`${l.x},${l.y}`);
    if (hit) pf.err('LABEL_PIN_COINCIDENT_EXISTING', `planned label ${l.net} @(${l.x},${l.y}) coincides with existing pin ${hit}`);
  }
  for (const p of wireEndpoints) {
    const hit = existingPinKeys.get(`${p.x},${p.y}`);
    if (hit) pf.err('WIRE_TOUCHES_EXISTING_PIN', `planned wire endpoint (${p.x},${p.y}) coincides with existing pin ${hit}`);
  }
  out.preflight = pf.summary();
  mark('preflightLive', { errors: pf.errors.length });
  if (pf.errors.length) { out.mode = 'PREFLIGHT_FAILED'; return finish(); }

  // ---------- 5. resolve all devices before any create (dev null -> abort, zero writes) ----------
  const devices = {};
  for (const c of SPEC.components) {
    let dev = null;
    try { dev = await eda.lib_Device.getByLcscIds(c.lcsc); }
    catch (e) { pf.err('DEVICE_LOOKUP_THROW', `ref ${c.ref}: getByLcscIds(${c.lcsc}) threw: ${String((e && e.message) || e).slice(0, 200)}`); continue; }
    if (!dev) { pf.err('DEVICE_NOT_FOUND', `ref ${c.ref}: lib_Device.getByLcscIds(${c.lcsc}) returned ${dev === null ? 'null' : typeof dev}; abort before any create`); continue; }
    const libUuid = dev.libraryUuid || (dev.symbol && dev.symbol.libraryUuid) || null;
    if (!libUuid) { pf.err('DEVICE_LIBRARY_UUID_MISSING', `ref ${c.ref}: device ${c.lcsc} has no libraryUuid`); continue; }
    if (c.name && dev.name && String(dev.name) !== String(c.name)) pf.warn('DEVICE_NAME_DIFF', `ref ${c.ref}: spec name "${c.name}" != library name "${dev.name}" (using library name)`);
    devices[c.ref] = { lcsc: String(c.lcsc), name: String(dev.name || c.name || ''), libraryUuid: String(libUuid) };
  }
  if (pf.errors.length) { out.mode = 'PREFLIGHT_FAILED'; mark('devices', { errors: pf.errors.length }); return finish(); }
  mark('devices', { resolved: Object.keys(devices).length });

  // ---------- 6. add missing components, then verify ids / placement / pins ----------
  const addBase = { projectId: pid, schematicName: SPEC.schematicName || 'Schematic1', pageName };
  let createFailed = false;
  for (const c of SPEC.components) {
    const dev = devices[c.ref];
    let r = null, err = null;
    try {
      r = await eda.sch_SourcePrimitiveComponent.add({
        ...addBase, libraryUuid: dev.libraryUuid, name: dev.name,
        x: c.x, y: c.y, designator: c.ref, rotation: normRot(c.rotation), mirror: false,
      });
    } catch (e) { err = String((e && e.message) || e).slice(0, 300); }
    const ok = !!(r && r.ok);
    const id = ok && r.value ? (r.value.primitiveId || r.value.id || null) : null;
    if (ok && id) {
      out.created.components.push({ ref: c.ref, id: String(id), lcsc: dev.lcsc, name: dev.name, x: c.x, y: c.y, rotation: normRot(c.rotation), ok: true });
    } else {
      pf.err('COMPONENT_ADD_FAILED', `ref ${c.ref}: sch_SourcePrimitiveComponent.add failed: ${err || JSON.stringify(r && r.error ? r.error : r).slice(0, 300)}`);
      out.created.components.push({ ref: c.ref, ok: false, error: err || (r && r.error) || null });
      createFailed = true;
      break;
    }
    await sleep(180);
  }
  await sleep(700);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  mark('createdComponents', { count: out.created.components.filter((c) => c.ok).length });
  if (createFailed) { out.aborted = true; out.abortReason = 'COMPONENT_ADD_FAILED'; out.save = false; return finish(); }

  const st1 = await readState();
  let pinFailed = false;
  for (const cc of out.created.components) {
    const live = st1.cs.find((c) => compId(c) === cc.id);
    if (!live) { pf.err('COMPONENT_READBACK_MISSING', `ref ${cc.ref} id ${cc.id} not found after add`); pinFailed = true; continue; }
    if (compType(live) === 'netflag') { pf.err('COMPONENT_READBACK_TYPE', `ref ${cc.ref} id ${cc.id} read back as netflag`); pinFailed = true; }
    if (!near(compX(live), cc.x) || !near(compY(live), cc.y) || compRot(live) !== cc.rotation) {
      pf.err('COMPONENT_READBACK_MISMATCH', `ref ${cc.ref}: live (${compX(live)},${compY(live)}) rot ${compRot(live)} != spec (${cc.x},${cc.y}) rot ${cc.rotation}`);
      pinFailed = true;
    }
    let ps = [];
    try { ps = await readPins(cc.id); } catch (e) { pf.err('PIN_READ_FAILED', `ref ${cc.ref}: ${String((e && e.message) || e).slice(0, 160)}`); pinFailed = true; continue; }
    const spec = SPEC.components.find((c) => c.ref === cc.ref);
    const expPins = (spec && spec.worldPins) || [];
    if (expPins.length) {
      if (ps.length !== expPins.length) { pf.err('PIN_COUNT_MISMATCH', `ref ${cc.ref}: live pin count ${ps.length} != spec ${expPins.length}`, { live: ps }); pinFailed = true; }
      for (const e of expPins) {
        const hit = ps.find((p) => p.n === String(e.n) && near(p.x, e.x) && near(p.y, e.y));
        if (!hit) { pf.err('PIN_PREDICTION_MISMATCH', `ref ${cc.ref} pin ${e.n}: expected (${e.x},${e.y})`, { actual: ps }); pinFailed = true; }
      }
    } else {
      pf.warn('PINS_NOT_SPECIFIED', `ref ${cc.ref}: spec has no pins; using live pin geometry`);
    }
  }
  if (pinFailed || pf.errors.length) {
    out.aborted = true; out.abortReason = 'PIN_MISMATCH'; out.save = false;
    mark('pinVerify', { errors: pf.errors.length });
    return finish();
  }
  mark('pinVerify', { ok: true });

  // ---------- 6a. normalize component Designator/Name fontSize -> null (inherit default, L-079) ----------
  out.fontOps = [];
  out.fontReadback = [];
  {
    const createdIds = new Set(out.created.components.filter((c) => c.id).map((c) => String(c.id)));
    const isCreatedFontAttr = (a) => createdIds.has(String(attrParent(a))) && isFontAttr(a);
    let fontFailed = false;
    for (const a of st1.attrs.filter(isCreatedFontAttr)) {
      const fs = attrFont(a);
      if (fs === null) continue;
      let r = null, err = null;
      try { r = await eda.sch_PrimitiveAttribute.modify(attrId(a), { fontSize: null }); }
      catch (e) { err = String((e && e.message) || e).slice(0, 180); }
      const ret = r === undefined ? null : (typeof r === 'object' ? (r.value !== undefined ? r.value : r) : r);
      out.fontOps.push({ attrId: attrId(a), parent: attrParent(a), key: attrKey(a), value: attrVal(a), from: fs, to: null, ret, err: err || null });
      if (err || (r && r.ok === false)) {
        pf.err('ATTR_FONT_NORMALIZE_FAILED', `component attribute ${attrKey(a)} ${attrId(a)} (value "${attrVal(a)}") fontSize ${fs} -> null failed: ${err || JSON.stringify(r).slice(0, 180)}`);
        fontFailed = true;
        break;
      }
      await sleep(120);
    }
    if (out.fontOps.length) {
      await sleep(900);
      await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
    }
    const stFont = out.fontOps.length ? await readState() : st1;
    const fontAttrs = stFont.attrs.filter(isCreatedFontAttr);
    pf.assertDefaultFont(fontAttrs, { scope: 'CREATE' });
    out.fontReadback = fontAttrs.map((a) => ({ attrId: attrId(a), parent: attrParent(a), key: attrKey(a), value: attrVal(a), fontSize: attrFont(a), ok: attrFont(a) === null }));
    mark('fontNormalize', { normalized: out.fontOps.length, errors: pf.errors.length });
    if (fontFailed || pf.errors.length) {
      out.aborted = true; out.abortReason = 'ATTR_FONT_NORMALIZE_FAILED'; out.save = false;
      return finish();
    }
  }

  // ---------- 6b. explicit No-Connect pins: sch_SourcePin.setNoConnect + noConnected readback ----------
  const schematicForNc = SPEC.schematicName || 'Schematic1';
  out.ncOps = [];
  out.ncReadback = [];
  if (ncList.length) {
    let ncFailed = false;
    for (const refPin of ncList) {
      const parts = splitPinRef(refPin);
      const ref = parts[0], pinNo = parts[1];
      const cc = out.created.components.find((c) => c.ref === ref && c.id);
      if (!cc) { pf.err('NC_COMPONENT_MISSING', `NC pin ${refPin}: component ${ref} was not created`); ncFailed = true; continue; }
      let ps = [];
      try { ps = await readPins(cc.id); }
      catch (e) { pf.err('NC_PIN_READ_FAILED', `NC pin ${refPin}: readPins failed: ${String((e && e.message) || e).slice(0, 160)}`); ncFailed = true; continue; }
      const pin = ps.find((p) => p.n === pinNo);
      let pinId = pin ? pinIdFor(cc.id, pin) : null;
      if (!pinId) {
        // Fallback for an API shape where getAllPinsByPrimitiveId() omits pin.primitiveId: sch_SourcePin.getGeometry() lists pinId per pinNumber.
        try {
          const g = await eda.sch_SourcePin.getGeometry({ projectId: pid, schematicName: schematicForNc, pageName, primitiveId: cc.id });
          const arr = g && (g.value || g.data || g);
          if (Array.isArray(arr)) {
            const hit = arr.find((x) => String(x.pinNumber ?? x.number ?? x.n ?? '') === pinNo);
            if (hit && hit.pinId) {
              const raw = String(hit.pinId);
              pinId = raw.indexOf(cc.id + '-') === 0 ? raw : (cc.id + '-' + raw);
            }
          }
        } catch (e) { /* reported below */ }
      }
      if (!pinId) {
        pf.err('NC_PIN_ID_UNRESOLVED', `NC pin ${refPin}: cannot resolve pinId (pin.primitiveId missing and getGeometry fallback returned nothing)`);
        ncFailed = true;
        continue;
      }
      let r = null, err = null;
      try {
        r = await eda.sch_SourcePin.setNoConnect({
          projectId: pid, schematicName: schematicForNc, pageName,
          primitiveId: String(cc.id), pinId, noConnect: true,
        });
      } catch (e) { err = String((e && e.message) || e).slice(0, 240); }
      const okRet = !err && !(r && r.ok === false);
      let ret = null;
      try { ret = r === undefined ? null : JSON.parse(JSON.stringify(r)); } catch (e) { ret = String(r).slice(0, 200); }
      out.ncOps.push({ pin: refPin, ref, componentId: String(cc.id), pinId, ok: okRet, ret, err: err || null });
      if (!okRet) {
        pf.err('NC_SET_FAILED', `NC pin ${refPin}: sch_SourcePin.setNoConnect failed: ${err || JSON.stringify(r).slice(0, 200)}`);
        ncFailed = true;
        break;
      }
      await sleep(220);
    }
    await sleep(900);
    await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
    mark('setNc', { count: out.ncOps.length, failed: ncFailed });
    if (ncFailed || pf.errors.length) {
      out.aborted = true; out.abortReason = 'NC_SET_FAILED'; out.save = false;
      return finish();
    }
    // Read back after the SourcePin write has settled (no wires/save yet).
    let ncVerifyFailed = false;
    for (const op of out.ncOps) {
      const pinNo = splitPinRef(op.pin)[1];
      let ps = [];
      try { ps = await readPins(op.componentId); } catch (e) { ps = []; }
      const pin = ps.find((p) => p.n === pinNo);
      const state = pin ? pin.nc : null;
      let ok;
      if (state === true) ok = true;
      else if (state === null) {
        ok = op.ok;
        pf.warn('NC_READBACK_UNAVAILABLE', `NC pin ${op.pin}: pin object exposes neither noConnected nor getState_NoConnected; relying on setNoConnect return ok`);
      } else {
        ok = false;
        pf.err('NC_READBACK_MISMATCH', `NC pin ${op.pin} readback noConnected=${state}; expected true`, { pin: op.pin, componentId: op.componentId });
        ncVerifyFailed = true;
      }
      out.ncReadback.push({ pin: op.pin, componentId: op.componentId, pinId: op.pinId, noConnected: state, ok });
    }
    mark('ncReadback', { ok: !ncVerifyFailed, count: out.ncReadback.length });
    if (ncVerifyFailed || pf.errors.length) {
      out.aborted = true; out.abortReason = 'NC_VERIFY_FAILED'; out.save = false;
      return finish();
    }
  }

  // ---------- 7. create wire groups: ONE create(segments, net) call per group ----------
  const wireIdByKey = {};
  let wireFailed = false;
  for (const g of SPEC.wires) {
    let r = null, err = null;
    try { r = await eda.sch_PrimitiveWire.create(g.segments, g.net); } catch (e) { err = String((e && e.message) || e).slice(0, 300); }
    const id = typeof r === 'string' ? r : (r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null);
    if (id) wireIdByKey[g.key] = id;
    out.created.wires.push({ key: g.key, net: g.net, id: id || null, segmentCount: g.segments.length, segments: g.segments, err: err || null });
    if (!id || err) {
      pf.err('WIRE_CREATE_FAILED', `wire group ${g.key} (${g.net}): create returned ${err || JSON.stringify(r).slice(0, 200)}`);
      wireFailed = true;
      break;
    }
    await sleep(220);
  }
  await sleep(800);
  mark('createdWires', { count: Object.keys(wireIdByKey).length });
  if (wireFailed) { out.aborted = true; out.abortReason = 'WIRE_CREATE_FAILED'; out.save = false; return finish(); }

  // ---------- 8. create netflags ----------
  let flagFailed = false;
  for (const f of SPEC.flags) {
    let r = null, err = null;
    try { r = await eda.sch_PrimitiveComponent.createNetFlag(f.type, f.net, f.x, f.y, normRot(f.rot), false); }
    catch (e) { err = String((e && e.message) || e).slice(0, 300); }
    const id = r && (r.primitiveId || r.id) ? String(r.primitiveId || r.id) : null;
    out.created.flags.push({ key: f.key, type: f.type, net: f.net, x: f.x, y: f.y, rot: normRot(f.rot), showName: !!f.showName, id: id || null, err: err || null });
    if (!id || err) {
      pf.err('FLAG_CREATE_FAILED', `flag ${f.key} (${f.type} ${f.net}): createNetFlag returned ${err || JSON.stringify(r).slice(0, 200)}`);
      flagFailed = true;
      break;
    }
    await sleep(220);
  }
  await sleep(900);
  mark('createdFlags', { count: out.created.flags.filter((f) => f.id).length });
  if (flagFailed) { out.aborted = true; out.abortReason = 'FLAG_CREATE_FAILED'; out.save = false; return finish(); }

  // ---------- 9. show/hide + position Names via Attribute.modify ----------
  const stA = await readState();
  out.flagNameOps = [];
  for (const fc of out.created.flags) {
    if (!fc.id) continue;
    const names = namesFor(stA, fc.id);
    if (fc.showName && names.length === 0) pf.err('FLAG_NAME_MISSING', `flag ${fc.key} showName=true but no Name attr found`);
    for (const a of names) {
      const vis = attrVis(a) !== false;
      if (vis !== !!fc.showName) {
        let r = null, err = null;
        try { r = await eda.sch_PrimitiveAttribute.modify(attrId(a), { valueVisible: !!fc.showName }); } catch (e) { err = String((e && e.message) || e).slice(0, 160); }
        out.flagNameOps.push({ key: fc.key, attrId: attrId(a), value: attrVal(a), from: vis, to: !!fc.showName, r, err });
        if (err) pf.err('FLAG_NAME_MODIFY_FAILED', `flag ${fc.key} Name modify failed: ${err}`);
        await sleep(100);
      }
    }
  }
  out.nameOps = [];
  for (const g of SPEC.wires) {
    const id = wireIdByKey[g.key];
    if (!id) continue;
    const names = namesFor(stA, id);
    if (names.length !== 1) { pf.err('NAME_COUNT', `wire group ${g.key} expected exactly 1 Name, got ${names.length}`, names.map(attrId)); continue; }
    const a = names[0];
    const lab = labelByWire[g.key] || null;
    const patch = lab
      ? { valueVisible: true, x: lab.x, y: lab.y, rotation: normRot(lab.rot) }
      : (g.showName === true ? { valueVisible: true } : { valueVisible: false });
    let r = null, err = null;
    try { r = await eda.sch_PrimitiveAttribute.modify(attrId(a), patch); } catch (e) { err = String((e && e.message) || e).slice(0, 160); }
    out.nameOps.push({ key: g.key, attrId: attrId(a), text: attrVal(a), patch, r, err });
    if (err) pf.err('NAME_MODIFY_FAILED', `wire group ${g.key} Name modify failed: ${err}`);
    await sleep(90);
  }
  await sleep(900);
  mark('nameOps', { count: out.nameOps.length + out.flagNameOps.length });

  // ---------- 10. pre-save attribute verification (no save if Names are wrong) ----------
  const stB = await readState();
  out.preSaveChecks = { groups: [], flags: [] };
  for (const g of SPEC.wires) {
    const id = wireIdByKey[g.key];
    const names = id ? namesFor(stB, id).map(nameRec) : [];
    const lab = labelByWire[g.key] || null;
    const okName = expectedWireName(g, lab, names);
    if (!okName) pf.err('NAME_READBACK', `wire group ${g.key}: Name readback mismatch (expected ${lab ? `visible@(${lab.x},${lab.y}) rot${normRot(lab.rot)}` : (g.showName === true ? 'visible(auto)' : 'hidden')})`, names);
    out.preSaveChecks.groups.push({ key: g.key, id: id || null, ok: okName, names });
  }
  for (const fc of out.created.flags) {
    const names = fc.id ? namesFor(stB, fc.id).map(nameRec) : [];
    const okName = fc.showName ? (names.length >= 1 && names.some((n) => n.vis !== false)) : names.every((n) => n.vis === false);
    if (!okName) pf.err('FLAG_NAME_READBACK', `flag ${fc.key}: Name visibility readback mismatch (showName=${fc.showName})`, names);
    out.preSaveChecks.flags.push({ key: fc.key, ok: okName, names });
  }
  if (pf.errors.length) {
    out.aborted = true; out.abortReason = 'NAME_READBACK'; out.save = false;
    mark('preSaveVerify', { errors: pf.errors.length });
    return finish();
  }
  mark('preSaveVerify', { ok: true });

  // ---------- 11. save + wait ----------
  let saveRet = null;
  try { saveRet = await eda.sch_Document.save(); } catch (e) { pf.err('SAVE_THROW', String((e && e.message) || e).slice(0, 200)); }
  const saveOk = saveRet === true || !!(saveRet && saveRet.ok === true);
  out.save = saveOk;
  out.saved = saveOk;
  out.saveRaw = saveRet === undefined ? null : saveRet;
  if (!saveOk) pf.err('SAVE_FAILED', `sch_Document.save() returned ${JSON.stringify(saveRet)}`);
  await sleep(1300);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  await sleep(300);
  mark('saved', { save: saveOk });

  // ---------- 12. post-save readback: source LINE / Name / flag / components / DRC ----------
  const st2 = await readState();
  out.after = { components: st2.cs.length, wires: st2.ws.length, attrs: st2.attrs.length };
  let okAllGroups = true, okAllFlags = true, okAllComponents = true;
  let okAllNc = true;
  out.readback = { components: [], groups: [], flags: [], labels: [], ncPins: [], fonts: [] };
  {
    const createdIds = new Set(out.created.components.filter((c) => c.id).map((c) => String(c.id)));
    const postFontAttrs = st2.attrs.filter((a) => createdIds.has(String(attrParent(a))) && isFontAttr(a));
    pf.assertDefaultFont(postFontAttrs, { scope: 'postSave' });
    out.readback.fonts = postFontAttrs.map((a) => ({ attrId: attrId(a), parent: attrParent(a), key: attrKey(a), value: attrVal(a), fontSize: attrFont(a), ok: attrFont(a) === null }));
  }

  // NC pins: post-save readback of noConnected (NC pins are never part of any wire group / net).
  for (const op of (out.ncOps || [])) {
    const pinNo = splitPinRef(op.pin)[1];
    let ps = [];
    try { ps = await readPins(op.componentId); } catch (e) { ps = []; }
    const pin = ps.find((p) => p.n === pinNo);
    const state = pin ? pin.nc : null;
    let ok;
    if (state === true) ok = true;
    else if (state === null) { ok = true; pf.warn('NC_READBACK_UNAVAILABLE', `NC pin ${op.pin}: post-save pin object exposes neither noConnected nor getState_NoConnected`); }
    else { ok = false; pf.err('NC_READBACK_MISMATCH', `NC pin ${op.pin} post-save readback noConnected=${state}; expected true`, { pin: op.pin, componentId: op.componentId }); }
    if (!ok) okAllNc = false;
    out.readback.ncPins.push({ pin: op.pin, componentId: op.componentId, pinId: op.pinId, noConnected: state, ok });
  }

  for (const cc of out.created.components) {
    const live = st2.cs.find((c) => compId(c) === cc.id);
    const ok = !!live && compType(live) !== 'netflag' && near(compX(live), cc.x) && near(compY(live), cc.y) && compRot(live) === cc.rotation;
    if (!ok) {
      okAllComponents = false;
      pf.err('COMPONENT_READBACK', `ref ${cc.ref} id ${cc.id} post-save readback mismatch`, live ? { x: compX(live), y: compY(live), rot: compRot(live) } : null);
    }
    out.readback.components.push({ ref: cc.ref, id: cc.id, ok, x: live ? compX(live) : null, y: live ? compY(live) : null, rot: live ? compRot(live) : null });
  }

  for (const g of SPEC.wires) {
    const id = wireIdByKey[g.key];
    const sg = id ? st2.srcGroups[id] : null;
    const wireOk = !!sg && sg.lines.length === g.segments.length && segsKey(sg.lines) === segsKey(g.segments) && sg.nets.length === 1 && sg.nets[0] === g.net;
    if (!wireOk) { okAllGroups = false; pf.err('GROUP_READBACK', `wire group ${g.key} (${g.net}) source LINE/NET readback mismatch`, sg || null); }
    const names = id ? namesFor(st2, id).map(nameRec) : [];
    const lab = labelByWire[g.key] || null;
    const nameOk = expectedWireName(g, lab, names);
    if (!nameOk) { okAllGroups = false; pf.err('NAME_READBACK', `wire group ${g.key} Name readback mismatch`, names); }
    if (lab) {
      const labelOk = nameOk && names.length === 1 && names[0].vis !== false && near(names[0].x, lab.x) && near(names[0].y, lab.y);
      if (!labelOk) pf.err('LABEL_READBACK', `label ${g.net} @(${lab.x},${lab.y}) readback mismatch`, names);
      out.readback.labels.push({ net: g.net, wire: g.key, x: lab.x, y: lab.y, rot: normRot(lab.rot), ok: labelOk });
    }
    out.readback.groups.push({
      key: g.key, net: g.net, id: id || null,
      expectedSegs: g.segments, actualSegs: sg ? sg.lines : [], segCount: sg ? sg.lines.length : 0,
      srcNets: sg ? sg.nets : [], wireOk, nameOk, names,
    });
  }

  for (const fc of out.created.flags) {
    const obj = fc.id ? st2.cs.find((c) => compId(c) === fc.id) : null;
    let pin = null;
    try {
      const ps = fc.id ? ((await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(fc.id)) || []) : [];
      pin = ps[0] || null;
    } catch (e) { pin = null; }
    const names = fc.id ? namesFor(st2, fc.id).map(nameRec) : [];
    const flagOk = !!obj && compType(obj) === 'netflag' && compNet(obj) === fc.net
      && near(compX(obj), fc.x) && near(compY(obj), fc.y) && compRot(obj) === fc.rot
      && !!pin && near(pin.x, fc.x) && near(pin.y, fc.y)
      && (fc.showName ? (names.length >= 1 && names.some((n) => n.vis !== false)) : names.every((n) => n.vis === false));
    if (!flagOk) {
      okAllFlags = false;
      pf.err('FLAG_READBACK', `flag ${fc.key} (${fc.type} ${fc.net}) readback mismatch`, {
        obj: obj ? { id: compId(obj), type: compType(obj), net: compNet(obj), x: compX(obj), y: compY(obj), rot: compRot(obj) } : null,
        pin: pin ? { x: pin.x, y: pin.y } : null,
        names,
      });
    }
    out.readback.flags.push({ key: fc.key, id: fc.id, type: fc.type, net: fc.net, ok: flagOk, x: obj ? compX(obj) : null, y: obj ? compY(obj) : null, rot: obj ? compRot(obj) : null, pin: pin ? { x: pin.x, y: pin.y } : null, names });
  }
  out.okAllGroups = okAllGroups;
  out.okAllFlags = okAllFlags;
  out.okAllComponents = okAllComponents;
  out.okAllNc = okAllNc;
  mark('readback', { okAllGroups, okAllFlags, okAllComponents, okAllNc });

  const drcAfterRun = await runDrc();
  if (drcAfterRun.ok) {
    const afterItems = drcItems(drcAfterRun.items);
    const newItems = afterItems.filter((d) => !beforeSigs.has(drcSig(d)));
    out.drc = { before: out.drcBefore, after: afterItems.length, items: afterItems, newItems };
    if (newItems.length) pf.err('DRC_NEW', `${newItems.length} new DRC item(s) after apply`, newItems);
  } else {
    out.drc = { before: out.drcBefore, after: null, items: [], newItems: [], error: drcAfterRun.raw || 'drc check failed' };
    pf.warn('DRC_UNAVAILABLE', `sch_Drc.check failed: ${drcAfterRun.raw || 'unknown'}`);
  }
  mark('drc', { after: out.drc.after, newCount: (out.drc.newItems || []).length });
} catch (e) {
  pf.err('THROW', String((e && e.stack) || e).slice(0, 1200));
  out.aborted = true;
}

return finish();
