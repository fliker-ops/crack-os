#!/usr/bin/env python3
"""Vega v3: el personaje de la foto de referencia, calcado pixel por pixel, a color y animado.

El dibujo base (BASE) es el calco de la imagen que mando el usuario (51x51 celdas, una celda = un
pixel), con color: sudadera, pantalon y gorra negros, tenis blancos, piel y laptop con stickers.
Las animaciones mueven partes de ese dibujo (cabeza, manos, tapa de la laptop, pie) y agregan
brazos y efectos encima, cuadro por cuadro a 12 cuadros por segundo.

    python3 tools/vega_trace.py json salida.json.gz   # cuadros + animaciones (PC y telefono)
    python3 tools/vega_trace.py png carpeta/           # hoja de cuadros clave
    python3 tools/vega_trace.py video carpeta/         # un MP4 por animacion (ffmpeg + Pillow)
"""
import json
import math
import os
import random
import sys

FPS = 12
W, H = 58, 48
OX, OY = 3, 9          # la columna 1 / fila 7 del calco caen en (OX+0, OY+0)

# calco (columnas 1..49, filas 7..42 de la imagen de referencia)
BASE = [
    ".....................................CcCC........",
    "...................................CCCcCCC.......",
    "...................................CkkCCCCC......",
    "...................................CCCCCCCC......",
    "....................................SSkkkcS......",
    "...................................CSSSSkkkCC....",
    "...................................CSSSSSk.......",
    "....................................SSSSSKhh.....",
    "..................................HhSSSSjhhjj....",
    ".................................HHjhjSShjjjj....",
    "................................HHHHHhhHHHhHH....",
    "...................llllllll....HHHHhHHHhhhHHhh...",
    "...................llllllll...HHHhHhHHhHHHHHHh...",
    "...................llllllll..hHHhHhHHHhHHHHHHH...",
    "...................llllllll..hHhhHHHHhHHHHHHHH...",
    "...................llllllll.hhhhHHHHHhHHHhHHHH...",
    "...................lllllllllhhhHHHHHHHHHHhHHHH...",
    "...................llllllllhhhSSSHHhHHHHhHHHHH...",
    "....................xxxxxxxhhhhSSSHHhhhhhHHHH....",
    "................qPPPPPppppPPHHHHHSHHHHHHhhHHH....",
    "...............PPPPPPpppPPPPPPPppPPPHHHHHHHH.....",
    ".............PPPPPPpppppPPPPPPPPpppPhhHHHHH......",
    "............PPPPPPPppppPPPPPPPPPpppPhhhhhhH......",
    "..gW......PPPPPPPpppppPPPPPPPpppppp.PPPP.........",
    "..gWW...PPPPPPPpppp...PPPPPPppppp................",
    "..gWWWWPPPPPPpppp...PPPPPPPpppp..................",
    "..gWWWWPPPPppppp...PPPPPPPppp....................",
    "..gWWWWPPppggW.....PPPPPPpp......................",
    "...WWWWPppp.gWW...PPPPPPpp.......................",
    "...WWWWPpp..gWWwPPPPPPPpp........................",
    "....WW......gWWwPPPPPppp.........................",
    "............gWWwPPPPpp...........................",
    "............gWWwppPp.............................",
    "............gWWwppP..............................",
    "............gWWwp................................",
    "............gWW..................................",
]

PALETTE = {
    # sudadera negra
    'H': '#2e2e38', 'h': '#22222a', 'j': '#3e3e4b', 'J': '#4e4e5e', 'K': '#16161c',
    # pantalon negro
    'P': '#282831', 'p': '#1a1a21', 'q': '#363642', 'Q': '#44444f',
    # gorra negra
    'C': '#212127', 'c': '#3a3a44', 'k': '#111115', 'D': '#4a4a55',
    # piel
    'S': '#e2a477', 's': '#bf8058', 'v': '#f0c098', 'e': '#141418', 'm': '#9a5040', 'r': '#ee9a82',
    # tenis blancos
    'W': '#f2f2f6', 'w': '#c8cad6', 'g': '#8a8c9a',
    # laptop
    'l': '#b8bdc9', 'L': '#d6dae4', 'x': '#5c6070', 'y': '#7c8292', 'B': '#7fe0ff', 'b': '#4aa8d8',
    # stickers
    'R': '#e23838', 'O': '#d97757', 'Y': '#ffce3a', 'G': '#46d26e', 'T': '#3a8cff', 'U': '#ff6fae',
    # contorno y efectos
    'z': '#08080a', 'Z': '#e8e8f0', 'X': '#9aa0b4', 'A': '#ff3b3b', 'a': '#ffffff', 'F': '#ffd27a',
    'N': '#ff4a4a', 'n': '#ffb02e', 'V': '#c8ccd8', 'I': '#101016',
}

RIM = {'H': 'j', 'h': 'H', 'j': 'J', 'P': 'q', 'p': 'P', 'q': 'Q', 'C': 'c', 'c': 'D', 'k': 'C'}


def lerp(a, b, t):
    return a + (b - a) * t


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def cv(bx, by):
    """Coordenadas del calco (columna, fila de la imagen) -> lienzo."""
    return bx - 1 + OX, by - 7 + OY


def base_at(bx, by):
    r, cidx = by - 7, bx - 1
    if 0 <= r < len(BASE) and 0 <= cidx < len(BASE[r]):
        return BASE[r][cidx]
    return '.'


# ---------------------------------------------------------------- partes del calco
def in_head(bx, by):          # gorra + cara
    return by <= 14 and bx >= 33


def in_shoulders(bx, by):     # capucha y hombros: se mueven medio paso al respirar
    return 15 <= by <= 17 and bx >= 31


def in_lid(bx, by):
    return 18 <= by <= 24 and 19 <= bx <= 27 and base_at(bx, by) == 'l'


HAND_TOP = [(31, 24), (32, 24), (33, 24)]           # mano de atras
HAND_LOW = [(32, 25), (33, 25), (34, 25), (34, 26)]  # mano de enfrente
SHOE_TOP = [(x, y) for y in range(30, 34) for x in range(2, 8)]   # punta del pie de arriba
EYE = (40, 13)
MOUTH = (40, 15)


class Frame:
    def __init__(self):
        self.px = [['.'] * W for _ in range(H)]

    def set(self, x, y, ch):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < W and 0 <= y < H and ch != '.':
            self.px[y][x] = ch

    def get(self, x, y):
        return self.px[y][x] if 0 <= x < W and 0 <= y < H else '.'

    def text(self, x, y, rows, colors):
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch in colors:
                    self.set(x + i, y + j, colors[ch])


def stamp_base(f, pred, dx=0, dy=0, remap=None):
    for r, row in enumerate(BASE):
        for c, ch in enumerate(row):
            bx, by = c + 1, r + 7
            if ch == '.' or not pred(bx, by):
                continue
            if remap:
                ch = remap(bx, by, ch)
            x, y = cv(bx, by)
            f.set(x + dx, y + dy, ch)


def draw_arm(f, shoulder, hand, open_hand=False):
    """Brazo (manga negra + mano) en linea recta, con contorno. shoulder/hand en lienzo."""
    (sx, sy), (hx, hy) = shoulder, hand
    n = int(max(abs(hx - sx), abs(hy - sy)) * 2) + 1
    pts = [(lerp(sx, hx, i / n), lerp(sy, hy, i / n)) for i in range(n + 1)]
    sleeve = set()
    for (x, y) in pts[:-3]:
        for ox in (-1, 0, 1):
            for oy in (-1, 0, 1):
                if abs(ox) + abs(oy) <= 1 or (ox, oy) == (1, -1):
                    sleeve.add((int(round(x + ox)), int(round(y + oy))))
    for (x, y) in sleeve:
        f.set(x, y, 'H')
    for (x, y) in sleeve:           # sombra abajo, luz arriba
        if (x, y + 1) not in sleeve:
            f.set(x, y, 'h')
        elif (x, y - 1) not in sleeve:
            f.set(x, y, 'j')
    hx, hy = int(round(hx)), int(round(hy))
    for (ox, oy) in ((0, 0), (1, 0), (0, 1), (1, 1), (-1, 0)):
        f.set(hx + ox, hy + oy, 'S')
    f.set(hx + 1, hy + 1, 's')
    if open_hand:
        for i, top in enumerate((2, 3, 3, 2)):
            for k in range(1, top + 1):
                f.set(hx - 1 + i, hy - k, 'S' if i < 3 else 's')


def outline_and_rim(f):
    """Contorno oscuro por fuera y luz en el borde de arriba/izquierda (se lee en fondo negro)."""
    body = {(x, y) for y in range(H) for x in range(W) if f.px[y][x] != '.'}
    rim = []
    for (x, y) in body:
        ch = f.px[y][x]
        if ch in RIM and ((x, y - 1) not in body or (x - 1, y) not in body):
            rim.append((x, y, RIM[ch]))
    for x, y, ch in rim:
        f.px[y][x] = ch
    for (x, y) in body:
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (x + ox, y + oy)
            if q not in body and 0 <= q[0] < W and 0 <= q[1] < H:
                f.px[q[1]][q[0]] = 'z'


STICKERS = [((20, 18), ['RR', 'RR']), ((24, 19), ['.O.', 'OOO', '.O.']), ((21, 21), ['Y.', 'YY', '.Y']),
            ((25, 22), ['GG']), ((22, 23), ['UU']), ((26, 18), ['T'])]


def draw_lid(f, k, glow):
    """Tapa vista por detras. k: 0 cerrada (acostada sobre las piernas) .. 1 abierta (como en la foto)."""
    rows = 7
    h = max(1, int(round(lerp(1, rows, ease(k)))))
    for j in range(h):
        src = 24 - int(j * (rows - 1) / max(1, h - 1)) if h > 1 else 24
        by = 24 - j
        for bx in range(19, 28):
            if base_at(bx, src) == 'l':
                ch = 'L' if (bx == 19 or j == h - 1) else 'l'
                if bx == 27:
                    ch = 'y'
                x, y = cv(bx, by)
                f.set(x, y, ch)
    if h == rows:
        for (bx, by), rows_ in STICKERS:
            x, y = cv(bx, by)
            f.text(x, y, rows_, {c: c for c in 'ROYGUT'})
        # filo de la pantalla brillando hacia Vega
        for by in range(18, 25):
            x, y = cv(28, by)
            f.set(x, y, 'B' if glow else 'b')


def compose(p):
    f = Frame()
    # sombra en el suelo
    for x in range(4, 50):
        f.set(x, 46, 'I')
    br = p.get('breath', 0)            # 0 / 1 pixel
    hdx, hdy = p.get('head_dx', 0), p.get('head_dy', 0) + br
    hide_hands = p.get('arms') is not None

    def body_remap(bx, by, ch):
        if hide_hands and (bx, by) in HAND_TOP + HAND_LOW:
            return 'H'
        return ch

    # piernas, pantalon, tenis y sudadera (lo que no se mueve)
    stamp_base(f, lambda bx, by: not in_head(bx, by) and not in_shoulders(bx, by) and not in_lid(bx, by)
               and (bx, by) not in SHOE_TOP and base_at(bx, by) != 'x', remap=body_remap)
    # pie de arriba (se mueve un poco)
    stamp_base(f, lambda bx, by: (bx, by) in SHOE_TOP, dx=-p.get('foot', 0))
    # base de la laptop y tapa
    stamp_base(f, lambda bx, by: base_at(bx, by) == 'x')
    draw_lid(f, p.get('lid', 1.0), p.get('glow', False))
    # brazo de atras (detras de la cabeza)
    if hide_hands:
        draw_arm(f, p['arms'][0][1], p['arms'][1][1])
    # hombros (medio paso) y cabeza
    stamp_base(f, in_shoulders, dy=1 if br and p.get('shoulders', True) else 0)
    stamp_base(f, in_head, dx=hdx, dy=hdy)
    # cara
    ex, ey = cv(*EYE)
    ex += hdx
    ey += hdy
    eyes = p.get('eyes', 'open')
    if eyes == 'open':
        f.set(ex, ey, 'e')
    elif eyes == 'down':
        f.set(ex - 1, ey, 'e')
    elif eyes == 'user':
        f.set(ex, ey, 'e'); f.set(ex - 2, ey, 'e')
    elif eyes == 'half':
        f.set(ex, ey, 's')
    elif eyes == 'closed':
        f.set(ex, ey, 's'); f.set(ex - 1, ey, 's')
    elif eyes == 'angry':
        f.set(ex, ey, 'e'); f.set(ex - 1, ey - 1, 'e')
    elif eyes == 'wide':
        f.set(ex, ey, 'e'); f.set(ex, ey - 1, 'a')
    mx, my = cv(*MOUTH)
    mx += hdx
    my += hdy
    m = p.get('mouth', 'neutral')
    if m == 'smile':
        f.set(mx, my, 'm'); f.set(mx - 1, my - 1, 'm')
    elif m == 'o':
        f.set(mx, my, 'm'); f.set(mx, my - 1, 'm')
    elif m == 'frown':
        f.set(mx, my - 1, 'm'); f.set(mx - 1, my, 'm')
    elif m == 'open':
        f.set(mx, my, 'm'); f.set(mx - 1, my, 'm')
    f.set(mx + 1, my - 1, 'r')                          # cachete
    if p.get('glow'):                                   # luz de la pantalla en la cara
        for by in (12, 13, 14):
            x, y = cv(37, by)
            if f.get(x + hdx, y + hdy) == 'S':
                f.set(x + hdx, y + hdy, 'v')
    # manos tecleando
    if not hide_hands:
        up_top, up_low = p.get('hands', (0, 0))
        for (bx, by) in HAND_TOP:
            x, y = cv(bx, by)
            f.set(x, y, 'H')
        for (bx, by) in HAND_TOP:
            x, y = cv(bx, by)
            f.set(x, y - up_top, 'S')
        for (bx, by) in HAND_LOW:
            x, y = cv(bx, by)
            f.set(x, y - up_low, 'S' if by == 25 else 's')
        for fx_ in p.get('fingers', ()):                  # dedos apretando teclas
            x, y = cv(fx_, 26)
            f.set(x, y, 's')
    else:
        draw_arm(f, p['arms'][0][0], p['arms'][1][0], open_hand=p.get('open_hand', False))
    outline_and_rim(f)
    for fx in p.get('fx', ()):
        draw_fx(f, fx, hdx, hdy)
    return f.px


def draw_fx(f, fx, hdx, hdy):
    kind, t = fx
    hx, hy = cv(40, 9)
    hx += hdx
    hy += hdy
    if kind == 'spark':                                # chispa de Claude girando sobre la laptop
        cx, cy = cv(23, 12)
        cy += math.sin(t * 2 * math.pi) * 1.0
        r = 2.5 + 0.8 * math.sin(t * 4 * math.pi)
        for k in range(8):
            ang = t * math.pi + k * math.pi / 4
            rr = r if k % 2 == 0 else r * 0.55
            for s in range(1, int(rr) + 1):
                f.set(cx + math.cos(ang) * s, cy + math.sin(ang) * s, 'O')
        f.set(cx, cy, 'F')
    elif kind == 'bits':                               # codigo subiendo de la laptop
        for i in range(3):
            tt = (t + i / 3.0) % 1.0
            x, y = cv(20 + i * 3, 16)
            x += math.sin((tt + i) * 6) * 1.2
            y -= tt * 12
            if tt < 0.85:
                glyph = [['x.x', '.x.', 'x.x'], ['.x.', 'x.x', '.x.'], ['xx', 'x.', 'xx']][i]
                f.text(x, y, glyph, {'x': 'B' if tt < 0.5 else 'b'})
    elif kind == 'zzz':
        for i in range(3):
            tt = (t + i / 3.0) % 1.0
            x = hx + 5 + tt * 7 + math.sin(tt * 7) * 1.2
            y = hy - 3 - tt * 9
            glyph = ['ZZZ', '..Z', '.Z.', 'ZZZ'] if tt > 0.35 else ['ZZ', '.Z', 'ZZ']
            f.text(x, y, glyph, {'Z': 'Z' if tt < 0.7 else 'X'})
    elif kind == 'alert':
        bounce = math.sin(min(1.0, t * 2.5) * math.pi) * 2 if t < 0.4 else 0
        rows = ['.zzz.', 'zAAAz', 'zAaAz', 'zAaAz', 'zAaAz', 'zAAAz', 'zAaAz', 'zAAAz', '.zzz.']
        f.text(hx - 9, hy - 9 - bounce, rows, {'z': 'z', 'A': 'A', 'a': 'a'})
    elif kind == 'angry':
        x, y = hx - 14, hy - 8 + math.sin(t * 12) * 0.8
        rows = ['..zzzzzzzz..', '.zNNNNNNNNz.', 'zN#.@.$.#.Nz', 'zN.$.#.@.$Nz', '.zNNNNNNNNz.', '..zzzzzzzz..']
        if int(t * 6) % 2:
            rows = [r.replace('#', '!').replace('$', '#') for r in rows]
        f.text(x, y, rows, {'z': 'z', 'N': 'N', '#': 'n', '@': 'a', '$': 'n', '!': 'a'})
        if int(t * 8) % 2 == 0:
            f.text(hx + 4, hy - 4, ['N.N', '.N.', 'N.N'], {'N': 'N'})
    elif kind == 'steam':
        for i in range(2):
            tt = (t + i * 0.5) % 1
            f.text(hx + 6 + tt * 3, hy + 5 - tt * 3, ['V.', '.V'] if i else ['.V', 'V.'], {'V': 'V'})


# ---------------------------------------------------------------- animaciones
SHOULDER_N = cv(34, 17)    # hombro de enfrente (lienzo)
SHOULDER_F = cv(38, 17)
REST_N = cv(33, 25)        # manos sobre el teclado
REST_F = cv(32, 24)


def mixp(a, b, k):
    k = ease(k)
    return (lerp(a[0], b[0], k), lerp(a[1], b[1], k))


def breath_px(i, period=24):
    """Respiracion: 0 o 1 pixel, quedandose arriba y abajo un rato (se ve suave, no temblando)."""
    ph = (i % period) / period
    return 1 if 0.35 <= ph < 0.85 else 0


def typing(i, seed):
    rnd = random.Random(seed * 997 + i)
    up = (rnd.random() < 0.45, rnd.random() < 0.45)
    fingers = tuple(x for x in (31, 32, 33, 34) if rnd.random() < 0.35)
    return (1 if up[0] else 0, 1 if up[1] else 0), fingers


def anim_idle():
    out = []
    for i in range(48):
        p = dict(breath=breath_px(i), lid=0.0, eyes='open')
        if i in (18, 21):
            p['eyes'] = 'half'
        if i in (19, 20):
            p['eyes'] = 'closed'
        if 30 <= i < 42:
            p.update(eyes='user', mouth='smile')
        if i < 12:
            p['foot'] = 1 if (i // 3) % 2 else 0
        out.append(p)
    return out


def anim_type(seed=1, claude=False):
    out = []
    for i in range(36):
        hands, fingers = typing(i // (2 if claude else 1), seed)
        p = dict(breath=breath_px(i), eyes='down', hands=hands, fingers=fingers, glow=(i // 3) % 4 != 0)
        if i in (14, 16):
            p['eyes'] = 'half'
        if i == 15:
            p['eyes'] = 'closed'
        if claude:
            p['fx'] = [('spark', i / 36 * 2), ('bits', i / 36 * 2)]
        out.append(p)
    return out


def anim_lid(opening=True):
    out = []
    n = 10
    for i in range(n):
        k = i / (n - 1)
        out.append(dict(lid=k if opening else 1 - k, eyes='down' if (k if opening else 1 - k) > 0.3 else 'open',
                        glow=(k if opening else 1 - k) > 0.8))
    return out


def anim_wave():
    out = []
    n = 26
    for i in range(n):
        up = ease(min(1, i / 5)) * ease(min(1, (n - 1 - i) / 5))
        sway = math.sin(i / 8 * 2 * math.pi) * 2.0 * up
        top = (SHOULDER_N[0] - 6 + sway, SHOULDER_N[1] - 11)
        hand = mixp(REST_N, top, up)
        p = dict(lid=0.0, eyes='user', mouth='smile', breath=0,
                 arms=((SHOULDER_N, SHOULDER_F), (hand, REST_F)), open_hand=up > 0.6)
        out.append(p)
    return out


def anim_sleep():
    out = []
    for i in range(48):
        b = breath_px(i, 48)
        out.append(dict(lid=0.0, eyes='closed', mouth='o' if b else 'neutral', breath=b, head_dy=1,
                        fx=[('zzz', i / 48 * 2)]))
    return out


def anim_alert():
    out = []
    for i in range(24):
        out.append(dict(eyes='user', mouth='o', glow=True, breath=breath_px(i),
                        fx=[('alert', min(1.0, i / 12.0))]))
    return out


def anim_frustrated():
    out = []
    n = 42
    headN = cv(34, 9)      # mano en el lado de la gorra
    headF = cv(44, 8)      # la otra mano detras de la cabeza
    for i in range(n):
        p = dict(glow=True)
        if i < 4:                                     # sorpresa
            p.update(eyes='wide', mouth='o', head_dy=-1 if i >= 2 else 0, hands=(1, 1))
        elif i < 10:                                  # sube las manos a la gorra
            k = (i - 4) / 5
            p.update(eyes='angry', mouth='frown', head_dy=-1,
                     arms=((SHOULDER_N, SHOULDER_F), (mixp(REST_N, headN, k), mixp(REST_F, headF, k))))
        elif i < 26:                                  # sacude la cabeza
            k = i - 10
            dx = (0, 1, 1, 0, -1, -1)[k % 6]
            p.update(eyes='angry', mouth='frown', head_dx=dx, head_dy=-1,
                     arms=((SHOULDER_N, SHOULDER_F), ((headN[0] + dx, headN[1] - 1), (headF[0] + dx, headF[1] - 1))),
                     fx=[('angry', k / 16.0)])
        elif i < 32:                                  # baja los brazos y resopla
            k = (i - 26) / 5
            p.update(eyes='half', mouth='open', head_dy=0, breath=1 if k < 0.5 else 0,
                     arms=((SHOULDER_N, SHOULDER_F), (mixp(headN, REST_N, k), mixp(headF, REST_F, k))),
                     fx=[('steam', k)])
        else:                                         # vuelve a teclear, todavia serio
            hands, fingers = typing(i, 9)
            p.update(eyes='down', mouth='neutral', hands=hands, fingers=fingers)
        out.append(p)
    return out


ANIM_BUILDERS = {
    'idle': (True, anim_idle),
    'laptop_out': (False, lambda: anim_lid(True)),
    'type': (True, lambda: anim_type(1)),
    'claude': (True, lambda: anim_type(3, claude=True)),
    'alert': (True, anim_alert),
    'frustrated': (False, anim_frustrated),
    'laptop_in': (False, lambda: anim_lid(False)),
    'wave': (False, anim_wave),
    'sleep': (True, anim_sleep),
}


def build():
    frames, index, anims = [], {}, {}
    for name, (loop, gen) in ANIM_BUILDERS.items():
        seq = []
        for pose in gen():
            px = compose(pose)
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
    data = {'w': W, 'h': H, 'version': 3, 'palette': PALETTE, 'digits': digits,
            'frames': {'f%d' % i: [''.join(r) for r in fr] for i, fr in enumerate(frames)}, 'anims': anims}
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
                hx = PALETTE[ch]
                p[x, y] = (int(hx[1:3], 16), int(hx[3:5], 16), int(hx[5:7], 16))
    return im.resize((W * scale, H * scale), Image.NEAREST)


def export_videos(folder, scale=12):
    import subprocess
    import tempfile
    os.makedirs(folder, exist_ok=True)
    for name, (loop, gen) in ANIM_BUILDERS.items():
        imgs = [to_image(compose(p), scale) for p in gen()]
        with tempfile.TemporaryDirectory() as td:
            k = 0
            for _ in range(3 if loop else 2):
                for im in imgs:
                    im.save(os.path.join(td, '%04d.png' % k))
                    k += 1
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i',
                            os.path.join(td, '%04d.png'), '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                            '-r', '24', os.path.join(folder, 'vega-%s.mp4' % name)], check=True)


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'json':
        here = os.path.dirname(os.path.abspath(__file__))
        sys.path.insert(0, os.path.join(here, '..', 'config', 'includes.chroot', 'usr', 'share', 'crackos', 'vega'))
        from vega_sprites import DIGITS
        print(export_json(sys.argv[2], DIGITS), 'cuadros')
    elif cmd == 'png':
        from PIL import Image
        os.makedirs(sys.argv[2], exist_ok=True)
        keys = [('idle', 0), ('idle', 34), ('type', 3), ('claude', 5), ('laptop_out', 4), ('wave', 12),
                ('sleep', 10), ('alert', 14), ('frustrated', 2), ('frustrated', 14), ('frustrated', 28), ('type', 15)]
        ims = [to_image(compose(ANIM_BUILDERS[n][1]()[i]), 5) for n, i in keys]
        w, h = ims[0].size
        sheet = Image.new('RGB', (w * 4, h * 3))
        for i, im in enumerate(ims):
            sheet.paste(im, ((i % 4) * w, (i // 4) * h))
        sheet.save(os.path.join(sys.argv[2], 'hoja.png'))
    elif cmd == 'video':
        export_videos(sys.argv[2])
    else:
        print(__doc__)
