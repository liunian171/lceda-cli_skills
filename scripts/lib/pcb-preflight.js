/*
 * pcb-preflight.js — PCB 摆放期纯函数断言（E46 / P-01..P-05）
 *
 * 输入：placement-spec（意图） + geometry-snapshot（实际/计划焊盘与丝印） + rules JSON。
 * 不访问 EDA API、不读写文件，可直接 Node require() 进单测/CI，也可 // @@include 进 apply。
 *
 * 布局期口径：焊盘外缘 AABB 间距；布线后曼哈顿长度由 G4b 另判（不在此假装已通过）。
 */
(function initPcbPreflight(root, factory) {
  const api = factory();
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.__pcbPreflight = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function makePcbPreflightApi() {
  const EPS = 1e-6;
  const normRot = (r) => ((Number(r || 0) % 360) + 360) % 360;
  const round = (v, n = 3) => Math.round(Number(v) * 10 ** n) / 10 ** n;

  function overlap2D(a, b) {
    const ox = Math.min(a[2], b[2]) - Math.max(a[0], b[0]);
    const oy = Math.min(a[3], b[3]) - Math.max(a[1], b[1]);
    return ox > EPS && oy > EPS ? { ox, oy, area: ox * oy } : null;
  }

  function rectGap(a, b) {
    const dx = Math.max(a[0] - b[2], b[0] - a[2], 0);
    const dy = Math.max(a[1] - b[3], b[1] - a[3], 0);
    const ov = overlap2D(a, b);
    if (ov) return -Math.min(ov.ox, ov.oy);
    return Math.hypot(dx, dy);
  }

  function bboxOfPads(pads) {
    if (!Array.isArray(pads) || !pads.length) return null;
    return [
      Math.min(...pads.map((p) => p.bbox[0])), Math.min(...pads.map((p) => p.bbox[1])),
      Math.max(...pads.map((p) => p.bbox[2])), Math.max(...pads.map((p) => p.bbox[3])),
    ];
  }

  /**
   * L-119 / P-09：组件铜焊盘包络的中心 = 该组件用于对齐的几何中心（mm）。
   * axis='x' 检查竖直中心线（同 x）；axis='y' 检查水平中心线（同 y）。
   * 只比较 spec.alignmentGroups 显式声明的组，不擅自推断所有同向器件都必须对齐。
   */
  function componentAlignmentCenter(comp) {
    const bb = bboxOfPads(comp && comp.pads);
    return bb ? [(bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2] : null;
  }

  function assertComponentAxisAlignment(groups, snap, options = {}) {
    const defaultTol = Number(options.toleranceMm ?? 0.01);
    const comps = (snap && snap.components) || {};
    const results = [], violations = [];
    for (const g of groups || []) {
      const axis = g.axis;
      if (axis !== 'x' && axis !== 'y') {
        violations.push({ code: 'COMPONENT_ALIGNMENT_AXIS_INVALID', group: g.id || null, axis, msg: 'axis must be x or y' });
        continue;
      }
      const tol = Number(g.max_deviation_mm ?? (options.rules?.['P-09']?.default_tolerance_mm ?? defaultTol));
      const centers = [], missing = [];
      for (const ref of g.refs || []) {
        const c = componentAlignmentCenter(comps[ref]);
        if (!c) { missing.push(ref); continue; }
        centers.push({ ref, x: round(c[0], 6), y: round(c[1], 6), axis_value_mm: round(axis === 'x' ? c[0] : c[1], 6) });
      }
      if (missing.length) {
        violations.push({ code: 'COMPONENT_ALIGNMENT_REF_MISSING', group: g.id || null, refs: missing, msg: 'missing component or pads: ' + missing.join(',') });
        continue;
      }
      if (centers.length < 2) {
        violations.push({ code: 'COMPONENT_ALIGNMENT_GROUP_TOO_SMALL', group: g.id || null, refs: g.refs || [], msg: 'alignment group needs at least two components' });
        continue;
      }
      const vals = centers.map((c) => c.axis_value_mm);
      const spread = Math.max(...vals) - Math.min(...vals);
      const ok = spread <= tol + EPS;
      const result = { id: g.id || null, refs: g.refs, axis, centers, spread_mm: round(spread, 6), tolerance_mm: tol, ok };
      results.push(result);
      if (!ok) violations.push({ code: 'COMPONENT_AXIS_MISALIGNED', ...result, msg: `${g.id || g.refs.join('/')} ${axis}-axis center spread ${round(spread)}mm > ${tol}mm` });
    }
    return { ok: violations.length === 0, tolerance_default_mm: defaultTol, groups: results, violations };
  }

  function rotatePoint(px, py, ox, oy, deg) {
    const a = (normRot(deg) * Math.PI) / 180;
    const c = Math.cos(a), s = Math.sin(a);
    const dx = px - ox, dy = py - oy;
    return [ox + dx * c - dy * s, oy + dx * s + dy * c];
  }

  /**
   * 估算文字包围盒（mm）；与规范 §P-05 同口径：ASCII 0.6×fontSize×字数，中文 1.0×；
   * alignMode 1..9 对应 LEFT_TOP…RIGHT_BOTTOM（y 向上，TOP 表示锚点在盒顶、盒向下延伸）。
   */
  function estimateTextBox(item, rules) {
    const p05 = (rules && rules.rules && rules.rules['P-05']) || {};
    const fs = Number(item.fontSize) || 0;
    const text = String(item.text ?? '');
    let ascii = 0, cjk = 0;
    for (const ch of text) {
      if (ch.codePointAt(0) > 0x7f) cjk += 1; else ascii += 1;
    }
    const w = fs * (ascii * (p05.char_width_ratio ?? 0.6) + cjk * (p05.cjk_width_ratio ?? 1.0));
    const h = fs * (p05.height_ratio ?? 1.0);
    const am = Number(item.alignMode || 3);
    const ox = [4, 5, 6].includes(am) ? -w / 2 : [7, 8, 9].includes(am) ? -w : 0;
    const oy = [1, 4, 7].includes(am) ? -h : [2, 5, 8].includes(am) ? -h / 2 : 0;
    const x = Number(item.x), y = Number(item.y);
    const corners = [[x + ox, y + oy], [x + ox + w, y + oy], [x + ox + w, y + oy + h], [x + ox, y + oy + h]]
      .map(([px, py]) => rotatePoint(px, py, x, y, item.rotation || 0));
    return [Math.min(...corners.map((p) => p[0])), Math.min(...corners.map((p) => p[1])),
      Math.max(...corners.map((p) => p[0])), Math.max(...corners.map((p) => p[1]))];
  }

  function resolveConflicts(spec, rules, findings) {
    const priorities = (rules && rules.priority_order) || [];
    const rank = (p) => priorities.indexOf(p);
    const byRule = new Map();
    for (const x of [...(findings.errors || []), ...(findings.warnings || []), ...(findings.infos || [])]) {
      if (!byRule.has(x.rule)) byRule.set(x.rule, []);
      byRule.get(x.rule).push(x);
    }
    return ((rules && rules.conflict_policies) || []).map((p) => {
      const rw = rank(rules.rules[p.winner]?.priority), ra = rank(rules.rules[p.rule_a]?.priority), rb = rank(rules.rules[p.rule_b]?.priority);
      if (![rw, ra, rb].every((x) => x >= 0)) return { ...p, valid: false, reason: 'unknown priority' };
      if (rw > ra || rw > rb) return { ...p, valid: false, reason: 'winner has lower priority than a participant' };
      return {
        id: p.id, rule_a: p.rule_a, rule_b: p.rule_b, winner: p.winner, reason: p.reason,
        priority_order: priorities, winner_priority: rules.rules[p.winner].priority,
        applicable_findings: {
          rule_a: (byRule.get(p.rule_a) || []).length,
          rule_b: (byRule.get(p.rule_b) || []).length,
          winner: (byRule.get(p.winner) || []).length,
        },
        date: rules.updated || null, source: 'pcb-placement-rules.yaml', valid: true,
      };
    });
  }

  function waiverAllowedFor(error, waiver, rules) {
    const perm = (rules.waiver_permissions || {})[error.priority] || 'none';
    if (perm === 'none' || perm === 'warn_only') return { allowed: false, reason: `priority ${error.priority} is ${perm}` };
    if (!waiver.reason || !waiver.evidence) return { allowed: false, reason: 'waiver requires reason + evidence' };
    if (perm === 'user_only' || perm === 'user_required') {
      return waiver.approved_by === 'user' ? { allowed: true } : { allowed: false, reason: `${perm} requires approved_by=user` };
    }
    if (perm === 'ai_allowed_with_evidence') {
      return ['ai', 'user'].includes(waiver.approved_by) ? { allowed: true } : { allowed: false, reason: 'approved_by must be ai or user' };
    }
    return { allowed: false, reason: `unknown permission ${perm}` };
  }

  function applyWaivers(errors, warnings, spec, rules) {
    const waivers = Array.isArray(spec.waivers) ? spec.waivers : [];
    const activeErrors = [], activeWarnings = warnings.slice(), waived = [], rejected = [];
    for (const e of errors) {
      const candidates = waivers.filter((w) => w.rule === e.rule && (!Array.isArray(e.refs) || e.refs.length === 0 || e.refs.every((r) => (w.refs || []).includes(r))));
      if (!candidates.length) { activeErrors.push(e); continue; }
      const allowed = candidates.map((w) => ({ w, v: waiverAllowedFor(e, w, rules) })).find((x) => x.v.allowed);
      if (allowed) waived.push({ ...e, waiver: allowed.w });
      else { activeErrors.push(e); rejected.push({ rule: e.rule, refs: e.refs || [], reasons: candidates.map((w) => ({ id: w.id || null, reason: waiverAllowedFor(e, w, rules).reason })) }); }
    }
    return { activeErrors, activeWarnings, waived, rejected };
  }

  function runPcbPreflight(spec, snap, rules, options = {}) {
    const errors = [], warnings = [], infos = [];
    const metaOf = (rule, fallbackSeverity) => rule === 'L0'
      ? { priority: 'L0_mechanical', severity: 'ERROR' }
      : { priority: R[rule]?.priority || null, severity: R[rule]?.severity || fallbackSeverity };
    const addE = (rule, code, msg, refs, detail) => errors.push({ rule, code, msg, priority: metaOf(rule, 'ERROR').priority, severity: 'ERROR', refs: refs || [], detail: detail || null });
    const addW = (rule, code, msg, refs, detail) => warnings.push({ rule, code, msg, priority: metaOf(rule, 'WARN').priority, severity: 'WARN', refs: refs || [], detail: detail || null });
    const addI = (rule, code, msg, detail) => infos.push({ rule, code, msg, detail: detail || null });
    const R = rules.rules || {};
    const board = snap.board, comps = snap.components || {}, texts = (snap.texts || []).filter((t) => t.visible !== false);

    // L0 mechanical: all pads inside board, inside antenna keepout forbidden; holes inside board.
    for (const [ref, c] of Object.entries(comps)) {
      for (const p of c.pads || []) {
        const b = p.bbox;
        if (b[0] < board.minX - 0.001 || b[1] < board.minY - 0.001 || b[2] > board.maxX + 0.001 || b[3] > board.maxY + 0.001) {
          addE('L0', 'L0_PAD_OUTSIDE_BOARD', `${ref}.${p.n} pad outside board outline`, [ref], { bbox: b, board });
        }
        if (spec.antenna && spec.antenna.keepout && overlap2D(b, [spec.antenna.keepout.minX, spec.antenna.keepout.minY, spec.antenna.keepout.maxX, spec.antenna.keepout.maxY])) {
          addE('L0', 'L0_PAD_IN_ANTENNA_KEEPOUT', `${ref}.${p.n} pad intersects antenna keepout`, [ref], { bbox: b, keepout: spec.antenna.keepout });
        }
      }
    }
    for (const h of snap.holes || []) {
      if (h.x - h.diameter / 2 < board.minX - 0.001 || h.y - h.diameter / 2 < board.minY - 0.001 || h.x + h.diameter / 2 > board.maxX + 0.001 || h.y + h.diameter / 2 > board.maxY + 0.001) {
        addE('L0', 'L0_HOLE_OUTSIDE_BOARD', `${h.id} outside board outline`, [h.id], { hole: h, board });
      }
    }

    // P-01: header edge band from actual pads.
    const p01 = R['P-01'] || {};
    const p01b = R['P-01b'] || {};
    const headers = spec.headers || {};
    const boardW = board.maxX - board.minX, boardH = board.maxY - board.minY;
    const silk = spec.silk || {};
    for (const [side, ref] of Object.entries(headers)) {
      const c = comps[ref];
      if (!c) { addE('P-01', 'P01_HEADER_MISSING', `${side} header ${ref} missing in geometry`, [ref]); continue; }
      const bb = bboxOfPads(c.pads);
      const d = side === 'left' ? bb[0] - board.minX : side === 'right' ? board.maxX - bb[2] : Math.min(bb[0] - board.minX, board.maxX - bb[2]);
      const mode = (silk.modePerSide && silk.modePerSide[side]) || (p01.silk_band?.mode_per_side || {})[side] || 'names';
      const th = Number(silk.textHeightMm ?? p01.silk_band?.text_height_mm ?? 1.0);
      const minBand = mode === 'names' ? th * (p01.silk_band?.clearance_factor ?? 1.4) + (p01.copper_to_edge_min_mm ?? 0.30) : (p01.copper_to_edge_min_mm ?? 0.30);
      const detail = { ref, side, distance_mm: round(d), mode, text_height_mm: th, min_mm: round(minBand), max_mm: p01.max_edge_mm ?? null };
      if (d < minBand - 0.01) addE('P-01', 'P01_HEADER_BAND_TOO_NARROW', `${ref} edge band ${round(d)}mm < ${round(minBand)}mm`, [ref], detail);
      else addI('P-01', 'P01_HEADER_BAND_OK', `${ref} edge band ${round(d)}mm >= ${round(minBand)}mm`, detail);
      if (p01.max_edge_mm != null && d > Number(p01.max_edge_mm) + 0.01) addW('P-01', 'P01_HEADER_TOO_INSET', `${ref} edge band ${round(d)}mm > ${p01.max_edge_mm}mm`, [ref], detail);
      if (mode === 'names' && p01.silk_band?.min_text_height_mm != null && th < Number(p01.silk_band.min_text_height_mm) - 0.001) addW('P-01', 'P01_TEXT_HEIGHT_BELOW_MIN', `${ref} silk text height ${th}mm below ${p01.silk_band.min_text_height_mm}mm`, [ref], detail);
    }

    // P-01b: breadboard row pitch from actual header pads.
    if (headers.left && headers.right && comps[headers.left] && comps[headers.right]) {
      const lx = comps[headers.left].pads.map((p) => (p.bbox[0] + p.bbox[2]) / 2);
      const rx = comps[headers.right].pads.map((p) => (p.bbox[0] + p.bbox[2]) / 2);
      const mean = (a) => a.reduce((s, v) => s + v, 0) / a.length;
      const pitch = Math.abs(mean(rx) - mean(lx));
      const required = spec.breadboard?.required !== false;
      const target = Number(p01b.row_pitch_mm ?? 15.24), tol = Number(p01b.tolerance_mm ?? 0.20);
      const detail = { refs: [headers.left, headers.right], row_pitch_mm: round(pitch), target_mm: target, tolerance_mm: tol, required };
      if (p01b.required === true && !required) addE('P-01b', 'P01B_BREADBOARD_NOT_DECLARED', 'rules require breadboard cross-plug but spec.breadboard.required is false', [headers.left, headers.right], detail);
      if (required && Math.abs(pitch - target) > tol + 0.001) addE('P-01b', 'P01B_ROW_PITCH_OUT_OF_RANGE', `row pitch ${round(pitch)}mm outside ${target}±${tol}mm`, [headers.left, headers.right], detail);
      else addI('P-01b', 'P01B_ROW_PITCH_OK', `row pitch ${round(pitch)}mm within ${target}±${tol}mm`, detail);
    } else {
      addE('P-01b', 'P01B_HEADERS_MISSING', 'left/right header paths required', []);
    }

    // P-02: cluster compactness (WARN, L4).
    const p02 = R['P-02'] || {};
    const clusters = spec.clusters || [];
    const clusterInfo = [];
    for (const cl of clusters) {
      const pts = (cl.refs || []).map((r) => comps[r]).filter(Boolean);
      if (!pts.length) continue;
      const cx = pts.reduce((s, p) => s + p.x, 0) / pts.length, cy = pts.reduce((s, p) => s + p.y, 0) / pts.length;
      const radius = Math.max(...pts.map((p) => Math.hypot(p.x - cx, p.y - cy)));
      const limit = Number((p02.cluster_radius_max_mm || {})[cl.kind || 'small'] ?? 8.0);
      clusterInfo.push({ id: cl.id, kind: cl.kind || 'small', refs: cl.refs || [], cx: round(cx), cy: round(cy), radius: round(radius), limit });
      if (radius > limit + 0.001) addW('P-02', 'P02_CLUSTER_TOO_SPREAD', `cluster ${cl.id} radius ${round(radius)}mm > ${limit}mm`, cl.refs || [], { cluster: cl.id, radius: round(radius), limit });
    }
    const gapMin = Number(p02.cluster_gap_min_mm ?? 2.0);
    for (let i = 0; i < clusterInfo.length; i++) for (let j = i + 1; j < clusterInfo.length; j++) {
      const a = clusterInfo[i], b = clusterInfo[j];
      const d = Math.hypot(a.cx - b.cx, a.cy - b.cy);
      const req = a.radius + b.radius + gapMin;
      if (d < req - 0.001) addW('P-02', 'P02_CLUSTERS_TOO_CLOSE', `clusters ${a.id}/${b.id} centroid ${round(d)}mm < ${round(req)}mm`, [...a.refs, ...b.refs], { a: a.id, b: b.id, centroid_distance_mm: round(d), required_mm: round(req) });
    }
    if (clusterInfo.length) addI('P-02', 'P02_CLUSTER_SUMMARY', 'cluster summary computed', { clusters: clusterInfo });

    // P-03: interactive items (G4a only 2D; 3D left to G5).
    const p03 = R['P-03'] || {};
    const em = Math.min(Number(p03.edge_max_mm ?? 8.5), Math.min(boardW, boardH) / Number(p03.edge_max_short_side_divisor ?? 3));
    const headerRefs = new Set(Object.values(headers));
    const boxOfComp = (ref) => bboxOfPads(comps[ref]?.pads || []);
    for (const it of spec.interactions || []) {
      const c = comps[it.ref]; if (!c) continue;
      const dEdge = Math.min(c.x - board.minX, board.maxX - c.x, c.y - board.minY, board.maxY - c.y);
      const detail = { ref: it.ref, kind: it.kind, edge_distance_mm: round(dEdge), edge_max_mm: round(em), visibility: p03.visibility || 'two_d_only' };
      if (dEdge > em + 0.001) addW('P-03', 'P03_INTERACTIVE_TOO_FAR_FROM_EDGE', `${it.ref} (${it.kind}) ${round(dEdge)}mm from edge > ${round(em)}mm`, [it.ref], detail);
      else addI('P-03', 'P03_INTERACTIVE_EDGE_OK', `${it.ref} (${it.kind}) ${round(dEdge)}mm from edge <= ${round(em)}mm`, detail);
      if (it.kind === 'button') {
        const size = Number((it.sizeMm && it.sizeMm[0]) || 5.1) / 2;
        const nearest = Math.min(c.x - board.minX, board.maxX - c.x, c.y - board.minY, board.maxY - c.y);
        // corridor from anchor to nearest edge; ignore headers (C-02). Only used for button reach, 2D.
        const corridor = nearest === c.x - board.minX ? [board.minX, c.y - size, c.x, c.y + size]
          : nearest === board.maxX - c.x ? [c.x, c.y - size, board.maxX, c.y + size]
            : nearest === c.y - board.minY ? [c.x - size, board.minY, c.x + size, c.y]
              : [c.x - size, c.y, c.x + size, board.maxY];
        const blockers = [];
        for (const [ref, oc] of Object.entries(comps)) {
          if (ref === it.ref || headerRefs.has(ref)) continue;
          const bb = boxOfComp(ref);
          if (bb && overlap2D(corridor, bb)) blockers.push(ref);
        }
        if (blockers.length) addW('P-03', 'P03_REACH_CORRIDOR_BLOCKED', `${it.ref} reach corridor blocked by ${blockers.join(',')}`, [it.ref, ...blockers], { corridor: corridor.map(round), blockers });
      }
    }

    // P-04: electrical proximity (actual pad bbox edge gap; layout-stage only).
    const p04 = R['P-04'] || {};
    const classes = p04.classes || {};
    const relationInfo = [];
    for (const rel of spec.proximityRelations || []) {
      const A = comps[rel.from?.ref], B = comps[rel.to?.ref];
      const pa = A?.pads?.find((p) => String(p.n) === String(rel.from?.pin));
      const pb = B?.pads?.find((p) => String(p.n) === String(rel.to?.pin));
      if (!A || !B || !pa || !pb) { addE('P-04', 'P04_PAD_MISSING', `relation ${rel.id}: missing ${rel.from?.ref}.${rel.from?.pin} or ${rel.to?.ref}.${rel.to?.pin}`, [rel.from?.ref, rel.to?.ref].filter(Boolean), rel); continue; }
      const cls = classes[rel.class];
      if (!cls) { addE('P-04', 'P04_UNKNOWN_CLASS', `relation ${rel.id}: unknown class ${rel.class}`, [rel.from.ref, rel.to.ref], rel); continue; }
      const gap = rectGap(pa.bbox, pb.bbox);
      const limit = Number(cls.max_edge_gap_mm);
      const centerA = [(pa.bbox[0] + pa.bbox[2]) / 2, (pa.bbox[1] + pa.bbox[3]) / 2];
      const centerB = [(pb.bbox[0] + pb.bbox[2]) / 2, (pb.bbox[1] + pb.bbox[3]) / 2];
      const manhattanCenter = Math.abs(centerA[0] - centerB[0]) + Math.abs(centerA[1] - centerB[1]);
      const detail = { id: rel.id, class: rel.class, from: rel.from, to: rel.to, edge_gap_mm: round(gap), limit_mm: limit, manhattan_estimate_mm: round(manhattanCenter), manhattan_limit_mm: cls.max_manhattan_mm ?? null };
      relationInfo.push(detail);
      if (gap > limit + 0.001) addE('P-04', 'P04_PROXIMITY_TOO_FAR', `${rel.id}: ${round(gap)}mm > ${limit}mm`, [rel.from.ref, rel.to.ref], detail);
    }
    if (relationInfo.length) addI('P-04', 'P04_RELATION_SUMMARY', 'all proximity relationships measured', { relations: relationInfo });

    // P-09: declared component center-axis alignment (L4, explicit commitment; never overrides L0-L2).
    const p09 = R['P-09'] || {};
    const alignment = assertComponentAxisAlignment(spec.alignmentGroups || [], snap, { rules: R });
    for (const g of alignment.groups) {
      if (g.ok) addI('P-09', 'P09_COMPONENT_AXIS_ALIGNED', `${g.id || g.refs.join('/')} ${g.axis}-axis center spread ${g.spread_mm}mm <= ${g.tolerance_mm}mm`, g);
      else addE('P-09', 'P09_COMPONENT_AXIS_MISALIGNED', `${g.id || g.refs.join('/')} ${g.axis}-axis center spread ${g.spread_mm}mm > ${g.tolerance_mm}mm`, g.refs, g);
    }
    for (const v of alignment.violations) {
      if (v.code === 'COMPONENT_AXIS_MISALIGNED') continue;
      addE('P-09', 'P09_' + v.code.replace(/^COMPONENT_ALIGNMENT_/, '').replace(/^COMPONENT_/, ''), v.msg, v.refs || [], v);
    }

    // P-05: visible text vs all pads; estimated bbox + render/manual fallback.
    const p05 = R['P-05'] || {};
    const textBoxes = [];
    for (const t of texts) {
      const box = estimateTextBox(t, rules);
      textBoxes.push({ t, box });
      if (box[0] < board.minX - 0.001 || box[1] < board.minY - 0.001 || box[2] > board.maxX + 0.001 || box[3] > board.maxY + 0.001) {
        addE('P-05', 'P05_SILK_OUTSIDE_BOARD', `text ${t.text} (${t.kind || 'silk'}) outside board`, t.ref ? [t.ref] : [], { box: box.map((v) => round(v)), text: t });
      }
      for (const [ref, c] of Object.entries(comps)) {
        for (const p of c.pads || []) {
          if (overlap2D(box, p.bbox)) addE('P-05', 'P05_SILK_OVERLAPS_PAD', `text ${JSON.stringify(t.text)} overlaps pad ${ref}.${p.n}`, t.ref ? [t.ref, ref] : [ref], { text: t.text, key: t.key || null, ref: t.ref || null, padRef: ref, pad: p.n, box: box.map((v) => round(v)), padBbox: p.bbox });
        }
      }
    }
    for (let i = 0; i < textBoxes.length; i++) for (let j = i + 1; j < textBoxes.length; j++) {
      if (overlap2D(textBoxes[i].box, textBoxes[j].box)) {
        const a = textBoxes[i].t, b = textBoxes[j].t;
        addW('P-05', 'P05_TEXT_OVERLAPS_TEXT', `text ${JSON.stringify(a.text)} overlaps ${JSON.stringify(b.text)}`, [a.ref, b.ref].filter(Boolean), { a: a.text, b: b.text });
      }
    }
    if (!textBoxes.length) addI('P-05', 'P05_NO_VISIBLE_TEXT', 'no visible PCB attribute/text; P-05 vacuous pass (render check still required)', {});

    const findings = { errors, warnings, infos };
    const decisions = resolveConflicts(spec, rules, findings);
    const w = applyWaivers(errors, warnings, spec, rules);
    return {
      ok: w.activeErrors.length === 0,
      errors: w.activeErrors, warnings: w.activeWarnings, infos,
      waived: w.waived, rejected_waivers: w.rejected,
      decisions, rules_version: rules.version ?? null, rules_kind: rules.kind || null,
      spec_version: spec.version ?? null, snapshot_source: snap.source || null,
      counts: { errors: w.activeErrors.length, warnings: w.activeWarnings.length, infos: infos.length, waived: w.waived.length, decisions: decisions.length },
      by_error_code: w.activeErrors.reduce((m, e) => { m[e.code] = (m[e.code] || 0) + 1; return m; }, {}),
    };
  }

  return { version: 1, EPS, normRot, overlap2D, rectGap, bboxOfPads, componentAlignmentCenter, assertComponentAxisAlignment, estimateTextBox, resolveConflicts, waiverAllowedFor, applyWaivers, runPcbPreflight };
});
