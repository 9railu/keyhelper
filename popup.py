"""補正候補ポップアップ（tkinter）。"""

import tkinter as tk
from tkinter import font as tkfont
import ctypes
import ctypes.wintypes
from typing import Optional, Callable


def _get_cursor_pos() -> tuple[int, int]:
    pt = ctypes.wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def _diff_markup(original: str, corrected: str) -> list[tuple[str, bool]]:
    """変更箇所を (文字列, 変更あり) のリストで返す。簡易実装。"""
    if original == corrected:
        return [(original, False)]
    return [(original, True)]


class CorrectionPopup:
    """
    補正候補を表示するポップアップウィンドウ。
    Enter/Tab → accept_callback(corrected)
    Esc       → dismiss
    """

    def __init__(
        self,
        original: str,
        corrected: str,
        accept_callback: Callable[[str], None],
        layer1_result: Optional[str] = None,
    ):
        self._accept_cb = accept_callback
        self._corrected = corrected
        self._original = original

        root = tk.Tk()
        root.withdraw()

        self._win = tk.Toplevel(root)
        self._win.title("KeyHelper")
        self._win.resizable(False, False)
        self._win.attributes("-topmost", True)
        self._win.configure(bg="#1e1e2e")

        # ウィンドウ枠なし＋角丸風
        self._win.overrideredirect(True)

        self._build_ui(original, corrected, layer1_result)
        self._position_near_cursor()

        self._win.bind("<Return>", lambda _: self._accept())
        self._win.bind("<Tab>", lambda _: self._accept())
        self._win.bind("<Escape>", lambda _: self._dismiss())
        self._win.focus_force()

        root.mainloop()

    def _build_ui(self, original: str, corrected: str, layer1: Optional[str]):
        pad = dict(padx=12, pady=6)

        header = tk.Label(
            self._win,
            text="KeyHelper  Ctrl+Shift+Space",
            bg="#313244",
            fg="#cdd6f4",
            font=("Consolas", 9),
            anchor="w",
        )
        header.pack(fill="x", ipady=4, **pad)

        # 元テキスト
        tk.Label(
            self._win, text="元のテキスト:", bg="#1e1e2e", fg="#a6adc8",
            font=("Consolas", 9), anchor="w"
        ).pack(fill="x", padx=12, pady=(8, 0))
        orig_box = tk.Label(
            self._win,
            text=original[:120] + ("…" if len(original) > 120 else ""),
            bg="#313244",
            fg="#f38ba8",
            font=("Consolas", 11),
            anchor="w",
            wraplength=500,
            justify="left",
        )
        orig_box.pack(fill="x", padx=12, pady=(2, 0))

        # 補正テキスト
        tk.Label(
            self._win, text="補正後:", bg="#1e1e2e", fg="#a6adc8",
            font=("Consolas", 9), anchor="w"
        ).pack(fill="x", padx=12, pady=(8, 0))
        fix_box = tk.Label(
            self._win,
            text=corrected[:120] + ("…" if len(corrected) > 120 else ""),
            bg="#313244",
            fg="#a6e3a1",
            font=("Consolas", 11, "bold"),
            anchor="w",
            wraplength=500,
            justify="left",
        )
        fix_box.pack(fill="x", padx=12, pady=(2, 0))

        if layer1 and layer1 != corrected and layer1 != original:
            tk.Label(
                self._win, text=f"配列補正のみ: {layer1[:80]}",
                bg="#1e1e2e", fg="#6c7086",
                font=("Consolas", 8), anchor="w"
            ).pack(fill="x", padx=12, pady=(4, 0))

        # ボタン
        btn_frame = tk.Frame(self._win, bg="#1e1e2e")
        btn_frame.pack(fill="x", padx=12, pady=10)

        accept_btn = tk.Button(
            btn_frame,
            text="適用  [Enter]",
            command=self._accept,
            bg="#89b4fa",
            fg="#1e1e2e",
            font=("Consolas", 10, "bold"),
            relief="flat",
            padx=10,
            pady=4,
            cursor="hand2",
        )
        accept_btn.pack(side="left", padx=(0, 8))

        cancel_btn = tk.Button(
            btn_frame,
            text="キャンセル  [Esc]",
            command=self._dismiss,
            bg="#45475a",
            fg="#cdd6f4",
            font=("Consolas", 10),
            relief="flat",
            padx=10,
            pady=4,
            cursor="hand2",
        )
        cancel_btn.pack(side="left")

    def _position_near_cursor(self):
        self._win.update_idletasks()
        cx, cy = _get_cursor_pos()
        w = self._win.winfo_reqwidth()
        h = self._win.winfo_reqheight()
        sw = self._win.winfo_screenwidth()
        sh = self._win.winfo_screenheight()
        x = min(cx + 10, sw - w - 10)
        y = min(cy + 20, sh - h - 40)
        self._win.geometry(f"+{x}+{y}")

    def _accept(self):
        cb = self._accept_cb
        val = self._corrected
        self._win.destroy()
        cb(val)

    def _dismiss(self):
        self._win.destroy()


def show(
    original: str,
    corrected: str,
    accept_callback: Callable[[str], None],
    layer1_result: Optional[str] = None,
):
    """ポップアップを表示する。テキストが同じ場合は通知のみ。"""
    if original == corrected:
        _notify_no_change()
        return
    CorrectionPopup(original, corrected, accept_callback, layer1_result)


def _notify_no_change():
    root = tk.Tk()
    root.withdraw()
    win = tk.Toplevel(root)
    win.overrideredirect(True)
    win.attributes("-topmost", True)
    win.configure(bg="#1e1e2e")
    tk.Label(
        win, text=" KeyHelper: 補正箇所なし ",
        bg="#313244", fg="#a6adc8", font=("Consolas", 10), padx=10, pady=8
    ).pack()
    cx, cy = _get_cursor_pos()
    win.geometry(f"+{cx + 10}+{cy + 20}")
    win.after(1800, lambda: (win.destroy(), root.destroy()))
    root.mainloop()
