import json
from pathlib import Path

CONFIG_FILE = Path(__file__).parent / "config.json"

DEFAULTS = {
    "hotkey_combo": ["ctrl", "shift", "space"],
    "keyboard_layout": "qwerty",          # qwerty / azerty / dvorak / jis
    "ollama_url": "http://localhost:11434",
    "ollama_model": "qwen2.5:0.5b",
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
