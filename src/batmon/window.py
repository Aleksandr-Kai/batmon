from __future__ import annotations

import time

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, GLib

from .chart import Chart
from .history import History
from .settings import load_settings, save_settings
from .upower import (
    STATE_CHARGING,
    STATE_DISCHARGING,
    Sample,
    UPowerClient,
)
from .util import format_duration, smooth_samples_v1, smooth_samples_v2

SMOOTH_MODES = ("off", "v1", "v2")

POLL_INTERVAL_S = 30
SEED_TIMESPAN_S = 6 * 3600
# g-properties-changed can fire several times within a second or two as
# upowerd's raw readings jitter (observed: Percentage jumping 42% -> 49%
# 3 seconds apart, State flickering charging/discharging/charging). Recording
# every signal turns that jitter into visible staircase steps on the chart,
# so history-recording is throttled while the status label still updates
# instantly on every signal.
MIN_RECORD_INTERVAL_S = 5

STATE_LABELS = {
    0: "unknown",
    1: "charging",
    2: "discharging",
    3: "empty",
    4: "fully charged",
    5: "pending charge",
    6: "pending discharge",
}


def projection_for(sample: Sample) -> tuple[int, float] | None:
    if sample.state == STATE_DISCHARGING and sample.time_to_empty > 0:
        return (sample.ts + sample.time_to_empty, 0.0)
    if sample.state == STATE_CHARGING and sample.time_to_full > 0:
        return (sample.ts + sample.time_to_full, 100.0)
    return None


class BatmonWindow(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title="Batmon")
        self.set_default_size(680, 400)

        self._upower = UPowerClient()
        self._history = History()
        self._settings = load_settings()

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_margin_top(12)
        box.set_margin_bottom(12)
        box.set_margin_start(12)
        box.set_margin_end(12)
        self.set_child(box)

        self._status_label = Gtk.Label(xalign=0)
        self._status_label.add_css_class("title-2")
        box.append(self._status_label)

        self._health_label = Gtk.Label(xalign=0)
        self._health_label.add_css_class("dim-label")
        box.append(self._health_label)

        smooth_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._smooth_off = Gtk.CheckButton(label="Off")
        self._smooth_v1 = Gtk.CheckButton(label="Smooth v1")
        self._smooth_v1.set_group(self._smooth_off)
        self._smooth_v2 = Gtk.CheckButton(label="Smooth v2")
        self._smooth_v2.set_group(self._smooth_off)
        self._smooth_buttons = {
            "off": self._smooth_off,
            "v1": self._smooth_v1,
            "v2": self._smooth_v2,
        }
        saved_mode = self._settings.get("smoothing", "off")
        self._smooth_buttons.get(saved_mode, self._smooth_off).set_active(True)
        for mode, btn in self._smooth_buttons.items():
            btn.connect("toggled", self._on_smooth_toggled, mode)
            smooth_box.append(btn)
        box.append(smooth_box)

        self._chart = Chart()
        box.append(self._chart)

        self._last_samples: list[Sample] = []
        self._last_projection: tuple[int, float] | None = None
        self._last_record_monotonic = 0.0
        self._bootstrap_history()
        self._tick(force_record=True)
        self._update_health()
        self._upower.connect_changed(self._on_upower_changed)
        GLib.timeout_add_seconds(POLL_INTERVAL_S, self._timer_tick)

    def _bootstrap_history(self) -> None:
        seed = self._upower.seed_history(SEED_TIMESPAN_S)
        if seed:
            self._history.import_seed(seed)

    def _on_upower_changed(self) -> None:
        self._tick(force_record=False)

    def _timer_tick(self) -> bool:
        self._tick(force_record=True)
        self._update_health()
        return GLib.SOURCE_CONTINUE

    def _update_health(self) -> None:
        health = self._upower.poll_health()
        if health is None or health.cycle_count < 0:
            self._health_label.set_label("Cycles: n/a  ·  Health: n/a")
            return
        text = f"Cycles: {health.cycle_count}  ·  Health: {health.capacity_pct:.0f}%"
        if health.energy_full_design > 0:
            text += f"  ({health.energy_full:.1f}/{health.energy_full_design:.1f} Wh)"
        self._health_label.set_label(text)

    def _tick(self, force_record: bool) -> None:
        sample = self._upower.poll()
        projection = projection_for(sample)

        now = time.monotonic()
        if force_record or (now - self._last_record_monotonic) >= MIN_RECORD_INTERVAL_S:
            self._last_record_monotonic = now
            self._history.record(sample)
            self._last_samples = self._history.since_last_full_charge()
            self._last_projection = projection
            self._refresh_chart()

        self._update_status(sample, projection)

    def _discharge_session_start(self) -> int | None:
        start = None
        for s in reversed(self._last_samples):
            if s.state != STATE_DISCHARGING:
                break
            start = s.ts
        return start

    def _on_smooth_toggled(self, btn: Gtk.CheckButton, mode: str) -> None:
        if btn.get_active():
            self._settings["smoothing"] = mode
            save_settings(self._settings)
        self._refresh_chart()

    def _refresh_chart(self) -> None:
        if self._smooth_v1.get_active():
            samples = smooth_samples_v1(self._last_samples)
        elif self._smooth_v2.get_active():
            samples = smooth_samples_v2(self._last_samples)
        else:
            samples = self._last_samples
        self._chart.update(samples, self._last_projection)

    def _update_status(self, sample: Sample, projection: tuple[int, float] | None) -> None:
        status = f"{sample.percentage:.0f}%  ·  {STATE_LABELS.get(sample.state, '?')}"
        if projection:
            target = "until full" if sample.state == STATE_CHARGING else "until empty"
            remaining = (
                sample.time_to_full if sample.state == STATE_CHARGING else sample.time_to_empty
            )
            status += f"  ·  {target}: {format_duration(remaining)}"

        if sample.state == STATE_DISCHARGING:
            start = self._discharge_session_start()
            if start is not None:
                status += f"  ·  on battery: {format_duration(sample.ts - start)}"

        self._status_label.set_label(status)
