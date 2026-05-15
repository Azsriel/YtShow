"""
Dialog for adding a new YouTube playlist/show.
"""

import gi
import re

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Gtk, Adw, GLib
from ..core.youtube import fetch_playlist_info
from ..core.database import Database


def _extract_playlist_id(text):
    """Extract playlist ID from a URL or return the text as-is."""
    text = text.strip()
    # Try URL patterns
    patterns = [
        r"[?&]list=([A-Za-z0-9_-]+)",
        r"playlist\?list=([A-Za-z0-9_-]+)",
    ]
    for p in patterns:
        m = re.search(p, text)
        if m:
            return m.group(1)
    # Might be a raw playlist ID
    if re.match(r"^[A-Za-z0-9_-]{10,}$", text):
        return text
    return None


class AddShowDialog(Adw.Dialog):
    def __init__(self, parent, db: Database, on_added):
        super().__init__()
        self.parent_win = parent
        self.db = db
        self.on_added = on_added

        self.set_title("Add Show")
        self.set_content_width(480)
        self.set_content_height(320)

        self._build()

    def _build(self):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        outer.set_margin_top(32)
        outer.set_margin_bottom(32)
        outer.set_margin_start(32)
        outer.set_margin_end(32)

        title = Gtk.Label(label="Add a Show")
        title.add_css_class("add-dialog-title")
        title.set_halign(Gtk.Align.START)
        title.set_margin_bottom(8)

        subtitle = Gtk.Label(label="Paste a YouTube playlist URL or playlist ID")
        subtitle.add_css_class("section-subtitle")
        subtitle.set_halign(Gtk.Align.START)
        subtitle.set_margin_bottom(24)

        self.entry = Gtk.Entry()
        self.entry.add_css_class("url-entry")
        self.entry.set_placeholder_text("https://youtube.com/playlist?list=PL...")
        self.entry.connect("activate", self._on_fetch)
        self.entry.set_margin_bottom(12)

        self.status_lbl = Gtk.Label(label="")
        self.status_lbl.add_css_class("loading-label")
        self.status_lbl.set_halign(Gtk.Align.START)
        self.status_lbl.set_margin_bottom(20)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        btn_row.set_halign(Gtk.Align.END)

        cancel_btn = Gtk.Button(label="Cancel")
        cancel_btn.add_css_class("btn-secondary")
        cancel_btn.connect("clicked", lambda b: self.close())

        self.add_btn = Gtk.Button(label="Fetch & Add")
        self.add_btn.add_css_class("btn-primary")
        self.add_btn.connect("clicked", self._on_fetch)

        btn_row.append(cancel_btn)
        btn_row.append(self.add_btn)

        outer.append(title)
        outer.append(subtitle)
        outer.append(self.entry)
        outer.append(self.status_lbl)
        outer.append(btn_row)

        self.set_child(outer)
        self.present(self.parent_win)

    def _on_fetch(self, *_):
        text = self.entry.get_text().strip()
        pid = _extract_playlist_id(text)
        if not pid:
            self.status_lbl.set_text("⚠ Could not find a playlist ID in that URL.")
            return

        self.add_btn.set_sensitive(False)
        self.status_lbl.set_text("⏳ Fetching playlist info…")

        fetch_playlist_info(
            pid,
            on_done=lambda info: GLib.idle_add(self._on_fetched, info, pid),
            on_error=lambda e: GLib.idle_add(self._on_fetch_error, e),
        )

    def _on_fetched(self, info, pid):
        title = info.get("title", "Unknown Playlist")
        channel = info.get("uploader") or info.get("channel") or ""
        description = info.get("description") or ""
        entries = info.get("entries") or []

        # Best thumbnail
        thumbs = info.get("thumbnails") or []
        thumbnail = ""
        if thumbs:
            thumbnail = thumbs[-1].get("url", "")
        if not thumbnail and entries:
            first = entries[0]
            t = first.get("thumbnails") or []
            if t:
                thumbnail = t[-1].get("url", "")

        show_id = self.db.add_show(pid, title, channel, description, thumbnail)

        # Save episodes
        for pos, entry in enumerate(entries):
            vid = entry.get("id") or entry.get("url", "").split("v=")[-1]
            if not vid:
                continue
            etitle = entry.get("title") or "Episode"
            edesc = entry.get("description") or ""
            ethumbs = entry.get("thumbnails") or []
            ethumb = ethumbs[-1].get("url", "") if ethumbs else ""
            if not ethumb:
                ethumb = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
            duration = entry.get("duration") or 0
            self.db.upsert_episode(show_id, vid, etitle, edesc, ethumb, duration, pos)

        self.db.update_show_count(show_id, len(entries))

        self.on_added()
        self.close()
        return False

    def _on_fetch_error(self, error):
        self.status_lbl.set_text(f"⚠ Error: {error}")
        self.add_btn.set_sensitive(True)
        return False
