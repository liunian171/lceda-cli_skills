/*
 * preflight.js — 生成期断言共享模块（AGENTS 硬约束 19）
 *
 * 用法（生成器源码）:
 *   // @@include ../lib/preflight.js
 *   const pf = __lcedaPreflight.createPreflight();
 *   pf.assertGridPoints(...); ...
 *   if (pf.errors.length) return { ok:false, errors:pf.errors };
 *
 * 也可在 Node 中 require() 做离线单测；本模块不访问 EDA API。
 */
(function initPreflight(root, factory) {
  const api = factory();
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.__lcedaPreflight = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function makePreflightApi() {
  const EPS = 1e-6;
  const GRID = 5;
  const KEY = (x, y) => `${Number(x)},${Number(y)}`;
  const normRot = (r) => ((Number(r || 0) % 360) + 360) % 360;
  const onGrid = (n) => Math.abs(Number(n) / GRID - Math.round(Number(n) / GRID)) < EPS;
  const segPts = (s) => [{ x: Number(s[0]), y: Number(s[1]) }, { x: Number(s[2]), y: Number(s[3]) }];

  function pointOnSegment(p, s) {
    const x1 = Number(s[0]), y1 = Number(s[1]), x2 = Number(s[2]), y2 = Number(s[3]);
    const dx = x2 - x1, dy = y2 - y1;
    const cross = (p.x - x1) * dy - (p.y - y1) * dx;
    if (Math.abs(cross) > EPS) return false;
    return p.x >= Math.min(x1, x2) - EPS && p.x <= Math.max(x1, x2) + EPS
      && p.y >= Math.min(y1, y2) - EPS && p.y <= Math.max(y1, y2) + EPS;
  }

  function collinearOverlap(a, b) {
    const ax1 = Math.min(a[0], a[2]), ax2 = Math.max(a[0], a[2]);
    const ay1 = Math.min(a[1], a[3]), ay2 = Math.max(a[1], a[3]);
    const bx1 = Math.min(b[0], b[2]), bx2 = Math.max(b[0], b[2]);
    const by1 = Math.min(b[1], b[3]), by2 = Math.max(b[1], b[3]);
    const aH = Math.abs(Number(a[1]) - Number(a[3])) < EPS;
    const bH = Math.abs(Number(b[1]) - Number(b[3])) < EPS;
    if (aH && bH) return Math.abs(a[1] - b[1]) < EPS && Math.min(ax2, bx2) - Math.max(ax1, bx1) > EPS;
    const aV = Math.abs(Number(a[0]) - Number(a[2])) < EPS;
    const bV = Math.abs(Number(b[0]) - Number(b[2])) < EPS;
    if (aV && bV) return Math.abs(a[0] - b[0]) < EPS && Math.min(ay2, by2) - Math.max(ay1, by1) > EPS;
    return false;
  }

  function createPreflight() {
    const errors = [];
    const warnings = [];
    const err = (rule, msg, detail) => errors.push({ rule, msg, ...(detail === undefined ? {} : { detail }) });
    const warn = (rule, msg, detail) => warnings.push({ rule, msg, ...(detail === undefined ? {} : { detail }) });

    // ① 5 栅格：项目 {x,y,label?}；也接受直接坐标 [x,y]
    function assertGridPoints(points, scope = 'points') {
      points.forEach((raw, i) => {
        const p = Array.isArray(raw) ? { x: raw[0], y: raw[1] } : raw;
        if (!Number.isFinite(Number(p.x)) || !Number.isFinite(Number(p.y))) {
          err('GRID_NUMBER', `${scope}[${i}] coordinates not finite`, p);
        } else if (!onGrid(p.x) || !onGrid(p.y)) {
          err('OFF_GRID', `${scope}[${i}] ${p.label || ''} (${p.x},${p.y}) not on ${GRID} grid`);
        }
      });
    }

    // ②③ 段/组语义：正交、非零、无重复段；每组必须连通且无环（连通树）
    function assertWireGroups(groups) {
      const seen = new Map();
      for (const g of groups) {
        if (!g.key) err('GROUP_KEY', 'wire group missing key');
        if (!g.net) err('GROUP_NET', `group ${g.key || '?'} missing net`);
        const segs = Array.isArray(g.segs) ? g.segs : [];
        if (!segs.length) { err('GROUP_EMPTY', `group ${g.key || '?'} has no segments`); continue; }
        const vertices = new Set();
        const parent = new Map();
        const find = (k) => {
          if (!parent.has(k)) parent.set(k, k);
          let r = k;
          while (parent.get(r) !== r) r = parent.get(r);
          while (parent.get(k) !== r) { const n = parent.get(k); parent.set(k, r); k = n; }
          return r;
        };
        const union = (a, b) => {
          const ra = find(a), rb = find(b);
          if (ra === rb) return false;
          parent.set(ra, rb);
          return true;
        };
        for (let i = 0; i < segs.length; i++) {
          const s = segs[i];
          if (!Array.isArray(s) || s.length !== 4 || s.some((v) => !Number.isFinite(Number(v)))) {
            err('SEG_FORMAT', `group ${g.key} seg[${i}] must be [x1,y1,x2,y2]`, s);
            continue;
          }
          const [x1, y1, x2, y2] = s.map(Number);
          if (!onGrid(x1) || !onGrid(y1) || !onGrid(x2) || !onGrid(y2)) {
            err('SEG_OFF_GRID', `group ${g.key} seg[${i}] off ${GRID} grid`, s);
          }
          if (x1 !== x2 && y1 !== y2) err('SEG_DIAGONAL', `group ${g.key} seg[${i}] not orthogonal`, s);
          if (Math.abs(x1 - x2) < EPS && Math.abs(y1 - y2) < EPS) err('SEG_ZERO_LENGTH', `group ${g.key} seg[${i}] zero length`, s);
          const a = KEY(Math.min(x1, x2), Math.min(y1, y2));
          const b = KEY(Math.max(x1, x2), Math.max(y1, y2));
          const sk = `${a}|${b}`;
          if (seen.has(sk)) err('SEG_DUPLICATE', `segment ${sk} duplicated (${seen.get(sk)} vs ${g.key})`);
          else seen.set(sk, g.key);
          vertices.add(KEY(x1, y1)); vertices.add(KEY(x2, y2));
          if (!union(KEY(x1, y1), KEY(x2, y2))) err('GROUP_CYCLE', `group ${g.key} seg[${i}] creates a cycle`);
        }
        if (vertices.size > 1) {
          const roots = new Set([...vertices].map(find));
          if (roots.size !== 1) err('GROUP_DISCONNECTED', `group ${g.key} has ${roots.size} disconnected components`);
        }
      }
    }

    // ④ 冲突：新线段不得与未删除旧线重叠，也不得让任一端点落在旧线上（十字中段穿越不算电气接触）
    function assertWireConflicts(groups, existingSegs = []) {
      for (const g of groups) {
        for (let i = 0; i < (g.segs || []).length; i++) {
          const s = g.segs[i];
          for (const ex of existingSegs) {
            if (collinearOverlap(s, ex)) {
              err('WIRE_OVERLAP_EXISTING', `new group ${g.key} seg[${i}] overlaps existing wire`, { new: s, existing: ex });
              continue;
            }
            for (const p of segPts(s)) {
              if (pointOnSegment(p, ex)) {
                err('WIRE_TOUCHES_EXISTING', `new group ${g.key} seg[${i}] endpoint touches existing wire`, { point: p, existing: ex });
              }
            }
            for (const p of segPts(ex)) {
              if (pointOnSegment(p, s)) {
                err('WIRE_TOUCHES_EXISTING', `existing wire endpoint lies on new group ${g.key} seg[${i}]`, { point: p, existing: ex });
              }
            }
          }
        }
      }
    }

    // ⑤ 引脚/标签不得坐标重合；共行/共列允许
    function assertCoincidence(pins = [], labels = []) {
      for (const [kind, items] of [['PIN', pins], ['LABEL', labels]]) {
        const seen = new Map();
        items.forEach((raw, i) => {
          const x = Number(raw.x), y = Number(raw.y);
          if (!Number.isFinite(x) || !Number.isFinite(y)) return;
          const k = KEY(x, y);
          if (seen.has(k)) err(`${kind}_COINCIDENT`, `${kind} coincidence at (${x},${y})`, { a: seen.get(k), b: raw });
          else seen.set(k, raw.label || raw.name || raw.des || raw.text || `#${i}`);
        });
      }
    }

    // ⑥ 符号：类型/朝向；锚点必须落在某根新线端点；不得与器件引脚坐标重合
    function assertSymbols(flags = [], wireEndpoints = [], componentPins = []) {
      const allowed = new Set(['Power', 'Ground', 'AnalogGround', 'ProtectGround']);
      const pinKeys = new Set(componentPins.map((p) => KEY(p.x, p.y)));
      const endKeys = new Set(wireEndpoints.map((p) => KEY(p.x, p.y)));
      for (const f of flags) {
        if (!allowed.has(f.type)) err('FLAG_TYPE', `flag ${f.key || f.net} unsupported type ${f.type}`);
        if (![0, 90, 180, 270].includes(normRot(f.rot))) err('FLAG_ROTATION', `flag ${f.key || f.net} rotation ${f.rot}`);
        if (!onGrid(f.x) || !onGrid(f.y)) err('FLAG_OFF_GRID', `flag ${f.key || f.net} off grid`, { x: f.x, y: f.y });
        if (!endKeys.has(KEY(f.x, f.y))) err('FLAG_NOT_ON_WIRE_ENDPOINT', `flag ${f.key || f.net} @(${f.x},${f.y}) not a new-wire endpoint`);
        if (pinKeys.has(KEY(f.x, f.y))) err('FLAG_PIN_COINCIDES_COMPONENT_PIN', `flag ${f.key || f.net} pin coincides with component pin`, { x: f.x, y: f.y });
      }
    }

    // ⑦ 朝向：滤波/去耦电容须竖直；电阻/二极管横向
    function assertOrientations(comps = []) {
      for (const c of comps) {
        const r = normRot(c.rot);
        if (c.kind === 'cap' && r !== 90 && r !== 270) err('CAP_NOT_VERTICAL', `${c.des} rotation ${r} is not 90/270`);
        if (['resistor', 'diode', 'led'].includes(c.kind) && r !== 0 && r !== 180) err('RES_DIODE_NOT_HORIZONTAL', `${c.des} rotation ${r} is not 0/180`);
      }
    }

    // ⑧ 标签锚点落 5 栅格且标签之间不重合（列/行间距另由 plan 校验）
    function assertLabels(labels = []) {
      assertGridPoints(labels.map((l) => ({ x: l.x, y: l.y, label: l.text || l.net || 'label' })), 'labels');
      assertCoincidence([], labels);
    }
    function assertColumn(column = [], spacing = 10) {
      if (!column.length) return;
      const x = Number(column[0].x);
      const ys = column.map((p) => Number(p.y)).sort((a, b) => a - b);
      column.forEach((p) => { if (Number(p.x) !== x) err('LABEL_COLUMN_X', `column x mismatch: ${p.x} != ${x}`); });
      for (let i = 1; i < ys.length; i++) if (Math.abs(ys[i] - ys[i - 1] - spacing) > 0.01) err('LABEL_COLUMN_SPACING', `column spacing ${ys[i] - ys[i - 1]} != ${spacing}`, { x, y1: ys[i - 1], y2: ys[i] });
    }

    // ⑨ 点在所属框内并留 margin；线段/器件点由调用者展开传入
    function assertInsideBox(points = [], box, margin = 0, scope = 'box') {
      for (const p of points) {
        if (Number(p.x) < box.x1 + margin || Number(p.x) > box.x2 - margin
          || Number(p.y) < box.y1 + margin || Number(p.y) > box.y2 - margin) {
          err('OUTSIDE_BOX', `${scope} point ${p.label || ''} (${p.x},${p.y}) outside [${box.x1 + margin},${box.y1 + margin}..${box.x2 - margin},${box.y2 - margin}]`);
        }
      }
    }

    return {
      errors, warnings, err, warn, assertGridPoints, assertWireGroups, assertWireConflicts,
      assertCoincidence, assertSymbols, assertOrientations, assertLabels, assertColumn, assertInsideBox,
      summary: () => ({ ok: errors.length === 0, errors, warnings }),
    };
  }

  return { createPreflight, pointOnSegment, collinearOverlap, onGrid, normRot };
});
