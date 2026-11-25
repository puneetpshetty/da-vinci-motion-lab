"""Regenerate the benchmark, figures, and video from a single trial."""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FFMpegWriter, FuncAnimation
import numpy as np

from .core import OFFSETS, RATE_HZ, filter_trial, inject_jitter, load_trial, metrics, synthetic_trial

COLORS = dict(reference="#213547", noisy="#c47b29", fixed="#3066be", adaptive="#16826c")


def write_csv(path, header, rows):
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def plot_results(output, title, time, series):
    fig, (position, error) = plt.subplots(2, 1, figsize=(10, 6), sharex=True, layout="constrained")
    fig.suptitle(title)
    reference = series["reference"]
    for name, values in series.items():
        position.plot(time, 1000 * values[:, 0], label=name.title(), color=COLORS[name])
        if name != "reference":
            error.plot(time, 1000 * np.linalg.norm(values - reference, axis=1), color=COLORS[name])
    position.set_ylabel("X position (mm)")
    position.legend(ncols=4)
    error.set(xlabel="Time (s)", ylabel="3D error (mm)")
    for axis in (position, error):
        axis.grid(alpha=0.25)
    fig.savefig(output / "tracking.png", dpi=180)
    plt.close(fig)


def render_video(output, title, series):
    fig = plt.figure(figsize=(9.6, 5.4), layout="constrained")
    axis = fig.add_subplot(projection="3d")
    fig.suptitle(title)
    points = 1000 * np.concatenate(list(series.values()))
    low, high = points.min(axis=0), points.max(axis=0)
    padding = np.maximum((high - low) * 0.08, 0.5)
    axis.set(xlim=(low[0] - padding[0], high[0] + padding[0]),
             ylim=(low[1] - padding[1], high[1] + padding[1]),
             zlim=(low[2] - padding[2], high[2] + padding[2]),
             xlabel="X (mm)", ylabel="Y (mm)", zlabel="Z (mm)")
    lines = {name: axis.plot([], [], [], color=COLORS[name], label=name.title())[0] for name in series}
    axis.legend(loc="upper left")
    timestamp = axis.text2D(0.02, 0.74, "", transform=axis.transAxes)

    def update(frame):
        for name, values in series.items():
            lines[name].set_data_3d(*(1000 * values[:frame + 1].T))
        timestamp.set_text(f"{frame / RATE_HZ:.2f} s")

    update(points.shape[0] // len(series) - 1)
    fig.savefig(output / "trajectory.png", dpi=160)
    animation = FuncAnimation(fig, update, frames=len(series["reference"]))
    animation.save(output / "replay.mp4", writer=FFMpegWriter(
        fps=RATE_HZ, codec="libx264", extra_args=["-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    ), dpi=100)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trial", type=Path)
    parser.add_argument("--instrument", choices=OFFSETS, default="PSM1")
    parser.add_argument("--output", type=Path, default=Path("results"))
    parser.add_argument("--skip-video", action="store_true")
    args = parser.parse_args()
    reference = load_trial(args.trial, args.instrument) if args.trial else synthetic_trial()
    source = f"JIGSAWS {args.instrument} | {args.trial.name}" if args.trial else "Synthetic tool-tip replay"
    args.output.mkdir(parents=True, exist_ok=True)
    rows = []
    for amplitude in (0.0, 0.4, 0.8, 1.2, 2.0):
        for phase in (0.0, np.pi / 2, np.pi, 3 * np.pi / 2):
            noisy = inject_jitter(reference, amplitude, phase)
            signals = {"noisy": noisy, **filter_trial(noisy)}
            rows.extend((amplitude, phase, *row) for row in metrics(reference, signals))

    write_csv(args.output / "metrics.csv", ("amplitude_mm", "phase_rad", "signal", "group", "frames", "rms_mm"), rows)
    time = np.arange(len(reference)) / RATE_HZ
    noisy = inject_jitter(reference, 0.8)
    series = {"reference": reference, "noisy": noisy, **filter_trial(noisy)}
    write_csv(args.output / "trajectory.csv", ["time_s", *(
        f"{name}_{axis}_m" for name in series for axis in "xyz"
    )], zip(time, *np.hstack(list(series.values())).T))
    title = f"{source} | 0.8 mm injected jitter"
    plot_results(args.output, title, time, series)
    if not args.skip_video:
        render_video(args.output, title, series)


if __name__ == "__main__":
    main()
