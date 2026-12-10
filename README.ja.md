# OpenMuse

> [!NOTE]
> このリポジトリは [DominiqueMakowski/OpenMuse](https://github.com/DominiqueMakowski/OpenMuse) の fork です。
> Muse の脳波の記録と並行して Web カメラの動画を録画し、両方を時刻を合わせて表示するツールを追加しています
> （`record_video.py`, `sync_view.py`, `spectrum_browser.py`, `background.py`, `list_cameras.py`, `eeg_frequency_analysis.py`）。
> また、`OpenMuse view` の表示を変えています：AUX チャンネルを表示せず、EEG を AF7・AF8・TP9・TP10 の順に並べ、チャンネル名に電極の位置（左額など）を日本語で添えています（Linux では Noto Sans CJK JP などの日本語フォントが必要です）。
> English: [README.md](README.md)
>
> **ライセンス：** fork 元は `pyproject.toml` で MIT ライセンスと表明していますが、LICENSE ファイルは含まれていません。
> この fork で追加した部分は MIT ライセンスで公開します（© 2026 Ikko Kobayashi）。
> `models/selfie_segmenter.tflite` は MediaPipe のモデルで、Apache License 2.0 で配布されています。

*The Open Python Muse S Athena EEG Decoder*

![CI](https://github.com/DominiqueMakowski/OpenMuse/actions/workflows/ci.yml/badge.svg)
![Muse S Athena](media/device.webp)

本ソフトウェアは、**Muse S Athena** ヘッドバンドからの信号の記録、LSL 経由のストリーミング、および可視化を可能にします。

> [!WARNING]  
> OpenMuse は InteraXon Inc の公式製品ではなく、同社との提携・後援もありません。保証は一切なく、研究目的のみの実験的ソフトウェアとしてご利用ください。

## ロードマップ

- [x] 生データをファイルに記録する
- [x] 生データを pandas DataFrame にデコードする
- [x] LSL 経由でデータをストリーミングする
- [x] ライブ LSL ストリームを可視化する
- [x] バッテリー信号をストリーミングし、ビジュアライザーにバッテリー残量を表示する
- [ ] 各信号の PSD 可視化の追加を検討する
- [ ] タイムスタンプ精度を実験的に検証する：時間ロックされた ERP が得られることを確認する
- [ ] 最適な PPG 信号抽出方法を検証する
- [ ] fNIRS 信号抽出方法を検証する



## インストール

このリポジトリは、Muse の脳波と Web カメラの動画を同時に記録し、時刻を合わせて表示するためのものです。リポジトリを `git clone` で取得し、次のどちらかの方法で環境を作ります。OpenMuse 本体（記録・ストリーミング・リアルタイム表示）も一緒に入ります。

> [!NOTE]
> 動画のツールを使わず、fork 元の OpenMuse だけを使う場合は、[fork 元の README](https://github.com/DominiqueMakowski/OpenMuse) の手順（`pip install https://github.com/DominiqueMakowski/OpenMuse/zipball/main`）で入れてください。

- **方法1：uv（おすすめ）** … Python 本体と必要なパッケージを、決まったバージョンでまとめて入れられます。OpenCV の重複も自動で防ぎます
- **方法2：pip** … 追加のツールなしで入れられます。インストール後に OpenCV の片付けが必要です

### 方法1：uv を使う（おすすめ）

**1. uv をインストールする（初回のみ）**

macOS：

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Windows（PowerShell）：

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

インストールしたら、ターミナルを開き直します。`uv --version` でバージョンが表示されれば成功です。

**2. リポジトリを取得する**

```bash
git clone https://github.com/ikkozen-ikko-kobayashi/OpenMuse.git
cd OpenMuse
```

**3. 環境を作る**

```bash
uv sync --extra video
```

- フォルダ内に `.venv` が作られ、OpenMuse 本体と動画ツール用のパッケージが入ります
- 必要なら Python 本体も自動で用意されます

**4. 確認する**

```bash
uv run python -c "import cv2, mediapipe; print('OK', cv2.__version__)"
```

`OK` とバージョンが表示されれば成功です。

**5. 使う**

コマンドの先頭に `uv run` を付けます（`.venv` を有効にする操作は不要です）。

```bash
uv run OpenMuse find
uv run python record_video.py --output session_video.mp4
uv run python sync_view.py --raw session_raw.txt --video session_video.mp4
```

### 方法2：pip を使う

Python 3.12 以上が必要です（`python3 --version` で確認できます。Windows では `python --version`）。

**1. リポジトリを取得する**

```bash
git clone https://github.com/ikkozen-ikko-kobayashi/OpenMuse.git
cd OpenMuse
```

**2. 仮想環境を作って有効にする**

macOS：

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Windows（PowerShell）：

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

プロンプトの先頭に `(.venv)` と表示されれば、有効になっています。Windows で「スクリプトの実行が無効」と表示された場合は、`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` を実行してから、もう一度試してください。

**3. パッケージを入れる**

```bash
pip install -e ".[video]"
```

**4. OpenCV を片付ける（必須）**

手順 3 で、OpenCV が2種類入ります。画面を表示できない版（`opencv-python-headless`）を削除し、画面を表示できる版（`opencv-contrib-python`）を入れ直します。

```bash
pip uninstall -y opencv-python-headless
pip install --force-reinstall --no-deps opencv-contrib-python
```

- 削除すると、共有している `cv2` も一緒に消えるため、2行目の入れ直しが必要です
- パッケージを更新・追加したあとも、OpenCV が2種類になっていないか確認してください（手順 5）

**5. 確認する**

macOS：

```bash
pip list | grep -i opencv
```

Windows（PowerShell）：

```powershell
pip list | findstr /i opencv
```

`opencv-contrib-python` の1行だけが表示されれば成功です。続けて、次のコマンドで `OK` とバージョンが表示されることを確認します。

```bash
python -c "import cv2, mediapipe; print('OK', cv2.__version__)"
```

**6. 使う**

新しいターミナルを開いたときは、手順 2 の有効にするコマンド（`source .venv/bin/activate` など）を実行してから使います。

```bash
OpenMuse find
python record_video.py --output session_video.mp4
python sync_view.py --raw session_raw.txt --video session_video.mp4
```

> [!NOTE]
> - `pip install opencv-python` は実行しないでください。OpenCV が重複し、録画中のプレビュー画面が表示されなくなることがあります（必要な OpenCV は、方法1・方法2の手順で入ります）。
> - 背景ぼかしに使う mediapipe が Intel 版の Mac に対応していないため、Intel 版の Mac ではインストールに失敗します（Apple Silicon の Mac と Windows は対応）。
> - pip で入るパッケージのバージョンは、インストールした日によって変わります。うまく動かない場合は、方法1（uv）を試してください。



## 使い方

パッケージをインストールしたあと、リポジトリのフォルダ（`OpenMuse`）で次のコマンドを使います。方法1（uv）で入れた場合は、各コマンドの先頭に `uv run` を付けます（例：`uv run OpenMuse find`）。方法2（pip）の場合は、`.venv` を有効にしてから実行します。

### Muse デバイスを探す

Muse S Athena ヘッドバンドの電源を入れ（前面に青いライトが点灯します）、次を実行します。

```powershell
OpenMuse find
```

近くにある Muse デバイスの MAC アドレスが表示されます。以降の手順のために、お使いのデバイスのアドレスを控えてください。

### データをファイルに記録する

```powershell
OpenMuse record --address <your-muse-address> --duration 60 --outfile data.txt
```

> [!TIP]
> 記録とストリーミングは、デフォルトで `--preset p1041` を使用し、全チャネルが有効になります。`--preset` 引数でプリセットを変更できます（後述のドキュメント済みプリセット一覧を参照）。



#### 記録したデータの読み込み

ファイルを記録したら、Python で次のように読み込めます。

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
> OpenMuse は [MNE-LSL](https://mne.tools/mne-lsl/) を使用しています。これは Lab Streaming Layer の C++ ライブラリに対する改良された Python バインディング `mne_lsl.lsl` であり、`pylsl` の代替です。

LSL 経由でデータをストリーミングするには、次を実行します。

```powershell
OpenMuse stream --address <your-muse-address>
```

チャネル群ごとに **個別の LSL ストリーム**（`Muse_EEG`、`Muse_ACCGYRO` など）が作成されます。

利用可能なオプションは次のとおりです。

- `--address`: Muse デバイスの MAC アドレス（必須）
- `--duration`: 記録時間（秒）。指定しない場合、ターミナルで Ctrl+C を押すまでストリーミングが続きます
- `--preset`: プリセット設定（デフォルト: 全チャネルの `p1041`）
- `--record`: 生 BLE パケットをファイルに記録する（任意）



### ライブストリームを可視化する

ストリーミング実行中に、別のターミナルを開いて次を実行します。

```powershell
OpenMuse view
```



### ハイパースキャン（複数デバイスの同時ストリーミング）

複数の Muse デバイスから同時に記録する場合（例: ハイパースキャン研究）:

1. **デバイスの検出**: すべての Muse ヘッドバンドの電源を入れ、`OpenMuse find` を実行して各デバイスの MAC アドレスを控えます。
2. **ストリーミングの開始**: 複数の MAC アドレスを渡すことで、複数デバイスから同時にストリーミングできます。

```powershell
OpenMuse stream --address 00:55:DA:B9:FA:20 00:55:DA:BB:CD:CD
```

単一プロセス内で全接続が並列に管理されます。LSL ストリームには各デバイス ID が付与されるため（例: `Muse-EEG (MAC1)`）、受信側で区別できます。

1. **可視化（任意）**: 複数デバイスがストリーミング中の場合、混乱を避けるため、ビューアはデフォルトで最初のデバイスのストリームのみを自動検出して表示します。特定のデバイスを表示するには、`--address` フィルタを使います。

```powershell
# 1台目のデバイスを表示
OpenMuse view --address 00:55:DA:B9:FA:20

# 2台目のデバイスを表示（別ターミナルで開く）
OpenMuse view --address 00:55:DA:BB:CD:CD
```

> [!NOTE]
> 複数デバイスがストリーミング中に `--address` 引数なしで `OpenMuse view` を実行すると、最初に検出されたデバイスが自動選択され、利用可能な全デバイスを列挙した警告メッセージが表示されます。

1. **LabRecorder で記録する**: [LabRecorder](https://github.com/labstreaminglayer/App-LabRecorder) を使い、すべてのストリームを XDF ファイルに記録します。各デバイスのストリーム（例: `Muse-EEG (00:55:DA:B9:FA:20)`、`Muse-EEG (00:55:DA:BB:CD:CD)` など）をすべて選択してください。



#### 複数デバイスの生データ記録（LSL の代替）

複数の MAC アドレスを渡すことで、複数の Muse デバイスから同時に生 BLE パケットを記録することもできます。

```powershell
OpenMuse record --address 00:55:DA:B9:FA:20 00:55:DA:BB:CD:CD --duration 60 --outfile data.txt
```

複数デバイスから記録する場合、ファイル名の衝突を避けるため、デバイスアドレスが自動的にファイル名に付加されます（例: `data_0055DAB9FA20.txt`、`data_0055DABBCDCD.txt`）。

## 技術詳細



### 仕様

Muse S Athena の仕様（[Muse 公式サイト](https://eu.choosemuse.com/products/muse-s-athena) より）:

- 無線接続: BLE 5.3、2.4 GHz
- EEG チャネル: 4 EEG チャネル（TP9、AF7、AF8、TP10）+ 4 増幅 Aux チャネル
  - サンプリングレート: 256 Hz
  - サンプル分解能: 14 bits / sample
- 加速度計: 3軸、52Hz、16ビット分解能、レンジ +/- 2G
- ジャイロスコープ: 3軸、52Hz、16ビット分解能、レンジ +/- 250dps
- PPG センサー: 3波長: IR（850nm）、Near-IR（730nm）、Red（660nm）、サンプリングレート 64 Hz、20ビット分解能
- fNIRS センサー: 5オプトードによる両側前頭皮質の血行動態、サンプリングレート 64 Hz、20ビット分解能



### プリセット


| プリセット                        | EEG  | Optics   | ACC/GYRO | Battery | Red LED |
| ---------------------------- | ---- | -------- | -------- | ------- | ------- |
| p20, p21, p50, p51, p60, p61 | EEG4 | —        | X        | X       | off     |
| p1034, p1043                 | EEG8 | Optics8  | X        | X       | bright  |
| p1044                        | EEG8 | Optics8  | X        | X       | dim     |
| p1035                        | EEG4 | Optics4  | X        | X       | dim     |
| p1041, p1042                 | EEG8 | Optics16 | X        | X       | bright  |
| p1045                        | EEG8 | Optics4  | X        | X       | dim     |
| p1046                        | EEG8 | Optics4  | X        | X       | —       |
| p4129                        | EEG8 | Optics4  | X        | X       | dim     |


*本表はデータ内のパケットシグネチャから導出したものです。他のプリセットも存在する可能性があります。*

### 謝辞

本プロジェクトは、通信プロトコルを特定した [amused-Py](https://github.com/Amused-EEG/amused-py) の成果と、データ構造を文書化した [AbosaSzakal のパーサー](https://github.com/AbosaSzakal/MuseAthenaDataformatParser) なしには実現できませんでした。