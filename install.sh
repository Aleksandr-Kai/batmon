#!/bin/sh
# Install Batmon for the current user. Run with --uninstall to remove it.
set -eu

src=$(cd "$(dirname "$0")" && pwd)
app="$HOME/.local/lib/batmon"
bin="$HOME/.local/bin/batmon"
desktop="$HOME/.local/share/applications/dev.batmon.Batmon.desktop"
icon="$HOME/.local/share/icons/hicolor/scalable/apps/dev.batmon.Batmon.svg"

if [ "${1:-}" = "--uninstall" ]; then
    rm -rf "$app"
    rm -f "$bin" "$desktop" "$icon"
    echo "Batmon removed. History and settings were kept."
    exit 0
fi

if ! python3 -c 'import gi, cairo; gi.require_version("Gtk", "4.0"); from gi.repository import Gtk' 2>/dev/null; then
    echo "Missing dependencies. On Ubuntu, Debian or Linux Mint run:" >&2
    echo "  sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 upower" >&2
    exit 1
fi

rm -rf "$app"
mkdir -p "$app/batmon" "$(dirname "$bin")" "$(dirname "$desktop")" "$(dirname "$icon")"
cp "$src"/src/batmon/*.py "$app/batmon/"

cat > "$bin" <<LAUNCHER
#!/bin/sh
PYTHONPATH="$app" exec python3 -m batmon "\$@"
LAUNCHER
chmod +x "$bin"

sed "s|^Exec=.*|Exec=\"$bin\"|" "$src/data/applications/dev.batmon.Batmon.desktop" > "$desktop"
cp "$src/data/icons/dev.batmon.Batmon.svg" "$icon"

echo "Batmon installed. Find it in the applications menu."
