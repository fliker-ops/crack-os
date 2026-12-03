#!/usr/bin/env python3
"""Vega para Crack OS: pantalla completa con Vega sentado en una esquina y un reloj.

    crackos-vega                 abre la pantalla (y el servicio para el telefono)
    crackos-vega --ventana       en ventana en vez de pantalla completa
    crackos-vega servicio        solo el servicio (deteccion + telefono), sin pantalla
    crackos-vega codigo          muestra la IP y el codigo para emparejar el telefono
    crackos-vega nuevo-codigo    cambia el codigo (el telefono tendra que volver a emparejarse)
    crackos-vega instalar-claude agrega los hooks de Vega a Claude Code (~/.claude/settings.json)
    crackos-vega instalar-vscode instala la extension que avisa a Vega de los errores en VS Code
    crackos-vega gestos          lista los gestos y sus acciones
    crackos-vega hook            (lo usa Claude Code)
"""
import os
import secrets
import shutil
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import vega_core as core  # noqa: E402

MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto',
         'septiembre', 'octubre', 'noviembre', 'diciembre']
DIAS = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']

BG = '#08080b'
FONT_CANDIDATES = ['JetBrainsMono Nerd Font', 'JetBrains Mono', 'DejaVu Sans Mono', 'Consolas', 'Courier New']


def keep_awake():
    """Evita que la pantalla se apague mientras Vega esta abierta."""
    if core.IS_WIN:
        try:
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000002 | 0x00000001)
        except Exception:
            pass
        return None
    # Hyprland: la regla "idle_inhibit always" de Crack OS hace el trabajo (swayidle la respeta).
    # Otros escritorios: inhibidor de logind mientras la app siga abierta.
    if shutil.which('systemd-inhibit'):
        try:
            return subprocess.Popen(['systemd-inhibit', '--what=idle:sleep', '--who=Vega',
                                     '--why=Vega en pantalla', 'sleep', 'infinity'],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass
    return None


class Screen:
    def __init__(self, fullscreen=True):
        import tkinter as tk
        import tkinter.font as tkfont
        import vega_sprites as sprites

        self.tk = tk
        self.cfg = core.load_config()
        self.activity = core.Activity(self.cfg)
        threading.Thread(target=self.activity.run_forever, daemon=True).start()
        self.server = core.Server(self.cfg, self.activity, on_gesture=self._gesture)
        # si "crackos-vega servicio" ya esta corriendo, el telefono habla con el
        self.server_ok = self.server.start() or core.port_in_use()
        self.last_gesture = ('', 0)
        self.errors_seen = None

        self.root = tk.Tk(className='crackos-vega')
        self.root.title('Vega')
        self.root.configure(bg=BG, cursor='none')
        self.root.geometry('1280x720')
        if fullscreen:
            self.root.attributes('-fullscreen', True)
        for key in ('<Escape>', 'q'):
            self.root.bind(key, lambda e: self.root.destroy())
        self.root.bind('<F11>', lambda e: self.root.attributes(
            '-fullscreen', not self.root.attributes('-fullscreen')))
        self.root.bind('<Motion>', self._show_cursor)
        self.canvas = tk.Canvas(self.root, bg=BG, highlightthickness=0)
        self.canvas.pack(fill='both', expand=True)

        families = set(tkfont.families(self.root))
        self.family = next((f for f in FONT_CANDIDATES if f in families), 'TkFixedFont')

        self.sprites = sprites
        self.W, self.H, self.palette, self.frames_raw, anims = sprites.load()
        self.player = core.Player(anims)
        self.images = {}
        self.scale = 0
        self.size = (0, 0)
        self.inhibit = keep_awake()
        self.cursor_job = None
        self.root.bind('<Configure>', lambda e: self._layout())
        self.root.after(50, self._tick)

    # --------------------------------------------------------- dibujo
    def _build_images(self, scale):
        tk = self.tk
        self.images = {}
        for name, grid in self.frames_raw.items():
            img = tk.PhotoImage(width=self.W, height=self.H)
            for y, row in enumerate(grid):
                img.put('{' + ' '.join(self.palette.get(ch, BG) for ch in row) + '}', to=(0, y))
                for x, ch in enumerate(row):
                    if ch not in self.palette:
                        img.transparency_set(x, y, True)
            self.images[name] = img.zoom(scale, scale)

    def _layout(self):
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        if (w, h) == self.size or w < 50:
            return
        self.size = (w, h)
        scale = max(2, int(h * 0.42 / self.H))
        if scale != self.scale:
            self.scale = scale
            self._build_images(scale)
        c = self.canvas
        c.delete('all')
        sw, sh = self.W * scale, self.H * scale
        margin = int(h * 0.04)
        # Vega abajo a la derecha, con sombra en el suelo
        self.vx, self.vy = w - sw - margin, h - sh - margin // 2
        self.vega = c.create_image(self.vx, self.vy, image=self.images[self.player.frame()], anchor='nw')
        # reloj: contorno blanco, interior negro
        self.clock_px = max(27, int(h * 0.24))     # alto del reloj en pixeles
        self.clock_item = None
        self.cx, self.cy = int((w - sw) * 0.5), int(h * 0.40)
        self.date = c.create_text(self.cx, self.cy + int(self.clock_px * 0.75), text='',
                                  fill='#d8d8de', font=(self.family, max(10, int(h * 0.035)), 'bold'))
        self.status = c.create_text(self.vx + sw // 2, self.vy + int(scale * 2), text='',
                                    fill='#8a8a96', font=(self.family, max(9, int(h * 0.022))))
        self.info = c.create_text(margin, h - margin // 2, text='', anchor='sw',
                                  fill='#3a3a44', font=(self.family, max(8, int(h * 0.018))))
        self._info_t = 0
        self.phone = {}
        self._update_info()
        self._last_clock = None
        self._draw_clock()

    def _update_info(self):
        """Linea de abajo: IP + codigo y si el telefono se esta conectando."""
        if not self.server_ok:
            self.canvas.itemconfigure(self.info, text='sin red para el telefono (puerto %d ocupado)' % core.PORT)
            return
        text = 'esta PC: %s  ·  codigo %s' % (core.local_ip(), self.cfg['codigo'])
        ph = self.phone
        color = '#3a3a44'
        if ph.get('hora'):
            ago = time.time() - ph['hora']
            if ph.get('estado') == 'ok' and ago < 10:
                text += '  ·  telefono %s conectado' % ph['ip']
                color = '#4a6a4a'
            elif ph.get('estado') == 'codigo incorrecto' and ago < 30:
                text += '  ·  telefono %s: CODIGO INCORRECTO' % ph['ip']
                color = '#8a4a4a'
            elif ago < 30:
                text += '  ·  telefono %s buscando...' % ph['ip']
            else:
                text += '  ·  telefono desconectado'
        else:
            text += '  ·  esperando al telefono'
        self.canvas.itemconfigure(self.info, text=text, fill=color)

    def _draw_clock(self):
        now = time.localtime()
        colon = ':' if now.tm_sec % 2 == 0 else ' '
        text = time.strftime('%H', now) + colon + time.strftime('%M', now)
        if text == self._last_clock:
            return
        self._last_clock = text
        s = self.sprites
        grid = s.clock_grid(text)
        gw, gh = len(grid[0]), len(grid)
        img = self.tk.PhotoImage(width=gw, height=gh)
        for y, row in enumerate(grid):
            img.put('{' + ' '.join(s.CLOCK_COLORS.get(ch, BG) for ch in row) + '}', to=(0, y))
            for x, ch in enumerate(row):
                if ch == '.':
                    img.transparency_set(x, y, True)
        z = max(2, self.clock_px // gh)
        self.clock_img = img.zoom(z, z)
        if self.clock_item is None:
            self.clock_item = self.canvas.create_image(self.cx, self.cy, image=self.clock_img)
        else:
            self.canvas.itemconfigure(self.clock_item, image=self.clock_img)
        self.canvas.itemconfigure(self.date, text='%s %d de %s' % (
            DIAS[now.tm_wday], now.tm_mday, MESES[now.tm_mon - 1]))

    def _tick(self):
        now = time.time()
        snap = self.activity.snapshot()
        self.player.mode = os.environ.get('VEGA_MODO') or snap['modo']   # VEGA_MODO: para probar
        if snap['saludo']:
            self.player.wave = True
        if snap['errores'] != self.errors_seen:      # un comando fallo: Vega se frustra
            if self.errors_seen is not None:
                self.player.frustrate = True
            self.errors_seen = snap['errores']
        if self.player.tick(now) and self.images:
            self.canvas.itemconfigure(self.vega, image=self.images[self.player.frame()])
        if self.images:
            g, t = self.last_gesture
            text = ('gesto: ' + g) if g and now - t < 3 else snap['detalle']
            self.canvas.itemconfigure(self.status, text=text)
            self._draw_clock()
            if now - self._info_t > 2:
                self._info_t = now
                self._update_info()
                threading.Thread(target=self._fetch_phone, daemon=True).start()
        self.root.after(33, self._tick)

    def _fetch_phone(self):
        self.phone = core.phone_status(self.server)   # el tick lo dibuja

    def _gesture(self, name):
        self.last_gesture = (core.GESTURES[name][0].split(':')[0], time.time())

    def _show_cursor(self, _e):
        self.root.configure(cursor='')
        if self.cursor_job:
            self.root.after_cancel(self.cursor_job)
        self.cursor_job = self.root.after(2000, lambda: self.root.configure(cursor='none'))

    def run(self):
        try:
            self.root.mainloop()
        finally:
            if self.inhibit:
                self.inhibit.terminate()


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ''
    if cmd == 'hook':
        return core.hook_main()
    if cmd == 'instalar-claude':
        return core.install_claude_hooks()
    if cmd == 'instalar-vscode':
        return core.install_vscode()
    if cmd == 'codigo':
        cfg = core.load_config()
        print('IP de esta PC: %s   puerto %d\nCodigo para el telefono: %s' % (core.local_ip(), core.PORT, cfg['codigo']))
        return 0
    if cmd == 'nuevo-codigo':
        cfg = core.load_config()
        cfg['codigo'] = '%06d' % secrets.randbelow(1000000)
        core.save_config(cfg)
        print('Nuevo codigo: %s' % cfg['codigo'])
        return 0
    if cmd == 'gestos':
        for name, (desc, _l, _w) in core.GESTURES.items():
            print('%-12s %s' % (name, desc))
        return 0
    if cmd == 'servicio':
        cfg = core.load_config()
        act = core.Activity(cfg)
        if not core.Server(cfg, act).start():
            return 1
        act.run_forever()
        return 0
    if cmd in ('-h', '--help', 'ayuda'):
        print(__doc__)
        return 0
    Screen(fullscreen='--ventana' not in argv).run()
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
