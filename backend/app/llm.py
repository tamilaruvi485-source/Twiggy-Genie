"""LLM provider (Gemini or Groq). Both speak the OpenAI chat format. To add another provider,
add an entry to PROVIDERS. Transient errors (503, network, SSL) are retried."""
import asyncio, logging, os, ssl, httpx

class LLMError(Exception):
    pass

PROVIDERS = {
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
               "GEMINI_API_KEY", "GEMINI_MODEL", "gemini-flash-lite-latest"),
    "groq": ("https://api.groq.com/openai/v1/chat/completions",
             "GROQ_API_KEY", "GROQ_MODEL", "openai/gpt-oss-120b"),
}

RETRY_STATUS = {500, 502, 503, 504}
ATTEMPTS = 3

def provider():
    name = os.getenv("LLM_PROVIDER") or ("gemini" if os.getenv("GEMINI_API_KEY") else "groq")
    if name not in PROVIDERS:
        raise LLMError("LLM_PROVIDER must be gemini or groq")
    return PROVIDERS[name]

async def _post(url, key, payload):
    """One request, retried on temporary failures. Returns the response."""
    last = "The AI service returned an error"
    for attempt in range(ATTEMPTS):
        try:
            async with httpx.AsyncClient(timeout=float(os.getenv("LLM_TIMEOUT", "30"))) as client:
                r = await client.post(url, headers={"Authorization": f"Bearer {key}"}, json=payload)
            if r.status_code not in RETRY_STATUS:
                return r
            logging.warning("LLM HTTP %s, attempt %s", r.status_code, attempt + 1)
            last = "The AI service is busy; please try again"
        except httpx.TimeoutException:
            last = "The AI service timed out"
        except (httpx.HTTPError, ssl.SSLError, OSError) as e:
            logging.warning("LLM network error %s, attempt %s", type(e).__name__, attempt + 1)
            last = "The AI service connection failed; please try again"
        if attempt < ATTEMPTS - 1:
            await asyncio.sleep(1.5 * (attempt + 1))
    raise LLMError(last)

async def chat(messages, tools):
    url, key_name, model_name, default_model = provider()
    key = os.getenv(key_name)
    if not key:
        raise LLMError(f"{key_name} is not set")
    payload = {"model": os.getenv(model_name, default_model), "messages": messages,
               "tools": tools, "temperature": 0.2}
    r = await _post(url, key, payload)
    if r.status_code == 429:
        raise LLMError("Rate limit reached; wait a minute and retry")
    if r.status_code >= 400:
        logging.error("LLM HTTP %s: %s", r.status_code, r.text[:300])  # the key is never in the body
        raise LLMError(f"The AI service rejected the request ({r.status_code}); check the model name and key")
    try:
        body = r.json()
        message = body["choices"][0]["message"]
    except (KeyError, IndexError, ValueError):
        raise LLMError("The AI service returned an error")
    for i, call in enumerate(message.get("tool_calls") or []):
        call["id"] = call.get("id") or f"call_{i}"   # some providers omit ids
        call.setdefault("type", "function")
    return {**message, "usage": body.get("usage")}