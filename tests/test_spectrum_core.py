"""Unit tests for the Qt-independent logic in spectrum_core.py (used by spectrum_browser.py).

Only tests the pure functions (step bucketing, window clipping, PSD
computation) - does not instantiate `SpectrumBrowser` itself, since that
requires a running QApplication.
"""

import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from spectrum_core import compute_step, welch_psd_uv2, window_bounds


class TestComputeStep:
    def test_same_step_for_times_in_same_bucket(self):
        assert compute_step(1.0, step_sec=1.0) == compute_step(1.9, step_sec=1.0)

    def test_different_step_across_bucket_boundary(self):
        assert compute_step(1.999, step_sec=1.0) != compute_step(2.0, step_sec=1.0)

    def test_default_one_second_step_matches_floor_of_seconds(self):
        for t in [0.0, 0.5, 1.0, 1.5, 56.9, 58.0, 58.999]:
            assert compute_step(t, step_sec=1.0) == int(t)

    def test_non_default_step(self):
        assert compute_step(3.9, step_sec=2.0) == 1
        assert compute_step(4.0, step_sec=2.0) == 2


class TestWindowBounds:
    def test_normal_case_uses_full_window_length(self):
        start, end = window_bounds(10.0, window_sec=2.0, data_end_sec=100.0)
        assert end == 10.0
        assert start == 8.0
        assert end - start == pytest.approx(2.0)

    def test_clipped_at_recording_start(self):
        start, end = window_bounds(0.5, window_sec=2.0, data_end_sec=100.0)
        assert start == 0.0
        assert end == 0.5

    def test_clipped_at_recording_end(self):
        start, end = window_bounds(150.0, window_sec=2.0, data_end_sec=100.0)
        assert end == 100.0
        assert start == 98.0

    def test_window_matches_requested_length_for_any_window_sec(self):
        for window_sec in [1.0, 2.0, 4.0]:
            start, end = window_bounds(50.0, window_sec=window_sec, data_end_sec=200.0)
            assert end - start == pytest.approx(window_sec)


class TestWelchPsdUv2:
    def _sine_segment(self, freq_hz, sfreq, duration_sec, amplitude_v):
        n = int(duration_sec * sfreq)
        t = np.arange(n) / sfreq
        return amplitude_v * np.sin(2 * np.pi * freq_hz * t)

    def test_peak_frequency_matches_input_sine(self):
        sfreq = 256.0
        signal = self._sine_segment(
            freq_hz=10.0, sfreq=sfreq, duration_sec=1.0, amplitude_v=1e-6
        )
        data_v = np.stack([signal, signal])  # 2 "channels"

        freqs, psds_uv2 = welch_psd_uv2(data_v, sfreq=sfreq, fmin=1.0, fmax=45.0)

        assert psds_uv2.shape[0] == 2
        peak_freq = freqs[np.argmax(psds_uv2[0])]
        assert peak_freq == pytest.approx(10.0, abs=1.0)

    def test_output_is_in_uv2_not_v2(self):
        sfreq = 256.0
        signal = self._sine_segment(
            freq_hz=10.0, sfreq=sfreq, duration_sec=1.0, amplitude_v=1e-6
        )
        data_v = np.stack([signal])

        freqs, psds_uv2 = welch_psd_uv2(data_v, sfreq=sfreq, fmin=1.0, fmax=45.0)

        # uV^2/Hz values should be on the order of 1 for a 1 uV sine wave,
        # not 1e-12 (which is what V^2/Hz would give).
        assert psds_uv2.max() > 1e-3

    def test_frequency_resolution_scales_with_segment_length(self):
        sfreq = 256.0
        short = self._sine_segment(10.0, sfreq, duration_sec=1.0, amplitude_v=1e-6)
        long = self._sine_segment(10.0, sfreq, duration_sec=4.0, amplitude_v=1e-6)

        freqs_short, _ = welch_psd_uv2(
            np.stack([short]), sfreq=sfreq, fmin=1.0, fmax=45.0
        )
        freqs_long, _ = welch_psd_uv2(
            np.stack([long]), sfreq=sfreq, fmin=1.0, fmax=45.0
        )

        res_short = freqs_short[1] - freqs_short[0]
        res_long = freqs_long[1] - freqs_long[0]
        assert res_long == pytest.approx(res_short / 4, rel=0.1)
