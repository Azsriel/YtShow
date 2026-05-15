"""
Main application window with animated navigation stack.
"""

import gi
import os

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Gtk, Adw, Gdk, GLib
from pathlib import Path

from .shows_view import ShowsView
from .episodes_view import EpisodesView
from .player_view import PlayerView


CSS_PATH = Path(__file__).parent.parent / "assets" / "style.css"


def load_css():
    provider = Gtk.CssProvider()
    if CSS_PATH.exists():
        provider.load_from_path(str(CSS_PATH))
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(),
        provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
    )


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, db, **kwargs):
        super().__init__(**kwargs)
        self.db = db
        self.set_title("YTShow")
        self.set_default_size(1280, 780)
        self.add_css_class("main-window")

        load_css()
        self._build_ui()

    def _build_ui(self):
        # Navigation view for animated page transitions
        self.nav = Adw.NavigationView()
        self.nav.set_pop_on_escape(True)

        # Shows page (home)
        self.shows_view = ShowsView(db=self.db, nav=self.nav, window=self)
        shows_page = Adw.NavigationPage(title="YTShow", tag="shows")
        shows_page.set_child(self.shows_view)
        self.nav.add(shows_page)

        self.set_content(self.nav)

    def open_episodes(self, show_row):
        episodes_view = EpisodesView(db=self.db, show=show_row, nav=self.nav, window=self)
        page = Adw.NavigationPage(title=show_row["title"], tag=f"episodes_{show_row['id']}")
        page.set_child(episodes_view)
        self.nav.push(page)

    def open_player(self, episode_row, show_row):
        player_view = PlayerView(db=self.db, episode=episode_row, show=show_row, window=self)
        page = Adw.NavigationPage(title=episode_row["title"], tag=f"player_{episode_row['id']}")
        page.set_child(player_view)
        self.nav.push(page)

    def pop_to_shows(self):
        self.nav.pop_to_tag("shows")
