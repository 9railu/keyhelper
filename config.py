import json
from pathlib import Path

CONFIG_FILE = Path(__file__).parent / "config.json"

DEFAULTS = {
    "hotkey_combo": ["ctrl", "shift", "space"],
    "keyboard_layout": "qwerty",    # qwerty / azerty / dvorak / jis
    "model_path": "",               # GGUFモデルのパス（空で LLM 無効）
    "llm_port": 18765,              # llama-server のポート
    "llm_n_ctx": 512,               # コンテキスト長
    "llm_n_threads": 4,             # CPUスレッド数
    "use_llm": True,
    "clipboard_wait_ms": 120,
}


def load() -> dict:
    cfg = dict(DEFAULTS)
    if CONFIG_FILE.exists():
        try:
            cfg.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
        except Exception:
            pass
    return cfg


def save(cfg: dict) -> None:
    CONFIG_FILE.write_text(
        json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8"
    )
