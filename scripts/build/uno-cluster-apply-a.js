// 自动生成：UNO R3 元件簇整理 A 步——删旧导线（FE delete）+ 移动全部器件（FE modify）
const MOVES = [{"id": "88ba925927f98b48", "ref": "C1", "x": 430, "y": 590}, {"id": "fed685fcb9abe34a", "ref": "C2", "x": 350, "y": 170}, {"id": "a4bda0ea62bf3cac", "ref": "C3", "x": 100, "y": 380}, {"id": "32e46a299efc3292", "ref": "C4", "x": 100, "y": 270}, {"id": "322736b9f4959871", "ref": "C5", "x": 890, "y": 600}, {"id": "36b1359f3c7c1c69", "ref": "C6", "x": 430, "y": 530}, {"id": "e4964c59dd2c8054", "ref": "C7", "x": 670, "y": 580}, {"id": "c418c2a936ae817b", "ref": "C8", "x": 480, "y": 170}, {"id": "a4725e7c7747b68c", "ref": "C9", "x": 620, "y": 170}, {"id": "c536c2c9879f7822", "ref": "D1", "x": 670, "y": 640}, {"id": "280e05fd932d6c8c", "ref": "J1", "x": 110, "y": 620}, {"id": "c6d258deefa80a87", "ref": "J2", "x": 870, "y": 330}, {"id": "3cd31184fec82fcb", "ref": "J3", "x": 950, "y": 330}, {"id": "7484c1d08db25070", "ref": "J4", "x": 1040, "y": 330}, {"id": "c96211969b900e5e", "ref": "J5", "x": 1120, "y": 330}, {"id": "df19e2f07471ae29", "ref": "J6", "x": 970, "y": 220}, {"id": "4b0c537525f53a42", "ref": "LED1", "x": 1070, "y": 720}, {"id": "72dca07e82013723", "ref": "LED2", "x": 1070, "y": 600}, {"id": "1d273715423c50cf", "ref": "R1", "x": 230, "y": 700}, {"id": "d84e9c782df9da41", "ref": "R2", "x": 230, "y": 650}, {"id": "1b1a6c83e4aa5e08", "ref": "R3", "x": 230, "y": 600}, {"id": "9cb81992f3adfcbd", "ref": "R4", "x": 230, "y": 550}, {"id": "3d574f503a8d2f9e", "ref": "R5", "x": 890, "y": 650}, {"id": "fe1e6f85f1d6abb8", "ref": "R6", "x": 1070, "y": 650}, {"id": "db0308e21867f071", "ref": "R7", "x": 1070, "y": 540}, {"id": "a0cb6f2430e5a60f", "ref": "SW1", "x": 890, "y": 700}, {"id": "c3f2f9f4fd524674", "ref": "U1", "x": 480, "y": 300}, {"id": "85484087b31870be", "ref": "U2", "x": 430, "y": 680}, {"id": "c43d36406083d353", "ref": "U3", "x": 680, "y": 700}, {"id": "087f55e6a1e84b88", "ref": "Y1", "x": 100, "y": 320}];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { stage: 'A', delIds: 0, delRet: null, moved: 0, moveErrors: [], errors: [] };
try {
  const ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  const ids = ws.map((w) => w.primitiveId);
  out.delIds = ids.length;
  if (ids.length) {
    out.delRet = await eda.sch_PrimitiveWire.delete(ids).catch((e) => 'ERR ' + String(e).slice(0, 160));
    await sleep(800);
  }
  out.wiresAfterDel = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
  for (let i = 0; i < MOVES.length; i++) {
    const m = MOVES[i];
    try {
      const r = await eda.sch_PrimitiveComponent.modify(m.id, { x: m.x, y: m.y });
      if (r) out.moved++;
      else out.moveErrors.push({ ref: m.ref, ret: String(r).slice(0, 120) });
    } catch (e) { out.moveErrors.push({ ref: m.ref, err: String(e).slice(0, 140) }); }
    if (i % 5 === 4) await sleep(100);
  }
  await sleep(1000);
  const comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
  const pos = {};
  for (const c of comps) { try { pos[c.getState_Designator()] = [c.getState_X(), c.getState_Y()]; } catch (e) {} }
  out.pos = pos;
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 100));
} catch (e) { out.errors.push(String(e).slice(0, 300)); }
return out;
