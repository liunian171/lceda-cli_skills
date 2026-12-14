// 改网络标签的对齐模式（文字相对锚点的展开方向）
// 前端画布类接口：getAll 拿到的对象上直接 setState_AlignMode + done()
// 枚举 ESCH_PrimitiveTextAlignMode: 1 左上 2 左中 3 左下 4 中上 5 中心 6 中下 7 右上 8 右中 9 右下
// 用法: --args '{"id":"58051299ed6cb3e9","align":1}'
const args = (typeof __CLI__ !== 'undefined' && __CLI__.args) || {};
const ID = args.id;
const MODE = args.align;

const attrs = await eda.sch_PrimitiveAttribute.getAll();
const a = attrs.find((x) => x.primitiveId === ID);
if (!a) return { ok: false, stage: 'find', id: ID, total: attrs.length };

const before = {
  id: ID, key: a.key, value: a.value, x: a.x, y: a.y,
  align: (() => { try { return a.getState_AlignMode(); } catch (e) { return 'ERR:' + e; } })(),
  fontSize: (() => { try { return a.getState_FontSize(); } catch (e) { return 'ERR'; } })(),
  rotation: (() => { try { return a.getState_Rotation(); } catch (e) { return 'ERR'; } })(),
};

let setRet = null, doneRet = null, err = null;
try {
  setRet = a.setState_AlignMode(MODE);
  doneRet = await a.done();
} catch (e) { err = String(e).slice(0, 300); }

await new Promise((r) => setTimeout(r, 1200));

// 回读
const after = await eda.sch_PrimitiveAttribute.getAll();
const b = after.find((x) => x.primitiveId === ID);
const now = b ? {
  x: b.x, y: b.y,
  align: (() => { try { return b.getState_AlignMode(); } catch (e) { return 'ERR'; } })(),
} : null;

return { id: ID, wantAlign: MODE, before, setRet, doneRet, err, after: now, changed: !!now && now.align === MODE };
