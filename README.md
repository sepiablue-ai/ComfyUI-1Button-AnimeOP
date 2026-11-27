# ComfyUI-1Button-AnimeOP

**「好きなキャラクター画像1枚」と「歌詞」を入力して Queue Prompt を1回押すだけ**で、約1分間のアニメオープニング風動画（48kHzステレオ楽曲付きMP4）をローカル環境（12GB VRAM / シングルGPU）で完全自動生成する ComfyUI カスタムノード＆ワークフローパックです。

---

## 主な特徴

- **1ボタン完全自動生成（ローカルLLM不使用）:**
  - Step 1: **YuE2** で歌詞とスタイルから約50〜60秒の48kHzステレオ楽曲を自然完結（EOS到達）で生成
  - Step 2: **`AnimeOP_PurgeMemory`** で YuE2 モデルを強制アンロード＆GCし、VRAMを解放してから動画モデルへ移行
  - Step 3: **2層構造「掛け算ガチャ」**（8全体テーマ × 42動き × 20屋外背景 × 12独立構図・ショットサイズ × 10自然光 × 18カメラワーク）で毎回異なるプロ品質カット割りを自動構築
  - Step 4: **MiniMax H3 Ref2VA + `pi-H3` 2-step DWD** で 5秒 × 12シーンを逐次生成（各シーン完了直後に一時MP4へ書き出してRAM解放）
  - Step 5: **`AnimeOP_JoinSceneClips`** で12シーンを楽曲の実際の尺へ均等同期し、無音区間ゼロで楽曲と映像が同時に終わるMP4を出力
- **完全汎用プロンプト:** 性別・衣装・髪型バイアスおよび否定表現を含まない肯定プロンプト設計のため、男女・スカート/パンツ/スーツ・ショート/ロング/まとめ髪など、参照画像1枚を差し替えるだけで一貫性を維持します。
- **12GB VRAM 動作検証済み:** Windows 11 Pro / NVIDIA GeForce RTX 4070 (12GB VRAM・GPU 0 単体) / 48GB RAM 環境で、1ボタン完走 **約15分**（OOM・ページング事故なし）を確認済みです。

---

## インストール手順

### 1. 本リポジトリと必須カスタムノードの導入

`ComfyUI/custom_nodes/` フォルダ内で以下を実行します（`ComfyUI v0.45.0` 以上・NVIDIA BF16対応GPU・`ffmpeg` が必要です）。

```bash
cd ComfyUI/custom_nodes

# 1. 本パック（補助ノード + ワークフロー一式）
git clone https://github.com/YOUR_USERNAME/ComfyUI-1Button-AnimeOP.git

# 2. 音楽生成（YuE2）
git clone https://github.com/filliptm/ComfyUI-FL-YuE2.git

# 3. 高速動画生成（pi-H3 2-step DWD）
git clone https://github.com/Lakonik/ComfyUI-piFlow.git

# 4. 12GB VRAM向け MiniMax H3 省メモリパッチ（LowVRAM Attention / Chunk FFN）
git clone https://github.com/kijai/ComfyUI-KJNodes.git
```

各ノードの追加依存を ComfyUI の Python 環境へインストールし、ComfyUI を再起動します。

```bash
python -m pip install -r ComfyUI-FL-YuE2/requirements.txt
python -m pip install -r ComfyUI-1Button-AnimeOP/requirements.txt
```

> **12GB VRAM 環境の推奨起動オプション:**
> ComfyUI 起動時に `--disable-pinned-memory` を付けると、モデル載せ替え時のシステムRAM圧迫を抑えられます。

---

### 2. 必要モデルの配置

| 種別 | ファイル名 / ディレクトリ | 配置先 (`ComfyUI/models/...`) | 入手先 |
| :--- | :--- | :--- | :--- |
| **YuE2 本体** | `YuE2-3B/` | `models/yue2/YuE2-3B/` | 初回実行時に自動DL（`m-a-p/YuE2-3B`） |
| **YuE2 Audio VAE** | `YuE2-Vae/` | `models/yue2/YuE2-Vae/` | 初回実行時に自動DL（`m-a-p/YuE2-Vae`） |
| **拡散モデル (Ref2VA)** | `minimax_h3_ref2va_pruned_int8_convrot.safetensors` | `models/diffusion_models/` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |
| **pi-H3 2-step DWD アダプタ** | `pi_h3_2step_dwd_adapter_int8_convrot.safetensors` | `models/loras/` | [Lakonik/pi-H3](https://huggingface.co/Lakonik/pi-H3) |
| **Text Encoder** | `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | `models/text_encoders/` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |
| **Video VAE** | `minimax_h3_video_vae_int8_convrot.safetensors` | `models/vae/` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |
| **Audio VAE** | `minimax_h3_audio_vae_fp32.safetensors` | `models/vae/` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |

---

## 使い方（1ボタン実行）

1. ComfyUI の画面に **`workflows/anime_op_1min_ref2va.json`** をドラッグ＆ドロップします。
2. キャンバス左上の **「1. ユーザー入力」** グループで以下を入力します：
   - **① キャラクター画像 (1枚):** 全身または上半身が鮮明に写った2Dアニメ調キャラクター画像（縦横比は自動維持されます）
   - **② 全体シード値:** 任意の整数（この1箇所を変えるだけで、楽曲・全体テーマ・12シーンの構図と動きが一括で切り替わります）
   - **③ 歌詞テキスト:** 50〜60秒で完結する3セクション（`[Verse]` 2行 + `[Chorus]` 2行 + `[Outro]` 1行）が目安です
   - **④ 楽曲スタイル指定:** ジャンル・ボーカル・テンポ等
3. **Queue Prompt** を1回押すと、音楽生成 → メモリ解放 → 12シーン逐次生成 → 楽曲尺同期結合まで自動完走し、`ComfyUI/output/AnimeOP/` にMP4ファイルが保存されます。

---

## 同梱ワークフロー一覧

- `workflows/anime_op_1min_ref2va.json` — **UIドラッグ＆ドロップ用 1ボタン完全統合ワークフロー（本体）**
- `workflows/anime_op_1min_ref2va.api.json` — API実行用 完全統合ワークフロー
- `workflows/01_yue2_music_only.api.json` — Step 1（YuE2 音楽生成のみ）単体ワークフロー
- `workflows/02_video_only_12scenes.api.json` — 生成済み楽曲（`ComfyUI/input/op_music_60s.flac`）を再利用して動画12シーンのみをテストする調整用ワークフロー

---

## 同梱カスタムノード一覧 (`__init__.py`)

- **`AnimeOP_PromptGacha`** — 2層構造「掛け算ガチャ」（8全体テーマ・42動き・20屋外背景・12独立構図・10自然光・18カメラワーク＋静止系アクションへの追従カメラ防止ガード）
- **`AnimeOP_SeedSplit`** — 1つのベースシードから12シーン分のシードを分岐
- **`AnimeOP_PurgeMemory`** — YuE2完了後にモデルアンロード＆GCを実行し、音声・画像を動画側へパススルーして実行順を保証
- **`AnimeOP_SaveSceneClip`** — 各シーン完了直後に一時MP4書き出し＆RAM解放し、次シーンへ逐次接続
- **`AnimeOP_JoinSceneClips`** — 12本の一時クリップを楽曲の尺へ均等同期（`sync_to_audio_duration=True`）して音声合成・MP4出力
- **`AnimeOP_LoadAudioPath`** — 既存楽曲ファイル読み込み用（動画調整ワークフロー向け）

---

## シーン・背景・テーマのカスタマイズ (`gacha_presets.md`)

同じフォルダにある **`gacha_presets.md`** をテキストエディタで開き、`- ` の箇条書きを追加・編集するだけで、**ComfyUIを再起動せずに** 次回の Queue Prompt から即座にガチャ候補へ反映されます（初期収録：16世界観テーマ・32ロケーション・48アクション・10自然光）。

---

## ライセンス

- 本リポジトリのソースコードおよびワークフローJSONは **MIT License** で提供されます。
- 利用する各モデル（YuE2: CC BY-NC 4.0、MiniMax H3、pi-H3 等）および依存カスタムノードのライセンス条件は、それぞれの配布元リポジトリ・モデルカードの規約に従ってください。
