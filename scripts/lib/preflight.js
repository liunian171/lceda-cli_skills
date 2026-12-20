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

  // L-077: netflag body half-plane direction in EDA world coordinates (y grows upward on screen).
  // rot0: Power body extends +y (pin at bottom); all Ground-like flags extend -y (pin at top).
  // rot 90/180/270 rotate the base vector by R_ccw(rot): R90(x,y)=(-y,x), R180=(-x,-y), R270=(y,-x).
  function flagBodyDir(type, rot) {
    const base = type === 'Power' ? [0, 1] : [0, -1];
    const r = normRot(rot);
    if (r === 90) return [-base[1], base[0]];
    if (r === 180) return [base[0] === 0 ? 0 : -base[0], base[1] === 0 ? 0 : -base[1]];
    if (r === 270) return [base[1], base[0] === 0 ? 0 : -base[0]];
    return base;
  }

  function isGroundNetName(name) {
    const s = String(name == null ? '' : name).toUpperCase();
    return /GND|VSS|GROUND|EARTH/.test(s);
  }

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
      const wireGroups = arguments.length >= 4 && Array.isArray(arguments[3]) ? arguments[3] : null;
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
      // L-077 ⑩: when wire groups are supplied, the flag body must face away from every incoming wire segment.
      // Backward compatibility: 3-argument callers keep the old behaviour (no direction check).
      if (wireGroups) assertFlagDirections(flags, wireGroups);
    }

    function groupSegs(g) {
      return Array.isArray(g && g.segs) ? g.segs : (Array.isArray(g && g.segments) ? g.segments : []);
    }
    function compRef(c) {
      if (!c) return '';
      if (c.ref != null) return String(c.ref);
      if (c.des != null) return String(c.des);
      if (c.designator != null) return String(c.designator);
      return '';
    }
    function buildPinNets(nets) {
      const map = {};
      if (Array.isArray(nets)) {
        for (const n of (nets || [])) {
          if (!n) continue;
          const name = n.name == null ? '' : String(n.name);
          if (!name) continue;
          for (const m of (n.members || [])) if (m != null && m !== '') map[String(m)] = name;
        }
      } else if (nets && typeof nets === 'object') {
        for (const k of Object.keys(nets)) {
          const v = nets[k];
          if (v == null || v === '') continue;
          map[String(k)] = Array.isArray(v) ? (v.length ? String(v[0]) : '') : String(v);
          if (map[String(k)] === '') delete map[String(k)];
        }
      }
      return map;
    }

    // L-077 ⑩: netflag body half-plane must not contain the incoming wire (any segment of the same-net group).
    // Criterion for a vertical incoming segment P->A: sign(P.y - A.y) == sign(bodyDir.y) => overlap.
    // (A wire below the anchor, P.y < A.y, is on the -y side; Power rot0 body is on the +y side => OK.)
    // Horizontal incoming segments are only checked against non-vertical body vectors (rot 90/270).
    function assertFlagDirections(flags = [], wireGroups = []) {
      const gs = Array.isArray(wireGroups) ? wireGroups : [];
      for (const f of flags) {
        if (!f) continue;
        const ax = Number(f.x), ay = Number(f.y);
        if (!Number.isFinite(ax) || !Number.isFinite(ay)) continue;
        const b = flagBodyDir(f.type, f.rot);
        for (const g of gs) {
          if (!g) continue;
          if (f.net != null && g.net != null && String(f.net) !== String(g.net)) continue;
          const segs = groupSegs(g);
          for (let si = 0; si < segs.length; si++) {
            const s = segs[si];
            if (!Array.isArray(s) || s.length < 4) continue;
            const x1 = Number(s[0]), y1 = Number(s[1]), x2 = Number(s[2]), y2 = Number(s[3]);
            let px, py;
            if (Math.abs(x1 - ax) < EPS && Math.abs(y1 - ay) < EPS) { px = x2; py = y2; }
            else if (Math.abs(x2 - ax) < EPS && Math.abs(y2 - ay) < EPS) { px = x1; py = y1; }
            else continue;
            const dx = px - ax, dy = py - ay;
            if (Math.abs(dx) < EPS && Math.abs(dy) < EPS) continue;
            let overlaps = false;
            if (Math.abs(dx) < EPS) {
              if (b[1] !== 0 && Math.sign(dy) === Math.sign(b[1])) overlaps = true;
            } else if (Math.abs(dy) < EPS) {
              if (b[0] !== 0 && Math.sign(dx) === Math.sign(b[0])) overlaps = true;
            }
            if (overlaps) {
              err('FLAG_BODY_OVERLAPS_WIRE', `flag ${f.key || f.net} (${f.type} rot${normRot(f.rot)}) body overlaps incoming wire of group ${g.key || '?'} seg[${si}] at (${ax},${ay})`, {
                flag: f.key || f.net, type: f.type, rot: normRot(f.rot), anchor: { x: ax, y: ay },
                bodyDir: { x: b[0], y: b[1] }, wire: g.key, seg: si, incomingFrom: { x: px, y: py },
              });
            }
          }
        }
      }
    }

    // L-077: no wire segment may directly join two different pins of the same component (EDA drops such a segment).
    function assertSameComponentPinSegments(groups = [], comps = []) {
      const at = new Map();
      for (const c of (comps || [])) {
        if (!c) continue;
        const ref = compRef(c);
        for (const p of (c.worldPins || c.pins || [])) {
          if (!p || p.x == null || p.y == null) continue;
          const k = KEY(p.x, p.y);
          if (!at.has(k)) at.set(k, []);
          at.get(k).push({ ref, pin: String(p.n) });
        }
      }
      for (const g of (groups || [])) {
        const segs = groupSegs(g);
        for (let i = 0; i < segs.length; i++) {
          const s = segs[i];
          if (!Array.isArray(s) || s.length < 4) continue;
          const a = at.get(KEY(s[0], s[1])) || [];
          const b = at.get(KEY(s[2], s[3])) || [];
          for (const pa of a) for (const pb of b) {
            if (pa.ref === pb.ref && pa.pin !== pb.pin) {
              err('SAME_COMPONENT_PIN_SHORT', `wire group ${g.key || '?'} seg[${i}] directly connects ${pa.ref}.${pa.pin} to ${pb.ref}.${pb.pin} on the same component (EDA discards this segment)`, {
                group: g.key, seg: i, ref: pa.ref, pins: [pa.pin, pb.pin],
              });
            }
          }
        }
      }
    }

    // L-077 ⑫: capacitor polarity is decided by world pins + nets, not by rotation alone.
    // When one pin is on a ground-class net and another pin is on a non-ground net, the non-ground pin
    // must be vertically above the ground pin (world y greater) and both pins must share x.
    function assertCapPolarity(comps = [], nets = [], groundNets = null) {
      const pinNets = buildPinNets(nets);
      const explicitGround = new Set();
      if (groundNets instanceof Set || Array.isArray(groundNets)) for (const n of groundNets) explicitGround.add(String(n));
      const isGround = (name) => isGroundNetName(name) || explicitGround.has(String(name));
      for (const c of (comps || [])) {
        if (!c) continue;
        const kind = String(c.kind == null ? '' : c.kind).toLowerCase();
        if (!(kind === 'cap' || kind === 'capacitor' || kind === 'decoupling_cap')) continue;
        const ref = compRef(c);
        const pins = (c.worldPins || []).filter((p) => p && Number.isFinite(Number(p.x)) && Number.isFinite(Number(p.y)));
        if (pins.length < 2) continue;
        for (const gp of pins) {
          const gnet = pinNets[`${ref}.${gp.n}`];
          if (!gnet || !isGround(gnet)) continue;
          for (const np of pins) {
            if (np === gp || String(np.n) === String(gp.n)) continue;
            const nnet = pinNets[`${ref}.${np.n}`];
            if (!nnet || isGround(nnet)) continue;
            if (Math.abs(Number(np.x) - Number(gp.x)) > EPS) {
              err('CAP_NOT_VERTICAL', `cap ${ref}: non-ground pin ${np.n} (${nnet}) and ground pin ${gp.n} (${gnet}) do not share the same x (world pins must be vertical)`, {
                ref, nonGroundPin: { n: String(np.n), x: Number(np.x), y: Number(np.y), net: nnet },
                groundPin: { n: String(gp.n), x: Number(gp.x), y: Number(gp.y), net: gnet },
              });
            }
            if (Number(np.y) <= Number(gp.y) + EPS) {
              err('CAP_POLARITY_REVERSED', `cap ${ref}: non-ground pin ${np.n} (${nnet}) y=${np.y} must be ABOVE ground pin ${gp.n} (${gnet}) y=${gp.y}`, {
                ref, nonGroundPin: { n: String(np.n), x: Number(np.x), y: Number(np.y), net: nnet },
                groundPin: { n: String(gp.n), x: Number(gp.x), y: Number(gp.y), net: gnet },
              });
            }
          }
        }
      }
    }

    // L-077 ⑬: explicit no-connect pins must reference existing pins, must not be in any net,
    // and no wire may touch their world pin position.
    function assertNcPins(comps = [], nets = [], ncPins = [], groups = []) {
      const pinNets = buildPinNets(nets);
      const list = Array.isArray(ncPins) ? ncPins : (ncPins instanceof Set ? [...ncPins] : []);
      const pinPos = new Map();
      for (const c of (comps || [])) {
        if (!c) continue;
        const ref = compRef(c);
        for (const p of (c.worldPins || [])) {
          if (!p || p.x == null || p.y == null) continue;
          pinPos.set(`${ref}.${p.n}`, { x: Number(p.x), y: Number(p.y) });
        }
      }
      const seen = new Set();
      for (const raw of list) {
        const k = String(raw);
        if (seen.has(k)) { err('NC_PIN_DUPLICATE', `ncPins lists ${k} more than once`); continue; }
        seen.add(k);
        const parts = k.split('.');
        if (parts.length !== 2 || !parts[0] || !parts[1]) {
          err('NC_PIN_FORMAT', `ncPins entry ${k} must be "REF.pin"`);
          continue;
        }
        if (pinPos.size && !pinPos.has(k)) {
          err('NC_UNKNOWN_PIN', `ncPins entry ${k} does not match any component pin`, { pin: k });
          continue;
        }
        if (Object.prototype.hasOwnProperty.call(pinNets, k)) {
          err('NC_PIN_IN_NET', `ncPins entry ${k} is also a member of net ${pinNets[k]}`, { pin: k, net: pinNets[k] });
        }
        const pos = pinPos.get(k);
        if (pos) {
          for (const g of (groups || [])) {
            const segs = groupSegs(g);
            let touched = false;
            for (const s of segs) {
              if (Array.isArray(s) && s.length >= 4 && pointOnSegment(pos, s)) { touched = true; break; }
            }
            if (touched) err('NC_PIN_ON_WIRE', `NC pin ${k} @(${pos.x},${pos.y}) is touched by wire group ${g.key || '?'}`, { pin: k, wire: g.key });
          }
        }
      }
    }

    // L-077 ⑬: internal-short metadata ([["1","2"],["3","4"]]): at most one pin per group may be in nets;
    // every other pin of the group must be explicitly NC; a single wire group must not touch two group pins.
    function assertInternalShortPins(comps = [], nets = [], ncPins = [], groups = []) {
      const pinNets = buildPinNets(nets);
      const ncSet = new Set((Array.isArray(ncPins) ? ncPins : (ncPins instanceof Set ? [...ncPins] : [])).map(String));
      for (const c of (comps || [])) {
        if (!c) continue;
        const meta = c.internalConnectedPins;
        if (!Array.isArray(meta) || meta.length === 0) continue;
        const ref = compRef(c);
        const worldPins = (c.worldPins || []).filter((p) => p && p.x != null && p.y != null);
        const posByPin = new Map(worldPins.map((p) => [String(p.n), { x: Number(p.x), y: Number(p.y) }]));
        const seenPins = new Set();
        for (let gi = 0; gi < meta.length; gi++) {
          const rawGroup = meta[gi];
          if (!Array.isArray(rawGroup) || rawGroup.length < 2) {
            err('INTERNAL_SHORT_BAD_META', `component ${ref}: internalConnectedPins[${gi}] must be an array of at least 2 pin numbers`, { ref, group: rawGroup });
            continue;
          }
          const grp = rawGroup.map(String);
          let bad = false;
          for (const p of grp) {
            if (seenPins.has(p)) { err('INTERNAL_SHORT_BAD_META', `component ${ref}: pin ${p} appears more than once in internalConnectedPins`, { ref, pin: p }); bad = true; }
            seenPins.add(p);
            if (worldPins.length && !posByPin.has(p)) { err('INTERNAL_SHORT_UNKNOWN_PIN', `component ${ref}: internalConnectedPins references unknown pin ${p}`, { ref, pin: p }); bad = true; }
          }
          if (bad) continue;
          const connected = grp.filter((p) => Object.prototype.hasOwnProperty.call(pinNets, `${ref}.${p}`) && pinNets[`${ref}.${p}`]);
          if (connected.length > 1) {
            err('INTERNAL_SHORT_MULTIPLE_CONNECTED', `component ${ref}: internal-short group [${grp.join(',')}] has ${connected.length} pins in nets (${connected.join(',')}); wire ONE representative pin and mark the others NC`, {
              ref, group: grp, connected: connected.map((p) => `${ref}.${p}`), nets: connected.map((p) => pinNets[`${ref}.${p}`]),
            });
          }
          for (const p of grp) {
            const inNet = connected.indexOf(p) >= 0;
            const isNc = ncSet.has(`${ref}.${p}`);
            if (!inNet && !isNc) {
              err('INTERNAL_SHORT_PIN_NOT_NC', `component ${ref}: internal-short pin ${p} is neither connected nor explicitly NC (add ${ref}.${p} to ncPins)`, { ref, group: grp, pin: `${ref}.${p}` });
            }
          }
          for (const g of (groups || [])) {
            const segs = groupSegs(g);
            const hits = grp.filter((p) => {
              const wp = posByPin.get(p);
              return !!wp && segs.some((s) => Array.isArray(s) && s.length >= 4 && pointOnSegment(wp, s));
            });
            if (hits.length > 1) {
              err('INTERNAL_SHORT_SAME_WIRE_GROUP', `wire group ${g.key || '?'} touches ${hits.length} pins (${hits.join(',')}) of internal-short group [${grp.join(',')}] on ${ref}`, { ref, group: grp, pins: hits, wire: g.key });
            }
          }
        }
      }
    }

    // L-077 ⑪/⑭: a wire group with exactly ONE component pin and ONE netflag must be one straight
    // segment (length >= 20). Bent single-pin/single-flag groups are errors (FLAG_UNNECESSARY_DOGLEG).
    // Other multi-segment groups (multi-pin trees) are allowed by topology; a missing/cosmetic note warns.
    function assertFlagStubs(flags = [], groups = [], comps = []) {
      const pinKeys = new Map();
      for (const c of (comps || [])) {
        if (!c) continue;
        const ref = compRef(c);
        for (const p of (c.worldPins || c.pins || [])) {
          if (!p || p.x == null || p.y == null) continue;
          pinKeys.set(KEY(p.x, p.y), `${ref}.${p.n}`);
        }
      }
      for (const g of (groups || [])) {
        const segs = groupSegs(g);
        if (!segs.length) continue;
        const ep = new Set();
        for (const s of segs) {
          if (Array.isArray(s) && s.length >= 4) { ep.add(KEY(s[0], s[1])); ep.add(KEY(s[2], s[3])); }
        }
        const pinsAt = [];
        for (const k of ep) if (pinKeys.has(k) && pinsAt.indexOf(pinKeys.get(k)) < 0) pinsAt.push(pinKeys.get(k));
        const flagsAt = (flags || []).filter((f) => f && ep.has(KEY(f.x, f.y)) && (f.net == null || g.net == null || String(f.net) === String(g.net)));
        const singlePin = pinsAt.length === 1, singleFlag = flagsAt.length === 1;
        if (segs.length > 1) {
          if (singlePin && singleFlag) {
            err('FLAG_UNNECESSARY_DOGLEG', `wire group ${g.key || '?'} connects single pin ${pinsAt[0]} to single flag ${flagsAt[0].key || flagsAt[0].net} with ${segs.length} segments; use ONE straight segment (rule 15)`, {
              group: g.key, pin: pinsAt[0], flag: flagsAt[0].key || null, segments: segs.length,
            });
          } else {
            const note = String(g.note == null ? '' : g.note).trim();
            const allowed = /(避障|障碍|多脚|汇树|分支|合流|母线|共用|拓扑|绕行|avoid|obstacle|branch|tree|bus|topology)/i.test(note);
            const banned = /(对齐|美观|躲字|好看|align|aesthetic)/i.test(note);
            if (!note) warn('DOGLEG_NOTE_MISSING', `wire group ${g.key || '?'} has ${segs.length} segments; document the allowed reason (rule 15 ①~④) in wires[].note`, { group: g.key });
            else if (!allowed && banned) warn('DOGLEG_NOTE_WEAK', `wire group ${g.key || '?'} note "${note}" is only cosmetic; cite a topology/obstacle reason (rule 15 ①~④)`, { group: g.key, note });
          }
        } else if (singlePin && singleFlag) {
          const s = segs[0];
          const len = Math.abs(Number(s[2]) - Number(s[0])) + Math.abs(Number(s[3]) - Number(s[1]));
          if (len < 20 - EPS) {
            err('FLAG_STUB_TOO_SHORT', `wire group ${g.key || '?'}: single pin ${pinsAt[0]} -> flag ${flagsAt[0].key || flagsAt[0].net} length ${len} < 20`, { group: g.key, pin: pinsAt[0], length: len });
          }
        }
      }
    }

    // =====================================================================
    // L-079 新增生成期断言（AGENTS 19 ⑯~⑲）
    // =====================================================================
    const CAP_KINDS = ['cap', 'capacitor', 'decoupling_cap'];
    const isCapComp = (c) => !!c && CAP_KINDS.indexOf(String(c.kind == null ? '' : c.kind).toLowerCase()) >= 0;
    const isGroundFlag = (f) => !!f && f.type && f.type !== 'Power';

    // ⑯ 网络标签文字净空。CLI 没有字符度量（P45），这里用与 P45 同口径的近似框：
    //    fontSize=null（默认）≈10 单位高，字符宽≈4.6×字号/10，锚点左下（alignMode null ≡ 3，L-079 实测）。
    //    只估 rot 0 的水平标签；rot 90/270 需像素法/渲染目检。
    //    命中：标签文字框覆盖器件引脚点 / 与器件体（world pin 外接框外扩 bodyPad）相交 / 两标签文字框相交。
    const LABEL_FONT_DEFAULT = 10;
    const LABEL_CHAR_W = 4.6;
    function labelTextBox(label) {
      const rot = normRot(label && label.rot);
      if (rot === 90 || rot === 270) return null;
      const fs = Number(label.fontSize) > 0 ? Number(label.fontSize) : LABEL_FONT_DEFAULT;
      const k = fs / LABEL_FONT_DEFAULT;
      const txt = String(label.text != null ? label.text : (label.net != null ? label.net : ''));
      const w = Math.max(1, txt.length) * LABEL_CHAR_W * k;
      const h = LABEL_FONT_DEFAULT * k;
      const x = Number(label.x), y = Number(label.y);
      if (!Number.isFinite(x) || !Number.isFinite(y)) return null;
      return { x0: x, y0: y, x1: x + w, y1: y + h };
    }
    function rectsOverlapPositive(a, b) {
      return Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0) > EPS
        && Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0) > EPS;
    }
    function assertLabelClearance(labels = [], comps = [], opts = {}) {
      const pad = Number.isFinite(Number(opts.bodyPad)) ? Number(opts.bodyPad) : 4;
      const boxes = [];
      (labels || []).forEach((l, i) => {
        const b = labelTextBox(l);
        if (b) boxes.push({ l, b, name: String(l.text != null ? l.text : (l.net != null ? l.net : '#' + i)) });
      });
      for (let i = 0; i < boxes.length; i++) {
        for (let j = i + 1; j < boxes.length; j++) {
          if (!rectsOverlapPositive(boxes[i].b, boxes[j].b)) continue;
          err('LABEL_TEXT_OVERLAPS_LABEL', `label "${boxes[i].name}" @(${boxes[i].l.x},${boxes[i].l.y}) text box overlaps label "${boxes[j].name}" @(${boxes[j].l.x},${boxes[j].l.y})`, { a: boxes[i].name, b: boxes[j].name, boxA: boxes[i].b, boxB: boxes[j].b });
        }
      }
      for (const item of boxes) {
        const l = item.l, b = item.b, name = item.name;
        for (const c of (comps || [])) {
          if (!c) continue;
          const ref = compRef(c);
          const pins = (c.worldPins || c.pins || []).filter((p) => p && p.x != null && p.y != null);
          if (!pins.length) continue;
          const hit = pins.find((p) => Number(p.x) >= b.x0 - EPS && Number(p.x) <= b.x1 + EPS
            && Number(p.y) >= b.y0 - EPS && Number(p.y) <= b.y1 + EPS);
          if (hit) {
            err('LABEL_TEXT_OVERLAPS_PIN', `label "${name}" @(${l.x},${l.y}) text box [${b.x0}..${b.x1}, ${b.y0}..${b.y1}] covers pin ${ref}.${hit.n} @(${hit.x},${hit.y}); move the label to the far end / a free stub instead of the wire midpoint`, { label: name, labelAt: [Number(l.x), Number(l.y)], box: b, pin: `${ref}.${hit.n}` });
          }
          let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
          for (const p of pins) { const x = Number(p.x), y = Number(p.y); if (x < minX) minX = x; if (x > maxX) maxX = x; if (y < minY) minY = y; if (y > maxY) maxY = y; }
          const body = { x0: minX - pad, x1: maxX + pad, y0: minY - pad, y1: maxY + pad };
          if (rectsOverlapPositive(b, body)) {
            err('LABEL_TEXT_OVERLAPS_COMPONENT', `label "${name}" @(${l.x},${l.y}) text box [${b.x0}..${b.x1}, ${b.y0}..${b.y1}] overlaps component ${ref} pin hull [${minX}..${maxX}, ${minY}..${maxY}] +${pad} pad`, { label: name, labelAt: [Number(l.x), Number(l.y)], box: b, component: ref, pinHull: { x0: minX, x1: maxX, y0: minY, y1: maxY } });
          }
        }
      }
    }

    // ⑰ 电容共地节点：≥2 只电容的 GND 脚同排（同 y）共用一个 Ground flag 时，
    //    地符号必须落在两端电容 GND 引脚的水平中点并直落（整组线段都在该 y 上），
    //    不得把地符号放一侧端头再拐弯（L-079 用户反馈）。
    function assertCapGroundRow(flags = [], groups = [], comps = []) {
      const pinAt = new Map();
      for (const c of (comps || [])) {
        if (!c) continue;
        for (const p of (c.worldPins || [])) {
          if (!p || p.x == null || p.y == null) continue;
          pinAt.set(KEY(p.x, p.y), { ref: compRef(c), n: String(p.n), kind: String(c.kind == null ? '' : c.kind).toLowerCase() });
        }
      }
      for (const g of (groups || [])) {
        if (!g) continue;
        const segs = groupSegs(g);
        if (!segs.length) continue;
        const ep = new Set();
        for (const s of segs) { if (Array.isArray(s) && s.length >= 4) { ep.add(KEY(s[0], s[1])); ep.add(KEY(s[2], s[3])); } }
        const touched = [];
        for (const k of ep) { const t = pinAt.get(k); if (t) touched.push({ k, ref: t.ref, n: t.n, kind: t.kind }); }
        if (touched.length < 2 || !touched.every((t) => CAP_KINDS.indexOf(t.kind) >= 0)) continue;
        const gf = (flags || []).filter((f) => isGroundFlag(f) && ep.has(KEY(f.x, f.y))
          && (f.net == null || g.net == null || String(f.net) === String(g.net)));
        if (!gf.length) continue;
        const ys = touched.map((t) => Number(t.k.split(',')[1]));
        if (Math.max.apply(null, ys) - Math.min.apply(null, ys) > EPS) continue;
        const y = ys[0];
        const xs = touched.map((t) => Number(t.k.split(',')[0])).sort((a, b) => a - b);
        const mid = (xs[0] + xs[xs.length - 1]) / 2;
        const offRow = segs.filter((s) => Math.abs(Number(s[1]) - y) > EPS || Math.abs(Number(s[3]) - y) > EPS);
        if (offRow.length) {
          err('CAP_GND_NODE_DOGLEG', `wire group ${g.key || '?'} joins ${touched.length} capacitor GND pins on y=${y} but has ${offRow.length} off-row segment(s); keep the node row horizontal and drop the GND flag at the midpoint`, { group: g.key, net: g.net, y, segments: segs });
        }
        const centered = gf.some((f) => Math.abs(Number(f.x) - mid) <= EPS && Math.abs(Number(f.y) - y) <= EPS);
        if (!centered) {
          err('CAP_GND_FLAG_NOT_CENTERED', `GND flag for shared row ${touched.map((t) => t.ref).join('+')} must sit at the horizontal midpoint (${mid},${y}); found ${gf.map((f) => `(${f.x},${f.y})`).join(' ')}; center it between the caps instead of beside them`, { group: g.key, net: g.net, expected: { x: mid, y }, flags: gf.map((f) => ({ key: f.key, x: f.x, y: f.y })), caps: touched.map((t) => `${t.ref}.${t.n}@${t.k}`) });
        }
      }
    }

    // ⑱ 去耦电容须放在所连电源引脚的同侧（左引脚→左侧，右引脚→右侧，上/下同理），
    //    不得绕到 IC 下方/上方（L-079：U1.1=3V3 在左，C5/C6 却挂在 U1 下面）。
    //    powerNets 取 flags 里 type=Power 的网；chip = 同网且 worldPins≥4 的器件；侧由 chip 引脚外接框判定。
    function assertDecouplingCapSide(comps = [], nets = [], flags = []) {
      const pinNets = buildPinNets(nets);
      const powerNets = new Set();
      for (const f of (flags || [])) if (f && f.type === 'Power' && f.net != null) powerNets.add(String(f.net));
      if (!powerNets.size) return;
      const list = comps || [];
      for (const c of list) {
        if (!isCapComp(c)) continue;
        const pins = (c.worldPins || []).filter((p) => p && p.x != null && p.y != null);
        if (pins.length < 2) continue;
        const ref = compRef(c);
        for (const p of pins) {
          const net = pinNets[`${ref}.${p.n}`];
          if (!net || !powerNets.has(net)) continue;
          for (const chip of list) {
            if (!chip || chip === c) continue;
            const cp = (chip.worldPins || []).filter((q) => q && q.x != null && q.y != null);
            if (cp.length < 4) continue;
            const chipRef = compRef(chip);
            const sameNet = cp.filter((q) => pinNets[`${chipRef}.${q.n}`] === net);
            if (!sameNet.length) continue;
            let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
            for (const q of cp) { const x = Number(q.x), y = Number(q.y); if (x < minX) minX = x; if (x > maxX) maxX = x; if (y < minY) minY = y; if (y > maxY) maxY = y; }
            const sides = new Set();
            for (const q of sameNet) {
              if (Math.abs(Number(q.x) - minX) <= EPS) sides.add('left');
              if (Math.abs(Number(q.x) - maxX) <= EPS) sides.add('right');
              if (Math.abs(Number(q.y) - minY) <= EPS) sides.add('bottom');
              if (Math.abs(Number(q.y) - maxY) <= EPS) sides.add('top');
            }
            if (!sides.size) continue;
            const cx = Number(c.x), cy = Number(c.y);
            const pos = new Set();
            if (cx < minX - EPS) pos.add('left');
            if (cx > maxX + EPS) pos.add('right');
            if (cy < minY - EPS) pos.add('bottom');
            if (cy > maxY + EPS) pos.add('top');
            const ok = [...sides].some((s) => pos.has(s));
            if (!ok) {
              err('DECOUPLING_CAP_WRONG_SIDE', `decoupling cap ${ref} (${net}) at (${cx},${cy}) is inside/on the wrong side of ${chipRef}; the ${net} pin(s) of ${chipRef} are on the ${[...sides].join('/')} side → put the cap(s) on that side of the IC (same rail row preferred), not under/around it`, { ref, net, component: chipRef, requiredSides: [...sides], actualSides: [...pos], chipPinHull: { minX, maxX, minY, maxY }, capAnchor: { x: cx, y: cy } });
            }
          }
        }
      }
    }

    // ⑲ 内部短接代表脚就近：每组只取一个脚入网（17），代表脚应取离该网其余成员质心最近的一只；
    //    若同组余脚（NC）离质心更近，说明代表脚选反了（L-079 SW1.1/1.3 应改右侧 2/4 脚）。
    //    用质心而不是「到任一其余脚最近」：否则 SW2.3 留在左侧时 SW1.3 会因靠近 SW2.3 被误判为更近。
    function assertInternalShortRepresentative(comps = [], nets = []) {
      const pinNets = buildPinNets(nets);
      const coord = new Map();
      for (const c of (comps || [])) {
        if (!c) continue;
        for (const p of (c.worldPins || [])) if (p && p.x != null && p.y != null) coord.set(`${compRef(c)}.${p.n}`, { x: Number(p.x), y: Number(p.y) });
      }
      const byNet = new Map();
      for (const k of Object.keys(pinNets)) {
        const n = pinNets[k];
        if (!byNet.has(n)) byNet.set(n, []);
        byNet.get(n).push(k);
      }
      for (const c of (comps || [])) {
        if (!c || !Array.isArray(c.internalConnectedPins)) continue;
        const ref = compRef(c);
        for (const grpRaw of c.internalConnectedPins) {
          if (!Array.isArray(grpRaw) || grpRaw.length < 2) continue;
          const grp = grpRaw.map(String);
          const connected = grp.filter((n) => pinNets[`${ref}.${n}`]);
          if (connected.length !== 1) continue;
          const cp = connected[0];
          const net = pinNets[`${ref}.${cp}`];
          const members = (byNet.get(net) || []).filter((k) => !k.startsWith(ref + '.') && coord.has(k));
          if (!members.length) continue;
          const pcp = coord.get(`${ref}.${cp}`);
          if (!pcp) continue;
          const cx = members.reduce((s, k) => s + coord.get(k).x, 0) / members.length;
          const cy = members.reduce((s, k) => s + coord.get(k).y, 0) / members.length;
          const dist = (p) => Math.abs(p.x - cx) + Math.abs(p.y - cy);
          const dc = dist(pcp);
          for (const alt of grp) {
            if (alt === cp) continue;
            const palt = coord.get(`${ref}.${alt}`);
            if (!palt) continue;
            const da = dist(palt);
            if (da < dc - EPS) {
              err('INTERNAL_SHORT_REPRESENTATIVE_NOT_NEAREST', `internal-short group [${grp.join(',')}] on ${ref} (net ${net}): connected pin ${cp} is ${dc} from the rest-of-net centroid (${cx},${cy}), but NC pin ${alt} is only ${da}; pick the nearer pin as representative and mark ${ref}.${cp} NC instead`, { ref, group: grp, net, connected: `${ref}.${cp}`, nearestNC: `${ref}.${alt}`, distConnected: dc, distNC: da, centroid: { x: cx, y: cy } });
              break;
            }
          }
        }
      }
    }

    // ⑳ 器件属性字号统一继承默认：Designator / Name 的 fontSize 必须为 null（L-079 C1/C2/C5 的 6.75 来自
    //    符号库显式样式，add 后原样继承；若显式非空即与同板其它器件字号不一致）。EDA 中 `modify(id,{fontSize:null})`
    //    可还原默认（副本探针实测）。
    function assertDefaultFont(attrs = [], opts = {}) {
      const defaultKeys = ['Designator', 'Name'];
      const keys = new Set((opts && opts.keys) || defaultKeys);
      const scope = (opts && opts.scope) || 'component';
      for (const a of (attrs || [])) {
        if (!a) continue;
        const key = String(a.key != null ? a.key : (typeof a.getState_Key === 'function' ? a.getState_Key() : ''));
        if (!keys.has(key)) continue;
        let fs;
        if (Object.prototype.hasOwnProperty.call(a, 'fontSize')) fs = a.fontSize;
        else if (typeof a.getState_FontSize === 'function') fs = a.getState_FontSize();
        if (fs !== null && fs !== undefined) {
          err('ATTR_FONT_NOT_DEFAULT', `${scope} ${key} attr ${a.primitiveId || a.id || ''} (value "${a.value != null ? a.value : ''}") has explicit fontSize ${fs}; component attributes must inherit default fontSize:null`, { attrId: a.primitiveId || a.id || null, key, value: a.value != null ? a.value : null, fontSize: fs, scope });
        }
      }
    }

    // ㉑ 同类开关网络布线风格一致（L-079 issue 6/7）：对带 internalConnectedPins 的开关、且带信号标签的 WIRE 组：
    //    a) 从开关代表脚引出的首段应朝向该网其余成员质心一侧（EN/IO9 应向右侧总线走，而不是从左侧绕入）；
    //    b) 各开关网络的标签相对最近三岔节点的方位必须一致（EN 与 IO9 的标签同在节点右侧）；
    //    c) 各开关网络在开关脚处的离开方向一致（同左或同右）。
    //    仅比较带标签的非地/非电源开关网络；单开关或无同族网络时不报。
    function assertSwitchNetStyle(groups = [], labels = [], comps = [], nets = []) {
      const pinNets = buildPinNets(nets);
      const coord = new Map();
      const switchPins = new Map();
      const switchRefs = new Set();
      for (const c of (comps || [])) {
        if (!c) continue;
        const ref = compRef(c);
        const isSwitch = Array.isArray(c.internalConnectedPins) && c.internalConnectedPins.length > 0;
        for (const p of (c.worldPins || [])) {
          if (!p || p.x == null || p.y == null) continue;
          const k = `${ref}.${p.n}`;
          coord.set(k, { x: Number(p.x), y: Number(p.y), ref, n: String(p.n) });
          if (isSwitch) { switchPins.set(KEY(p.x, p.y), { ref, n: String(p.n), x: Number(p.x), y: Number(p.y) }); switchRefs.add(ref); }
        }
      }
      if (!switchRefs.size) return;
      const byNet = new Map();
      for (const k of Object.keys(pinNets)) {
        const n = pinNets[k];
        if (!byNet.has(n)) byNet.set(n, []);
        byNet.get(n).push(k);
      }
      const sideOf = (dx, dy) => {
        if (Math.abs(dx) < EPS && Math.abs(dy) < EPS) return null;
        if (Math.abs(dx) >= Math.abs(dy)) return dx > 0 ? 'right' : 'left';
        return dy > 0 ? 'up' : 'down';
      };
      const entries = [];
      for (const g of (groups || [])) {
        if (!g) continue;
        const segs = groupSegs(g);
        if (!segs.length) continue;
        const lab = (labels || []).find((l) => l && l.wire === g.key)
          || (labels || []).find((l) => l && !l.wire && l.net === g.net)
          || (labels || []).find((l) => l && l.net === g.net);
        if (!lab) continue;
        const deg = new Map();
        const adj = new Map();
        for (const s of segs) {
          const a = KEY(s[0], s[1]), b = KEY(s[2], s[3]);
          deg.set(a, (deg.get(a) || 0) + 1); deg.set(b, (deg.get(b) || 0) + 1);
          if (!adj.has(a)) adj.set(a, []);
          if (!adj.has(b)) adj.set(b, []);
          adj.get(a).push({ x: Number(s[2]), y: Number(s[3]) });
          adj.get(b).push({ x: Number(s[0]), y: Number(s[1]) });
        }
        for (const [k, sp] of switchPins.entries()) {
          if (!deg.has(k)) continue;
          if (pinNets[`${sp.ref}.${sp.n}`] !== g.net) continue;
          const others = (byNet.get(g.net) || []).filter((m) => !m.startsWith(sp.ref + '.') && coord.has(m));
          if (!others.length) continue;
          const cx = others.reduce((sum, m) => sum + coord.get(m).x, 0) / others.length;
          const cy = others.reduce((sum, m) => sum + coord.get(m).y, 0) / others.length;
          const expectedSide = sideOf(cx - sp.x, cy - sp.y);
          const neighbors = adj.get(k) || [];
          const approachSides = neighbors.map((q) => sideOf(q.x - sp.x, q.y - sp.y)).filter(Boolean);
          if (expectedSide && approachSides.length && !approachSides.includes(expectedSide)) {
            err('SWITCH_NET_APPROACH_AGAINST_NET', `switch net ${g.net} leaves ${sp.ref}.${sp.n} @(${sp.x},${sp.y}) toward ${approachSides.join('/')}, but the rest of the net lies to the ${expectedSide}; route out of the switch pin on the side facing the other net members`, { group: g.key, net: g.net, pin: `${sp.ref}.${sp.n}`, expectedSide, approachSides, centroid: { x: cx, y: cy } });
          }
          const branchKeys = [...deg.entries()].filter(([, d]) => d >= 3).map(([kk]) => kk);
          let labelSide = null, nearestBranch = null;
          if (branchKeys.length) {
            let best = Infinity;
            for (const bk of branchKeys) {
              const [bx, by] = bk.split(',').map(Number);
              const d = Math.abs(Number(lab.x) - bx) + Math.abs(Number(lab.y) - by);
              if (d < best) { best = d; nearestBranch = { x: bx, y: by }; }
            }
            if (nearestBranch) labelSide = sideOf(Number(lab.x) - nearestBranch.x, Number(lab.y) - nearestBranch.y);
          }
          entries.push({ key: g.key, net: g.net, pin: `${sp.ref}.${sp.n}`, approachSide: approachSides[0] || null, labelSide, nearestBranch, label: { x: Number(lab.x), y: Number(lab.y) } });
          break; // one switch pin per group is enough
        }
      }
      if (entries.length < 2) return;
      const distinct = (prop) => [...new Set(entries.map((e) => e[prop]).filter(Boolean))];
      const aSides = distinct('approachSide');
      if (aSides.length > 1) {
        err('SWITCH_NET_APPROACH_SIDE_INCONSISTENT', `sibling switch nets leave their switch pins on different sides (${entries.map((e) => `${e.net}:${e.approachSide || '?'}`).join(', ')}); copy the same routing template from the switch pin outward`, { entries });
      }
      const lSides = distinct('labelSide');
      if (lSides.length > 1) {
        err('SWITCH_NET_LABEL_SIDE_INCONSISTENT', `sibling switch nets place their labels on different sides of the nearest branch junction (${entries.map((e) => `${e.net}:${e.labelSide || '?'}@${e.nearestBranch ? `(${e.nearestBranch.x},${e.nearestBranch.y})` : '?'}`).join(', ')}); put all sibling labels on the same side (e.g. right of the branch junction)`, { entries });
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
      assertFlagDirections, assertSameComponentPinSegments, assertCapPolarity, assertNcPins,
      assertInternalShortPins, assertFlagStubs,
      assertLabelClearance, assertCapGroundRow, assertDecouplingCapSide, assertInternalShortRepresentative,
      assertDefaultFont, assertSwitchNetStyle,
      summary: () => ({ ok: errors.length === 0, errors, warnings }),
    };
  }

  return { createPreflight, pointOnSegment, collinearOverlap, onGrid, normRot, flagBodyDir, isGroundNetName };
});
