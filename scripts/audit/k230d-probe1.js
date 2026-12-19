/**
 * k230d-probe1.js —— 只读：工程/原理图/图页元信息（立创·庐山派Lite-K230D-CanMV开发板_copy）
 * 用法：python scripts/audit/run_invoke.py --js scripts/audit/k230d-probe1.js --out design/k230d/proj-info.json --session 70fd9791-e76d-48e5-956e-b67f781cb662
 */
const out = {};
try { out.proj = await eda.dmt_Project.getCurrentProjectInfo(); } catch (e) { out.projErr = String((e && e.stack) || e).slice(0, 300); }
try { out.ready = await eda.dmt_Project.getReadyState(); } catch (e) { out.readyErr = String(e).slice(0, 200); }
try { out.schAll = await eda.dmt_Schematic.getAllSchematicsInfo(); } catch (e) { out.schAllErr = String((e && e.stack) || e).slice(0, 300); }
try { out.pagesAll = await eda.dmt_Schematic.getAllSchematicPagesInfo(); } catch (e) { out.pagesAllErr = String((e && e.stack) || e).slice(0, 300); }
try { out.curSch = await eda.dmt_Schematic.getCurrentSchematicInfo(); } catch (e) { out.curSchErr = String(e).slice(0, 200); }
try { out.curPage = await eda.dmt_Schematic.getCurrentSchematicPageInfo(); } catch (e) { out.curPageErr = String(e).slice(0, 200); }
return out;
