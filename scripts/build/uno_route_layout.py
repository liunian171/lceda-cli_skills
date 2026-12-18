# -*- coding: utf-8 -*-
"""UNO R3 多图页 · 簇内走线生成器（E21 落地）

目标：在每个元件簇的框内，把该簇内同网的引脚用真实正交导线连起来（替换原来的独立桩线+网名）；
      仍只在本簇出现 1 个引脚的网（跨簇/跨页网）保留原来的 60 长桩线 + 网名标签。

约束：
  - 导线全程在所属簇框内（框边内缩 MARGIN=5，走 5 单位栅格）；
  - 不穿过元件本体/位号值文字带、不碰异网引脚、不压保留桩线的网络标签；
  - 异网导线只允许「直线正交穿越」（双方均为中段，EDA 不连通），并高代价尽量避免；
  - 同网允许 T 接（create 自动打断宿主线段/生成 junction），由树生长方式保证；
  - 单引脚保留桩线原坐标原样重建，netMap 必须逐键不变。

输出：design/uno-route-plan-v1.json、scripts/build/uno-route-apply-p{1,2,3}.js
"""
import json, heapq, math, itertools
from collections import defaultdict, deque

ROOT = 'D:/666Workplace/LCEDA-Pro/'
GEO = json.load(open(ROOT + 'design/uno-probeD.json', encoding='utf-8'))
GEO = GEO.get('value', GEO)['devs']
PLAN = json.load(open(ROOT + 'design/uno-multipage-plan-v5.json', encoding='utf-8'))
GEOM = json.load(open(ROOT + 'design/uno-mp-geom-now.json', encoding='utf-8'))['value']['pages']

ref_key = {
    'J1': 'TYPEC', 'U2': 'U_USB', 'R1': 'R_22R', 'R2': 'R_22R', 'R3': 'R_5K1', 'R4': 'R_5K1',
    'D1': 'D_SS14', 'U3': 'U_LDO', 'C6': 'C_10U', 'C7': 'C_10U', 'C1': 'C_100N', 'C2': 'C_100N',
    'C8': 'C_100N', 'C9': 'C_100N', 'Y1': 'XTAL', 'C3': 'C_22P', 'C4': 'C_22P', 'R5': 'R_10K',
    'C5': 'C_100N', 'SW1': 'SW', 'LED1': 'LED_G', 'R6': 'R_1K', 'LED2': 'LED_Y', 'R7': 'R_1K',
    'U1': 'U_MCU', 'J2': 'HDR_8', 'J3': 'HDR_6', 'J4': 'HDR_8', 'J5': 'HDR_10', 'J6': 'HDR_2X3',
}

G = 5.0
MARGIN = 5.0      # 导线/标签距框边至少 5
BODY_PAD = 6.0    # 本体膨胀（封住引脚与本体之间的缝隙）
BAND_PAD = 2.0
LAB_PAD = 3.0
BEND_COST = 3.0
CROSS_COST = 8.0
CROWD_COST = 0.20
TURN_PENALTY_ALONG = 0.0

# 方向：0 none, 1 E, 2 W, 3 N, 4 S
DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1)]  # E W N S
DCODE = {1: (1, 0), 2: (-1, 0), 3: (0, 1), 4: (0, -1)}
CODE_OF = {(1, 0): 1, (-1, 0): 2, (0, 1): 3, (0, -1): 4}


def r5(v):
    return int(round(v * 2)) * 2.5  # not used


def rect_hit(x0, y0, x1, y1, r):
    return x0 <= r[2] and r[0] <= x1 and y0 <= r[3] and r[1] <= y1


class ClusterRouter:
    def __init__(self, tag, cluster, comps_page):
        self.tag = tag
        self.cluster = cluster
        self.box = cluster['box']
        self.members = list(cluster['members'])
        self.comps = {c['des']: c for c in comps_page['comps'] if c.get('des')}
        self.wires = comps_page['wires']
        self.labels = comps_page['labels']
        self.texts = comps_page['texts']

        # ---- 引脚 -> net（从现有桩线推出） ----
        self.pin_by_xy = {}
        self.pin_net = {}
        self.pin_wire = {}
        self.all_pins = []
        for ref, c in self.comps.items():
            for p in c['pins']:
                k = (round(p['x'], 3), round(p['y'], 3))
                key = ref + '.' + p['n']
                self.all_pins.append({'ref': ref, 'n': p['n'], 'x': p['x'], 'y': p['y'],
                                      'net': None, 'nc': p.get('nc', False), 'name': p.get('name')})
                self.pin_by_xy.setdefault(k, []).append(ref + '.' + p['n'])

        # 建 wire 端点 -> pin
        def match_pin(x, y):
            return self.pin_by_xy.get((round(x, 3), round(y, 3)), [])

        self.pin_info = {}
        for p in self.all_pins:
            self.pin_info[p['ref'] + '.' + p['n']] = p
        for wi, w in enumerate(self.wires):
            segs = w['segs']
            if len(segs) != 1:
                # 现有全部为单段桩线；若出现多段说明状态变了，直接报错
                raise SystemExit('unexpected multi-seg wire in baseline: %s %s' % (w['id'], w['net']))
            x1, y1, x2, y2 = segs[0]
            m1 = match_pin(x1, y1)
            m2 = match_pin(x2, y2)
            pin_key = None
            if len(m1) == 1 and not m2:
                pin_key = m1[0]
            elif len(m2) == 1 and not m1:
                pin_key = m2[0]
            else:
                raise SystemExit('wire %s endpoints ambiguous pins %s %s' % (w['id'], m1, m2))
            self.pin_info[pin_key]['net'] = w['net']
            self.pin_info[pin_key]['wire_idx'] = wi
            self.pin_wire[pin_key] = wi
        for p in self.all_pins:
            if 'wire_idx' not in p and not p['nc']:
                raise SystemExit('pin without wire and not NC: %s.%s' % (p['ref'], p['n']))

        # ---- 分组 ----
        self.groups = defaultdict(list)
        for p in self.all_pins:
            if p['ref'] not in self.members:
                continue
            if 'wire_idx' in p:
                self.groups[p['net']].append(p)
        self.routed_nets = sorted([n for n, ps in self.groups.items() if len(ps) >= 2])
        self.single_pins = [p for n, ps in self.groups.items() if len(ps) == 1 for p in ps]
        self.single_wires = []
        seen = set()
        for p in self.single_pins:
            wi = p['wire_idx']
            if wi not in seen:
                seen.add(wi)
                self.single_wires.append(self.wires[wi])

        # ---- 网格 ----
        self.xs0 = math.ceil((self.box[0] + MARGIN) / G) * G
        self.xs1 = math.floor((self.box[2] - MARGIN) / G) * G
        self.ys0 = math.ceil((self.box[1] + MARGIN) / G) * G
        self.ys1 = math.floor((self.box[3] - MARGIN) / G) * G
        self.nx = int(round((self.xs1 - self.xs0) / G)) + 1
        self.ny = int(round((self.ys1 - self.ys0) / G)) + 1
        N = self.nx * self.ny
        self.blocked = bytearray(N)
        self.body_block = bytearray(N)
        self.exit_map = {}
        self.edgeH = {}   # vi -> owner  (edge vi -> vi+1)
        self.edgeV = {}   # vi -> owner  (edge vi -> vi+nx)
        self.vocc = {}    # vi -> owner string
        self.vpins = {}   # vi -> list of pin keys
        self.pin_idx = {}
        for key, p in self.pin_info.items():
            ix, iy = self.to_idx(p['x'], p['y'])
            if ix is None:
                if p['ref'] in self.members:
                    raise SystemExit('pin outside grid: %s.%s (%s,%s) box %s' % (p['ref'], p['n'], p['x'], p['y'], self.box))
                continue
            vi = iy * self.nx + ix
            self.pin_idx[key] = vi
            self.vpins.setdefault(vi, []).append(key)

        self.kept_segs = []     # [{net, seg, owner}]
        self.route_calls = []   # [{net, polylines: [[[x1,y1,x2,y2],...], ...], pins:[...]}]
        self.route_segs = []    # [{net, segs, owner}]
        self.junctions = []
        self.crossings = []
        self.log = []
        self._build_static_obstacles()
        self._build_kept_stubs()

    def to_idx(self, x, y):
        fx = (x - self.xs0) / G
        fy = (y - self.ys0) / G
        ix = int(round(fx))
        iy = int(round(fy))
        if abs(fx - ix) > 1e-6 or abs(fy - iy) > 1e-6:
            return None, None
        if ix < 0 or iy < 0 or ix >= self.nx or iy >= self.ny:
            return None, None
        return ix, iy

    def coord(self, vi):
        ix = vi % self.nx
        iy = vi // self.nx
        return (self.xs0 + ix * G, self.ys0 + iy * G)

    def _block_rect(self, x0, y0, x1, y1, arr=None):
        ix0 = max(0, math.ceil((x0 - self.xs0) / G - 1e-9))
        ix1 = min(self.nx - 1, math.floor((x1 - self.xs0) / G + 1e-9))
        iy0 = max(0, math.ceil((y0 - self.ys0) / G - 1e-9))
        iy1 = min(self.ny - 1, math.floor((y1 - self.ys0) / G + 1e-9))
        if arr is None:
            arr = self.blocked
        for iy in range(iy0, iy1 + 1):
            base = iy * self.nx
            for ix in range(ix0, ix1 + 1):
                arr[base + ix] = 1

    def _build_static_obstacles(self):
        for ref in self.members:
            c = self.comps[ref]
            b = GEO[ref_key[ref]]['bbox']
            x0 = c['x'] + b['minX']; x1 = c['x'] + b['maxX']
            y0 = c['y'] + b['minY']; y1 = c['y'] + b['maxY']
            self._block_rect(x0 - BODY_PAD, y0 - BODY_PAD, x1 + BODY_PAD, y1 + BODY_PAD, self.body_block)
            self._block_rect(x0 - BODY_PAD, y0 - BODY_PAD, x1 + BODY_PAD, y1 + BODY_PAD, self.blocked)
            # 位号/值文字带（体上/下各 14 高）
            self._block_rect(x0 - 6, y1 + 2, x1 + 6, y1 + 16)
            self._block_rect(x0 - 6, y0 - 16, x1 + 6, y0 - 2)
        # 引脚出线走廊（沿原桩线方向 70 单位）不被自身文字带挡住；前 20 单位为该引脚专属“出口”
        for p in self.all_pins:
            if p['ref'] not in self.members:
                continue
            key = p['ref'] + '.' + p['n']
            if 'wire_idx' not in p:
                continue
            vi = self.pin_idx[key]
            ix0 = vi % self.nx; iy0 = vi // self.nx
            d = self.exit_dir(key)
            dx, dy = DCODE[d]
            for k in range(1, 15):
                ix = ix0 + dx * k; iy = iy0 + dy * k
                if ix < 0 or iy < 0 or ix >= self.nx or iy >= self.ny:
                    break
                v = iy * self.nx + ix
                self.blocked[v] = 0
                self.body_block[v] = 0
                if k <= 4:
                    self.exit_map[v] = p['net']
        # 保留桩线的网络标签为硬障碍（文字框估计）
        keep_net_labels = {}
        for p in self.single_pins:
            wi = p['wire_idx']
            # find label on this wire
            for a in self.labels:
                if a['parent'] == self.wires[wi]['id'] and a['key'] == 'Name':
                    keep_net_labels[wi] = a
        self.keep_label_rects = []
        for wi, a in keep_net_labels.items():
            txt = str(a['text'])
            rot = a.get('rot') or 0
            w = max(12.0, len(txt) * 6.0) + 2 * LAB_PAD
            h = 12.0 + 2 * LAB_PAD
            if abs((rot % 180) - 90) < 1:
                w, h = h, w
            x0, x1 = a['x'] - w / 2, a['x'] + w / 2
            y0, y1 = a['y'] - h / 2, a['y'] + h / 2
            self.keep_label_rects.append({'net': a['text'], 'x': a['x'], 'y': a['y'], 'rot': rot,
                                          'rect': [x0, y0, x1, y1], 'wire_idx': wi})
            self._block_rect(x0, y0, x1, y1)

    def _mark_seg(self, owner, x1, y1, x2, y2):
        ix1, iy1 = self.to_idx(x1, y1)
        ix2, iy2 = self.to_idx(x2, y2)
        if ix1 is None or ix2 is None:
            raise SystemExit('seg off grid: %s' % ((x1, y1, x2, y2),))
        if ix1 == ix2:
            step = 1 if iy2 > iy1 else -1
            for iy in range(iy1, iy2, step):
                vi = iy * self.nx + ix1
                k = vi
                if k in self.edgeV:
                    raise SystemExit('edgeV conflict %s vs %s at %s' % (self.edgeV[k], owner, self.coord(vi)))
                self.edgeV[k] = owner
            for iy in range(min(iy1, iy2), max(iy1, iy2) + 1):
                vi = iy * self.nx + ix1
                self.vocc.setdefault(vi, set()).add(owner)
        elif iy1 == iy2:
            step = 1 if ix2 > ix1 else -1
            for ix in range(ix1, ix2, step):
                vi = iy1 * self.nx + ix
                k = vi
                if k in self.edgeH:
                    raise SystemExit('edgeH conflict %s vs %s at %s' % (self.edgeH[k], owner, self.coord(vi)))
                self.edgeH[k] = owner
            for ix in range(min(ix1, ix2), max(ix1, ix2) + 1):
                vi = iy1 * self.nx + ix
                self.vocc.setdefault(vi, set()).add(owner)
        else:
            raise SystemExit('non-orthogonal seg %s' % ((x1, y1, x2, y2),))

    def _build_kept_stubs(self):
        for w in self.single_wires:
            x1, y1, x2, y2 = w['segs'][0]
            owner = 'KEEP:' + w['net'] + ':' + w['id']
            self._mark_seg(owner, x1, y1, x2, y2)
            self.kept_segs.append({'net': w['net'], 'seg': [x1, y1, x2, y2], 'owner': owner, 'wire_id': w['id']})

    # ---- 引脚出线方向（沿用原桩线方向）----
    def exit_dir(self, key):
        p = self.pin_info[key]
        w = self.wires[p['wire_idx']]['segs'][0]
        x1, y1, x2, y2 = w
        px, py = p['x'], p['y']
        # 找到从 pin 指向 stub 端的向量
        if abs(x1 - px) < 1e-6 and abs(y1 - py) < 1e-6:
            dx, dy = x2 - x1, y2 - y1
        elif abs(x2 - px) < 1e-6 and abs(y2 - py) < 1e-6:
            dx, dy = x1 - x2, y1 - y2
        else:
            raise SystemExit('stub not at pin %s' % key)
        if abs(dx) >= abs(dy):
            return 1 if dx > 0 else 2
        return 3 if dy > 0 else 4

    def edge_owner(self, vi, dx, dy):
        ix = vi % self.nx
        iy = vi // self.nx
        nix, niy = ix + dx, iy + dy
        if nix < 0 or niy < 0 or nix >= self.nx or niy >= self.ny:
            return 'OUT'
        if dy == 0:
            k = iy * self.nx + (ix if dx > 0 else nix)
            return self.edgeH.get(k)
        else:
            k = (iy if dy > 0 else niy) * self.nx + ix
            return self.edgeV.get(k)

    def neighbor(self, vi, d):
        ix = vi % self.nx
        iy = vi // self.nx
        dx, dy = DCODE[d]
        nix, niy = ix + dx, iy + dy
        if nix < 0 or niy < 0 or nix >= self.nx or niy >= self.ny:
            return None
        return niy * self.nx + nix

    def _arrival(self, wvi, d, cur_owner, goals):
        """返回 'goal' / 'free' / 'cross' / 'block'。wvi 由方向 d 到达。"""
        cur_net = cur_owner.replace('NET:', '')
        if wvi in goals:
            # 目标必须是本网树/本网引脚，不得有异网占用
            occ = self.vocc.get(wvi)
            if occ is not None and any(o != cur_owner for o in occ):
                return 'block'
            pins = self.vpins.get(wvi)
            if pins:
                for k in pins:
                    pn = self.pin_info[k].get('net')
                    if pn is None or pn != cur_net:
                        return 'block'
                    # 引脚必须从其出线侧接入（到达方向 = 出线方向的反向）
                    opp = {1: 2, 2: 1, 3: 4, 4: 3}[self.exit_dir(k)]
                    if d != opp:
                        return 'block'
            return 'goal'
        if self.blocked[wvi]:
            return 'block'
        em = self.exit_map.get(wvi)
        if em is not None and em != cur_net:
            return 'block'
        if wvi in self.vpins:
            return 'block'
        occ = self.vocc.get(wvi)
        if occ is None:
            return 'free'
        others = [o for o in occ if o != cur_owner]
        if not others:
            # 本网树上非目标不应到达；禁止穿越
            return 'block'
        if len(others) > 1:
            return 'block'
        # 异网占用：只有垂直十字（双方都是直线中段）才允许
        dx, dy = DCODE[d]
        ix = wvi % self.nx
        iy = wvi // self.nx
        o = others[0]
        def eH(x, y):
            if x < 0 or x >= self.nx - 1:
                return None
            return self.edgeH.get(y * self.nx + x)
        def eV(x, y):
            if y < 0 or y >= self.ny - 1:
                return None
            return self.edgeV.get(y * self.nx + x)
        if dy == 0:  # 我们是水平穿行 → 对方须竖直贯穿：上下两条竖边都是它，且左右无边
            if eV(ix, iy) == o and eV(ix, iy - 1) == o and eH(ix, iy) != o and eH(ix - 1, iy) != o:
                return 'cross'
            return 'block'
        else:
            if eH(ix, iy) == o and eH(ix - 1, iy) == o and eV(ix, iy) != o and eV(ix, iy - 1) != o:
                return 'cross'
            return 'block'

    def _heuristic(self, goals):
        # 多源 BFS 曼哈顿（忽略障碍）
        nx, ny = self.nx, self.ny
        dist = [-1] * (nx * ny)
        q = deque()
        for g in goals:
            dist[g] = 0
            q.append(g)
        while q:
            v = q.popleft()
            ix = v % nx
            iy = v // nx
            dv = dist[v] + 1
            if ix > 0:
                w = v - 1
                if dist[w] < 0:
                    dist[w] = dv; q.append(w)
            if ix < nx - 1:
                w = v + 1
                if dist[w] < 0:
                    dist[w] = dv; q.append(w)
            if iy > 0:
                w = v - nx
                if dist[w] < 0:
                    dist[w] = dv; q.append(w)
            if iy < ny - 1:
                w = v + nx
                if dist[w] < 0:
                    dist[w] = dv; q.append(w)
        return dist

    def astar(self, start_vi, goals, cur_owner, start_dir):
        """从 start_vi 到 goals 的 A*；返回路径顶点列表（含起终点）或 None"""
        nx, ny = self.nx, self.ny
        if start_vi in goals:
            return [start_vi]
        H = self._heuristic(goals)
        INF = float('inf')
        gscore = {}
        came = {}
        # state = vi*5 + dir
        s0 = start_vi * 5 + 0
        gscore[s0] = 0.0
        pq = [(H[start_vi], 0.0, s0)]
        cnt = 0
        goal_state = None
        while pq:
            f, g, st = heapq.heappop(pq)
            if g > gscore.get(st, INF) + 1e-9:
                continue
            vi = st // 5
            if vi in goals and st != s0:
                goal_state = st
                break
            d_in = st % 5
            # 允许的方向
            if d_in == 0:
                cand_dirs = [start_dir]
            elif self._state_forced_cross.get(st):
                cand_dirs = [d_in]
            else:
                cand_dirs = [1, 2, 3, 4]
            for d in cand_dirs:
                wvi = self.neighbor(vi, d)
                if wvi is None:
                    continue
                # 边不能被他网占用（或任何占用）
                dx, dy = DCODE[d]
                if self.edge_owner(vi, dx, dy) is not None:
                    continue
                stat = self._arrival(wvi, d, cur_owner, goals)
                if stat == 'block':
                    continue
                cost = g + 1.0
                if d_in != 0 and d != d_in:
                    cost += BEND_COST
                if stat == 'cross':
                    cost += CROSS_COST
                # 拥挤惩罚（相邻被占/受阻格）
                ix = wvi % nx; iy = wvi // nx
                crowd = 0
                for ndx, ndy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    qx, qy = ix + ndx, iy + ndy
                    if 0 <= qx < nx and 0 <= qy < ny:
                        qv = qy * nx + qx
                        if self.blocked[qv] or (qv in self.vocc and any(o != cur_owner for o in self.vocc[qv])):
                            crowd += 1
                cost += CROWD_COST * crowd
                if stat == 'goal':
                    nst = wvi * 5 + d
                    if cost < gscore.get(nst, INF):
                        gscore[nst] = cost
                        came[nst] = st
                    goal_state = nst
                    # 不立即退出：取最优
                    heapq.heappush(pq, (cost, cost, nst))
                    continue
                nst = wvi * 5 + d
                if stat == 'cross':
                    self._state_forced_cross[nst] = True
                if cost < gscore.get(nst, INF):
                    gscore[nst] = cost
                    came[nst] = st
                    heapq.heappush(pq, (cost + H[wvi], cost, nst))
            # 若堆顶已是 goal，优先弹出
        if goal_state is None:
            return None
        path = []
        cur = goal_state
        while True:
            path.append(cur // 5)
            if cur == s0:
                break
            cur = came[cur]
        path.reverse()
        return path

    def route_net(self, net, pins):
        cur_owner = 'NET:' + net
        self._state_forced_cross = {}
        # 顺序：从第一个引脚起，按最近曼哈顿距离逐个接入已有树
        remaining = list(pins)
        connected = [remaining.pop(0)]
        tree_vi = {self.pin_idx[connected[0]['ref'] + '.' + connected[0]['n']]}
        calls = []
        net_junctions = []
        raw_paths = []
        while remaining:
            # 选离树最近的未连引脚
            def dist_to_tree(p):
                vi = self.pin_idx[p['ref'] + '.' + p['n']]
                x = vi % self.nx; y = vi // self.nx
                best = 10**9
                for tv in tree_vi:
                    tx = tv % self.nx; ty = tv // self.nx
                    best = min(best, abs(x - tx) + abs(y - ty))
                return best
            remaining.sort(key=dist_to_tree)
            p = remaining.pop(0)
            svi = self.pin_idx[p['ref'] + '.' + p['n']]
            sdir = self.exit_dir(p['ref'] + '.' + p['n'])
            goals = set(tree_vi)
            # 目标树中若含起点本身？ 不可能
            goals.discard(svi)
            path = self.astar(svi, goals, cur_owner, sdir)
            if path is None:
                raise RuntimeError('%s c%d net %s: no path for %s.%s' % (self.tag, self.cluster['id'], net, p['ref'], p['n']))
            raw_paths.append((p['ref'] + '.' + p['n'], path))
            # 简化折点
            coords = [self.coord(v) for v in path]
            turns = [coords[0]]
            prev_dir = None
            for a, b in zip(coords, coords[1:]):
                d = (int(round((b[0] - a[0]) / G)), int(round((b[1] - a[1]) / G)))
                sgn = (1 if d[0] > 0 else -1 if d[0] < 0 else 0, 1 if d[1] > 0 else -1 if d[1] < 0 else 0)
                if prev_dir is not None and sgn != prev_dir:
                    turns.append(a)
                prev_dir = sgn
            turns.append(coords[-1])
            # 去重相邻
            tt = [turns[0]]
            for t in turns[1:]:
                if t != tt[-1]:
                    tt.append(t)
            segs = [[tt[i][0], tt[i][1], tt[i + 1][0], tt[i + 1][1]] for i in range(len(tt) - 1)]
            if not segs:
                raise RuntimeError('empty path segments')
            calls.append(segs)
            # 标记占用（整条路径的每段）
            for s in segs:
                self._mark_seg(cur_owner, *s)
                # 记录异网交叉点
                # 交叉点：段内被其他 owner 占据的顶点
            for v in path:
                tree_vi.add(v)
            # 更新占用（标记后树）
            connected.append(p)
            # 记录 junction：终点若在已有树内部/端点
            endv = path[-1]
            before = tree_vi  # already added
            net_junctions.append({'net': net, 'attach_to': self.coord(endv),
                                  'from_pin': p['ref'] + '.' + p['n']})
        # 记录该网
        self.route_calls.append({
            'net': net,
            'pins': [q['ref'] + '.' + q['n'] for q in pins],
            'polylines': calls,
            'junctions': net_junctions,
        })
        for segs in calls:
            for s in segs:
                self.route_segs.append({'net': net, 'seg': s, 'owner': cur_owner})

    def run(self):
        for net in self.routed_nets:
            self.route_net(net, self.groups[net])
        return self.result()

    def _box_ok(self, x, y):
        b = self.box
        return b[0] + MARGIN - 1e-6 <= x <= b[2] - MARGIN + 1e-6 and b[1] + MARGIN - 1e-6 <= y <= b[3] - MARGIN + 1e-6

    def result(self):
        # 收集所有段做几何摘要
        all_segs = []
        for r in self.route_segs:
            x1, y1, x2, y2 = r['seg']
            all_segs.append({'net': r['net'], 'owner': r['owner'], 'seg': [x1, y1, x2, y2]})
        for k in self.kept_segs:
            all_segs.append({'net': k['net'], 'owner': k['owner'], 'seg': k['seg']})
        return {
            'cluster': self.cluster['id'],
            'name': self.cluster['name'],
            'box': self.box,
            'grid': {'xs0': self.xs0, 'ys0': self.ys0, 'nx': self.nx, 'ny': self.ny},
            'routed_nets': self.routed_nets,
            'single_pins': [p['ref'] + '.' + p['n'] + '(' + p['net'] + ')' for p in self.single_pins],
            'kept_wires': [{'net': w['net'], 'id': w['id'], 'segs': w['segs']} for w in self.single_wires],
            'keep_labels': [{'net': r['net'], 'x': r['x'], 'y': r['y'], 'rot': r['rot']} for r in self.keep_label_rects],
            'route_calls': self.route_calls,
            'route_segs': self.route_segs,
            'kept_segs': [{'net': k['net'], 'owner': k['owner'], 'seg': k['seg']} for k in self.kept_segs],
            'all_segs': all_segs,
        }


def main():
    plan_out = {'meta': {'version': 'route-v1', 'grid': G, 'margin': MARGIN,
                         'costs': {'bend': BEND_COST, 'cross': CROSS_COST, 'crowd': CROWD_COST}},
                'pages': {}}
    for pg in PLAN['pages']:
        tag = pg['tag']
        if tag not in GEOM:
            continue
        gp = GEOM[tag]
        pout = {'uuid': pg['uuid'], 'name': pg['name'], 'clusters': [], 'kept_wires': [], 'routes': []}
        for cl in pg['clusters']:
            r = ClusterRouter(tag, cl, gp)
            res = r.run()
            pout['clusters'].append(res)
            pout['kept_wires'].extend(res['kept_wires'])
            pout['routes'].extend(res['route_calls'])
            print('%s c%d %-22s routed=%s  singles=%d  calls=%d  segs=%d' % (
                tag, cl['id'], cl['name'], res['routed_nets'], len(res['kept_wires']),
                sum(len(c['polylines']) for c in res['route_calls']),
                sum(len(c['polylines']) for c in res['route_calls']) and len(res['route_segs'])))
        plan_out['pages'][tag] = pout
    json.dump(plan_out, open(ROOT + 'design/uno-route-plan-v1.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('written design/uno-route-plan-v1.json')


if __name__ == '__main__':
    main()
