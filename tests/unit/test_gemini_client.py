import io
import json
import urllib.error
from unittest.mock import Mock

import pytest

from worker import gemini_client
from worker.gemini_client import GeminiError, REQUEST_TIMEOUT_SECONDS


class _FakeHTTPResponse:
    def __init__(self, status_code=200, json_data=None, raw_text=None):
        self.status = status_code
        if raw_text is not None:
            self._body = raw_text.encode("utf-8")
        else:
            self._body = json.dumps(json_data).encode("utf-8")

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def _http_error(url: str, status_code: int, body_text: str) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(
        url=url,
        code=status_code,
        msg=f"HTTP {status_code}",
        hdrs=None,
        fp=io.BytesIO(body_text.encode("utf-8")),
    )


def test_generate_uses_mock_when_api_key_missing(monkeypatch):
    monkeypatch.setenv("GEMINI_API_URL", "http://localhost:9000/generate")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(gemini_client, "GEMINI_API_KEY", "")

    urlopen_mock = Mock(return_value=_FakeHTTPResponse(200, {"result": "Mock explanation"}))
    monkeypatch.setattr(gemini_client.urllib.request, "urlopen", urlopen_mock)

    result = gemini_client.generate("SKU-001 forecast=25 suggested=30")

    assert result == "Mock explanation"
    urlopen_mock.assert_called_once()
    req, kwargs = urlopen_mock.call_args[0][0], urlopen_mock.call_args[1]
    assert req.full_url == "http://localhost:9000/generate"
    assert json.loads(req.data.decode("utf-8")) == {"payload": "SKU-001 forecast=25 suggested=30"}
    assert kwargs["timeout"] == REQUEST_TIMEOUT_SECONDS
    assert "x-goog-api-key" not in {k.lower() for k in req.headers}


def test_generate_keeps_mock_when_url_points_to_mock_even_with_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_URL", "http://gemini:9000/generate")
    monkeypatch.setenv("GEMINI_API_KEY", "dummy-local-token")

    urlopen_mock = Mock(return_value=_FakeHTTPResponse(200, {"result": "Mock Compose result"}))
    monkeypatch.setattr(gemini_client.urllib.request, "urlopen", urlopen_mock)

    result = gemini_client.generate("hello")

    assert result == "Mock Compose result"
    req = urlopen_mock.call_args[0][0]
    assert req.full_url == "http://gemini:9000/generate"
    assert json.loads(req.data.decode("utf-8")) == {"payload": "hello"}
    assert req.get_header("Authorization") == "Bearer dummy-local-token"


def test_generate_calls_real_gemini_and_returns_explanation(monkeypatch):
    monkeypatch.setenv("GEMINI_API_URL", "https://generativelanguage.googleapis.com/v1beta")
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key-123")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")

    api_payload = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"text": "Nên nhập thêm 30 đơn vị vì tồn kho thấp hơn mức dự báo."}
                    ]
                }
            }
        ]
    }
    urlopen_mock = Mock(return_value=_FakeHTTPResponse(200, api_payload))
    monkeypatch.setattr(gemini_client.urllib.request, "urlopen", urlopen_mock)

    result = gemini_client.generate("SKU=SKU-001, forecast_qty=25, suggested_qty=30")

    assert result == "Nên nhập thêm 30 đơn vị vì tồn kho thấp hơn mức dự báo."
    req, kwargs = urlopen_mock.call_args[0][0], urlopen_mock.call_args[1]
    assert req.full_url == "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
    assert "fake-test-key-123" not in req.full_url
    assert req.get_header("X-goog-api-key") == "fake-test-key-123"
    assert kwargs["timeout"] == REQUEST_TIMEOUT_SECONDS
    sent_body = json.loads(req.data.decode("utf-8"))
    system_text = sent_body["systemInstruction"]["parts"][0]["text"]
    assert "forecast_qty" in system_text and "suggested_qty" in system_text
    assert sent_body["contents"][0]["parts"][0]["text"] == "SKU=SKU-001, forecast_qty=25, suggested_qty=30"


@pytest.mark.parametrize("status_code", [401, 403])
def test_generate_real_gemini_auth_error_raises_non_retryable_status(monkeypatch, status_code):
    monkeypatch.setenv("GEMINI_API_URL", "https://generativelanguage.googleapis.com/v1beta")
    monkeypatch.setenv("GEMINI_API_KEY", "bad-secret-key")

    err = _http_error(
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent",
        status_code,
        f"API key bad-secret-key is invalid ({status_code})",
    )
    monkeypatch.setattr(gemini_client.urllib.request, "urlopen", Mock(side_effect=err))

    with pytest.raises(GeminiError) as exc_info:
        gemini_client.generate("test payload")

    assert exc_info.value.status_code == status_code
    assert "bad-secret-key" not in str(exc_info.value)
    assert "[REDACTED]" in str(exc_info.value)


@pytest.mark.parametrize("status_code", [429, 500, 503])
def test_generate_real_gemini_transient_http_error_preserves_retryable_status(monkeypatch, status_code):
    monkeypatch.setenv("GEMINI_API_URL", "https://generativelanguage.googleapis.com/v1beta")
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")

    err = _http_error(
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent",
        status_code,
        "Service unavailable",
    )
    monkeypatch.setattr(gemini_client.urllib.request, "urlopen", Mock(side_effect=err))

    with pytest.raises(GeminiError) as exc_info:
        gemini_client.generate("test payload")

    assert exc_info.value.status_code == status_code


def test_generate_real_gemini_timeout_raises_retryable_gemini_error(monkeypatch):
    monkeypatch.setenv("GEMINI_API_URL", "https://generativelanguage.googleapis.com/v1beta")
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key-xyz")

    monkeypatch.setattr(
        gemini_client.urllib.request,
        "urlopen",
        Mock(side_effect=TimeoutError("Request timed out with fake-key-xyz")),
    )

    with pytest.raises(GeminiError) as exc_info:
        gemini_client.generate("test payload")

    assert exc_info.value.status_code is None
    assert "fake-key-xyz" not in str(exc_info.value)


def test_generate_real_gemini_invalid_json_or_missing_candidate_raises(monkeypatch):
    monkeypatch.setenv("GEMINI_API_URL", "https://generativelanguage.googleapis.com/v1beta")
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")

    monkeypatch.setattr(
        gemini_client.urllib.request,
        "urlopen",
        Mock(return_value=_FakeHTTPResponse(200, {"candidates": []})),
    )

    with pytest.raises(GeminiError) as exc_info:
        gemini_client.generate("test payload")

    assert exc_info.value.status_code == 200


def test_generate_real_gemini_missing_api_key_raises_401(monkeypatch):
    monkeypatch.setenv("GEMINI_API_URL", "https://generativelanguage.googleapis.com/v1beta")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(gemini_client, "GEMINI_API_KEY", "")

    urlopen_mock = Mock()
    monkeypatch.setattr(gemini_client.urllib.request, "urlopen", urlopen_mock)

    with pytest.raises(GeminiError) as exc_info:
        gemini_client.generate("test payload")

    assert exc_info.value.status_code == 401
    assert str(exc_info.value) == "GEMINI_API_KEY is missing"
    urlopen_mock.assert_not_called()
