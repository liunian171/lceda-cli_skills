// 统一设置文本样式：主标题蓝色 18 号，功能块标题橙色 14 号
const T = [
  ['6446d5ba513757f8', '#1E90FF', 18],
  ['fe86cb153dbfae19', '#FFA500', 14],
  ['2cb115cca1a01462', '#FFA500', 14],
  ['c96ccb31e1b33687', '#FFA500', 14],
  ['3917620a37967c31', '#FFA500', 14],
  ['d4533d1d161d07c6', '#FFA500', 14],
  ['4257a50dfcc24e1f', '#FFA500', 14],
  ['6145af6309149a06', '#FFA500', 14],
  ['d8fd1b9124912213', '#FFA500', 14],
];
const out = [];
for (const [id, c, s] of T) {
  await eda.sch_PrimitiveText.modify(id, { textColor: c, fontSize: s, bold: true });
  const g = await eda.sch_PrimitiveText.get(id);
  out.push({ id, color: g.getState_TextColor(), size: g.getState_FontSize() });
}
return out;
