"""Qt-independent computation helpers used by spectrum_browser.py.

Kept free of any GUI import (Qt, pyqtgraph, mne_videobrowser) so it can be
imported - and unit-tested - in environments without a display or without
the optional `video` extras installed, such as CI.
"""

from __future__ import annotations

import math

import mne
import numpy as np


def compute_step(time_sec: float, step_sec: float) -> int:
    """Return which `step_sec`-sized bucket `time_sec` falls into."""
    return math.floor(time_sec / step_sec)


def window_bounds(
    time_sec: float, window_sec: float, data_end_sec: float
) -> tuple[float, float]:
    """Return the trailing analysis window (start, end) ending at `time_sec`.

    Clipped to `[0, data_end_sec]` so it never runs past either edge of the
    recording.
    """
    window_end = min(max(time_sec, 0.0), data_end_sec)
    window_start = max(0.0, window_end - window_sec)
    return window_start, window_end


def welch_psd_uv2(
    data_v: np.ndarray, sfreq: float, fmin: float, fmax: float
) -> tuple[np.ndarray, np.ndarray]:
    """Welch PSD of a short segment, in uV^2/Hz (input data is in volts).

    Uses the whole segment as a single FFT window (no sub-averaging), so
    frequency resolution is `1 / (n_samples / sfreq)` Hz - i.e. it scales
    directly with however much data is passed in.
    """
    n_times = data_v.shape[-1]
    psds_v2, freqs = mne.time_frequency.psd_array_welch(
        data_v,
        sfreq=sfreq,
        fmin=fmin,
        fmax=fmax,
        n_fft=n_times,
        n_overlap=0,
        verbose="ERROR",
    )
    return freqs, psds_v2 * 1e12
