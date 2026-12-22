# ESP32-C3 最小系统板原理图只读审查（子代理 sch-review，L-103）

## 结论

- **没有整块功能被画两遍**：只有一个 LDO(U2)、一个 ESP32-C3-WROOM-02-N4 模组(U1)、一路 USB-C、两路功能不同的 LED、两路不同按键。
- **唯一真正同轨并联的重复量是去耦电容**：LDO输出 C2(10µF)/C4(100nF) 与模组侧 C5(10µF)/C6(100nF) 都在 `+3V3`（无磁珠/电感隔离），电气上约 20µF∥200nF；属不同物理位置的分层去耦，不建议仅据原理图删除。
- 历史重复已消除：SW1/SW2 内部短接脚外部并线已在 E42 改为仅代表脚入网、余脚NC；J1.A8/B8 NC。当前 canonical 97 连接。
- **图纸文字过期**：实际源文件 J2/J3 已为 1×9 `PZ254V-11-09P`(C492408)，但 P3页内标题/说明、P4说明、`bom.csv` 第3–4行、`design/esp32c3-minimal/README.md`、旧截图仍写 J2 1×10(C492409)/J3 1×8(C492407) 和旧脚序；应以实际 `.esch2` + `expected-netmap-v5.json` 为准并修正文档/页内文字（子代理未改任何文件）。

## 实际电路清单（以 .esch2 源码为准，26器件）

- **P1 USB-C供电与LDO（10器件）**：J1 Type-C-16P；R1/R2各5.1kΩ分别CC1/CC2对GND；U2 AMS1117-3.3（U2.3=+5V入，U2.2/U2.4=+3V3出，U2.1=GND）；C1/C2 10µF、C3/C4 100nF（C1/C3输入+5V、C2/C4输出+3V3）；R5 1kΩ+LED1绿色电源指示（+3V3→R5→LED_PWR→LED1→GND）。
- **P2 主控与下载复位（12器件）**：U1 ESP32-C3-WROOM-02-N4（U1.1=+3V3，U1.9/U1.19 EP=GND）；C5 10µF+C6 100nF为U1本地去耦；R7 10kΩ、C7 1µF、SW1构成EN上拉+RC延迟+手动复位；R10 10kΩ+SW2构成IO9 BOOT下拉；R8/R9 10kΩ分别IO8/IO2 strapping上拉；R3/R4 22Ω为原生USB D+/D−串阻（USB_DP_IN→R3→USB_DP→U1.14；USB_DM_IN→R4→USB_DM→U1.13）。
- **P3 扩展排针与指示（4器件）**：R6 1kΩ+LED2红色用户指示灯（IO3→R6→LED_USER→LED2→GND）；J2 1×9P脚1→9=`+5V,+3V3,GND,EN,IO0,IO1,IO2,IO3,IO4`；J3 1×9P脚1→9=`GND,IO5,IO6,IO7,IO8,IO9,IO10,RXD,TXD`（RXD/TXD仅引至J3.8/9）。
- **P4 项目明细表**：仅图框/明细表组件与文字，无额外电路。

## 不是重复、应保留
R7/R8/R9/R10分属EN/IO8/IO2/IO9四个不同网络；R1/R2分属CC1/CC2正反插两路；R3/R4分属D+/D−两线；LED1常亮电源灯与LED2可编程用户灯功能不同；SW1复位EN与SW2拉低IO9下载功能不同；U2.2与U2.4同网为SOT-223 VOUT与散热片；U1.9与U1.19同网为GND与EP；J1双VBUS/GND为USB-C正反插与屏蔽；多个GND为公共回流必然。

## 非重复的缺项/风险（建议用户决策，未改图）
- USB ESD/TVS、PTC/自恢复保险/防倒灌、USB对地小电容预留：实际26器件中无TVS/保险；VBUS/+5V直连J2.1、+3V3直连J2.2，外接供电有倒灌/对顶风险；属可靠性/产品化取舍。
- LDO热余量未签核：SOT-223 AMS1117 5→3.3V在较大负载时耗散显著，需样机温升/纹波及真实工况确认，不能靠删去耦解决。
- 模组内部已集成40MHz晶振、SPI Flash、PCB天线；实际工程没有独立U3/晶振/Flash/RF匹配，不等于缺失，因为这是模组级方案而非裸芯片方案；U2在本工程是LDO不是ESP32-C3。
- 自动下载DTR/RTS电路未做，采用SW1/SW2手动下载；原生USB Serial/JTAG，无USB-UART桥；非重复或必然缺陷。
