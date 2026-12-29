# Transfuse

Pasa videos AVCHD (`.mts`, `.m2ts`) a MP4 sin recodificar la imagen. Tiene ventana y comando de
terminal, hechos en [Blood](https://github.com/anomalyco/blood) sobre FFmpeg.

- **Imagen:** AVCHD ya guarda el video en H.264, así que se copia tal cual, sin pérdida de calidad.
- **Audio:** pasa de AC-3 o PCM a AAC, para que se reproduzca en casi cualquier equipo.
- **Fecha:** la fecha y hora que grabó la cámara queda en los metadatos del MP4, como fecha del
  archivo y como subtítulo que se puede activar o desactivar.

Los originales no se modifican y un MP4 que ya existe no se reemplaza.

## Compilar

Solo se ha probado en Linux x86-64 con Blood 0.0.26, que está en pre-alpha. Hacen falta Clang 19 o
posterior y FFmpeg (`ffmpeg` y `ffprobe` en el `PATH`).

```sh
(cd cli && blood build -o ../transfuse)
```

La ventana necesita además un controlador de Vulkan, estos paquetes (en Debian):

```sh
sudo apt install libwayland-dev libxcb1-dev libxcb-randr0-dev libxkbcommon-dev \
  libfontconfig-dev libfreetype-dev libharfbuzz-dev kdialog
```

y [wgpu-native](https://github.com/gfx-rs/wgpu-native/releases) v29, con `include/webgpu` en
`/usr/local/include` y `libwgpu_native.so` en `/usr/local/lib`. Sin wgpu-native compila, pero no abre.

```sh
(cd app && blood build -o transfuse-app)
```

## Ventana

```sh
./app/transfuse-app
```

`./app/instalar-acceso.sh` la agrega al menú de aplicaciones. Si después mueves la carpeta del
proyecto, ejecútalo otra vez.

## Terminal

```sh
./transfuse 00001.MTS
./transfuse -o ~/Videos/mp4 /media/camara/PRIVATE/AVCHD
```

| Opción | Efecto |
|---|---|
| `-o`, `--salida CARPETA` | Guarda los MP4 en esa carpeta. Por defecto quedan junto al original. |
| `--audio-original` | Conserva el audio sin convertir. Algunos reproductores no lo aceptan en MP4. |
| `-h`, `--ayuda` | Muestra la ayuda. |

Las carpetas se recorren completas.

## Límites

- El video entrelazado (1080i) sigue entrelazado, porque la imagen no se recodifica.
- Las grabaciones largas que la cámara divide en varios archivos no se unen.
- Con `-o`, dos videos con el mismo nombre en carpetas distintas chocan: el segundo se omite.
- No se pueden arrastrar videos a la ventana: la interfaz de Blood todavía no lo admite en Linux.

## Pruebas

```sh
(cd cli && blood test)
(cd app && blood test)
```
