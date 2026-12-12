# USB拓展坞-AI测试副本 —— 原理图只读分析

- 工程：`流年171/USB拓展坞-AI测试副本`（uuid `d458c680c8f14b8eac6d55df59e80e9a`）
- 原理图：`Schematic1`，仅 1 页 `P1`（`2e50054eb3ec4fbd97473eda266bd795`）
- 客户端运行时：4.1.128 / bridge 4.1.128.eafc08c8
- 数据来源：`sch_Netlist.getNetlist()`（JSON 字符串解析）+ `sch_PrimitiveText.getAll()` + `sch_PrimitiveComponent.getAll('part')` + `sch_Drc.check(true,false,true)`

## 1. 器件清单（25 个）

| 位号 | 型号/值（已解析 `={...}` 公式） | 封装 | LCSC |
|---|---|---|---|
| U1 | SL2.1A（USB2.0 4 口 HUB 控制器） | SOP-16_L10.0-W3.9-P1.27-LS6.0-BL | C192893 |
| USB1 | typec（USB-C 16P 母座） | USB-C-SMD_KH-TYPE-C-16P | C9900016956 |
| USB2 | USB-A 型母座 180 度 短体 直边 | USB-A-SMD_WT_C9900004571 | C9900004571 |
| USB3 | 同上 | USB-A-SMD_WT_C9900004571 | C9900004571 |
| USB4 | 同上 | USB-A-SMD_WT_C9900004571 | C9900004571 |
| USB5 | 同上 | USB-A-SMD_WT_C9900004571 | C9900004571 |
| U2 | 1.5A 快恢复保险丝-1206 | F1206 | C9900012139 |
| X1 | 12MHz 晶振 | CRYSTAL-SMD_L5.0-W3.2-1-A | C9900003079 |
| R1 | 5.1K | R0603 | - |
| R2 | 5.1K | R0603 | - |
| R3 | 2K | R0603 | - |
| LED1 | Name 为空；DeviceName `LED_0805-G`（绿灯） | LED_0805 | - |
| C1 | 100nF | C0805 | - |
| C2 | 100nF | C0805 | - |
| C3 | 10uF | C0805 | - |
| C4 | 0.1uF | C0805 | - |
| C5 | 0.1uF | C0805 | - |
| C6 | 10uF | C0805 | - |
| C7 | 0.1uF | C0805 | - |
| C8 | 10uF | C0805 | - |
| C9 | 0.1uF | C0805 | - |
| C10 | 10uF | C0805 | - |
| C11 | 0.1uF | C0805 | - |
| C12 | 10uF | C0805 | - |
| C13 | 0.1uF | C0805 | - |

## 2. 网络（20 个，86 个引脚连接）

名称：`GND, +5V, VCC+5V, DM, DP, $1N1019, $1N2828, $1N922, $1N927, $1N998, CC1, CC2, DM1, DM2, DM3, DM4, DP1, DP2, DP3, DP4`

| 引脚数 | 网络 | 连接 |
|---|---|---|
| 27 | GND | C1.2 C2.2 C3.1 C4.1 C5.1 C6.2 C7.2 C8.2 C9.2 C10.2 C11.2 C12.2 C13.2 LED1.1(K) R1.2 R2.2 U1.12 USB1.A1 USB1.A12 USB1.B1 USB1.B12 USB2.4 USB2.7 USB3.4 USB3.7 USB4.4 USB5.4 |
| 16 | +5V | C5.2 C6.1 C7.1 C8.1 C9.1 C10.1 C11.1 C12.1 C13.1 R3.1 U1.11(VDD5) U2.2 USB2.1 USB3.1 USB4.1 USB5.1 |
| 7 | VCC+5V | C3.2 C4.2 U2.1 USB1.A4 USB1.A9 USB1.B4 USB1.B9 |
| 3 | DM | U1.9 USB1.A7 USB1.B7 |
| 3 | DP | U1.10 USB1.A6 USB1.B6 |
| 2 | $1N1019 | U1.16(XIN) X1.2 |
| 2 | $1N2828 | R3.2 LED1.2(A) |
| 2 | $1N922 | C2.1 U1.13(VDD33) |
| 2 | $1N927 | C1.1 U1.14(VDD18) |
| 2 | $1N998 | U1.15(XOUT) X1.1 |
| 2 | CC1 / CC2 | CC1: R2.1 USB1.A5；CC2: R1.1 USB1.B5 |
| 2 | DM1..DM4 | DM1:U1.7+USB5.2 / DM2:U1.5+USB4.2 / DM3:U1.3+USB3.2 / DM4:U1.1+USB2.2 |
| 2 | DP1..DP4 | DP1:U1.8+USB5.3 / DP2:U1.6+USB4.3 / DP3:U1.4+USB3.3 / DP4:U1.2+USB2.3 |

## 3. 电路结构（与画布文本标题核实一致）

画布文本图元仅 4 条，均为 30 号标题，坐标：Type-C电路(30,775)、保险丝&电源指示灯电路(625,775)、USB-A电路(30,425)、USBHUB主控电路(475,430)。

| 功能区 | 位置 | 器件 | 作用 |
|---|---|---|---|
| Type-C电路 | 左上 | USB1、R1/R2(5.1K CC 下拉)、C3(10uF)+C4(0.1uF) | USB-C 16P 受电/数据入口，CC1/CC2 各 5.1K 下拉（UFP，请求 5V），VBUS→VCC+5V，D± →DM/DP |
| 保险丝&电源指示灯电路 | 右上 | U2、R3(2K)、LED1 | VCC+5V 经 1.5A 保险丝→+5V；+5V 经 2K 点亮绿灯作电源指示 |
| USB-A电路 | 左下 | USB2~USB5、C6~C13 | 4 个 USB-A 下行口，每口 10uF+0.1uF 去耦，D± 接 DM4/DP4…DM1/DP1 |
| USBHUB主控电路 | 右下 | U1、X1(12MHz)、C1/C2(100nF)、C5(0.1uF) | SL2.1A 一拖四，上行 DM/DP 接 Type-C，下行 4 组；VDD33/VDD18 各配 100nF；VDD5 配 C5 |

## 4. DRC（`check(true,false,true)`）

- 条目总数 1；按 type 统计：`fatalError` 0，`error` 0，`warn` 1。
- 唯一一条：rule `CHECKFLOATPIN`（悬空引脚），含 10 个引脚图元：
  USB2.6 / USB2.8 / USB2.5，USB3.6 / USB3.8 / USB3.5，USB4.6 / USB4.8 / USB4.7 / USB4.5（均为 USB-A 的 SHELL 脚）。
- 注意 USB2.7、USB3.7 已接 GND，而 **USB4.7 悬空**（与另两口不一致）；USB5 的 4 个 SHELL 脚未被 DRC 报出。

## 5. 截图

| 文件 | 内容 |
|---|---|
| design/shots/sch-agent-2.png | 整页（含 4 个功能区与右下标题栏），缩放约 52%，文字较小 |
| design/shots/sch-agent-3.png | 上半部：Type-C电路 + 保险丝&电源指示灯电路（清晰） |
| design/shots/sch-agent-4.png | 下半部：USB-A电路 + USBHUB主控电路（清晰） |
| design/shots/sch-agent-5.png | USB2/USB3 及 C10~C13 局部放大 |
| design/shots/sch-agent.png | 首张，仅当前视口，下方被裁（已由 2/3/4 取代） |

## 6. 异常与不确定项

1. LED1 的 `Name` 为空、无 LCSC 编号/厂商，仅靠 DeviceName `LED_0805-G` 与 3D 标题 `LED-0805_G` 判断为绿色 LED。
2. C1/C2 值为 `100nF`，其余同类为 `0.1uF`，电气等价但命名不一致。
3. USB4 的 SHELL 脚 7 未接地（USB2/USB3 已接地），属真实不一致。
4. USB5 的 SHELL 脚位未出现在 `pinInfoMap` 连接中，也未被 DRC 判悬空；推测放置了 No-Connect 标记，但未找到可读的 no-connect 状态接口，未验证。
5. `zoomToRegion`/`zoomTo` 的 Y 轴方向与直觉相反（传 y=240 时视口中心落在约 y=398），疑似按 `638-y` 映射；截图为按经验校准后的结果。
6. 无源器件（R/C/LED）在网表中 `Supplier Part` 全部为空，故 LCSC 列只能写 “-”。
