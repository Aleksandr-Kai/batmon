from dataclasses import replace

from .upower import Sample

# Two samples further apart than this have a real hole between them: nothing
# was recorded, so whatever happened in between is unknown.
GAP_THRESHOLD_S = 600

# Centered, time-windowed (not sample-count-windowed) moving average.
SMOOTH_WINDOW_S = 150


def format_duration(seconds: int) -> str:
    seconds = max(0, seconds)
    hours, remainder = divmod(seconds, 3600)
    minutes = remainder // 60
    if hours:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"


def smooth_samples(samples: list[Sample], window_s: int = SMOOTH_WINDOW_S) -> list[Sample]:
    """Centered moving average over percentage, windowed by elapsed time
    rather than a fixed point count.

    A count-based window (e.g. "average the last 5 samples") breaks down
    when sample density varies -- this app's data mixes sparse upowerd seed
    points (minutes apart) with dense live polling (~15-30s apart), so a
    fixed-count window spans wildly different real time ranges depending on
    where it lands, and can drag the average noticeably off the true trend
    (observed: it pulled the line up-and-right by several percent instead of
    just smoothing local jitter). Windowing by elapsed time instead keeps the
    average anchored to what was actually happening physically nearby in
    time, so it only erases short-timescale jitter and stays close to the
    real trend everywhere else.
    """
    if len(samples) < 2:
        return samples
    half = window_s / 2
    n = len(samples)
    lo = hi = 0
    out = []
    for i in range(n):
        while samples[i].ts - samples[lo].ts > half:
            lo += 1
        if hi < i:
            hi = i
        while hi + 1 < n and samples[hi + 1].ts - samples[i].ts <= half:
            hi += 1
        chunk = samples[lo : hi + 1]
        avg_pct = sum(s.percentage for s in chunk) / len(chunk)
        out.append(replace(samples[i], percentage=avg_pct))
    return out
