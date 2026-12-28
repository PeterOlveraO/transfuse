#!/bin/sh
# Agrega la ventana de Transfuse al menú de aplicaciones del usuario actual.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$apps"
# El archivo se llama como el identificador de la ventana, para que KDE le ponga su icono.
cat > "$apps/transfuse.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Transfuse
Comment=Pasa videos AVCHD a MP4
Exec=env "LD_LIBRARY_PATH=$HOME/.local/wgpu-native/lib" "$root/app/transfuse-app" %F
Icon=$root/ui/transfuse.svg
Categories=AudioVideo;Video;
MimeType=video/mp2t;
Terminal=false
EOF
# La entrada de la ventana anterior, hecha con GTK.
rm -f "$apps/io.github.peterolverao.Transfuse.desktop"
echo "Transfuse ya está en el menú de aplicaciones."
