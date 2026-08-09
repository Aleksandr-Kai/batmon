"""UPower D-Bus client.

Talks to upowerd over the system bus. Deliberately thin: UPower already
computes percentage, state and time-to-empty/full, so we just read its
properties instead of re-deriving them from /sys.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

UPOWER_BUS_NAME = "org.freedesktop.UPower"
UPOWER_ROOT_PATH = "/org/freedesktop/UPower"
UPOWER_IFACE = "org.freedesktop.UPower"
DISPLAY_DEVICE_PATH = "/org/freedesktop/UPower/devices/DisplayDevice"
DEVICE_IFACE = "org.freedesktop.UPower.Device"

# org.freedesktop.UPower.Device State enum
STATE_UNKNOWN = 0
STATE_CHARGING = 1
STATE_DISCHARGING = 2
STATE_EMPTY = 3
STATE_FULLY_CHARGED = 4
STATE_PENDING_CHARGE = 5
STATE_PENDING_DISCHARGE = 6


@dataclass(frozen=True)
class Sample:
    ts: int
    percentage: float
    state: int
    time_to_empty: int
    time_to_full: int


@dataclass(frozen=True)
class Health:
    cycle_count: int
    capacity_pct: float  # UPower's own "as-new" health metric, 100 = no wear
    energy_full: float
    energy_full_design: float


class UPowerClient:
    def __init__(self) -> None:
        self._proxy = Gio.DBusProxy.new_for_bus_sync(
            Gio.BusType.SYSTEM,
            Gio.DBusProxyFlags.NONE,
            None,
            UPOWER_BUS_NAME,
            DISPLAY_DEVICE_PATH,
            DEVICE_IFACE,
            None,
        )
        self._battery_proxy = self._connect_battery_proxy()

    def _connect_battery_proxy(self) -> Gio.DBusProxy | None:
        """DisplayDevice is a synthetic aggregate and doesn't expose
        ChargeCycles/Capacity (confirmed: both come back as 0 there) -- those
        only live on the real battery device, so find and proxy it directly.
        """
        try:
            root = Gio.DBusProxy.new_for_bus_sync(
                Gio.BusType.SYSTEM, Gio.DBusProxyFlags.NONE, None,
                UPOWER_BUS_NAME, UPOWER_ROOT_PATH, UPOWER_IFACE, None,
            )
            result = root.call_sync(
                "EnumerateDevices", None, Gio.DBusCallFlags.NONE, 2000, None
            )
            (paths,) = result.unpack()
            battery_path = next((p for p in paths if "/battery_" in p), None)
            if battery_path is None:
                return None
            return Gio.DBusProxy.new_for_bus_sync(
                Gio.BusType.SYSTEM, Gio.DBusProxyFlags.NONE, None,
                UPOWER_BUS_NAME, battery_path, DEVICE_IFACE, None,
            )
        except GLib.Error:
            return None

    def connect_changed(self, callback) -> None:
        """Fire callback(*) whenever upowerd pushes a PropertiesChanged signal.

        Gio.DBusProxy already subscribes to PropertiesChanged for the
        interface it proxies, so this reacts immediately (no polling delay)
        to events like unplugging the charger.
        """
        self._proxy.connect(
            "g-properties-changed", lambda *_args: callback()
        )

    def poll(self) -> Sample:
        return Sample(
            ts=int(time.time()),
            percentage=self._proxy.get_cached_property("Percentage").unpack(),
            state=self._proxy.get_cached_property("State").unpack(),
            time_to_empty=self._proxy.get_cached_property("TimeToEmpty").unpack(),
            time_to_full=self._proxy.get_cached_property("TimeToFull").unpack(),
        )

    def poll_health(self) -> Health | None:
        if self._battery_proxy is None:
            return None
        return Health(
            cycle_count=self._battery_proxy.get_cached_property("ChargeCycles").unpack(),
            capacity_pct=self._battery_proxy.get_cached_property("Capacity").unpack(),
            energy_full=self._battery_proxy.get_cached_property("EnergyFull").unpack(),
            energy_full_design=self._battery_proxy.get_cached_property(
                "EnergyFullDesign"
            ).unpack(),
        )

    def seed_history(self, timespan_s: int, resolution: int = 10) -> list[Sample]:
        """Best-effort backfill from upowerd's own (short, RAM-only) buffer.

        resolution must never be 0 -- upowerd 0.99.17 divides by it and
        crashes with SIGFPE (confirmed on this machine).
        """
        assert resolution > 0, "resolution=0 crashes upowerd (SIGFPE)"
        try:
            result = self._proxy.call_sync(
                "GetHistory",
                GLib.Variant("(suu)", ("charge", timespan_s, resolution)),
                Gio.DBusCallFlags.NONE,
                2000,
                None,
            )
        except GLib.Error:
            return []

        (points,) = result.unpack()
        return [
            Sample(ts=int(ts), percentage=float(pct), state=int(state),
                   time_to_empty=0, time_to_full=0)
            for ts, pct, state in points
            if ts > 0
        ]
