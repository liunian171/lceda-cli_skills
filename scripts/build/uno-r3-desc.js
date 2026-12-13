// 更新工程描述：保留阶段说明，补入最终验收实测数字
const P = __CLI__.args.projectId;
const desc = [
  'UNO R3 最小系统板原理图（ATmega328P-AU + CH340C + 5V/3.3V 供电 + UNO R3 排针）',
  '',
  '【当前所处的开发阶段】AI Agent 直接操作 lceda-pro CLI 绘制原理图 —— 身份2「践行者」阶段，',
  '对应执行表 E16（原理图绘制）+ E9a（导线写入范式），全部元器件放置、网络命名、连线均由 CLI 完成，非 GUI 手绘。',
  '工程内所有图元均可由 CLI 回读与复现。',
  '',
  '【本阶段已闭环的验收（CLI 回读实测）】',
  '30 器件 / 137 根带网络名导线 / 38 网络 / 137 引脚连接 / 9 条功能块标题 / 原理图 DRC 0 项。',
  '网表逐键比对零差异（每个网络的成员引脚已按位号.引脚逐一核对）。',
  '图元写入走 Source 层（sch_SourcePrimitiveComponent / Wire），出图走 sch_Document.renderRegion。',
  '',
  '【下一步】身份2 继续：PCB 布局布线（E17）尚未开始；本工程仅有原理图。',
].join('\n');
const r = await eda.dmt_Project.modifyProjectDescription(P, desc);
const back = await eda.dmt_Project.getCurrentProjectInfo();
return { ok: r, name: back && back.friendlyName, len: (back && back.description || '').length, head: (back && back.description || '').slice(0, 200) };
