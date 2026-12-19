// v8-fix6: 挪开压线的两个器件文字（R1 Name / R2 Designator / R2 Name），只改属性位置，不动几何
const moves = [
  { id: '4d00a1e29a25136d', x: 103, y: 372, why: 'R1 Name 22Ω 原 (110,375) 与 UD_N 线 y=380 相压' },
  { id: '0f26a2c35d853668', x: 162, y: 364, why: 'R2 Designator 原 (190,385) 与 USB_DP 线 y=390 相压' },
  { id: '0fbc26c93fdaecc3', x: 190, y: 364, why: 'R2 Name 22Ω 给位号让位，从 (190,365) 挪到体下方' }
];
const out = { moved: [], err: [] };
for (const m of moves) {
  try {
    const r = await eda.sch_PrimitiveAttribute.modify(m.id, { x: m.x, y: m.y });
    out.moved.push({ id: m.id, x: m.x, y: m.y, r: JSON.stringify(r) });
  } catch (e) { out.err.push(m.id + ': ' + String((e && e.message) || e).slice(0, 120)); }
}
await new Promise((r) => setTimeout(r, 1500));
const attrs = (await eda.sch_PrimitiveAttribute.getAll()) || [];
out.after = attrs.filter((a) => moves.some((m) => m.id === a.primitiveId)).map((a) => ({ id: a.primitiveId, key: a.key, val: a.value, x: a.x, y: a.y }));
try { await eda.sch_Document.save(); out.saved = true; } catch (e) { out.saveErr = String((e && e.message) || e); }
return out;
