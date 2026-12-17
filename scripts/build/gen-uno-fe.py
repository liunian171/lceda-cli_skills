import json

p = json.load(open('design/uno-plan.json'))
stubs = [[s['ref'], s['pin'], s['net'], s['x1'], s['y1'], s['x2'], s['y2']] for s in p['stubs']]
print('stubs', len(stubs))

js = """// 自动生成：UNO R3 前端导线重建（front-end sch_PrimitiveWire.create，可持久化，替代 build-b 的 Source add）
const STUBS = __STUBS__;
const out = { tag: 'fe-build', total: STUBS.length, created: 0, errors: [], skip: [] };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
try {
  const before = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.wireBefore = before.length;
  if (before.length > 0) { out.skip.push('ALREADY_HAS_WIRES:' + before.length); return out; }
  for (let i = 0; i < STUBS.length; i++) {
    const [ref, pin, net, x1, y1, x2, y2] = STUBS[i];
    try {
      const w = await eda.sch_PrimitiveWire.create([[x1, y1, x2, y2]], net);
      if (w && w.primitiveId) out.created++;
      else out.errors.push({ i, ref, pin, net, ret: String(w).slice(0, 120) });
    } catch (e) { out.errors.push({ i, ref, pin, net, err: String(e).slice(0, 160) }); }
    if (i % 20 === 19) await sleep(100);
  }
  await sleep(1000);
  await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
  const after = (await eda.sch_PrimitiveWire.getAll()) || [];
  out.wireAfter = after.length;
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 160));
  await sleep(1500);
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 160));
  out.drcN = Array.isArray(drc) ? drc.length : null;
  out.drcRules = Array.isArray(drc) ? drc.slice(0, 10).map((e) => e.rule || e.type) : null;
} catch (e) { out.err = String(e).slice(0, 300); }
return out;
""".replace('__STUBS__', json.dumps(stubs, ensure_ascii=False, separators=(',', ':')))
open('scripts/build/uno-r3-fe-rebuild.js', 'w', encoding='utf-8', newline='\n').write(js)
print('written', len(js))
