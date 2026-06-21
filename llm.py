"""Layer 2: ollama local LLM による文脈補正。"""

import json
import urllib.request
import urllib.error
from typing import Optional


def _post(url: str, payload: dict, timeout: int = 15) -> Optional[dict]:
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except (urllib.error.URLError, json.JSONDecodeError, TimeoutError):
        return None


def is_available(base_url: str) -> bool:
    """ollama が起動しているか確認する。"""
    try:
        with urllib.request.urlopen(f"{base_url}/api/tags", timeout=2) as resp:
            return resp.status == 200
    except Exception:
        return False


def list_models(base_url: str) -> list[str]:
    try:
        with urllib.request.urlopen(f"{base_url}/api/tags", timeout=3) as resp:
            data = json.loads(resp.read())
            return [m["name"] for m in data.get("models", [])]
    except Exception:
        return []


PROMPT_TEMPLATE = """\
以下のテキストに含まれるタイピングミス（キーボードの押し間違い、同じキーを二度押した誤り、文字の入れ替わりなど）を修正してください。
意味や文体は変えず、誤字だけを直してください。
修正後のテキストのみを返してください。説明は不要です。

テキスト:
{text}"""


def correct_with_llm(
    text: str,
    base_url: str,
    model: str,
    layer1_hint: Optional[str] = None,
    timeout: int = 15,
) -> Optional[str]:
    """
    ollama を使ってテキストの文脈補正を行う。
    layer1_hint: Layer 1 が出した補正結果（参考情報として渡す）
    """
    prompt_text = text
    if layer1_hint and layer1_hint != text:
        prompt_text = (
            f"元のテキスト:\n{text}\n\n"
            f"キーボード配列ルールによる仮補正:\n{layer1_hint}\n\n"
            "上記を参考に、最終的な正しいテキストを返してください。"
        )
    else:
        prompt_text = PROMPT_TEMPLATE.format(text=text)

    payload = {
        "model": model,
        "prompt": prompt_text,
        "stream": False,
        "options": {
            "temperature": 0.0,
            "num_predict": len(text) * 3,
        },
    }
    result = _post(f"{base_url}/api/generate", payload, timeout=timeout)
    if result and "response" in result:
        return result["response"].strip()
    return None
