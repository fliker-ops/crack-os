#!/bin/bash
# Instala o actualiza Vega en un Crack OS ya instalado (sin recompilar la ISO).
#   sudo ./tools/instalar-vega.sh        (desde la carpeta del repositorio)
set -e
[ "$EUID" -eq 0 ] || { echo "Usa: sudo $0"; exit 1; }
R="$(cd "$(dirname "$0")/.." && pwd)/config/includes.chroot"

apt-get install -y python3-tk playerctl >/dev/null

install -d /usr/share/crackos/vega
cp -r "$R/usr/share/crackos/vega/." /usr/share/crackos/vega/
install -m 755 "$R/usr/local/bin/crackos-vega" /usr/local/bin/crackos-vega
install -m 755 "$R/usr/local/bin/crackos-keybinds" /usr/local/bin/crackos-keybinds
install -m 644 "$R/usr/share/applications/crackos-vega.desktop" /usr/share/applications/
for s in 32 48 64 128 256; do
    install -D -m 644 "$R/usr/share/icons/hicolor/${s}x${s}/apps/crackos-vega.png" \
        "/usr/share/icons/hicolor/${s}x${s}/apps/crackos-vega.png"
done
gtk-update-icon-cache -f /usr/share/icons/hicolor >/dev/null 2>&1 || true
# Hyprland (Super + G, pantalla siempre encendida, servicio al iniciar) y prompt que avisa errores
cp "$R/usr/share/crackos/hypr/"{keybinds,rules,autostart}.conf /usr/share/crackos/hypr/
cp "$R/etc/crackos/bashrc" /etc/crackos/bashrc

# para el usuario que corrio sudo: hooks de Claude Code y extension de VS Code
U="${SUDO_USER:-}"
if [ -n "$U" ]; then
    sudo -u "$U" crackos-vega instalar-claude || true
    sudo -u "$U" crackos-vega instalar-vscode || true
fi
echo
echo "Listo. Recarga Hyprland (Super + Shift + R) o cierra sesion y vuelve a entrar."
echo "Despues: Super + G abre a Vega.  Codigo para el telefono:  crackos-vega codigo"
