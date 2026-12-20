#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate audit-ready ESP32-C3 minimal-board cluster specs for the generic EDA generator.

Read-only offline planner: consumes the real symbol geometry captured from the EDA library
(`design/esp32c3-minimal/evidence/library-geometry-probe.json`), produces
`design/esp32c3-minimal/clusters/<id>.json` and `expected-netmap.json`.
The actual write is performed later by `scripts/design/cluster_generator.py` + lceda-pro,
never by this file.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'design' / 'esp32c3-minimal'
CLUSTERS = OUT / 'clusters'
EVIDENCE = OUT / 'evidence' / 'library-geometry-probe.json'
PROJECT_ID = 'd800722d3977ab2deb11690b483f2444353e8c166978a06f88f73b52b32c55aa'
SCHEMATIC = 'Schematic1'
PAGES = {
    1: ('USB-C供电与LDO', '01e8a8f033fb9259'),
    2: ('主控与下载复位', '88902fbb7c8eba23'),
    3: ('扩展排针与指示', '394c8e9db00ce82c'),
}

raw = json.loads(EVIDENCE.read_text(encoding='utf-8-sig'))
PARTS = {p['key']: p for p in raw['value']['parts']}


def canonical_pin(n):
    return 'p' + str(n)


def rot_pt(x, y, r):
    r = int(r) % 360
    if r == 90:
        return -y, x
    if r == 180:
        return -x, -y
    if r == 270:
        return y, -x
    return x, y


class Cluster:
    def __init__(self, cid, name, page, box, title):
        self.page = page
        self.page_name, self.page_uuid = PAGES[page]
        self.spec = {
            'schema': 'lceda-cluster-spec-v1', 'id': cid, 'name': name,
            'page': page, 'pageName': self.page_name, 'title': title,
            'projectId': PROJECT_ID, 'pageUuid': self.page_uuid,
            'schematicName': SCHEMATIC, 'box': box, 'margin': 20,
            'components': [], 'nets': [], 'wires': [], 'flags': [], 'labels': [],
        }
        self.world = {}
        self.net_members = defaultdict(list)
        self.NC = set()

    def add(self, ref, key, x, y, rot, internal=None):
        p = PARTS[key]
        pins = []
        for q in p['geo']['pins']:
            dx, dy = rot_pt(q['x'], q['y'], rot)
            pin_number = q.get('pinNumber', q.get('n'))
            pins.append({'n': str(pin_number), 'name': q.get('pinName', q.get('name')) or '',
                         'x': q['x'], 'y': q['y'], 'side': q.get('side')})
            self.world[(ref, str(pin_number))] = (x + dx, y + dy)
        comp = {
            'ref': ref, 'partKey': key, 'lcsc': p['lcsc'], 'name': p['name'],
            'x': x, 'y': y, 'rotation': rot, 'pins': pins,
        }
        if internal is not None:
            # 内部已短接的引脚组（例如四脚轻触开关 1–2、3–4）；只作规则校验/文档，不改变网表。
            comp['internalConnectedPins'] = internal
        self.spec['components'].append(comp)
        return ref

    def nc(self, *refs):
        for s in refs:
            self.NC.add(tuple(s.split('.', 1)))

    def net(self, name, *members):
        self.net_members[name].extend(members)
        return members

    def wire(self, key, net, segs, note=None):
        item = {'key': key, 'net': net, 'segments': segs}
        if len(segs) > 1:
            # L-077：多段 WIRE 必须写明允许条件；单脚-单 flag 不得走这里（必须是 1 段直连）。
            item['note'] = note or '多脚同网汇树/分支或共用母线拓扑（生成器拓扑，非单脚-单 flag）'
        self.spec['wires'].append(item)

    def label(self, wire, net, x, y, rot=0):
        self.spec['labels'].append({'wire': wire, 'net': net, 'x': x, 'y': y, 'rot': rot})

    def flag(self, key, typ, net, x, y, rot=0):
        self.spec['flags'].append({'key': key, 'type': typ, 'net': net,
                                   'x': x, 'y': y, 'rot': rot, 'showName': True})

    def finish(self):
        nets = []
        for name, members in self.net_members.items():
            nets.append({'name': name, 'members': members})
        self.spec['nets'] = nets
        if self.NC:
            self.spec['ncPins'] = sorted(f'{ref}.{pin}' for ref, pin in self.NC)
        return self.spec


def make_c11():
    c = Cluster('c11-usbc', 'USB-C 输入与 CC 识别', 1, [20, 60, 590, 455],
                'USB-C 16P 供电/原生 USB 入口；CC1/CC2 各自 5.1kΩ 下拉；未用 SBU 标 NC')
    c.add('J1', 'USB_C', 100, 220, 180)
    c.add('R1', 'RES_5K1', 300, 370, 0)
    c.add('R2', 'RES_5K1', 300, 410, 0)
    c.nc('J1.A8', 'J1.B8')
    c.net('+5V', 'J1.A4B9', 'J1.B4A9')
    c.net('GND', 'J1.1', 'J1.2', 'J1.3', 'J1.4', 'J1.A1B12', 'J1.B1A12', 'R1.2', 'R2.2')
    c.net('CC1', 'J1.A5', 'R1.1')
    c.net('CC2', 'J1.B5', 'R2.1')
    c.net('USB_DP_IN', 'J1.A6', 'J1.B6')
    c.net('USB_DM_IN', 'J1.A7', 'J1.B7')

    # Do not draw a single segment directly between two pins of the same component:
    # EDA drops such pin-to-pin branches on create. Join the two shell pins via an off-pin node.
    # 两脚壳地小树仍可保留（多脚同网，非单脚 flag）：来线向上 -> Ground rot0；来线向下 -> Ground rot180。
    c.wire('g_shell_top', 'GND', [[70, 140, 70, 130], [70, 130, 70, 120], [80, 140, 80, 130], [80, 130, 70, 130]])
    c.flag('f_shell_top', 'Ground', 'GND', 70, 120, 0)
    c.wire('g_shell_bottom', 'GND', [[70, 290, 70, 305], [70, 305, 70, 320], [80, 290, 80, 305], [80, 305, 70, 305]])
    c.flag('f_shell_bottom', 'Ground', 'GND', 70, 320, 180)
    # 单脚—单 flag 全部直连（不折线）；水平来线时 Power rot0、Ground rot0 本体与线垂直，不压线。
    c.wire('g_a1b12', 'GND', [[130, 160, 200, 160]])
    c.flag('f_a1b12', 'Ground', 'GND', 200, 160, 0)
    c.wire('g_a4b9', '+5V', [[130, 170, 210, 170]])
    c.flag('f_a4b9', 'Power', '+5V', 210, 170, 0)
    # 第二个 VBUS 向右直连；Power rot180 让本体朝下，给 GND(B1A12) 的 y=270 来线留出上方空间。
    c.wire('g_b4a9', '+5V', [[130, 260, 210, 260]])
    c.flag('f_b4a9', 'Power', '+5V', 210, 260, 180)
    c.wire('g_b1a12', 'GND', [[130, 270, 280, 270]])
    c.flag('f_b1a12', 'Ground', 'GND', 280, 270, 0)

    # Column x=170, y=190..240 every 10 units: CC1/DM/DP/DM/DP/CC2.
    for key, net, segs, lx, ly in [
        ('g_cc1_stub', 'CC1', [[130, 190, 170, 190]], 170, 190),
        ('g_dm2_stub', 'USB_DM_IN', [[130, 200, 170, 200]], 170, 200),
        ('g_dp1_stub', 'USB_DP_IN', [[130, 210, 170, 210]], 170, 210),
        ('g_dm1_stub', 'USB_DM_IN', [[130, 220, 170, 220]], 170, 220),
        ('g_dp2_stub', 'USB_DP_IN', [[130, 230, 170, 230]], 170, 230),
        ('g_cc2_stub', 'CC2', [[130, 250, 150, 250], [150, 250, 150, 240], [150, 240, 170, 240]], 170, 240),
    ]:
        c.wire(key, net, segs, note=('信号 Name 标签成列专用支线（CC2，允许按 14 对齐；不涉及 netflag）' if key == 'g_cc2_stub' else None))
        c.label(key, net, lx, ly)

    for n, ref in [('r1_cc', 'R1'), ('r2_cc', 'R2')]:
        net = 'CC1' if ref == 'R1' else 'CC2'
        y = 370 if ref == 'R1' else 410
        c.wire('g_' + n, net, [[240, y, 280, y]])
        c.label('g_' + n, net, 240, y)
        c.wire('g_' + n + '_gnd', 'GND', [[320, y, 350, y]])
        c.flag('f_' + n + '_gnd', 'Ground', 'GND', 350, y, 0)
    return c.finish()


def make_c12():
    c = Cluster('c12-ldo', '5V→3.3V 稳压与输入/输出去耦', 1, [20, 480, 790, 760],
                'AMS1117-3.3；U2.3=VIN/+5V，U2.2/U2.4=VOUT/+3V3，U2.1=GND；C1/C3 输入、C2/C4 输出去耦竖放')
    # 本库 cap pin1=(-20,0)/pin2=(+20,0)：rot270 才是 pin1 在上。
    # 锚点由 610→570 下移 40，pin1 仍留在 +5V 轨 y=590；pin2 在 y=550 就近下接 GND。
    c.add('C1', 'CAP_10U', 220, 570, 270)
    c.add('C3', 'CAP_100N', 260, 570, 270)
    c.add('U2', 'LDO', 430, 600, 0)
    c.add('C2', 'CAP_10U', 600, 580, 270)
    c.add('C4', 'CAP_100N', 640, 580, 270)
    c.net('+5V', 'C1.1', 'C3.1', 'U2.3')
    c.net('+3V3', 'C2.1', 'C4.1', 'U2.2', 'U2.4')
    c.net('GND', 'C1.2', 'C3.2', 'U2.1', 'C2.2', 'C4.2')

    c.wire('g_in_5v', '+5V', [[130, 590, 220, 590], [220, 590, 260, 590], [260, 590, 370, 590]])
    c.flag('f_in_5v', 'Power', '+5V', 130, 590, 0)
    # 输入去耦下地：电容挂在 +5V 轨下方，pin2=550；GND 符号必须落 C1/C3 两脚水平中点 (240,550)，
    # 汇接段保持同一 y 的水平直连（L-079/E42：不得把地符号偏置在排侧或加折线）。
    c.wire('g_in_gnd', 'GND', [[220, 550, 240, 550], [240, 550, 260, 550]])
    c.flag('f_in_gnd', 'Ground', 'GND', 240, 550, 0)
    # U2.1 的直连 GND：线向上到锚点，Ground rot180 本体朝上（+y），背向来线；Name 在 y=705。
    c.wire('g_ldo_gnd', 'GND', [[370, 610, 370, 680]])
    c.flag('f_ldo_gnd', 'Ground', 'GND', 370, 680, 180)
    c.wire('g_out_3v3', '+3V3', [
        [370, 600, 340, 600], [340, 600, 340, 730], [340, 730, 570, 730], [570, 730, 570, 600],
        [570, 600, 600, 600], [480, 600, 570, 600], [600, 600, 640, 600], [640, 600, 740, 600],
    ])
    c.flag('f_out_3v3', 'Power', '+3V3', 740, 600, 0)
    # 输出电容 pin2=560；GND 符号放在 C2/C4 两脚水平中点 (620,560)，两个水平段直连（无侧向折线）。
    c.wire('g_out_gnd', 'GND', [[600, 560, 620, 560], [620, 560, 640, 560]])
    c.flag('f_out_gnd', 'Ground', 'GND', 620, 560, 0)
    return c.finish()


def make_c13():
    c = Cluster('c13-pwr-led', '3.3V 电源指示', 1, [620, 60, 1130, 300],
                '绿色 LED1 与 1kΩ 限流 R5；+3V3 → R5 → LED1 → GND')
    c.add('R5', 'RES_1K', 700, 160, 0)
    c.add('LED1', 'LED_GREEN', 820, 160, 180)
    c.net('+3V3', 'R5.1')
    c.net('LED_PWR', 'R5.2', 'LED1.2')
    c.net('GND', 'LED1.1')
    c.wire('g_3v3_pwrled', '+3V3', [[650, 160, 680, 160]])
    c.flag('f_3v3_pwrled', 'Power', '+3V3', 650, 160, 0)
    c.wire('g_led_pwr', 'LED_PWR', [[720, 160, 800, 160]])
    c.label('g_led_pwr', 'LED_PWR', 760, 160)
    c.wire('g_gnd_pwrled', 'GND', [[840, 160, 880, 160]])
    c.flag('f_gnd_pwrled', 'Ground', 'GND', 880, 160, 0)
    return c.finish()


def make_c21():
    c = Cluster('c21-mcu', 'ESP32-C3-WROOM-02-N4 主控与去耦', 2, [20, 15, 660, 380],
                '真实库符号 U1（C2934560）；IO18=USB_DM/IO19=USB_DP；C5 10uF、C6 100nF 实线去耦；EP 接地')
    c.add('U1', 'MODULE_WROOM02', 320, 250, 0)
    # L-079/E42：C5/C6 放在 U1 左侧、上端与 U1.1(3V3)=(280,285) 同高（锚点 y=265 → pin1 y=285、pin2 y=245）。
    # 位置选在左侧标签列锚点 x=220 之外：x=120/160。渲染目检发现 C6 的 Name "100nF"(23 宽) 若在 x=180
    # 则文字框到 218，与 x=220 的 IO5 标签只隔 2 单位几乎粘字；左移到 x=160 后文字框到 198，净空 22。
    c.add('C5', 'CAP_10U', 120, 265, 270)
    c.add('C6', 'CAP_100N', 160, 265, 270)
    c.net('+3V3', 'U1.1', 'C5.1', 'C6.1')
    c.net('GND', 'U1.9', 'U1.19', 'C5.2', 'C6.2')
    c.net('EN', 'U1.2')
    c.net('IO9', 'U1.8')
    c.net('IO8', 'U1.7')
    c.net('IO7', 'U1.6')
    c.net('IO6', 'U1.5')
    c.net('IO5', 'U1.4')
    c.net('IO4', 'U1.3')
    c.net('IO10', 'U1.10')
    c.net('RXD', 'U1.11')
    c.net('TXD', 'U1.12')
    c.net('USB_DM', 'U1.13')
    c.net('USB_DP', 'U1.14')
    c.net('IO3', 'U1.15')
    c.net('IO2', 'U1.16')
    c.net('IO1', 'U1.17')
    c.net('IO0', 'U1.18')

    # L-079/E42：+3V3 水平母线 y=285 自 U1.1(280,285) 向左依次经过 C6.1(160,285)、C5.1(120,285)，
    # 电源符号在最外侧 (80,285) rot0（水平来线，本体竖直朝上）。三段在引脚端点处分段，引脚不是线段内点。
    c.wire('g_3v3_mcu', '+3V3', [[80, 285, 120, 285], [120, 285, 160, 285], [160, 285, 280, 285]])
    c.flag('f_3v3_mcu', 'Power', '+3V3', 80, 285, 0)
    # 同排两电容 pin2 y=245：Ground 落 C5/C6 水平中点 (140,245)，两段水平直连。
    c.wire('g_gnd_c5c6', 'GND', [[120, 245, 140, 245], [140, 245, 160, 245]])
    c.flag('f_gnd_c5c6', 'Ground', 'GND', 140, 245, 0)
    # U1.9 单脚直连 Ground（水平来线，不折线）。
    c.wire('g_gnd_u1_pin9', 'GND', [[280, 205, 210, 205]])
    c.flag('f_gnd_u1_pin9', 'Ground', 'GND', 210, 205, 0)
    # U1.19 EP 单脚直连水平向右；Ground rot180 本体朝上，文字在 y=320，避开右侧标签列。
    c.wire('g_gnd_ep', 'GND', [[360, 295, 400, 295]])
    c.flag('f_gnd_ep', 'Ground', 'GND', 400, 295, 180)

    # Left column x=220, y=215..275 every 10: IO9,IO8,IO7,IO6,IO5,IO4,EN.
    for pin, net, y in [(8, 'IO9', 215), (7, 'IO8', 225), (6, 'IO7', 235), (5, 'IO6', 245),
                        (4, 'IO5', 255), (3, 'IO4', 265), (2, 'EN', 275)]:
        key = 'g_lbl_' + net.lower()
        c.wire(key, net, [[280, y, 220, y]])
        c.label(key, net, 220, y)
    # Right column x=440, y=205..285 every 10.
    for pin, net, y in [(10, 'IO10', 205), (11, 'RXD', 215), (12, 'TXD', 225),
                        (13, 'USB_DM', 235), (14, 'USB_DP', 245), (15, 'IO3', 255),
                        (16, 'IO2', 265), (17, 'IO1', 275), (18, 'IO0', 285)]:
        key = 'g_rlbl_' + net.lower()
        c.wire(key, net, [[360, y, 440, y]])
        c.label(key, net, 440, y)
    return c.finish()


def make_c22():
    c = Cluster('c22-rst-boot', '复位、下载模式与 Strapping 上拉', 2, [20, 410, 660, 740],
                'EN：10kΩ 上拉 + 1µF 对地（数据手册 §9 推荐 RC）+ RESET；IO9：10kΩ 上拉 + BOOT；IO2/IO8 各 10kΩ 上拉；SW1/SW2 内部 1–2、3–4 各自短接，走线从右侧 2/4 脚接入，左侧 1/3 脚显式 NC')
    # TS-1187A-B-A-B：1–2、3–4 为内部短接组；L-079/E42：走线在右侧、同网其余成员在右侧，
    # 代表脚按就近取右侧 2 脚（EN/IO9）与 4 脚（GND），左侧 1/3 脚显式 NC。
    c.add('SW1', 'SW', 140, 580, 0, internal=[['1', '2'], ['3', '4']])
    c.add('R7', 'RES_10K', 280, 520, 0)
    # rot270，EN pin1 留在 y=510，GND pin2 在下 y=470；电容本体挂 EN 线下方。
    c.add('C7', 'CAP_1U', 380, 490, 270)
    c.add('SW2', 'SW', 140, 680, 0, internal=[['1', '2'], ['3', '4']])
    c.add('R10', 'RES_10K', 280, 640, 0)
    c.add('R8', 'RES_10K', 500, 490, 0)
    c.add('R9', 'RES_10K', 500, 580, 0)
    c.nc('SW1.1', 'SW1.3', 'SW2.1', 'SW2.3')
    c.net('+3V3', 'R7.1', 'R10.1', 'R8.1', 'R9.1')
    c.net('GND', 'SW1.4', 'C7.2', 'SW2.4')
    c.net('EN', 'R7.2', 'C7.1', 'SW1.2')
    c.net('IO9', 'R10.2', 'SW2.2')
    c.net('IO8', 'R8.2')
    c.net('IO2', 'R9.2')

    # EN 树（E42）：从 SW1.2=(160,590) 向右出线（第一段朝右，朝向网内其余成员质心侧）。
    # 两个三岔节点：J2=(330,590) 左→SW1.2、上→J1、右→标签支线末端 (360,590)；
    # J1=(330,520) 左→R7.2(300,520)、下→J2、右→(380,520)→上→C7.1(380,510)。没有度 4 节点。
    c.wire('g_en', 'EN', [
        [160, 590, 330, 590], [330, 590, 330, 520], [300, 520, 330, 520],
        [330, 520, 380, 520], [380, 520, 380, 510], [330, 590, 360, 590],
    ])
    c.label('g_en', 'EN', 360, 590)
    # R7 的 +3V3 单脚直连（水平 30 单位，无折线）。
    c.wire('g_r7_pwr', '+3V3', [[260, 520, 230, 520]])
    c.flag('f_r7_pwr', 'Power', '+3V3', 230, 520, 0)
    # 电容 C7 的 GND：pin2(380,470) 向下直连 Ground(380,450) rot0（本体朝下背向来线）。
    c.wire('g_c7_gnd', 'GND', [[380, 470, 380, 450]])
    c.flag('f_c7_gnd', 'Ground', 'GND', 380, 450, 0)
    # E42 接地方案（经渲染目检）：按键型号文字 "TS-1187A-B-A-B" 横跨 x≈130..199、y≈550(650)，
    # 向下的 GND 走线会穿过该文字；故 live 工程隐藏 SW1/SW2 的 Name 显示（valueVisible=false，值保留），
    # 接地统一改为“水平向右 40”：SW1.4(160,560)→Ground@(200,560) rot0；SW2.4(160,660)→Ground@(200,660) rot0。
    # Ground 文字在 (200,535)/(200,635)，与 R7/R10 位号及 +3V3 文字均不相交。SW1.3 为 NC。
    c.wire('g_sw1_gnd', 'GND', [[160, 560, 200, 560]])
    c.flag('f_sw1_gnd', 'Ground', 'GND', 200, 560, 0)

    # IO9/BOOT 树（E42，与 EN 同一范式）：从 SW2.2=(160,690) 向右出线；三岔节点 J=(330,640)：
    # 左→R10.2(300,640)、右→标签 (360,640)、上→(330,690)→左→SW2.2。
    c.wire('g_io9_boot', 'IO9', [
        [160, 690, 330, 690], [330, 690, 330, 640], [300, 640, 330, 640], [330, 640, 360, 640],
    ])
    c.label('g_io9_boot', 'IO9', 360, 640)
    c.wire('g_r10_pwr', '+3V3', [[260, 640, 230, 640]])
    c.flag('f_r10_pwr', 'Power', '+3V3', 230, 640, 0)
    # SW2.4=(160,660) 代表脚：水平向右 40 到 Ground(200,660) rot0（与 SW1.4 同模板，走线都在右侧）。
    c.wire('g_sw2_gnd', 'GND', [[160, 660, 200, 660]])
    c.flag('f_sw2_gnd', 'Ground', 'GND', 200, 660, 0)

    # IO8/IO2 strapping 上拉共用一根 +3V3 小树（多脚同网分支，允许折线）；
    # 竖直线从 y=490 向上来到 y=470 锚点 -> Power rot180，本体朝下背向来线。
    c.wire('g_strap_pwr', '+3V3', [[480, 490, 440, 490], [480, 580, 440, 580], [440, 490, 440, 580], [440, 490, 440, 470]])
    c.flag('f_strap_pwr', 'Power', '+3V3', 440, 470, 180)
    c.wire('g_r8_io8', 'IO8', [[520, 490, 550, 490]])
    c.label('g_r8_io8', 'IO8', 550, 490)
    c.wire('g_r9_io2', 'IO2', [[520, 580, 550, 580]])
    c.label('g_r9_io2', 'IO2', 550, 580)
    return c.finish()


def make_c23():
    c = Cluster('c23-usb-series', '原生 USB D+/D− 22Ω 串阻', 2, [690, 60, 1130, 300],
                'USB_DP_IN→R3 22Ω→USB_DP（U1.IO19）；USB_DM_IN→R4 22Ω→USB_DM（U1.IO18）；跨页标签同名连通')
    c.add('R3', 'RES_22R', 880, 160, 0)
    c.add('R4', 'RES_22R', 880, 210, 0)
    c.net('USB_DP_IN', 'R3.1')
    c.net('USB_DP', 'R3.2')
    c.net('USB_DM_IN', 'R4.1')
    c.net('USB_DM', 'R4.2')
    for key, net, x1, y, x2, lx in [
        ('g_dp_in', 'USB_DP_IN', 800, 160, 860, 800),
        ('g_dp_out', 'USB_DP', 900, 160, 960, 960),
        ('g_dm_in', 'USB_DM_IN', 800, 210, 860, 800),
        ('g_dm_out', 'USB_DM', 900, 210, 960, 960),
    ]:
        c.wire(key, net, [[x1, y, x2, y]])
        c.label(key, net, lx, y)
    return c.finish()


def make_c31():
    c = Cluster('c31-j2', 'J2 扩展排针（电源/控制/IO0–IO5）', 3, [60, 70, 560, 390],
                '1x10 排针 PZ254V-11-10P（C492409，rot180，引脚朝右）；引脚顺序：+5V,+3V3,GND,EN,IO0..IO5')
    c.add('J2', 'HDR_10', 250, 280, 180)
    c.net('+5V', 'J2.1')
    c.net('+3V3', 'J2.2')
    c.net('GND', 'J2.3')
    for pin, net, y in [(4, 'EN', 265), (5, 'IO0', 275), (6, 'IO1', 285), (7, 'IO2', 295),
                        (8, 'IO3', 305), (9, 'IO4', 315), (10, 'IO5', 325)]:
        c.net(net, f'J2.{pin}')
    # Power/Ground flags 与各自 pin 同行直连（不折线）；上两行 Power 用 rot180 让本体朝下，
    # 避免挡住下方 pin3 的 GND 直连来线。
    c.wire('g_j2_5v', '+5V', [[270, 235, 330, 235]])
    c.flag('f_j2_5v', 'Power', '+5V', 330, 235, 180)
    c.wire('g_j2_3v3', '+3V3', [[270, 245, 360, 245]])
    c.flag('f_j2_3v3', 'Power', '+3V3', 360, 245, 180)
    c.wire('g_j2_gnd', 'GND', [[270, 255, 400, 255]])
    c.flag('f_j2_gnd', 'Ground', 'GND', 400, 255, 180)
    for pin, net, y in [(4, 'EN', 265), (5, 'IO0', 275), (6, 'IO1', 285), (7, 'IO2', 295),
                        (8, 'IO3', 305), (9, 'IO4', 315), (10, 'IO5', 325)]:
        key = 'g_j2_' + net.lower()
        c.wire(key, net, [[270, y, 370, y]])
        c.label(key, net, 370, y)
    return c.finish()


def make_c32():
    c = Cluster('c32-j3', 'J3 扩展排针（GND/IO6–IO10/UART）', 3, [650, 70, 1130, 390],
                '1x8 排针 PZ254V-11-08P（C492407，rot180，引脚朝右）；引脚顺序：GND,IO6,IO7,IO8,IO9,IO10,RXD,TXD')
    c.add('J3', 'HDR_8', 820, 280, 180)
    c.net('GND', 'J3.1')
    for pin, net, y in [(2, 'IO6', 255), (3, 'IO7', 265), (4, 'IO8', 275), (5, 'IO9', 285),
                        (6, 'IO10', 295), (7, 'RXD', 305), (8, 'TXD', 315)]:
        c.net(net, f'J3.{pin}')
    c.wire('g_j3_gnd', 'GND', [[840, 245, 980, 245]])
    c.flag('f_j3_gnd', 'Ground', 'GND', 980, 245, 180)
    for pin, net, y in [(2, 'IO6', 255), (3, 'IO7', 265), (4, 'IO8', 275), (5, 'IO9', 285),
                        (6, 'IO10', 295), (7, 'RXD', 305), (8, 'TXD', 315)]:
        key = 'g_j3_' + net.lower()
        c.wire(key, net, [[840, y, 930, y]])
        c.label(key, net, 930, y)
    return c.finish()


def make_c33():
    c = Cluster('c33-user-led', '用户指示 LED（IO3）', 3, [50, 430, 610, 660],
                'IO3 → R6 1kΩ → 红色 LED2 → GND；LED2 rot180 使阳极在左、阴极在右')
    c.add('R6', 'RES_1K', 240, 560, 0)
    c.add('LED2', 'LED_RED', 340, 560, 180)
    c.net('IO3', 'R6.1')
    c.net('LED_USER', 'R6.2', 'LED2.1')
    c.net('GND', 'LED2.2')
    c.wire('g_io3_led', 'IO3', [[160, 560, 220, 560]])
    c.label('g_io3_led', 'IO3', 160, 560)
    c.wire('g_led_user', 'LED_USER', [[260, 560, 320, 560]])
    # L-079/E42：LED_USER 为 8 字符长标签，原放中点 (290,560) 文字框到 x≈326.8，压 LED2.1(320,560)。
    # 左移到 (270,560)：文字框 [270..306.8]×[560..570]，距 R6.2(260) 与 LED2.1(320) 均留净空。
    c.label('g_led_user', 'LED_USER', 270, 560)
    c.wire('g_gnd_userled', 'GND', [[360, 560, 400, 560]])
    c.flag('f_gnd_userled', 'Ground', 'GND', 400, 560, 0)
    return c.finish()


def point_on_segment(px, py, seg):
    x1, y1, x2, y2 = seg
    if abs((px - x1) * (y2 - y1) - (py - y1) * (x2 - x1)) > 1e-9:
        return False
    return min(x1, x2) - 1e-9 <= px <= max(x1, x2) + 1e-9 and min(y1, y2) - 1e-9 <= py <= max(y1, y2) + 1e-9


def validate(specs):
    errors = []
    all_pin_at = defaultdict(set)   # world coord -> labels
    for spec in specs:
        cid = spec['id']
        world = {}
        for c in spec['components']:
            for p in c['pins']:
                dx, dy = rot_pt(p['x'], p['y'], c['rotation'])
                world[(c['ref'], str(p['n']))] = (c['x'] + dx, c['y'] + dy)
        # Every pin declared in exactly one local net unless tracked as NC (checked globally).
        members = defaultdict(list)
        for net in spec['nets']:
            for m in net['members']:
                ref, pin = m.split('.', 1)
                if (ref, pin) not in world:
                    errors.append(f'{cid}: net {net["name"]} unknown pin {m}')
                members[m].append(net['name'])
        for m, ns in members.items():
            if len(ns) != 1:
                errors.append(f'{cid}: pin {m} in multiple nets {ns}')
        wire_pts_by_net = defaultdict(set)
        for w in spec['wires']:
            pts = wire_pts_by_net[w['net']]
            for s in w['segments']:
                pts.add((s[0], s[1])); pts.add((s[2], s[3]))
        # Net member pins must be wire endpoints, and no pin may touch another net's wire.
        for (ref, pin), xy in world.items():
            m = f'{ref}.{pin}'
            own = members.get(m, [])
            for n in own:
                if xy not in wire_pts_by_net.get(n, set()):
                    errors.append(f'{cid}: {m} ({xy}) is not an endpoint of net {n} wire')
        for w in spec['wires']:
            for s in w['segments']:
                for (ref, pin), xy in world.items():
                    if point_on_segment(xy[0], xy[1], s) and xy not in [(s[0], s[1]), (s[2], s[3])]:
                        errors.append(f'{cid}: wire {w["key"]} ({w["net"]}) passes through pin {ref}.{pin}{xy} as interior point')
                # EDA quirk verified 2026-12-20: a segment whose two endpoints are pins of the
                # SAME component is dropped on Wire.create (switch pairs / connector shell pairs).
                a = (s[0], s[1]); b = (s[2], s[3])
                same = []
                for ref in {k[0] for k in world}:
                    rp = {xy for (r, p), xy in world.items() if r == ref}
                    if a in rp and b in rp:
                        same.append(ref)
                if same:
                    errors.append(f'{cid}: wire {w["key"]} segment {s} directly joins two pins of same component {same[0]}')
        # Flags/labels on their net's wire endpoints / segments.
        for f in spec['flags']:
            if (f['x'], f['y']) not in wire_pts_by_net.get(f['net'], set()):
                errors.append(f'{cid}: flag {f["key"]} not at {f["net"]} wire endpoint')
        for l in spec['labels']:
            hit = False
            for w in spec['wires']:
                if w['key'] == l.get('wire') and w['net'] == l['net']:
                    if any(point_on_segment(l['x'], l['y'], s) for s in w['segments']):
                        hit = True
            if not hit:
                errors.append(f'{cid}: label {l["net"]} not on its wire')
        # box margin
        bx1, by1, bx2, by2 = spec['box']
        def inside(x, y, what):
            if not (bx1 + 20 <= x <= bx2 - 20 and by1 + 20 <= y <= by2 - 20):
                errors.append(f'{cid}: {what} ({x},{y}) outside box margin [{bx1+20},{by1+20}..{bx2-20},{by2-20}]')
        for (ref, pin), (x, y) in world.items(): inside(x, y, f'{ref}.{pin}')
        for f in spec['flags']: inside(f['x'], f['y'], 'flag ' + f['key'])
        for l in spec['labels']: inside(l['x'], l['y'], 'label ' + l['net'])
        for w in spec['wires']:
            for s in w['segments']:
                inside(s[0], s[1], 'wire endpoint'); inside(s[2], s[3], 'wire endpoint')
        for c in spec['components']: inside(c['x'], c['y'], 'anchor ' + c['ref'])

        # ---- L-077 可读性/器件语义自检（与共享 preflight 同口径）----
        ncp = set(spec.get('ncPins', []))
        # 电容极性：有且仅有一端是 GND 时，非地端 world y 必须严格大于地端。
        for c in spec['components']:
            if not str(c['ref']).startswith('C'):
                continue
            p1 = world.get((c['ref'], '1')); p2 = world.get((c['ref'], '2'))
            if not p1 or not p2:
                continue
            n1 = (members.get(c['ref'] + '.1') or [None])[0]
            n2 = (members.get(c['ref'] + '.2') or [None])[0]
            g1 = str(n1).upper() == 'GND'; g2 = str(n2).upper() == 'GND'
            if g1 != g2:
                if g1 and p2[1] <= p1[1]:
                    errors.append(f'{cid}: CAP_POLARITY {c["ref"]} non-GND pin2 {p2} not above GND pin1 {p1}')
                if g2 and p1[1] <= p2[1]:
                    errors.append(f'{cid}: CAP_POLARITY {c["ref"]} non-GND pin1 {p1} not above GND pin2 {p2}')
        # 内部短接组：每组最多一个脚入网，其余脚必须显式 NC。
        for c in spec['components']:
            for grp in c.get('internalConnectedPins', []) or []:
                connected = [str(p) for p in grp if (c['ref'], str(p)) in members]
                if len(connected) > 1:
                    errors.append(f'{cid}: INTERNAL_GROUP_PARALLEL {c["ref"]} pins {connected} externally connected in parallel')
                for p in grp:
                    m = f'{c["ref"]}.{p}'
                    if m not in members and m not in ncp:
                        errors.append(f'{cid}: INTERNAL_PIN_NOT_NC {m} is internally shorted but neither connected nor explicitly NC')
        # netflag 本体半平面 vs 竖直来线（Power rot0/+y, Power rot180/-y; Ground rot0/-y, Ground rot180/+y）。
        for f in spec['flags']:
            rot = int(f['rot']) % 360
            if f['type'] == 'Power' and rot == 0:
                body = +1
            elif f['type'] == 'Power' and rot == 180:
                body = -1
            elif f['type'] == 'Ground' and rot == 0:
                body = -1
            elif f['type'] == 'Ground' and rot == 180:
                body = +1
            else:
                continue
            for w in spec['wires']:
                if w['net'] != f['net']:
                    continue
                for s in w['segments']:
                    if (s[0], s[1]) == (f['x'], f['y']):
                        ox, oy = s[2], s[3]
                    elif (s[2], s[3]) == (f['x'], f['y']):
                        ox, oy = s[0], s[1]
                    else:
                        continue
                    if abs(ox - f['x']) < 1e-9 and abs(oy - f['y']) > 0 and (oy - f['y']) * body > 0:
                        errors.append(f'{cid}: FLAG_BODY_OVERLAPS_WIRE {f["key"]} {f["net"]}@({f["x"]},{f["y"]}) rot{rot} body{"+" if body > 0 else "-"}y wire_to=({ox},{oy})')
        # 一个 WIRE 组恰为 1 个器件引脚 + 1 个 netflag 时，必须单段直线（不可加折线）。
        for w in spec['wires']:
            pts = set()
            for s in w['segments']:
                pts.add((s[0], s[1])); pts.add((s[2], s[3]))
            wp = [world[k] for k in world if world[k] in pts]
            wf = [f for f in spec['flags'] if (f['x'], f['y']) in pts]
            if len(wp) == 1 and len(wf) == 1 and len(w['segments']) != 1:
                errors.append(f'{cid}: FLAG_UNNECESSARY_DOGLEG {w["key"]} {w["net"]} has 1 pin + 1 flag but {len(w["segments"])} segments')
            if len(w['segments']) > 1 and not w.get('note'):
                errors.append(f'{cid}: MULTISEG_NO_NOTE {w["key"]} has {len(w["segments"])} segments without allowed-reason note')
    return errors


def main():
    CLUSTERS.mkdir(parents=True, exist_ok=True)
    makers = [make_c11, make_c12, make_c13, make_c21, make_c22, make_c23, make_c31, make_c32, make_c33]
    specs = []
    for m in makers:
        spec = m()
        specs.append(spec)
        path = CLUSTERS / (spec['id'] + '.json')
        path.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    # global expected netmap and pin accounting
    expected = defaultdict(set)
    nc = set()
    seen = defaultdict(list)
    for spec in specs:
        for n in spec['nets']:
            for m in n['members']:
                expected[n['name']].add(m)
                seen[m].append((spec['id'], n['name']))
        nc |= set(spec.get('ncPins', []))
    errors = validate(specs)
    all_pins = set()
    for spec in specs:
        for c in spec['components']:
            for p in c['pins']:
                all_pins.add(c['ref'] + '.' + str(p['n']))
    for m in nc:
        if m not in all_pins: errors.append(f'NC pin {m} missing')
    for m in sorted(all_pins):
        if m in nc: continue
        if m not in seen:
            errors.append(f'pin {m} is neither connected nor NC')
        elif len(seen[m]) > 1:
            errors.append(f'pin {m} appears in multiple cluster-net entries: {seen[m]}')
    for m in nc:
        if m in seen: errors.append(f'NC pin {m} is also connected')
    exp = {k: sorted(v) for k, v in sorted(expected.items())}
    (OUT / 'expected-netmap.json').write_text(json.dumps(exp, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    summary = {
        'ok': len(errors) == 0,
        'clusterCount': len(specs),
        'clusters': [{'id': s['id'], 'page': s['page'], 'components': len(s['components']),
                      'nets': len(s['nets']), 'wires': len(s['wires']), 'flags': len(s['flags']),
                      'labels': len(s['labels'])} for s in specs],
        'componentCount': sum(len(s['components']) for s in specs),
        'netCount': len(exp), 'connCount': sum(len(v) for v in exp.values()),
        'ncPins': sorted(nc), 'errors': errors,
    }
    (OUT / 'plan-summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == '__main__':
    raise SystemExit(main())
