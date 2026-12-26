"""GTK4/libadwaita UI for GamePerf."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Gtk, Adw, GLib  # noqa: E402

from gameperf.utils.logger import log_info, log_warning, log_error
from gameperf.utils.detection import detect_system, SystemInfo
from gameperf.core.constants import (
    ALL_TWEAKS,
    BUILT_IN_PRESETS,
    KERNEL_CANDIDATES,
)
from gameperf.tweaks.engine import TweakEngine
from gameperf.presets.manager import PresetManager
from gameperf.kernel.manager import KernelManager


class GamePerfWindow(Adw.ApplicationWindow):
    """Main application window."""

    def __init__(self, application: Adw.Application, dry_run: bool = False):
        log_info("Window constructor starting")
        super().__init__(application=application)
        self.set_title("GamePerf - Gaming Performance Optimiser")
        self.set_default_size(1000, 700)

        self.dry_run = dry_run
        self.engine = TweakEngine(dry_run=dry_run)
        log_info("TweakEngine created")
        self.preset_mgr = PresetManager()
        log_info("PresetManager created")
        self.kernel_mgr = KernelManager(dry_run=dry_run)
        log_info("KernelManager created")

        # Detect system
        log_info("Detecting system...")
        self.system_info: SystemInfo = detect_system()
        log_info(f"System detection done: {self.system_info}")

        self._build_ui()
        log_info("UI built")
        self._populate_detection()
        log_info("Detection populated")
        self._populate_tweaks()
        log_info("Tweaks populated")
        self._populate_presets()
        log_info("Presets populated")
        self._populate_kernel()
        log_info("Kernel populated")

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        # Build all pages
        self._build_detection_page()
        self._build_tweaks_page()
        self._build_presets_page()
        self._build_kernel_page()
        self._build_logs_page()

        # Main layout - use a NavigationView-like stack
        # We use a Box with the header bar plus a scrolled content area
        # that shows the current page
        self.content_stack = Gtk.Stack()
        self.content_stack.set_hexpand(True)
        self.content_stack.set_vexpand(True)
        self.content_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)

        # Add each page's child to the stack
        for page, name in [
            (self.detection_page, "detection"),
            (self.tweaks_page, "tweaks"),
            (self.presets_page, "presets"),
            (self.kernel_page, "kernel"),
            (self.logs_page, "logs"),
        ]:
            child = page.get_child()
            if child:
                self.content_stack.add_titled(child, name, page.get_title())

        # Simple tab buttons at top
        tab_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        tab_box.set_margin_top(6)
        tab_box.set_margin_start(6)
        tab_box.set_margin_end(6)

        tab_labels = [
            ("detection", "System Detection"),
            ("tweaks", "Tweaks"),
            ("presets", "Presets"),
            ("kernel", "Custom Kernel"),
            ("logs", "Logs"),
        ]
        for name, label in tab_labels:
            btn = Gtk.ToggleButton(label=label)
            btn.set_group(None)
            btn.connect("toggled", self._on_tab_toggled, name)
            tab_box.append(btn)
            # Store reference for active state
            setattr(self, f"tab_btn_{name}", btn)

        # Default to detection page
        self.content_stack.set_visible_child_name("detection")
        self.tab_btn_detection.set_active(True)

        # Header bar with restore-all and dry-run toggle
        header = Adw.HeaderBar()
        self.set_titlebar(header)

        # Dry-run toggle
        self.dry_run_switch = Gtk.Switch()
        self.dry_run_switch.set_active(self.dry_run)
        self.dry_run_switch.connect("notify::active", self._on_dry_run_toggled)
        dry_run_label = Gtk.Label(label="Dry-run")
        dry_run_label.set_tooltip_text("Preview commands without executing them")

        header.pack_start(dry_run_label)
        header.pack_start(self.dry_run_switch)

        # Restore all button
        self.restore_btn = Gtk.Button(label="Restore All")
        self.restore_btn.add_css_class("destructive-action")
        self.restore_btn.set_tooltip_text("Restore all applied tweaks to original values")
        self.restore_btn.connect("clicked", self._on_restore_all)
        header.pack_end(self.restore_btn)

        # Main layout: tabs + content
        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        main_box.append(tab_box)
        main_box.append(self.content_stack)

        self.set_content(main_box)

    def _on_tab_toggled(self, button, name) -> None:
        if button.get_active():
            self.content_stack.set_visible_child_name(name)
        # Deactivate other buttons
        for n in ["detection", "tweaks", "presets", "kernel", "logs"]:
            if n != name:
                btn = getattr(self, f"tab_btn_{n}", None)
                if btn:
                    btn.set_active(False)

    def _build_detection_page(self) -> None:
        page = Adw.NavigationPage()
        page.set_title("System Detection")

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_margin_top(24)
        box.set_margin_bottom(24)
        box.set_margin_start(24)
        box.set_margin_end(24)
        box.set_spacing(12)

        title = Gtk.Label()
        title.set_markup("<span size='x-large' weight='bold'>System Detection</span>")
        title.set_halign(Gtk.Align.START)
        box.append(title)

        self.detection_info = Gtk.Label()
        self.detection_info.set_halign(Gtk.Align.START)
        self.detection_info.set_wrap(True)
        box.append(self.detection_info)

        # Recommendation
        self.rec_label = Gtk.Label()
        self.rec_label.set_halign(Gtk.Align.START)
        self.rec_label.set_wrap(True)
        box.append(self.rec_label)

        page.set_child(box)
        self.detection_page = page

    def _build_tweaks_page(self) -> None:
        page = Adw.NavigationPage()
        page.set_title("Tweaks")

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_hexpand(True)
        scrolled.set_vexpand(True)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_margin_top(24)
        box.set_margin_bottom(24)
        box.set_margin_start(24)
        box.set_margin_end(24)
        box.set_spacing(12)

        title = Gtk.Label()
        title.set_markup("<span size='x-large' weight='bold'>Tweaks</span>")
        title.set_halign(Gtk.Align.START)
        box.append(title)

        intro = Gtk.Label()
        intro.set_markup(
            "Select tweaks to apply. Each tweak is previewed before execution "
            "and is reversible. Tweaks are temporary by default."
        )
        intro.set_halign(Gtk.Align.START)
        intro.set_wrap(True)
        box.append(intro)

        self.tweaks_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.tweaks_list.set_spacing(8)
        box.append(self.tweaks_list)

        scrolled.set_child(box)
        page.set_child(scrolled)
        self.tweaks_page = page

    def _build_presets_page(self) -> None:
        page = Adw.NavigationPage()
        page.set_title("Presets")

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_hexpand(True)
        scrolled.set_vexpand(True)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_margin_top(24)
        box.set_margin_bottom(24)
        box.set_margin_start(24)
        box.set_margin_end(24)
        box.set_spacing(12)

        title = Gtk.Label()
        title.set_markup("<span size='x-large' weight='bold'>Presets</span>")
        title.set_halign(Gtk.Align.START)
        box.append(title)

        intro = Gtk.Label()
        intro.set_markup(
            "Apply a preset of tweaks matched to your device. "
            "Custom presets can be created, duplicated, edited, deleted, "
            "imported and exported."
        )
        intro.set_halign(Gtk.Align.START)
        intro.set_wrap(True)
        box.append(intro)

        self.presets_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.presets_list.set_spacing(8)
        box.append(self.presets_list)

        # Custom preset creation
        sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        box.append(sep)

        create_label = Gtk.Label()
        create_label.set_markup("<span weight='bold'>Create Custom Preset</span>")
        create_label.set_halign(Gtk.Align.START)
        box.append(create_label)

        self.new_preset_name = Gtk.Entry()
        self.new_preset_name.set_placeholder_text("Preset name")
        box.append(self.new_preset_name)

        create_btn = Gtk.Button(label="Create Empty Custom Preset")
        create_btn.connect("clicked", self._on_create_preset)
        box.append(create_btn)

        scrolled.set_child(box)
        page.set_child(scrolled)
        self.presets_page = page

    def _build_kernel_page(self) -> None:
        page = Adw.NavigationPage()
        page.set_title("Custom Kernel")

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_hexpand(True)
        scrolled.set_vexpand(True)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_margin_top(24)
        box.set_margin_bottom(24)
        box.set_margin_start(24)
        box.set_margin_end(24)
        box.set_spacing(12)

        title = Gtk.Label()
        title.set_markup("<span size='x-large' weight='bold'>Custom Kernel</span>")
        title.set_halign(Gtk.Align.START)
        box.append(title)

        warning = Gtk.Label()
        warning.set_markup(
            "<span foreground='orange'>Important:</span> The kernel manages the CPU, "
            "memory and hardware. Custom kernels may give smoother frame times but "
            "often add little average FPS. They can affect battery life, heat, fan "
            "noise, sleep/resume and Wi-Fi on laptops. <b>Off by default.</b>"
        )
        warning.set_halign(Gtk.Align.START)
        warning.set_wrap(True)
        try:
            from gi.repository import Pango as _Pango
            warning.set_wrap_mode(_Pango.WrapMode.WORD_CHAR)
        except Exception:
            pass
        box.append(warning)

        # Toggle
        toggle_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        toggle_row.set_spacing(12)
        toggle_label = Gtk.Label(label="Use custom kernel")
        toggle_label.set_halign(Gtk.Align.START)
        self.kernel_toggle = Gtk.Switch()
        self.kernel_toggle.set_active(False)
        self.kernel_toggle.connect("notify::active", self._on_kernel_toggle)
        toggle_row.append(toggle_label)
        toggle_row.append(self.kernel_toggle)
        box.append(toggle_row)

        # Kernel list
        self.kernel_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.kernel_list.set_spacing(8)
        box.append(self.kernel_list)

        # Status
        self.kernel_status = Gtk.Label()
        self.kernel_status.set_halign(Gtk.Align.START)
        self.kernel_status.set_wrap(True)
        box.append(self.kernel_status)

        scrolled.set_child(box)
        page.set_child(scrolled)
        self.kernel_page = page

    def _build_logs_page(self) -> None:
        page = Adw.NavigationPage()
        page.set_title("Logs")

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_hexpand(True)
        scrolled.set_vexpand(True)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_margin_top(24)
        box.set_margin_bottom(24)
        box.set_margin_start(24)
        box.set_margin_end(24)
        box.set_spacing(12)

        title = Gtk.Label()
        title.set_markup("<span size='x-large' weight='bold'>Change Log</span>")
        title.set_halign(Gtk.Align.START)
        box.append(title)

        self.log_view = Gtk.TextView()
        self.log_view.set_editable(False)
        self.log_view.set_monospace(True)
        self.log_view.set_hexpand(True)
        self.log_view.set_vexpand(True)

        scrolled.set_child(self.log_view)
        box.append(scrolled)

        refresh_btn = Gtk.Button(label="Refresh Logs")
        refresh_btn.connect("clicked", self._refresh_logs)
        box.append(refresh_btn)

        page.set_child(box)
        self.logs_page = page

    # ------------------------------------------------------------------
    # Population
    # ------------------------------------------------------------------
    def _populate_detection(self) -> None:
        info = self.system_info
        lines = [
            f"<b>Distribution:</b> {info.distro} {info.distro_version}",
            f"<b>Device type:</b> {info.device_type} "
            f"({'laptop' if info.is_laptop else 'not laptop'})",
            f"<b>CPU:</b> {info.cpu_model} ({info.cpu_cores} cores)",
            f"<b>GPU:</b> {info.gpu_model} ({info.gpu_vendor})",
            f"<b>GPU driver:</b> {info.gpu_driver}",
            f"<b>RAM:</b> {info.ram_gb} GB",
            f"<b>Kernel:</b> {info.kernel} {info.kernel_version}",
            f"<b>Desktop:</b> {info.desktop}",
            f"<b>Session:</b> {info.session_type}",
            f"<b>Power source:</b> {info.power_source}",
        ]
        self.detection_info.set_markup("\n".join(lines))

        # Recommendation
        rec_id = self.preset_mgr.recommend_preset(info.device_type, info.power_source)
        if rec_id:
            preset = self.preset_mgr.get_preset(rec_id)
            if preset:
                self.rec_label.set_markup(
                    f"<b>Recommended preset:</b> {preset.name} — {preset.description}\n"
                    "<i>Never applied without your explicit approval.</i>"
                )
        else:
            self.rec_label.set_text("No preset recommendation available for this device.")

    def _populate_tweaks(self) -> None:
        for child in list(self.tweaks_list):
            self.tweaks_list.remove(child)

        for tweak in ALL_TWEAKS.values():
            row = self._make_tweak_row(tweak)
            self.tweaks_list.append(row)

    def _make_tweak_row(self, tweak) -> Gtk.Box:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        row.set_spacing(12)
        row.set_margin_top(6)
        row.set_margin_bottom(6)

        # Switch
        switch = Gtk.Switch()
        switch.set_active(False)
        switch.connect("notify::active", lambda s, p: self._on_tweak_toggled(s, p, tweak))

        # Info
        info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        info_box.set_hexpand(True)

        name_label = Gtk.Label(label=tweak.name)
        name_label.set_halign(Gtk.Align.START)
        name_label.set_xalign(0)
        name_label.set_markup(f"<b>{tweak.name}</b>")

        desc_label = Gtk.Label(label=tweak.description)
        desc_label.set_halign(Gtk.Align.START)
        desc_label.set_xalign(0)
        desc_label.set_wrap(True)
        desc_label.set_markup(f"<small>{tweak.description}</small>")

        # Risk + source
        meta_label = Gtk.Label()
        meta_label.set_halign(Gtk.Align.START)
        meta_label.set_xalign(0)
        meta_label.set_wrap(True)
        meta_label.set_markup(
            f"<small><i>Risk: {tweak.risk}</i> | Source: {tweak.source or 'N/A'}</small>"
        )

        info_box.append(name_label)
        info_box.append(desc_label)
        info_box.append(meta_label)

        row.append(switch)
        row.append(info_box)

        # Store references
        row.tweak = tweak
        row.switch = switch

        return row

    def _populate_presets(self) -> None:
        for child in list(self.presets_list):
            self.presets_list.remove(child)

        for preset in self.preset_mgr.list_all_presets().values():
            row = self._make_preset_row(preset)
            self.presets_list.append(row)

    def _make_preset_row(self, preset) -> Gtk.Box:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        row.set_spacing(12)
        row.set_margin_top(6)
        row.set_margin_bottom(6)

        switch = Gtk.Switch()
        switch.set_active(False)
        switch.connect("notify::active", lambda s, p: self._on_preset_toggled(s, p, preset))

        info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        info_box.set_hexpand(True)

        name_label = Gtk.Label()
        name_label.set_halign(Gtk.Align.START)
        name_label.set_xalign(0)
        name_label.set_markup(f"<b>{preset.name}</b>")

        desc_label = Gtk.Label()
        desc_label.set_halign(Gtk.Align.START)
        desc_label.set_xalign(0)
        desc_label.set_wrap(True)
        desc_label.set_markup(f"<small>{preset.description}</small>")

        tweaks_str = ", ".join(preset.tweaks) if preset.tweaks else "none"
        meta_label = Gtk.Label()
        meta_label.set_halign(Gtk.Align.START)
        meta_label.set_xalign(0)
        meta_label.set_wrap(True)
        meta_label.set_markup(
            f"<small>Tweaks: {tweaks_str} | "
            f"FPS cap: {preset.fps_cap or 'none'} | "
            f"Upscaling: {preset.upscaling or 'none'}</small>"
        )

        info_box.append(name_label)
        info_box.append(desc_label)
        info_box.append(meta_label)

        row.append(switch)
        row.append(info_box)
        row.preset = preset
        row.switch = switch

        return row

    def _populate_kernel(self) -> None:
        for child in list(self.kernel_list):
            self.kernel_list.remove(child)

        for kid, cand in KERNEL_CANDIDATES.items():
            row = self._make_kernel_row(kid, cand)
            self.kernel_list.append(row)

    def _make_kernel_row(self, kid: str, cand) -> Gtk.Box:
        row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        row.set_spacing(6)
        row.set_margin_top(8)
        row.set_margin_bottom(8)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        header.set_spacing(12)

        switch = Gtk.Switch()
        switch.set_active(False)
        switch.connect("notify::active", lambda s, p: self._on_kernel_candidate_toggled(s, p, kid))

        name_label = Gtk.Label()
        name_label.set_halign(Gtk.Align.START)
        name_label.set_xalign(0)
        name_label.set_markup(f"<b>{cand.name}</b>")

        rating_label = Gtk.Label()
        rating_label.set_halign(Gtk.Align.END)
        rating_label.set_hexpand(False)
        rating = self._rating_for_device(cand)
        rating_label.set_markup(
            f"<small>Rating: <b>{rating}</b></small>"
        )

        header.append(switch)
        header.append(name_label)
        header.append(rating_label)

        desc_label = Gtk.Label()
        desc_label.set_halign(Gtk.Align.START)
        desc_label.set_xalign(0)
        desc_label.set_wrap(True)
        desc_label.set_markup(f"<small>{cand.description}</small>")

        benefit_label = Gtk.Label()
        benefit_label.set_halign(Gtk.Align.START)
        benefit_label.set_xalign(0)
        benefit_label.set_wrap(True)
        benefit_label.set_markup(
            f"<small><b>Benefit:</b> {cand.expected_benefit}</small>"
        )

        reasons_label = Gtk.Label()
        reasons_label.set_halign(Gtk.Align.START)
        reasons_label.set_xalign(0)
        reasons_label.set_wrap(True)
        reasons_label.set_markup(
            f"<small><b>Details:</b> {cand.reasons}</small>"
        )

        row.append(header)
        row.append(desc_label)
        row.append(benefit_label)
        row.append(reasons_label)

        row.kernel_id = kid
        row.switch = switch

        return row

    def _rating_for_device(self, cand) -> str:
        """Return the appropriate rating based on detected device type."""
        dev = self.system_info.device_type
        if dev == "laptop":
            return cand.rating_laptop
        if dev == "mini_pc":
            return cand.rating_mini_pc
        return cand.rating_desktop

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------
    def _on_dry_run_toggled(self, switch, _param) -> None:
        self.dry_run = switch.get_active()
        self.engine.dry_run = self.dry_run
        self.kernel_mgr.dry_run = self.dry_run
        state = "ON" if self.dry_run else "OFF"
        log_info(f"Dry-run mode {state}")

    def _on_tweak_toggled(self, switch, _param, tweak) -> None:
        if switch.get_active():
            self._apply_tweak_with_confirm(tweak, switch)
        else:
            self.engine.restore_tweak(tweak)

    def _apply_tweak_with_confirm(self, tweak, switch) -> None:
        """Preview the tweak, then apply if user confirms."""
        preview = self.engine.preview_tweak(tweak)
        dialog = Adw.MessageDialog()
        dialog.set_heading(f"Apply tweak: {tweak.name}")
        dialog.set_body(preview)
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("apply", "Apply")
        dialog.set_default_response("apply")
        dialog.set_close_response("cancel")
        dialog.set_transient_for(self)
        dialog.present()

        # Capture switch so we can revert on cancel
        dialog.connect("response", self._on_tweak_confirm_dialog, tweak, switch)

    def _on_tweak_confirm_dialog(self, dialog, response, tweak, switch) -> None:
        if response == "apply":
            self.engine.apply_tweak(tweak)
        else:
            # User cancelled - revert switch to off
            switch.set_active(False)
        dialog.destroy()

    def _on_preset_toggled(self, switch, _param, preset) -> None:
        if switch.get_active():
            self._apply_preset_with_confirm(preset, switch)
        else:
            # Restore tweaks in this preset
            for tid in preset.tweaks:
                tweak = ALL_TWEAKS.get(tid)
                if tweak:
                    self.engine.restore_tweak(tweak)

    def _apply_preset_with_confirm(self, preset, switch) -> None:
        preview = self.engine.preview_tweak_ids(list(preset.tweaks))
        extra = (
            f"\nPreset: {preset.name}\n"
            f"Device: {preset.device_type} | Power: {preset.power_source}\n"
            f"FPS cap: {preset.fps_cap or 'none'} | Upscaling: {preset.upscaling or 'none'}\n"
            f"Kernel: {preset.kernel or 'none (presets never switch kernels)'}"
        )
        dialog = Adw.MessageDialog()
        dialog.set_heading(f"Apply preset: {preset.name}")
        dialog.set_body(preview + extra)
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("apply", "Apply")
        dialog.set_default_response("apply")
        dialog.set_close_response("cancel")
        dialog.set_transient_for(self)
        dialog.present()
        dialog.connect("response", self._on_preset_confirm_dialog, preset, switch)

    def _on_preset_confirm_dialog(self, dialog, response, preset, switch) -> None:
        if response == "apply":
            self.engine.apply_preset_tweaks(list(preset.tweaks))
        else:
            # User cancelled - revert switch to off
            switch.set_active(False)
        dialog.destroy()

    def _on_kernel_toggle(self, switch, _param) -> None:
        enabled = switch.get_active()
        self.kernel_mgr.set_enabled(enabled)
        if not enabled:
            self.kernel_status.set_text("Custom kernel is OFF. Stock kernel will be used.")

    def _on_kernel_candidate_toggled(self, switch, _param, kid: str) -> None:
        if not self.kernel_mgr.is_enabled():
            switch.set_active(False)
            dialog = Adw.MessageDialog()
            dialog.set_heading("Custom kernel is disabled")
            dialog.set_body(
                "Enable the 'Use custom kernel' toggle first. "
                "Kernel changes require a reboot and are never automatic."
            )
            dialog.add_response("ok", "OK")
            dialog.set_default_response("ok")
            dialog.set_close_response("ok")
            dialog.set_transient_for(self)
            dialog.present()
            return

        if switch.get_active():
            self._install_kernel_with_confirm(kid)
        else:
            self.kernel_mgr.switch_to_stock()
            self._update_kernel_status()

    def _install_kernel_with_confirm(self, kid: str) -> None:
        cand = KERNEL_CANDIDATES.get(kid)
        if not cand:
            return
        checks = self.kernel_mgr.run_pre_install_checks()
        check_text = "\n".join(
            f"• {name}: {'PASS' if ok else 'WARNING'} — {msg}"
            for name, ok, msg in checks
        )
        body = (
            f"Install {cand.name}?\n\n"
            f"{cand.description}\n\n"
            f"Expected benefit: {cand.expected_benefit}\n\n"
            f"Pre-install checks:\n{check_text}\n\n"
            "<b>A reboot is required to use the new kernel.</b>\n"
            "The stock kernel is kept as a bootable fallback."
        )
        dialog = Adw.MessageDialog()
        dialog.set_heading(f"Install Custom Kernel: {cand.name}")
        dialog.set_body(body)
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("install", "Install")
        dialog.set_default_response("install")
        dialog.set_close_response("cancel")
        dialog.set_transient_for(self)
        dialog.present()
        dialog.connect("response", self._on_kernel_install_dialog, kid)

    def _on_kernel_install_dialog(self, dialog, response, kid: str) -> None:
        if response == "install":
            result = self.kernel_mgr.install_kernel(kid, confirm_reboot=True)
            self.kernel_status.set_text(result.message)
            log_info(f"Kernel install result: {result.message}")
        dialog.destroy()

    def _on_create_preset(self, _btn) -> None:
        name = self.new_preset_name.get_text().strip()
        if not name:
            log_warning("Preset name required")
            return
        preset_id = name.lower().replace(" ", "_")
        from gameperf.core.constants import Preset
        preset = Preset(
            id=preset_id,
            name=name,
            description="Custom preset",
            device_type=self.system_info.device_type,
            power_source=self.system_info.power_source,
            tweaks=[],
            kernel=None,
            fps_cap=None,
            upscaling=None,
        )
        if self.preset_mgr.create_custom_preset(preset):
            self.new_preset_name.set_text("")
            self._populate_presets()
            log_info(f"Created custom preset {preset_id}")

    def _on_restore_all(self, _btn) -> None:
        dialog = Adw.MessageDialog()
        dialog.set_heading("Restore All Tweaks")
        dialog.set_body(
            "This will restore all applied tweaks to their original values. "
            "This action cannot be undone (you'll need to re-apply tweaks)."
        )
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("restore", "Restore All")
        dialog.set_default_response("restore")
        dialog.set_close_response("cancel")
        dialog.set_transient_for(self)
        dialog.present()
        dialog.connect("response", self._on_restore_all_dialog)

    def _on_restore_all_dialog(self, dialog, response) -> None:
        if response == "restore":
            results = self.engine.restore_all()
            log_info(f"Restore all: {len(results)} tweaks restored")
            self._refresh_toggle_states()
        dialog.destroy()

    def _refresh_toggle_states(self) -> None:
        """Reset all switches to off after restore."""
        for child in self.tweaks_list:
            if hasattr(child, "switch"):
                child.switch.set_active(False)
        for child in self.presets_list:
            if hasattr(child, "switch"):
                child.switch.set_active(False)
        for child in self.kernel_list:
            if hasattr(child, "switch"):
                child.switch.set_active(False)

    def _refresh_logs(self, _btn) -> None:
        from gameperf.core.constants import LOG_FILE
        try:
            with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as fh:
                content = fh.read()
            buffer = self.log_view.get_buffer()
            buffer.set_text(content)
            # Scroll to end
            end_iter = buffer.get_end_iter()
            self.log_view.scroll_to_iter(end_iter, 0.0, True, 0.0, 0.0, 1.0)
        except OSError:
            buffer = self.log_view.get_buffer()
            buffer.set_text("No logs yet.")

    # ------------------------------------------------------------------
    # Override to show window
    # ------------------------------------------------------------------
    def present(self) -> None:
        self._refresh_logs(None)
        super().present()
