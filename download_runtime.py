"""llama.cpp Windows バイナリと GGUF モデルの初回セットアップ。

CLI:
  python download_runtime.py          # バイナリ + デフォルトモデルをダウンロード
  python download_runtime.py --list   # 選択可能なモデル一覧を表示
  python download_runtime.py --model qwen2.5-1.5b

GUI:
  python download_runtime.py --gui
"""

import sys
import json
import zipfile
import argparse
import urllib.request
import urllib.error
from pathlib import Path
from typing import Callable, Optional

RUNTIME_DIR = Path(__file__).parent / "runtime"
MODELS_DIR  = Path(__file__).parent / "models"

LLAMA_RELEASES_API = "https://api.github.com/repos/ggml-org/llama.cpp/releases/latest"

MODELS = {
    "qwen2.5-0.5b": {
        "desc": "Qwen2.5 0.5B Instruct Q4 — 日英両対応",
        "size": "約394MB",
        "repo": "Qwen/Qwen2.5-0.5B-Instruct-GGUF",
        "file": "qwen2.5-0.5b-instruct-q4_k_m.gguf",
    },
    "qwen2.5-1.5b": {
        "desc": "Qwen2.5 1.5B Instruct Q4 — より高精度・日英両対応",
        "size": "約1GB",
        "repo": "Qwen/Qwen2.5-1.5B-Instruct-GGUF",
        "file": "qwen2.5-1.5b-instruct-q4_k_m.gguf",
    },
    "smollm2-360m": {
        "desc": "SmolLM2 360M Instruct Q4 — 英語特化・超高速",
        "size": "約230MB",
        "repo": "HuggingFaceTB/SmolLM2-360M-Instruct-GGUF",
        "file": "smollm2-360m-instruct-q4_k_m.gguf",
    },
}
DEFAULT_MODEL = "qwen2.5-0.5b"

ProgressCb = Callable[[int, int, str], None]  # (downloaded_bytes, total_bytes, label)


def _download(url: str, dest: Path, label: str, progress_cb: Optional[ProgressCb] = None):
    """ファイルをダウンロードする。progress_cb(downloaded, total, label) を呼ぶ。"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not progress_cb:
        print(f"ダウンロード中: {label}")
        print(f"  {url}")

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "keyhelper/1.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            total = int(resp.headers.get("Content-Length", 0))
            downloaded = 0
            with dest.open("wb") as f:
                while True:
                    chunk = resp.read(512 * 1024)
                    if not chunk:
                        break
                    f.write(chunk)
                    downloaded += len(chunk)
                    if progress_cb:
                        progress_cb(downloaded, total, label)
                    elif total:
                        pct = downloaded / total * 100
                        print(
                            f"\r  {pct:5.1f}%  {downloaded/1024/1024:.0f}MB / {total/1024/1024:.0f}MB",
                            end="", flush=True,
                        )
        if not progress_cb:
            print(f"\r  完了  ({downloaded/1024/1024:.0f}MB)          ")
    except urllib.error.URLError as e:
        if dest.exists():
            dest.unlink()
        raise RuntimeError(f"ダウンロード失敗: {e}") from e


def _get_llama_binary_url() -> tuple[str, str]:
    req = urllib.request.Request(LLAMA_RELEASES_API, headers={"User-Agent": "keyhelper/1.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read())

    for asset in data["assets"]:
        name: str = asset["name"]
        if "win" in name and "avx2" in name and "x64" in name and name.endswith(".zip"):
            return asset["browser_download_url"], name

    for asset in data["assets"]:
        name = asset["name"]
        if "win" in name and "x64" in name and name.endswith(".zip"):
            return asset["browser_download_url"], name

    raise RuntimeError("Windows 向けバイナリが見つかりませんでした。")


def runtime_installed() -> bool:
    return (RUNTIME_DIR / "llama-server.exe").exists()


def model_installed(model_key: str) -> bool:
    info = MODELS.get(model_key)
    if not info:
        return False
    return (MODELS_DIR / info["file"]).exists()


def setup_runtime(progress_cb: Optional[ProgressCb] = None):
    """llama-server.exe をダウンロード・展開する。"""
    server_exe = RUNTIME_DIR / "llama-server.exe"
    if server_exe.exists():
        if not progress_cb:
            print(f"llama-server は既に存在します: {server_exe}")
        return

    if not progress_cb:
        print("llama.cpp 最新バージョンを確認中...")
    url, zip_name = _get_llama_binary_url()
    zip_path = RUNTIME_DIR / zip_name
    _download(url, zip_path, "llama-server バイナリ", progress_cb)

    if not progress_cb:
        print("展開中...")
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.namelist():
            fname = Path(member).name
            if fname == "llama-server.exe" or fname.endswith(".dll"):
                target = RUNTIME_DIR / fname
                with zf.open(member) as src, target.open("wb") as dst:
                    dst.write(src.read())
    zip_path.unlink()

    if not progress_cb:
        print(f"完了: {server_exe}")


def setup_model(model_key: str = DEFAULT_MODEL, progress_cb: Optional[ProgressCb] = None) -> str:
    """GGUF モデルファイルをダウンロードして、そのパスを返す。"""
    if model_key not in MODELS:
        raise ValueError(f"不明なモデル: {model_key}")

    info = MODELS[model_key]
    dest = MODELS_DIR / info["file"]

    if dest.exists():
        if not progress_cb:
            print(f"モデルは既に存在します: {dest}")
        return str(dest)

    url = f"https://huggingface.co/{info['repo']}/resolve/main/{info['file']}"
    _download(url, dest, info["file"], progress_cb)
    return str(dest)


def _save_model_path(model_path: str):
    config_file = Path(__file__).parent / "config.json"
    cfg: dict = {}
    if config_file.exists():
        try:
            cfg = json.loads(config_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    cfg["model_path"] = model_path
    config_file.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="KeyHelper ランタイムセットアップ")
    parser.add_argument("--list",  action="store_true", help="選択可能なモデル一覧")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"モデルキー (デフォルト: {DEFAULT_MODEL})")
    parser.add_argument("--gui",   action="store_true",  help="GUIセットアップを開く")
    args = parser.parse_args()

    if args.gui:
        from setup_ui import SetupWindow
        SetupWindow().run()
        return

    if args.list:
        print("利用可能なモデル:")
        for key, info in MODELS.items():
            mark = " ← デフォルト" if key == DEFAULT_MODEL else ""
            installed = " [インストール済]" if model_installed(key) else ""
            print(f"  {key:20s}  {info['desc']}  {info['size']}{installed}{mark}")
        return

    print("=" * 55)
    print("KeyHelper ランタイムセットアップ")
    print("=" * 55)
    setup_runtime()
    print()
    model_path = setup_model(args.model)
    print()
    _save_model_path(model_path)
    print(f"config.json を更新しました  model_path = {model_path}")
    print("\npython main.py で起動できます。")


if __name__ == "__main__":
    main()
