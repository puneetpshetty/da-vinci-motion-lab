"""Build the report for the bundled synthetic experiment."""
import csv
from pathlib import Path
from statistics import mean

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

RESULTS = Path("results")


def main():
    with (RESULTS / "metrics.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))

    def average(amplitude, signal, group):
        return mean(float(row["rms_mm"]) for row in rows
                    if float(row["amplitude_mm"]) == amplitude
                    and row["signal"] == signal and row["group"] == group)

    styles = getSampleStyleSheet()
    body = []

    def paragraph(text, style="BodyText"):
        body.append(Paragraph(text, styles[style]))

    paragraph("Da Vinci Motion Lab", "Title")
    paragraph("ROS 2 replay and synthetic tool-tip filtering benchmark", "Heading2")
    paragraph("The lab compares two causal low-pass filters on a 30 Hz Cartesian replay. "
              "The bundled evidence uses a 360-frame synthetic path with a three-second move "
              "between stationary holds. The ROS node and offline experiment share the same filter code.")
    paragraph("Method", "Heading2")
    paragraph("We added deterministic sinusoidal position jitter at 8, 9.5 and 11 Hz on the X, Y and Z axes. "
              "Five amplitudes from 0 to 2 mm were tested at four phase offsets. The fixed cutoff was 2 Hz. "
              "The adaptive cutoff was 0.9 + 0.13 times estimated speed in mm/s, capped at 9 Hz. "
              "We computed Euclidean position RMS error after excluding the initialization frame. "
              "Reference speed below 4 mm/s defined slow frames.")
    paragraph("Results at 0.8 mm injected jitter", "Heading2")
    paragraph("Each value averages four per-phase RMS measurements. All values are in millimetres.")
    table = [["Signal", "All frames", "Slow", "Moving"]]
    for label, name in (("Unfiltered", "noisy"), ("Fixed cutoff", "fixed"), ("Adaptive cutoff", "adaptive")):
        table.append([label, *(f"{average(0.8, name, group):.3f}" for group in ("all", "slow", "moving"))])
    body.append(Spacer(1, 8))
    body.append(Table(table, colWidths=[150, 90, 90, 90], style=TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#213547")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#eef3f7"), colors.white]),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ])))
    adaptive = average(0.8, "adaptive", "all")
    fixed = average(0.8, "fixed", "all")
    paragraph(f"The adaptive filter recorded {adaptive:.3f} mm overall versus {fixed:.3f} mm for the "
              "fixed cutoff on this path. Error includes both lag and residual jitter. "
              "The zero-jitter runs isolate tracking error due to the filters themselves.")
    paragraph("Verification and scope", "Heading2")
    paragraph("Three offline checks passed for causal behavior, trial parsing, and stationary input. "
              "ROS 2 runtime checks and recorded JIGSAWS experiments are pending. The synthetic benchmark "
              "measures recovery from injected jitter on one prescribed path. Clinical performance remains unevaluated.")
    body.append(PageBreak())
    paragraph("Trajectory and error", "Heading2")
    body.append(Image(str(RESULTS / "tracking.png"), width=450, height=270))
    paragraph("The upper panel shows the X coordinate. The lower panel shows 3D distance from the reference.")
    body.append(Image(str(RESULTS / "trajectory.png"), width=432, height=243))
    paragraph("3D traces from the same trial. See replay.mp4 for the time-resolved view.")
    SimpleDocTemplate(str(RESULTS / "motion-lab-report.pdf"), title="Da Vinci Motion Lab",
                      topMargin=45, bottomMargin=45).build(body)


if __name__ == "__main__":
    main()
