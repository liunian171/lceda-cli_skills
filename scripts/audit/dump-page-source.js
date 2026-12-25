/**
 * dump-page-source.js —— 只读导出「当前激活图页」的源记录原文（getDocumentSource）
 *
 * 为什么需要它：`dump-page.js` 走 sch_Primitive*.getAll()，拿不到分区框（RECT）的样式
 * 与导线的 strokeColor/strokeWidth；这两类信息只在源记录里。SCH-BX / SCH-WR-STYLE 依赖它。
 *
 * 用法：先激活图页，再
 *   lceda-pro invoke --session <sid> --code-file scripts/audit/dump-page-source.js > design/<proj>/evidence/<page>-source.json
 * 然后把 JSON 交给 Python 审计：
 *   python scripts/audit/sch-source-audit.py --source design/<proj>/evidence/<page>-source.json
 *
 * 输出 value = { page:{uuid,name}, chars, lines, counts:{TYPE:n}, text:"<源记录原文>" }
 * 只读：不调用任何 set/create/modify/save 接口。
 */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
await eda.sch_Document.waitForAllDocsConsistent();
await sleep(200);

const cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo();
const text = await eda.sys_FileManager.getDocumentSource('active');
const src = String(text || '');
const counts = {};
for (const line of src.split('\n')) {
  const m = line.match(/^\s*\{"type":"([A-Z_]+)"/);
  if (m) counts[m[1]] = (counts[m[1]] || 0) + 1;
}
return {
  page: cur ? { uuid: cur.uuid, name: cur.name } : null,
  chars: src.length,
  lines: src.split('\n').filter((l) => l.trim()).length,
  counts,
  text: src,
};
