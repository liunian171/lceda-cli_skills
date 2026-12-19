/**
 * check-coincide.js —— 布局规范 P53 只读检查：引脚端点两两、网络标签两两是否坐标重合
 *
 * 规范：任意两个元件引脚端点之间、任意两个网络标签之间，不得 Δx=0 且 Δy=0
 *       （仅共行或共列 —— 单轴为 0 —— 允许）。
 * 判据：|dx|<=TOL 且 |dy|<=TOL 即违规。TOL 默认 0.01（栅格 10 单位下的容差）。
 *
 * 用法：
 *   lceda-pro invoke --session <sid> --code-file scripts/audit/check-coincide.js \
 *     [--args '{"tol":0.01,"includeSymbols":true}']
 * 只读：不调用任何写接口。
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
// 可选：--args '{"pageUuid":"...","projectId":"..."}' 先激活目标页（CLI 上下文默认激活页可能与目标页不同）
if (args.pageUuid && args.projectId) {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const TAB = String(args.pageUuid) + '@' + String(args.projectId);
  await eda.dmt_EditorControl.openDocument(String(args.pageUuid)).catch(() => null);
  await eda.dmt_EditorControl.waitForDocumentReady(TAB, 20000).catch(() => null);
  await eda.dmt_EditorControl.activateDocument(TAB).catch(() => null);
  await sleep(1200);
}
const TOL = Number.isFinite(Number(args.tol)) ? Number(args.tol) : 0.01;
const INCLUDE_SYMBOLS = args.includeSymbols !== false;

const comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
const pins = [];
for (const c of comps) {
  const id = (() => { try { return c.getState_PrimitiveId(); } catch (e) { return c.primitiveId; } })();
  let des = null, name = null;
  try { des = c.getState_Designator(); } catch (e) {}
  try { name = c.getState_Name(); } catch (e) {}
  const isSymbol = !des && !!(name && /^(?:\+|-|[A-Za-z0-9_]+)$/.test(String(name)) && name !== '');
  if (!INCLUDE_SYMBOLS && !des) continue;
  let ps = [];
  try { ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || []; } catch (e) {}
  for (const p of ps) {
    pins.push({
      comp: id, ref: des || String(name || id), isSymbol: !des,
      pin: String(p.pinNumber ?? p.number ?? ''), pinName: p.pinName || p.name || null,
      x: Number(p.x), y: Number(p.y),
    });
  }
}

const wiresRaw = (await eda.sch_PrimitiveWire.getAll().catch(() => [])) || [];
const wireIds = new Set(wiresRaw.map((w) => { try { return w.getState_PrimitiveId ? w.getState_PrimitiveId() : w.primitiveId; } catch (e) { return w.primitiveId; } }));
const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
const labels = attrs
  // 网络标签：Global Net Name（挂在电源符号上）或 parent 指向导线的 Name；排除 parent 为器件的同名器件属性（x/y=0 占位）
  .filter((a) => ((a.key === 'Global Net Name') || (a.key === 'Name' && wireIds.has(a.parentPrimitiveId))) && a.value != null && String(a.value) !== '' && !String(a.value).startsWith('='))
  .map((a) => ({
    id: a.primitiveId, key: a.key, text: String(a.value), parent: a.parentPrimitiveId || null,
    x: Number(a.x), y: Number(a.y),
  }))
  .filter((l) => Number.isFinite(l.x) && Number.isFinite(l.y));

const near = (a, b) => Math.abs(a - b) <= TOL;
const pinCoin = [];
for (let i = 0; i < pins.length; i++) {
  for (let j = i + 1; j < pins.length; j++) {
    if (pins[i].comp === pins[j].comp) continue; // 同一器件内部引脚不参与
    if (near(pins[i].x, pins[j].x) && near(pins[i].y, pins[j].y)) {
      pinCoin.push({ a: pins[i].ref + '.' + pins[i].pin, b: pins[j].ref + '.' + pins[j].pin, compA: pins[i].comp, compB: pins[j].comp, x: pins[i].x, y: pins[i].y });
    }
  }
}
const labelCoin = [];
for (let i = 0; i < labels.length; i++) {
  for (let j = i + 1; j < labels.length; j++) {
    if (near(labels[i].x, labels[j].x) && near(labels[i].y, labels[j].y)) {
      labelCoin.push({ a: { id: labels[i].id, key: labels[i].key, text: labels[i].text, parent: labels[i].parent }, b: { id: labels[j].id, key: labels[j].key, text: labels[j].text, parent: labels[j].parent }, x: labels[i].x, y: labels[j].y });
    }
  }
}

// 共行/共列（仅单轴为 0）只做统计，不算违规
let sameXAxisOnly = 0, sameYAxisOnly = 0;
for (let i = 0; i < pins.length; i++) for (let j = i + 1; j < pins.length; j++) {
  if (pins[i].comp === pins[j].comp) continue;
  if (near(pins[i].x, pins[j].x) && !near(pins[i].y, pins[j].y)) sameXAxisOnly++;
  if (!near(pins[i].x, pins[j].x) && near(pins[i].y, pins[j].y)) sameYAxisOnly++;
}

return {
  ok: pinCoin.length === 0 && labelCoin.length === 0,
  tol: TOL,
  pinCount: pins.length,
  labelCount: labels.length,
  pinCoincidences: pinCoin,
  labelCoincidences: labelCoin,
  allowedAxisAligned: { pinSameXOnly: sameXAxisOnly, pinSameYOnly: sameYAxisOnly },
};
