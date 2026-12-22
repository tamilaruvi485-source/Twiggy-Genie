import asyncio, httpx, pytest
from app import llm

def fake(monkeypatch, status, body):
    seen = {}
    async def post(self, url, headers=None, json=None):
        seen.update(url=url, headers=headers, json=json)
        return httpx.Response(status, json=body, request=httpx.Request("POST", url))
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    return seen

def test_gemini_chosen_and_tool_call_id_filled(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k"); monkeypatch.delenv("LLM_PROVIDER", raising=False)
    seen = fake(monkeypatch, 200, {"choices": [{"message": {"content": None, "tool_calls": [
        {"function": {"name": "view_cart", "arguments": "{}"}}]}}], "usage": {"prompt_tokens": 5}})
    out = asyncio.run(llm.chat([{"role": "user", "content": "hi"}], []))
    assert "generativelanguage" in seen["url"] and out["tool_calls"][0]["id"] and out["usage"]["prompt_tokens"] == 5

def test_http_errors_are_friendly(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "secret-key-value")
    fake(monkeypatch, 404, {"error": "model not found"})
    with pytest.raises(llm.LLMError) as e:
        asyncio.run(llm.chat([], []))
    assert "404" in str(e.value) and "secret-key-value" not in str(e.value)
