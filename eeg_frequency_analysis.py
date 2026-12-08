"""
Muse S Athena 生データ -> 周波数解析 (PSD / 帯域パワー / 時間変化)

使い方:
    python eeg_frequency_analysis.py data_2026-09-08_01.txt

必要なもの: OpenMuse, mne, numpy, pandas, matplotlib
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mne
import numpy as np

import OpenMuse

# ---------------------------------------------------------------- 設定
SFREQ = 256.0            # Muse S Athena の EEG サンプリングレート
LINE_FREQ = 50.0         # 東日本の電源周波数 (西日本なら 60.0)
CHANNELS = ["EEG_TP9", "EEG_AF7", "EEG_AF8", "EEG_TP10"]
BANDS = {
    "delta": (1, 4),
    "theta": (4, 8),
    "alpha": (8, 13),
    "beta": (13, 30),
    "gamma": (30, 45),
}
BAND_COLORS = ["#5B7FBD", "#6FA8A0", "#D9A441", "#C9705B", "#8E7AB5"]

# ---------------------------------------------------------------- 1. 読み込み
def load_raw(path):
    """OpenMuse のログファイル -> MNE Raw オブジェクト"""
    with open(path, "r", encoding="utf-8") as f:
        messages = f.readlines()
    data = OpenMuse.decode_rawdata(messages)
    eeg = data["EEG"]

    # MNE は V 単位。Muse は uV なので 1e-6 を掛ける
    arr = eeg[CHANNELS].to_numpy().T * 1e-6

    info = mne.create_info(
        ch_names=["TP9", "AF7", "AF8", "TP10"],
        sfreq=SFREQ,
        ch_types="eeg",
    )
    raw = mne.io.RawArray(arr, info, verbose="ERROR")
    raw.set_montage("standard_1020", on_missing="warn", verbose="ERROR")
    return raw


# ---------------------------------------------------------------- 2. 前処理
def preprocess(raw):
    raw = raw.copy()
    raw.notch_filter(LINE_FREQ, verbose="ERROR")          # 電源ノイズ除去
    raw.filter(l_freq=1.0, h_freq=45.0, verbose="ERROR")  # 帯域制限
    return raw


# ---------------------------------------------------------------- 3. PSD と帯域パワー
def band_powers(raw, fmin=1, fmax=45):
    """Welch 法で PSD を出し、周波数帯ごとに積分する"""
    spectrum = raw.compute_psd(
        method="welch",
        fmin=fmin,
        fmax=fmax,
        n_fft=int(SFREQ * 4),      # 4 秒窓 = 0.25 Hz 分解能
        n_overlap=int(SFREQ * 2),
        verbose="ERROR",
    )
    psds, freqs = spectrum.get_data(return_freqs=True)  # (ch, freq) V^2/Hz

    abs_power = {}
    for name, (lo, hi) in BANDS.items():
        mask = (freqs >= lo) & (freqs < hi)
        # 台形積分 -> 絶対パワー
        abs_power[name] = np.trapezoid(psds[:, mask], freqs[mask], axis=1)

    total = np.sum(list(abs_power.values()), axis=0)
    rel_power = {k: v / total for k, v in abs_power.items()}
    return freqs, psds, abs_power, rel_power


def band_power_timecourse(raw, win_sec=4.0, step_sec=1.0):
    """スライディング窓で帯域パワーの時間変化を出す"""
    x = raw.get_data()
    n_win, n_step = int(win_sec * SFREQ), int(step_sec * SFREQ)
    times, series = [], {k: [] for k in BANDS}

    for start in range(0, x.shape[1] - n_win + 1, n_step):
        seg = x[:, start : start + n_win]
        psd, freqs = mne.time_frequency.psd_array_welch(
            seg, sfreq=SFREQ, fmin=1, fmax=45, n_fft=n_win, verbose="ERROR"
        )
        tot = np.trapezoid(psd, freqs, axis=1)
        for name, (lo, hi) in BANDS.items():
            m = (freqs >= lo) & (freqs < hi)
            series[name].append(np.mean(np.trapezoid(psd[:, m], freqs[m], axis=1) / tot))
        times.append((start + n_win / 2) / SFREQ)

    return np.array(times), {k: np.array(v) for k, v in series.items()}


# ---------------------------------------------------------------- 4. 作図
def plot_all(freqs, psds, rel_power, times, series, out_png):
    ch_names = ["TP9", "AF7", "AF8", "TP10"]
    fig = plt.figure(figsize=(14, 9))
    gs = fig.add_gridspec(2, 2, height_ratios=[1, 1], hspace=0.32, wspace=0.22)

    # (1) PSD
    ax = fig.add_subplot(gs[0, 0])
    for i, ch in enumerate(ch_names):
        ax.semilogy(freqs, psds[i] * 1e12, label=ch, lw=1.2)
    for (lo, hi), c, name in zip(BANDS.values(), BAND_COLORS, BANDS):
        ax.axvspan(lo, hi, color=c, alpha=0.12)
        ax.text((lo + hi) / 2, ax.get_ylim()[1], name, ha="center", va="top", fontsize=8)
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel("PSD (uV^2/Hz)")
    ax.set_title("Power Spectral Density (Welch)")
    ax.legend(fontsize=8)

    # (2) 相対帯域パワー
    ax = fig.add_subplot(gs[0, 1])
    width, xs = 0.15, np.arange(len(BANDS))
    for i, ch in enumerate(ch_names):
        vals = [rel_power[b][i] for b in BANDS]
        ax.bar(xs + i * width, vals, width, label=ch)
    ax.set_xticks(xs + width * 1.5)
    ax.set_xticklabels(list(BANDS))
    ax.set_ylabel("Relative power")
    ax.set_title("Relative Band Power")
    ax.legend(fontsize=8)

    # (3) 帯域パワーの時間変化
    ax = fig.add_subplot(gs[1, :])
    for (name, v), c in zip(series.items(), BAND_COLORS):
        ax.plot(times, v, label=name, color=c, lw=1.4)
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Relative power (4ch mean)")
    ax.set_title("Band Power over Time (4s window / 1s step)")
    ax.legend(ncol=5, fontsize=9)

    fig.savefig(out_png, dpi=130, bbox_inches="tight")
    print(f"saved: {out_png}")


# ---------------------------------------------------------------- main
if __name__ == "__main__":
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "data_2026-09-08_01.txt")
    raw = preprocess(load_raw(path))
    print(f"{raw.n_times / SFREQ:.1f} s / {len(raw.ch_names)} ch @ {SFREQ:.0f} Hz")

    freqs, psds, abs_p, rel_p = band_powers(raw)
    for b in BANDS:
        vals = " ".join(f"{v*100:5.1f}%" for v in rel_p[b])
        print(f"{b:>6}: {vals}   (TP9 AF7 AF8 TP10)")

    times, series = band_power_timecourse(raw)
    plot_all(freqs, psds, rel_p, times, series, path.with_suffix(".png").name)
