from dataclasses import replace

from .upower import Sample

SMOOTH_WINDOW = 5
EMA_ALPHA = 0.25


def format_duration(seconds: int) -> str:
    seconds = max(0, seconds)
    hours, remainder = divmod(seconds, 3600)
    minutes = remainder // 60
    if hours:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"


def smooth_samples_v1(samples: list[Sample], window: int = SMOOTH_WINDOW) -> list[Sample]:
    """Trailing moving average over percentage -- flattens the jitter in
    upowerd's raw readings (e.g. a genuine 42% -> 49% jump within 3 seconds)
    without touching timestamps or state. Still shows the plateau-then-step
    shape of the underlying data for a narrow window.
    """
    if window <= 1 or len(samples) < 2:
        return samples
    out = []
    for i in range(len(samples)):
        chunk = samples[max(0, i - window + 1) : i + 1]
        avg_pct = sum(s.percentage for s in chunk) / len(chunk)
        out.append(replace(samples[i], percentage=avg_pct))
    return out


def smooth_samples_v2(samples: list[Sample], alpha: float = EMA_ALPHA) -> list[Sample]:
    """Exponential moving average -- a continuous recursive filter rather
    than a fixed-size window, so it doesn't reproduce the input's plateaus;
    it just curves smoothly toward each new reading.
    """
    if len(samples) < 2:
        return samples
    out = [samples[0]]
    ema = samples[0].percentage
    for s in samples[1:]:
        ema = alpha * s.percentage + (1 - alpha) * ema
        out.append(replace(s, percentage=ema))
    return out
