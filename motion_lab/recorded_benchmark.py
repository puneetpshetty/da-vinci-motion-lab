"""Benchmark all logged RBE580 trials and render a physical-trial excerpt."""
import argparse
from pathlib import Path

from matplotlib import pyplot as plt
from matplotlib.animation import FFMpegWriter, FuncAnimation
import numpy as np

from .core import filter_trial, inject_jitter
from .experiment import write_csv
from .recorded import RECORDED_HZ, TRIALS, load_recorded

SIGNALS = ("noisy", "fixed", "adaptive")
COLORS = ("#bf702b", "#315ed0", "#07836d")


def error_mm(estimate, reference):
    return 1000 * np.linalg.norm(estimate - reference, axis=1)


def rms(values):
    return float(np.sqrt(np.mean(values ** 2)))


def make_overview(output, rows):
    labels = [row[0].replace("_", " ") for row in rows]
    y = np.arange(len(rows))
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), layout="constrained", sharey=True)
    axes[0].barh(y, [row[3] for row in rows], color="#263d52")
    axes[0].set(title="Measured vs commanded", xlabel="Position RMSE (mm)", yticks=y, yticklabels=labels)
    axes[0].invert_yaxis()
    for index, (name, color) in enumerate(zip(SIGNALS, COLORS)):
        axes[1].barh(y + (index - 1) * 0.22, [row[5 + index] for row in rows],
                     height=0.21, label=name.title(), color=color)
    axes[1].set(title="Injected-jitter recovery", xlabel="Position RMSE (mm)")
    axes[1].legend(loc="best")
    for axis in axes:
        axis.set_axisbelow(True)
        axis.grid(axis="x", alpha=0.2)
    fig.suptitle("RBE580 recorded trials | See configuration.csv for input scale")
    fig.savefig(output / "trial-comparison.png", dpi=180)
    plt.close(fig)


def make_excerpt(output, run, signals, tracking, video):
    width = 12 * RECORDED_HZ
    motion = np.linalg.norm(np.diff(run.measured, axis=0), axis=1)
    start = int(np.argmax(np.convolve(motion, np.ones(width - 1), mode="valid")))
    selection = slice(start, start + width)
    time = run.time[selection]
    fig = plt.figure(figsize=(11, 5.4), layout="constrained")
    path = fig.add_subplot(121, projection="3d")
    error = fig.add_subplot(122)
    fig.suptitle("RBE580 dynamic physical trial | 12-second recorded excerpt")
    origin = run.measured[start]
    for label, positions, color in (
        ("Measured", run.measured, "#263d52"),
        ("Commanded", run.commanded, "#b14d70"),
        ("Adaptive + jitter experiment", signals["adaptive"], COLORS[2]),
    ):
        path.plot(*(1000 * (positions[selection] - origin).T), label=label, color=color, linewidth=1.2)
    path.set(xlabel="ΔX (mm)", ylabel="ΔY (mm)", zlabel="ΔZ (mm)")
    path.legend(fontsize=8)
    error.plot(time, tracking[selection], color="#b14d70", label="Measured vs commanded")
    for label, color in zip(SIGNALS, COLORS):
        error.plot(time, error_mm(signals[label][selection], run.measured[selection]),
                   color=color, label=f"{label.title()} vs measured", alpha=0.85)
    error.set(xlabel="Trial time (s)", ylabel="3D error (mm)")
    error.legend(fontsize=8)
    error.grid(alpha=0.25)
    fig.savefig(output / "physical-trial.png", dpi=175)
    if video:
        marker, = path.plot([], [], [], "o", color="#263d52", markersize=6)
        cursor = error.axvline(time[0], color="#263d52", linewidth=1)

        def update(frame):
            position = 1000 * (run.measured[start + frame] - origin)
            marker.set_data_3d(*position[:, None])
            cursor.set_xdata([time[frame], time[frame]])

        animation = FuncAnimation(fig, update, frames=range(0, len(time), 4))
        animation.save(output / "physical-replay.mp4", writer=FFMpegWriter(
            fps=25, codec="libx264", extra_args=["-pix_fmt", "yuv420p", "-movflags", "+faststart"]
        ), dpi=100)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--metres-per-unit", type=float, required=True)
    parser.add_argument("--output", type=Path, default=Path("recorded-results"))
    parser.add_argument("--skip-video", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    rows, quality = [], []
    for name in TRIALS:
        run = load_recorded(args.archive, name, args.metres_per_unit)
        noisy = inject_jitter(run.measured, 0.8, rate_hz=RECORDED_HZ)
        signals = {"noisy": noisy, **filter_trial(noisy, RECORDED_HZ)}
        tracking = error_mm(run.measured, run.commanded)
        errors = [error_mm(signals[label], run.measured) for label in SIGNALS]
        rows.append((name, len(run.time), run.time[-1], rms(tracking), np.percentile(tracking, 95),
                     *(rms(error[1:]) for error in errors)))
        quality.append((name, *run.quality.values()))
        named_positions = {"measured": run.measured, "commanded": run.commanded, **signals}
        write_csv(args.output / f"{name}.csv", ["time_s", *(
            f"{name}_{axis}_m" for name in named_positions for axis in "xyz"
        )], zip(run.time, *np.hstack(list(named_positions.values())).T))
        if name == "dynamic_physical":
            make_excerpt(args.output, run, signals, tracking, not args.skip_video)

    write_csv(args.output / "summary.csv",
              ["trial", "samples", "duration_s", "tracking_rms_mm", "tracking_p95_mm",
               "noisy_rms_mm", "fixed_rms_mm", "adaptive_rms_mm"], rows)
    write_csv(args.output / "timestamp-quality.csv", ["trial", *run.quality.keys()], quality)
    write_csv(args.output / "configuration.csv", ["metres_per_unit", "rate_hz", "jitter_mm"],
              [(args.metres_per_unit, RECORDED_HZ, 0.8)])
    make_overview(args.output, rows)


if __name__ == "__main__":
    main()
