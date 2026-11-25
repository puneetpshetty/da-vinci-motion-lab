import io
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

import numpy as np

from motion_lab.recorded import load_recorded, read_log


class RecordedTests(unittest.TestCase):
    def test_sort_and_keep_last_duplicate(self):
        log = io.StringIO('"1,0,0,0,0,0,1,"\n"2,0,0,0,0,0,0,"\n"3,0,0,0,0,0,1,"\n')
        rows, backward, duplicates = read_log(log)
        self.assertEqual((backward, duplicates), (1, 1))
        np.testing.assert_equal(rows[:, 0], [2, 3])

    def test_interpolate_absolute_overlap_and_scale(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.zip"
            with ZipFile(path, "w") as archive:
                archive.writestr("RBE580_Project/Data/measure.csv",
                                 '"0,0,0,0,0,0,1,"\n"3,0,0,0,0,0,1.03,"\n')
                archive.writestr("RBE580_Project/Data/setpoint.csv",
                                 '"4,0,0,0,0,0,1.01,"\n"8,0,0,0,0,0,1.05,"\n')
            run = load_recorded(path, "unlabeled", 0.001)
        np.testing.assert_allclose(run.time, [0, 0.01, 0.02])
        np.testing.assert_allclose(run.measured[:, 0], [0.001, 0.002, 0.003])
        np.testing.assert_allclose(run.commanded[:, 0], [0.004, 0.005, 0.006])
