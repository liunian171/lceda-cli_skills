/**
 * save-doc.js —— 显式保存当前原理图文档并等待落盘（只读回执）
 * 为什么需要：sch_SourcePrimitiveWire.add / removeNetLabel 等 Source 写操作后，
 * 不显式 save 可能在重载/重启后丢失（L-038 发现 UNO 磁盘持久化版本 0 导线）。
 * 注意（P57/L-041）：云端 ONLINE 工程 Source 写即使 save 也不落盘，须改用前端
 * sch_PrimitiveWire.create/delete + sch_PrimitiveAttribute.modify，并新开会话复核。
 * 用法：--code-file scripts/fix/save-doc.js
 */
const ret = await eda.sch_Document.save();
await new Promise((r) => setTimeout(r, 500));
await eda.sch_Document.waitForAllDocsConsistent().catch(() => null);
await eda.sch_SourceDocument.waitForPersistReady().catch(() => null);
const comps = (await eda.sch_PrimitiveComponent.getAll().catch(() => [])) || [];
const wires = (await eda.sch_PrimitiveWire.getAll().catch(() => [])) || [];
return { saveRet: ret, compCount: comps.length, wireCount: wires.length };
