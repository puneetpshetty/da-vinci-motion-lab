"""Generate a short technical report from recorded benchmark results."""
import csv
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

RESULTS = Path("recorded-results")


def read_rows(filename):
    with (RESULTS / filename).open(newline="") as stream:
        return list(csv.DictReader(stream))


def main():
    rows = read_rows("summary.csv")
    quality = read_rows("timestamp-quality.csv")
    config, = read_rows("configuration.csv")
    styles = getSampleStyleSheet()
    body = []

    def paragraph(text, style="BodyText"):
        body.append(Paragraph(text, styles[style]))

    paragraph("Da Vinci Motion Lab", "Title")
    paragraph("Recorded RBE580 trials | Position tracking and filter benchmark", "Heading2")
    paragraph("Source: RBE580_Project 1.zip, containing five paired pose logs. The archive does not "
              "confirm hardware, source frame or position units. This run treats one logged position "
              f"unit as {config['metres_per_unit']} m. All millimetre values and speed-based filter "
              "settings depend on that assumption.")
    paragraph("Alignment and metrics", "Heading2")
    gap = max(float(row[key]) for row in quality for key in ("measure_max_gap_s", "setpoint_max_gap_s"))
    paragraph(f"The analysis kept the last pose at each repeated timestamp and interpolated both streams "
              f"on their shared interval at {config['rate_hz']} Hz. The largest interpolation gap was "
              f"{gap * 1000:.1f} ms. Timestamp quality counts are available in the CSV appendix. "
              "Interpolation is offline. The filters use only current and past aligned samples.")
    paragraph("Tracking compares measured and commanded positions. Jitter recovery compares noisy "
              "or filtered positions to the aligned measurement after injecting 0.8 mm per axis. "
              "The phase-zero sinusoids use 8, 9.5 and 11 Hz. The filters use a fixed 2 Hz cutoff "
              "or a speed-adaptive 0.9–9 Hz cutoff. Recovery metrics exclude the initialization frame.")
    paragraph("3D position RMSE (mm)", "Heading2")
    table = [["Trial", "Seconds", "Tracking", "Noisy", "Fixed", "Adaptive"]]
    fields = ("tracking_rms_mm", "noisy_rms_mm", "fixed_rms_mm", "adaptive_rms_mm")
    for row in rows:
        table.append([row["trial"].replace("_", " "), f"{float(row['duration_s']):.1f}",
                      *(f"{float(row[key]):.3f}" for key in fields)])
    body.append(Table(table, colWidths=[116, 58, 66, 62, 62, 68], style=TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#263d52")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#edf3f7"), colors.white]),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ])))
    body.append(Spacer(1, 12))
    wins = sum(float(row["adaptive_rms_mm"]) < float(row["fixed_rms_mm"]) for row in rows)
    paragraph(f"The adaptive filter had lower recovery RMSE than the fixed filter in {wins} of {len(rows)} "
              "recordings under this injection. The comparison measures filter lag and residual "
              "injected jitter. It does not establish native tremor reduction or clinical performance.")
    worse = sum(float(row["fixed_rms_mm"]) > float(row["noisy_rms_mm"]) for row in rows)
    paragraph(f"The fixed cutoff increased RMSE relative to the noisy input in {worse} trials. "
              "A smoothing filter can increase tracking error when it delays rapid motion.")
    paragraph("ROS 2 Jazzy replay uses the same loader and publishes measured, commanded and filter "
              "positions as synchronized PointStamped streams. Live ROS and rosbag verification are pending.")
    body.append(PageBreak())
    paragraph("Trial comparison and physical replay excerpt", "Heading2")
    body.append(Image(str(RESULTS / "trial-comparison.png"), width=455, height=186))
    body.append(Image(str(RESULTS / "physical-trial.png"), width=455, height=223))
    paragraph("The excerpt is the 12-second window with the greatest cumulative measured displacement "
              "in the dynamic physical trial. The MP4 follows the measured pose through that window. "
              "Plots are conditional on the position scale stated on page one.")
    SimpleDocTemplate(str(RESULTS / "rbe580-recorded-report.pdf"), title="RBE580 recorded benchmark",
                      topMargin=45, bottomMargin=45).build(body)


if __name__ == "__main__":
    main()
