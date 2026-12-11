"""Synced viewer: a recorded OpenMuse raw EEG file + a video recorded in parallel.

Both files just need to be timestamped on the same UTC wall clock:
  - the raw EEG file (from `OpenMuse record` / `OpenMuse stream --record`)
    tags every BLE packet with an ISO 8601 UTC timestamp.
  - the video's sidecar CSV (from record_video.py) tags every frame with a
    UTC epoch timestamp.

No LSL/XDF needed for this - we just align both time axes directly.

Usage:
    python sync_view.py                              # latest folder in recordings/
    python sync_view.py recordings/2026-12-10_153012 # a session from record_session.py
    python sync_view.py --raw session1_raw.txt --video session1_video.mp4

    (video frames CSV defaults to <video>_frames.csv)
"""

import argparse
import signal
from datetime import datetime
from pathlib import Path

import mne
import pandas as pd
import pyqtgraph as pg
from qtpy.QtCore import QTimer
from qtpy.QtWidgets import QApplication

import OpenMuse
from OpenMuse.view import _EEG_DISPLAY_LABELS, _EEG_DISPLAY_ORDER
from mne_videobrowser import TimestampAligner
from mne_videobrowser.browsers import VideoBrowser
from mne_videobrowser.media.video import VideoFileCV2
from mne_videobrowser.synced_raw_media_browser import SyncedRawMediaBrowser
from spectrum_browser import SpectrumBrowser

SFREQ = 256.0  # Muse S Athena EEG sampling rate


def build_raw(raw_txt_path: str) -> tuple[mne.io.RawArray, float]:
    """Decode an OpenMuse raw file into an mne.io.RawArray.

    Returns the Raw object plus the absolute UTC epoch time of the raw
    file's first packet (t=0 of `raw.times`), needed to align other UTC-
    timestamped recordings (like video frames) onto the same time axis.
    """
    with open(raw_txt_path, encoding="utf-8") as f:
        messages = f.readlines()
    if not messages:
        raise ValueError(f"{raw_txt_path} is empty.")

    first_ts_str = messages[0].split("\t", 1)[0]
    raw_start_utc = datetime.fromisoformat(first_ts_str).timestamp()

    data = OpenMuse.decode_rawdata(messages)
    eeg = data["EEG"]
    if eeg.empty:
        raise ValueError(f"No EEG data decoded from {raw_txt_path}.")

    # Same channel selection/order/labels as `OpenMuse view` - only the 4 EEG
    # electrodes (AUX_* dropped), ordered AF7, AF8, TP9, TP10, with the same
    # Japanese electrode-position annotations.
    ch_names = sorted(
        (c for c in eeg.columns if c in _EEG_DISPLAY_ORDER),
        key=lambda c: _EEG_DISPLAY_ORDER[c],
    )
    # OpenMuse's decoder already converts EEG to microvolts (nominal scale
    # factor EEG_SCALE in OpenMuse/decode.py, no per-device calibration).
    # MNE expects volts internally, so convert uV -> V.
    values = eeg[ch_names].to_numpy().T * 1e-6
    display_names = [_EEG_DISPLAY_LABELS.get(c, c) for c in ch_names]

    info = mne.create_info(display_names, SFREQ, ch_types="eeg")
    raw = mne.io.RawArray(values, info, verbose=False)
    return raw, raw_start_utc


def build_video_aligner(
    frames_csv_path: str, raw: mne.io.RawArray, raw_start_utc: float
) -> TimestampAligner:
    """Build a TimestampAligner from the video's per-frame UTC timestamps.

    Deliberately does NOT use the video file's own (nominal) fps metadata -
    the webcam's actual capture rate can differ noticeably from the
    requested fps, which would silently drift the sync over a long
    recording. Using the real per-frame timestamps avoids that.
    """
    frames = pd.read_csv(frames_csv_path)
    video_times = frames["utc_timestamp"].to_numpy() - raw_start_utc
    return TimestampAligner(
        timestamps_a=raw.times,
        timestamps_b=video_times,
        timestamp_unit="seconds",
        name_a="raw",
        name_b="video",
    )


def _frames_csv_path(video_path: str) -> str:
    if "." in video_path:
        base, _ext = video_path.rsplit(".", 1)
    else:
        base = video_path
    return f"{base}_frames.csv"


RECORDINGS_DIR = Path(__file__).resolve().parent / "recordings"


def _resolve_session(session: str | None) -> tuple[str, str]:
    """Return (eeg.txt, video.mp4) of a record_session.py folder.

    With no folder given, the newest one in recordings/ is used (folder names
    are start times, so the last name in sorted order is the newest).
    """
    if session is None:
        folders = sorted(p for p in RECORDINGS_DIR.glob("*") if p.is_dir())
        if not folders:
            raise SystemExit(
                f"No recordings found in {RECORDINGS_DIR}. Record one with "
                "`python record_session.py`, or pass --raw and --video."
            )
        folder = folders[-1]
        print(f"Playing the latest recording: {folder.name}")
    else:
        folder = Path(session)
    eeg, video = folder / "eeg.txt", folder / "video.mp4"
    for path in (eeg, video):
        if not path.is_file():
            raise SystemExit(f"Not found: {path}")
    return str(eeg), str(video)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "session",
        nargs="?",
        default=None,
        help="Session folder made by record_session.py (default: the latest "
        "one in recordings/). Ignored when --raw and --video are given.",
    )
    parser.add_argument("--raw", default=None, help="OpenMuse raw text file")
    parser.add_argument("--video", default=None, help="Video file")
    parser.add_argument(
        "--video-frames",
        default=None,
        help="Per-frame timestamps CSV (default: <video>_frames.csv)",
    )
    parser.add_argument(
        "--spectrum-window-sec",
        type=float,
        default=1.0,
        help="Length of the trailing window used for each spectrum update, in "
        "seconds (default: 1.0).",
    )
    parser.add_argument(
        "--spectrum-step-sec",
        type=float,
        default=1.0,
        help="Recompute the spectrum at most once per this many seconds of "
        "playback time (default: 1.0).",
    )
    parser.add_argument(
        "--line-freq",
        type=float,
        default=50.0,
        help="Mains power line frequency in Hz, used by the spectrum notch "
        "filter (default: 50.0, i.e. eastern Japan; use 60.0 for western "
        "Japan).",
    )
    parser.add_argument(
        "--spectrum-fmin",
        type=float,
        default=1.0,
        help="Lower edge of the spectrum panel's frequency range in Hz "
        "(default: 1.0).",
    )
    parser.add_argument(
        "--spectrum-fmax",
        type=float,
        default=45.0,
        help="Upper edge of the spectrum panel's frequency range in Hz "
        "(default: 45.0).",
    )
    parser.add_argument(
        "--filter-waveform",
        action="store_true",
        help="Also apply the notch + band-pass filter to the waveform panel "
        "itself (default: off, waveform panel stays unfiltered/raw).",
    )
    parser.add_argument(
        "--no-spectrum-notch",
        action="store_true",
        help="Disable the notch filter for the spectrum panel's computation "
        "(default: notch is applied). See --line-freq.",
    )
    parser.add_argument(
        "--spectrum-ymin",
        type=float,
        default=None,
        help="Fixed lower bound of the spectrum panel's y-axis, in uV^2/Hz. "
        "Must be given together with --spectrum-ymax. Default: auto-range "
        "(y-axis rescales to fit every update). Based on percentiles measured "
        "across real recordings, 0.01 is a reasonable starting point.",
    )
    parser.add_argument(
        "--spectrum-ymax",
        type=float,
        default=None,
        help="Fixed upper bound of the spectrum panel's y-axis, in uV^2/Hz. "
        "Must be given together with --spectrum-ymin. Default: auto-range. "
        "Based on percentiles measured across real recordings, 50 is a "
        "reasonable starting point (large blink/movement artifacts will "
        "clip against this ceiling instead of dominating the scale).",
    )
    parser.add_argument(
        "--spectrum-linear-y",
        action="store_true",
        help="Show the spectrum panel's y-axis as raw uV^2/Hz on a linear "
        "scale instead of log-scaled (default: log-scaled). With a linear "
        "axis, normal brain-wave activity will look nearly flat near zero "
        "next to any blink/movement artifact, since they can differ by "
        "orders of magnitude.",
    )
    args = parser.parse_args()
    if (args.spectrum_ymin is None) != (args.spectrum_ymax is None):
        parser.error("--spectrum-ymin and --spectrum-ymax must be given together.")
    if (args.raw is None) != (args.video is None):
        parser.error("--raw and --video must be given together.")
    if args.raw is None:
        args.raw, args.video = _resolve_session(args.session)

    video_frames_path = args.video_frames or _frames_csv_path(args.video)

    print(f"Decoding {args.raw} ...")
    raw, raw_start_utc = build_raw(args.raw)
    print(f"  {len(raw.ch_names)} channels, {raw.times[-1]:.1f}s @ {raw.info['sfreq']:.0f} Hz")
    print(
        "  NOTE: values are in uV using OpenMuse's nominal scale factor "
        "(no per-device calibration)."
    )

    print(f"Aligning with {args.video} (timestamps: {video_frames_path}) ...")
    video_aligner = build_video_aligner(video_frames_path, raw, raw_start_utc)
    video = VideoFileCV2(args.video)
    frames = pd.read_csv(video_frames_path)
    video_start_rel = frames["utc_timestamp"].iloc[0] - raw_start_utc
    video_end_rel = frames["utc_timestamp"].iloc[-1] - raw_start_utc
    print(
        f"  video: {video.frame_count} frames, covers raw t="
        f"{video_start_rel:.1f}s..{video_end_rel:.1f}s "
        f"(scrub the raw browser into that range to see video content)"
    )

    # Waveform panel: unfiltered by default, so the existing look of this
    # viewer doesn't change unless --filter-waveform is passed.
    display_raw = raw.copy()
    if args.filter_waveform:
        display_raw.notch_filter(args.line_freq, verbose="ERROR")
        display_raw.filter(
            l_freq=args.spectrum_fmin, h_freq=args.spectrum_fmax, verbose="ERROR"
        )

    # Spectrum panel: band-pass always applied; notch on by default (see
    # --no-spectrum-notch for why the notch stays on even though
    # --spectrum-fmax already excludes 50 Hz from the displayed range - an
    # un-notched line-frequency spike can otherwise leak into the top of the
    # displayed band via spectral leakage).
    spectrum_raw = raw.copy()
    if not args.no_spectrum_notch:
        spectrum_raw.notch_filter(args.line_freq, verbose="ERROR")
    spectrum_raw.filter(
        l_freq=args.spectrum_fmin, h_freq=args.spectrum_fmax, verbose="ERROR"
    )
    yrange_desc = (
        "auto"
        if args.spectrum_ymin is None
        else f"{args.spectrum_ymin:g}-{args.spectrum_ymax:g}uV^2/Hz (fixed)"
    )
    print(
        f"  Spectrum: window={args.spectrum_window_sec:.1f}s "
        f"step={args.spectrum_step_sec:.1f}s "
        f"range={args.spectrum_fmin:.1f}-{args.spectrum_fmax:.1f}Hz "
        f"notch={'off' if args.no_spectrum_notch else f'{args.line_freq:.0f}Hz'} "
        f"waveform_filter={'on' if args.filter_waveform else 'off'} "
        f"yrange={yrange_desc} "
        f"yscale={'linear' if args.spectrum_linear_y else 'log'}"
    )

    print("Opening synced browser - close the window to exit.")
    raw_browser = display_raw.plot(block=False, show=False)

    spectrum_browser = SpectrumBrowser(
        spectrum_raw,
        window_sec=args.spectrum_window_sec,
        step_sec=args.spectrum_step_sec,
        fmin=args.spectrum_fmin,
        fmax=args.spectrum_fmax,
        y_min=args.spectrum_ymin,
        y_max=args.spectrum_ymax,
        log_y=not args.spectrum_linear_y,
    )
    identity_aligner = TimestampAligner(
        raw.times,
        raw.times,
        timestamp_unit="seconds",
        name_a="raw",
        name_b="spectrum",
    )

    highlight = pg.LinearRegionItem(
        values=(0, 0), movable=False, brush=pg.mkBrush(255, 220, 0, 60)
    )
    raw_browser.mne.plt.addItem(highlight)
    spectrum_browser.sigWindowUpdated.connect(
        lambda t0, t1: highlight.setRegion((t0, t1))
    )

    video_browser = VideoBrowser([video], show_sync_status=True)
    app = QApplication.instance()
    if app is None:
        raise RuntimeError(
            "No existing QApplication instance found even though raw.plot() "
            "should create one."
        )
    # Keep a reference alive for the duration of the event loop below - if
    # this were a throwaway expression, Python would garbage-collect it (and
    # the BrowserSynchronizer it owns) as soon as this statement finished,
    # silently killing all the sync wiring right after the first handshake.
    browser = SyncedRawMediaBrowser(
        raw_browser,
        display_raw,
        media_browsers=[video_browser, spectrum_browser],
        media_aligners=[[video_aligner], [identity_aligner]],
        media_browser_titles=["Video Browser", "Spectrum"],
    )
    # Ctrl+C in the terminal: close every window, same as clicking x.
    # Python only handles signals while it runs Python code, and the Qt event
    # loop is C++, so a no-op timer gives it a chance every 200 ms. Without
    # this, Ctrl+C does nothing until some Python callback happens to run,
    # and then fails inside it with a KeyboardInterrupt traceback.
    def _close_on_ctrl_c(*_args) -> None:
        print("\nCtrl+C - closing the windows ...")
        app.closeAllWindows()
        app.quit()

    signal.signal(signal.SIGINT, _close_on_ctrl_c)
    ctrl_c_timer = QTimer()
    ctrl_c_timer.timeout.connect(lambda: None)
    ctrl_c_timer.start(200)

    app.exec_()
    print("Window closed.")


if __name__ == "__main__":
    main()
