# KeyHelper

> **開発中 (Work in Progress)**

キーボード入力のタイピングミスをリアルタイムで補正する Windows デスクトップツールです。

## 特徴

- **Layer 1 — キーボード配列ルール補正**（LLM不要・即時）
  - 隣接キー押し間違い検出（QWERTY / AZERTY / Dvorak / JIS 対応）
  - 同じキーの二度押し補正（`goood` → `good`）
  - 文字の入れ替わり補正（`teh` → `the`）
  - 日英両対応（pyspellchecker + janome）
- **Layer 2 — ローカル LLM による文脈補正**（オプション）
  - llama.cpp（llama-server）をバンドル、外部サービス不要
  - Qwen2.5 0.5B などの軽量モデルに対応

## セットアップ

```bash
pip install -r requirements.txt
```

### LLM を使う場合（オプション）

GUI でモデルをダウンロードできます：

```bash
python setup_ui.py
```

または CLI：

```bash
python download_runtime.py          # デフォルトモデル (Qwen2.5 0.5B)
python download_runtime.py --list   # モデル一覧
python download_runtime.py --model qwen2.5-1.5b
```

## 使い方

```bash
python main.py
```

1. 補正したいテキストを選択する
2. `Ctrl+Shift+Space` を押す
3. ポップアップで候補を確認
4. `Enter` で適用 / `Esc` でキャンセル

## 設定

`config.json`（初回起動後または `setup_ui.py` 実行後に生成）で変更できます。

| キー | デフォルト | 説明 |
|------|-----------|------|
| `hotkey_combo` | `["ctrl","shift","space"]` | ホットキー |
| `keyboard_layout` | `"qwerty"` | キーボード配列 |
| `model_path` | `""` | GGUF モデルのパス |
| `use_llm` | `true` | Layer 2 LLM の有効化 |

## 動作環境

- Windows 10/11
- Python 3.10 以上

## ライセンス

MIT License — 詳細は [LICENSE](LICENSE) を参照してください。

### 依存ライブラリのライセンス

| ライブラリ | ライセンス |
|-----------|-----------|
| pynput | LGPL v3 |
| pyperclip | BSD |
| pywin32 | PSF |
| pyspellchecker | MIT |
| janome | MIT |
| llama.cpp | MIT |
