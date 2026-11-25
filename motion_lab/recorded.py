"""Load paired RBE580 pose logs and align positions on an overlap-only grid."""
import csv
from dataclasses import dataclass
import io
from pathlib import Path
from zipfile import ZipFile

import numpy as np

RECORDED_HZ = 100
TRIALS = {
    "unlabeled": "",
    "dynamic": "0417dynamic",
    "dynamic_physical": "0417dynamicPhysical",
    "steady": "0417STEADY",
    "steady_physical": "0417SteadyPhysical",
}


@dataclass(frozen=True)
class Trial:
    time: np.ndarray
    measured: np.ndarray
    commanded: np.ndarray
    quality: dict


def read_log(stream):
    rows = []
    for line, row in enumerate(csv.reader(stream), 1):
        if not row:
            continue
        try:
            fields = row[0].strip().rstrip(",").split(",")
            if len(row) != 1 or len(fields) != 7:
                raise ValueError
            values = [float(value) for value in fields]
            if not np.isfinite(values).all():
                raise ValueError
        except ValueError as error:
            raise ValueError(f"Invalid pose record at line {line}") from error
        rows.append(values)
    if len(rows) < 2:
        raise ValueError("Expected at least two pose records")

    samples = np.asarray(rows)
    timestamps = samples[:, 6]
    backward = int(np.count_nonzero(np.diff(timestamps) < 0))
    ordered = samples[np.argsort(timestamps, kind="stable")]
    # Retain the last recorded pose when a timestamp repeats.
    unique = np.r_[np.diff(ordered[:, 6]) > 0, True]
    return ordered[unique], backward, int(np.count_nonzero(~unique))


def load_recorded(archive, trial_name, metres_per_unit):
    if not np.isfinite(metres_per_unit) or metres_per_unit <= 0:
        raise ValueError("Set a positive metres_per_unit for the recorded logs")
    suffix = TRIALS[trial_name]
    with ZipFile(Path(archive)) as data:
        logs = {}
        quality = {}
        for name in ("measure", "setpoint"):
            member = f"RBE580_Project/Data/{name}{suffix}.csv"
            with data.open(member) as file:
                logs[name], backward, duplicates = read_log(io.TextIOWrapper(file))
            quality[f"{name}_backward"] = backward
            quality[f"{name}_duplicates"] = duplicates

    measured, commanded = logs["measure"], logs["setpoint"]
    start = max(measured[0, 6], commanded[0, 6])
    stop = min(measured[-1, 6], commanded[-1, 6])
    count = int(np.floor((stop - start) * RECORDED_HZ)) + 1
    if count < 2:
        raise ValueError("No usable timestamp overlap between measurement and command")
    grid = np.arange(count) / RECORDED_HZ

    def interpolate(samples, name):
        times = samples[:, 6] - start
        gaps = np.diff(times)
        overlapping = (times[:-1] < grid[-1]) & (times[1:] > 0)
        maximum = float(gaps[overlapping].max())
        quality[f"{name}_max_gap_s"] = maximum
        if maximum > 0.25:
            raise ValueError(f"{name} contains a {maximum:.3f} s gap; split the recording before replay")
        positions = [np.interp(grid, times, samples[:, axis]) for axis in range(3)]
        return np.asarray(positions).T * metres_per_unit

    return Trial(grid, interpolate(measured, "measure"), interpolate(commanded, "setpoint"), quality)
