#!/usr/bin/env python3
"""Vega v2: esqueleto 2D que se dibuja como pixel art.

Vega esta recostado en el suelo con las piernas estiradas y cruzadas en los tobillos,
la laptop sobre las piernas. Cada parte del cuerpo es una forma (capsula, circulo,
poligono) unida a un hueso; las animaciones mueven los huesos con curvas suaves y cada
cuadro se rasteriza con sombreado de 4 tonos y contorno selectivo.

    python3 tools/vega_rig.py json salida.json.gz  # cuadros + animaciones (para la PC y el telefono)
    python3 tools/vega_rig.py png carpeta/          # hoja de cuadros clave
    python3 tools/vega_rig.py video carpeta/        # un MP4 y un GIF por animacion (ffmpeg + Pillow)
"""
import json
import math
import os
import random
import sys

W, H = 92, 66
FPS = 12
LIGHT = (-0.55, -0.83)           # luz desde arriba a la izquierda

# --------------------------------------------------------------------------- paleta
# cada rampa: [contorno, sombra profunda, sombra, base, luz, brillo]
RAMPS = {
    'hood':  ['#08080b', '#141419', '#1f1f27', '#2b2b35', '#3b3b48', '#55556a'],
    'legF':  ['#060609', '#101015', '#18181e', '#202028', '#2a2a34', '#363642'],   # pierna de atras
    'legN':  ['#08080b', '#17171d', '#212129', '#2c2c36', '#3a3a46', '#4c4c5a'],   # pierna de enfrente
    'skin':  ['#4a2418', '#9c5c3c', '#bf7a52', '#dc9a6c', '#efb588', '#fbd2ac'],
    'cap':   ['#07070a', '#141418', '#1d1d22', '#27272e', '#34343d', '#484853'],
    'shoe':  ['#3c3e4a', '#8e90a0', '#b4b6c4', '#d6d8e2', '#eeeff4', '#ffffff'],
    'lap':   ['#22242c', '#5c6070', '#7c8292', '#9ea4b2', '#bcc2ce', '#d8dce6'],
}
EXTRA = {
    'eye': '#101014', 'white': '#f4f4f8', 'mouth': '#8c4a3a', 'blush': '#e88c78',
    'sole': '#8a8c9a', 'lace': '#9aa0b0', 'string': '#d8d8e0',
    'glow': '#7fe0ff', 'glow2': '#4aa8d8', 'screen': '#1a2a3a',
    'R': '#e23838', 'O': '#d97757', 'Y': '#ffce3a', 'G': '#46d26e', 'U': '#a06eff', 'T': '#3a8cff', 'P': '#ff6fae',
    'spark': '#d97757', 'spark2': '#ffd27a', 'zz': '#e8e8f0', 'zz2': '#9aa0b4',
    'alert': '#ff3b3b', 'alertw': '#ffffff', 'angry': '#ff4a4a', 'angry2': '#ffb02e', 'steam': '#c8ccd8',
    'shadow': '#101016',
}

PALETTE = {}
_chars = iter('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789!#$%&()*+,-/:;<=>?@[]^_`{|}~')
CODE = {}
for name, ramp in RAMPS.items():
    for i, col in enumerate(ramp):
        ch = next(_chars)
        PALETTE[ch] = col
        CODE[(name, i)] = ch
for name, col in EXTRA.items():
    ch = next(_chars)
    PALETTE[ch] = col
    CODE[name] = ch


def lerp(a, b, t):
    return a + (b - a) * t


def ease(t):
    return t * t * (3 - 2 * t)


# --------------------------------------------------------------------------- lienzo
class Canvas:
    def __init__(self):
        self.px = [['.'] * W for _ in range(H)]
        self.part = [[0] * W for _ in range(H)]
        self.nparts = 0

    def set(self, x, y, ch):
        if 0 <= x < W and 0 <= y < H:
            self.px[y][x] = ch

    def get(self, x, y):
        return self.px[y][x] if 0 <= x < W and 0 <= y < H else '.'

    def shape(self, ramp, inside, normal, outline=True, bias=0.0):
        """Rasteriza una forma: inside(x,y)->bool, normal(x,y)->(nx,ny) unitario."""
        self.nparts += 1
        pid = self.nparts
        mask = set()
        for y in range(H):
            for x in range(W):
                if inside(x + 0.5, y + 0.5):
                    mask.add((x, y))
        for (x, y) in mask:
            nx, ny = normal(x + 0.5, y + 0.5)
            d = nx * LIGHT[0] + ny * LIGHT[1] + bias
            idx = 5 if d > 0.72 else 4 if d > 0.3 else 3 if d > -0.15 else 2 if d > -0.6 else 1
            self.px[y][x] = CODE[(ramp, idx)]
            self.part[y][x] = pid
        if outline:
            edge = []
            for (x, y) in mask:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    q = (x + dx, y + dy)
                    if q in mask:
                        continue
                    outside_empty = not (0 <= q[0] < W and 0 <= q[1] < H) or self.px[q[1]][q[0]] == '.'
                    edge.append((x, y, outside_empty))
                    break
            for x, y, empty in edge:
                # contorno selectivo: negro hacia afuera, tono oscuro propio contra otras partes
                self.px[y][x] = CODE[(ramp, 0)] if empty else CODE[(ramp, 1)]
        return mask

    def capsule(self, ramp, a, b, r0, r1=None, **kw):
        r1 = r0 if r1 is None else r1
        ax, ay = a
        bx, by = b
        vx, vy = bx - ax, by - ay
        L2 = vx * vx + vy * vy or 1e-6

        def proj(x, y):
            t = max(0.0, min(1.0, ((x - ax) * vx + (y - ay) * vy) / L2))
            cx, cy = ax + vx * t, ay + vy * t
            return t, cx, cy

        def inside(x, y):
            t, cx, cy = proj(x, y)
            r = lerp(r0, r1, t)
            return (x - cx) ** 2 + (y - cy) ** 2 <= r * r

        def normal(x, y):
            t, cx, cy = proj(x, y)
            r = lerp(r0, r1, t) or 1
            nx, ny = (x - cx) / r, (y - cy) / r
            return nx, ny
        return self.shape(ramp, inside, normal, **kw)

    def ellipse(self, ramp, c, rx, ry, rot=0.0, **kw):
        cx, cy = c
        cs, sn = math.cos(rot), math.sin(rot)

        def loc(x, y):
            dx, dy = x - cx, y - cy
            return (dx * cs + dy * sn) / rx, (-dx * sn + dy * cs) / ry

        def inside(x, y):
            u, v = loc(x, y)
            return u * u + v * v <= 1.0

        def normal(x, y):
            u, v = loc(x, y)
            return u * cs - v * sn, u * sn + v * cs
        return self.shape(ramp, inside, normal, **kw)

    def poly(self, ramp, pts, shade=(0.0, 0.0), **kw):
        def inside(x, y):
            c = False
            j = len(pts) - 1
            for i in range(len(pts)):
                xi, yi = pts[i]
                xj, yj = pts[j]
                if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-9) + xi:
                    c = not c
                j = i
            return c
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        span = max(max(abs(p[0] - cx), abs(p[1] - cy)) for p in pts) or 1

        def normal(x, y):
            return ((x - cx) / span + shade[0], (y - cy) / span + shade[1])
        return self.shape(ramp, inside, normal, **kw)

    def dot(self, x, y, name):
        self.set(int(round(x)), int(round(y)), CODE[name] if isinstance(name, str) else CODE[name])

    def text(self, x, y, rows, colors):
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch in colors:
                    self.set(int(x) + i, int(y) + j, CODE[colors[ch]])


# --------------------------------------------------------------------------- pose
BASE_POSE = {
    'hip': (66.0, 49.0),       # cadera (sentado en el suelo)
    'lean': 0.0,               # inclinacion extra del torso (radianes, + = hacia atras)
    'breath': 0.0,             # 0..1
    'head_dx': 0.0, 'head_dy': 0.0, 'head_rot': 0.0,
    'eyes': 'open',            # open, half, closed, down, user, angry
    'mouth': 'neutral',        # neutral, smile, open, frown, o
    'lid': 1.0,                # 0 = laptop cerrada, 1 = abierta
    'armN': 'type',            # type, rest, wave, head
    'armF': 'type',
    'armN2': None, 'armF2': None,   # brazo destino: se mezcla con arm_mix (0..1) para moverse suave
    'arm_mix': 0.0,
    't_wave': 0.0,
    'fingersN': (0, 0, 0), 'fingersF': (0, 0, 0),
    'foot_wiggle': 0.0,        # pie de arriba moviendose
    'glow': 0.0,               # brillo de pantalla en la cara
    'fx': [],                  # efectos encima: (tipo, params)
}


def solve(p):
    """Calcula puntos del esqueleto a partir de la pose."""
    hx, hy = p['hip']
    tl = 21.0 + p['breath'] * 0.7
    dx, dy = math.sin(0.16 + p['lean']), -math.cos(0.16 + p['lean'])   # torso un poco hacia atras
    neck = (hx + dx * tl, hy + dy * tl)
    chest = (hx + dx * tl * 0.62, hy + dy * tl * 0.62 - p['breath'] * 0.5)
    head = (neck[0] + 0.5 + p['head_dx'], neck[1] - 7.5 + p['head_dy'])
    shoulder = (neck[0] - 2.5, neck[1] + 4.0 - p['breath'] * 0.5)
    return {'hip': (hx, hy), 'neck': neck, 'chest': chest, 'head': head, 'shoulder': shoulder, 'dir': (dx, dy)}


def arm_target(p, which, sk):
    """Devuelve (codo, mano) para el brazo, mezclando hacia armN2/armF2 si hay transicion."""
    a = _arm(p, which, sk, p['armN'] if which == 'N' else p['armF'])
    dest = p['armN2'] if which == 'N' else p['armF2']
    if not dest or p['arm_mix'] <= 0:
        return a
    b = _arm(p, which, sk, dest)
    k = ease(min(1.0, p['arm_mix']))
    return ((lerp(a[0][0], b[0][0], k), lerp(a[0][1], b[0][1], k)),
            (lerp(a[1][0], b[1][0], k), lerp(a[1][1], b[1][1], k)))


def arm_mode(p, which):
    """Modo que manda en el dibujo (dedos, mano abierta)."""
    m = p['armN'] if which == 'N' else p['armF']
    d = p['armN2'] if which == 'N' else p['armF2']
    return d if d and p['arm_mix'] >= 0.5 else m


def _arm(p, which, sk, mode):
    sx, sy = sk['shoulder']
    off = 0 if which == 'N' else 3.5
    if mode == 'type':
        hand = (52.0 + off, 41.0 - off * 0.25)
        elbow = (sx - 4.0 + off * 0.5, sy + 11.0)
    elif mode == 'rest':
        hand = (57.0 + off, 46.0)
        elbow = (sx - 2.5 + off * 0.4, sy + 11.5)
    elif mode == 'wave':
        t = p['t_wave']
        sway = math.sin(t * math.pi * 2) * 3.0
        elbow = (sx - 10.0, sy - 4.0)
        hand = (sx - 15.0 + sway, sy - 15.0 + abs(sway) * 0.3)
    elif mode == 'head':     # manos a la cabeza (frustracion)
        hxh, hyh = sk['head']
        elbow = (sx - 9.0 + off, sy - 3.0)
        hand = (hxh - 5.0 + off * 1.6, hyh - 6.5)
    else:
        hand, elbow = (57.0, 46.0), (sx - 2, sy + 11)
    return elbow, hand


def blend(a, b, t):
    """Mezcla dos poses (numeros y tuplas), lo discreto cambia a la mitad."""
    out = {}
    for k in a:
        va, vb = a[k], b.get(k, a[k])
        if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
            out[k] = lerp(va, vb, t)
        elif isinstance(va, tuple) and len(va) == len(vb) and all(isinstance(x, (int, float)) for x in va):
            out[k] = tuple(lerp(x, y, t) for x, y in zip(va, vb))
        else:
            out[k] = vb if t >= 0.5 else va
    return out


# --------------------------------------------------------------------------- dibujo
STICKERS = [  # (u, v) dentro de la tapa (0..1), dibujo, colores
    (0.05, 0.05, ['RRR', 'R#R', 'RRR'], {'R': 'R', '#': ('lap', 0)}),
    (0.75, 0.10, ['.O.', 'OOO', '.O.'], {'O': 'O'}),
    (0.20, 0.70, ['Y.', 'YY', '.Y'], {'Y': 'Y'}),
    (0.85, 0.80, ['GG', 'GG'], {'G': 'G'}),
    (0.45, 0.40, ['P.P', 'PPP', '.P.'], {'P': 'P'}),
]


def draw_frame(p):
    c = Canvas()
    sk = solve(p)
    hx, hy = sk['hip']

    # sombra en el suelo
    for x in range(4, 86):
        d = abs(x - 45) / 41.0
        if d < 1:
            c.set(x, 62, CODE['shadow'])
            if d < 0.85:
                c.set(x, 63, CODE['shadow'])

    # ---- brazo de atras (asoma la mano sobre el teclado)
    elbowF, handF = arm_target(p, 'F', sk)
    sF = (sk['shoulder'][0] + 2.0, sk['shoulder'][1] - 0.5)
    c.capsule('hood', sF, elbowF, 3.4, 3.0, bias=-0.35)
    c.capsule('hood', elbowF, (handF[0] + 1.5, handF[1]), 3.0, 2.5, bias=-0.35)
    c.ellipse('skin', handF, 2.7, 2.0, bias=-0.3)

    # ---- pierna de atras: muslo + espinilla, tobillo arriba a la izquierda
    kneeF = (41.0, 42.5)
    ankF = (20.0, 56.0)
    c.capsule('legF', (hx - 3, hy - 2.5), kneeF, 5.6, 4.6)
    c.capsule('legF', kneeF, ankF, 4.4, 3.2)
    draw_shoe(c, ankF, 0.0, far=True)

    # ---- torso (sudadera) + capucha en la espalda
    nx, ny = sk['neck']
    dx, dy = sk['dir']
    c.capsule('hood', (hx + 1.5, hy - 3.0), (nx + 1.0, ny + 4.0), 9.6 + p['breath'] * 0.4, 8.4 + p['breath'] * 0.5)
    c.capsule('hood', (nx + 6.0, ny + 1.0), (nx + 8.0, ny + 9.0), 4.0, 3.6, bias=-0.2)   # capucha
    # bolsillo canguro
    for i in range(-4, 5):
        c.set(int(hx - 3 + i), int(hy - 9), CODE[('hood', 1)])
    for k in range(3):
        c.set(int(hx - 7), int(hy - 8 + k), CODE[('hood', 1)])
        c.set(int(hx + 1), int(hy - 8 + k), CODE[('hood', 1)])
    # cordones de la capucha
    sx0, sy0 = nx - 3.0, ny + 3.5
    for k in range(5):
        c.set(int(sx0 - k * 0.2), int(sy0 + k), CODE['string'])
        c.set(int(sx0 + 2 - k * 0.2), int(sy0 + k), CODE['string'])

    # ---- pierna de enfrente: cruza sobre la otra y el pie queda abajo
    kneeN = (44.0, 55.0)
    ankN = (16.0, 49.0)
    c.capsule('legN', (hx - 1, hy + 3.0), kneeN, 5.8, 4.8)
    c.capsule('legN', kneeN, ankN, 4.8, 3.4)
    draw_shoe(c, ankN, p['foot_wiggle'], far=False)

    # ---- laptop sobre los muslos
    draw_laptop(c, p)

    # ---- cabeza
    draw_head(c, p, sk)

    # ---- brazo de enfrente (encima de todo menos la cabeza cuando se toca la cabeza)
    elbowN, handN = arm_target(p, 'N', sk)
    sN = sk['shoulder']
    c.capsule('hood', sN, elbowN, 3.0, 2.6)
    c.capsule('hood', elbowN, handN, 2.6, 2.1)
    # puno de la manga
    c.ellipse('hood', (lerp(elbowN[0], handN[0], 0.8), lerp(elbowN[1], handN[1], 0.8)), 2.4, 2.4, bias=0.25)
    c.ellipse('skin', handN, 2.3, 1.7)
    if arm_mode(p, 'N') == 'type':
        draw_fingers(c, handN, p['fingersN'])
    elif arm_mode(p, 'N') == 'wave':     # mano abierta saludando
        wx, wy = int(round(handN[0])), int(round(handN[1]))
        for i in range(4):
            fx_, top = wx - 2 + i, wy - 3 - (1 if i in (1, 2) else 0)
            for y in range(top, wy - 1):
                c.set(fx_, y, CODE[('skin', 4 if i < 2 else 3)])
            c.set(fx_, top - 1, CODE[('skin', 0)])
        c.set(wx + 2, wy, CODE[('skin', 3)]); c.set(wx + 3, wy - 1, CODE[('skin', 3)])
    if arm_mode(p, 'F') == 'type':
        draw_fingers(c, (handF[0], handF[1] + 0.3), p['fingersF'], dark=True)

    # ---- efectos
    for fx in p['fx']:
        draw_fx(c, fx, sk)
    return c.px


def draw_shoe(c, ank, wiggle, far):
    """Tenis blanco con la punta hacia arriba (la pierna esta estirada)."""
    ax, ay = ank
    tilt = -0.15 + wiggle * 0.35
    b = 0.15 if far else 0.45
    toe = (ax - 2.5 + math.sin(tilt) * 4.0, ay - 6.5 + abs(math.sin(tilt)) * 1.0)
    c.ellipse('shoe', (ax - 1.5, ay - 1.0), 3.6, 3.0, rot=0.3, bias=b)          # talon
    c.ellipse('shoe', toe, 3.0, 4.2, rot=tilt, bias=b)                           # empeine y punta
    # suela de goma del lado izquierdo
    for k in range(-4, 4):
        x = int(round(toe[0] - 3.0 + math.sin(tilt) * k * 0.6))
        y = int(round(toe[1] + k + 2))
        if c.get(x + 1, y) != '.':
            c.set(x, y, CODE['sole'])
    if not far:   # cordones
        for k in range(3):
            c.set(int(round(toe[0] + 0.5 + k * 0.3)), int(round(toe[1] + 1 + k * 1.3)), CODE['lace'])


def draw_laptop(c, p):
    # base sobre los muslos
    bx0, by = 43.0, 44.0
    base = [(bx0, by), (bx0 + 16.0, by - 1.6), (bx0 + 16.0, by + 0.6), (bx0, by + 2.2)]
    c.poly('lap', base, shade=(0.0, -0.4))
    # tapa: gira alrededor de la bisagra (izquierda de la base)
    a = lerp(math.radians(-6), math.radians(-96), ease(p['lid']))   # cerrada = acostada sobre la base
    hinge = (bx0 + 0.5, by + 0.2)
    L, T = 16.0, 1.6
    ux, uy = math.cos(a), math.sin(a)
    nxl, nyl = -uy, ux
    # la tapa se ve de atras en 3/4: rectangulo con perspectiva
    width = lerp(1.6, 16.0, ease(p['lid']))
    tip = (hinge[0] + ux * L, hinge[1] + uy * L)
    pts = [hinge, tip, (tip[0] - width * 0.75, tip[1] - 0.5), (hinge[0] - width * 0.75, hinge[1] + 0.2)]
    if p['lid'] < 0.15:
        pts = [hinge, (hinge[0] + 16, hinge[1] - 1.8), (hinge[0] + 16, hinge[1] - 3.6), (hinge[0], hinge[1] - 1.8)]
    mask = c.poly('lap', pts, shade=(-0.2, 0.0))
    if p['lid'] > 0.6 and mask:
        xs = [m[0] for m in mask]
        ys = [m[1] for m in mask]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        for (u, v, rows, cols) in STICKERS:
            sx = int(x0 + 1 + u * (x1 - x0 - 4))
            sy = int(y0 + 1 + v * (y1 - y0 - 4))
            for j, row in enumerate(rows):
                for i, ch in enumerate(row):
                    if ch in cols and (sx + i, sy + j) in mask:
                        col = cols[ch]
                        c.set(sx + i, sy + j, CODE[col] if isinstance(col, str) else CODE[col])
        # filo de la pantalla brillando (lado que mira a Vega)
        for y in range(y0 + 1, y1):
            row = [m[0] for m in mask if m[1] == y]
            if row:
                c.set(max(row), y, CODE['glow'] if p['glow'] > 0.5 else CODE['glow2'])
    # teclas
    for i in range(7):
        c.set(int(bx0 + 3 + i * 1.8), int(by - 0.2 - i * 0.18), CODE[('lap', 1)])


def draw_fingers(c, hand, f, dark=False):
    hx, hy = hand
    ramp = 'skin'
    for i, up in enumerate(f):
        x = int(round(hx - 1.5 + i * 1.2))
        y = int(round(hy + 1.6 - up))
        c.set(x, y, CODE[(ramp, 2 if dark else 3)])
        if not up:
            c.set(x, y + 1, CODE[(ramp, 1)])


def draw_head(c, p, sk):
    hx, hy = sk['head']
    hx += 0.0
    # cuello
    c.capsule('skin', (sk['neck'][0] + 0.5, sk['neck'][1] + 2), (hx + 0.5, hy + 5), 3.0, bias=-0.4)
    # cabeza (de perfil 3/4 mirando a la izquierda)
    c.ellipse('skin', (hx, hy + 0.5), 7.4, 7.8, rot=p['head_rot'])
    # pelo en la nuca
    c.ellipse('cap', (hx + 5.0, hy + 2.0), 2.8, 4.2, bias=-0.3, outline=False)
    # oreja
    ex, ey = int(round(hx + 2.0)), int(round(hy + 1.5))
    c.set(ex, ey, CODE[('skin', 2)]); c.set(ex, ey + 1, CODE[('skin', 2)]); c.set(ex + 1, ey, CODE[('skin', 1)])
    c.set(ex, ey - 1, CODE[('skin', 3)])
    # gorra: copa + visera hacia la izquierda
    c.ellipse('cap', (hx + 0.8, hy - 4.2), 8.1, 5.0, rot=p['head_rot'] - 0.12)
    brim = [(hx - 3.5, hy - 4.6), (hx - 14.0, hy - 3.4), (hx - 14.0, hy - 1.8), (hx - 3.5, hy - 2.0)]
    c.poly('cap', brim, shade=(0.0, -0.3))
    # cara
    fx, fy = int(round(hx - 4.2)), int(round(hy + 0.6))
    eyes = p['eyes']
    E = CODE['eye']
    if eyes == 'open':
        c.set(fx, fy, E); c.set(fx, fy + 1, E)
    elif eyes == 'half':
        c.set(fx, fy + 1, E); c.set(fx - 1, fy + 1, E)
    elif eyes == 'closed':
        c.set(fx, fy + 1, E); c.set(fx - 1, fy + 1, E); c.set(fx + 1, fy + 1, E)
    elif eyes == 'down':
        c.set(fx - 1, fy + 1, E); c.set(fx - 1, fy + 2, E)
    elif eyes == 'user':
        c.set(fx + 1, fy, E); c.set(fx + 1, fy + 1, E); c.set(fx + 1, fy - 1, CODE[('skin', 5)])
    elif eyes == 'angry':
        c.set(fx, fy + 1, E); c.set(fx - 1, fy, E); c.set(fx + 1, fy + 1, E)
    # ceja / sombra de la visera
    for i in range(-1, 3):
        if c.get(fx + i, fy - 2) == CODE[('skin', 3)] or c.get(fx + i, fy - 2) == CODE[('skin', 4)]:
            c.set(fx + i, fy - 2, CODE[('skin', 2)])
    # nariz
    if c.get(fx - 3, fy + 2) != '.':
        c.set(fx - 3, fy + 2, CODE[('skin', 4)])
    # boca
    m = p['mouth']
    M = CODE['mouth']
    mx, my = fx - 1, fy + 4
    if m == 'neutral':
        c.set(mx, my, M)
    elif m == 'smile':
        c.set(mx - 1, my - 1, M); c.set(mx, my, M); c.set(mx + 1, my, M)
    elif m == 'open':
        c.set(mx, my, M); c.set(mx, my + 1, M); c.set(mx - 1, my, M)
    elif m == 'frown':
        c.set(mx - 1, my + 1, M); c.set(mx, my, M); c.set(mx + 1, my + 1, M)
    elif m == 'o':
        c.set(mx, my, M); c.set(mx, my + 1, M)
    # mejilla
    c.set(fx + 2, fy + 2, CODE['blush'])
    # luz de la pantalla en la cara
    if p['glow'] > 0:
        for y in range(fy - 1, fy + 5):
            for x in range(fx - 4, fx + 1):
                ch = c.get(x, y)
                if ch == CODE[('skin', 3)]:
                    c.set(x, y, CODE[('skin', 4)])


def draw_fx(c, fx, sk):
    kind, a = fx[0], fx[1:]
    hx, hy = sk['head']
    if kind == 'spark':           # chispa de Claude girando y flotando
        t, = a
        cx, cy = 36 + math.sin(t * 2 * math.pi) * 1.0, 21
        r = 2.5 + 0.8 * math.sin(t * 4 * math.pi)
        for k in range(8):
            ang = t * 2 * math.pi * 0.5 + k * math.pi / 4
            rr = r if k % 2 == 0 else r * 0.55
            for s in range(1, int(rr) + 1):
                c.set(int(round(cx + math.cos(ang) * s)), int(round(cy + math.sin(ang) * s)), CODE['spark'])
        c.set(int(round(cx)), int(round(cy)), CODE['spark2'])
    elif kind == 'bits':          # simbolos de codigo subiendo desde la laptop
        t, = a
        for i in range(3):
            tt = (t + i / 3.0) % 1.0
            x = 38 + i * 5 + math.sin((tt + i) * 6) * 1.2
            y = 32 - tt * 16
            if tt < 0.85:
                col = 'glow' if tt < 0.5 else 'glow2'
                glyph = [['x.x', '.x.', 'x.x'], ['.x.', 'x.x', '.x.'], ['xx', 'x.', 'xx']][i]
                c.text(x, y, glyph, {'x': col})
    elif kind == 'zzz':
        t, = a
        for i in range(3):
            tt = (t + i / 3.0) % 1.0
            x = hx + 4 + tt * 9 + math.sin(tt * 7) * 1.5
            y = hy - 9 - tt * 12
            big = tt > 0.35
            glyph = ['zzz', '..z', '.z.', 'zzz'] if big else ['zz', '.z', 'zz']
            c.text(x, y, glyph, {'z': 'zz' if tt < 0.7 else 'zz2'})
    elif kind == 'alert':
        t, = a        # 0..1 aparece con rebote
        s = min(1.0, t * 3)
        bounce = math.sin(min(1.0, t * 2.5) * math.pi) * 2 if t < 0.4 else 0
        x, y = hx + 6, hy - 18 - bounce
        rows = ['.KKK.', 'KAAAK', 'KAWAK', 'KAWAK', 'KAWAK', 'KAAAK', 'KAWAK', 'KAAAK', '.KKK.'] if s >= 1 else \
               ['.KK.', 'KAAK', 'KAWK', 'KAAK', 'KAWK', '.KK.']
        c.text(x, y + (0 if s >= 1 else 3), rows, {'K': ('hood', 0), 'A': 'alert', 'W': 'alertw'})
    elif kind == 'angry':         # nube de enojo con simbolos
        t, = a
        x, y = hx - 26, hy - 14 + math.sin(t * 12) * 0.8
        rows = ['...KKKKKKKK...',
                '..KAAAAAAAAK..',
                '.KA#..@..$.AK.',
                'KAA#.@.@.$$AAK',
                'KAA#..@..$.AAK',
                '.KAAAAAAAAAAK.',
                '..KKKKKKKKKK..']
        if int(t * 6) % 2:
            rows = [r.replace('#', '!').replace('$', '#') for r in rows]
        c.text(x, y, rows, {'K': ('hood', 0), 'A': 'angry', '#': 'angry2', '@': 'alertw', '$': 'angry2', '!': 'alertw'})
        if int(t * 8) % 2 == 0:   # vena de enojo
            c.text(hx + 4, hy - 10, ['A.A', '.A.', 'A.A'], {'A': 'angry'})
    elif kind == 'steam':         # resoplido
        t, = a
        for i in range(2):
            tt = (t + i * 0.5) % 1
            c.text(hx - 9 - tt * 4, hy + 2 - tt * 3, ['s.', '.s'] if i else ['.s', 's.'],
                   {'s': 'steam'})


# --------------------------------------------------------------------------- animaciones
def P(**kw):
    p = dict(BASE_POSE)
    p.update(kw)
    return p


def breath_at(t, period=2.6):
    return 0.5 - 0.5 * math.cos(2 * math.pi * t / period)


def fingers_pattern(i, seed):
    rnd = random.Random(seed * 1000 + i)
    return tuple(rnd.choice((0, 0, 1)) for _ in range(3))


def anim_idle():
    """Respira, parpadea, mira alrededor y mueve el pie. Laptop cerrada, manos descansando."""
    frames = []
    n = 48  # 4 s
    for i in range(n):
        t = i / FPS
        b = breath_at(t, 2.0)
        blink = 'half' if i in (20, 23) else 'closed' if i in (21, 22) else 'open'
        look = ease(min(1, max(0, (i - 28) / 4))) - ease(min(1, max(0, (i - 40) / 4)))
        p = P(breath=b, head_dy=b * 0.6, lid=0.0, armN='rest', armF='rest',
              eyes='user' if look > 0.5 else blink, mouth='smile' if look > 0.5 else 'neutral',
              head_dx=look * 0.6, foot_wiggle=0.5 + 0.5 * math.sin(t * 3.2) if i < 16 else 0.0)
        frames.append(p)
    return frames


def anim_type(seed=1, claude=False):
    frames = []
    n = 36
    for i in range(n):
        t = i / FPS
        b = breath_at(t, 2.4)
        p = P(breath=b, head_dy=0.4 + b * 0.5, lid=1.0, eyes='down',
              fingersN=fingers_pattern(i, seed), fingersF=fingers_pattern(i, seed + 7),
              glow=1.0 if (i // 3) % 4 else 0.0, head_dx=-0.4)
        if i in (14, 15):
            p['eyes'] = 'closed' if i == 15 else 'half'
        if claude:
            p['fx'] = [('spark', i / n * 2), ('bits', i / n * 2)]
            p['fingersN'] = fingers_pattern(i // 2, seed)
            p['fingersF'] = (0, 0, 0)
        frames.append(p)
    return frames


def anim_lid(opening=True):
    frames = []
    n = 10
    for i in range(n):
        k = ease(i / (n - 1))
        lid = k if opening else 1 - k
        frames.append(P(lid=lid, armN='rest', armF='rest', armN2='type', armF2='type', arm_mix=lid,
                        eyes='down' if lid > 0.3 else 'open',
                        glow=1.0 if lid > 0.7 else 0.0, breath=0.3))
    return frames


def anim_wave():
    frames = []
    n = 24
    for i in range(n):
        up = ease(min(1, i / 4)) * ease(min(1, (n - 1 - i) / 4))
        p = P(lid=0.0, armF='rest', armN='rest', armN2='wave', arm_mix=up, t_wave=i / 8.0,
              eyes='user', mouth='smile', breath=0.5, head_dx=0.6, head_dy=-0.4 * up)
        frames.append(p)
    return frames


def anim_sleep():
    frames = []
    n = 48
    for i in range(n):
        t = i / FPS
        b = breath_at(t, 4.0)
        frames.append(P(lid=0.0, armN='rest', armF='rest', eyes='closed', mouth='o' if b > 0.6 else 'neutral',
                        breath=b, head_dy=2.0 + b, head_dx=0.8, lean=0.08, fx=[('zzz', i / n * 2)]))
    return frames


def anim_alert():
    frames = []
    n = 24
    for i in range(n):
        t = i / FPS
        b = breath_at(t, 2.0)
        frames.append(P(lid=1.0, eyes='user', mouth='o', breath=b, head_dx=0.8, head_dy=-0.5 + b * 0.4,
                        glow=1.0, fx=[('alert', min(1.0, i / 12.0) if i < 12 else 1.0)]))
    return frames


def anim_frustrated():
    """Error: sorpresa, se agarra la gorra, sacude la cabeza, nube de enojo, resopla y vuelve."""
    frames = []
    n = 40
    for i in range(n):
        p = P(lid=1.0, glow=1.0, breath=0.4)
        if i < 4:                                  # sorpresa
            p.update(eyes='user', mouth='o', head_dy=-0.8 * ease(i / 3))
        elif i < 10:                               # sube las manos a la cabeza
            k = (i - 4) / 5
            p.update(armN='type', armF='type', armN2='head', armF2='head', arm_mix=k,
                     eyes='angry', mouth='frown', head_dy=-0.8)
        elif i < 24:                               # sacude la cabeza
            k = i - 10
            p.update(armN='head', armF='head', eyes='angry', mouth='frown',
                     head_dx=math.sin(k * 1.4) * 1.3, head_dy=-0.8, fx=[('angry', k / 14.0)])
        elif i < 30:                               # baja los brazos y resopla
            k = (i - 24) / 5
            p.update(armN='head', armF='head', armN2='rest', armF2='rest', arm_mix=k,
                     eyes='half', mouth='open', breath=1.0 - k * 0.8, head_dy=0.8 * k, fx=[('steam', k)])
        else:                                      # vuelve al teclado
            k = (i - 30) / 9
            p.update(armN='rest', armF='rest', armN2='type', armF2='type', arm_mix=k,
                     eyes='down', mouth='neutral', head_dy=0.8 - 0.4 * k)
        frames.append(p)
    return frames


ANIM_BUILDERS = {
    # nombre: (repite, generador)
    'idle': (True, anim_idle),
    'type': (True, lambda: anim_type(1)),
    'claude': (True, lambda: anim_type(3, claude=True)),
    'laptop_out': (False, lambda: anim_lid(True)),
    'laptop_in': (False, lambda: anim_lid(False)),
    'wave': (False, anim_wave),
    'sleep': (True, anim_sleep),
    'alert': (True, anim_alert),
    'frustrated': (False, anim_frustrated),
}

# compatibilidad con el reproductor: animaciones cortas que usaba la v1
ALIASES = {'blink': 'idle', 'look': 'idle', 'type_blink': 'type'}


def build():
    frames, index, anims = [], {}, {}
    for name, (loop, gen) in ANIM_BUILDERS.items():
        seq = []
        for pose in gen():
            px = draw_frame(pose)
            key = '\n'.join(''.join(r) for r in px)
            if key not in index:
                index[key] = 'f%d' % len(frames)
                frames.append(px)
            fid = index[key]
            if seq and seq[-1][0] == fid:
                seq[-1][1] += int(1000 / FPS)
            else:
                seq.append([fid, int(1000 / FPS)])
        anims[name] = {'loop': loop, 'frames': seq}
    return frames, anims


def export_json(path, digits):
    frames, anims = build()
    data = {'w': W, 'h': H, 'version': 2, 'palette': PALETTE, 'digits': digits,
            'frames': {'f%d' % i: [''.join(r) for r in fr] for i, fr in enumerate(frames)},
            'anims': anims}
    raw = json.dumps(data, separators=(',', ':'))
    if path.endswith('.gz'):
        import gzip
        with gzip.open(path, 'wt', compresslevel=9) as fh:
            fh.write(raw)
    else:
        with open(path, 'w') as fh:
            fh.write(raw)
    return len(frames)


def to_image(px, scale, bg=(14, 14, 18)):
    from PIL import Image
    im = Image.new('RGB', (W, H), bg)
    p = im.load()
    for y in range(H):
        for x in range(W):
            ch = px[y][x]
            if ch in PALETTE:
                h = PALETTE[ch]
                p[x, y] = (int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16))
    return im.resize((W * scale, H * scale), Image.NEAREST)


def export_videos(folder, scale=8):
    import subprocess
    import tempfile
    os.makedirs(folder, exist_ok=True)
    for name, (loop, gen) in ANIM_BUILDERS.items():
        poses = gen()
        reps = 3 if loop else 2
        imgs = [to_image(draw_frame(p), scale) for p in poses]
        with tempfile.TemporaryDirectory() as td:
            k = 0
            for _ in range(reps):
                for im in imgs:
                    im.save(os.path.join(td, '%04d.png' % k))
                    k += 1
            out = os.path.join(folder, 'vega-%s.mp4' % name)
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i',
                            os.path.join(td, '%04d.png'), '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                            '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2:flags=neighbor', '-r', '24', out], check=True)
        imgs[0].save(os.path.join(folder, 'vega-%s.gif' % name), save_all=True, append_images=imgs[1:],
                     duration=int(1000 / FPS), loop=0)


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'json':
        here = os.path.dirname(os.path.abspath(__file__))
        sys.path.insert(0, os.path.join(here, '..', 'config', 'includes.chroot', 'usr', 'share', 'crackos', 'vega'))
        from vega_sprites import DIGITS
        print(export_json(sys.argv[2], DIGITS), 'cuadros')
    elif cmd == 'png':
        os.makedirs(sys.argv[2], exist_ok=True)
        from PIL import Image
        keys = [('idle', 0), ('idle', 30), ('type', 3), ('claude', 5), ('laptop_out', 5), ('wave', 10),
                ('sleep', 10), ('alert', 14), ('frustrated', 2), ('frustrated', 10), ('frustrated', 24), ('type', 15)]
        ims = []
        for name, i in keys:
            poses = ANIM_BUILDERS[name][1]()
            ims.append(to_image(draw_frame(poses[min(i, len(poses) - 1)]), 4))
        w, h = ims[0].size
        sheet = Image.new('RGB', (w * 4, h * 3))
        for i, im in enumerate(ims):
            sheet.paste(im, ((i % 4) * w, (i // 4) * h))
        sheet.save(os.path.join(sys.argv[2], 'hoja.png'))
    elif cmd == 'video':
        export_videos(sys.argv[2])
    else:
        print(__doc__)
