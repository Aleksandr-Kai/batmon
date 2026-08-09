from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from .window import BatmonWindow


class BatmonApp(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(application_id="dev.batmon.Batmon")

    def do_activate(self) -> None:
        window = self.props.active_window or BatmonWindow(self)
        window.present()


def main() -> int:
    return BatmonApp().run(None)
