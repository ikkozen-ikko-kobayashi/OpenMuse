# OpenMuse

> [!NOTE]
> This is a fork of [DominiqueMakowski/OpenMuse](https://github.com/DominiqueMakowski/OpenMuse).
> It adds tools to record webcam video alongside a Muse EEG session and to view both time-synchronized
> (`record_session.py`, `record_video.py`, `sync_view.py`, `spectrum_browser.py`, `background.py`, `list_cameras.py`, `eeg_frequency_analysis.py`).
> It also changes `OpenMuse view`: AUX channels are hidden, EEG channels are ordered AF7, AF8, TP9, TP10,
> and their labels include the electrode position in Japanese (needs a Japanese font such as Noto Sans CJK JP on Linux).
> 日本語の説明は [README.ja.md](README.ja.md) をご覧ください。
>
> **License:** The upstream project declares the MIT License in `pyproject.toml`, but does not include a LICENSE file.
> The additions in this fork are released under the MIT License, © 2026 Ikko Kobayashi.
> For the scope of that license and how upstream files are included, see [NOTICE](NOTICE).
> `models/selfie_segmenter.tflite` is a MediaPipe model distributed under the Apache License 2.0.
> `backgrounds/sample.jpg` is cropped to 16:9 from a CC0 photo by Alina Kakshapati ([WordPress Photo Directory](https://wordpress.org/photos/photo/2346a53b34/)).

*The Open Python Muse S Athena EEG Decoder*

[![CI](https://github.com/ikkozen-ikko-kobayashi/OpenMuse/actions/workflows/ci.yml/badge.svg)](https://github.com/ikkozen-ikko-kobayashi/OpenMuse/actions/workflows/ci.yml)
[![Muse S Athena](media/device.webp)](https://eu.choosemuse.com/products/muse-s-athena)


This software allows recording, streaming via LSL and visualizing signals from the **Muse S Athena** headband.

> [!WARNING]  
> OpenMuse is NOT an official product of InteraXon Inc and is not affiliated with or endorsed by the company. It does not come with any warranty and should be considered an experimental software developed for research purposes only.

## Roadmap

- [x] Record raw data to a file
- [x] Decode raw data into a pandas DataFrame
- [x] Stream data over LSL
- [x] Visualise live LSL streams
- [x] Stream in battery signal and display battery level in visualizer
- [ ] Consider adding a visualization of the PSD of each signal
- [ ] Validate timestamping accuracy experimentally: confirm we get time-locked ERPs
- [ ] Validate the best PPG signal extraction method
- [ ] Validate fNIRS signal extraction method

## Installation

This repository records Muse EEG and webcam video together and plays them back on a shared timeline. Clone the repository and set up an environment with one of the methods below. OpenMuse itself (recording, streaming, and the live viewer) is installed at the same time.

> [!NOTE]
> To use upstream OpenMuse without the video tools, follow the [upstream README](https://github.com/DominiqueMakowski/OpenMuse) (`pip install https://github.com/DominiqueMakowski/OpenMuse/zipball/main`).

- **Method 1: uv (recommended).** Installs Python and the required packages at pinned versions. It also keeps the two OpenCV packages from being installed together.
- **Method 2: pip.** Needs no extra installer. After installation you must clean up OpenCV.

### Method 1: uv (recommended)

**1. Install uv (once)**

macOS:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Windows (PowerShell):

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Open a new terminal afterwards. `uv --version` printing a version means the install succeeded.

**2. Clone the repository**

```bash
git clone https://github.com/ikkozen-ikko-kobayashi/OpenMuse.git
cd OpenMuse
```

**3. Create the environment**

```bash
uv sync --extra video
```

- This creates `.venv` in the folder and installs OpenMuse plus the packages used by the video tools.
- Python itself is installed automatically if it is needed.

**4. Check**

```bash
uv run python -c "import cv2, mediapipe; print('OK', cv2.__version__)"
```

`OK` followed by a version means the install succeeded.

**5. Use**

Prefix each command with `uv run`. You do not need to activate `.venv`.

```bash
uv run OpenMuse find
uv run python record_session.py
uv run python sync_view.py
```

See [Record EEG and video together](#record-eeg-and-video-together).

### Method 2: pip

Python 3.12 or newer is required (`python3 --version`, or `python --version` on Windows).

**1. Clone the repository**

```bash
git clone https://github.com/ikkozen-ikko-kobayashi/OpenMuse.git
cd OpenMuse
```

**2. Create and activate a virtual environment**

macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

`(.venv)` at the start of the prompt means the environment is active. If Windows says that running scripts is disabled, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` and try again.

**3. Install the package**

```bash
pip install -e ".[video]"
```

**4. Clean up OpenCV (required)**

Step 3 installs two OpenCV packages. Remove the one that cannot show a window (`opencv-python-headless`) and reinstall the one that can (`opencv-contrib-python`).

```bash
pip uninstall -y opencv-python-headless
pip install --force-reinstall --no-deps opencv-contrib-python
```

- Uninstalling the headless package also removes the shared `cv2` module, so the second command is required.
- After you update or add packages, check again that only one OpenCV package is installed (step 5).

**5. Check**

macOS:

```bash
pip list | grep -i opencv
```

Windows (PowerShell):

```powershell
pip list | findstr /i opencv
```

Success is a single line for `opencv-contrib-python`. Then confirm that the next command prints `OK` and a version:

```bash
python -c "import cv2, mediapipe; print('OK', cv2.__version__)"
```

**6. Use**

In a new terminal, activate the environment from step 2 (`source .venv/bin/activate`, or the Windows equivalent) before running commands.

```bash
OpenMuse find
python record_session.py
python sync_view.py
```

See [Record EEG and video together](#record-eeg-and-video-together).

> [!NOTE]
> - Do not run `pip install opencv-python`. A second OpenCV package can stop the recording preview from opening. The OpenCV you need is installed by method 1 or method 2.
> - mediapipe, used for background blur, does not support Intel Macs, so installation fails there. Apple silicon Macs and Windows are supported.
> - Package versions installed with pip depend on the day you install them. If something does not work, try method 1 (uv).

## Record EEG and video together

Run these commands from the repository folder (`OpenMuse`). With method 1 (uv), prefix each command with `uv run` (for example, `uv run python record_session.py`). With method 2 (pip), activate `.venv` first.

### 1. First-time setup

**1-1. Find the camera number**

```bash
python list_cameras.py
```

- The script takes one picture from cameras 0 through 3 and saves each as `camera_<number>_<mode>.jpg`. Open the images to see which number is which camera (built-in camera, iPhone, and so on).
- Run it in the same conditions you will record in: lights on, camera pointed at you.
- How to read the output:
  - `OK -> camera_1_auto.jpg`: the picture was taken. Open it and see what it shows.
  - `opened but no non-black frame`: the camera exists, but only a black image arrived (the iPhone is asleep, the lens is covered, and so on).
  - `could not open` / `out device of bound`: there is no camera at that number. This is normal.
  - `not authorized to capture video`: camera access is not allowed. On macOS, turn on the terminal app under System Settings, Privacy & Security, Camera.
- The pictures show the room and your face. Delete them after you have checked (`camera_*.jpg` is ignored by git).

**1-2. Create the config file**

Write the device address and the camera number once, in a config file.

macOS:

```bash
cp session_config.example.toml session_config.toml
```

Windows (PowerShell):

```powershell
copy session_config.example.toml session_config.toml
```

Open `session_config.toml` in a text editor and change these three fields to match your setup.

```toml
address = "<address printed by OpenMuse find>"     # for example 00:55:DA:B9:FA:20
camera = 1                                          # the number from step 1-1
background = "image"                                # none / blur / image
```

`background` is one of these three:

```toml
# Leave the background as it is
background = "none"
```

```toml
# Blur the background. No image file is needed
background = "blur"
```

```toml
# Replace the background with the sample image backgrounds/sample.jpg
background = "image"
```

To use an image of your own, add a `background_image` line (see step 1-3).

- `session_config.toml` is ignored by git, so your address is not published.

**1-3. Use your own background image (optional)**

- If you set only `background = "image"`, the sample image `backgrounds/sample.jpg` is used (a houseplant by a window, cropped to 16:9 from a [CC0 photo](https://wordpress.org/photos/photo/2346a53b34/) by Alina Kakshapati).
- To use your own image, put it in `backgrounds/` and add a `background_image` line to `session_config.toml` with that path. Images you add under `backgrounds/` are not committed.

  ```toml
  background = "image"
  background_image = "backgrounds/my_room.jpg"
  ```

- The image is stretched to the size of the camera picture. To avoid distortion, use a **widescreen (16:9) image that matches the camera**, such as 1920×1080.
- If the image comes from a stock site, check its terms before you publish a recording that contains it.

### 2. Record

```bash
python record_session.py
```

One command starts all three of these:

1. EEG streaming and recording (it connects to the Muse and waits until data arrives)
2. The live raw waveforms (`OpenMuse view`)
3. Video recording (a preview window opens)

To stop, press `q` in the video window or Ctrl+C in the terminal. All three stop together, and the terminal then prints the save location and the command to play the recording back.

Each recording is saved in a folder named with the start time, down to the second.

```
recordings/
  2026-12-10_153012/
    eeg.txt            ← EEG
    video.mp4          ← video
    video_frames.csv   ← timestamp of each video frame (used for sync)
    stream.log         ← EEG recording output
    view.log           ← waveform viewer output
    video.log          ← video recording output
```

- If something fails, read the log files.
- **When several Muse headbands are on the same network:** the EEG stream (LSL) is visible to other computers on that network. If someone nearby is recording at the same time, the "data has arrived" check and the waveform view (`OpenMuse view`) can pick up their Muse. Check that "Device:" at the top of the waveform window is your address. The saved file (`eeg.txt`) is from the Muse address in your config.
- You can add a note to the folder name afterwards so you can tell recordings apart (for example, `2026-12-10_153012_reading`).
- `recordings/` is ignored by git.

### 3. Play back

Play the most recent recording:

```bash
python sync_view.py
```

Play a specific recording (the folder name can be completed with Tab):

```bash
python sync_view.py recordings/2026-12-10_153012
```

You can also pass the files directly (for a recording made without `record_session.py`):

```bash
python sync_view.py --raw session_raw.txt --video session_video.mp4
```

### Messages you may see

- **"No video frame for primary data" at the start of playback:** EEG recording starts first, so this is the time before the video begins. Move a little later on the waveform display and the video appears.
- **"The video timestamps start over a second…" during playback:** a notice that the EEG and video start or end more than one second apart. It happens for the same reason as above, and sync is unaffected.
- **The mp4 looks fast when played on its own:** background processing can bring the recording down to about 15 frames per second. Each frame's time is stored in `video_frames.csv`, so playback with `sync_view.py` stays in sync.

<details>
<summary>Record manually in three terminals</summary>

This starts each part yourself, without `record_session.py`. Each time you open a terminal, move to the repository folder and, for method 2 (pip), activate `.venv` (for method 1 (uv), prefix each command with `uv run` instead).

```bash
cd OpenMuse
source .venv/bin/activate
```

(On Windows, run `.venv\Scripts\Activate.ps1`.)

Create the output folder first. The name below is an example.

```bash
mkdir -p recordings/2026-12-10_153012
```

**Terminal 1: stream and record EEG**

```bash
OpenMuse stream --address <your-muse-address> --record recordings/2026-12-10_153012/eeg.txt
```

**Terminal 2: show the raw waveforms** (run this after terminal 1 has connected)

```bash
OpenMuse view
```

**Terminal 3: record video**

```bash
python record_video.py --output recordings/2026-12-10_153012/video.mp4 --camera 1 --background image --background-image backgrounds/sample.jpg
```

- `--camera`: the number from step 1-1
- `--background`: `none` (unchanged) / `blur` / `image` (replace with a picture)
- `--background-image`: the image used when the background is `image` (required for `image`)

**Stop:** press `q` in the video window of terminal 3, then Ctrl+C in terminal 1. Close the waveform window of terminal 2.

**Play back**

```bash
python sync_view.py recordings/2026-12-10_153012
```

</details>

## Usage

After installing the package, run the following commands from the repository folder (`OpenMuse`). With method 1 (uv), prefix each command with `uv run` (for example, `uv run OpenMuse find`). With method 2 (pip), activate `.venv` first.

### Find Muse devices

Power up the Muse S Athena headband (a blue light should appear on the front) and run:

```powershell
OpenMuse find
```

This will print the MAC addresses of nearby Muse devices. Note the address of your device for the next steps.


### Record data to a file

```powershell
OpenMuse record --address <your-muse-address> --duration 60 --outfile data.txt
```

> [!TIP]
> By default, recording and streaming use the `--preset p1041`, which enables all channels. You can change the preset using the `--preset` argument (see below for the list of documented presets).

#### Loading Recorded Data

Once your file is recorded, you can load it in Python using:

```python
import pandas as pd
import OpenMuse 

with open("data.txt", "r", encoding="utf-8") as f:
    messages = f.readlines()
data = OpenMuse.decode_rawdata(messages)

# Plot Movement Data
data["ACCGYRO"].plot(
    x="time",
    y=["ACC_X", "ACC_Y", "ACC_Z", "GYRO_X", "GYRO_Y", "GYRO_Z"],
    subplots=True
)
```

![](./media/example_accgyro.png)

### Lab Streaming Layer (LSL)

> [!NOTE]  
> OpenMuse uses [MNE-LSL](https://mne.tools/mne-lsl/), an improved python-binding for the Lab Streaming Layer C++ library, `mne_lsl.lsl`, replacing `pylsl`.

To stream data over LSL, use:

```powershell
OpenMuse stream --address <your-muse-address>
```

This creates **separate LSL streams** for groups of channels (`Muse_EEG`,  `Muse_ACCGYRO`, etc.).

The following options are available:
- `--address`: The MAC address of your Muse device (required)
- `--duration`: Duration of the recording in seconds (if not specified, streaming will continue until you press Ctrl+C in the terminal)
- `--preset`: Preset configuration (default: `p1041` for all channels)
- `--record`: Record raw BLE packets to a file (optional)

### Visualize Live Streams

To visualize live LSL streams, open a new terminal (while the streaming is running) and run:

```powershell
OpenMuse view
```

### Hyperscanning (Multiple Devices Streaming)

To record from multiple Muse devices simultaneously (e.g., for hyperscanning studies):

1. **Discover devices**: Power on all Muse headbands and run `OpenMuse find` to note down each device's MAC address.

2. **Start streaming**: You can stream from multiple devices simultaneously by passing multiple MAC addresses:

```powershell
OpenMuse stream --address 00:55:DA:B9:FA:20 00:55:DA:BB:CD:CD
```

This will manage all connections in parallel within a single process. LSL streams will be named with their respective device IDs (e.g., `Muse-EEG (MAC1)`), allowing you to distinguish them on the receiving end.

3. **Visualize (optional)**: When multiple devices are streaming, the viewer will automatically detect and display streams from only the first device by default to avoid confusion. To view a specific device, use the `--address` filter:

```powershell
# View first device
OpenMuse view --address 00:55:DA:B9:FA:20

# View second device (open in a separate terminal)
OpenMuse view --address 00:55:DA:BB:CD:CD
```

> [!NOTE]
> If you run `OpenMuse view` without the `--address` argument when multiple devices are streaming, it will automatically select the first detected device and display a warning message listing all available devices.

4. **Record with LabRecorder**: Use [LabRecorder](https://github.com/labstreaminglayer/App-LabRecorder) to record all streams to an XDF file. Select all the streams from your devices (e.g., `Muse-EEG (00:55:DA:B9:FA:20)`, `Muse-EEG (00:55:DA:BB:CD:CD)`, etc.).

#### Multi-Device Raw Recording (Alternative to LSL)

You can also do raw BLE packet recordings from multiple Muse devices simultaneously by passing multiple MAC addresses:

```powershell
OpenMuse record --address 00:55:DA:B9:FA:20 00:55:DA:BB:CD:CD --duration 60 --outfile data.txt
```

When recording from multiple devices, the device address will be automatically appended to the filename to avoid collisions (e.g., `data_0055DAB9FA20.txt`, `data_0055DABBCDCD.txt`).

## Technical Details

### Specs

Muse S Athena specs (From the [Muse website](https://eu.choosemuse.com/products/muse-s-athena)):
- Wireless Connection: BLE 5.3, 2.4 GHz
- EEG Channels: 4 EEG channels (TP9, AF7, AF8, TP10) + 4 amplified Aux channels
  - Sample Rate: 256 Hz
  - Sample Resolution: 14 bits / sample
- Accelerometer: Three-axis at 52Hz, 16-bit resolution, range +/- 2G
- Gyroscope: Three-axis at 52Hz, 16-bit resolution, range +/- 250dps
- PPG Sensor: Triple wavelength: IR (850nm), Near-IR (730nm), Red (660nm), 64 Hz sample rate, 20-bit resolution
- fNIRS Sensor: 5-optode bilateral frontal cortex hemodynamics, 64 Hz sample rate, 20-bit resolution

### Presets

| Presets                                 | EEG   | Optics   | ACC/GYRO | Battery | Red LED |
|-----------------------------------------|:-----:|:--------:|:--------:|:-------:|:--------|
| p20, p21, p50, p51, p60, p61            | EEG4  |   —      |    X     |    X    |   off   |
| p1034, p1043                            | EEG8  | Optics8  |    X     |    X    | bright  |
| p1044                                   | EEG8  | Optics8  |    X     |    X    |  dim    |
| p1035                                   | EEG4  | Optics4  |    X     |    X    |  dim    |
| p1041, p1042                            | EEG8  | Optics16 |    X     |    X    | bright  |
| p1045                                   | EEG8  | Optics4  |    X     |    X    |  dim    |
| p1046                                   | EEG8  | Optics4  |    X     |    X    |   —     |
| p4129                                   | EEG8  | Optics4  |    X     |    X    |  dim    |

*Table derived from the signature of the data packets present in the data. More presets could exist.*

### Acknowledgements

This project would not have been possible without the breakthroughs of [amused-Py](https://github.com/Amused-EEG/amused-py) that identified the communication protocol and [AbosaSzakal's parser](https://github.com/AbosaSzakal/MuseAthenaDataformatParser) who documented the data structure.
