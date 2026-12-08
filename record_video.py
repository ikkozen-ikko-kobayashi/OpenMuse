"""Record webcam video in parallel with an OpenMuse EEG session.

Writes:
  - <output>            : the video file (mp4)
  - <output>_frames.csv : per-frame UTC timestamps (epoch seconds), the same
                          clock basis OpenMuse uses when recording raw BLE
                          packets (see OpenMuse.utils.get_utc_timestamp).

These per-frame timestamps (not just an assumed constant fps) are what let
you later align this video with the recorded EEG raw file frame-accurately,
even if the webcam's actual frame rate is not perfectly constant.

Usage:
    python record_video.py --output video_session.mp4
    python record_video.py --output video_session.mp4 --camera 0 --fps 30

Press 'q' in the preview window, or Ctrl+C in the terminal, to stop.
"""

import argparse
import csv
import sys
import time
from datetime import datetime, timezone

import cv2
import numpy as np

from background import BackgroundProcessor


def record_video(
    output: str,
    camera: int = 0,
    fps: float = 30.0,
    width: int | None = None,
    height: int | None = None,
    backend: str = "auto",
    background_mode: str = "none",
    background_image: str | None = None,
) -> None:
    frames_csv_path = _frames_csv_path(output)

    bg_processor = None
    if background_mode != "none":
        print(f"Loading background segmentation model ({background_mode}) ...")
        bg_processor = BackgroundProcessor(
            mode=background_mode, replacement_image_path=background_image
        )

    backend_flag = {
        "auto": cv2.CAP_ANY,
        "avfoundation": cv2.CAP_AVFOUNDATION,
    }[backend]
    cap = cv2.VideoCapture(camera, backend_flag)

    if not cap.isOpened():
        print(f"Error: could not open camera index {camera}.", file=sys.stderr)
        print(
            "If macOS just showed a camera-permission prompt, grant it and "
            "run this script again (the very first request is asynchronous "
            "and this attempt cannot wait for it). If it keeps failing, "
            "check System Settings > Privacy & Security > Camera and make "
            "sure Python/Terminal is enabled, and that no other app "
            "(Zoom, FaceTime, Photo Booth...) is currently using the camera.",
            file=sys.stderr,
        )
        sys.exit(1)

    # Only override the camera's default resolution/fps if explicitly asked -
    # forcing an unsupported combination is a common cause of all-black
    # frames on macOS/AVFoundation.
    if width is not None:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    if height is not None:
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    cap.set(cv2.CAP_PROP_FPS, fps)

    # The camera can take a moment to actually start delivering real (i.e.
    # non-black) frames after being opened, especially right after a
    # permission grant - warm it up until we see actual image content.
    warm_frame = None
    got_any_frame = False
    for _ in range(150):  # up to ~7.5s at ~50ms per attempt
        ok, candidate = cap.read()
        if ok and candidate is not None:
            got_any_frame = True
            if float(np.mean(candidate)) > 1.0:  # not (near-)all-black
                warm_frame = candidate
                break
        time.sleep(0.05)

    if warm_frame is None:
        cap.release()
        if got_any_frame:
            print(
                f"Error: camera index {camera} only delivered black frames.",
                file=sys.stderr,
            )
            print(
                "Try a different --camera index (e.g. --camera 1), make sure "
                "the lens isn't covered/blocked, confirm the camera works in "
                "another app (Photo Booth), and try --backend avfoundation "
                "or --width/--height with a resolution the camera supports "
                "(e.g. 640x480).",
                file=sys.stderr,
            )
        else:
            print(
                f"Error: camera index {camera} opened but never delivered a frame.",
                file=sys.stderr,
            )
            print(
                "Check System Settings > Privacy & Security > Camera, and "
                "that no other app is currently using the camera, then try "
                "again.",
                file=sys.stderr,
            )
        sys.exit(1)

    actual_h, actual_w = warm_frame.shape[:2]

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(output, fourcc, fps, (actual_w, actual_h))

    print(f"Recording to {output} ({actual_w}x{actual_h} @ requested {fps} fps)")
    print(f"Per-frame timestamps -> {frames_csv_path}")
    print("Press 'q' in the video window (or Ctrl+C here) to stop.")

    # The warm-up frame above is real data - count it as frame 0 instead of
    # throwing it away, and time everything relative to when it arrived.
    start_utc = datetime.now(timezone.utc)
    print(f"Recording start (UTC): {start_utc.isoformat()}")

    frame_count = 0
    pending_frame = warm_frame
    try:
        with open(frames_csv_path, "w", newline="") as f:
            csv_writer = csv.writer(f)
            csv_writer.writerow(["frame_index", "utc_timestamp"])

            while True:
                if pending_frame is not None:
                    ok, frame = True, pending_frame
                    pending_frame = None
                else:
                    ok, frame = cap.read()
                if not ok:
                    print("Warning: failed to read frame from camera.", file=sys.stderr)
                    break

                # Timestamp right after capture (before background
                # processing, which adds variable latency), matching when
                # the frame actually arrived (same UTC clock basis as
                # OpenMuse's raw recordings).
                ts = time.time()

                if bg_processor is not None:
                    frame = bg_processor.process(frame)

                writer.write(frame)
                csv_writer.writerow([frame_count, f"{ts:.6f}"])
                frame_count += 1

                elapsed = ts - start_utc.timestamp()
                cv2.putText(
                    frame,
                    f"frame {frame_count}  t={elapsed:6.2f}s",
                    (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 255, 0),
                    2,
                )
                cv2.imshow("OpenMuse video recording (press q to stop)", frame)

                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        writer.release()
        cv2.destroyAllWindows()
        if bg_processor is not None:
            bg_processor.close()

    end_utc = datetime.now(timezone.utc)
    duration = (end_utc - start_utc).total_seconds()
    print(
        f"Done. Wrote {frame_count} frames over {duration:.1f}s "
        f"(avg {frame_count / duration if duration > 0 else 0:.1f} fps) to {output}"
    )


def _frames_csv_path(output: str) -> str:
    if "." in output:
        base, _ext = output.rsplit(".", 1)
    else:
        base = output
    return f"{base}_frames.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        "-o",
        default=f"video_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4",
        help="Output video file path (default: video_<timestamp>.mp4)",
    )
    parser.add_argument("--camera", type=int, default=0, help="Camera index (default: 0)")
    parser.add_argument("--fps", type=float, default=30.0, help="Target FPS (default: 30)")
    parser.add_argument(
        "--width", type=int, default=None, help="Force frame width (default: camera's own default)"
    )
    parser.add_argument(
        "--height", type=int, default=None, help="Force frame height (default: camera's own default)"
    )
    parser.add_argument(
        "--backend",
        choices=["auto", "avfoundation"],
        default="auto",
        help="OpenCV capture backend (default: auto)",
    )
    parser.add_argument(
        "--background",
        choices=["none", "blur", "image"],
        default="none",
        help="Background effect applied to the recorded/previewed video (default: none)",
    )
    parser.add_argument(
        "--background-image",
        default=None,
        help="Replacement background image path (required if --background image)",
    )
    args = parser.parse_args()

    if args.background == "image" and not args.background_image:
        parser.error("--background image requires --background-image <path>")

    record_video(
        output=args.output,
        camera=args.camera,
        fps=args.fps,
        width=args.width,
        height=args.height,
        backend=args.backend,
        background_mode=args.background,
        background_image=args.background_image,
    )


if __name__ == "__main__":
    main()
