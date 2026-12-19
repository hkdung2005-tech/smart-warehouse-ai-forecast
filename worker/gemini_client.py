import json
import os
import socket
import urllib.error
import urllib.request
from typing import Optional

from worker.config import GEMINI_API_KEY, GEMINI_API_URL

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
REQUEST_TIMEOUT_SECONDS = 60
EXPLANATION_SYSTEM_PROMPT = (
    "Bạn là trợ lý kho hàng thông minh. Hãy viết một lời giải thích ngắn gọn (1-3 câu) "
    "cho kết quả dự báo và đề xuất nhập hàng dựa trên dữ liệu được cung cấp. "
    "Không tự tính lại hoặc thay đổi forecast_qty và suggested_qty."
)


class GeminiError(Exception):
    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message)
        self.status_code = status_code


def _sanitize_error(message: str, api_key: str) -> str:
    if api_key:
        return message.replace(api_key, "[REDACTED]")
    return message


def _is_real_gemini_url(api_url: str) -> bool:
    lowered = api_url.lower()
    return "generativelanguage.googleapis.com" in lowered or ":generatecontent" in lowered


def _build_real_gemini_url(api_url: str, model: str) -> str:
    if "{model}" in api_url:
        return api_url.format(model=model)
    stripped = api_url.rstrip("/")
    if ":generatecontent" in stripped.lower():
        return stripped
    if stripped.endswith("/models"):
        return f"{stripped}/{model}:generateContent"
    if stripped.endswith("/v1beta") or stripped.endswith("/v1"):
        return f"{stripped}/models/{model}:generateContent"
    return f"{stripped}/v1beta/models/{model}:generateContent"


def _post_json(url: str, body: dict, headers: dict, timeout: int, api_key: str) -> tuple[int, object]:
    data_bytes = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data_bytes, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status_code = resp.status
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        raw_err = ""
        try:
            raw_err = exc.read().decode("utf-8", errors="replace")
        except Exception:
            raw_err = ""
        detail = _sanitize_error(raw_err or f"Gemini returned HTTP {exc.code}", api_key)
        raise GeminiError(detail, exc.code) from exc
    except (urllib.error.URLError, TimeoutError, socket.timeout, OSError) as exc:
        raise GeminiError(_sanitize_error(str(exc), api_key)) from exc

    try:
        return status_code, json.loads(raw)
    except ValueError as exc:
        raise GeminiError("Gemini response must be JSON", status_code) from exc


def _extract_gemini_text(data: object, status_code: int) -> str:
    if not isinstance(data, dict):
        raise GeminiError("Gemini response must be a JSON object", status_code)
    candidates = data.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise GeminiError("Gemini response must contain non-empty 'candidates'", status_code)
    content = candidates[0].get("content") if isinstance(candidates[0], dict) else None
    parts = content.get("parts") if isinstance(content, dict) else None
    if not isinstance(parts, list) or not parts:
        raise GeminiError("Gemini response candidate must contain 'parts'", status_code)

    texts = [
        part.get("text").strip()
        for part in parts
        if isinstance(part, dict) and isinstance(part.get("text"), str) and part.get("text").strip()
    ]
    if not texts:
        raise GeminiError("Gemini response must contain non-empty text", status_code)
    return "\n".join(texts)


def _call_mock(payload: str, api_url: str, api_key: str, timeout: int) -> str:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    status_code, data = _post_json(api_url, {"payload": payload}, headers, timeout, api_key)
    if not isinstance(data, dict):
        raise GeminiError("Gemini response must be a JSON object", status_code)
    result = data.get("result")
    if not isinstance(result, str):
        raise GeminiError("Gemini response must contain a string 'result'", status_code)
    return result


def _call_real_gemini(payload: str, api_url: str, api_key: str, model: str, timeout: int) -> str:
    endpoint = _build_real_gemini_url(api_url, model)
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }
    body = {
        "systemInstruction": {"parts": [{"text": EXPLANATION_SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": payload}]}],
    }
    status_code, data = _post_json(endpoint, body, headers, timeout, api_key)
    return _extract_gemini_text(data, status_code)


def generate(payload: str) -> str:
    api_url = (os.getenv("GEMINI_API_URL") or GEMINI_API_URL).strip()
    api_key = (os.getenv("GEMINI_API_KEY") or GEMINI_API_KEY).strip()
    model = (os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip()

    if _is_real_gemini_url(api_url):
        if not api_key:
            raise GeminiError("GEMINI_API_KEY is missing", status_code=401)
        return _call_real_gemini(payload, api_url, api_key, model, REQUEST_TIMEOUT_SECONDS)
    return _call_mock(payload, api_url, api_key, REQUEST_TIMEOUT_SECONDS)
