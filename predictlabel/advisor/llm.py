"""Optional text generation for the advisor.

PL_LLM_PROVIDER chooses the backend:
    auto       (default) Ollama if it answers on PL_OLLAMA_URL and has a chat model, otherwise extractive mode
    ollama     local model through Ollama (free, offline)
    openai     any OpenAI-compatible endpoint: PL_LLM_BASE_URL, PL_LLM_API_KEY, PL_LLM_MODEL
    none       always extractive (no generation, answers are built from the knowledge base)

With Ollama, PL_LLM_MODEL is used if that model is installed; otherwise the best installed chat
model is picked automatically (embedding models are skipped), so nothing needs configuring.
Generation is grounded: the model receives the retrieved sections and is asked to cite them.
"""
import json
import os
import time

import httpx

SYSTEM_PROMPT = (
    "Tu es l'assistant de Predict-Label, expert en accessibilité numérique (WCAG 2.1 niveau AA), qui aide les équipes "
    "des organismes publics tunisiens à préparer la labellisation de leur site. Réponds en français (ou dans la langue "
    "de la question), avec des mots simples, de façon concrète et structurée : étapes courtes, exemple de code bref si "
    "utile. Appuie-toi sur les sources fournies et cite-les avec leur numéro entre crochets, par exemple [1]. Si les "
    "sources ne couvrent pas la question, dis-le et réponds avec prudence. Tiens compte de la conversation précédente. "
    "Si la question n'a rien à voir avec l'accessibilité ou les sites web, réponds en une phrase puis propose de revenir "
    "au sujet. Le score de Predict-Label est une estimation : il ne remplace pas la commission de labellisation."
)
PREFERRED = ("qwen", "llama3", "mistral", "gemma", "phi", "deepseek", "llama")
_cache = {"checked": 0.0, "models": []}


def provider():
    return os.environ.get("PL_LLM_PROVIDER", "auto").lower()


def _ollama_url():
    return os.environ.get("PL_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")


def ollama_models(refresh=False):
    """Installed Ollama models (cached 30 s). Empty when Ollama is not running."""
    if not refresh and time.time() - _cache["checked"] < 30:
        return _cache["models"]
    try:
        r = httpx.get(f"{_ollama_url()}/api/tags", timeout=1.5)
        models = [m["name"] for m in r.json().get("models", [])] if r.status_code == 200 else []
    except (httpx.HTTPError, ValueError):
        models = []
    _cache.update(checked=time.time(), models=models)
    return models


def ollama_available():
    return bool(pick_ollama_model())


def pick_ollama_model():
    models = [m for m in ollama_models() if "embed" not in m.lower()]
    if not models:
        return None
    wanted = os.environ.get("PL_LLM_MODEL", "").strip()
    if wanted:
        for m in models:
            if m == wanted or m.split(":")[0] == wanted.split(":")[0]:
                return m
    for key in PREFERRED:
        for m in models:
            if m.lower().startswith(key):
                return m
    return models[0]


def active_backend():
    p = provider()
    if p in ("auto", "ollama"):
        return "ollama" if ollama_available() else "none"
    if p == "openai" and not os.environ.get("PL_LLM_BASE_URL"):
        return "none"
    return p if p == "openai" else "none"


def model_name():
    backend = active_backend()
    if backend == "ollama":
        return pick_ollama_model()
    if backend == "openai":
        return os.environ.get("PL_LLM_MODEL", "gpt-4o-mini")
    return None


def stream_chat(messages, timeout=180):
    """Yield the answer piece by piece. messages: [{"role": "user"|"assistant", "content": ...}] (no system)."""
    backend = active_backend()
    full = [{"role": "system", "content": SYSTEM_PROMPT}] + messages
    if backend == "ollama":
        with httpx.stream("POST", f"{_ollama_url()}/api/chat", timeout=httpx.Timeout(timeout, connect=5), json={
                "model": pick_ollama_model(), "stream": True, "messages": full,
                "options": {"temperature": 0.3, "num_ctx": 8192}}) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                if not line.strip():
                    continue
                chunk = json.loads(line)
                if chunk.get("error"):
                    raise RuntimeError(chunk["error"])
                piece = chunk.get("message", {}).get("content", "")
                if piece:
                    yield piece
                if chunk.get("done"):
                    break
    elif backend == "openai":
        r = httpx.post(f"{os.environ['PL_LLM_BASE_URL'].rstrip('/')}/chat/completions", timeout=timeout,
                       headers={"Authorization": f"Bearer {os.environ.get('PL_LLM_API_KEY', '')}"},
                       json={"model": model_name(), "temperature": 0.3, "messages": full})
        r.raise_for_status()
        yield r.json()["choices"][0]["message"]["content"]


def generate(user_prompt, timeout=180):
    """Whole answer at once, or None when no backend is available or it fails."""
    if active_backend() == "none":
        return None
    try:
        return "".join(stream_chat([{"role": "user", "content": user_prompt}], timeout)).strip() or None
    except (httpx.HTTPError, KeyError, ValueError, RuntimeError):
        return None
