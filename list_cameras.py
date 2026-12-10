"""Diagnostic: snapshot every camera index/backend combo so we can tell them
apart by looking at the actual image, instead of guessing from index numbers
(OpenCV's own device ordering doesn't always match `ffmpeg -list_devices`).

Usage:
    python list_cameras.py

Writes camera_<index>_<backend>.jpg for each index 0..3 x backend
{auto, avfoundation} that successfully delivers a non-black frame within a
few seconds. Each snapshot is taken after the camera's auto exposure has
settled (up to ~3s more), so it is bright enough to recognise. Open the resulting jpg files (Finder / Preview) to see which
index+backend is the MacBook's built-in FaceTime camera vs the iPhone.
"""

import time

import cv2
import numpy as np

INDICES = [0, 1, 2, 3]
BACKENDS = {
    "auto": cv2.CAP_ANY,
    "avfoundation": cv2.CAP_AVFOUNDATION,
}


SETTLE_MAX_SEC = 3.0  # longest we wait for auto exposure to settle
SETTLE_DELTA = 1.0  # mean brightness change (0-255) still counted as "stable"
SETTLE_FRAMES = 5  # consecutive stable frames needed


def _wait_for_auto_exposure(cap: cv2.VideoCapture, frame: np.ndarray) -> np.ndarray:
    """Keep reading until brightness stops changing, and return the last frame.

    Right after opening, cameras start dark and ramp up their auto exposure
    over a second or two, so the first non-black frame is usually far too
    dark to recognise anything in.
    """
    prev_mean = float(np.mean(frame))
    stable = 0
    deadline = time.monotonic() + SETTLE_MAX_SEC
    while time.monotonic() < deadline and stable < SETTLE_FRAMES:
        ok, candidate = cap.read()
        if not ok or candidate is None:
            time.sleep(0.05)
            continue
        mean = float(np.mean(candidate))
        stable = stable + 1 if abs(mean - prev_mean) < SETTLE_DELTA else 0
        prev_mean = mean
        frame = candidate
    return frame


def try_snapshot(index: int, backend_name: str, backend_flag: int) -> None:
    cap = cv2.VideoCapture(index, backend_flag)
    if not cap.isOpened():
        print(f"[{index}/{backend_name}] could not open.")
        cap.release()
        return

    frame = None
    for _ in range(100):  # up to ~5s
        ok, candidate = cap.read()
        if ok and candidate is not None and float(np.mean(candidate)) > 1.0:
            frame = candidate
            break
        time.sleep(0.05)

    if frame is None:
        cap.release()
        print(f"[{index}/{backend_name}] opened but no non-black frame within 5s.")
        return

    frame = _wait_for_auto_exposure(cap, frame)
    cap.release()

    h, w = frame.shape[:2]
    out_path = f"camera_{index}_{backend_name}.jpg"
    cv2.imwrite(out_path, frame)
    print(f"[{index}/{backend_name}] OK -> {out_path} ({w}x{h}, mean={np.mean(frame):.1f})")


def main() -> None:
    for index in INDICES:
        for backend_name, backend_flag in BACKENDS.items():
            try_snapshot(index, backend_name, backend_flag)


if __name__ == "__main__":
    main()
