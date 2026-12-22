#!/bin/sh
# Build dist/batmon_all.deb. Usage: packaging/build-deb.sh VERSION
set -eu

version=${1:?usage: build-deb.sh VERSION}
root=$(cd "$(dirname "$0")/.." && pwd)
pkg=$(mktemp -d)
trap 'rm -rf "$pkg"' EXIT
chmod 755 "$pkg"
umask 022

mkdir -p "$pkg/DEBIAN" "$pkg/usr/bin" "$pkg/usr/lib/batmon/batmon" \
    "$pkg/usr/share/applications" "$pkg/usr/share/icons/hicolor/scalable/apps"

install -m 644 "$root"/src/batmon/*.py "$pkg/usr/lib/batmon/batmon/"
install -m 644 "$root/data/applications/dev.batmon.Batmon.desktop" "$pkg/usr/share/applications/"
install -m 644 "$root/data/icons/dev.batmon.Batmon.svg" "$pkg/usr/share/icons/hicolor/scalable/apps/"

cat > "$pkg/usr/bin/batmon" <<'LAUNCHER'
#!/bin/sh
PYTHONPATH=/usr/lib/batmon exec /usr/bin/python3 -m batmon "$@"
LAUNCHER
chmod 755 "$pkg/usr/bin/batmon"

cat > "$pkg/DEBIAN/control" <<CONTROL
Package: batmon
Version: $version
Architecture: all
Maintainer: Aleksandr-Kai <Aleksandr-Kai@users.noreply.github.com>
Depends: python3 (>= 3.10), python3-gi, python3-gi-cairo, gir1.2-gtk-4.0, upower
Section: utils
Priority: optional
Homepage: https://github.com/Aleksandr-Kai/batmon
Description: Battery charge history and health monitor
 Shows discharge and charge on a single timeline with a forecast.
CONTROL

mkdir -p "$root/dist"
dpkg-deb --root-owner-group --build "$pkg" "$root/dist/batmon_all.deb"
