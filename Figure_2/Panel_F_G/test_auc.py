"""Numerical checks: python -m unittest Figure_2.Panel_F_G.test_auc"""
import unittest

import numpy as np
import pandas as pd

from .frap_turnover_analyzer.core import RectROI, analyze_signal_tracks, calculate_auc, extract_time_axis


def trace(times, values, excluded=None):
    return pd.DataFrame({"time": times, "normalized": values,
                         "excluded": [False] * len(times) if excluded is None else excluded})


class AUCTests(unittest.TestCase):
    def test_constant_and_linear(self):
        self.assertEqual(calculate_auc(trace([0, 810], [1, 1]), 0, "s")["auc_0_810_s"], 810)
        self.assertEqual(calculate_auc(trace([0, 810], [1, 0]), 0, "s")["auc_0_810_s"], 405)

    def test_irregular_sampling_and_boundary_interpolation(self):
        t = np.array([50, 87, 400, 950])
        y = 1 - (t - 50) / 810
        self.assertAlmostEqual(calculate_auc(trace(t, y), 50, "s")["auc_0_810_s"], 405)

    def test_signed_area_and_excluded_gap(self):
        df = trace([0, 200, 810], [1, 100, -1], [False, True, False])
        self.assertAlmostEqual(calculate_auc(df, 0, "s")["auc_0_810_s"], 0)

    def test_incomplete_window_and_excluded_start(self):
        for df in (trace([0, 800], [1, .5]), trace([0, 810], [1, .5], [True, False])):
            result = calculate_auc(df, 0, "s")
            self.assertTrue(np.isnan(result["auc_0_810_s"]))
            self.assertEqual(result["auc_status"], "incomplete_0_810_s_coverage")

    def test_nonfinite_measurements(self):
        result = calculate_auc(trace([0, 100, 810], [1, np.nan, 0]), 0, "s")
        self.assertEqual(result["auc_0_810_s"], 405)

    def test_invalid_timing(self):
        for times in ([0, 810, 810], [0, 900, 810], [0, np.nan, 810]):
            self.assertEqual(calculate_auc(trace(times, [1, .5, .2]), 0, "s")["auc_status"], "invalid_time_axis")
        result = calculate_auc(trace([0, 810], [1, 0]), 0, "frame")
        self.assertEqual(result["auc_status"], "time_unit_not_seconds")

    def test_auc_does_not_require_a_successful_fit(self):
        stack = np.zeros((3, 1, 2, 2), dtype=float)
        stack[:, 0, 0, 0] = [99, 2, 1]
        times, fits, _, auc = analyze_signal_tracks(
            stack, 0, {"ROI 1": {0: RectROI(0, 0, 1, 1)}}, RectROI(1, 1, 1, 1),
            time_axis=[0, 10, 820], excluded_frames={0}, analysis_start_frame=1, time_unit="s")
        self.assertTrue(fits.empty)  # Two included frames cannot support the exponential fit.
        self.assertEqual(auc.iloc[0]["auc_0_810_s"], 607.5)
        self.assertEqual(auc.iloc[0]["auc_time_origin_s"], 10)
        self.assertEqual(times.iloc[1]["normalized"], 1)

    def test_missing_nd2_timing_is_not_seconds(self):
        self.assertIsNone(extract_time_axis([], 3))
        self.assertIsNone(extract_time_axis([{"Time [s]": 0}, {"Time [s]": 0}], 2))
        self.assertEqual(extract_time_axis([{"Time [s]": 20}, {"Time [s]": 30}], 2), [0, 10])


if __name__ == "__main__":
    unittest.main()
