#!/bin/sh
# Agrega Transfuse al menú de aplicaciones del usuario actual.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$apps"
cat > "$apps/io.github.peterolverao.Transfuse.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Transfuse
Comment=Pasa videos AVCHD a MP4
Exec="$root/ui/transfuse_ui.py" %F
Icon=$root/ui/transfuse.svg
Categories=AudioVideo;Video;
MimeType=video/mp2t;
Terminal=false
EOF
echo "Transfuse ya está en el menú de aplicaciones."
