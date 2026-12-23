# skill 的 PCB 部分完善度评估（以 UNO R3 从零实做为探针）

> 评估对象：工作区 `SKILL.md` 及 PCB 相关 `docs/`、`rules/`、`schemas/`、`scripts/`、`tests/`；实测对象：UNO R3 工作副本，2026-12-23。仅阅读/只读检查的子代理未按时返回，本结论全部基于 lead 的直接读文件和 EDA 实测。

## 1. 总体判断
**规范层较完整，验证思路强；工具层和可移植性仍偏原型，不能把 skill 当作“任意原理图→可制造 PCB”的一键流程。**

| 维度 | 评价 | 依据 |
|---|---|---|
| 流程/门禁/领域知识 | 较完善（约 75–80%） | `pcb-design-process.md` 的 R0–R6/G0–G7、brief 模板、placement 6+规则、routing policy/domain/silkscreen、ESP32实测经验齐全；强调先冻结、先证据、DRC≠签核 |
| 通用审计 | 有一定基础，非完整（约 60%） | `pcb-routing-policy-audit.py` 真能跑并抓到实际宽度/长度问题；但仅静态离线、不检查铜颈/回流/角风格；placement schema/preflight 偏 ESP32 |
| 从零到 PCB 的自动化 | 明显不足（约 30–40%） | 没有通用的回路生成/布线器/扇出器/圆弧/铺铜补洞/DRC定位修复；项目内实际写了路由器+多次人工补丁；ESP32脚本大量硬编码 UUID |
| 验收闭环 | 思路强，执行成本高 | 原生DRC、policy、fill回读、重开验证均有效；但多个审计互不一致（policy PASS/几何FAIL），需人判断；丝印/DFM/制造包缺自动能力 |

## 2. 实际完成的验证（说明规范有价值的部分）
- 按 G4a→G4b 在副本完成：上游冻结→导入→板框/孔→摆放→ routing policy→布线→双面 GND 铺铜→stitch/修复→DRC→重开。
- **原生 DRC `passed`, totalCount 0, violations[]**；重开后仍 passed，几何对象与关闭前逐键相等，根治了铺铜后和拼接后的所有 No Connection/Safe Spacing。
- **routing policy audit v0.2 PASS**（0 error/0 warning/1 info，无 waiver）：40 nets mapped、322 lines、87 vias、2 pours、viaInPad0、重复孔0、钻孔重叠0、bottomComponents[]、stackup1.6mm、TP missing[]、native DRC passed。
- **低层几何审计 FAIL**：126 个 `ROUTE_SHARP_LINE_CORNER`（无弧、纯90°直线）。这一点 policy audit 未报告，因项目 policy v0.2 未写直线弯角规则；skill文档要求不得把DRC0当全面验收。**当前板是电气连通/DRC0样机稿，不是全面规范合格或可投板件。**

## 3. 文档层面的矛盾/缺口（按影响排序）

### G1 · 缺少跨项目的通用 EDA→geometry 导出器与模板
- `SKILL.md` / `docs/pcb-routing-policy.md` §4 给出了 mm JSON 契约，但仓库只有针对电源分析仪/梁山派 dump 的离线转换器；`pcb-snapshot-probe.js` 硬编码 ESP32-C3 `pcbUuid='4945…'` 和默认板框25.4×53.0，不能直接读 UNO。
- placement schema `schemas/pcb-placement-spec.schema.json` 强制 ESP32 特有字段：`antenna.ref/keepout`、`breadboard.required/row_pitch_mm const15.24`、`headers.left/right`、`silk.textHeightMm`；`pcb-preflight.js` 也按左右排针算边带。UNO 的两条顶/底长边排母、无天线、非标准 breadboard 形态无法如实填；若填假antenna/breadboard就是自证。**本轮没有谎报 preflight PASS，改用自研离线几何检查+回读。**
- 缺项目级 starter JSON/YAML：静的项目 policy 只有 `nets:{}` fail-closed 模板，没有按网表自动列出全部 nets/classes 的生成器，本轮靠人工脚本填40网。

### G2 · EDA API 物理模型/对象遗漏会让“按回读避障”漏检
- `getAllPinsByPrimitiveId` 返回的U1/普通封装pad够用，但J1 USB-C 的DRC引用了 primitive id `…e55/e56` 等隐藏铜对象，既不在返回 pins 中也未在 `pcb_PrimitivePad.getAll()`(196) 中；按读到的pad生成避障会漏检，最后靠DRC才发现，只能对连接器本体加全局 keepout。**建议 skill 增加“footprint hidden copper / 本体禁布区”约定与API说明。**
- `pcb_PrimitivePad.getAll()` 与 component pin iterator 的归属/ID并不直观，直接拿它当“自由pin列表”会重复/漏项。
- 本轮实测当前版本的 OVAL/ELLIPSE `pad` 原始值按 mil 解释才对（如U1焊盘 ['OVAL',17.7,65] 旋转前后）；仓库 `pcb-snapshot-probe.js` 注释称 ELLIPSE/OVAL宽度为mm、高度mil的混合口径与本次实测不一致；写通用导出器前必须现场自证单位，不能照抄旧脚本。
- 皮相规则：圆角焊盘按bbox矩形接入会取到铜外角，导致网络不通/间距错；应按真实ELLIPSE/OVAL胶囊判定接入点。

### G3 · 会话激活与状态刷新是隐藏前提，易产生假空板
- `lceda-pro invoke` 调用之间编辑器似乎恢复/停留在原活动页；不显式 `openDocument`→`waitForDocumentReady`→`activateDocument` 会在PCB API读回 null/空list，误以为空板或全部失败。`SKILL.md`只简略提“必须激活”；建议把“每次 invoke 内自行激活目标文档、不信跨调用活动态”写入通用硬坑。
- 无板框时默认2层、默认规则 `JLCPCB Capability(Two Layers Board)`；`importChanges`自动把器件放到板外（x>100mm）且不生成outline；需显式决策层数/板框/单位。

### G4 · 路由/铺铜工具断层：记录了很多方法，缺少可复用生成与收尾
- SKILL说“先关键网/电源→普通信号→地面积/铺铜/缝合”，但仓库路由示例全是ESP32固定坐标手工段；没有自由网格/A*或圆弧 fillet 通用工具，也没有自动 GND stitch/热焊盘补洞。本轮自行写了 `route_uno.py` + `gnd-stitch-plan.py`，最终仍靠多轮人工补丁才闭环。
- **policy PASS 与几何 FAIL 不统一**：`pcb-routing-policy-audit` 不检查直线90°硬角；`pcb-route-geometry-audit` 默认半径/斜线是ESP32专档、没有项目化默认。SKILL在“整板验收须全部硬项证据”下，实际执行者容易只看到policy PASS就误报通过。需在SKILL的整板验收命令里明确两者都跑，或把角规则并入 policy；并给出统一 exit verdict。
- **铺铜文档前后口径**：`SKILL.md`摘要写 `solid + preserveSilos=true`，而 `docs/pcb-actual-routing-lessons-L120-L150.md` 更正“关键其实是先save再rebuild；preserveSilos其实是保留孤岛；false剔除孤岛”。本轮用 `solid,preserveSilos=false` fill成功（Top94/Bottom37）且无孤岛警告；建议统一SKILL.md措辞并说明孤岛取舍。
- 铺铜后18/38 GND pad 仍悬空；即使有2个filled pour也不能直接签收——skill文档有提醒，但没有**从DRC未连节点自动生成局部via/短线**的通用工具或模式。

### G5 · DRC诊断/修复链路缺少通用脚本
- `getDrcResult().violations[]` 给的是primitive id与局部坐标，没有位号/脚号/net；需要自写 `07-diagnose-drc.js` 建映射。`check`返回分组与`getDrcResult`结构不同，保存时容易Json化丢内容；本轮踩到后改用 resolved JSON。
- DRC的No Connection 并不能简单当“该pad中心没碰到线”；本轮多次出现 group/track已连但整组孤岛、或报告代表对象不同（via/pad）的现象，需要按群组归属推断再补 stitch trunk 到known-good TH GND pin，靠重跑确认。skill可给出“unconnected island vs single pad”的处理playbook。

### G6 · 丝印/使用引导与制造交付仍是人工大工程（规范多、自动化少）
- `pcb-silkscreen-and-via-layout.md` 很丰富，但只给规则/参考板统计，没有丝印放置、字宽真实bbox、遮挡检查的通用生成器；`pcb-preflight` P-05/P-05b也未接自动排版。
- 最终板 **自动属性151全隐藏、独立STRING=0**，尚无逐脚名/按键/LED/TP/板名版本/使用警告；不符合skill使用引导要求，**不能认为可交付上板/投板**。本轮时间优先用于铜层/连接/DRC闭环，明确列为 OPEN。
- 也未导出Gerber/钻孔/BOM/坐标/3D，未做板厂叠层/阻焊/钢网 DFM；按skill这些是独立硬项，当前OPEN。

### G7 · 项目参数变更需要更强的可追溯/一键重放
- R4上移0.75mm、RESET主干下移0.4、+5V局部改线、GND stitch/via直径0.5等均是路由期回退到布局/修改走线的决策；最终 plan JSON 是多次脚本+apply后的合成，`route_uno.py`不能直接一键再生最终版（还依赖多个补丁JSON）。skill要求“还原用remove+add”本轮用了clear→整套apply与再rebuild，有效但脚本碎片多。
- 建议把 placement/patch/history 版本化并给 `route-plan -> apply -> pour -> DRC -> policy` 一条命令的 runner 与回滚快照；当前是证据齐全但复现成本高。

## 4. 给 skill 的优先修订建议
1. **P0**：把 `pcb-snapshot-probe` 泛化为参数化读取（project/pcb自动发现、板框来自实际轮廓、实测pad单位显式自检）；加通用 `pcb-geometry-export.js` 产出 policy审计/placement preflight共用 geometry。
2. **P0**：拆分/放宽 placement schema：把 antenna/breadboard/headers 改为可选、按项目声明；或抽出通用 core schema + board-specific extension。给完全不同的板型提供从网表生成初始 placement skeleton 的脚本。
3. **P0**：把 `pcb-routing-policy-audit` 与 `pcb-route-geometry-audit` 的硬项统一到整板gate；policy 增加直线拐角/圆弧/45°策略字段；或提供90°→45°/fillet后处理器。明确“DRC0但styleFAIL不能签”。
4. **P1**：补隐藏footprint铜/禁布区、圆角焊盘点内判定、DrcResult→ref.pin诊断脚本；统一 raw mil→mm 的单位小工具与测试。
5. **P1**：补共享 GND stitching 工具：输入 DRC未连清单/geometry/pour fills，自动在合法位生成 via+短线、rebuild、复检；本轮手工逻辑可抽为规则模板。
6. **P1**：统一SKILL.md铺铜措辞；给丝印/装配号/使用警告最小生成器与估算净空审计；当前没有它，PCB模式离“可给初学用户上板”还远。
7. **P2**：加通用布线记录模板（route-plan JSON schema、apply idempotent/clear+rebuild、分母长度/弯角/功率/差分偏斜汇总），并更新真实案例（UNO 2层）到 examples/test 而非只ESP32-C3。

## 5. 文件与证据定位
- 项目最终状态、产品/验证矩阵、限制：`design/uno-r3-pcb/README.md`、`pcb-design-brief.md`。
- 最终证据：`evidence/final-geometry-reopened.json`、`24-drc-reopened.json`、`routing-policy-audit-reopened.json`、`geometry-style-audit.json`、`final-route-plan.json`、`shots/final-routed.png`。
- 脚本：`design/uno-r3-pcb/scripts/`。

## 6. 复核 L-166 的 skill 更新（2026-12-23 18:47）
- **已回应**：新增 `docs/pcb-general-practices.md`；`SKILL.md` 已纠正 `preserveSilos`/先save后rebuild/真fill回读口径与Bottom丝印镜像措辞；两处通用审计脚本（GND via、近轴对齐）参数化，新单测通过。因此本文关于“preserveSilos口径冲突”的部分视为**已修正**；应保留修订记录，不再把旧摘要当现行。
- **仍未解决**：placement schema/preflight 的ESP32强耦合、无通用EDA→routing-geometry导出器、`pcb-snapshot-probe`硬编码与单位注释、policy audit 与低层硬角审计不统一、无丝印/stitch/DRC解析自动工具、隐藏封装铜未文档化、制造交付/热/SI未验证。新通用实践是规则文档改进，不是上述工具链缺口的落地。
- **新增审阅意见**：通用实践 VIA-02 允许“四周完全封死时落入焊盘内，具名豁免即可”；这比 SKILL“盘中孔默认按普通无填平通孔风险，filled/restricted需板厂证据”的口径更宽，应明确**waiver只能接受风险，不能代替填平/塞孔工艺证据/SMT评估**，否则有被用作绕过via_in_pad forbid的风险。SILK-03“每元件必须可见位号”比旧文档“隐藏需装配图补偿”更严，需统一项目取舍。

## 7. L-170 收尾后的复核
- **已关闭（针对本板）**：L-167新增统一 `pcb-release-gate.py` 并实测UNO geometry FAIL；lead补 L-168 使无snapshot默认硬FAIL、`--allow-partial`仅PARTIAL/releaseReady=false（提交 b4fcdb7，已推送）。
- **本板 P0/P1 阻塞已消**：126个90°直线硬角经项目脚本45°切角（126 chamfers，0弧），实际EDA回读 geometry audit 0 error；49/49位号可见见Bottom参考索引表，Top47个功能标签；`release-gate-final.json` PASS/releaseReady=true，5项ok、0 errors，advisory warnings仅viaPlacement18（GND远程stitch）和referenceSilk49轴对齐（Bottom索引表非近件放置）。
- **仍未落地为通用工具**：文档§12的placement core/profile、通用EDA导出、自动丝印排版/自动GND stitch/DRC诊断、制造/热/SI等OPEN仍然成立；本板的自研chamfer/silk脚本只是项目脚本，不是通用skill能力，也未回写为自动工具。
- **本板制造未签核**：release gate通过仅表示其离线规则范围；Gerber/钻孔/BOM/坐标/3D、板厂DFM、USB受控阻抗（skew4.5599mm只是FS偏好内的长度差）、LDO热、载流、EMI/ESD均未实测。不要对外称可投板。

## 8. L-171 写回实际工程复核
- 用户明确要求“eda实际工程里面也加上”：实际原工程原先为空PCB（400字节，live0器件）；先完整备份`design/backups/uno-r3-actual-original-before-writeback/`，关闭原可见会话后仅回写`pcb/PCB1.epcb2`与`.eprj3`保存元数据，重开可见会话`8ade1ee9…`。
- 实际工程从活API重读 `evidence/actual-project-geometry.json`/`actual-project-snapshot.json`：49件/192pad/448线/87孔/2实填pours/102 strings，与工作副本final逐对象相等；`actual-project-drc.json` passed0；`actual-project-release-gate.json` PASS/releaseReady=true五项全ok。
- 结论：工作副本与真实EDA工程现已一致；原理图13个sch文件哈希不变。制造/热/SI/DFM及Kickoff未确认项仍OPEN，不因写回原工程而改变。


## 9. L-172 用户反馈复审：旧PASS不成立，新增布局质量断言
- 用户指出12类问题：C8/U1/Y1丝印冲突、用户丝印太小、J6 top标签缺、C12/U3丝印干涉、位号背面不就近、USB等不对称、板大需58×42、C10/R3/R4未对齐、GND pad未各自就近via、孔边距不等、J2/J4未对齐、placement优先级未记录。
- 根因：已有footprint silk audit是信息型return0且未进gate；referenceSilk只看ref存在任意层且min0.45；我只查pad-pad/hole/via未把footprint silk/文字bbox纳入；机械/对称/等距孔/GND独立via/priority无断言。
- 已新增 `pcb-layout-quality-audit.py`、项目 `layout-quality-spec.yaml`、14项单测；强化release gate要求snapshot+layoutQualityChecks。旧板实测279 errors，`release-gate-old-with-layout-quality.json` FAIL `[layoutQualityChecks]`，旧releaseReady=true作废。
- **旧实际板尚未重排/重布/重做丝印**，仍是原68.58×53.34布局；需要按新spec重做。完整映射见 `docs/pcb-layout-quality-assertions.md`。
