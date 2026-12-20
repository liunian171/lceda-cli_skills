/**
 * E42：同步更新页内说明文字（P2 设计说明第 2/4 条、P4 明细页未用与 NC 一条）。
 * 只改 sch_PrimitiveText.content；不改版面/坐标/其它文字。
 * 运行：lceda-pro invoke --session <sid> --code-file scripts/build/esp32c3-e42-fix-texts.js
 */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = { ok: false, script: 'esp32c3-e42-fix-texts', pages: [], errors: [], ops: [] };
const err = (m) => out.errors.push(String(m));

const PAGES = [
  {
    uuid: '88902fbb7c8eba23', tag: 'P2',
    edits: [
      { find: '2. C5/C6 为 U1 的 3.3V 去耦', from: '2. C5/C6 为 U1 的 3.3V 去耦，应靠近 3V3 脚。', to: '2. C5/C6 为 U1 的 3.3V 去耦，置于 U1 左侧、上端与 U1.1(3V3) 同高，同排 GND 居中。' },
      { find: '取 1/3 脚入网', from: '4. SW1/SW2 为四脚内部短接按键（1–2、3–4）：取 1/3 脚入网，2/4 脚显式 NC。', to: '4. SW1/SW2 为四脚内部短接按键（1–2、3–4）：走线从右侧 2/4 脚接入，左侧 1/3 脚显式 NC。' },
    ],
  },
  {
    uuid: '4476396133677876', tag: 'P4',
    edits: [
      { find: 'SW1/SW2 的 2/4 脚', from: '未用与 NC：USB-C SBU1/SBU2、SW1/SW2 的 2/4 脚（开关内部 1–2、3–4 短接）显式 NC。', to: '未用与 NC：USB-C SBU1/SBU2、SW1/SW2 的 1/3 脚（开关内部 1–2、3–4 短接）显式 NC；2/4 脚接入 EN/IO9/GND。' },
    ],
  },
];

try {
  for (const pg of PAGES) {
    const info = await eda.dmt_Project.getCurrentProjectInfo();
    const PID = String(info.uuid);
    const tab = pg.uuid + '@' + PID;
    const openRet = await eda.dmt_EditorControl.openDocument(pg.uuid).catch((e) => 'ERR ' + String(e));
    let ready = await eda.dmt_EditorControl.waitForDocumentReady(tab, 20000).catch(() => false);
    if (ready === false && typeof openRet === 'string' && openRet && openRet !== tab) ready = await eda.dmt_EditorControl.waitForDocumentReady(openRet, 20000).catch(() => false);
    if (ready === false) { err('DOCUMENT_NOT_READY ' + pg.tag); continue; }
    await eda.dmt_EditorControl.activateDocument(typeof openRet === 'string' && openRet ? openRet : tab).catch(() => null);
    await sleep(800);
    const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo().catch(() => null);
    const rec = { tag: pg.tag, page: cur ? { uuid: String(cur.uuid), name: String(cur.name) } : null, edits: [] };
    out.pages.push(rec);
    if (!cur || String(cur.uuid) !== pg.uuid) { err('NOT_ACTIVE_PAGE ' + pg.tag + ' ' + JSON.stringify(rec.page)); continue; }
    await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
    await sleep(250);
    let ts = (await eda.sch_PrimitiveText.getAll()) || [];
    for (const ed of pg.edits) {
      const hit = ts.find((t) => String(t.content ?? '').indexOf(ed.find) >= 0);
      if (!hit) { err('TEXT_NOT_FOUND ' + pg.tag + ' ' + ed.find); continue; }
      const id = String(hit.primitiveId ?? hit.id);
      const was = String(hit.content ?? '');
      if (was === ed.to) { rec.edits.push({ id, status: 'already', from: was }); continue; }
      if (was !== ed.from) { err('TEXT_CONTENT_MISMATCH ' + pg.tag + ' ' + id + ' :: ' + was); continue; }
      let r = null, e = null;
      try { r = await eda.sch_PrimitiveText.modify(id, { content: ed.to }); } catch (ex) { e = String((ex && ex.message) || ex); }
      out.ops.push({ tag: pg.tag, id, err: e });
      if (e) err('TEXT_MODIFY_EXC ' + pg.tag + ' ' + id + ': ' + e);
      await sleep(220);
      ts = (await eda.sch_PrimitiveText.getAll()) || [];
      const now = ts.find((t) => String(t.primitiveId ?? t.id) === id);
      const ok = !!now && String(now.content ?? '') === ed.to;
      rec.edits.push({ id, status: ok ? 'updated' : 'FAILED', from: was, to: ok ? String(now.content) : (now ? String(now.content) : null) });
      if (!ok) err('TEXT_READBACK_FAILED ' + pg.tag + ' ' + id + ' :: ' + (now ? now.content : 'missing'));
    }
    let sv = null;
    try { sv = await eda.sch_Document.save(); } catch (ex) { err('SAVE_EXC ' + pg.tag + ' ' + String((ex && ex.message) || ex)); }
    rec.saved = sv === true || (sv && sv.ok === true);
    if (!rec.saved) err('SAVE_FAILED ' + pg.tag);
    await sleep(700);
    await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
    let drc = [];
    try { drc = (await eda.sch_Drc.check(true, false, true)) || []; } catch (ex) { err('DRC_EXC ' + pg.tag + ' ' + String((ex && ex.message) || ex)); }
    rec.drc = drc.length;
    if (drc.length) err('DRC_NOT_ZERO ' + pg.tag + ' ' + drc.length);
  }
  out.ok = out.errors.length === 0;
} catch (e) { err(String((e && e.stack) || e)); }
return out;
