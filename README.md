# Da Vinci Motion Lab

ROS 2 Jazzy research replay for comparing a 2 Hz causal low-pass filter with a speed-adaptive cutoff on 3D tool-tip positions. Runs a built-in synthetic trial or a locally supplied JIGSAWS kinematics file. Outputs are Cartesian point streams in a shared source frame, in metres. Intended for offline research and visualization.

## ROS 2 replay

Place this directory under `src/` in a ROS 2 Jazzy workspace on Ubuntu 24.04. From the workspace root:

```sh
source /opt/ros/jazzy/setup.bash
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install --packages-select motion_lab
source install/setup.bash
ros2 launch motion_lab replay.launch.py
```

In a second terminal with the workspace sourced, start the subscriber or recorder before launching replay to minimize missed startup samples. The replay publishes once at a nominal 30 Hz, stops its timer after the last frame, and stays up until Ctrl-C. Each sample produces four messages with a shared timestamp and frame ID.

| Topic | Type | Contents |
|---|---|---|
| `/motion_lab/reference` | `geometry_msgs/msg/PointStamped` | Original input |
| `/motion_lab/noisy` | Same | Input plus deterministic jitter |
| `/motion_lab/fixed` | Same | Fixed 2 Hz cutoff |
| `/motion_lab/adaptive` | Same | Speed-dependent 0.9–9 Hz cutoff |

```sh
ros2 bag record /motion_lab/reference /motion_lab/noisy /motion_lab/fixed /motion_lab/adaptive
ros2 launch motion_lab replay.launch.py trial:=/absolute/path/trial.txt instrument:=PSM2 jitter_mm:=0.8
```

The trial loader expects 76 whitespace-delimited finite numbers per frame. JIGSAWS recordings are available from the [dataset provider](https://cirl.lcsr.jhu.edu/research/hmm/datasets/jigsaws_release/). Obtain the data separately. The frame ID is a label for the source coordinate frame and can be overridden with `frame_id:=...`.

## Reproduce the offline evidence

Run from the package directory with Python 3.10+, NumPy, Matplotlib, ReportLab, and FFmpeg with libx264.

```sh
python -m pip install numpy matplotlib reportlab
python -m unittest discover -s tests -v
python -m motion_lab.experiment
python -m motion_lab.report
```

See `python -m motion_lab.experiment --help` to process a local JIGSAWS trial. Supply a separate output directory for imported trials. The included PDF generator describes the bundled synthetic benchmark.

- `results/trajectory.csv` contains the default synthetic run, with 3D coordinates in metres.
- `results/metrics.csv` contains the full amplitude and phase sweep.
- `results/tracking.png` shows X-axis position and 3D position error over time.
- `results/trajectory.png` and `results/replay.mp4` show the four 3D traces.
- `results/motion-lab-report.pdf` documents methods, results, and verification limits.

The supplied results use synthetic data and the same filter implementation imported by the ROS node. ROS launch, live topic delivery and rosbag recording require verification on a Jazzy host.

## Replay an RBE580 recording

The five recorded trials use a different format from JIGSAWS. Supply the original
RBE580 ZIP directly. The reader opens only the requested CSV entries. Confirm
the source position units before choosing `metres_per_unit`. The command
below uses 1.0 provisionally, matching the assumption in the included benchmark.

```sh
ros2 launch motion_lab replay.launch.py \
  recorded_archive:="/absolute/path/RBE580_Project 1.zip" \
  recorded_trial:=dynamic_physical metres_per_unit:=1.0 frame_id:=rbe580_source
```

Use `unlabeled`, `dynamic`, `dynamic_physical`, `steady`, or
`steady_physical`. Recorded replay adds `/motion_lab/commanded`, and
`/motion_lab/reference` represents the aligned measured stream. Replay runs
nominally at 100 Hz. The lab uses position only because the archive does not
document its orientation convention or coordinate frame.

Regenerate all five analyses and the report:

```sh
python -m motion_lab.recorded_benchmark "/absolute/path/RBE580_Project 1.zip" --metres-per-unit 1.0
python -m motion_lab.recorded_report
```

The benchmark aligns the two streams by absolute timestamp, retains the last
row for duplicate timestamps, and linearly interpolates the common interval
at 100 Hz. It rejects gaps over 250 ms. Linear interpolation can use a later
raw sample. Causality applies to the filters on the resulting replay grid.
The commanded tracking metric compares measured and commanded positions
with no added jitter. The separate jitter benchmark compares each filtered
signal to the aligned measurement, using a deterministic 0.8 mm sinusoid
per axis at 8, 9.5 and 11 Hz. Recorded replay and analysis share the same
loader and filter code. ROS launch and topic delivery require a Jazzy host.

## Original RBE580 materials

`source-rbe580/` contains the original pose logs, analysis scripts, and plots.
Run the ROS replay and the benchmark with the uploaded ZIP or recreate a
compatible ZIP from the included files:

```sh
trial_archive_dir="$(mktemp -d)"
cp -R source-rbe580 "$trial_archive_dir/RBE580_Project"
(cd "$trial_archive_dir" && zip -q -r rbe580.zip RBE580_Project)
python -m motion_lab.recorded_benchmark "$trial_archive_dir/rbe580.zip" --metres-per-unit 1.0
```

See [the recorded-trial report](recorded-results/rbe580-recorded-report.pdf)
and [the 3D replay video](recorded-results/physical-replay.mp4).
