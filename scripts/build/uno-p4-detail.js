// P4「项目明细表」：开启明细表 + 加页眉/说明文本 + 保存
const PID = '50890104b60a4ad58b9ec7504028c606';
const NU = '0fd386047b36706a';
const TAB = NU + '@' + PID;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { steps: [] };
try {
  out.open = await eda.dmt_EditorControl.openDocument(NU).catch((e) => 'ERR ' + String(e).slice(0, 100));
  out.activate = await eda.dmt_EditorControl.activateDocument(TAB).catch((e) => 'ERR ' + String(e).slice(0, 100));
  await eda.dmt_EditorControl.waitForDocumentReady(TAB, 15000).catch(() => false);
  await sleep(1200);
  const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
  out.cur = cur && { uuid: cur.uuid, name: cur.name, show: cur.showTitleBlock };
  if (!cur || cur.uuid !== NU) throw new Error('not active: ' + JSON.stringify(out.cur));
  if (cur.showTitleBlock !== true) {
    out.setShow = await eda.dmt_Schematic.modifySchematicPageTitleBlock(true);
    await sleep(900);
  }
  // 已有文本（避免重复执行时重复添加）
  const ts = (await eda.sch_PrimitiveText.getAll()) || [];
  const hasH = ts.some((t) => String(t.content || '').includes('P4'));
  if (!hasH) {
    const h = await eda.sch_PrimitiveText.create(30, 795, 'Arduino UNO R3 最小系统板 · P4  项目明细表', 0, '#1E90FF', null, 18, true, false, false, 3);
    out.headerId = h && (h.primitiveId || h);
    await sleep(300);
    const n = await eda.sch_PrimitiveText.create(30, 752, '本页集中展示图框明细表；P1~P3 图页已隐藏明细表，整页版心用于电路布局。', 0, '#FFA500', null, 14, true, false, false, 3);
    out.noteId = n && (n.primitiveId || n);
    await sleep(400);
  } else { out.headerExists = true; }
  out.texts = ((await eda.sch_PrimitiveText.getAll()) || []).map((t) => ({ id: t.primitiveId, c: String(t.content || '').slice(0, 60), x: t.x, y: t.y, color: t.textColor, size: t.fontSize }));
  out.comps = ((await eda.sch_PrimitiveComponent.getAll()) || []).map((c) => ({ des: c.designator, x: c.x, y: c.y, sym: c.symbol && c.symbol.name }));
  out.wires = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
  out.rects = ((await eda.sch_PrimitiveRectangle.getAll()) || []).length;
  const drc = await eda.sch_Drc.check(true, false, true).catch((e) => 'ERR ' + String(e).slice(0, 100));
  out.drcN = Array.isArray(drc) ? drc.length : String(drc);
  out.drcHead = Array.isArray(drc) ? drc.slice(0, 5).map((e) => e.type + ':' + (e.rule || '')) : [];
  out.save = await eda.sch_Document.save().catch((e) => 'ERR ' + String(e).slice(0, 100));
  await sleep(1000);
  const post = await eda.dmt_Schematic.getSchematicPageInfo(NU).catch(() => null);
  out.post = post && { name: post.name, show: post.showTitleBlock };
} catch (e) { out.err = String((e && e.stack) || e).slice(0, 500); }
return out;
