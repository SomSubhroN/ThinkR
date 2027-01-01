"""AI provider: Cloudflare Workers AI online, or Ollama for local development.

Every caller must cope with LLMUnavailable and fall back to rules.
"""
import json
import logging
import os
import urllib.error
import urllib.request

ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
API_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
CLOUD = bool(ACCOUNT_ID and API_TOKEN)
CF_BASE_URL = os.getenv("CF_BASE_URL", "https://api.cloudflare.com/client/v4")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")

CHAT_MODEL = os.getenv("CHAT_MODEL") or (
    "@cf/meta/llama-3.3-70b-instruct-fp8-fast" if CLOUD else "llama3.2:3b")
EMBED_MODEL = os.getenv("EMBED_MODEL") or (
    "@cf/baai/bge-base-en-v1.5" if CLOUD else "nomic-embed-text")

# Ollama is local, so ignore any HTTP proxy when talking to it.
_direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
log = logging.getLogger("uvicorn.error")


class LLMUnavailable(Exception):
    pass


def _call(url: str, payload: dict = None, timeout: float = 30) -> dict:
    headers = {"Content-Type": "application/json"}
    if CLOUD:
        headers["Authorization"] = f"Bearer {API_TOKEN}"
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(url, data=data, headers=headers)
    opener = urllib.request.urlopen if url.startswith("https:") else _direct.open
    try:
        with opener(request, timeout=timeout) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        detail = error.read()[:300].decode(errors="replace")
        log.warning("AI call failed: HTTP %s %s", error.code, detail)
        raise LLMUnavailable(f"HTTP {error.code}: {detail}") from error
    except (urllib.error.URLError, OSError, ValueError) as error:
        log.warning("AI call failed: %s", error)
        raise LLMUnavailable(str(error)) from error


def _mask(text: str) -> str:
    """Nothing leaves our server without passing the confidential-pattern check."""
    from . import proposals  # imported here to avoid a cycle
    return proposals.redact(text, proposals.find_confidential(text))


def _cloudflare(model: str, payload: dict, timeout: float) -> dict:
    reply = _call(f"{CF_BASE_URL}/accounts/{ACCOUNT_ID}/ai/run/{model}", payload, timeout)
    if not reply.get("success") or not isinstance(reply.get("result"), dict):
        raise LLMUnavailable(f"Cloudflare error: {reply.get('errors')}")
    return reply["result"]


def embed(texts: list) -> list:
    if CLOUD:
        vectors = []
        for i in range(0, len(texts), 50):
            batch = [_mask(t) for t in texts[i:i + 50]]
            vectors += _cloudflare(EMBED_MODEL, {"text": batch}, 60).get("data") or []
    else:
        vectors = _call(f"{OLLAMA_URL}/api/embed",
                        {"model": EMBED_MODEL, "input": texts}, 60).get("embeddings")
    if not vectors or len(vectors) != len(texts):
        raise LLMUnavailable("Embedding response was incomplete")
    return vectors


def chat_json(system: str, user: str, schema: dict) -> dict:
    """Ask for a reply constrained to a JSON schema."""
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": _mask(user) if CLOUD else user}]
    try:
        if CLOUD:
            content = _cloudflare(CHAT_MODEL, {
                "messages": messages, "max_tokens": 1500, "temperature": 0.2,
                "response_format": {"type": "json_schema", "json_schema": schema}}, 120)["response"]
        else:
            content = _call(f"{OLLAMA_URL}/api/chat", {
                "model": CHAT_MODEL, "messages": messages, "format": schema, "stream": False,
                "options": {"temperature": 0.2, "num_ctx": 8192}}, 240)["message"]["content"]
        parsed = json.loads(content) if isinstance(content, str) else content
    except (KeyError, TypeError, ValueError) as error:
        raise LLMUnavailable("Model did not return valid JSON") from error
    if not isinstance(parsed, dict):
        raise LLMUnavailable("Model did not return a JSON object")
    return parsed


def status() -> dict:
    """Cheap status for the page header; spends no cloud quota."""
    info = {"provider": "cloudflare" if CLOUD else "ollama", "chat_model": CHAT_MODEL,
            "embed_model": EMBED_MODEL, "online": CLOUD, "chat_ready": CLOUD, "embed_ready": CLOUD}
    if CLOUD:
        return info
    try:
        names = [m["name"] for m in _call(f"{OLLAMA_URL}/api/tags", timeout=3).get("models", [])]
    except LLMUnavailable:
        return info

    def installed(model):
        return model in names or f"{model}:latest" in names

    info.update(online=True, chat_ready=installed(CHAT_MODEL), embed_ready=installed(EMBED_MODEL))
    return info


def check() -> dict:
    result = {}
    for name, call in (
            ("embedding", lambda: embed(["health check"])),
            ("chat", lambda: chat_json("Reply in JSON.", "Say ok.", {
                "type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}))):
        try:
            call()
            result[name] = "working"
        except LLMUnavailable as error:
            result[name] = str(error)[:200]
    return result
