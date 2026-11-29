# ComfyUI-1Button-AnimeOP

[日本語](#日本語) | [English](#english)

---

## 日本語

**「好きなキャラクター画像 1 枚」と「歌詞」を入力して Queue Prompt を 1 回押すだけ**で、約 1 分間のアニメオープニング風動画（48kHz ステレオ楽曲付き MP4）をローカル環境（12GB VRAM / シングル GPU）で完全自動生成する ComfyUI カスタムノード＆ワークフローパックです。

### デモ動画 / Demo Video

https://github.com/user-attachments/assets/b21ecd22-4410-408d-8b75-c46b2d9090b6

| 入力キャラクター画像 (`assets/example_character.webp`) | デモ動画の再現設定 |
| :---: | :--- |
| <img src="assets/example_character.webp" width="240" alt="Example Character" /> | ・**ワークフロー:** `workflows/anime_op_1min_ref2va.json`（初期入力のまま）<br>・**シード:** **`618429`**（`control_after_generate` を **`fixed`** に変更）<br>・**出力尺:** `57.92秒`（`1024×576` / 24fps / 48kHz ステレオ、楽曲 EOS 自然完結・音映像完全同期） |

> **シードのデフォルト動作について:**
> ワークフローの `2. Global Seed / 全体シード` は初期状態で **`randomize`** になっているため、そのまま Queue Prompt を押すと **毎回ランダムな世界観・カット割り・楽曲** が生成されます。
> 上のデモ動画に近い結果を得たい場合は、シード値 **`618429`**・`control_after_generate` を **`fixed`** に設定して実行してください。
> シードを固定すると、テーマ・背景・アクション・カット割りなどのプロンプトの組み合わせは必ず同じになります。一方、楽曲と映像の生成結果は GPU・ドライバ・PyTorch・ComfyUI・各モデルのバージョンによって変わることがあり、完全に同じ動画になるとは限りません（同じ環境ならほぼ再現できます）。
> また、初回起動時に同梱の `assets/example_character.webp` が `ComfyUI/input/example_character.webp` へ自動配置されるため、受け取ってそのまま実行するだけで動作します。

---

### 主な特徴

- **1 ボタン完全自動生成（ローカル LLM 不使用・サブグラフ 7 ノード UI）:**
  - **Step 1 (YuE2 + `AnimeOP_TrimYuE2Score`):** 歌詞とスタイルから楽曲を生成し、ABC 楽譜のイントロを最大 2 小節・総尺を BPM 連動（目標 57 秒以内）へ自動調整して 2〜4 秒以内の即歌い出し＆自然な完結を実現します。
  - **Step 2 (`AnimeOP_PurgeMemory`):** YuE2 モデルを強制アンロード＆GC し、VRAM を解放してから動画モデルへ移行します。
  - **Step 3 (`AnimeOP_PromptGacha` + `gacha_presets.md`):** 16 世界観テーマ × 32 屋外ロケーション × 47 アクション（走り上限 2 回）× 12 独立構図 × 10 自然光 × カメラワークから 12 シーンを自動構築します。
  - **Step 4 (`AnimeOP_StageConditioningGate` + MiniMax H3 Ref2VA + `pi-H3` 2-step DWD):** 全 12 シーンの Text Encode を先に一括完了してから 15GB Text Encoder を解放し、H3 本体で 5 秒 × 12 シーンを連続生成します（モデル再読み込みの SSD アクセスを削減）。
  - **Step 5 (`AnimeOP_JoinSceneClips`):** 楽曲が 60 秒未満で自然完結（EOS）した場合は 12 シーンを `曲尺 ÷ 12` 秒へ均等トリムして音と映像を完全同時終了させ、60 秒上限到達時は 1.5 秒の自然なフェードアウトで収めます。
- **完全汎用・口パク抑止プロンプト:** 性別・衣装・髪型バイアスや否定表現を使わず、肯定表現のみで参照画像の一貫性と自然な閉口表現を維持します。
- **12GB VRAM 動作検証済み:** Windows 11 / NVIDIA GeForce RTX 4070 (12GB VRAM・GPU 0 単体) / 48GB RAM 環境で 1 ボタン完走 **約 14.4 分** を確認済みです。
- **推奨システム RAM: 48GB 以上:** 上記環境で 3 回連続生成したときの ComfyUI プロセスのメモリは、確保量（Private）が最大約 40GB、物理メモリ上（RSS）が約 28.6GB、空き RAM の最小値は約 8.3GB でした。2 回目以降も RSS は約 28GB で頭打ちになり、連続生成しても増え続けないことを確認しています。1 回の生成中にメモリが段々増えるのは、ComfyUI が 12 シーン分の動画フレームとモデルをキャッシュとして保持するためで、次の生成開始時に入れ替わります。32GB 以下の環境は未検証です（スワップで大幅に遅くなる可能性があります）。

---

### インストール手順

#### 1. 本リポジトリと必須カスタムノードの導入

`ComfyUI/custom_nodes/` フォルダ内で以下を実行します（`ComfyUI v0.45.0` 以上・NVIDIA BF16 対応 GPU・`ffmpeg` が必要です）。

```bash
cd ComfyUI/custom_nodes

# 1. 本パック（補助ノード + ワークフロー + サンプル画像）
git clone https://github.com/sepiablue-ai/ComfyUI-1Button-AnimeOP.git

# 2. 音楽生成（YuE2）
git clone https://github.com/filliptm/ComfyUI-FL-YuE2.git

# 3. 高速動画生成（pi-H3 2-step DWD）
git clone https://github.com/Lakonik/ComfyUI-piFlow.git

# 4. 12GB VRAM 向け MiniMax H3 省メモリパッチ（LowVRAM Attention / Chunk FFN）
git clone https://github.com/kijai/ComfyUI-KJNodes.git
```

依存パッケージを ComfyUI の Python 環境へインストールし、ComfyUI を再起動します。

```bash
python -m pip install -r ComfyUI-FL-YuE2/requirements.txt
python -m pip install -r ComfyUI-KJNodes/requirements.txt
python -m pip install -r ComfyUI-1Button-AnimeOP/requirements.txt
```

> **12GB VRAM 環境の推奨起動オプション:**
> ComfyUI 起動時に `--disable-pinned-memory` を付けると、モデル載せ替え時のシステム RAM 圧迫を抑えられます。

> **導入確認済み:** 新規の ComfyUI `v0.46.4` 環境に上記の手順だけで導入し、1 ボタン生成が完走することを確認しています。
> 起動ログに KJNodes の `PatchTritonVAE requires triton` というエラーが出ることがありますが、本ワークフローでは使わないノードなので無視して問題ありません。

#### 2. 必要モデルの配置

| 種別 | ファイル名 / ディレクトリ | 配置先 (`ComfyUI/models/...`) | 入手先 |
| :--- | :--- | :--- | :--- |
| **YuE2 本体** | `YuE2-3B/` | `models/yue2/YuE2-3B/` | 初回実行時に自動 DL（`m-a-p/YuE2-3B`） |
| **YuE2 Audio VAE** | `YuE2-Vae/` | `models/yue2/YuE2-Vae/` | 初回実行時に自動 DL（`m-a-p/YuE2-Vae`） |
| **拡散モデル (Ref2VA)** | `minimax_h3_ref2va_pruned_int8_convrot.safetensors` | `models/diffusion_models/` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |
| **pi-H3 2-step DWD アダプタ** | `pi_h3_2step_dwd_adapter_int8_convrot.safetensors` | `models/loras/` | [Lakonik/pi-H3](https://huggingface.co/Lakonik/pi-H3) |
| **Text Encoder** | `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | `models/text_encoders/` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |
| **Video VAE** | `minimax_h3_video_vae_int8_convrot.safetensors` | `models/vae/` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |
| **Audio VAE** | `minimax_h3_audio_vae_fp32.safetensors` | `models/vae/` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |

> YuE2 のモデルは初回実行時に `models/yue2/` へ自動ダウンロードされます（合計 約 7.3GB）。初回だけ、その分だけ時間が長くなります。

---

### 使い方（1 ボタン実行）

<img src="assets/workflow_ui.webp" width="900" alt="ワークフローの画面" />

1. ComfyUI の画面に **`workflows/anime_op_1min_ref2va.json`** をドラッグ＆ドロップします（ComfyUI の「テンプレート」一覧の `ComfyUI-1Button-AnimeOP` からも開けます）。
2. キャンバス左側の **「1. Inputs / 入力」** で確認・編集します（初期設定のままでもすぐ試せます）：
   - **1. Character Image / キャラ画像:** 既定で同梱の `example_character.webp` がセットされています。お好みの 2D アニメキャラ画像に差し替え可能です。
   - **2. Global Seed / 全体シード:** 既定は **`randomize`**。デモ動画に近い結果を得る場合は **`618429` / `fixed`** に変更します（環境によって細部は変わることがあります）。
   - **3. Lyrics / 歌詞:** 50〜60 秒で綺麗に収まる 3 セクション（`[Verse]` 2 行 + `[Chorus]` 2 行 + `[Outro]` 1 行）が目安です。
   - **4. Music Style / 楽曲スタイル:** ジャンル・ボーカル・テンポ等の英語スタイル指定。BPM や長調／短調は目安で、そのとおりになるとは限りません（例: `160 BPM, major key` と書いても 85 BPM・短調になったことがあります）。
3. **Queue Prompt**（新しい UI では「実行する」/ **Run**）を 1 回押すと自動完走し、`ComfyUI/output/AnimeOP/` に完成 MP4 が保存されます。

### 楽曲スタイル（曲調）の書き方のコツ

YuE2 の楽曲スタイルは、英語の短い語句をカンマで区切って並べます。YuE2 ノードの説明では、**ジャンル・楽器・言語・ボーカル・ムード・テンポ**を書くよう案内されています。

```
Japanese anime pop-rock, short TV-size anime opening song, immediate vocal entry from bar 1,
clear bright female vocal, energetic and emotional, 176 BPM, major key,
punchy live drums, crunchy melodic twin electric guitars, sparkling synth arpeggios, driving bassline,
compact upbeat verse, soaring anthemic chorus, tight crisp resolved ending.
```

- **先頭にジャンルと言語:** 日本語の歌詞なら `Japanese ...` から始めます。
- **ボーカル:** 声の性別と質感（`clear bright female vocal` など）。
- **ムードと楽器:** 曲の印象と、使う楽器を 3〜5 個。和風なら `shamisen, koto, shakuhachi, taiko`、ファンタジーなら `sweeping strings, brass fanfare, harp` のように、楽器を変えると曲調がはっきり変わります。
- **曲の構成:** 既定のスタイルには `short TV-size`・`immediate vocal entry from bar 1`・`compact verse`・`resolved ending` を入れています。前奏は `AnimeOP_TrimYuE2Score` が最大 2 小節に自動で短縮するので、これらの語句がなくても尺は収まります（語句ごとの効果は個別に検証していません）。
- **BPM と長調／短調は目安:** 書いた値どおりになるとは限りません（例: `160 BPM, major key` が 85 BPM・短調になったことがあります）。

#### 対話 AI に歌詞と曲調を作ってもらう場合

スタイルは手で書いても短いので、上の例を書き換えるだけで十分です。テーマだけ決めて歌詞と曲調をまとめて作りたいときは、ChatGPT などの対話 AI に次のプロンプトを渡すと、このワークフローにそのまま貼れる形で返ってきます。

```
アニメのオープニング曲を1分以内で作ります。テーマは「（ここにテーマ）」です。
次の2つを出力してください。

1. 歌詞（日本語）: 次の形式を守ってください。各行は全角15文字前後。
[Verse]
（2行）

[Chorus]
（2行）

[Outro]
（1行）

2. 楽曲スタイル（英語・1段落・カンマ区切り）: 次の順に書いてください。
ジャンルと「Japanese」、"short TV-size anime opening song, immediate vocal entry from bar 1"、
ボーカルの性別と声質、ムード、BPM（140〜180）、major key または minor key、
楽器を3〜5個、"compact verse, soaring chorus, resolved ending"
```

### シーン・背景・テーマのカスタマイズ (`gacha_presets.md`)

同じフォルダの **`gacha_presets.md`** をテキストエディタで開き、`- ` の行を追加・編集するだけで、**ComfyUI を再起動せずに** 次回の Queue Prompt から即座に反映されます。

### 同梱ワークフロー＆カスタムノード

- **ワークフロー (`workflows/`):**
  - `anime_op_1min_ref2va.json` — UI ドラッグ＆ドロップ用 1 ボタン統合ワークフロー（ネイティブ Subgraph 版）
  - `anime_op_1min_ref2va.api.json` — API 実行用 完全統合ワークフロー
  - `01_yue2_music_only.api.json` — YuE2 音楽生成のみ単体テスト用
  - `02_video_only_12scenes.api.json` — 既存楽曲ファイルを使って動画 12 シーンのみ生成する調整用
- **カスタムノード (`__init__.py`):**
  - `AnimeOP_GlobalSeed` / `AnimeOP_PromptGacha` / `AnimeOP_SeedSplit` / `AnimeOP_TrimYuE2Score` / `AnimeOP_PurgeMemory` / `AnimeOP_StageConditioningGate` / `AnimeOP_SaveSceneClip` / `AnimeOP_JoinSceneClips` / `AnimeOP_LoadAudioPath`

### ライセンス

- 本リポジトリのソースコードとワークフロー JSON は **MIT License** です。
- 外部モデル（YuE2: CC BY-NC 4.0、MiniMax H3、pi-H3 など）と必須カスタムノードは、それぞれのライセンスに従います。
- YuE2 の重みは CC BY-NC 4.0 ですが、公式の [MODEL_LICENSE](https://github.com/multimodal-art-projection/YuE/blob/main/MODEL_LICENSE) で、個人として活動するユーザー・クリエイター・ミュージシャンには、生成物の公開・販売・収益化を無料で認める追加の許諾があります（違法・有害・人をだます用途は禁止）。企業が商用で使う場合は、YuE2 の開発元に別途ライセンスを相談する必要があります。ComfyUI-FL-YuE2 に同梱の MODEL_LICENSE にはこの追加の許諾が載っていないので、公式の最新版を確認してください。
- MiniMax H3・pi-H3 など他のモデルの利用条件は、それぞれの配布元で確認してください。

---

## English

**ComfyUI-1Button-AnimeOP** is a custom node and workflow pack that automatically generates a ~1-minute anime opening style video (MP4 with 48kHz stereo music) on a single 12GB VRAM GPU — just drop **one character image** and **lyrics**, then press **Queue Prompt** once (no local LLM required).

### Demo Video

https://github.com/user-attachments/assets/b21ecd22-4410-408d-8b75-c46b2d9090b6

| Default Input Character (`assets/example_character.webp`) | Reproducing the Demo Video |
| :---: | :--- |
| <img src="assets/example_character.webp" width="240" alt="Example Character" /> | ・**Workflow:** `workflows/anime_op_1min_ref2va.json` (default inputs)<br>・**Seed:** **`618429`** (change `control_after_generate` from `randomize` to **`fixed`**)<br>・**Output:** `57.92s` (`1024×576`, 24fps, 48kHz stereo, natural EOS ending, audio/video synced) |

> **Seed Behavior & Zero-Setup Default:**
> By default, `2. Global Seed / 全体シード` is set to **`randomize`** so every Queue Prompt generates a fresh world theme, camera/action sequence, and song.
> To get a result close to the demo video above, set the seed to **`618429`** and switch `control_after_generate` to **`fixed`**.
> A fixed seed always yields the same prompt combination (theme, backgrounds, actions, shot order), but the generated music and video may differ depending on your GPU, driver, PyTorch, ComfyUI, and model versions, so a bit-identical result is not guaranteed (the same environment should reproduce it closely).
> On first ComfyUI startup, `assets/example_character.webp` is automatically copied into `ComfyUI/input/example_character.webp` (without overwriting existing files), so the workflow runs out of the box.

---

### Key Features

- **True 1-Button Pipeline (Clean 7-Node Subgraph UI, No Local LLM):**
  - **Step 1 (YuE2 + `AnimeOP_TrimYuE2Score`):** Generates 48kHz stereo vocals & music, deterministically trimming the ABC score intro to at most 2 bars and capping total bars to fit ~57s based on BPM so vocals start within 2–4 seconds and finish cleanly within 60 seconds.
  - **Step 2 (`AnimeOP_PurgeMemory`):** Unloads YuE2 models and purges VRAM/RAM before video generation starts.
  - **Step 3 (`AnimeOP_PromptGacha` + `gacha_presets.md`):** Builds 12 distinct scenes from 16 world themes × 32 outdoor locations × 47 actions (max 2 running scenes) × 12 shot compositions × 10 lighting styles × camera moves.
  - **Step 4 (`AnimeOP_StageConditioningGate` + MiniMax H3 Ref2VA + `pi-H3` 2-step DWD):** Batches all 12 Text Encode passes first, unloads the 15GB Text Encoder, and then renders all 12 scenes sequentially with H3 (reducing repeated model reads and RAM pressure).
  - **Step 5 (`AnimeOP_JoinSceneClips`):** Evenly trims all 12 clips to match the exact song duration when YuE2 finishes naturally under 60s, or applies a clean 1.5s fade-out at 60s.
- **Universal Affirmative Prompting:** Zero gender/outfit/hairstyle bias and zero negative phrasing, maintaining consistent character identity and silent closed-lip expressions across all 12 scenes.
- **Verified on 12GB VRAM:** Runs end-to-end in **~14.4 minutes** on Windows 11 / NVIDIA GeForce RTX 4070 (12GB VRAM, single GPU) / 48GB RAM.
- **Recommended system RAM: 48GB or more:** Over 3 consecutive runs on the setup above, the ComfyUI process peaked at ~40GB committed (Private) and ~28.6GB resident (RSS), with a minimum of ~8.3GB system RAM left free. RSS plateaued at ~28GB from the 2nd run onward, so memory does not keep growing across runs. Memory rising during a single run is expected: ComfyUI caches the decoded frames of all 12 scenes plus the models, and swaps them out when the next run starts. Systems with 32GB or less are untested (swapping may slow generation significantly).

---

### Installation

#### 1. Clone Required Custom Nodes

Inside `ComfyUI/custom_nodes/` (requires `ComfyUI v0.45.0+`, BF16-capable NVIDIA GPU, and `ffmpeg`):

```bash
cd ComfyUI/custom_nodes

# 1. This pack (custom nodes + workflows + example character)
git clone https://github.com/sepiablue-ai/ComfyUI-1Button-AnimeOP.git

# 2. Music generation (YuE2)
git clone https://github.com/filliptm/ComfyUI-FL-YuE2.git

# 3. Fast 2-step video generation (pi-H3 DWD)
git clone https://github.com/Lakonik/ComfyUI-piFlow.git

# 4. Low-VRAM attention & chunked FFN for MiniMax H3 on 12GB GPUs
git clone https://github.com/kijai/ComfyUI-KJNodes.git
```

Install Python dependencies into ComfyUI's environment and restart ComfyUI:

```bash
python -m pip install -r ComfyUI-FL-YuE2/requirements.txt
python -m pip install -r ComfyUI-KJNodes/requirements.txt
python -m pip install -r ComfyUI-1Button-AnimeOP/requirements.txt
```

> **Tip for 12GB VRAM GPUs:** Launch ComfyUI with `--disable-pinned-memory` to reduce system RAM pressure during model offloading.

> **Install verified:** A fresh ComfyUI `v0.46.4` installation following only the steps above completes the 1-button generation.
> KJNodes may log `PatchTritonVAE requires triton` at startup. That node is not used by this workflow, so the message can be ignored.

#### 2. Download Required Models

| Type | File / Folder | Destination (`ComfyUI/models/...`) | Source |
| :--- | :--- | :--- | :--- |
| **YuE2 Model** | `YuE2-3B/` | `models/yue2/YuE2-3B/` | Auto-downloaded on first run (`m-a-p/YuE2-3B`) |
| **YuE2 Audio VAE** | `YuE2-Vae/` | `models/yue2/YuE2-Vae/` | Auto-downloaded on first run (`m-a-p/YuE2-Vae`) |
| **Diffusion Model (Ref2VA)** | `minimax_h3_ref2va_pruned_int8_convrot.safetensors` | `models/diffusion_models/` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |
| **pi-H3 2-step DWD Adapter** | `pi_h3_2step_dwd_adapter_int8_convrot.safetensors` | `models/loras/` | [Lakonik/pi-H3](https://huggingface.co/Lakonik/pi-H3) |
| **Text Encoder** | `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | `models/text_encoders/` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |
| **Video VAE** | `minimax_h3_video_vae_int8_convrot.safetensors` | `models/vae/` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |
| **Audio VAE** | `minimax_h3_audio_vae_fp32.safetensors` | `models/vae/` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |

> The YuE2 models are auto-downloaded to `models/yue2/` on the first run (about 7.3GB in total), so the first run takes longer.

---

### Usage

<img src="assets/workflow_ui.webp" width="900" alt="Workflow screen" />

1. Drag and drop **`workflows/anime_op_1min_ref2va.json`** into ComfyUI (it is also listed under `ComfyUI-1Button-AnimeOP` in ComfyUI's Templates browser).
2. Review or customize the **1. Inputs / 入力** group on the left:
   - **1. Character Image:** Defaults to `example_character.webp` (auto-staged from `assets/`). Replace with any 2D anime character image.
   - **2. Global Seed:** Defaults to **`randomize`**. Set to **`618429`** + **`fixed`** to get a result close to the demo video (details may vary by environment).
   - **3. Lyrics:** 3-section structure (`[Verse]` 2 lines + `[Chorus]` 2 lines + `[Outro]` 1 line) fits cleanly inside 50–60 seconds.
   - **4. Music Style:** English style tags (genre, vocal, BPM, instrumentation). BPM and major/minor key are hints, not guarantees (e.g. `160 BPM, major key` once produced 85 BPM in a minor key).
3. Click **Queue Prompt** (**Run** in the newer UI). The finished MP4 is saved to `ComfyUI/output/AnimeOP/`.

### Tips for Writing the Music Style

The YuE2 music style is a list of short English phrases separated by commas. The YuE2 node documentation recommends describing **genre, instruments, language, vocal character, mood, and tempo**.

```
Japanese anime pop-rock, short TV-size anime opening song, immediate vocal entry from bar 1,
clear bright female vocal, energetic and emotional, 176 BPM, major key,
punchy live drums, crunchy melodic twin electric guitars, sparkling synth arpeggios, driving bassline,
compact upbeat verse, soaring anthemic chorus, tight crisp resolved ending.
```

- **Genre and language first:** Start with `Japanese ...` for Japanese lyrics.
- **Vocal:** Gender and timbre (e.g. `clear bright female vocal`).
- **Mood and instruments:** The overall feel plus 3–5 instruments. Changing the instruments changes the style clearly, e.g. `shamisen, koto, shakuhachi, taiko` for Japanese traditional pop or `sweeping strings, brass fanfare, harp` for orchestral fantasy.
- **Song structure:** The default style includes `short TV-size`, `immediate vocal entry from bar 1`, `compact verse`, and `resolved ending`. `AnimeOP_TrimYuE2Score` automatically shortens the intro to at most 2 bars, so the length still fits without these phrases (the effect of each phrase has not been tested individually).
- **BPM and major/minor are hints:** The result may differ from the values you write (e.g. `160 BPM, major key` once produced 85 BPM in a minor key).

#### Using a chat AI to write lyrics and style

The style is short enough to write by hand by editing the example above. If you only want to choose a theme and get both lyrics and style at once, give the following prompt to a chat AI such as ChatGPT. It returns text you can paste directly into this workflow.

```
I am making an anime opening song that is under one minute long. The theme is "(your theme here)".
Output the following two items.

1. Lyrics (Japanese), in exactly this format, about 15 Japanese characters per line:
[Verse]
(2 lines)

[Chorus]
(2 lines)

[Outro]
(1 line)

2. Music style (English, one paragraph, comma-separated), in this order:
genre with "Japanese", "short TV-size anime opening song, immediate vocal entry from bar 1",
vocal gender and timbre, mood, BPM (140-180), major key or minor key,
3-5 instruments, "compact verse, soaring chorus, resolved ending"
```

### Customizing Themes, Locations & Actions (`gacha_presets.md`)

Edit **`gacha_presets.md`** in any text editor to add or modify `- ` bullet items. Changes are hot-reloaded on the next **Queue Prompt** without restarting ComfyUI.

### Bundled Workflows & Custom Nodes

- **Workflows (`workflows/`):**
  - `anime_op_1min_ref2va.json` — 1-button workflow for the UI (native Subgraph version)
  - `anime_op_1min_ref2va.api.json` — full workflow in API format
  - `01_yue2_music_only.api.json` — YuE2 music generation only (for testing)
  - `02_video_only_12scenes.api.json` — generates only the 12 video scenes from an existing music file (for tuning)
- **Custom nodes (`__init__.py`):**
  - `AnimeOP_GlobalSeed` / `AnimeOP_PromptGacha` / `AnimeOP_SeedSplit` / `AnimeOP_TrimYuE2Score` / `AnimeOP_PurgeMemory` / `AnimeOP_StageConditioningGate` / `AnimeOP_SaveSceneClip` / `AnimeOP_JoinSceneClips` / `AnimeOP_LoadAudioPath`

### License

- Source code and workflow JSON files in this repository are licensed under the **MIT License**.
- Third-party models (YuE2: CC BY-NC 4.0, MiniMax H3, pi-H3, etc.) and required custom nodes remain subject to their respective licenses.
- The YuE2 weights are CC BY-NC 4.0, but the official [MODEL_LICENSE](https://github.com/multimodal-art-projection/YuE/blob/main/MODEL_LICENSE) adds a permission for personal users, content creators and musicians acting in an individual capacity to publish, sell and otherwise monetize generated outputs free of charge (illegal, harmful or deceptive use is prohibited). Commercial use by companies requires a separate license from the YuE2 authors. The MODEL_LICENSE bundled with ComfyUI-FL-YuE2 does not include this added permission, so check the latest official version.
- Check the terms of other models such as MiniMax H3 and pi-H3 with their respective publishers.
