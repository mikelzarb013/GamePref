"""GamePerf Application - Adw.Application subclass."""

from __future__ import annotations

import argparse
import sys

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")

from gi.repository import Adw, Gtk, Gio  # noqa: E402

from gameperf.ui.window import GamePerfWindow
from gameperf.utils.logger import log_info


class GamePerfApplication(Adw.Application):
    """The GamePerf application."""

    def __init__(self, dry_run: bool = False):
        super().__init__(
            application_id="com.example.GamePerf",
            flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
        )
        self.dry_run = dry_run
        log_info(f"GamePerf application starting (dry_run={dry_run})")

    def do_startup(self):
        Adw.Application.do_startup(self)

        # Quit action
        action = Gio.SimpleAction.new("quit", None)
        action.connect("activate", self._on_quit)
        self.add_action(action)

        self.set_accels_for_action("app.quit", ["<Ctrl>q"])

    def do_activate(self):
        win = GamePerfWindow(application=self, dry_run=self.dry_run)
        self.add_window(win)
        win.present()

    def _on_quit(self, action, param):
        self.quit()


def main():
    parser = argparse.ArgumentParser(description="GamePerf - Linux Gaming Performance Optimiser")
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Preview commands without executing them",
    )
    args = parser.parse_args()

    app = GamePerfApplication(dry_run=args.dry_run)
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
