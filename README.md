# Transfuse

Pasa videos AVCHD (`.mts`, `.m2ts`) a MP4 sin recodificar la imagen. Tiene ventana y comando de
terminal.

AVCHD ya guarda el video en H.264, así que Transfuse lo copia tal cual a un MP4: no hay pérdida
de calidad de imagen y es mucho más rápido que recodificar. El audio (AC-3 o PCM) se convierte
a AAC para que se reproduzca en casi cualquier equipo.

## Requisitos

- [FFmpeg](https://ffmpeg.org) (`ffmpeg` y `ffprobe` en el `PATH`)
- Para compilar: [Blood](https://github.com/anomalyco/blood) 0.0.26 y Clang 16 o posterior

Solo se ha probado en Linux x86-64. Blood está en pre-alpha.

## Compilar

```sh
blood build -o transfuse
```

## Ventana

Está hecha en Blood, en [`app/`](app), y usa el comando `transfuse`, así que primero hay que
compilarlo. Muestra una vista previa de cada video y el avance de la exportación.

Además de lo anterior necesita, en Debian:

```sh
sudo apt install libwayland-dev libxcb1-dev libxcb-randr0-dev libxkbcommon-dev \
  libfontconfig-dev libfreetype-dev libharfbuzz-dev kdialog
```

También necesita [wgpu-native](https://github.com/gfx-rs/wgpu-native/releases) v29, con
`include/webgpu` en `/usr/local/include` y `libwgpu_native.so` en `/usr/local/lib`, y un
controlador de Vulkan. Sin wgpu-native compila, pero la ventana no abre.

```sh
cd app
blood build -o transfuse-app
./transfuse-app
```

`./app/instalar-acceso.sh` la agrega al menú de aplicaciones. Si después mueves la carpeta del
proyecto, ejecútalo otra vez. En Linux no se pueden arrastrar videos a la ventana, porque la
interfaz de Blood todavía no lo admite.

En `ui/` queda la ventana anterior, hecha con GTK 3 y Python: `./ui/transfuse_ui.py`.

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

Las carpetas se recorren completas. Los originales no se modifican, un MP4 que ya existe no se
reemplaza. La fecha y hora que grabó la cámara queda en los metadatos del MP4 y como fecha del
archivo; si el video no la trae, se conserva la fecha de modificación del original.

## Límites

- El video entrelazado (1080i) sigue entrelazado, porque la imagen no se recodifica.
- Las grabaciones largas que la cámara divide en varios archivos no se unen.
- Con `-o`, dos videos con el mismo nombre en carpetas distintas chocan: el segundo se omite.
- La pista de subtítulos original no se copia. En su lugar, el MP4 lleva otra con la fecha y hora de
  grabación, que se puede activar o desactivar en el reproductor.

## Pruebas

```sh
blood test
```
