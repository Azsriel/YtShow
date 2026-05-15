"""
Shows view – grid of show cards with thumbnail backgrounds.
"""

import gi
import re

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Gtk, Adw, GLib
from .thumbnail_box import ThumbnailBox
from .add_show_dialog import AddShowDialog


class ShowsView(Gtk.Box):
    def __init__(self, db, nav, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.db = db
        self.nav = nav
        self.window = window
        self._build()
        self.refresh()

    def _build(self):
        # ── Header ───────────────────────────────────
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        header.add_css_class("top-bar")
        header.set_margin_bottom(0)

        title = Gtk.Label(label="YTSHOW")
        title.add_css_class("app-title")
        title.set_halign(Gtk.Align.START)
        title.set_hexpand(True)

        add_btn = Gtk.Button(label="＋ Add Show")
        add_btn.add_css_class("btn-primary")
        add_btn.connect("clicked", self._on_add_show)

        header.append(title)
        header.append(add_btn)
        self.append(header)

        # ── Scrollable Grid ───────────────────────────
        scroll = Gtk.ScrolledWindow()
        scroll.set_vexpand(True)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        self.flow = Gtk.FlowBox()
        self.flow.set_valign(Gtk.Align.START)
        self.flow.set_max_children_per_line(4)
        self.flow.set_min_children_per_line(1)
        self.flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self.flow.set_row_spacing(0)
        self.flow.set_column_spacing(0)
        self.flow.set_margin_start(16)
        self.flow.set_margin_end(16)
        self.flow.set_margin_top(24)
        self.flow.set_margin_bottom(24)
        self.flow.set_homogeneous(True)

        scroll.set_child(self.flow)
        self.append(scroll)

        # ── Empty state ───────────────────────────────
        self.empty_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.empty_box.set_valign(Gtk.Align.CENTER)
        self.empty_box.set_halign(Gtk.Align.CENTER)
        self.empty_box.set_vexpand(True)

        empty_icon = Gtk.Label(label="📺")
        empty_icon.set_css_classes(["app-title"])

        empty_label = Gtk.Label(label="No shows yet")
        empty_label.add_css_class("section-title")

        empty_sub = Gtk.Label(label="Add a YouTube playlist to get started")
        empty_sub.add_css_class("section-subtitle")

        self.empty_box.append(empty_icon)
        self.empty_box.append(empty_label)
        self.empty_box.append(empty_sub)
        self.append(self.empty_box)

    def refresh(self):
        # Clear existing
        while True:
            child = self.flow.get_first_child()
            if child is None:
                break
            self.flow.remove(child)

        shows = self.db.get_shows()

        if shows:
            self.empty_box.set_visible(False)
            for show in shows:
                card = self._make_show_card(show)
                self.flow.append(card)
        else:
            self.empty_box.set_visible(True)

    def _make_show_card(self, show):
        # Note: FlowBox auto-wraps children in FlowBoxChild
        # We size the card directly
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        card.add_css_class("show-card")
        card.set_size_request(280, -1)
        card.set_margin_start(8)
        card.set_margin_end(8)
        card.set_margin_top(8)
        card.set_margin_bottom(8)

        # Thumbnail background
        thumb = ThumbnailBox(
            url=show["thumbnail"],
            height=170,
        )

        # Gradient overlay with text
        overlay_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        overlay_box.add_css_class("show-card-overlay")
        overlay_box.set_valign(Gtk.Align.END)

        from gi.repository import Pango
        title_lbl = Gtk.Label(label=show["title"])
        title_lbl.add_css_class("show-card-title")
        title_lbl.set_halign(Gtk.Align.START)
        title_lbl.set_wrap(True)
        title_lbl.set_max_width_chars(28)
        title_lbl.set_lines(2)
        title_lbl.set_ellipsize(Pango.EllipsizeMode.END)

        channel_lbl = Gtk.Label(label=show["channel"] or "")
        channel_lbl.add_css_class("show-card-channel")
        channel_lbl.set_halign(Gtk.Align.START)

        count = show["episode_count"]
        count_lbl = Gtk.Label(label=f"{count} EPISODES" if count else "LOADING...")
        count_lbl.add_css_class("show-card-count")
        count_lbl.set_halign(Gtk.Align.START)

        overlay_box.append(title_lbl)
        overlay_box.append(channel_lbl)
        overlay_box.append(count_lbl)
        thumb.add_overlay(overlay_box)

        card.append(thumb)

        # Action buttons row
        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_row.set_margin_start(12)
        btn_row.set_margin_end(12)
        btn_row.set_margin_top(10)
        btn_row.set_margin_bottom(10)

        open_btn = Gtk.Button(label="Browse Episodes")
        open_btn.add_css_class("btn-primary")
        open_btn.set_hexpand(True)
        show_id = show["id"]
        open_btn.connect("clicked", lambda b, s=show: self.window.open_episodes(s))

        del_btn = Gtk.Button(label="✕")
        del_btn.add_css_class("btn-danger")
        del_btn.connect("clicked", lambda b, sid=show_id: self._delete_show(sid))

        btn_row.append(open_btn)
        btn_row.append(del_btn)
        card.append(btn_row)

        return card

    def _on_add_show(self, btn):
        dialog = AddShowDialog(parent=self.window, db=self.db, on_added=self.refresh)
        dialog.present()

    def _delete_show(self, show_id):
        self.db.delete_show(show_id)
        self.refresh()
