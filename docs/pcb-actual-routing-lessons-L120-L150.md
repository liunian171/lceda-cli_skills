# ESP32-C3 实板布线复盘（L-120 ~ L-150）

> 来源：真实嘉立创 EDA 专业版工程 `ESP32-C3 最小系统板`（PCB UUID `4945e25ee5f84cd8`）的连续写→重开回读→几何审计→原生 DRC 记录。  
> 本文只记录已实测的工程经验；通用规则模板见 `docs/pcb-routing-policy.md`，项目规则见 `rules/pcb-routing-rules.yaml`。

## 1. 四层板真实层号与角色

`eda.pcb_Layer.getAllLayers()` 实测：

| 物理层 | 名称 | layerId | type |
|---|---|---:|---|
| L1 | Top Layer | 1 | SIGNAL |
| L2 | Inner1 | 15 | SIGNAL |
| L3 | Inner2 | 16 | SIGNAL |
| L4 | Bottom Layer | 2 | SIGNAL |
| 丝印 | Top Silkscreen | 3 | SILKSCREEN |
| 丝印 | Bottom Silkscreen | 4 | SILKSCREEN |

**不能只在外层和同一 L3 上堆长线。** 本项目最终分工：

- Top：USB/电源局部短线、器件焊盘短引、HEADER 引脚名丝印；
- Bottom：USB 差分/电源外层绕行、IO8/IO9 并行通道、IO3 的 R6 分支；
- Inner2 L3（16）：CC1、CC2、EN、IO2、IO3、IO4、IO10、RXD、TXD；
- Inner1 L2（15）：IO0、IO1、IO5、IO6、IO7（作为低速信号组使用）。

> 注意：Inner1 被低速信号占用后，不能再把它称为完整 GND 参考平面；GND 平面/回流仍需专项处理。

## 2. 内层走线不是“无脑直线”

内层铜面对**所有通孔焊盘和通孔过孔**仍有净距约束。项目实测中多次出现内层直走撞 TH：

- L3 首版 IO2 竖线 x24.8 撞 USB 测试/换层孔 (24.75,39.698)、(24.75,36.695)；
- 横线穿过 J3.7 通孔；
- x6.5 通道撞 USB_VBUS 过孔 (6.6,24.35)、EXT_5V 过孔 (6.35,21.9)。

可用做法：

1. 先用当前 `post-route-*-geom.json` dump 出 lines/arcs/vias；所有通孔 via 是内层障碍。
2. 外层板级通孔焊盘坐标从 snapshot `components[*].pads` 读取；奇数排针间隙可用中心 y 计算。
3. .20 mm 线宽、内层相邻线中心距经验下限约 **0.352 mm**；.20 线对 .50/.30 通孔 via 中心距约 **0.502 mm**；via↔via 约 **0.652 mm**（以本项目原生 DRC 为准）。
4. 被 L2/L3 已布线分割后，优先“过孔换层 + 最短可行走廊”，不要为停留在同层绕远。例：IO3 R6 分支从 Bottom x22.5 直上回到主过孔；IO1/IO6 最终分别用独立通道避免交叉。

## 3. 非关键网络的走线偏好（用户确认）

```yaml
noncritical_network_shortest_via_policy_L145:
  status: user_directive
  preference: 优先最短可行路径与最近可用过孔；遇阻隔用显式过孔换层通过，不为保持单层而绕行
```

- USB 差分、大电流电源仍按关键网络规则（对称、相切弧、线宽、长度差）。
- 低速 IO/UART/LED/配置网络可用较细线宽（本项目 .20 mm）和较紧凑 r.15–.30 mm，只要原生 DRC 与几何审计通过。

## 4. 出问题先做只读几何差分，再回滚

本项目曾发生外部同时移动 D8、改写 VBUS_FUSED：

- 只读抓当前 snapshot/geom，与上一个验收快照逐组件 `(x,y,rot,layer)`、逐图元 `id/net/layer/端点/宽度` 对比；
- 结果显示仅 D8 从 `(13,21.9)` → `(11.303,24.003)`，VBUS_FUSED 1 段→5 段；其余 ID 未变；
- 用户确认后只恢复这两项（`design/_tmp/restore_d8_L142.js` + `scripts/build/esp32c3-l122-vbus-fused.js`），不是整板回滚；
- 恢复后几何 152线/69弧/31孔、DRC 仅52条连接错误、Clearance0。

**教训**：先取证再修复；用户/其他会话可能同时在改同一工程，禁止用旧备份整板覆盖。

## 5. 板级丝印规范（用户 2026-12-23 确认）

1. 既有封装丝印规则继续适用：封装自身丝印/位号不得压其他器件焊盘、通孔、板框；`P-05b` 跨器件净距底线沿用。
2. 板级丝印必须考虑**焊接装配后是否可见**：
   - 不放器件本体、连接器塑壳、排针塑壳、模块/大电容下方；
   - 排针脚名放塑壳外侧露出的板边带，并垂直居中对应焊盘行；
   - USB 标识放连接器后方真实露铜区外的空隙并水平居中于 J1。
3. **层分工**：
   - Top Silk（3）：重要装配信息——逐脚网络名/引脚号、接口、按键、极性等；
   - Bottom Silk（4）：次要信息，如板名、版本、日期；Bottom层天然镜像，源文字设 `mirror=false` 从底面正常读取。
4. **对齐**：标注相对器件或焊盘水平/竖直居中；`eda.pcb_PrimitiveString.create(..., alignMode=5 CENTER, ...)`。
5. **字号/线宽**：字高建议 0.8–1.0 mm；本项目重要脚名 0.813 mm，标题 1.016 mm；丝印线宽本项目内部单位 6。
6. **API**：
   ```js
   await eda.pcb_PrimitiveString.create(
     layerId, x*MM, y*MM, text, 'default', fontSize, 6, 5, 0, false, 0, mirror, false
   );
   ```
   `pcb_PrimitiveString.getAll()` 回读，`snapshot["strings"]` 才是板级文字列表；`snapshot["texts"]` 可能为空，不能拿它判定没有丝印。
7. **去重**：写脚本先按 layer 3/4 删除旧文字再创建；本项目曾因旧会话保留 6 条+新会话说 6 条造成 12 条重复，已按文本去重为一套。
8. **复核**：估算文字框 `w=0.60*fontSize*len(text), h=fontSize`，检查与 pad/hole/其他文字净距，并检查既有封装丝印段；本项目最终 Top 19 条（USB-C + J2/J3 共18脚名）距焊盘最小约 0.647 mm；Bottom 2 条距最近 TH pad 约 0.369 mm。

## 6. GND 铺铜 API 实测（L-150）

### 6.1 真正生成填充的最小配方

```js
const poly = eda.pcb_MathPolygon.createPolygon([
  'R', 0.5*MM, 0.5*MM, 24.4*MM, 45.8*MM, 0, 0   // R: x,y,width,height（内部 mil 单位）
]);
const p = await eda.pcb_PrimitivePour.create(
  'GND', layerId, poly, 'solid', true, 'GND_Name', 0, 10, false
);
await eda.pcb_Document.save();      // 先保存
await sleep(1200);
const poured = await eda.pcb_PrimitivePour.rebuildAllCopperRegions();
await sleep(8000);
```

实测：
- `rebuildAllCopperRegions()` 返回 `IPCB_PrimitivePoured[]`，非空才说明有真实填充；
- `p.getCopperRegion()` 返回 `{pourFills:[...]}`；重开后 `eda.pcb_PrimitivePoured.getAll()` 应保留；
- Top(1)、Bottom(2)、Inner1(15) 三块都实际生成过填充（每块 `pourFills` 长度3，`poured` 共3个顶层对象）；
- **纠正**：用户给出的 L3 `POUR1` 属性为 `solid, preserveSilos=false, priority0, lineWidth0.2`，重开后仍有22个填充。故关键条件是 **创建后先保存再重建**，不是 `preserveSilos=true`。实测把我的三块改成 `preserveSilos=false` 后它们返回空填充（可能因没有可保留的连通岛），说明 `preserveSilos` 表示是否保留孤岛：false会剔除孤岛，只有真正导电连通的部分才保留。

### 6.2 铺铜成功 ≠ GND 已连通

- 本项目在铺铜前仅剩 GND 39条 Connection Error；铺铜后 DRC 反而显示 **48条 GND Connection Error**，新增填充区域自身也需要接入同一 GND 网络。
- 因此收尾顺序应是：**铺铜→重建→重开→检查 filled/pourFills→原生 DRC→补 GND 过孔/走线/缝合或消除孤岛→再回读 DRC0**。
- `preserveSilos=true` 可能留下未接地孤岛；板厂签核前应按 policy 设置禁孤岛/stitch vias 并验证连通。不得仅凭“已生成 POURED”宣称 GND 完成。

## 7. 当前 ESP32-C3 工程的真实状态（后续继续以活工程为准）

- 全部信号/电源网（USB、+5V、+3V3、CC、EN、IO0–IO10、RXD/TXD、LED）已布通；
- L-151 最新：仅用户提供的 L3(layer16) `POUR1` 保持实填（fills22，preserveSilos=false）；我的三块L150改为禁孤岛后无填充，已删除空边框；
- 原生 DRC 最新为 **35条 GND Connection Error**；GND 尚未整网连通，整板未 DRC0、未制造签核；
- 顶层丝印19条、底层2条已保存；最终以 `design/esp32c3-pcb-final/post-route-L150-drc.json`、`audit-L150-pours-after-reopen.json` 为准。


## 8. L-153 默认参数复核（用户澄清）
- 用户 `POUR1` 是界面默认参数创建；`solid, preserveSilos=false, priority0, lineWidth0.2` 是 API 从保存对象读出的默认解析值，不是手工指定。
- 实测 `eda.pcb_PrimitivePour.create('GND',15,poly)` 只传必填 net/layer/polygon（polygon=R,-210,2035,1390,2305），自动得到 name POUR2、solid、preserveSilos=false、priority0、lineWidth0.2；先保存再 rebuild 后 fills=22、总 poured=4。故省略可选参数即可复现默认铺铜，关键仍是覆盖整板的闭合外框+先保存再重建。


## 9. L-154 GND 就近过孔与最终DRC0
- 用户规则：每个GND焊盘或一组就近GND焊盘附近要有GND过孔；优先打在焊盘外与铜边相切，空间不足允许压焊盘边/内。真实接触需>0（约0.02mm微重叠），严格零重叠相切在原生DRC中可能不计连通。
- 最终7个GND stitching vias：共享孔(1.30,41.07)同时接C7.2/C5.2；C6.2(0.79,45.13)；U1.9外侧相切(5.199,33.701)；U1.19热焊盘下缘相切三孔(12.56/13.66/14.76,37.799)+3条Top GND竖线；C3.2因左右被IO3/IO10与内层/外层电源堵死，经豁免保留于焊盘右缘内(17.98,30.35)。
- 离线断言`scripts/audit/pcb-gnd-via-placement-audit.py`机判TANGENT/EDGE_OVERLAP/INSIDE_PAD；本轮7孔，唯一INSIDE为C3.2已具名waiver，audit ok。
- 终态：几何193线90弧45孔 errors0；原生DRC ConnectionError0 ClearanceError0 DifferentialPairError0。GND四块铺铜保留实填。仍未Gerber/DFM/热/载流签核。


## 10. 按另一对话最新 skill 校正（L-156）
- 已读最新`SKILL.md`的PCB规则层次、`docs/pcb-silkscreen-and-via-layout.md`及`docs/pcb-routing-policy.md`：丝印用途分为装配/追溯、使用/接线、品牌/外观；既有封装丝印P-05/P-05b、可见文字与ATTR需分开回读。
- **底层方向纠正**：Bottom Silk由层天然镜像、从底面正常读；源STRING应`mirror=false`。我们此前把Bottom文字设成`mirror=true`不符合新skill，已全部改为false并回读：Bottom18条mirror全false、Top39条mirror全false。
- **线与字比例**：最新参考板字高线宽比约0.14–0.25；本项目采用`lineWidth=max(3,round(.15*fontSize))`，回读(size,line)= (20,3),(24,4),(28,4),(32,5),(40,6),(60,9)。小位号0.508mm是紧凑辅助字号，低于参考板1mm功能文字经验值，仅用于本项目装配定位，不应当作高可读终版DFM合格。
- **位号全覆盖**：全36件有可见位号；Top20，Bottom16；Bottom位号按器件中心对齐（mirror=false），C7因让GND via的x轴保持对齐，y仅偏0.2mm。板名版本移至Bottom y43.5/41.5。机判`pcb-reference-silk-audit.py`36/36 errors0，8个Top位号为避让非轴对齐WARN。板级文字总数Top39/Bottom18；与via/pad/hole均≥.15mm、无重叠越界（估算框，仍需真实渲染/实测确认）。
- **通用policy与项目规则关系**：通用`rules/pcb-routing-policy.yaml`由另一对话维护，本轮不改它的值和schema；ESP32-C3实测补充写入项目`rules/pcb-routing-rules.yaml`与本文。项目已实测原生DRC0、四层实填，但DFM/热/载流未签核。
- 断言脚本：`pcb-reference-silk-audit.py`（全位号）、`pcb-gnd-via-placement-audit.py`（相切/边压/内孔豁免）、`pcb-route-geometry-audit.py`（基础几何）。后续如需通用化，应把reference-silk与GND-via优先级并入新policy审计并加合成PASS/FAIL单测；本轮未改另一对话的通用审计与测试。


## 11. L-161 相邻焊盘近轴候选对齐规范（P-10）
- 用户确认：两个元件直接相近的两个焊盘在 X 或 Y 上非常接近时，要尝试判断是否可通过平移一个可动元件实现对齐，减少错位、斜连和绕线。
- 已写入`rules/pcb-placement-rules.yaml` P-10并重生JSON：建议近轴候选阈值1.00mm（D7/D8原x差0.90mm必须在阈值内；0.30mm会漏检）；若连接/同链焊盘X差或Y差∈(0,.30]且另一轴>阈值→列为候选，检查对齐后约束并实际重布/回读。建议以后在placement审计输出`PAD_NEAR_AXIS_ALIGN_CANDIDATE` WARN。
- 实例：D8 x13.0→13.9与D7同列；C2 x17.55→17.85与C1/C3/C4同列。移动后必须同步重布受影响网络、搬位号丝印、重建铺铜，再原生DRC+几何+位号审计。
- 关键经验：D8对齐后+5V从竖直入线转去C1的斜线在D7.1处达46.88°超45°；在D8.1焊盘内加过渡点(15.42,22.20)将转角分配到约24°/44°恢复几何审计通过。C2移动后需要同步改+3V3 C2.1→viaE起点及C2位号对齐。
- 终态：D7(13.90,24.35,180)与D8(13.90,21.90,180)同x中心轴；C1/C2/C3/C4均x=17.85；GND C6 via x=.706与+3V3 viaA同轴。几何195线89弧46孔 audit ok errors0；原生DRC 0错误；位号36/36 errors0。


### P-10 追加限定（用户2026-12-23）
- 只有当两个元件的朝向/放置方向相同才进入近轴对齐候选：rotation取模360°后必须相同（如D7/D8均180°，C1/C2均270°）；仅同轴但朝向相反（0°/180°或90°/270°）不算，不自动提示。不同朝向除非人工明确评估镜像/极性/引脚映射且不改变网表。


### P-10 机判脚本与测试（L-162）
- 新增`scripts/audit/pcb-pad-axis-alignment-audit.py`：只筛回读rotation mod360相同；跨元件同网焊盘近轴候选条件：一轴差∈(tol=.01,near=1.0]且另一轴差∈(near,span=5.0]；输出 `PAD_NEAR_AXIS_ALIGN_CANDIDATE` WARN，`--expect D7:D8:x --expect C1:C2:x` 验证已声明对齐偏差≤.01且朝向相同，破损报 `PAD_EXPECTED_AXIS_ALIGNMENT_BROKEN`。候选只提示人工评估，不自动改板；不同网/相反朝向不自动提示。
- 终态实跑：36组件，D7:D8、C1:C2期望对齐通过errors0；同网近邻候选8条（集中在C8/C9与D2-D6/J1周边），均为评审WARN而非违规；相反朝向近邻对105个被排除。新增`tests/test_pcb_pad_axis_alignment.py`覆盖同向近轴候选、反向排除、预期对齐通过/破损，与摆放回归一起通过。
