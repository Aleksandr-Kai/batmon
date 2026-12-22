from __future__ import annotations

import datetime
import time
from pathlib import Path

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
from .util import format_duration, smooth_samples

POLL_INTERVAL_S = 30
# upowerd's own persisted history goes back well beyond a session (confirmed:
# its /var/lib/upower/history-charge-*.dat had ~21h on this machine) -- widened
# from the original 6h now that seed_history() is actually reading it (see
# upower.py), so a normal overnight gap gets backfilled instead of missed.
SEED_TIMESPAN_S = 48 * 3600
# g-properties-changed can fire several times within a second or two as
# upowerd's raw readings jitter (observed: Percentage jumping 42% -> 49%
# 3 seconds apart, State flickering charging/discharging/charging). Recording
# every signal turns that jitter into visible staircase steps on the chart,
# so history-recording is throttled while the status label still updates
# instantly on every signal.
MIN_RECORD_INTERVAL_S = 5

# Every raw poll, unthrottled and unsmoothed, straight from UPower -- for
# diagnosing data-pipeline issues (gaps, jitter, missed transitions) without
# the throttling/smoothing the main DB and chart apply.
RAW_LOG_PATH = Path.home() / ".local" / "share" / "batmon" / "raw_poll.log"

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

        toggle_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        box.append(toggle_box)

        self._smooth_check = Gtk.CheckButton(label="Smooth")
        self._smooth_check.set_active(bool(self._settings.get("smooth")))
        self._smooth_check.connect("toggled", self._on_smooth_toggled)
        toggle_box.append(self._smooth_check)

        self._points_check = Gtk.CheckButton(label="Show points")
        self._points_check.set_active(bool(self._settings.get("show_points")))
        self._points_check.connect("toggled", self._on_points_toggled)
        toggle_box.append(self._points_check)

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

    def _log_raw_poll(self, sample: Sample) -> None:
        energy_rate = self._upower.poll_energy_rate()
        when = datetime.datetime.fromtimestamp(sample.ts).strftime("%Y-%m-%d %H:%M:%S")
        line = f"{sample.ts}\t{when}\t{sample.percentage}\t{sample.state}\t{energy_rate}\n"
        RAW_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with RAW_LOG_PATH.open("a") as f:
            f.write(line)

    def _tick(self, force_record: bool) -> None:
        sample = self._upower.poll()
        self._log_raw_poll(sample)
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

    def _on_smooth_toggled(self, btn: Gtk.CheckButton) -> None:
        self._settings["smooth"] = btn.get_active()
        save_settings(self._settings)
        self._refresh_chart()

    def _on_points_toggled(self, btn: Gtk.CheckButton) -> None:
        self._settings["show_points"] = btn.get_active()
        save_settings(self._settings)
        self._refresh_chart()

    def _refresh_chart(self) -> None:
        samples = (
            smooth_samples(self._last_samples)
            if self._smooth_check.get_active()
            else self._last_samples
        )
        self._chart.update(samples, self._last_projection, self._points_check.get_active())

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
