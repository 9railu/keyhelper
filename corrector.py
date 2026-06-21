"""Layer 1: Rule-based keyboard-layout correction.

補正パイプライン:
  英語トークン → pyspellchecker (OSS頻度辞書) + QWERTYルール
  日本語トークン → janome形態素解析 + 二重文字検出
"""

import re
from typing import Optional
from spellchecker import SpellChecker

from keyboards import get_neighbors

# ─────────────────────────────────────────────────────────────
# 英語 spellchecker（起動時に一度だけ初期化）
# ─────────────────────────────────────────────────────────────
_en_spell = SpellChecker(language="en")


def _is_known_en(word: str) -> bool:
    return bool(_en_spell.known([word.lower()]))


# ─────────────────────────────────────────────────────────────
# 共通ユーティリティ
# ─────────────────────────────────────────────────────────────

def _is_english_token(token: str) -> bool:
    return bool(token) and all(c.isascii() for c in token)


def _strip_punct(word: str) -> tuple[str, str, str]:
    """前後の記号を分離: (前, 本体, 後)"""
    m = re.match(r"^([^a-zA-Z0-9]*)([a-zA-Z0-9'-]*)([^a-zA-Z0-9]*)$", word)
    if m:
        return m.group(1), m.group(2), m.group(3)
    return "", word, ""


def _restore_case(original: str, corrected: str) -> str:
    if original[0].isupper():
        return corrected.capitalize()
    return corrected


# ─────────────────────────────────────────────────────────────
# 英語 Layer 1 補正ルール
# ─────────────────────────────────────────────────────────────

def _fix_double_keys(lower: str) -> Optional[str]:
    """連打ミス補正: goood→good, tthe→the
    各ランを1文字ずつ減らして辞書に当たる最長候補を返す。
    """
    runs = list(re.finditer(r"(.)\1+", lower))
    if not runs:
        return None
    # 最初のランだけ対象（複数ランは LLM に委ねる）
    m = runs[0]
    char = m.group(1)
    run_len = m.end() - m.start()
    for n in range(run_len - 1, 0, -1):
        candidate = lower[: m.start()] + char * n + lower[m.end() :]
        if _is_known_en(candidate):
            return candidate
    # 辞書ヒットなし → 最小化候補だけ返す（LLM ヒント用）
    minimal = re.sub(r"(.)\1+", r"\1", lower)
    return minimal if minimal != lower else None


def _fix_transposition(lower: str) -> Optional[str]:
    """文字転置補正: teh→the（候補が1つだけの場合のみ）"""
    candidates = []
    for i in range(len(lower) - 1):
        swapped = lower[:i] + lower[i + 1] + lower[i] + lower[i + 2 :]
        if swapped != lower and _is_known_en(swapped):
            candidates.append(swapped)
    return candidates[0] if len(candidates) == 1 else None


def _fix_neighbor_key(lower: str, layout: str) -> Optional[str]:
    """QWERTY隣接キー押し間違い補正: wirk→work（候補1つのみ）"""
    candidates = []
    for i, ch in enumerate(lower):
        for neighbor in get_neighbors(ch, layout):
            candidate = lower[:i] + neighbor + lower[i + 1 :]
            if _is_known_en(candidate):
                candidates.append(candidate)
    return candidates[0] if len(candidates) == 1 else None


def correct_english_word(word: str, layout: str = "qwerty") -> Optional[str]:
    """英単語1つを補正。変化なしの場合は None を返す。"""
    if not word or not _is_english_token(word):
        return None
    pre, body, post = _strip_punct(word)
    if not body:
        return None
    lower = body.lower()

    if _is_known_en(lower):
        return None  # 正しい単語

    # 1. 連打ミス（キーボード固有ルール）
    fixed = _fix_double_keys(lower)
    if fixed and fixed != lower and _is_known_en(fixed):
        return pre + _restore_case(body, fixed) + post

    # 2. pyspellchecker（頻度ランキング込み）でまず補正を試みる
    #    → 転置ミス (teh→the) は "the" の頻度 >> "eth" なので正しく選ばれる
    suggestion = _en_spell.correction(lower)
    if suggestion and suggestion != lower:
        return pre + _restore_case(body, suggestion) + post

    # 3. QWERTYキー隣接補正（spellchecker が拾えなかった場合）
    fixed = _fix_neighbor_key(lower, layout)
    if fixed and fixed != lower:
        return pre + _restore_case(body, fixed) + post

    return None


# ─────────────────────────────────────────────────────────────
# 日本語 Layer 1 補正ルール（janome）
# ─────────────────────────────────────────────────────────────

_ja_tokenizer = None


def _get_ja_tokenizer():
    global _ja_tokenizer
    if _ja_tokenizer is None:
        try:
            from janome.tokenizer import Tokenizer
            _ja_tokenizer = Tokenizer()
        except ImportError:
            _ja_tokenizer = False  # janome 未インストール
    return _ja_tokenizer if _ja_tokenizer is not False else None


# 二重にしても正しい日本語になる文字（長音・促音など）
_JA_VALID_DOUBLES = set("ーっッ")


def _reduce_ja_runs(text: str) -> Optional[str]:
    """日本語の高確率タイポパターンを補正する。
    補正対象:
      1. 末尾の連続同一文字   例: ありがとうう → ありがとう
      2. 3文字以上の連続     例: ほほほんとう → ほんとう
    内部の2連続（おお、ほほ等）は正しい日本語の場合が多いためLLMに委ねる。
    """
    changed = False
    result = text

    def reducer(m: re.Match) -> str:
        nonlocal changed
        char = m.group(1)
        run_len = len(m.group(0))
        if char in _JA_VALID_DOUBLES:
            return m.group(0)  # 長音・促音は触らない
        # 3文字以上 → 1文字に縮める
        if run_len >= 3:
            changed = True
            return char
        # 2文字の末尾 → 末尾判定は呼び出し元で
        return m.group(0)

    result = re.sub(r"(.)\1+", reducer, result)

    # 末尾2連続同一文字の補正（長音・促音除く）
    m = re.search(r"(.)\1$", result)
    if m and m.group(1) not in _JA_VALID_DOUBLES:
        result = result[:-1]
        changed = True

    return result if changed else None


def correct_japanese_token(token: str) -> Optional[str]:
    """日本語トークンの補正（Layer 1: 高確率パターンのみ）。"""
    return _reduce_ja_runs(token)


# ─────────────────────────────────────────────────────────────
# テキスト全体の補正エントリポイント
# ─────────────────────────────────────────────────────────────

def correct_text(
    text: str, layout: str = "qwerty"
) -> tuple[str, list[tuple[str, str]]]:
    """テキスト全体に Layer 1 補正を適用する。
    Returns:
        (corrected_text, [(original_token, corrected_token), ...])
    """
    changes: list[tuple[str, str]] = []
    tokens = re.split(r"(\s+)", text)
    result_tokens = []

    for token in tokens:
        if re.match(r"\s+", token):
            result_tokens.append(token)
            continue

        if _is_english_token(token):
            fixed = correct_english_word(token, layout)
        else:
            fixed = correct_japanese_token(token)

        if fixed and fixed != token:
            changes.append((token, fixed))
            result_tokens.append(fixed)
        else:
            result_tokens.append(token)

    return "".join(result_tokens), changes
