import tempfile
import unittest
from pathlib import Path

import numpy as np

from motion_lab.core import filter_trial, inject_jitter, load_trial, metrics, synthetic_trial


class MotionLabTests(unittest.TestCase):
    def test_import_columns_and_reject_nonfinite(self):
        with tempfile.TemporaryDirectory() as directory:
            trial = Path(directory) / "trial.txt"
            samples = np.arange(152, dtype=float).reshape(2, 76)
            np.savetxt(trial, samples)
            np.testing.assert_equal(load_trial(trial, "PSM1"), samples[:, 38:41])
            np.testing.assert_equal(load_trial(trial, "PSM2"), samples[:, 57:60])
            samples[1, 38] = np.nan
            np.savetxt(trial, samples)
            with self.assertRaises(ValueError):
                load_trial(trial, "PSM1")

    def test_filters_are_causal(self):
        noisy = inject_jitter(synthetic_trial(), 0.8)
        full = filter_trial(noisy)
        for name, prefix in filter_trial(noisy[:140]).items():
            np.testing.assert_equal(prefix, full[name][:140])

    def test_static_path_and_empty_metric_group(self):
        reference = np.full((4, 3), 0.012)
        signals = filter_trial(inject_jitter(reference, 0.0))
        for _, group, frames, rms in metrics(reference, signals):
            self.assertEqual((frames, rms), (0, None) if group == "moving" else (3, 0))
