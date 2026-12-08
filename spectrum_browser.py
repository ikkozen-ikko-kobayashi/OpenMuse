"""Live per-channel PSD spectrum panel, synced via mne_videobrowser.

`SpectrumBrowser` implements mne_videobrowser's `SyncableBrowserWidget`
interface so it can be plugged into `SyncedRawMediaBrowser` as an ordinary
secondary "media" browser, right next to the video browser. It does not
require any change to mne_videobrowser itself.

The actual PSD computation only runs when the current playback time crosses
into a new `step_sec`-sized bucket (e.g. a new integer second when
step_sec=1.0), even though `set_position()` may be called much more often
(e.g. once per displayed video frame) while media is playing.
"""

from __future__ import annotations

import math

import mne
import numpy as np
import pyqtgraph as pg
from qtpy.QtCore import Signal
from qtpy.QtWidgets import QVBoxLayout

from mne_videobrowser.browsers import SyncableBrowserWidget

_MIN_SAMPLES_FOR_PSD = 8

# Canonical EEG band edges, (name, low_hz, high_hz). high_hz=None means
# "and above" - shaded up to whatever fmax the panel is showing.
_BAND_DEFS: list[tuple[str, float, float | None]] = [
    ("delta", 0.5, 4.0),
    ("theta", 4.0, 8.0),
    ("alpha", 8.0, 13.0),
    ("beta", 13.0, None),
]
_BAND_BRUSH_RGBA = {
    "delta": (91, 127, 189, 45),
    "theta": (111, 168, 160, 45),
    "alpha": (217, 164, 65, 45),
    "beta": (201, 112, 91, 45),
}
# SMR overlaps the top of alpha and the bottom of beta, so it is drawn as a
# separate, thin, pale band on top of them rather than folded into either.
_SMR_BAND = (12.0, 15.0)
_SMR_BRUSH_RGBA = (255, 255, 255, 40)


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


class SpectrumBrowser(SyncableBrowserWidget):
    """Live per-channel PSD panel, one `pg.PlotWidget` per raw channel.

    Recomputes and redraws at most once per `step_sec` of raw/playback time,
    regardless of how often `set_position` is called.

    Parameters
    ----------
    raw : mne.io.Raw
        Data to compute PSDs from. Apply any desired filtering (notch,
        band-pass) to this object *before* passing it in - this class does
        not filter.
    window_sec : float, optional
        Length of the trailing analysis window, by default 1.0.
    step_sec : float, optional
        Recompute at most once per this many seconds of playback time, by
        default 1.0.
    fmin, fmax : float, optional
        Frequency range to display, by default 1.0 and 45.0.
    y_min, y_max : float | None, optional
        Fixed PSD range in uV^2/Hz for the y-axis. If either is None (the
        default), the y-axis auto-ranges to the current data on every update
        instead.
    log_y : bool, optional
        Whether the y-axis is log-scaled, by default True. Set to False to
        see raw uV^2/Hz values on a linear axis instead - note that real EEG
        activity and blink/movement artifacts can differ by several orders
        of magnitude, so a linear axis wide enough to fit an artifact will
        show normal brain-wave activity as a nearly flat line near zero.
    parent : QWidget, optional
        Parent widget, by default None.
    """

    sigWindowUpdated = Signal(float, float)

    def __init__(
        self,
        raw: mne.io.Raw,
        window_sec: float = 1.0,
        step_sec: float = 1.0,
        fmin: float = 1.0,
        fmax: float = 45.0,
        y_min: float | None = None,
        y_max: float | None = None,
        log_y: bool = True,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._raw = raw
        self._window_sec = window_sec
        self._step_sec = step_sec
        self._fmin = fmin
        self._fmax = fmax

        self._current_sample_idx = 0
        self._last_computed_step: int | None = None

        self.setWindowTitle("Spectrum")
        layout = QVBoxLayout(self)
        self.setLayout(layout)

        self._curves = []
        for ch_name in raw.ch_names:
            plot = pg.PlotWidget()
            plot.setLabel("bottom", "Frequency", units="Hz")
            plot.setLabel("left", f"{ch_name} PSD", units="uV^2/Hz")
            plot.setLogMode(y=log_y)
            plot.setXRange(fmin, fmax, padding=0)
            if y_min is not None and y_max is not None:
                # setYRange expects log10-space values once setLogMode(y=True)
                # is active, but plain linear values once it's False - mixing
                # these up silently produces a nonsensical range.
                y_range = (math.log10(y_min), math.log10(y_max)) if log_y else (y_min, y_max)
                plot.setYRange(*y_range, padding=0)
                plot.enableAutoRange(axis="y", enable=False)
            plot.showGrid(x=True, y=True, alpha=0.2)
            self._add_band_shading(plot, fmin, fmax)
            curve = plot.plot(pen=pg.mkPen(width=1.5))
            layout.addWidget(plot)
            self._curves.append(curve)

        self._recompute(self._raw.times[0])

    @staticmethod
    def _add_band_shading(plot: pg.PlotWidget, fmin: float, fmax: float) -> None:
        """Overlay translucent delta/theta/alpha/beta + SMR bands.

        Only the x-range (frequency) is used, so this is unaffected by the
        plot's log-scaled y-axis.
        """
        for name, lo, hi in _BAND_DEFS:
            band_hi = fmax if hi is None else hi
            band_lo, band_hi = max(lo, fmin), min(band_hi, fmax)
            if band_hi <= band_lo:
                continue
            region = pg.LinearRegionItem(
                values=(band_lo, band_hi),
                movable=False,
                brush=pg.mkBrush(*_BAND_BRUSH_RGBA[name]),
                pen=pg.mkPen(None),
            )
            region.setZValue(-10)
            plot.addItem(region)

        smr_lo, smr_hi = max(_SMR_BAND[0], fmin), min(_SMR_BAND[1], fmax)
        if smr_hi > smr_lo:
            smr_region = pg.LinearRegionItem(
                values=(smr_lo, smr_hi),
                movable=False,
                brush=pg.mkBrush(*_SMR_BRUSH_RGBA),
                pen=pg.mkPen(None),
            )
            smr_region.setZValue(-5)
            plot.addItem(smr_region)

    def set_position(
        self, position_idx: int, media_idx: int, signal: bool = True
    ) -> bool:
        """Update the current sample index and recompute if a new step began."""
        if position_idx < 0 or position_idx >= self._raw.n_times:
            return False

        self._current_sample_idx = position_idx
        time_sec = float(self._raw.times[position_idx])
        step = compute_step(time_sec, self._step_sec)
        if step != self._last_computed_step:
            self._last_computed_step = step
            self._recompute(time_sec)

        if signal:
            self.sigPositionChanged.emit(media_idx, position_idx)
        return True

    def jump_to_start(self, media_idx: int, signal: bool = True) -> None:
        self.set_position(0, media_idx, signal=signal)

    def jump_to_end(self, media_idx: int, signal: bool = True) -> None:
        self.set_position(self._raw.n_times - 1, media_idx, signal=signal)

    def get_current_position(self, media_idx: int) -> int:
        return self._current_sample_idx

    def _recompute(self, time_sec: float) -> None:
        data_end_sec = float(self._raw.times[-1])
        window_start, window_end = window_bounds(
            time_sec, self._window_sec, data_end_sec
        )
        start_idx = int(self._raw.time_as_index(window_start, use_rounding=True)[0])
        stop_idx = int(self._raw.time_as_index(window_end, use_rounding=True)[0])
        stop_idx = max(stop_idx, start_idx + 1)

        segment = self._raw.get_data(start=start_idx, stop=stop_idx)
        if segment.shape[-1] < _MIN_SAMPLES_FOR_PSD:
            return

        freqs, psds_uv2 = welch_psd_uv2(
            segment, self._raw.info["sfreq"], self._fmin, self._fmax
        )
        for curve, ch_psd in zip(self._curves, psds_uv2):
            curve.setData(freqs, ch_psd)

        self.sigWindowUpdated.emit(window_start, window_end)
