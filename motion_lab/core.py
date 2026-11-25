"""Trajectory sources and causal filters. Positions are in metres."""
import math

import numpy as np

RATE_HZ = 30
OFFSETS = {"PSM1": 38, "PSM2": 57}


def load_trial(path, instrument):
    rows = np.loadtxt(path, ndmin=2, comments=None)
    if rows.shape[0] < 2 or rows.shape[1] != 76 or not np.isfinite(rows).all():
        raise ValueError("Expected at least two frames of 76 finite values each")
    start = OFFSETS[instrument]
    return rows[:, start:start + 3]


def synthetic_trial():
    time = np.arange(360) / RATE_HZ
    progress = (1 - np.cos(np.pi * np.clip((time - 2) / 3, 0, 1))) / 2
    return np.column_stack((40 * progress, 18 * progress, 7 * np.sin(np.pi * progress))) / 1000


def inject_jitter(reference, amplitude_mm, phase=0.0, rate_hz=RATE_HZ):
    time = np.arange(len(reference))[:, None] / rate_hz
    return reference + amplitude_mm / 1000 * np.sin(
        2 * np.pi * time * np.array([8, 9.5, 11]) + np.arange(3) + phase
    )


def coefficient(cutoff_hz, rate_hz=RATE_HZ):
    return -math.expm1(-2 * math.pi * cutoff_hz / rate_hz)


class MotionFilter:
    """Advance one uniformly sampled frame at a time, preserving causal state."""

    def __init__(self, rate_hz=RATE_HZ):
        self.rate_hz = rate_hz
        self.speed_alpha = coefficient(1, rate_hz)
        self.fixed_alpha = coefficient(2, rate_hz)
        self.estimate = None
        self.fixed = None
        self.adaptive = None
        self.speed_mm_s = 0.0

    def update(self, point):
        if self.estimate is None:
            self.estimate = self.fixed = self.adaptive = np.array(point, dtype=float)
        else:
            step = self.speed_alpha * (point - self.estimate)
            self.estimate = self.estimate + step
            speed = np.linalg.norm(step) * self.rate_hz * 1000
            self.speed_mm_s += self.speed_alpha * (speed - self.speed_mm_s)
            cutoff = min(9, 0.9 + 0.13 * self.speed_mm_s)
            self.fixed = self.fixed + self.fixed_alpha * (point - self.fixed)
            self.adaptive = self.adaptive + coefficient(cutoff, self.rate_hz) * (point - self.adaptive)
        return self.fixed.copy(), self.adaptive.copy()


def filter_trial(noisy, rate_hz=RATE_HZ):
    filters = MotionFilter(rate_hz)
    outputs = np.array([filters.update(point) for point in noisy])
    return {"fixed": outputs[:, 0], "adaptive": outputs[:, 1]}


def metrics(reference, signals):
    speed = np.linalg.norm(np.diff(reference, axis=0), axis=1) * RATE_HZ * 1000
    groups = {"all": np.ones_like(speed, dtype=bool), "slow": speed < 4, "moving": speed >= 4}
    for name, points in signals.items():
        error = np.linalg.norm(points[1:] - reference[1:], axis=1) * 1000
        for group, mask in groups.items():
            count = int(mask.sum())
            yield name, group, count, float(np.sqrt(np.mean(error[mask] ** 2))) if count else None
