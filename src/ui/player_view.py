"""
Player view – controls mpv via IPC socket.

mpv is spawned as a subprocess with --input-ipc-server.
We send JSON commands over a Unix socket to control playback.
This works reliably on both X11 and Wayland with no binding issues.
"""

import gi
import os
import json
import socket
import subprocess
import threading
import tempfile
from pathlib import Path

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Gtk, Adw, GLib, Gdk, Pango
from .thumbnail_box import ThumbnailBox
from ..core.youtube import fetch_video_stream_url


def _fmt_time(secs):
    if secs is None:
        return "0:00"
    secs = int(secs)
    h, m, s = secs // 3600, (secs % 3600) // 60, secs % 60
    if h:
        return f"{h}:{m:02}:{s:02}"
    return f"{m}:{s:02}"


class MpvIPC:
    """Thin wrapper around mpv's JSON IPC socket."""

    def __init__(self, socket_path):
        self._path = socket_path
        self._sock = None
        self._buf = b""
        self._request_id = 1
        self._lock = threading.Lock()

    def connect(self):
        import time
        for _ in range(30):          # wait up to 3s for mpv to create the socket
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(self._path)
                s.settimeout(2.0)
                self._sock = s
                return True
            except (FileNotFoundError, ConnectionRefusedError):
                time.sleep(0.1)
        return False

    def command(self, *args):
        if not self._sock:
            return None
        with self._lock:
            try:
                req = {"command": list(args), "request_id": self._request_id}
                self._request_id += 1
                self._sock.sendall((json.dumps(req) + "\n").encode())
                deadline = 0
                while deadline < 20:
                    try:
                        chunk = self._sock.recv(4096)
                        if not chunk:
                            break
                        self._buf += chunk
                        while b"\n" in self._buf:
                            line, self._buf = self._buf.split(b"\n", 1)
                            try:
                                msg = json.loads(line)
                                if "data" in msg:
                                    return msg.get("data")
                            except Exception:
                                pass
                    except socket.timeout:
                        break
                    deadline += 1
            except Exception:
                pass
        return None

    def get_property(self, prop):
        return self.command("get_property", prop)

    def set_property(self, prop, value):
        return self.command("set_property", prop, value)

    def seek(self, pos, mode="absolute"):
        return self.command("seek", pos, mode)

    def close(self):
        try:
            if self._sock:
                self._sock.close()
        except Exception:
            pass


class PlayerView(Gtk.Box):
    def __init__(self, db, episode, show, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.db = db
        self.episode = episode
        self.show = show
        self.window = window

        self._proc = None
        self._ipc = None
        self._ipc_path = os.path.join(tempfile.gettempdir(), f"ytshow_mpv_{os.getpid()}.sock")
        self._seeking = False
        self._paused = False
        self._duration = 0
        self._update_timer = None

        self._build()
        self._start_playback()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build(self):
        thumb_url = (self.episode.get("thumbnail") or
                     f"https://i.ytimg.com/vi/{self.episode['video_id']}/maxresdefault.jpg")

        hero = ThumbnailBox(url=thumb_url, height=200)
        hero_overlay = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        hero_overlay.set_valign(Gtk.Align.END)

        grad_css = Gtk.CssProvider()
        grad_css.load_from_data(b"""
            .player-hero-grad {
                background: linear-gradient(0deg,
                    rgba(8,12,16,1) 0%,
                    rgba(8,12,16,0.75) 55%,
                    rgba(8,12,16,0.1) 100%);
                padding: 20px 28px 16px;
            }
        """)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), grad_css,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        info_box.add_css_class("player-hero-grad")

        top_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        back_btn = Gtk.Button(label="◀ Episodes")
        back_btn.add_css_class("back-btn")
        back_btn.connect("clicked", self._on_back)

        ep_title = Gtk.Label(label=self.episode["title"])
        ep_title.add_css_class("player-title")
        ep_title.set_halign(Gtk.Align.START)
        ep_title.set_hexpand(True)
        ep_title.set_wrap(True)
        ep_title.set_lines(2)
        ep_title.set_ellipsize(Pango.EllipsizeMode.END)

        top_row.append(back_btn)
        top_row.append(ep_title)

        channel_lbl = Gtk.Label(label=self.show["channel"] or self.show["title"])
        channel_lbl.add_css_class("player-channel")
        channel_lbl.set_halign(Gtk.Align.START)

        info_box.append(top_row)
        info_box.append(channel_lbl)
        hero_overlay.append(info_box)
        hero.add_overlay(hero_overlay)
        self.append(hero)

        # Status / loading
        self.status_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.status_box.set_halign(Gtk.Align.CENTER)
        self.status_box.set_valign(Gtk.Align.CENTER)
        self.status_box.set_vexpand(True)
        self.status_box.set_size_request(-1, 80)

        self.spinner = Gtk.Spinner()
        self.spinner.start()
        self.spinner.set_size_request(40, 40)

        self.status_lbl = Gtk.Label(label="Starting player…")
        self.status_lbl.add_css_class("loading-label")

        self.status_box.append(self.spinner)
        self.status_box.append(self.status_lbl)
        self.append(self.status_box)

        self.controls_box = self._build_controls()
        self.append(self.controls_box)

    def _build_controls(self):
        ctrl = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        ctrl.add_css_class("player-controls")
        ctrl.set_margin_start(24)
        ctrl.set_margin_end(24)
        ctrl.set_margin_top(12)
        ctrl.set_margin_bottom(20)

        seek_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        seek_row.set_valign(Gtk.Align.CENTER)

        self.time_lbl = Gtk.Label(label="0:00")
        self.time_lbl.set_width_chars(7)
        self.time_lbl.set_css_classes(["section-subtitle"])

        self.seek_bar = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.seek_bar.add_css_class("seek-bar")
        self.seek_bar.set_hexpand(True)
        self.seek_bar.set_draw_value(False)
        self.seek_bar.connect("value-changed", self._on_seek_changed)

        seek_gesture = Gtk.GestureClick.new()
        seek_gesture.connect("pressed",  lambda *a: setattr(self, "_seeking", True))
        seek_gesture.connect("released", lambda *a: self._on_seek_release())
        self.seek_bar.add_controller(seek_gesture)

        self.dur_lbl = Gtk.Label(label="0:00")
        self.dur_lbl.set_width_chars(7)
        self.dur_lbl.set_css_classes(["section-subtitle"])

        seek_row.append(self.time_lbl)
        seek_row.append(self.seek_bar)
        seek_row.append(self.dur_lbl)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        btn_row.set_halign(Gtk.Align.CENTER)
        btn_row.set_margin_top(4)

        self.rewind_btn = Gtk.Button(label="⏪")
        self.rewind_btn.add_css_class("control-btn")
        self.rewind_btn.connect("clicked", lambda b: self._seek_relative(-10))

        self.play_btn = Gtk.Button(label="⏸")
        self.play_btn.add_css_class("play-btn")
        self.play_btn.connect("clicked", self._toggle_pause)

        self.fwd_btn = Gtk.Button(label="⏩")
        self.fwd_btn.add_css_class("control-btn")
        self.fwd_btn.connect("clicked", lambda b: self._seek_relative(30))

        vol_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        vol_box.set_margin_start(24)
        vol_lbl = Gtk.Label(label="🔊")
        vol_lbl.set_css_classes(["section-subtitle"])

        self.vol_bar = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 150, 1)
        self.vol_bar.add_css_class("volume-bar")
        self.vol_bar.set_value(100)
        self.vol_bar.set_size_request(110, -1)
        self.vol_bar.set_draw_value(False)
        self.vol_bar.connect("value-changed", self._on_volume_changed)

        vol_box.append(vol_lbl)
        vol_box.append(self.vol_bar)

        fs_btn = Gtk.Button(label="⛶")
        fs_btn.add_css_class("control-btn")
        fs_btn.set_margin_start(12)
        fs_btn.connect("clicked", self._toggle_fullscreen)

        btn_row.append(self.rewind_btn)
        btn_row.append(self.play_btn)
        btn_row.append(self.fwd_btn)
        btn_row.append(vol_box)
        btn_row.append(fs_btn)

        ctrl.append(seek_row)
        ctrl.append(btn_row)
        return ctrl

    # ── Playback ──────────────────────────────────────────────────────────────

    def _start_playback(self):
        local = self.episode.get("local_path")
        if local and Path(str(local)).exists():
            self._set_status("Opening file…")
            self._launch_mpv(str(local))
        else:
            self._set_status("Fetching stream URL…")
            fetch_video_stream_url(
                self.episode["video_id"],
                on_done=lambda url, info: GLib.idle_add(self._on_url_ready, url),
                on_error=lambda e: GLib.idle_add(self._show_error, f"yt-dlp: {e}"),
            )

    def _on_url_ready(self, url):
        self._set_status("Launching player…")
        self._launch_mpv(url)
        return False

    def _launch_mpv(self, url):
        try:
            os.unlink(self._ipc_path)
        except FileNotFoundError:
            pass

        cmd = [
            "mpv",
            f"--input-ipc-server={self._ipc_path}",
            "--no-terminal",
            "--keep-open=yes",
            "--osc=yes",
            "--volume=100",
            url,
        ]

        try:
            self._proc = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except FileNotFoundError:
            self._show_error("mpv not found — install with: sudo pacman -S mpv")
            return

        threading.Thread(target=self._connect_ipc, daemon=True).start()

    def _connect_ipc(self):
        ipc = MpvIPC(self._ipc_path)
        if ipc.connect():
            self._ipc = ipc
            GLib.idle_add(self._on_ipc_ready)
        else:
            GLib.idle_add(self._show_error, "Could not connect to mpv IPC socket")

    def _on_ipc_ready(self):
        self.spinner.stop()
        self.status_box.set_visible(False)
        self._update_timer = GLib.timeout_add(500, self._poll)
        return False

    def _poll(self):
        if not self._ipc:
            return False
        if self._proc and self._proc.poll() is not None:
            GLib.idle_add(self._show_error, "Playback ended")
            return False

        def _do_poll():
            try:
                pos    = self._ipc.get_property("time-pos")
                dur    = self._ipc.get_property("duration")
                paused = self._ipc.get_property("pause")
                return pos, dur, paused
            except Exception:
                return None, None, None

        def _apply(result):
            pos, dur, paused = result
            if dur and dur != self._duration:
                self._duration = dur
                self.dur_lbl.set_text(_fmt_time(dur))
                self.seek_bar.set_range(0, dur)
            if pos is not None and not self._seeking:
                self.time_lbl.set_text(_fmt_time(pos))
                self.seek_bar.set_value(pos)
                watched = dur and (dur - pos) < 30
                self.db.set_watch_progress(self.episode["video_id"], pos, watched=bool(watched))
            if paused is not None:
                self._paused = paused
                self.play_btn.set_label("▶" if paused else "⏸")
            return False

        threading.Thread(
            target=lambda: GLib.idle_add(_apply, _do_poll()),
            daemon=True
        ).start()
        return True

    # ── Controls ──────────────────────────────────────────────────────────────

    def _toggle_pause(self, *_):
        if self._ipc:
            threading.Thread(target=lambda: self._ipc.command("cycle", "pause"), daemon=True).start()

    def _seek_relative(self, delta):
        if self._ipc:
            threading.Thread(target=lambda: self._ipc.seek(delta, "relative"), daemon=True).start()

    def _on_seek_changed(self, scale):
        if self._seeking:
            self.time_lbl.set_text(_fmt_time(scale.get_value()))

    def _on_seek_release(self):
        val = self.seek_bar.get_value()
        self._seeking = False
        if self._ipc:
            threading.Thread(target=lambda: self._ipc.seek(val, "absolute"), daemon=True).start()

    def _on_volume_changed(self, scale):
        val = scale.get_value()
        if self._ipc:
            threading.Thread(target=lambda: self._ipc.set_property("volume", val), daemon=True).start()

    def _toggle_fullscreen(self, *_):
        if self._ipc:
            threading.Thread(target=lambda: self._ipc.command("cycle", "fullscreen"), daemon=True).start()

    # ── Cleanup ───────────────────────────────────────────────────────────────

    def _set_status(self, msg):
        self.status_lbl.set_text(msg)

    def _show_error(self, msg):
        self.spinner.stop()
        self.status_lbl.set_text(f"⚠ {msg}")
        return False

    def _cleanup(self):
        if self._update_timer:
            GLib.source_remove(self._update_timer)
            self._update_timer = None
        if self._ipc:
            threading.Thread(
                target=lambda: (self._ipc.command("quit"), self._ipc.close()),
                daemon=True
            ).start()
            self._ipc = None
        if self._proc:
            try:
                self._proc.terminate()
            except Exception:
                pass
            self._proc = None
        try:
            os.unlink(self._ipc_path)
        except FileNotFoundError:
            pass

    def _on_back(self, *_):
        self._cleanup()
        self.window.nav.pop()