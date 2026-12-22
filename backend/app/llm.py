"""LLM provider (Gemini or Groq). Both speak the OpenAI chat format. To add another provider,
add an entry to PROVIDERS."""
import logging, os, httpx

class LLMError(Exception):
    pass

PROVIDERS = {
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
               "GEMINI_API_KEY", "GEMINI_MODEL", "gemini-flash-latest"),
    "groq": ("https://api.groq.com/openai/v1/chat/completions",
             "GROQ_API_KEY", "GROQ_MODEL", "openai/gpt-oss-120b"),
}

def provider():
    name = os.getenv("LLM_PROVIDER") or ("gemini" if os.getenv("GEMINI_API_KEY") else "groq")
    if name not in PROVIDERS:
        raise LLMError("LLM_PROVIDER must be gemini or groq")
    return PROVIDERS[name]

async def chat(messages, tools):
    url, key_name, model_name, default_model = provider()
    key = os.getenv(key_name)
    if not key:
        raise LLMError(f"{key_name} is not set")
    try:
        async with httpx.AsyncClient(timeout=float(os.getenv("LLM_TIMEOUT", "30"))) as client:
            r = await client.post(url, headers={"Authorization": f"Bearer {key}"},
                json={"model": os.getenv(model_name, default_model), "messages": messages,
                      "tools": tools, "temperature": 0.2})
        if r.status_code == 429:
            raise LLMError("Rate limit reached; wait a minute and retry")
        if r.status_code >= 400:
            logging.error("LLM HTTP %s: %s", r.status_code, r.text[:300])  # the key is never in the body
            raise LLMError(f"The AI service rejected the request ({r.status_code}); check the model name and key")
        body = r.json()
        message = body["choices"][0]["message"]
        for i, call in enumerate(message.get("tool_calls") or []):
            call["id"] = call.get("id") or f"call_{i}"   # some providers omit ids
            call.setdefault("type", "function")
        return {**message, "usage": body.get("usage")}
    except httpx.TimeoutException:
        raise LLMError("The AI service timed out")
    except (httpx.HTTPError, KeyError, IndexError, ValueError):
        raise LLMError("The AI service returned an error")
