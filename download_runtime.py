"""llama.cpp Windows バイナリと GGUF モデルの初回セットアップスクリプト。

使い方:
  python download_runtime.py          # バイナリ + デフォルトモデルをダウンロード
  python download_runtime.py --list   # 選択可能なモデル一覧を表示
"""

import sys
import json
import zipfile
import argparse
import urllib.request
import urllib.error
from pathlib import Path

RUNTIME_DIR = Path(__file__).parent / "runtime"
MODELS_DIR  = Path(__file__).parent / "models"

# llama.cpp Windows AVX2 バイナリ（GitHub releases から自動取得）
LLAMA_RELEASES_API = "https://api.github.com/repos/ggml-org/llama.cpp/releases/latest"

# 選択可能な GGUF モデル（HuggingFace）
MODELS = {
    "qwen2.5-0.5b": {
        "desc": "Qwen2.5 0.5B Instruct Q4 (約394MB) — デフォルト・日英両対応",
        "repo": "Qwen/Qwen2.5-0.5B-Instruct-GGUF",
        "file": "qwen2.5-0.5b-instruct-q4_k_m.gguf",
    },
    "qwen2.5-1.5b": {
        "desc": "Qwen2.5 1.5B Instruct Q4 (約1GB) — より高精度・日英両対応",
        "repo": "Qwen/Qwen2.5-1.5B-Instruct-GGUF",
        "file": "qwen2.5-1.5b-instruct-q4_k_m.gguf",
    },
    "smollm2-360m": {
        "desc": "SmolLM2 360M Q4 (約230MB) — 英語特化・超高速",
        "repo": "HuggingFaceTB/SmolLM2-360M-Instruct-GGUF",
        "file": "smollm2-360m-instruct-q4_k_m.gguf",
    },
}
DEFAULT_MODEL = "qwen2.5-0.5b"


def _download(url: str, dest: Path, label: str):
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"ダウンロード中: {label}")
    print(f"  URL : {url}")
    print(f"  保存先: {dest}")

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "keyhelper/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            total = int(resp.headers.get("Content-Length", 0))
            downloaded = 0
            with dest.open("wb") as f:
                while True:
                    chunk = resp.read(1024 * 1024)
                    if not chunk:
                        break
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total:
                        pct = downloaded / total * 100
                        mb_done = downloaded / 1024 / 1024
                        mb_total = total / 1024 / 1024
                        print(f"\r  {pct:5.1f}%  {mb_done:.0f}MB / {mb_total:.0f}MB", end="", flush=True)
        print(f"\r  完了  ({downloaded/1024/1024:.0f}MB)          ")
    except urllib.error.URLError as e:
        print(f"\nエラー: {e}")
        if dest.exists():
            dest.unlink()
        sys.exit(1)


def _get_llama_binary_url() -> tuple[str, str]:
    """llama.cpp 最新リリースの Windows AVX2 zip URL とファイル名を返す。"""
    print("llama.cpp 最新バージョンを確認中...")
    req = urllib.request.Request(
        LLAMA_RELEASES_API, headers={"User-Agent": "keyhelper/1.0"}
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read())

    tag = data["tag_name"]
    print(f"  最新バージョン: {tag}")

    for asset in data["assets"]:
        name: str = asset["name"]
        # AVX2 x64 の Windows zip を優先
        if "win" in name and "avx2" in name and "x64" in name and name.endswith(".zip"):
            return asset["browser_download_url"], name

    # フォールバック: AVX なしの x64
    for asset in data["assets"]:
        name = asset["name"]
        if "win" in name and "x64" in name and name.endswith(".zip"):
            return asset["browser_download_url"], name

    raise RuntimeError("Windows 向けバイナリが見つかりませんでした。")


def setup_runtime():
    """llama-server.exe をダウンロード・展開する。"""
    server_exe = RUNTIME_DIR / "llama-server.exe"
    if server_exe.exists():
        print(f"llama-server は既に存在します: {server_exe}")
        return

    url, zip_name = _get_llama_binary_url()
    zip_path = RUNTIME_DIR / zip_name
    _download(url, zip_path, "llama.cpp バイナリ")

    print("展開中...")
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        # llama-server.exe と依存DLLだけ展開
        for member in zf.namelist():
            fname = Path(member).name
            if fname in ("llama-server.exe",) or fname.endswith(".dll"):
                target = RUNTIME_DIR / fname
                with zf.open(member) as src, target.open("wb") as dst:
                    dst.write(src.read())

    zip_path.unlink()
    print(f"完了: {server_exe}")


def setup_model(model_key: str = DEFAULT_MODEL):
    """GGUF モデルファイルをダウンロードする。"""
    if model_key not in MODELS:
        print(f"不明なモデル: {model_key}")
        print("利用可能:", list(MODELS.keys()))
        sys.exit(1)

    info = MODELS[model_key]
    dest = MODELS_DIR / info["file"]

    if dest.exists():
        print(f"モデルは既に存在します: {dest}")
        return str(dest)

    url = f"https://huggingface.co/{info['repo']}/resolve/main/{info['file']}"
    _download(url, dest, f"モデル: {model_key}")
    return str(dest)


def main():
    parser = argparse.ArgumentParser(description="KeyHelper ランタイムセットアップ")
    parser.add_argument("--list",  action="store_true", help="選択可能なモデル一覧")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"モデルキー (デフォルト: {DEFAULT_MODEL})")
    args = parser.parse_args()

    if args.list:
        print("利用可能なモデル:")
        for key, info in MODELS.items():
            mark = " ← デフォルト" if key == DEFAULT_MODEL else ""
            print(f"  {key:20s}  {info['desc']}{mark}")
        return

    print("=" * 55)
    print("KeyHelper ランタイムセットアップ")
    print("=" * 55)
    setup_runtime()
    print()
    model_path = setup_model(args.model)
    print()
    print("セットアップ完了。config.json を更新します...")

    config_file = Path(__file__).parent / "config.json"
    cfg = {}
    if config_file.exists():
        try:
            cfg = json.loads(config_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    cfg["model_path"] = model_path
    config_file.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  model_path = {model_path}")
    print("\npython main.py で起動できます。")


if __name__ == "__main__":
    main()
