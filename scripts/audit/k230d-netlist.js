/**
 * k230d-netlist.js —— 只读：取整工程网表（Protel2 按网络分组 + JLCEDA JSON）
 * 用法：python scripts/audit/run_invoke.py --js scripts/audit/k230d-netlist.js --out design/k230d/netlist.json --session 70fd9791-e76d-48e5-956e-b67f781cb662 --timeout 120000 --quiet
 */
const out = {};
try { out.protel2 = await eda.sch_Netlist.getNetlist('Protel2'); } catch (e) { out.protel2Err = String((e && e.stack) || e).slice(0, 300); }
try { out.jlceda = await eda.sch_Netlist.getNetlist('JLCEDA'); } catch (e) { out.jlcedaErr = String((e && e.stack) || e).slice(0, 300); }
out.lens = { protel2: typeof out.protel2 === 'string' ? out.protel2.length : null, jlceda: typeof out.jlceda === 'string' ? out.jlceda.length : null };
return out;
