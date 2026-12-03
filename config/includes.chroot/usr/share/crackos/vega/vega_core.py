"""Vega: nucleo compartido (solo biblioteca estandar de Python).

- Detecta lo que estas haciendo: Claude Code (por sus hooks y por el proceso)
  y si tienes una terminal enfocada (Linux con Hyprland/X11, o Windows).
- Servidor en la red local para el telefono: recibe gestos y devuelve el estado.
- Ejecuta las acciones de cada gesto (lista fija, el telefono no manda comandos).
- Reproductor de animaciones (el mismo algoritmo que usa la app de Android).
"""
import json
import os
import random
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

IS_WIN = sys.platform.startswith('win')
PORT = 47600            # HTTP (gestos y estado)
DISCOVERY_PORT = 47601  # UDP: el telefono escucha este anuncio para encontrar la PC

# ------------------------------------------------------------------ rutas
def config_dir():
    if IS_WIN:
        base = os.environ.get('APPDATA', os.path.expanduser('~'))
        return os.path.join(base, 'crackos')
    return os.path.join(os.environ.get('XDG_CONFIG_HOME', os.path.expanduser('~/.config')), 'crackos')


def runtime_dir():
    base = os.environ.get('XDG_RUNTIME_DIR') or tempfile.gettempdir()
    d = os.path.join(base, 'crackos-vega')
    os.makedirs(d, exist_ok=True)
    return d


CONFIG_PATH = os.path.join(config_dir(), 'vega.json')
CLAUDE_STATE = os.path.join(runtime_dir(), 'claude.json')
ERROR_STATE = os.path.join(runtime_dir(), 'error.json')   # lo escriben la terminal y VS Code

DEFAULT_CONFIG = {
    'codigo': None,             # codigo de 6 digitos para emparejar el telefono
    'red': True,                # aceptar el telefono en la red local
    'dormir_min': 20,           # minutos sin actividad para que Vega se duerma
    'acciones': {},             # reemplazos: {"Open_Palm": "comando ..."}
}


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_PATH) as fh:
            cfg.update(json.load(fh))
    except (OSError, ValueError):
        pass
    if not cfg.get('codigo'):
        cfg['codigo'] = '%06d' % secrets.randbelow(1000000)
        save_config(cfg)
    return cfg


def save_config(cfg):
    os.makedirs(config_dir(), exist_ok=True)
    tmp = CONFIG_PATH + '.tmp'
    with open(tmp, 'w') as fh:
        json.dump(cfg, fh, indent=2, ensure_ascii=False)
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, CONFIG_PATH)


# ------------------------------------------------------------------ hooks de Claude Code
HOOK_EVENTS = ['SessionStart', 'UserPromptSubmit', 'PreToolUse', 'PostToolUse',
               'Notification', 'Stop', 'SubagentStop', 'SessionEnd']


def hook_main():
    """Lo llama Claude Code en cada evento (crackos-vega hook). Nunca falla ni imprime."""
    try:
        raw = sys.stdin.read() if not sys.stdin.isatty() else '{}'
        data = json.loads(raw or '{}')
    except Exception:
        data = {}
    try:
        state = {
            'event': data.get('hook_event_name', ''),
            'tool': data.get('tool_name', ''),
            'message': (data.get('message') or '')[:120],
            'ts': time.time(),
        }
        tmp = CLAUDE_STATE + '.tmp'
        with open(tmp, 'w') as fh:
            json.dump(state, fh)
        os.replace(tmp, CLAUDE_STATE)
    except Exception:
        pass
    return 0


def hook_command():
    if IS_WIN:
        here = os.path.dirname(os.path.abspath(__file__))
        return '"%s" "%s" hook' % (sys.executable, os.path.join(here, 'vega.py'))
    return 'crackos-vega hook'


def install_claude_hooks():
    """Agrega los hooks de Vega a ~/.claude/settings.json sin borrar lo que ya tengas."""
    path = os.path.join(os.path.expanduser('~'), '.claude', 'settings.json')
    try:
        with open(path) as fh:
            settings = json.load(fh)
    except FileNotFoundError:
        settings = {}
    except ValueError:
        print('No pude leer %s (JSON invalido). No toque nada.' % path)
        return 1
    hooks = settings.setdefault('hooks', {})
    cmd = hook_command()
    added = 0
    for ev in HOOK_EVENTS:
        groups = hooks.setdefault(ev, [])
        if any(h.get('command') == cmd for g in groups for h in g.get('hooks', [])):
            continue
        group = {'hooks': [{'type': 'command', 'command': cmd, 'timeout': 5}]}
        if ev in ('PreToolUse', 'PostToolUse'):
            group['matcher'] = '*'
        groups.append(group)
        added += 1
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        shutil.copy2(path, path + '.antes-de-vega')
    with open(path, 'w') as fh:
        json.dump(settings, fh, indent=2)
    print('Listo: %d hooks de Vega en %s' % (added, path) if added else 'Los hooks de Vega ya estaban.')
    return 0


def install_vscode():
    """Copia la extension de Vega a VS Code / VSCodium (avisa de errores en el codigo)."""
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vscode')
    home = os.path.expanduser('~')
    done = []
    for base in ('.vscode', '.vscode-oss', '.vscode-insiders'):
        if base != '.vscode' and not os.path.isdir(os.path.join(home, base)):
            continue
        dst = os.path.join(home, base, 'extensions', 'crackos.vega-1.0.0')
        os.makedirs(dst, exist_ok=True)
        for f in ('package.json', 'extension.js'):
            shutil.copy2(os.path.join(src, f), os.path.join(dst, f))
        done.append(dst)
    print('Extension de Vega instalada en:\n  ' + '\n  '.join(done) + '\n(reinicia VS Code si estaba abierto)')
    return 0


# ------------------------------------------------------------------ deteccion de actividad
TERMINALS_LINUX = {'kitty', 'foot', 'footclient', 'alacritty', 'org.wezfurlong.wezterm', 'wezterm',
                   'konsole', 'org.kde.konsole', 'gnome-terminal-server', 'org.gnome.terminal',
                   'org.gnome.console', 'kgx', 'xterm', 'urxvt', 'terminator', 'tilix', 'com.mitchellh.ghostty',
                   'xfce4-terminal', 'lxterminal', 'st', 'st-256color', 'warp', 'dev.warp.warp'}
TERMINALS_WIN = {'windowsterminal.exe', 'openconsole.exe', 'conhost.exe', 'cmd.exe', 'powershell.exe',
                 'pwsh.exe', 'wsl.exe', 'wslhost.exe', 'ubuntu.exe', 'mintty.exe', 'alacritty.exe',
                 'wezterm-gui.exe', 'warp.exe'}
OWN_WINDOW = {'crackos-vega', 'vega'}


def _run(cmd, timeout=1.5):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception:
        return ''


def focused_app():
    """Nombre (en minusculas) de la app enfocada, o '' si no se sabe."""
    if IS_WIN:
        return _focused_windows()
    if os.environ.get('HYPRLAND_INSTANCE_SIGNATURE') and shutil.which('hyprctl'):
        out = _run(['hyprctl', 'activewindow', '-j'])
        try:
            return (json.loads(out).get('class') or '').lower()
        except ValueError:
            return ''
    if os.environ.get('DISPLAY') and shutil.which('xprop'):
        wid = _run(['xprop', '-root', '_NET_ACTIVE_WINDOW']).split()[-1:]
        if wid and wid[0].startswith('0x'):
            out = _run(['xprop', '-id', wid[0], 'WM_CLASS'])
            if '"' in out:
                return out.split('"')[-2].lower()
    return ''


def _focused_windows():
    try:
        import ctypes
        from ctypes import wintypes
        user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
        hwnd = user32.GetForegroundWindow()
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        h = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return ''
        buf = ctypes.create_unicode_buffer(512)
        size = wintypes.DWORD(512)
        kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
        kernel32.CloseHandle(h)
        return os.path.basename(buf.value).lower()
    except Exception:
        return ''


def claude_process_running():
    """True si hay un proceso de Claude Code (CLI) abierto."""
    if IS_WIN:
        out = _run(['tasklist', '/FO', 'CSV', '/NH'], timeout=3).lower()
        return 'claude.exe' in out
    try:
        for pid in os.listdir('/proc'):
            if not pid.isdigit():
                continue
            try:
                with open('/proc/%s/cmdline' % pid, 'rb') as fh:
                    cmd = fh.read(600).replace(b'\0', b' ').lower()
            except OSError:
                continue
            first = cmd.split(b' ', 1)[0]
            if first.endswith(b'/claude') or first == b'claude' or b'@anthropic-ai/claude-code' in cmd:
                return True
    except OSError:
        pass
    return False


class Activity:
    """Calcula el modo de Vega: idle, coding, claude, alert o sleep."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.mode = 'idle'
        self.detail = ''
        self.last_active = time.time()
        self.wave_until = 0
        self.errors = 0
        self.error_src = ''
        self._last_err_ts = None
        self._last_app = ''
        self._proc_checked = 0
        self._proc = False
        self.lock = threading.Lock()

    def poke(self):
        self.last_active = time.time()

    def _claude_state(self):
        try:
            with open(CLAUDE_STATE) as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return {}

    def update(self):
        now = time.time()
        app = focused_app()
        if app and app not in OWN_WINDOW:
            self._last_app = app
        terminal = self._last_app in TERMINALS_LINUX or self._last_app in TERMINALS_WIN
        if now - self._proc_checked > 4:
            self._proc = claude_process_running()
            self._proc_checked = now
        st = self._claude_state()
        ev, age = st.get('event', ''), now - st.get('ts', 0)
        try:
            with open(ERROR_STATE) as fh:
                err = json.load(fh)
        except (OSError, ValueError):
            err = {}
        ets = err.get('ts')
        if ets != self._last_err_ts:
            if self._last_err_ts is not None or (ets and now - ets < 5):
                self.errors += 1
                self.error_src = err.get('source', '')
                self.last_active = now
            self._last_err_ts = ets

        mode, detail = 'idle', ''
        if ev == 'Notification' and age < 600:
            mode, detail = 'alert', st.get('message') or 'Claude necesita tu permiso'
        elif ev in ('UserPromptSubmit', 'PreToolUse', 'PostToolUse', 'SubagentStop') and age < 180:
            mode, detail = 'claude', ('Claude: ' + st['tool']) if st.get('tool') else 'Claude esta trabajando'
        elif terminal or self._proc or (ev in ('Stop', 'SessionStart') and age < 120):
            mode, detail = 'coding', 'Terminal' if terminal else 'Claude Code abierto'
        if mode != 'idle':
            self.last_active = now
        elif now - self.last_active > self.cfg.get('dormir_min', 20) * 60:
            mode, detail = 'sleep', 'Zzz'
        with self.lock:
            self.mode, self.detail = mode, detail

    def snapshot(self):
        with self.lock:
            return {'modo': self.mode, 'detalle': self.detail, 'errores': self.errors, 'error_de': self.error_src,
                    'saludo': time.time() < self.wave_until, 'hora': time.strftime('%H:%M')}

    def run_forever(self, every=1.0):
        while True:
            try:
                self.update()
            except Exception as exc:  # nunca tumbar la app por un fallo de deteccion
                print('vega: deteccion:', exc, file=sys.stderr)
            time.sleep(every)


# ------------------------------------------------------------------ gestos -> acciones
GESTURES = {
    # nombre (MediaPipe / deslizar): (descripcion, comando Linux, accion Windows)
    'Open_Palm':   ('Palma abierta: pausa / reproduce', ['playerctl', 'play-pause'], ('key', 0xB3)),
    'Closed_Fist': ('Puno: silencio', ['crackos-osd', 'volume', 'mute'], ('key', 0xAD)),
    'Thumb_Up':    ('Pulgar arriba: sube volumen', ['crackos-osd', 'volume', 'up'], ('key', 0xAF)),
    'Thumb_Down':  ('Pulgar abajo: baja volumen', ['crackos-osd', 'volume', 'down'], ('key', 0xAE)),
    'Pointing_Up': ('Dedo arriba: siguiente cancion', ['playerctl', 'next'], ('key', 0xB0)),
    'Victory':     ('Amor y paz (V): captura de pantalla', ['crackos-screenshot', 'full'], ('combo', [0x5B, 0x2C])),
    'ILoveYou':    ('Cuernos con pulgar: abre la terminal', ['kitty'], ('run', ['wt'])),
    'Swipe_Left':  ('Mano a la izquierda: escritorio anterior', ['hyprctl', 'dispatch', 'workspace', 'e-1'], ('combo', [0x11, 0x5B, 0x25])),
    'Swipe_Right': ('Mano a la derecha: escritorio siguiente', ['hyprctl', 'dispatch', 'workspace', 'e+1'], ('combo', [0x11, 0x5B, 0x27])),
}

# si un comando de Crack OS no existe (otro Linux), se usa este
LINUX_FALLBACK = {
    'crackos-osd volume mute': ['wpctl', 'set-mute', '@DEFAULT_AUDIO_SINK@', 'toggle'],
    'crackos-osd volume up': ['wpctl', 'set-volume', '-l', '1.0', '@DEFAULT_AUDIO_SINK@', '5%+'],
    'crackos-osd volume down': ['wpctl', 'set-volume', '@DEFAULT_AUDIO_SINK@', '5%-'],
    'kitty': ['x-terminal-emulator'],
}


def _win_keys(keys):
    import ctypes
    user32 = ctypes.windll.user32
    for k in keys:
        user32.keybd_event(k, 0, 0, 0)
    for k in reversed(keys):
        user32.keybd_event(k, 0, 2, 0)


def run_gesture(name, cfg):
    if name not in GESTURES:
        return False
    custom = (cfg.get('acciones') or {}).get(name)
    try:
        if custom:
            subprocess.Popen(custom, shell=True, start_new_session=not IS_WIN,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        _, linux_cmd, win = GESTURES[name]
        if IS_WIN:
            kind, arg = win
            if kind == 'key':
                _win_keys([arg])
            elif kind == 'combo':
                _win_keys(arg)
            elif kind == 'run':
                subprocess.Popen(arg, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        cmd = linux_cmd
        if not shutil.which(cmd[0]):
            cmd = LINUX_FALLBACK.get(' '.join(cmd), cmd)
        if not shutil.which(cmd[0]):
            return False
        subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception as exc:
        print('vega: accion %s fallo: %s' % (name, exc), file=sys.stderr)
        return False


# ------------------------------------------------------------------ servidor para el telefono
class Server:
    def __init__(self, cfg, activity, on_gesture=None):
        self.cfg, self.activity, self.on_gesture = cfg, activity, on_gesture
        self.last_gesture = ('', 0.0)
        self.fails = {}
        self.phone = {}            # ultimo contacto del telefono: ip, hora, estado

    def start(self):
        if not self.cfg.get('red', True):
            return False
        server = self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, obj):
                body = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _auth(self, q):
                ip = self.client_address[0]
                n, until = server.fails.get(ip, (0, 0))
                if time.time() < until:
                    return False
                if secrets.compare_digest(q.get('codigo', [''])[0], server.cfg['codigo']):
                    server.fails.pop(ip, None)
                    return True
                n += 1  # 5 intentos fallidos -> 60 s bloqueado
                server.fails[ip] = (n, time.time() + 60 if n >= 5 else 0)
                return False

            def _seen(self, estado):
                if self.client_address[0].startswith('127.'):
                    return
                server.phone = {'ip': self.client_address[0], 'hora': time.time(), 'estado': estado}

            def do_GET(self):
                u = urlparse(self.path)
                q = parse_qs(u.query)
                local = self.client_address[0].startswith('127.')
                if u.path == '/hola':
                    self._seen('hola')
                    return self._send(200, {'app': 'crackos-vega', 'nombre': socket.gethostname()})
                if u.path == '/telefono':      # solo para la pantalla de esta misma PC
                    if not local:
                        return self._send(403, {'error': 'solo local'})
                    return self._send(200, server.phone)
                if not self._auth(q):
                    self._seen('codigo incorrecto')
                    return self._send(403, {'error': 'codigo incorrecto'})
                self._seen('ok')
                if u.path == '/estado':
                    return self._send(200, server.activity.snapshot())
                if u.path == '/gesto':
                    name = q.get('g', [''])[0]
                    last, t = server.last_gesture
                    if name not in GESTURES:
                        return self._send(400, {'error': 'gesto desconocido'})
                    if name == last and time.time() - t < 1.2:   # evita repetir por accidente
                        return self._send(200, {'ok': True, 'repetido': True})
                    server.last_gesture = (name, time.time())
                    ok = run_gesture(name, server.cfg)
                    server.activity.poke()
                    server.activity.wave_until = time.time() + 2.5
                    if server.on_gesture:
                        server.on_gesture(name)
                    return self._send(200, {'ok': ok, 'gesto': name})
                return self._send(404, {'error': 'no existe'})

        try:
            self.httpd = ThreadingHTTPServer(('0.0.0.0', PORT), Handler)
        except OSError as exc:
            print('vega: no pude abrir el puerto %d: %s' % (PORT, exc), file=sys.stderr)
            return False
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        threading.Thread(target=self._announce, daemon=True).start()
        return True

    def _announce(self):
        """Anuncio UDP cada 2 s para que el telefono encuentre la PC sin escribir la IP."""
        msg = ('CRACKOS-VEGA %d %s' % (PORT, socket.gethostname())).encode()
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        while True:
            try:
                s.sendto(msg, ('255.255.255.255', DISCOVERY_PORT))
            except OSError:
                pass
            time.sleep(2)


def phone_status(server=None):
    """Ultimo contacto del telefono, aunque el puerto lo tenga 'crackos-vega servicio'."""
    if server is not None and getattr(server, 'httpd', None):
        return dict(server.phone)
    try:
        import urllib.request
        with urllib.request.urlopen('http://127.0.0.1:%d/telefono' % PORT, timeout=0.5) as r:
            return json.loads(r.read().decode() or '{}')
    except Exception:
        return {}


def port_in_use(port=PORT):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.3)
    try:
        return s.connect_ex(('127.0.0.1', port)) == 0
    finally:
        s.close()


def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        return s.getsockname()[0]
    except OSError:
        return '127.0.0.1'
    finally:
        s.close()


# ------------------------------------------------------------------ reproductor de animaciones
class Player:
    """Elige que animacion toca segun el modo. Los cambios de modo se aplican al
    terminar el cuadro actual, con transicion (sacar / guardar la laptop)."""

    LAPTOP_MODES = ('coding', 'claude', 'alert')

    def __init__(self, anims, rnd=None):
        self.anims = anims        # {nombre: (repite, [(cuadro, ms), ...])}
        self.rnd = rnd or random.Random()
        self.mode = 'idle'
        self.wave = False
        self.frustrate = False     # un error en la terminal / VS Code
        self.laptop = False
        self.anim, self.i = 'idle', 0
        self.next_t = 0.0

    def frame(self):
        return self.anims[self.anim][1][self.i][0]

    def _start(self, name, now):
        self.anim, self.i = name, 0
        self.next_t = now + self.anims[name][1][0][1] / 1000.0

    def _choose(self, now):
        want_laptop = self.mode in self.LAPTOP_MODES or self.frustrate
        if self.frustrate and self.laptop:
            self.frustrate = False
            return self._start('frustrated', now)
        if self.wave and not self.laptop:
            self.wave = False
            return self._start('wave', now)
        self.wave = False
        if want_laptop and not self.laptop:
            self.laptop = True
            return self._start('laptop_out', now)
        if not want_laptop and self.laptop:
            self.laptop = False
            return self._start('laptop_in', now)
        self._start(self._mode_anim(), now)

    def tick(self, now):
        """Avanza; devuelve True si cambio el cuadro."""
        if now < self.next_t:
            return False
        loop, seq = self.anims[self.anim]
        self.i += 1
        interrupt = (self.anim in ('idle', 'type', 'sleep', 'claude', 'alert') and
                     (self.wave or self.frustrate or self._mode_anim() != self.anim))
        if self.i >= len(seq) or interrupt:
            self._choose(now)
        else:
            self.next_t = now + seq[self.i][1] / 1000.0
        return True

    def _mode_anim(self):
        return {'idle': 'idle', 'coding': 'type', 'claude': 'claude',
                'alert': 'alert', 'sleep': 'sleep'}.get(self.mode, 'idle')
