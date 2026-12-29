"""Battery charge chart: solid history line + dashed projection.

Renders manually with Cairo on a plain GtkDrawingArea -- no charting library
needed for something this small, and it keeps the app's only runtime
dependency GTK4 itself.
"""

from __future__ import annotations

import math
import time

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from .upower import Sample
from .util import GAP_THRESHOLD_S

LINE_COLOR = (0.35, 0.75, 0.45)
GRID_COLOR = (1.0, 1.0, 1.0, 0.12)
BG_COLOR = (0.12, 0.12, 0.14)
TEXT_COLOR = (1.0, 1.0, 1.0, 0.55)
MARGIN_LEFT = 40
MARGIN_RIGHT = 12
MARGIN_TOP = 12
MARGIN_BOTTOM = 28
# A connecting segment longer than GAP_THRESHOLD_S is a straight-line guess across a
# real hole in the data (no sample at all, from any source, in between) --
# not measured. Drawn gray instead of the normal line color, so it doesn't
# look like an equally-trustworthy measured slope. Dashing is reserved for
# the future projection alone, so the two different meanings (unmeasured
# stretch of the past vs. guessed future) don't share one visual language.
GAP_COLOR = (0.55, 0.55, 0.55)


class Chart(Gtk.DrawingArea):
    def __init__(self) -> None:
        super().__init__()
        self._samples: list[Sample] = []
        self._projection: tuple[int, float] | None = None
        self._show_points = False
        self.set_draw_func(self._on_draw)
        self.set_content_width(640)
        self.set_content_height(320)
        self.set_hexpand(True)
        self.set_vexpand(True)

    def update(
        self,
        samples: list[Sample],
        projection: tuple[int, float] | None,
        show_points: bool = False,
    ) -> None:
        self._samples = samples
        self._projection = projection
        self._show_points = show_points
        self.queue_draw()

    def _on_draw(self, _area: Gtk.DrawingArea, cr, width: int, height: int) -> None:
        cr.set_source_rgb(*BG_COLOR)
        cr.paint()

        if not self._samples:
            self._draw_message(cr, width, height, "Collecting data...")
            return

        plot_w = width - MARGIN_LEFT - MARGIN_RIGHT
        plot_h = height - MARGIN_TOP - MARGIN_BOTTOM
        t_start = self._samples[0].ts
        last = self._samples[-1]
        t_now = last.ts
        t_end = self._projection[0] if self._projection else t_now
        if t_end <= t_start:
            t_end = t_start + 1

        def x_for(ts: int) -> float:
            return MARGIN_LEFT + (ts - t_start) / (t_end - t_start) * plot_w

        def y_for(pct: float) -> float:
            return MARGIN_TOP + (1 - max(0.0, min(100.0, pct)) / 100.0) * plot_h

        self._draw_y_grid(cr, width, height)
        self._draw_x_axis(cr, width, height, x_for, t_start, t_now, t_end)

        cr.set_line_width(2)
        for prev_s, s in zip(self._samples, self._samples[1:]):
            is_gap = (s.ts - prev_s.ts) > GAP_THRESHOLD_S
            cr.set_source_rgb(*(GAP_COLOR if is_gap else LINE_COLOR))
            cr.move_to(x_for(prev_s.ts), y_for(prev_s.percentage))
            cr.line_to(x_for(s.ts), y_for(s.percentage))
            cr.stroke()

        if self._show_points:
            for s in self._samples:
                cr.set_source_rgb(*LINE_COLOR)
                cr.arc(x_for(s.ts), y_for(s.percentage), 2, 0, 2 * math.pi)
                cr.fill()

        if self._projection:
            proj_ts, proj_pct = self._projection
            cr.set_source_rgba(LINE_COLOR[0], LINE_COLOR[1], LINE_COLOR[2], 0.7)
            cr.set_dash([6, 4], 0)
            cr.move_to(x_for(last.ts), y_for(last.percentage))
            cr.line_to(x_for(proj_ts), y_for(proj_pct))
            cr.stroke()
            cr.set_dash([], 0)

        cr.set_source_rgb(*LINE_COLOR)
        cr.arc(x_for(last.ts), y_for(last.percentage), 3.5, 0, 2 * math.pi)
        cr.fill()

    def _draw_y_grid(self, cr, width: int, height: int) -> None:
        plot_h = height - MARGIN_TOP - MARGIN_BOTTOM
        cr.set_line_width(1)
        cr.set_font_size(11)
        for pct in (0, 25, 50, 75, 100):
            y = MARGIN_TOP + (1 - pct / 100.0) * plot_h
            cr.set_source_rgba(*GRID_COLOR)
            cr.move_to(MARGIN_LEFT, y)
            cr.line_to(width - MARGIN_RIGHT, y)
            cr.stroke()
            cr.set_source_rgba(*TEXT_COLOR)
            cr.move_to(4, y + 4)
            cr.show_text(f"{pct}%")

    def _draw_x_axis(self, cr, width: int, height: int, x_for, t_start: int, t_now: int, t_end: int) -> None:
        baseline_y = height - MARGIN_BOTTOM
        cr.set_line_width(1)
        cr.set_font_size(11)

        step = _nice_step((t_now - t_start) + (t_end - t_now))
        offsets = list(range(0, -(t_now - t_start) - 1, -step))
        offsets += list(range(step, (t_end - t_now) + 1, step))

        for offset in offsets:
            x = x_for(t_now + offset)
            is_now = offset == 0
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.3 if is_now else GRID_COLOR[3])
            cr.move_to(x, MARGIN_TOP)
            cr.line_to(x, baseline_y)
            cr.stroke()

            label = time.strftime("%H:%M", time.localtime(t_now + offset))
            extents = cr.text_extents(label)
            label_x = min(max(x - extents.width / 2, 0), width - extents.width)
            cr.set_source_rgba(*TEXT_COLOR)
            cr.move_to(label_x, baseline_y + 16)
            cr.show_text(label)


    def _draw_message(self, cr, width: int, height: int, text: str) -> None:
        cr.set_source_rgba(*TEXT_COLOR)
        cr.set_font_size(14)
        extents = cr.text_extents(text)
        cr.move_to((width - extents.width) / 2, height / 2)
        cr.show_text(text)


def _nice_step(total_span_s: int) -> int:
    steps = (60, 300, 600, 900, 1800, 3600, 2 * 3600, 3 * 3600, 6 * 3600, 12 * 3600, 24 * 3600)
    target_ticks = 6
    for step in steps:
        if total_span_s / step <= target_ticks:
            return step
    return steps[-1]
