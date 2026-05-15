"""
Episodes view – grid of episode cards for a single show.
"""

import gi
import os
from pathlib import Path

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Gtk, Adw, GLib
from .thumbnail_box import ThumbnailBox
from ..core.youtube import download_video


def _fmt_duration(secs):
    if not secs:
        return ""
    secs = int(secs)
    h, m, s = secs // 3600, (secs % 3600) // 60, secs % 60
    if h:
        return f"{h}:{m:02}:{s:02}"
    return f"{m}:{s:02}"


class EpisodesView(Gtk.Box):
    def __init__(self, db, show, nav, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.db = db
        self.show = show
        self.nav = nav
        self.window = window
        self._download_rows = {}  # video_id -> progress_bar widget
        self._build()
        self._load_episodes()

    def _build(self):
        # ── Hero header with show thumbnail background ───
        hero = ThumbnailBox(url=self.show["thumbnail"], height=220)

        overlay_content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        overlay_content.set_valign(Gtk.Align.END)

        # Gradient dark overlay
        gradient_css = Gtk.CssProvider()
        gradient_css.load_from_data(b"""
            .hero-gradient {
                background: linear-gradient(0deg,
                    rgba(8,12,16,1) 0%,
                    rgba(8,12,16,0.8) 50%,
                    rgba(8,12,16,0.2) 100%);
                padding: 24px 28px 20px;
            }
        """)
        from gi.repository import Gdk
        Gdk.Display.get_default() and Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), gradient_css,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        info_box.add_css_class("hero-gradient")

        # Back + title row
        top_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        top_row.set_margin_bottom(12)

        back_btn = Gtk.Button(label="◀ Shows")
        back_btn.add_css_class("back-btn")
        back_btn.connect("clicked", lambda b: self.nav.pop())

        from gi.repository import Pango as _P
        show_title = Gtk.Label(label=self.show["title"])
        show_title.add_css_class("section-title")
        show_title.set_halign(Gtk.Align.START)
        show_title.set_hexpand(True)
        show_title.set_ellipsize(_P.EllipsizeMode.END)

        count = self.show["episode_count"]
        ep_count = Gtk.Label(label=f"{count} episodes" if count else "")
        ep_count.add_css_class("section-subtitle")
        ep_count.set_valign(Gtk.Align.END)

        top_row.append(back_btn)
        top_row.append(show_title)
        top_row.append(ep_count)

        # Download all button
        dl_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        dl_all_btn = Gtk.Button(label="⬇ Download All Episodes")
        dl_all_btn.add_css_class("btn-secondary")
        dl_all_btn.connect("clicked", self._download_all)
        dl_row.append(dl_all_btn)

        info_box.append(top_row)
        info_box.append(dl_row)
        overlay_content.append(info_box)
        hero.add_overlay(overlay_content)

        self.append(hero)

        # ── Episode grid ──────────────────────────────
        scroll = Gtk.ScrolledWindow()
        scroll.set_vexpand(True)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        self.grid = Gtk.FlowBox()
        self.grid.set_valign(Gtk.Align.START)
        self.grid.set_max_children_per_line(4)
        self.grid.set_min_children_per_line(1)
        self.grid.set_selection_mode(Gtk.SelectionMode.NONE)
        self.grid.set_homogeneous(True)
        self.grid.set_margin_start(16)
        self.grid.set_margin_end(16)
        self.grid.set_margin_top(20)
        self.grid.set_margin_bottom(24)

        scroll.set_child(self.grid)
        self.append(scroll)

        # Loading indicator
        self.loading_lbl = Gtk.Label(label="Loading episodes…")
        self.loading_lbl.add_css_class("loading-label")
        self.loading_lbl.set_margin_top(40)
        self.loading_lbl.set_margin_bottom(40)
        self.append(self.loading_lbl)

    def _load_episodes(self):
        episodes = self.db.get_episodes(self.show["id"])
        self.loading_lbl.set_visible(False)
        for ep in episodes:
            card = self._make_episode_card(ep)
            self.grid.append(card)

    def _make_episode_card(self, ep):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        card.add_css_class("episode-card")
        card.set_size_request(260, -1)
        card.set_margin_start(6)
        card.set_margin_end(6)
        card.set_margin_top(6)
        card.set_margin_bottom(6)

        # Thumbnail
        thumb_url = ep["thumbnail"] or f"https://i.ytimg.com/vi/{ep['video_id']}/hqdefault.jpg"
        local = ep["local_path"]
        thumb = ThumbnailBox(url=thumb_url, height=140)

        # Duration badge (bottom right)
        dur_overlay = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        dur_overlay.set_halign(Gtk.Align.END)
        dur_overlay.set_valign(Gtk.Align.END)
        dur_lbl = Gtk.Label(label=_fmt_duration(ep["duration"]))
        dur_lbl.add_css_class("episode-duration-badge")
        dur_overlay.append(dur_lbl)
        thumb.add_overlay(dur_overlay)

        card.append(thumb)

        # Progress bar
        if ep["watch_progress"] and ep["duration"]:
            prog_track = Gtk.Box()
            prog_track.add_css_class("episode-progress-track")
            prog_bar = Gtk.Box()
            prog_bar.add_css_class("episode-progress-bar")
            pct = min(ep["watch_progress"] / ep["duration"], 1.0)
            prog_bar.set_size_request(int(260 * pct), 3)
            prog_track.set_child_visible(True)

        # Info
        info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        info_box.add_css_class("episode-info-box")
        info_box.set_margin_start(10)
        info_box.set_margin_end(10)
        info_box.set_margin_top(8)
        info_box.set_margin_bottom(6)

        from gi.repository import Pango as _Pango
        title_lbl = Gtk.Label(label=ep["title"])
        title_lbl.add_css_class("episode-title")
        title_lbl.set_halign(Gtk.Align.START)
        title_lbl.set_wrap(True)
        title_lbl.set_lines(2)
        title_lbl.set_max_width_chars(30)
        title_lbl.set_ellipsize(_Pango.EllipsizeMode.END)

        badges = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        badges.set_margin_top(4)

        if ep["watched"]:
            w_badge = Gtk.Label(label="✓ WATCHED")
            w_badge.add_css_class("episode-watched-badge")
            badges.append(w_badge)

        if ep["local_path"] and Path(ep["local_path"]).exists():
            dl_badge = Gtk.Label(label="⬇ OFFLINE")
            dl_badge.add_css_class("download-badge")
            badges.append(dl_badge)

        info_box.append(title_lbl)
        info_box.append(badges)

        # Download progress (hidden by default)
        prog_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        prog_box.set_margin_top(4)
        prog_lbl = Gtk.Label(label="Downloading…")
        prog_lbl.add_css_class("loading-label")
        prog_lbl.set_halign(Gtk.Align.START)
        prog_lbl.set_visible(False)
        prog_bar_dl = Gtk.ProgressBar()
        prog_bar_dl.set_visible(False)
        prog_box.append(prog_lbl)
        prog_box.append(prog_bar_dl)
        info_box.append(prog_box)

        self._download_rows[ep["video_id"]] = (prog_lbl, prog_bar_dl)

        card.append(info_box)

        # Buttons
        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        btn_row.set_margin_start(10)
        btn_row.set_margin_end(10)
        btn_row.set_margin_bottom(10)

        play_btn = Gtk.Button(label="▶ Play")
        play_btn.add_css_class("btn-primary")
        play_btn.set_hexpand(True)
        ep_data = dict(ep)
        play_btn.connect("clicked", lambda b, e=ep_data: self.window.open_player(e, self.show))

        if not (ep["local_path"] and Path(str(ep["local_path"])).exists()):
            dl_btn = Gtk.Button(label="⬇")
            dl_btn.add_css_class("btn-secondary")
            vid = ep["video_id"]
            dl_btn.connect("clicked", lambda b, v=vid: self._download_episode(v))
            btn_row.append(dl_btn)

        btn_row.append(play_btn)
        card.append(btn_row)

        return card

    def _download_episode(self, video_id):
        prog_lbl, prog_bar = self._download_rows.get(video_id, (None, None))
        if prog_lbl:
            prog_lbl.set_visible(True)
            prog_bar.set_visible(True)

        out_dir = self.db.get_downloads_dir()

        def _progress(pct):
            GLib.idle_add(lambda: prog_bar.set_fraction(pct) or False)

        def _done(path):
            self.db.set_episode_downloaded(video_id, path)
            GLib.idle_add(self._reload)

        def _err(e):
            GLib.idle_add(lambda: prog_lbl.set_text(f"Error: {e}") or False)

        download_video(video_id, str(out_dir), _progress, _done, _err)

    def _download_all(self, btn):
        episodes = self.db.get_episodes(self.show["id"])
        for ep in episodes:
            if not (ep["local_path"] and Path(str(ep["local_path"])).exists()):
                self._download_episode(ep["video_id"])

    def _reload(self):
        while True:
            child = self.grid.get_first_child()
            if child is None:
                break
            self.grid.remove(child)
        self._load_episodes()
        return False
