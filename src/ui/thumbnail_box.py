"""
Thumbnail background widget: loads an image URL/path and displays it
as a blurred or regular background using a GtkPicture inside an Overlay.
"""

import gi
import os
import threading
import urllib.request
from pathlib import Path

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, GdkPixbuf, GLib, Gdk


class ThumbnailBox(Gtk.Overlay):
    """
    An overlay widget that shows a thumbnail as the background.
    Children can be added via add_overlay() and will appear on top.
    """

    def __init__(self, url=None, local_path=None, width=-1, height=160, blur=False):
        super().__init__()
        self._url = url
        self._local_path = local_path
        self._blur = blur
        self._width = width
        self._height = height

        self.set_size_request(width, height)

        # Background picture
        self._picture = Gtk.Picture()
        self._picture.set_content_fit(Gtk.ContentFit.COVER)
        self._picture.set_size_request(width, height)
        self._picture.add_css_class("thumb-bg")

        # Dark fallback
        self._fallback = Gtk.Box()
        self._fallback.set_size_request(width, height)
        self._fallback.add_css_class("thumb-fallback")

        css = Gtk.CssProvider()
        css.load_from_data(b"""
            .thumb-fallback {
                background: linear-gradient(135deg, #1a2030 0%, #0d1117 100%);
            }
            .thumb-bg {
                opacity: 1;
            }
        """)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        self.set_child(self._fallback)
        self.add_overlay(self._picture)

        if local_path and Path(local_path).exists():
            self._load_from_file(local_path)
        elif url:
            self._load_from_url(url)

    def _load_from_file(self, path):
        try:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file(path)
            texture = Gdk.Texture.new_for_pixbuf(pixbuf)
            self._picture.set_paintable(texture)
        except Exception:
            pass

    def _load_from_url(self, url):
        def _fetch():
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=10) as r:
                    data = r.read()
                GLib.idle_add(self._set_from_bytes, data)
            except Exception:
                pass

        threading.Thread(target=_fetch, daemon=True).start()

    def _set_from_bytes(self, data):
        try:
            from gi.repository import Gio
            stream = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(data))
            pixbuf = GdkPixbuf.Pixbuf.new_from_stream(stream)
            texture = Gdk.Texture.new_for_pixbuf(pixbuf)
            self._picture.set_paintable(texture)
        except Exception:
            pass
        return False
