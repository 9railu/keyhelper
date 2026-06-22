"""KeyHelper セットアップ UI。

python setup_ui.py              # または
python download_runtime.py --gui
"""

import threading
import tkinter as tk
from tkinter import ttk
from pathlib import Path

import config
import download_runtime as dr

_WINDOW_W = 500


class SetupWindow:
    def __init__(self):
        self._root = tk.Tk()
        self._root.title("KeyHelper セットアップ")
        self._root.resizable(False, False)
        self._root.columnconfigure(0, weight=1)

        self._model_var   = tk.StringVar(value=dr.DEFAULT_MODEL)
        self._progress    = tk.DoubleVar(value=0.0)
        self._status_text = tk.StringVar(value="")
        self._busy        = False

        self._build()
        self._refresh()

    # ──────────────────────────────────────────────
    # UI 構築
    # ──────────────────────────────────────────────

    def _build(self):
        root = self._root
        pad = dict(padx=14, pady=6)

        # ── ランタイム ──
        rf = ttk.LabelFrame(root, text="ランタイム (llama-server.exe)")
        rf.pack(fill="x", **pad, pady=(12, 4))

        self._runtime_icon  = ttk.Label(rf, text="", width=2)
        self._runtime_label = ttk.Label(rf, text="確認中...", anchor="w")
        self._runtime_btn   = ttk.Button(rf, text="ダウンロード", command=self._dl_runtime, width=16)
        self._runtime_icon.grid(row=0, column=0, padx=(8, 2), pady=8)
        self._runtime_label.grid(row=0, column=1, sticky="w", padx=4)
        self._runtime_btn.grid(row=0, column=2, padx=8, pady=6, sticky="e")
        rf.columnconfigure(1, weight=1)

        # ── モデル選択 ──
        mf = ttk.LabelFrame(root, text="モデル選択")
        mf.pack(fill="x", **pad, pady=4)

        self._rb_widgets: list[ttk.Radiobutton] = []
        self._model_status_labels: dict[str, ttk.Label] = {}
        for i, (key, info) in enumerate(dr.MODELS.items()):
            rb = ttk.Radiobutton(
                mf, text=f"{info['desc']}  ({info['size']})",
                value=key, variable=self._model_var,
            )
            rb.grid(row=i, column=0, sticky="w", padx=12, pady=3)
            sl = ttk.Label(mf, text="", foreground="#4a9", width=10)
            sl.grid(row=i, column=1, sticky="e", padx=8)
            self._rb_widgets.append(rb)
            self._model_status_labels[key] = sl

        # ── 進捗 ──
        pf = ttk.Frame(root)
        pf.pack(fill="x", padx=14, pady=4)
        pf.columnconfigure(0, weight=1)

        self._pbar = ttk.Progressbar(pf, variable=self._progress, maximum=100, length=_WINDOW_W - 28)
        self._pbar.grid(row=0, column=0, sticky="ew")

        self._status_label = ttk.Label(pf, textvariable=self._status_text, foreground="#555", anchor="w")
        self._status_label.grid(row=1, column=0, sticky="w", pady=(2, 0))

        # ── ボタン ──
        bf = ttk.Frame(root)
        bf.pack(fill="x", padx=14, pady=(4, 14))

        self._start_btn = ttk.Button(bf, text="ダウンロード開始", command=self._dl_model, width=18)
        self._start_btn.pack(side="left")

        ttk.Button(bf, text="閉じる", command=self._root.destroy, width=10).pack(side="right")

    # ──────────────────────────────────────────────
    # 状態更新
    # ──────────────────────────────────────────────

    def _refresh(self):
        if dr.runtime_installed():
            self._runtime_icon.config(text="✓", foreground="#4a9")
            self._runtime_label.config(text="インストール済み")
            self._runtime_btn.config(state="disabled")
        else:
            self._runtime_icon.config(text="✗", foreground="#c44")
            self._runtime_label.config(text="未インストール")
            self._runtime_btn.config(state="normal" if not self._busy else "disabled")

        cfg = config.load()
        active_path = cfg.get("model_path", "")
        for key, info in dr.MODELS.items():
            dest = dr.MODELS_DIR / info["file"]
            lbl  = self._model_status_labels[key]
            if str(dest) == active_path and dest.exists():
                lbl.config(text="使用中", foreground="#47a")
            elif dest.exists():
                lbl.config(text="インストール済", foreground="#4a9")
            else:
                lbl.config(text="未取得", foreground="#888")

    def _set_busy(self, busy: bool):
        self._busy = busy
        state = "disabled" if busy else "normal"
        self._start_btn.config(state=state)
        self._runtime_btn.config(state=state)
        for rb in self._rb_widgets:
            rb.config(state=state)

    def _on_progress(self, downloaded: int, total: int, label: str):
        """ダウンロードスレッドから呼ばれる → メインスレッドへ転送。"""
        def _update():
            if total > 0:
                pct = downloaded / total * 100
                mb  = downloaded / 1024 / 1024
                mbt = total / 1024 / 1024
                self._progress.set(pct)
                self._status_text.set(f"{label}  {pct:.1f}%  ({mb:.0f} / {mbt:.0f} MB)")
            else:
                self._status_text.set(f"{label}  {downloaded/1024/1024:.0f} MB")
        self._root.after(0, _update)

    def _finish(self, msg: str, ok: bool = True):
        def _update():
            self._progress.set(100 if ok else 0)
            color = "#4a9" if ok else "#c44"
            self._status_label.config(foreground=color)
            self._status_text.set(msg)
            self._set_busy(False)
            self._refresh()
        self._root.after(0, _update)

    # ──────────────────────────────────────────────
    # ダウンロード処理
    # ──────────────────────────────────────────────

    def _dl_runtime(self):
        self._set_busy(True)
        self._status_text.set("ランタイムのバージョンを確認中...")
        self._progress.set(0)

        def task():
            try:
                dr.setup_runtime(progress_cb=self._on_progress)
                self._finish("✓ ランタイムのダウンロード完了")
            except Exception as e:
                self._finish(f"エラー: {e}", ok=False)

        threading.Thread(target=task, daemon=True).start()

    def _dl_model(self):
        model_key = self._model_var.get()
        info = dr.MODELS[model_key]

        if dr.model_installed(model_key):
            # すでに存在 → 有効モデルとして設定するだけ
            dest = dr.MODELS_DIR / info["file"]
            cfg = config.load()
            cfg["model_path"] = str(dest)
            config.save(cfg)
            self._finish(f"✓ {model_key} を使用モデルに設定しました")
            return

        self._set_busy(True)
        self._progress.set(0)
        self._status_text.set("準備中...")

        def task():
            try:
                # ランタイム未インストールなら先にダウンロード
                if not dr.runtime_installed():
                    self._root.after(0, self._status_text.set, "ランタイムをダウンロード中...")
                    dr.setup_runtime(progress_cb=self._on_progress)

                # モデルダウンロード
                model_path = dr.setup_model(model_key, progress_cb=self._on_progress)

                # config.json に保存
                cfg = config.load()
                cfg["model_path"] = model_path
                config.save(cfg)

                self._finish(f"✓ {model_key} のセットアップ完了")
            except Exception as e:
                self._finish(f"エラー: {e}", ok=False)

        threading.Thread(target=task, daemon=True).start()

    # ──────────────────────────────────────────────

    def run(self):
        self._root.mainloop()


def main():
    SetupWindow().run()


if __name__ == "__main__":
    main()
