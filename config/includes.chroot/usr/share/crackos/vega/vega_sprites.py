"""Vega: mascota pixel art de Crack OS.

Todo el arte esta definido aqui como texto (un caracter = un pixel) y se compone
en cuadros de animacion. El mismo archivo genera vega.json para la app de Android:

    python3 vega_sprites.py --json vega.json
    python3 vega_sprites.py --png carpeta/   (capturas ampliadas, necesita Pillow)
"""
import json
import sys

W, H = 56, 50          # tamano del lienzo
OX, OY = 8, 6          # donde se dibuja el personaje dentro del lienzo

PALETTE = {
    # contorno y sudadera negra
    'K': '#0e0e12', 'H': '#2f2f37', 'h': '#222228', 'j': '#4a4a56', 'D': '#e1e1e6',
    # pantalon negro
    'P': '#25252e', 'p': '#1a1a21', 'q': '#3c3c4a',
    # tenis blancos
    'W': '#f2f2f6', 'w': '#c4c6d2', 'g': '#8c8e9c',
    # gorra negra
    'C': '#232328', 'c': '#45454f',
    # piel
    'S': '#e8aa7c', 's': '#c4825c', 'r': '#e88c78', 'e': '#141418', 'm': '#a05646',
    'v': '#d4b4b4',   # piel iluminada por la pantalla
    # laptop
    'L': '#c4c8d2', 'l': '#9296a6', 'x': '#5a5f6e', 'B': '#78dcff', 'b': '#4aa8d8',
    # stickers
    'R': '#e23838', 'O': '#d97757', 'Y': '#ffce3a', 'G': '#46d26e', 'U': '#a06eff', 'T': '#3a8cff',
    # efectos
    'Z': '#f2f2f6', 'z': '#9aa0b4', 'A': '#ff3b3b', 'a': '#ffffff', 'F': '#ffd27a',
}

# ---------------------------------------------------------------- partes
BASE = r"""
....................KKKKKKKKK
..................KKCCCCCCCCCKK
.................KCCcccCCCCCCCCK
................KCcccCCCCCCCCCCCK
................KCCCCCCCCCCCCCCCK
.........KKKKKKKKCCCCCCCCCCCCCCCK
........KcccccccccKKKKKKKKKCCCCCK
........KCCCCCCCKKssssssssKKCCCK
.........KKKKKKKsssssssssssKhCK
...............KSSeSSSSSSSSKhhK
...............KSSeSSSSSSssSshK
..............KSSSSSSSSSSsrSsK
...............KSSSSSSSSSsSSsK
...............KSSmmSSSSSsssKK
................KSSSSSSSssKKjKK
.................KKSSSSsKhhKjHK
...................KKKKKHHHHKHHK
...............KKKKHHHHHHHHHHHHHKK
.............KKHHHHHDHHHDHHHHHHHHKK
............KHHHHHHHDHHHDHHHHHHHHHHK
...........KHHHHHHHHHDHHHHHHjHHHHHHHK
..........KHHHHHHHHHHDHHHHHjHHHHHHHHHK
..........KHHhHHHHHHHHHHHHjHHHHhHHHHHK
.........KHHhHHHHHhhhhhhhhhhHHHhHHHHHK
.........KHhHHHHHHhHHHHHHHHhHHHhHHHHHK
.........KHhHHHHHHhHHHHHHHHhHHHHhHHHHK
........KHHhHHHHHHhHHHHHHHHhHHHHhHHHHK
........KHhhHHKKKKKKKKKKKKKKKHHHhHHHK
........KHhhHKSSSSKhhhhhhhhKSSSSKhHHK
.......KKKKKKSSSSSKKKKKKKKKSSSSSKKKKKK
...KKKPPPPPPPKSSSKPPPPPPPPPPKSSSKPPPPPPKKK
..KPPqqPPPPPPPKKKPPPPPPPPPPPPKKKPPPPPPPqqPK
.KPqqPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPqPPK
.KPqPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPPK
.KPPPPPPPPPPPpPPPPPPPPPPPPPPPPpPPPPPPPPPPPPK
..KPPPPPPPPPPPpPPPPPPPPPPPPPPpPPPPPPPPPPPPK
...KKPPPPPPPPPpKWWWKPPPPPPPpPPPPPPPPPPPKKK
.....KKKPPPPPpKWWWWWKPPPPPpKKKKKPPPPKKK
........KKKKKKWWWWWWwKPPPpKWWWWWKKKK
.............KwWWWWwgKKKKWWWWWWWK
..............KgggggKK..KwWWWWWwgK
...............KKKKK....KKgggggKK
..........................KKKKK
"""

# mano izquierda (la de enfrente) escondida en el regazo, para saludar
NO_LEFT_HAND = r"""
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
........KHhhHHHHHHHKKKKKKKKKK
........KHhhHHhhhhhK
.......KKKKKKKKKKKKK
...KKKPPPPPPPPPPPPPP
..KPPqqPPPPPPPPPPPPP
"""

WAVE_ARM_A = r"""
.
.
.
.
.
.
.....KK.KK
....KSSKSSK
....KSSSSSK
....KSSSSSK
.....KSSSSK
.....KSSSK
.....KjjjK
.....KHHHK
.....KHHHHK
......KHHHHK
.......KHHHHK
........KHHHK
"""

WAVE_ARM_B = r"""
.
.
.
.
.
.
.
..KK.KK
.KSSKSSK
.KSSSSSKK
.KSSSSSSK
..KSSSSK
...KSSSK
...KjjjjK
....KHHHHK
.....KHHHHK
......KHHHHK
.......KHHHHK
........KHHHK
"""

LAPTOP_OPEN = r"""
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
..KKKKKKKKKKKKKK
..KLLLLLLLLLLLLKK
..KLRRRLLLLLLLLlBK
..KLRKRLLLLOLLLlBK
..KLRRRLLLLOLLLlBK
..KLLLLUULOOOLLlBK
..KLLLLUULLOLLLlBK
..KLLYLLLLLOLLLlBK
..KLLYYLLLLLLGGlBK
..KLLLYLLLTTLGGlBK
..KLLLLLLLTTLLLlBKKKKKKKKKKKKKKKK
.KKKKKKKKKKKKKKKKLxLxLxLxLxLxLLLK
.KlllllllllllllllllllllllllllllllK
..KKKKKKKKKKKKKKKKKKKKKKKKKKKKKKK
"""

LAPTOP_HALF = r"""
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
..KKKKKKKKKKKKKK
..KLRRRLLLLOLLLKK
..KLRKRLLLOOOLLlbK
..KLLLLUULLOLLLlbK
..KLLYYLLLLLLGGlbK
..KLLLLLLLTTLLLlbKKKKKKKKKKKKKKKK
.KKKKKKKKKKKKKKKKLxLxLxLxLxLxLLLK
.KlllllllllllllllllllllllllllllllK
..KKKKKKKKKKKKKKKKKKKKKKKKKKKKKKK
"""

LAPTOP_CLOSED_LAP = r"""
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
..KKKKKKKKKKKKKKKKKKKKKKKKKKKKKKK
.KLLRRLLLLOLLLUULLLLYLLLGGLLLLLLLK
.KlllllllllllllllllllllllllllllllK
..KKKKKKKKKKKKKKKKKKKKKKKKKKKKKKK
"""

# laptop cerrada en el suelo, a la izquierda (coordenadas relativas al personaje)
LAPTOP_FLOOR = r"""
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
.
..
"""

HANDS_TYPE = {
    'A': r"""
.................KSSSK.....KSSSK
.................KSSsK.....KSSsK
""",
    'B': r"""
.................KSSSK.....KSSSK
.................KSSsK.....KSSsK
""",
}

# pequeno "!" sobre la cabeza cuando Claude necesita permiso
ALERT = [r"""
.KKKKK
.KAaAK
.KAaAK
.KAaAK
.KAAAK
.KAaAK
.KKKKK
..KK
""", r"""
KKKKKKK
KAAaAAK
KAAaAAK
KAAaAAK
KAAAAAK
KAAaAAK
KKKKKKK
.KK
"""]

# chispa naranja de Claude girando encima de la laptop
SPARK = [r"""
..O..
..O..
OOFOO
..O..
..O..
""", r"""
O...O
.O.O.
..F..
.O.O.
O...O
""", r"""
.....
..O..
.OFO.
..O..
.....
"""]

ZZZ = [r"""
ZZZ
..Z
.Z.
ZZZ
""", r"""
zz
.z
zz
"""]

CODE_BITS = [r"""
.B.B.
B...B
.B.B.
""", r"""
B.B
.B.
B.B
"""]


# ---------------------------------------------------------------- utilidades
def _grid(text):
    rows = text.strip('\n').split('\n')
    return [list(r) for r in rows]


def blank():
    return [['.'] * W for _ in range(H)]


def stamp(canvas, part, dx=0, dy=0, rect=None):
    """Copia los pixeles no transparentes de part sobre canvas (desplazados)."""
    for y, row in enumerate(part):
        for x, ch in enumerate(row):
            if ch == '.' or ch == ' ':
                continue
            if rect and not (rect[0] <= x < rect[2] and rect[1] <= y < rect[3]):
                continue
            cx, cy = x + dx, y + dy
            if 0 <= cx < W and 0 <= cy < H:
                canvas[cy][cx] = ch
    return canvas


BASE_G = _grid(BASE)
HEAD_ROWS = 17   # filas 0..16 = cabeza (se mueve al respirar)


def body(head_dy=0, head_dx=0, eyes='open', mouth='normal', glow=False, left_hand=True):
    c = blank()
    lower = [row if y >= HEAD_ROWS else [] for y, row in enumerate(BASE_G)]
    head = [list(row) if y < HEAD_ROWS else [] for y, row in enumerate(BASE_G)]
    # cara
    ex, ey = 18, 9
    for yy in (9, 10):
        if head[yy][ex] == 'e':
            head[yy][ex] = 'S'
    if eyes == 'open':
        head[9][18] = 'e'; head[10][18] = 'e'
    elif eyes == 'closed':
        head[10][18] = 'e'; head[10][17] = 'e'
    elif eyes == 'down':          # mirando la pantalla
        head[10][17] = 'e'; head[11][17] = 'e'
    elif eyes == 'user':          # mirando hacia ti
        head[9][19] = 'e'; head[10][19] = 'e'
    if mouth == 'smile':
        head[13][18] = 'S'; head[13][19] = 'S'
        head[13][17] = 'm'; head[14][18] = 'm'; head[14][19] = 'm'; head[13][20] = 'm'
    elif mouth == 'o':
        head[13][18] = 'm'; head[13][19] = 'S'
    if glow:
        for (x, y) in [(16, 10), (16, 11), (16, 12)]:
            if head[y][x] == 'S':
                head[y][x] = 'v'
    stamp(c, lower, OX, OY)
    if not left_hand:
        stamp(c, _grid(NO_LEFT_HAND), OX, OY)
    stamp(c, head, OX + head_dx, OY + head_dy)
    rim(c)
    return c


RIM = {'H': 'j', 'C': 'c', 'P': 'q'}


def rim(c):
    """Luz de contorno: el borde de arriba y de la derecha se aclara un poco
    para que la ropa negra se lea sobre fondos oscuros."""
    hits = []
    for y in range(1, H - 1):
        for x in range(1, W - 1):
            ch = c[y][x]
            if ch not in RIM:
                continue
            up, up2 = c[y - 1][x], c[y - 2][x] if y >= 2 else '.'
            rt, rt2 = c[y][x + 1], c[y][x + 2] if x + 2 < W else '.'
            if (up == 'K' and up2 == '.') or (rt == 'K' and rt2 == '.'):
                hits.append((x, y, RIM[ch]))
    for x, y, ch in hits:
        c[y][x] = ch


def put(c, text, x, y):
    return stamp(c, _grid(text), OX + x, OY + y)


# ---------------------------------------------------------------- cuadros
def build_frames():
    f = {}
    f['idle0'] = body()
    f['idle1'] = body(head_dy=1)
    f['blink'] = body(eyes='closed')
    f['look'] = body(eyes='user', mouth='smile')
    f['look1'] = body(eyes='user', mouth='smile', head_dy=1)

    for i, arm in enumerate((WAVE_ARM_A, WAVE_ARM_B)):
        c = body(eyes='user', mouth='smile', left_hand=False)
        put(c, arm, 1, 6)
        f['wave%d' % i] = c

    # dormido: cabeza caida, ojos cerrados, Zzz
    for i in range(3):
        c = body(head_dy=2 if i != 1 else 3, eyes='closed')
        if i >= 1:
            put(c, ZZZ[1], 31, 2 - i)
        if i == 2:
            put(c, ZZZ[0], 34, -4)
        f['sleep%d' % i] = c

    # sacar la laptop
    c = body(eyes='down')
    put(c, LAPTOP_CLOSED_LAP, 0, 0)
    f['lap_closed'] = c
    c = body(eyes='down', glow=True)
    put(c, LAPTOP_HALF, 0, 0)
    put(c, HANDS_TYPE['A'], 0, 27)
    f['lap_half'] = c

    # escribiendo: manos alternadas, brillo de pantalla que parpadea
    def typing(head_dy, left_up, right_up, glow_char, eyes='down'):
        c = body(head_dy=head_dy, eyes=eyes, glow=True)
        put(c, LAPTOP_OPEN, 0, 0)
        hands = _grid(HANDS_TYPE['A'])
        lh = [row[:24] for row in hands]
        rh = [['.'] * 24 + row[24:] for row in hands]
        stamp(c, lh, OX, OY + 27 - (1 if left_up else 0))
        stamp(c, rh, OX, OY + 27 - (1 if right_up else 0))
        if glow_char != 'B':
            for y in range(H):
                for x in range(W):
                    if c[y][x] == 'B':
                        c[y][x] = glow_char
        return c
    f['type0'] = typing(0, True, False, 'B')
    f['type1'] = typing(0, False, False, 'b')
    f['type2'] = typing(1, False, True, 'B')
    f['type3'] = typing(1, False, False, 'B')
    f['type_blink'] = typing(0, False, False, 'B', eyes='closed')

    # Claude trabajando: escribe y la chispa de Claude gira arriba de la laptop
    for i in range(4):
        base = f['type%d' % i]
        c = [row[:] for row in base]
        put(c, SPARK[i % 3], 6, 10)
        if i % 2 == 0:
            put(c, CODE_BITS[i // 2], 0, 12)
        f['claude%d' % i] = c

    # Claude necesita permiso: "!" y Vega te mira
    for i in range(2):
        c = body(eyes='user', mouth='o', glow=True, head_dy=i)
        put(c, LAPTOP_OPEN, 0, 0)
        put(c, HANDS_TYPE['A'], 0, 27)
        put(c, ALERT[i], 33 - i, -6 + i)
        f['alert%d' % i] = c
    return f


ANIMS = {
    # nombre: (repite, [(cuadro, ms), ...])
    'idle':       (True,  [('idle0', 900), ('idle1', 700), ('idle0', 900), ('idle1', 700)]),
    'blink':      (False, [('blink', 120), ('idle0', 80)]),
    'look':       (False, [('look', 700), ('look1', 600), ('look', 900), ('idle0', 200)]),
    'wave':       (False, [('wave0', 180), ('wave1', 180)] * 4 + [('look', 400)]),
    'sleep':      (True,  [('sleep0', 1100), ('sleep1', 900), ('sleep2', 1100), ('sleep1', 900)]),
    'laptop_out': (False, [('lap_closed', 260), ('lap_half', 200), ('type1', 160)]),
    'laptop_in':  (False, [('lap_half', 180), ('lap_closed', 220), ('idle0', 200)]),
    'type':       (True,  [('type0', 140), ('type1', 120), ('type2', 140), ('type3', 120),
                           ('type0', 140), ('type1', 160), ('type2', 140), ('type3', 400)]),
    'type_blink': (False, [('type_blink', 120)]),
    'claude':     (True,  [('claude0', 110), ('claude1', 110), ('claude2', 110), ('claude3', 110)]),
    'alert':      (True,  [('alert0', 450), ('alert1', 450)]),
}


# ---------------------------------------------------------------- reloj pixel art
# digitos de 5x7; el reloj se dibuja con interior negro y contorno blanco
DIGITS = {
    '0': [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    '1': ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    '2': [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    '3': ["####.", "....#", "....#", ".###.", "....#", "....#", "####."],
    '4': ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    '5': ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    '6': [".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."],
    '7': ["#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."],
    '8': [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    '9': [".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."],
    ':': [".", "#", "#", ".", "#", "#", "."],
    ' ': [".", ".", ".", ".", ".", ".", "."],
}


def clock_grid(text):
    """Devuelve la cuadricula del reloj: 'k' interior negro, 'a' contorno blanco."""
    cols = []
    for i, ch in enumerate(text):
        glyph = DIGITS.get(ch, DIGITS[' '])
        if i:
            cols.append('.' * 7)   # separacion entre caracteres
        for x in range(len(glyph[0])):
            cols.append(''.join(row[x] for row in glyph))
    # cada pixel del digito se vuelve 3x3: trazo negro grueso y contorno blanco fino
    k = 3
    w, h = len(cols) * k + 2, 7 * k + 2
    g = [['.'] * w for _ in range(h)]
    for x, col in enumerate(cols):
        for y, ch in enumerate(col):
            if ch == '#':
                for dy in range(k):
                    for dx in range(k):
                        g[y * k + 1 + dy][x * k + 1 + dx] = 'k'
    for y in range(h):
        for x in range(w):
            if g[y][x] == '.' and any(0 <= y + dy < h and 0 <= x + dx < w and g[y + dy][x + dx] == 'k'
                                      for dy in (-1, 0, 1) for dx in (-1, 0, 1)):
                g[y][x] = 'a'
    return g


CLOCK_COLORS = {'k': '#000000', 'a': '#ffffff'}


def export(path):
    frames = build_frames()
    data = {
        'w': W, 'h': H, 'palette': PALETTE, 'digits': DIGITS,
        'frames': {k: [''.join(r) for r in v] for k, v in frames.items()},
        'anims': {k: {'loop': loop, 'frames': [[n, ms] for n, ms in seq]} for k, (loop, seq) in ANIMS.items()},
    }
    with open(path, 'w') as fh:
        json.dump(data, fh, separators=(',', ':'))


def save_pngs(folder, scale=8):
    from PIL import Image
    import os
    os.makedirs(folder, exist_ok=True)
    frames = build_frames()
    for name, c in frames.items():
        im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        px = im.load()
        for y in range(H):
            for x in range(W):
                ch = c[y][x]
                if ch in PALETTE:
                    hx = PALETTE[ch]
                    px[x, y] = (int(hx[1:3], 16), int(hx[3:5], 16), int(hx[5:7], 16), 255)
        im.resize((W * scale, H * scale), Image.NEAREST).save(os.path.join(folder, name + '.png'))


if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] == '--json':
        export(sys.argv[2])
    elif len(sys.argv) >= 3 and sys.argv[1] == '--png':
        save_pngs(sys.argv[2])
    else:
        print(__doc__)
