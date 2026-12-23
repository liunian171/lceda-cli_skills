# L-125 自主推进清单（P1 完成→P2 完成再交用户）

当前实测基线（L-124）：lines55 / arcs30 / vias10；DRC 仅105 Connection Error；已布 USB_DP_IN、USB_DM_IN、USB_DP、USB_DM、VBUS_FUSED、USB_VBUS。

## P1 待布
- **CC1**：J1.A5→R1.1、D5.1。旧CC1 Top走线(A5→下→左→R1)只解决R端；D5在Top受DP_IN via/USB_DM lane限制，须独立通道（优先Top外侧或经显式过孔Bottom绕开已布USB/ VBUS树）。
- **CC2**：J1.B5→R2.1、D6.1，同理；D5/D6 GND脚留待GND铺铜。
- **EXT_5V**：J2.1 TH(5.08,10.729)→D8.2(11.364,21.9)，起始已有通孔可直接Bottom出线；先查TH周边间隙。
- **+5V**：D7.1(15.535,24.351)、D8.1(14.635,21.9)、U2.3(15.669,31.3)、C1.1(17.851,26.52)、C3.1(17.851,31.75)；宽线，优先局部Top/ Bottom短干，内层电源区待铺。
- **+3V3**：U2.2/U2.4、C2.1、C4.1、R5/R7/R8/R9/C5/C6/U1.1；分支多，先近端成组，避免绕长环。内层+3V3铜区需受控创建并持久回读。

## P2 待布
- **EN**：U1.2(3.95,44.201)、J2.4 TH(5.08,18.349)、R7.2(≈2.616?,41.8)、C7.1(≈1.513,40.3)、SW1.2(7.501,19.5)。局部RC/按键Top，J2分支Bottom；不可留Inner2单网。
- **IO9**：U1.8(3.95,35.199)、J3.6 TH(20.32,23.429)、R10.2(2.616?,34.999)、SW2.2(17.899,13.5)。SW2在中心下部，需规划Top/Bottom贯通。
- **IO8**：U1.7(3.95,36.7)→J3.5 TH(20.32,20.888)→R8.2左轨；跨板线Bottom。
- **IO2**：U1.16(21.45,42.7)→J2.7 TH(5.08,25.969)→R9.2右轨(23.95,42.7)；跨板线Bottom。

## 每批硬门禁
1. 备份后专用幂等脚本仅删建自身网络，保留已验收铜。
2. 生成期断言；保存→close/open→快照/geometry回读。
3. `pcb-route-geometry-audit.py --plan layer-plan-L120.json` errors0；新弧默认.30–.50mm，紧处≥.15并说明；禁止纯直线硬直角。
4. 原生DRC仅允许未布线ConnectionError；任何Clearance/短接/差分包错立即回滚。
5. 更新layer plan/log/README；P2全过后才向用户交付优化，不继续P3/P4/最终铺铜。

## 进度
- L-125: CC1/CC2 A5/B5→R1/R2 Top legs done (6 lines4 arcs r.25). D5.1/D6.1 branches remain. Current lines61 arcs34 vias10 DRC103 ConnectionError, no other errors.


## L-135~L-138 结果
- +3V3整网完成；P2 EN/IO2/IO8/IO9完整通过几何审计与原生DRC（只剩68未布线错误，其中无P2）。Layer16内层已实际用于IO2/EN双网。CC D5/D6仍待；P3/P4/GND/pour未动。

