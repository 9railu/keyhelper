"""KeyHelper - キーボード配列ベースのタイピング補正ツール。

使い方:
  python main.py

初回セットアップ（LLM を使う場合）:
  python download_runtime.py

操作:
  1. 補正したいテキストを選択する
  2. Ctrl+Shift+Space を押す
  3. ポップアップで補正候補を確認
  4. Enter で適用、Esc でキャンセル
"""

import sys
import time
import threading
from pathlib import Path
import pyperclip
from pynput import keyboard

import config
import corrector
import llm
import popup
from keyboards import layout_description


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

            # Layer 2: llama-server による文脈補正（起動済みの場合）
            final_text = layer1_text
            layer1_hint = layer1_text if changes else None

            if self._cfg["use_llm"]:
                port = self._cfg.get("llm_port", llm.DEFAULT_PORT)
                if llm.is_available(port):
                    result = llm.correct_with_llm(
                        original, port=port, layer1_hint=layer1_hint
                    )
                    if result:
                        final_text = result

            popup.show(
                original=original,
                corrected=final_text,
                accept_callback=self._apply_correction,
                layer1_result=layer1_hint,
            )
        finally:
            self._processing = False

    def _get_selected_text(self) -> str:
        try:
            saved = pyperclip.paste()
        except Exception:
            saved = ""

        pyperclip.copy("")
        time.sleep(self._cfg["clipboard_wait_ms"] / 1000)

        ctrl = keyboard.Controller()
        with ctrl.pressed(keyboard.Key.ctrl):
            ctrl.press("c")
            ctrl.release("c")

        time.sleep(self._cfg["clipboard_wait_ms"] / 1000)

        selected = pyperclip.paste()
        if not selected:
            pyperclip.copy(saved)

        return selected

    def _apply_correction(self, corrected: str):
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
        layout = cfg.get("keyboard_layout", "qwerty")
        print("KeyHelper 起動  ホットキー: Ctrl+Shift+Space")
        print(f"  Layer 1 : キーボード配列補正  配列={layout_description(layout)}")

        if cfg["use_llm"]:
            model_path = cfg.get("model_path", "")
            if model_path:
                started = llm.start_server(
                    model_path=model_path,
                    port=cfg.get("llm_port", llm.DEFAULT_PORT),
                    n_ctx=cfg.get("llm_n_ctx", 512),
                    n_threads=cfg.get("llm_n_threads", 4),
                )
                if started:
                    print(f"  Layer 2 : llama-server 起動中（バックグラウンド）")
                    print(f"    モデル : {Path(model_path).name}")
                else:
                    print("  Layer 2 : 無効 — runtime/llama-server.exe またはモデルが見つかりません")
                    print("            python download_runtime.py でセットアップしてください")
            else:
                print("  Layer 2 : 無効 — model_path 未設定")
                print("            python download_runtime.py でモデルをダウンロードしてください")
        else:
            print("  Layer 2 : 無効 (config.json: use_llm=true で有効)")

        print("\n終了するには Ctrl+C を押してください。\n")

        try:
            with keyboard.Listener(
                on_press=self._on_press, on_release=self._on_release
            ) as self._listener:
                self._listener.join()
        finally:
            llm.stop_server()


def main():
    helper = KeyHelper()
    try:
        helper.run()
    except KeyboardInterrupt:
        print("\nKeyHelper を終了します。")
        sys.exit(0)


if __name__ == "__main__":
    main()
