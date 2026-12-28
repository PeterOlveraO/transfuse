#!/usr/bin/python3
"""Ventana de Transfuse: elige videos AVCHD, los pasa a MP4 y muestra el avance."""

import os
import re
import signal
import subprocess
import sys
import threading
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONVERTER = ROOT / "transfuse"
EXTENSIONS = {".mts", ".m2ts"}
TIME = re.compile(r"time=(\d+):(\d+):(\d+(?:\.\d+)?)")

CSS = b"""
window, headerbar { background: #0d0808; color: #efe6e4; }
headerbar { border: none; box-shadow: none; min-height: 40px; }
headerbar .title { color: #8d7d7b; font-weight: normal; }
.status { font-size: 19px; color: #efe6e4; }
.quiet { color: #a08f8d; }
.files, .files list, .files row { background: transparent; }
.files row { padding: 5px 2px; border-bottom: 1px solid #221617; }
.failed { color: #ff7a75; }
button.plain, button.export {
  border-radius: 6px; padding: 10px 16px; background-image: none;
  box-shadow: none; text-shadow: none; -gtk-icon-shadow: none;
}
button.plain { background-color: transparent; border: 1px solid #4a2a2c; color: #efe6e4; }
button.plain:hover { background-color: #1d1112; border-color: #7a2a30; }
button.export { background-color: #b01020; border: 1px solid #b01020; color: #fff; font-weight: bold; }
button.export:hover { background-color: #c8192a; }
button.export:disabled { background-color: #2a1517; border-color: #2a1517; color: #8d7d7b; }
button.plain:disabled { color: #6d5d5c; border-color: #2a1b1c; }
button:focus { outline: 2px solid #ff7a75; outline-offset: 2px; }
"""


def find_videos(paths):
    """Los videos AVCHD de `paths`, recorriendo las carpetas."""
    found = []
    for path in map(Path, paths):
        if path.is_dir():
            for folder, folders, names in os.walk(path):
                folders.sort()
                found += [Path(folder, n) for n in sorted(names) if Path(n).suffix.lower() in EXTENSIONS]
        elif path.suffix.lower() in EXTENSIONS:
            found.append(path)
    return found


def duration(video):
    """Los segundos que dura `video`, o 0 si no se puede saber."""
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f"file:{video}"],
            capture_output=True, text=True, timeout=30,
        ).stdout
        return max(float(out.strip()), 0.0)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return 0.0


def short(path):
    home = str(Path.home())
    text = str(path)
    return "~" + text[len(home):] if text == home or text.startswith(home + "/") else text


def plural(n, one, many):
    return f"{n} {one if n == 1 else many}"


class Drop(Gtk.Image):
    """La gota: se llena de sangre conforme avanza la exportación."""

    SVG = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">'
        '<defs><clipPath id="d"><path d="{path}"/></clipPath></defs>'
        '<path d="{path}" fill="#1b0f10"/>'
        '<rect x="0" y="{top}" width="128" height="128" fill="#c1121f" clip-path="url(#d)"/>'
        '<path d="{path}" fill="none" stroke="#c1121f" stroke-width="2"/></svg>'
    )
    PATH = "M64 4C64 4 22 54 22 82a42 42 0 0 0 84 0C106 54 64 4 64 4Z"

    def __init__(self):
        super().__init__(pixel_size=164)
        self.level = None
        self.set_level(0)

    def set_level(self, level):
        level = round(min(max(level, 0.0), 1.0), 2)
        if level != self.level:
            self.level = level
            svg = self.SVG.format(path=self.PATH, top=round(124 - 120 * level, 1))
            self.set_from_gicon(Gio.BytesIcon.new(GLib.Bytes.new(svg.encode())), Gtk.IconSize.DIALOG)


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Transfuse", default_width=440, default_height=620)
        self.videos = []
        self.rows = []
        self.process = None
        self.running = False
        self.cancelled = False
        self.closing = False
        self.target = None
        videos_dir = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_VIDEOS) or str(Path.home())
        self.output = Path(videos_dir, "mp4")

        self.set_titlebar(Gtk.HeaderBar(
            title="Transfuse", show_close_button=True, decoration_layout=":minimize,close"))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin=28, margin_top=12)
        self.add(box)

        self.drop = Drop()
        self.drop.set_halign(Gtk.Align.CENTER)
        box.pack_start(self.drop, False, False, 0)

        self.status = self.label("status", wrap=True, justify=Gtk.Justification.CENTER)
        self.detail = self.label("quiet", wrap=True, justify=Gtk.Justification.CENTER)
        box.pack_start(self.status, False, False, 0)
        box.pack_start(self.detail, False, False, 0)

        pick = Gtk.Box(spacing=10, homogeneous=True)
        self.pick_files = self.button("Elegir videos", "plain", self.on_pick_files)
        self.pick_folder = self.button("Elegir carpeta", "plain", self.on_pick_folder)
        pick.pack_start(self.pick_files, True, True, 0)
        pick.pack_start(self.pick_folder, True, True, 0)
        box.pack_start(pick, False, False, 0)

        self.files = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.get_style_context().add_class("files")
        scroll.add(self.files)
        box.pack_start(scroll, True, True, 0)

        place = Gtk.Box(spacing=10)
        self.place = self.label("quiet", xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE)
        self.change = self.button("Cambiar", "plain", self.on_change_output)
        place.pack_start(self.place, True, True, 0)
        place.pack_end(self.change, False, False, 0)
        box.pack_start(place, False, False, 0)

        self.export = self.button("Exportar a MP4", "export", self.on_export)
        box.pack_start(self.export, False, False, 0)

        self.drag_dest_set(Gtk.DestDefaults.ALL, [], Gdk.DragAction.COPY)
        self.drag_dest_add_uri_targets()
        self.connect("drag-data-received", self.on_dropped)
        self.connect("delete-event", self.on_close)
        self.show_output()
        self.set_videos([])

    def label(self, style, **props):
        label = Gtk.Label(**props)
        label.get_style_context().add_class(style)
        return label

    def button(self, text, style, action):
        button = Gtk.Button(label=text)
        button.get_style_context().add_class(style)
        button.connect("clicked", action)
        return button

    # Elección de videos y destino

    def set_videos(self, videos):
        self.videos = list(dict.fromkeys(videos))
        self.rows = []
        for row in self.files.get_children():
            self.files.remove(row)
        for video in self.videos:
            line = Gtk.Box(spacing=10)
            name = Gtk.Label(label=video.name, xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE)
            name.set_tooltip_text(str(video))
            state = self.label("quiet", xalign=1, ellipsize=Pango.EllipsizeMode.END, max_width_chars=26)
            line.pack_start(name, True, True, 0)
            line.pack_end(state, False, False, 0)
            row = Gtk.ListBoxRow(activatable=False, selectable=False, can_focus=False)
            row.add(line)
            self.files.add(row)
            self.rows.append(state)
        self.files.show_all()
        self.drop.set_level(0)
        if self.videos:
            self.say(plural(len(self.videos), "video listo", "videos listos"), "")
        else:
            self.say("Arrastra aquí tus videos", "Archivos .MTS o .M2TS, o la carpeta que los contiene")
        self.export.set_sensitive(bool(self.videos))

    def add_paths(self, paths):
        if self.running or not paths:
            return
        videos = find_videos(paths)
        if videos:
            self.set_videos(videos)
        else:
            self.set_videos([])
            self.say("No hay videos AVCHD ahí", "Busca archivos .MTS o .M2TS")

    def say(self, status, detail):
        self.status.set_text(status)
        self.detail.set_text(detail)

    def show_output(self):
        self.place.set_text(f"Guardar en {short(self.output)}")
        self.place.set_tooltip_text(str(self.output))

    def choose(self, title, action, multiple=False):
        dialog = Gtk.FileChooserNative.new(title, self, action, "Elegir", "Cancelar")
        dialog.set_select_multiple(multiple)
        if action == Gtk.FileChooserAction.OPEN:
            only = Gtk.FileFilter()
            only.set_name("Videos AVCHD (.mts, .m2ts)")
            for pattern in ("*.mts", "*.MTS", "*.m2ts", "*.M2TS"):
                only.add_pattern(pattern)
            dialog.add_filter(only)
        accepted = dialog.run() == Gtk.ResponseType.ACCEPT
        chosen = dialog.get_filenames() if accepted else []
        dialog.destroy()
        return chosen

    def on_pick_files(self, _button):
        self.add_paths(self.choose("Elegir videos", Gtk.FileChooserAction.OPEN, multiple=True))

    def on_pick_folder(self, _button):
        self.add_paths(self.choose("Elegir carpeta con videos", Gtk.FileChooserAction.SELECT_FOLDER))

    def on_change_output(self, _button):
        chosen = self.choose("Dónde guardar los MP4", Gtk.FileChooserAction.SELECT_FOLDER)
        if chosen:
            self.output = Path(chosen[0])
            self.show_output()

    def on_dropped(self, _widget, _context, _x, _y, data, _info, _time):
        self.add_paths([p for p in (Gio.File.new_for_uri(u).get_path() for u in data.get_uris()) if p])

    # Exportación

    def on_export(self, _button):
        if self.running:
            self.cancel()
        else:
            self.start()

    def start(self):
        self.running, self.cancelled = True, False
        for state in self.rows:
            state.set_text("")
            state.set_tooltip_text(None)
            state.get_style_context().remove_class("failed")
        self.lock(True)
        self.drop.set_level(0)
        self.say("Exportando", "Preparando los videos")
        threading.Thread(target=self.work, args=(self.videos, self.output), daemon=True).start()

    def cancel(self):
        self.cancelled = True
        self.export.set_sensitive(False)
        self.stop_process()

    def stop_process(self):
        process = self.process
        if process and process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)

    def lock(self, busy):
        for button in (self.pick_files, self.pick_folder, self.change):
            button.set_sensitive(not busy)
        self.export.set_label("Cancelar" if busy else "Exportar a MP4")
        style = self.export.get_style_context()
        style.remove_class("export" if busy else "plain")
        style.add_class("plain" if busy else "export")
        self.export.set_sensitive(True)

    def work(self, videos, output):
        """Corre fuera del hilo de la ventana; solo la toca por medio de GLib.idle_add."""
        lengths = [duration(v) for v in videos]
        whole = sum(lengths) or 1.0
        done = {"ok": 0, "skipped": 0, "failed": 0}
        before = 0.0
        for i, video in enumerate(videos):
            if self.cancelled:
                break
            GLib.idle_add(self.on_file, i, len(videos))
            result, message = self.convert(video, output, lambda s: GLib.idle_add(
                self.drop.set_level, (before + min(s, lengths[i])) / whole))
            if self.cancelled and result != "ok":
                break
            done[result] += 1
            before += lengths[i]
            GLib.idle_add(self.on_file_done, i, result, message, before / whole)
        GLib.idle_add(self.on_finished, done)

    def convert(self, video, output, progress):
        """Pasa un video por el conversor. Responde (resultado, mensaje)."""
        try:
            self.process = subprocess.Popen(
                [str(CONVERTER), "-o", str(output), "--", str(video)],
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, errors="replace",
                env={**os.environ, "LC_ALL": "C.UTF-8"}, start_new_session=True,
            )
        except OSError:
            return "failed", "falta el conversor; compila transfuse"
        if self.cancelled:
            self.stop_process()
        result, message = "ok", ""
        # Las líneas de avance de ffmpeg terminan en \r, que el modo de texto lee como fin de línea.
        for line in self.process.stderr:
            line = line.rstrip()
            at = TIME.search(line)
            if at:
                progress(int(at[1]) * 3600 + int(at[2]) * 60 + float(at[3]))
            elif line.startswith("  omitido: "):
                result, message = "skipped", "ya existía"
            elif line.startswith("  error: "):
                result, message = "failed", line[len("  error: "):]
        code = self.process.wait()
        if code != 0 and result == "ok":
            result, message = "failed", "la conversión se interrumpió"
        if self.cancelled and result == "failed":
            part = output / (video.stem + ".mp4.transfuse-part")
            part.unlink(missing_ok=True)
        return result, message

    def on_file(self, i, total):
        self.say("Exportando", f"{i + 1} de {total}")
        self.rows[i].set_text("exportando")

    def on_file_done(self, i, result, message, level):
        state = self.rows[i]
        state.set_text("listo" if result == "ok" else message.split(":")[0])
        if result == "failed":
            state.get_style_context().add_class("failed")
            state.set_tooltip_text(message)
        self.drop.set_level(level)

    def on_finished(self, done):
        self.running, self.process = False, None
        if self.closing:
            self.destroy()
            return
        self.lock(False)
        if self.cancelled:
            for state in self.rows:
                if state.get_text() == "exportando":
                    state.set_text("cancelado")
            self.drop.set_level(0)
            self.say("Exportación cancelada", f"{plural(done['ok'], 'video exportado', 'videos exportados')} antes de cancelar")
            return
        notes = []
        if done["skipped"]:
            notes.append(plural(done["skipped"], "ya existía y no se reemplazó", "ya existían y no se reemplazaron"))
        if done["failed"]:
            notes.append(plural(done["failed"], "no se pudo exportar", "no se pudieron exportar"))
            if not done["ok"]:
                self.drop.set_level(0)
        self.say(plural(done["ok"], "video exportado", "videos exportados"), ". ".join(notes))

    def on_close(self, *_args):
        if not self.running:
            return False
        self.closing = True
        self.cancel()
        return True


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="io.github.peterolverao.Transfuse", flags=Gio.ApplicationFlags.HANDLES_OPEN)

    def do_startup(self):
        Gtk.Application.do_startup(self)
        Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", True)
        style = Gtk.CssProvider()
        style.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        Gtk.Window.set_default_icon_from_file(str(ROOT / "ui" / "transfuse.svg"))

    def do_activate(self):
        window = self.get_active_window() or Window(self)
        window.show_all()
        window.present()

    def do_open(self, files, _count, _hint):
        self.do_activate()
        self.get_active_window().add_paths([f.get_path() for f in files if f.get_path()])


if __name__ == "__main__":
    sys.exit(App().run(sys.argv))
