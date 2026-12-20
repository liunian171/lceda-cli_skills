/**
 * 整簇生成器可复制模板（E32，2026-12-19）
 *
 * 用法：复制为 scripts/build/<round>-<scope>.src.js → 填下面的 SPEC（保留字段名）→
 *   python scripts/lib/compose_code_file.py scripts/build/<...>.src.js scripts/build/<...>.js
 *   lceda-pro invoke --session <sid> --code-file scripts/build/<...>.js
 *
 * 本模板只定义“数据表 + 生成期断言”的结构；写 API 调用可复制现成工作样板：
 *   scripts/build/uno-c4c5-apply-p2.src.js   （删旧线/改器件/建线/建 flag/回读）
 *   scripts/build/uno-c1c6-opt-apply-p1.src.js（竖放电容/U2 去耦树）
 *
 * 固定流程（AGENTS 约束 19/20）：
 *   1. 激活 PAGE，readState() 读 live + getDocumentSource 的源 LINE
 *   2. 填 SPEC，运行 pf.* 断言 → errors 非空立刻返回，不调用任何写 API
 *   3. 只删 SPEC.removeWires/removeFlags 列明的旧物；只移动 SPEC.moves 的器件
 *   4. 每组一次 sch_PrimitiveWire.create(GROUPS[i].segs, GROUPS[i].net)
 *   5. createNetFlag；Power/Ground 的 Name 按需显示（Ground 要显式 valueVisible:true）
 *   6. 每组恰 1 个 Name：动态网隐藏，信号网显示并按 labelAt 调整
 *   7. save() 后重读源 LINE/Name/flag；再在外部跑 snapshot/audit/graph/coincide/round-accept/render
 */
// @@include ../lib/preflight.js

// ---------- 1. 本轮数据表（必须填） ----------
const SPEC = {
  pid: 'PUT_LOCAL_PROJECT_UUID',                 // 本地 UUID = 绝对路径 SHA-256，不是旧云端 UUID
  page: 'PUT_PAGE_UUID',                         // 活动图页 UUID，先 getCurrentProjectInfo() 确认
  removeWires: [],                               // 旧 WIRE primitiveId 列表
  removeFlags: [],                               // 旧 symbol primitiveId 列表
  // 例：{ des:'C5', id:'…', x:420, y:570, rot:270, kind:'cap' }
  moves: [],
  // 预测 rot/move 后引脚：{ C5:[{n:'1',x:420,y:590},{n:'2',x:420,y:550}] }
  expectedPins: {},
  // 例：{ key:'C4_5V', type:'Power', net:'+5V', x:480, y:650, rot:0 }
  flags: [],
  // 每组：{ key, net, cluster:'c4', showName:false, segs:[[x1,y1,x2,y2],…] }
  // showName=true 时填 labelAt:{x,y,rot}; 自动标签初位=第一段中点，最终按页面既有列对齐
  groups: [],
  boxes: {},                                     // { c4:{x1:330,y1:20,x2:550,y2:760}, … }
  margin: 20,
};

// ---------- 2. 断言入口（生成器主体应从这里开始） ----------
function buildPreflight(st0, plannedPins, existingSegs) {
  const pf = __lcedaPreflight.createPreflight();
  pf.assertGridPoints([
    ...SPEC.moves.map((m) => ({ x: m.x, y: m.y, label: m.des })),
    ...Object.values(SPEC.expectedPins).flat().map((p) => ({ x: p.x, y: p.y })),
    ...SPEC.flags.map((f) => ({ x: f.x, y: f.y, label: f.key })),
    ...SPEC.groups.flatMap((g) => g.segs.flatMap((s) => [{ x: s[0], y: s[1] }, { x: s[2], y: s[3] }])),
  ], 'planned');
  pf.assertWireGroups(SPEC.groups);
  pf.assertWireConflicts(SPEC.groups, existingSegs);
  pf.assertOrientations(SPEC.moves);
  pf.assertCoincidence(plannedPins, SPEC.groups.filter((g) => g.showName && g.labelAt)
    .map((g) => ({ x: g.labelAt.x, y: g.labelAt.y, text: g.net })));
  pf.assertSymbols(SPEC.flags, SPEC.groups.flatMap((g) => g.segs.flatMap((s) => [{ x: s[0], y: s[1] }, { x: s[2], y: s[3] }])), plannedPins, SPEC.groups);
  // L-079: label bbox clearance (pins/bodies/labels) + shared capacitor GND row must be centered.
  const plannedComps = Object.entries(SPEC.expectedPins).map(([ref, pins]) => ({
    ref, worldPins: pins, kind: (SPEC.moves.find((m) => m.des === ref) || {}).kind,
  }));
  pf.assertLabelClearance(SPEC.groups.filter((g) => g.showName && g.labelAt)
    .map((g) => ({ net: g.net, x: g.labelAt.x, y: g.labelAt.y, rot: g.labelAt.rot || 0 })), plannedComps);
  pf.assertCapGroundRow(SPEC.flags, SPEC.groups, plannedComps);
  // 若本簇带 nets/netMembers 或 internalConnectedPins，另调用（模板未内建）：
  //   pf.assertDecouplingCapSide(plannedComps, netsDetailed, SPEC.flags);
  //   pf.assertInternalShortRepresentative(plannedComps, netsDetailed);
  for (const [name, box] of Object.entries(SPEC.boxes)) {
    // 按 cluster 拆分点再断言，实际代码同 uno-c4c5-apply-p2.src.js 的 c4/c5 循环
    pf.assertInsideBox(pointsForCluster(name), box, SPEC.margin, name);
  }
  return pf;
}

/*
 * 复制时把上面的 buildPreflight 结合现成 generator 的以下函数一起使用：
 *   parseSrc / canon / segsKey / readState —— 源 LINE 真几何回读（不要只看 getAll().line）
 *   allWireEndpoints / allPlannedPoints / plannedPins 组装
 *   apply 主体 + 回读（groupChecks / flagsFinal / DRC / save）
 *
 * 最低验收：
 *   snapshot 前后 netMap 逐键 0 diff；graph 全 0（midContacts=0）；coincide ok；
 *   round-accept PASS（本地基线 DRC=1 时加 --max-drc 1，并说明该 warn 非新增）；
 *   renderRegion 整页 + 局部截图目检；
 *   新 GND/Power flag 的 Name 可见（除非显式设计为不可见），标签按既有列对齐（blind B4=0）。
 */
throw new Error('cluster-generator template: copy this file and fill SPEC before running');
