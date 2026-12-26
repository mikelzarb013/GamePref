"""GamePerf Application - Adw.Application subclass."""

from __future__ import annotations

import argparse
import os
import sys

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")

from gi.repository import Adw, Gtk, Gio  # noqa: E402

from gameperf.ui.window import GamePerfWindow
from gameperf.utils.logger import log_info, log_error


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
        log_info("do_startup called")
        Adw.Application.do_startup(self)

        # Quit action
        action = Gio.SimpleAction.new("quit", None)
        action.connect("activate", self._on_quit)
        self.add_action(action)

        self.set_accels_for_action("app.quit", ["<Ctrl>q"])

    def do_activate(self):
        log_info("do_activate called")
        try:
            win = GamePerfWindow(application=self, dry_run=self.dry_run)
            log_info("Window created")
            self.add_window(win)
            log_info("Window added to application")
            win.present()
            log_info("Window presented")
        except Exception as e:
            log_error(f"Error in do_activate: {e}")
            import traceback
            log_error(traceback.format_exc())
            raise

    def _on_quit(self, action, param):
        self.quit()


def main():
    parser = argparse.ArgumentParser(description="GamePerf - Linux Gaming Performance Optimiser")
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Preview commands without executing them",
    )
    args = parser.parse_args()

    log_info(f"Environment: DISPLAY={os.environ.get('DISPLAY', 'unset')}")
    log_info(f"Environment: WAYLAND_DISPLAY={os.environ.get('WAYLAND_DISPLAY', 'unset')}")
    log_info(f"Environment: XDG_SESSION_TYPE={os.environ.get('XDG_SESSION_TYPE', 'unset')}")
    log_info(f"Environment: GDK_BACKEND={os.environ.get('GDK_BACKEND', 'unset')}")

    app = GamePerfApplication(dry_run=args.dry_run)
    log_info(f"Calling app.register()...")
    registered = app.register(None)
    log_info(f"register() returned: {registered}")
    log_info(f"Calling app.run()...")
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
