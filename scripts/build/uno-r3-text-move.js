// 文本位置微调（避开元件值与引脚标注）
const T = [
  ['6446d5ba513757f8', 40, 788],   // 主标题
  ['c96ccb31e1b33687', 55, 445],   // ③ 电源
  ['3917620a37967c31', 250, 545],  // ⑤ 复位/晶振
  ['d8fd1b9124912213', 940, 770],  // ⑦ 排针
];
const out = [];
for (const [id, x, y] of T) {
  await eda.sch_PrimitiveText.modify(id, { x, y });
  const g = await eda.sch_PrimitiveText.get(id);
  out.push({ id, x: g.getState_X(), y: g.getState_Y() });
}
return out;
