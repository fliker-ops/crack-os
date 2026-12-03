"""Vega: carga los cuadros de animacion (vega.json) y dibuja el reloj pixel art.

vega.json lo genera tools/vega_trace.py (calco del personaje de referencia, a color y animado):

    python3 tools/vega_trace.py json config/includes.chroot/usr/share/crackos/vega/vega.json.gz
"""
import gzip
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def load(path=None):
    """Devuelve (W, H, PALETTE, frames {nombre: [filas]}, ANIMS {nombre: (repite, [(cuadro, ms)])})."""
    with gzip.open(path or os.path.join(HERE, 'vega.json.gz'), 'rt') as fh:
        data = json.load(fh)
    anims = {k: (v['loop'], [(f, ms) for f, ms in v['frames']]) for k, v in data['anims'].items()}
    return data['w'], data['h'], data['palette'], data['frames'], anims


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


