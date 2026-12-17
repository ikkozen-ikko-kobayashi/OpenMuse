# OpenMuse

> [!NOTE]
> このリポジトリは [DominiqueMakowski/OpenMuse](https://github.com/DominiqueMakowski/OpenMuse) の fork です。
> Muse の脳波の記録と並行して Web カメラの動画を録画し、両方を時刻を合わせて表示するツールを追加しています
> （`record_session.py`, `record_video.py`, `sync_view.py`, `spectrum_browser.py`, `background.py`, `list_cameras.py`, `eeg_frequency_analysis.py`）。
> また、`OpenMuse view` の表示を変えています：AUX チャンネルを表示せず、EEG を AF7・AF8・TP9・TP10 の順に並べ、チャンネル名に電極の位置（左額など）を日本語で添えています（Linux では Noto Sans CJK JP などの日本語フォントが必要です）。
> English: [README.md](README.md)
>
> **ライセンス：** fork 元は `pyproject.toml` で MIT ライセンスと表明していますが、LICENSE ファイルは含まれていません。
> この fork で追加した部分は MIT ライセンスで公開します（© 2026 Ikko Kobayashi）。
> その範囲と upstream の扱いは [NOTICE](NOTICE) を参照してください。
> `models/selfie_segmenter.tflite` は MediaPipe のモデルで、Apache License 2.0 で配布されています。
> `backgrounds/sample.jpg` は、Alina Kakshapati さんの写真（[WordPress 写真ディレクトリ](https://wordpress.org/photos/photo/2346a53b34/)、CC0）を 16:9 に切り抜いたものです。

*The Open Python Muse S Athena EEG Decoder*

![CI](https://github.com/ikkozen-ikko-kobayashi/OpenMuse/actions/workflows/ci.yml/badge.svg)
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
uv run python record_session.py
uv run python sync_view.py
```

詳しくは「[脳波と動画を同時に記録して再生する](#脳波と動画を同時に記録して再生する)」を見てください。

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
python record_session.py
python sync_view.py
```

詳しくは「[脳波と動画を同時に記録して再生する](#脳波と動画を同時に記録して再生する)」を見てください。

> [!NOTE]
> - `pip install opencv-python` は実行しないでください。OpenCV が重複し、録画中のプレビュー画面が表示されなくなることがあります（必要な OpenCV は、方法1・方法2の手順で入ります）。
> - 背景ぼかしに使う mediapipe が Intel 版の Mac に対応していないため、Intel 版の Mac ではインストールに失敗します（Apple Silicon の Mac と Windows は対応）。
> - pip で入るパッケージのバージョンは、インストールした日によって変わります。うまく動かない場合は、方法1（uv）を試してください。



## 脳波と動画を同時に記録して再生する

リポジトリのフォルダ（`OpenMuse`）で実行します。方法1（uv）で入れた場合は、各コマンドの先頭に `uv run` を付けます（例：`uv run python record_session.py`）。方法2（pip）の場合は、`.venv` を有効にしてから実行します。

### 1. 初回の準備

**1-1. カメラの番号を調べる**

```bash
python list_cameras.py
```

- 番号 0〜3 のカメラで1枚ずつ撮影し、`camera_<番号>_<方式>.jpg` としてフォルダに保存します。画像を開けば、どの番号がどのカメラか（内蔵カメラ、iPhone など）が分かります
- 録画するときと同じ状態（照明をつけ、カメラを自分に向ける）で実行してください
- 表示の読み方：
  - `OK -> camera_1_auto.jpg`：撮影できた。画像で何が写っているかを確認する
  - `opened but no non-black frame`：カメラはあるが、真っ黒な映像しか来ない（iPhone を置いている、レンズがふさがれている、など）
  - `could not open` / `out device of bound`：その番号のカメラはない（正常）
  - `not authorized to capture video`：カメラの使用が許可されていない。macOS の「システム設定 → プライバシーとセキュリティ → カメラ」で、使っているターミナルのアプリをオンにする
- 画像には部屋や顔が写るので、確認したら削除してください（`camera_*.jpg` は commit されない設定になっています）

**1-2. 設定ファイルを作る**

デバイスのアドレスやカメラの番号を、設定ファイルに一度だけ書きます。

macOS：

```bash
cp session_config.example.toml session_config.toml
```

Windows（PowerShell）：

```powershell
copy session_config.example.toml session_config.toml
```

`session_config.toml` をテキストエディタで開き、次の3つの項目を**自分の環境に合わせて**書き換えます。

```toml
address = "<OpenMuse find で表示されたアドレス>"     # 例：00:55:DA:B9:FA:20
camera = 1                                          # 1-1 で調べた番号
background = "image"                                # none（そのまま）/ blur（ぼかし）/ image（画像に差し替え）
```

`background` には、次の3つのどれかを書きます。

```toml
# そのまま（背景を加工しない）
background = "none"
```

```toml
# ぼかし（背景をぼかす。画像は不要）
background = "blur"
```

```toml
# 画像に差し替え（背景をサンプル画像 backgrounds/sample.jpg に置き換える場合）
background = "image"
```

背景を**自分の好きな画像**にしたい場合、`background_image` の行を追加します（詳しくは 1-3）。

- `session_config.toml` は commit されない設定になっているので、自分のアドレスが公開されることはありません

**1-3. 背景を自分の画像にする（任意）**

- `background = "image"` だけを書いた場合は、サンプルの背景画像 `backgrounds/sample.jpg`（窓辺の観葉植物。Alina Kakshapati さんの [CC0 の写真](https://wordpress.org/photos/photo/2346a53b34/) を 16:9 に切り抜いたもの）が使われます
- 自分の画像を使う場合は、`backgrounds/` フォルダに置き、`session_config.toml` に `background_image` の行を追加してそのパスを書きます。`backgrounds/` に置いた自分の画像は commit されません

  ```toml
  background = "image"
  background_image = "backgrounds/my_room.jpg"
  ```

- 画像はカメラの映像と同じ大きさに引き伸ばされます。ゆがませたくない場合は、**カメラと同じ横長（16:9）の画像**（例：1920×1080）を使ってください
- 素材サイトの画像などを使う場合は、録画した動画を公開してよいか、利用規約を確認してください

### 2. 記録する

```bash
python record_session.py
```

1つのコマンドで、次の3つが同時に動きます。

1. 脳波のストリーミングと記録（Muse に接続して、データが届くまで待ちます）
2. 生の波形の表示（`OpenMuse view`）
3. 動画の録画（プレビュー画面が開きます）

止めるときは、動画のウィンドウで `q` を押すか、ターミナルで Ctrl+C を押します。3つともまとめて終了し、最後に保存先と再生用のコマンドが表示されます。

記録は、起動した日時（秒まで）の名前のフォルダに保存されます。

```
recordings/
  2026-12-10_153012/
    eeg.txt            ← 脳波
    video.mp4          ← 動画
    video_frames.csv   ← 動画の各フレームの時刻（同期に使います）
    stream.log         ← 脳波の記録の出力
    view.log           ← 波形の表示の出力
    video.log          ← 録画の出力
```

- うまく動かないときは、各ログファイルを見てください
- **同じネットワークで複数の Muse を使うときの注意**：脳波の配信（LSL）は、同じネットワーク内の別のパソコンからも見えます。近くで別の人が同時に記録していると、データが届いたかどうかの判定や波形の表示（`OpenMuse view`）で、他の人の Muse を拾うことがあります。波形の画面上部の「Device:」が自分のアドレスになっているか確認してください。記録されるファイル（`eeg.txt`）は、設定したアドレスの Muse のものです
- 何の記録か分かるように、あとからフォルダ名の後ろにメモを付けても構いません（例：`2026-12-10_153012_読書`）
- `recordings/` は commit されない設定になっています

### 3. 再生する

いちばん最近の記録を再生する：

```bash
python sync_view.py
```

特定の記録を再生する（フォルダ名は Tab キーで補完できます）：

```bash
python sync_view.py recordings/2026-12-10_153012
```

ファイルを直接指定することもできます（`record_session.py` を使わずに録ったファイルなど）：

```bash
python sync_view.py --raw session_raw.txt --video session_video.mp4
```

### よくある表示

- **再生の最初に「No video frame for primary data」と表示される**：脳波の記録を先に始めるため、動画が始まる前の時間帯です。波形の画面で、少し後ろの時間に移動すると動画が表示されます
- **再生時に「The video timestamps start over a second…」と表示される**：脳波と動画の開始・終了時刻が1秒以上ずれているという通知です。上と同じ理由で起きるもので、同期には問題ありません
- **mp4 を単体で再生すると速く見える**：背景の処理などで、実際の録画は毎秒15枚前後になることがあります。各フレームの時刻は `video_frames.csv` に記録しているので、`sync_view.py` で再生すれば正しく同期します

<details>
<summary>ターミナルを3つ開いて、手動で記録する場合</summary>

`record_session.py` を使わずに、1つずつ起動する方法です。新しいターミナルを開くたびに、リポジトリのフォルダに移動し、方法2（pip）の場合は `.venv` を有効にします（方法1（uv）の場合は、代わりに各コマンドの先頭に `uv run` を付けます）。

```bash
cd OpenMuse
source .venv/bin/activate
```

（Windows では `.venv\Scripts\Activate.ps1` を実行します）

まず、保存先のフォルダを作ります（名前は例です）。

```bash
mkdir -p recordings/2026-12-10_153012
```

**ターミナル1：脳波をストリーミングしながら記録する**

```bash
OpenMuse stream --address <your-muse-address> --record recordings/2026-12-10_153012/eeg.txt
```

**ターミナル2：生の波形を見る**（ターミナル1で接続できてから実行します）

```bash
OpenMuse view
```

**ターミナル3：動画を録画する**

```bash
python record_video.py --output recordings/2026-12-10_153012/video.mp4 --camera 1 --background image --background-image backgrounds/sample.jpg
```

- `--camera`：1-1 で調べた番号
- `--background`：`none`（そのまま）/ `blur`（ぼかし）/ `image`（画像に差し替え）
- `--background-image`：`image` のときに使う画像（`image` のときは必須）

**止める**：ターミナル3の動画ウィンドウで `q` を押してから、ターミナル1で Ctrl+C を押します。ターミナル2の波形のウィンドウは閉じます。

**再生する**

```bash
python sync_view.py recordings/2026-12-10_153012
```

</details>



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