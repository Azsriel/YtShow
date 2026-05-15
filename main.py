#!/usr/bin/env python3
"""
YTShow - YouTube Playlist Manager & Player for Linux
"""

import sys
import os
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Gtk, Adw, Gio, GLib
from src.ui.main_window import MainWindow
from src.core.database import Database


class YTShowApp(Adw.Application):
    def __init__(self):
        super().__init__(
            application_id="com.ytshow.app",
            flags=Gio.ApplicationFlags.FLAGS_NONE,
        )
        self.db = Database()
        self.connect("activate", self.on_activate)

    def on_activate(self, app):
        self.win = MainWindow(application=self, db=self.db)
        self.win.present()


def main():
    app = YTShowApp()
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
