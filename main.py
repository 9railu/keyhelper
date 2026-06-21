"""KeyHelper - キーボード配列ベースのタイピング補正ツール。

使い方:
  python main.py

操作:
  1. 補正したいテキストを選択する
  2. Ctrl+Shift+Space を押す
  3. ポップアップで補正候補を確認
  4. Enter で適用、Esc でキャンセル
"""

import sys
import time
import threading
import pyperclip
from pynput import keyboard

import config
import corrector
import llm
import popup
from keyboards import layout_description, AVAILABLE_LAYOUTS


class KeyHelper:
    def __init__(self):
        self._cfg = config.load()
        self._pressed: set = set()
        self._listener: keyboard.Listener | None = None
        self._processing = False

    # ─────────────────────────────────────────────
    # ホットキー検出
    # ─────────────────────────────────────────────

    def _hotkey_set(self) -> set[str]:
        return set(self._cfg["hotkey_combo"])

    def _key_name(self, key) -> str:
        try:
            return key.char.lower()
        except AttributeError:
            return key.name.lower() if hasattr(key, "name") else str(key).lower()

    def _on_press(self, key):
        self._pressed.add(self._key_name(key))
        if self._hotkey_set().issubset(self._pressed) and not self._processing:
            self._processing = True
            threading.Thread(target=self._run_correction, daemon=True).start()

    def _on_release(self, key):
        self._pressed.discard(self._key_name(key))
        if key == keyboard.Key.esc and not self._pressed:
            self._processing = False

    # ─────────────────────────────────────────────
    # 補正パイプライン
    # ─────────────────────────────────────────────

    def _run_correction(self):
        try:
            original = self._get_selected_text()
            if not original or not original.strip():
                self._processing = False
                return

            # Layer 1: キーボード配列ルール補正
            layout = self._cfg.get("keyboard_layout", "qwerty")
            layer1_text, changes = corrector.correct_text(original, layout)

            # Layer 2: ollama による文脈補正（利用可能な場合）
            final_text = layer1_text
            layer1_hint = layer1_text if changes else None

            if self._cfg["use_llm"]:
                base_url = self._cfg["ollama_url"]
                model = self._cfg["ollama_model"]
                if llm.is_available(base_url):
                    result = llm.correct_with_llm(
                        original, base_url, model, layer1_hint=layer1_hint
                    )
                    if result:
                        final_text = result

            # ポップアップ表示（GUIはメインスレッドでも動くが別 threading でOK）
            popup.show(
                original=original,
                corrected=final_text,
                accept_callback=self._apply_correction,
                layer1_result=layer1_hint,
            )
        finally:
            self._processing = False

    def _get_selected_text(self) -> str:
        """選択テキストをクリップボード経由で取得する。"""
        # 現在のクリップボードを退避
        try:
            saved = pyperclip.paste()
        except Exception:
            saved = ""

        pyperclip.copy("")
        time.sleep(self._cfg["clipboard_wait_ms"] / 1000)

        # Ctrl+C をシミュレート
        ctrl = keyboard.Controller()
        with ctrl.pressed(keyboard.Key.ctrl):
            ctrl.press("c")
            ctrl.release("c")

        time.sleep(self._cfg["clipboard_wait_ms"] / 1000)

        selected = pyperclip.paste()

        # 取得できなかった場合はクリップボードを元に戻す
        if not selected:
            pyperclip.copy(saved)

        return selected

    def _apply_correction(self, corrected: str):
        """補正テキストをクリップボード経由で貼り付ける。"""
        pyperclip.copy(corrected)
        time.sleep(0.05)
        ctrl = keyboard.Controller()
        with ctrl.pressed(keyboard.Key.ctrl):
            ctrl.press("v")
            ctrl.release("v")

    # ─────────────────────────────────────────────
    # 起動 / 停止
    # ─────────────────────────────────────────────

    def run(self):
        cfg = self._cfg
        hotkey = "+".join(cfg["hotkey_combo"])
        layout = cfg.get("keyboard_layout", "qwerty")
        print(f"KeyHelper 起動中  ホットキー: Ctrl+Shift+Space ({hotkey})")
        print(f"  Layer 1 : キーボード配列補正  配列={layout_description(layout)}")

        if cfg["use_llm"]:
            base_url = cfg["ollama_url"]
            if llm.is_available(base_url):
                models = llm.list_models(base_url)
                model = cfg["ollama_model"]
                status = "✓ 利用可能" if model in models else f"△ モデル未取得 (ollama pull {model})"
                print(f"  Layer 2 : ollama {model}  {status}")
            else:
                print(f"  Layer 2 : ollama 未起動 → Layer 1 のみで動作")
        else:
            print(f"  Layer 2 : 無効 (config.json で use_llm: true にすると有効)")

        print("\n終了するには Ctrl+C を押してください。\n")

        with keyboard.Listener(
            on_press=self._on_press, on_release=self._on_release
        ) as self._listener:
            self._listener.join()


def main():
    helper = KeyHelper()
    try:
        helper.run()
    except KeyboardInterrupt:
        print("\nKeyHelper を終了します。")
        sys.exit(0)


if __name__ == "__main__":
    main()
