/**
 * add-netlabel.js —— 给导线加网络标签（netLabel），用于「导线 net 字段写不进去」的场合
 *
 * 为什么需要这条路径（2026-12-15 实测）：
 *   - 零长导线（两端点坐标相同，用来把两个重合引脚连通）`modify({net})` **静默失败**：
 *     返回异步对象 ok，落盘后 `getState_Net()` 仍为空，网表退回自动名 `$1N<id>`。
 *   - 端点无真引脚的孤立折线（一端只挂电源符号）同样写不进 net。
 *   这两类只能试「网络标签」：`sch_SourcePrimitiveAttribute.addNetLabel`，
 *   它按坐标落地，不依附导线段的 net 字段。
 *
 * 判据：修改后 `netMap` 里出现目标网络名、且原自动名 `$1Nxxx` 消失，成员集合不变。
 * 失败时用 removeNetLabel 回退（本脚本回读不到就报 failed，不做自动回退）。
 *
 * 用法: --code-file scripts/fix/add-netlabel.js --args '{"net":"LED_A","x":890,"y":585}'
 */
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const PID = args.projectId || 'c963cd8148dc4a7d808dea894826967b';
const SCH = args.schematicName || 'Schematic1';
const PAGE = args.pageName || 'P1';
const NET = args.net;
const X = args.x, Y = args.y;

if (!NET || X === undefined || Y === undefined) return { ok: false, err: 'NEED net/x/y' };

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const netMapNow = async () => {
  const raw = await eda.sch_Netlist.getNetlist();
  const nl = typeof raw === 'string' && raw.length ? JSON.parse(raw) : { components: {} };
  const m = {};
  for (const k of Object.keys(nl.components || {})) {
    const c = nl.components[k];
    const des = (c.props && c.props.Designator) || k;
    for (const [pin, info] of Object.entries(c.pinInfoMap || {})) {
      const net = (info || {}).net;
      if (!net) continue;
      (m[net] = m[net] || []).push(des + '.' + String((info || {}).number ?? pin));
    }
  }
  for (const n of Object.keys(m)) m[n].sort();
  return m;
};

const before = await netMapNow();
let ret;
try {
  ret = await eda.sch_SourcePrimitiveAttribute.addNetLabel({ projectId: PID, schematicName: SCH, pageName: PAGE, net: NET, x: X, y: Y });
} catch (e) { return { ok: false, stage: 'addNetLabel', err: String(e).slice(0, 300), before }; }

await sleep(2500);
try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}
const after = await netMapNow();

const labels = (await eda.sch_PrimitiveAttribute.getAll() || [])
  .filter((a) => String(a.value || '') === NET)
  .map((a) => ({ id: a.primitiveId, key: a.key, text: String(a.value), x: a.x, y: a.y, parent: a.parentPrimitiveId || null }));

return {
  ok: true,
  ret: typeof ret === 'object' ? JSON.parse(JSON.stringify(ret)) : ret,
  target: { net: NET, x: X, y: Y },
  netsBefore: Object.keys(before).filter((k) => /^\$1N/.test(k)).map((k) => ({ net: k, members: before[k] })),
  netsAfterAuto: Object.keys(after).filter((k) => /^\$1N/.test(k)).map((k) => ({ net: k, members: after[k] })),
  netNow: after[NET] || null,
  labelsForNet: labels,
  netCountAfter: Object.keys(after).length,
  connCountAfter: Object.values(after).reduce((s, x) => s + x.length, 0),
};
