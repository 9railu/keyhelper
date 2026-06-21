"""Layer 2: llama-server（llama.cpp）による文脈補正。

llama-server は download_runtime.py でダウンロードした runtime/llama-server.exe を使う。
アプリ起動時にバックグラウンドでサーバーを立ち上げ、準備完了後にホットキー補正で利用する。
"""

import json
import subprocess
import threading
import time
import urllib.request
import urllib.error
from pathlib import Path
from typing import Optional

RUNTIME_DIR = Path(__file__).parent / "runtime"
DEFAULT_PORT = 18765

_proc: Optional[subprocess.Popen] = None
_ready = False
_lock = threading.Lock()


def _url(port: int) -> str:
    return f"http://127.0.0.1:{port}"


def _health_ok(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"{_url(port)}/health", timeout=1) as r:
            return r.status == 200
    except Exception:
        return False


def start_server(
    model_path: str,
    port: int = DEFAULT_PORT,
    n_ctx: int = 512,
    n_threads: int = 4,
) -> bool:
    """llama-server をバックグラウンドで起動する。すでに起動済みなら何もしない。"""
    global _proc, _ready

    with _lock:
        if _health_ok(port):
            _ready = True
            return True

        exe = RUNTIME_DIR / "llama-server.exe"
        if not exe.exists() or not Path(model_path).exists():
            return False

        _proc = subprocess.Popen(
            [
                str(exe),
                "--model", model_path,
                "--port", str(port),
                "--ctx-size", str(n_ctx),
                "--threads", str(n_threads),
                "--log-disable",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def _wait_ready():
        global _ready
        for _ in range(120):  # 最大60秒待つ
            if _proc and _proc.poll() is not None:
                return  # プロセスが異常終了
            if _health_ok(port):
                _ready = True
                return
            time.sleep(0.5)

    threading.Thread(target=_wait_ready, daemon=True).start()
    return True


def stop_server():
    global _proc, _ready
    with _lock:
        if _proc:
            _proc.terminate()
            try:
                _proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                _proc.kill()
            _proc = None
        _ready = False


def is_available(port: int = DEFAULT_PORT) -> bool:
    return _ready and _health_ok(port)


_PROMPT = """\
以下のテキストに含まれるタイピングミス（キーボードの押し間違い、同じキーを二度押した誤り、文字の入れ替わりなど）を修正してください。
意味や文体は変えず、誤字だけを直してください。
修正後のテキストのみを返してください。説明は不要です。

テキスト:
{text}"""


def correct_with_llm(
    text: str,
    port: int = DEFAULT_PORT,
    layer1_hint: Optional[str] = None,
    timeout: int = 15,
) -> Optional[str]:
    """llama-server の /v1/chat/completions でテキストを補正する。"""
    if not is_available(port):
        return None

    if layer1_hint and layer1_hint != text:
        content = (
            f"元のテキスト:\n{text}\n\n"
            f"キーボード配列ルールによる仮補正:\n{layer1_hint}\n\n"
            "上記を参考に、最終的な正しいテキストを返してください。"
        )
    else:
        content = _PROMPT.format(text=text)

    payload = json.dumps({
        "model": "local",
        "messages": [{"role": "user", "content": content}],
        "temperature": 0.0,
        "max_tokens": max(len(text) * 3, 64),
        "stream": False,
    }).encode()

    req = urllib.request.Request(
        f"{_url(port)}/v1/chat/completions",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            result = json.loads(resp.read())
            return result["choices"][0]["message"]["content"].strip()
    except Exception:
        return None
