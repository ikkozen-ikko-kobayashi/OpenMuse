"""Record one EEG + video session with a single command (macOS and Windows).

Usage:
    python record_session.py

What it does:
  1. Creates recordings/<YYYY-MM-DD_HHMMSS>/ named after the start time.
  2. Starts `OpenMuse stream --record` (EEG -> eeg.txt).
  3. Once EEG data is arriving, starts `OpenMuse view` (live waveforms) and
     record_video.py (video.mp4 + video_frames.csv) at the same time.
  4. Press q in the video window (or Ctrl+C here) to stop. Every process gets
     the same signal as pressing Ctrl+C, so files are closed cleanly.

Each process's output goes to a log file in the session folder
(stream.log, view.log, video.log). Device address, camera and background
settings are read from session_config.toml (copy session_config.example.toml).
"""

import os
import signal
import subprocess
import sys
import time
import tomllib
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent
CONFIG_PATH = REPO / "session_config.toml"
EXAMPLE_PATH = REPO / "session_config.example.toml"
RECORDINGS_DIR = REPO / "recordings"
DEFAULT_BACKGROUND_IMAGE = "backgrounds/sample.jpg"
IS_WINDOWS = os.name == "nt"

EEG_WAIT_SEC = 60  # how long to wait for the Muse to connect and send data
STOP_WAIT_SEC = 10  # how long each process gets to shut down cleanly
VIEW_EARLY_EXIT_SEC = 10  # live view ending sooner than this = it failed to start

# Runs inside each child process. On Windows, Ctrl+Break is the only signal
# we can send to one specific process, so turn it into KeyboardInterrupt -
# the same thing Ctrl+C does - and the child cleans up (closes its files).
_CHILD_BOOT = """
import runpy, signal, sys
if hasattr(signal, "SIGBREAK"):
    signal.signal(signal.SIGBREAK, signal.default_int_handler)
target, sys.argv = sys.argv[1], sys.argv[1:]
if target == "OpenMuse":
    from OpenMuse.cli import main
    sys.exit(main())
runpy.run_path(target, run_name="__main__")
"""


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        copy_cmd = "copy" if IS_WINDOWS else "cp"
        sys.exit(
            f"Settings file not found: {CONFIG_PATH.name}\n"
            f"Create it from the example and edit it:\n"
            f"    {copy_cmd} {EXAMPLE_PATH.name} {CONFIG_PATH.name}"
        )
    with open(CONFIG_PATH, "rb") as f:
        config = tomllib.load(f)

    if not config.get("address"):
        sys.exit(
            f"Set 'address' in {CONFIG_PATH.name}. "
            "Run `OpenMuse find` to get your Muse's address."
        )
    background = config.get("background", "none")
    if background not in ("none", "blur", "image"):
        sys.exit(f"'background' must be none, blur or image (got {background!r}).")
    if background == "image":
        image = Path(config.get("background_image") or DEFAULT_BACKGROUND_IMAGE)
        if not image.is_absolute():
            image = REPO / image
        if not image.is_file():
            sys.exit(f"Background image not found: {image}")
        config["background_image"] = str(image)
    return config


def start_child(args: list[str], log_path: Path) -> subprocess.Popen:
    """Start `python <args>` in its own process group, output to log_path."""
    kwargs = {}
    if IS_WINDOWS:
        # Also keeps Ctrl+C in this terminal from reaching the child directly.
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    log = open(log_path, "w", encoding="utf-8")
    env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
    return subprocess.Popen(
        [sys.executable, "-c", _CHILD_BOOT, *args],
        cwd=REPO,
        stdout=log,
        stderr=subprocess.STDOUT,
        env=env,
        **kwargs,
    )


def interrupt(proc: subprocess.Popen) -> None:
    """Send the equivalent of Ctrl+C to one child."""
    if proc.poll() is None:
        proc.send_signal(signal.CTRL_BREAK_EVENT if IS_WINDOWS else signal.SIGINT)


def stop(name: str, proc: subprocess.Popen | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    print(f"  stopping {name} ...")
    interrupt(proc)
    try:
        proc.wait(STOP_WAIT_SEC)
    except subprocess.TimeoutExpired:
        print(f"  {name} did not stop in {STOP_WAIT_SEC}s - terminating it.")
        proc.terminate()
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.kill()


def wait_for_eeg(stream: subprocess.Popen, eeg_path: Path) -> bool:
    """Wait until the EEG LSL stream exists and raw data is being written."""
    from mne_lsl.lsl import resolve_streams

    deadline = time.monotonic() + EEG_WAIT_SEC
    while time.monotonic() < deadline:
        if stream.poll() is not None:
            return False
        has_stream = any(
            info.name.startswith("Muse-EEG") for info in resolve_streams(timeout=1.0)
        )
        if has_stream and eeg_path.exists() and eeg_path.stat().st_size > 0:
            return True
    return False


def display_path(path: Path) -> Path:
    """Path relative to the repository when possible (shorter to type)."""
    try:
        return path.relative_to(REPO)
    except ValueError:
        return path


def show_log_tail(log_path: Path, lines: int = 15) -> None:
    text = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    print(f"--- last lines of {log_path.name} ---")
    for line in text[-lines:]:
        print(f"  {line}")


def main() -> None:
    config = load_config()

    session_dir = RECORDINGS_DIR / datetime.now().strftime("%Y-%m-%d_%H%M%S")
    session_dir.mkdir(parents=True)
    eeg_path = session_dir / "eeg.txt"
    video_path = session_dir / "video.mp4"
    print(f"Session folder: {display_path(session_dir)}")

    video_args = [
        str(REPO / "record_video.py"),
        "--output", str(video_path),
        "--camera", str(config.get("camera", 0)),
        "--background", config.get("background", "none"),
    ]
    if config.get("background") == "image":
        video_args += ["--background-image", config["background_image"]]

    stream = view = video = None
    try:
        print("Connecting to the Muse and starting EEG recording ...")
        stream = start_child(
            ["OpenMuse", "stream", "--address", config["address"],
             "--record", str(eeg_path)],
            session_dir / "stream.log",
        )
        if not wait_for_eeg(stream, eeg_path):
            print("EEG data did not arrive. Is the Muse on and nearby?")
            stop("EEG stream", stream)
            show_log_tail(session_dir / "stream.log")
            sys.exit(1)

        print("EEG is arriving. Starting the live view and the video recording ...")
        view = start_child(["OpenMuse", "view"], session_dir / "view.log")
        view_started = time.monotonic()
        view_checked = False
        video = start_child(video_args, session_dir / "video.log")
        print("Recording. Press q in the video window (or Ctrl+C here) to stop.")

        while True:
            if not view_checked and view.poll() is not None:
                view_checked = True
                if time.monotonic() - view_started < VIEW_EARLY_EXIT_SEC:
                    print("The live view closed right after starting "
                          "(recording continues).")
                    show_log_tail(session_dir / "view.log")
            if video.poll() is not None:
                if video.returncode != 0:
                    print("Video recording stopped with an error.")
                    show_log_tail(session_dir / "video.log")
                break
            if stream.poll() is not None:
                print("EEG stream stopped (Muse disconnected?).")
                show_log_tail(session_dir / "stream.log")
                break
            time.sleep(0.5)
    except KeyboardInterrupt:
        print()
    finally:
        # Ignore further Ctrl+C while stopping: an interrupted shutdown would
        # leave the children (in their own sessions) running, e.g. the EEG
        # stream holding on to the Muse's Bluetooth connection.
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        if stream is not None:
            print("Stopping (Ctrl+C is ignored until everything has stopped) ...")
        # Video first and EEG last, so the EEG covers the whole video.
        stop("video recording", video)
        stop("live view", view)
        stop("EEG stream", stream)

    print(f"\nSaved to {display_path(session_dir)}:")
    for path in sorted(session_dir.iterdir()):
        print(f"  {path.name:<18} {path.stat().st_size / 1e6:8.1f} MB")
    if video_path.exists() and video_path.stat().st_size > 0:
        python = "uv run python" if "UV" in os.environ else "python"
        print(f"\nPlay it back with:\n    {python} sync_view.py {display_path(session_dir)}")
    else:
        print("\nNo video was recorded, so there is nothing to play back.")


if __name__ == "__main__":
    main()
