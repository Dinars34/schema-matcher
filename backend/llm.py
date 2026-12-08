import json
import os
import re
import time

from dotenv import load_dotenv
import numpy
import requests
from jsonschema import Draft202012Validator

load_dotenv()

LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "ollama").strip().lower()
CHAT_PROVIDER = os.environ.get("CHAT_PROVIDER", LLM_PROVIDER).strip().lower()
EMBED_PROVIDER = os.environ.get("EMBED_PROVIDER", LLM_PROVIDER).strip().lower()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
CHAT_MODEL = os.environ.get(
    "CHAT_MODEL", "gemma-4-26b-a4b-it" if CHAT_PROVIDER == "google" else "gemma4:26b"
)
THINK = False
NUM_CTX = 16384
NUM_PREDICT = int(os.environ.get("NUM_PREDICT", "2048"))

EMBED_MODEL = os.environ.get(
    "EMBED_MODEL", "gemini-embedding-001" if EMBED_PROVIDER == "google" else "bge-m3"
)
EMBED_DIM = int(os.environ.get("EMBED_DIM", "1024"))

_RETRY_STATUSES = {429, 500, 502, 503, 504}
_RETRY_DELAYS = (3, 6, 12, 20, 30)
_GOOGLE_EMBED_BATCH_LIMIT = 100


def _google_headers():
    return {
        "Content-Type": "application/json",
        "x-goog-api-key": GEMINI_API_KEY,
    }


def _require_google_key():
    if not GEMINI_API_KEY or GEMINI_API_KEY.startswith("paste_your_"):
        raise RuntimeError("GEMINI_API_KEY is not set in .env.")


def _post_google(path, body, timeout):
    """POST to Google AI Studio with header auth and backoff on 429/5xx/timeouts."""
    _require_google_key()
    url = f"{GEMINI_BASE_URL}{path}"
    last_error = None
    for attempt in range(len(_RETRY_DELAYS) + 1):
        try:
            r = requests.post(
                url, headers=_google_headers(), json=body, timeout=timeout
            )
        except requests.exceptions.RequestException as e:
            last_error = f"Google AI Studio request failed: {e}"
            if attempt == len(_RETRY_DELAYS):
                raise RuntimeError(last_error) from None
            time.sleep(_RETRY_DELAYS[attempt])
            continue

        if r.ok:
            return r.json()

        detail = ""
        try:
            err = r.json().get("error", {})
            detail = err.get("message") or r.text[:300]
        except ValueError:
            detail = r.text[:300]

        if r.status_code in _RETRY_STATUSES:
            last_error = f"Google AI Studio HTTP {r.status_code}: {detail}"
            if attempt == len(_RETRY_DELAYS):
                raise RuntimeError(last_error)
            retry_after = r.headers.get("Retry-After")
            delay = _RETRY_DELAYS[attempt]
            if retry_after and retry_after.isdigit():
                delay = max(delay, min(int(retry_after), 60))
            time.sleep(delay)
            continue

        raise RuntimeError(f"Google AI Studio HTTP {r.status_code}: {detail}")

    raise RuntimeError(last_error or "Google AI Studio request failed")


def _chat_ollama(system, user):
    """Send one request to Gemma through local Ollama and return the answer text."""
    body = {
        "model": CHAT_MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "stream": False,
        "think": THINK,
        "options": {
            "temperature": 0,
            "num_ctx": NUM_CTX,
            "num_predict": NUM_PREDICT,
        },
    }
    r = requests.post(f"{OLLAMA_URL}/api/chat", json=body, timeout=1800)
    r.raise_for_status()
    reply = r.json()
    if reply.get("done_reason") == "length":
        raise RuntimeError(
            f"the answer hit NUM_PREDICT = {NUM_PREDICT} tokens and was cut off"
        )
    return reply["message"]["content"].strip()


def _chat_google(system, user):
    """Send one request to Google AI Studio and return the non-thought answer text."""
    gen_config = {
        "temperature": 0,
        "maxOutputTokens": NUM_PREDICT,
    }
    if CHAT_MODEL.startswith("gemma-4"):
        gen_config["thinkingConfig"] = {"thinkingLevel": "MINIMAL"}
    elif CHAT_MODEL.startswith("gemini-3"):
        gen_config["thinkingConfig"] = {"thinkingLevel": "LOW"}
    elif CHAT_MODEL.startswith("gemini-2.5"):
        gen_config["thinkingConfig"] = {"thinkingBudget": 0}

    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": gen_config,
    }
    reply = _post_google(f"/models/{CHAT_MODEL}:generateContent", body, timeout=180)
    candidates = reply.get("candidates") or []
    if not candidates:
        feedback = reply.get("promptFeedback")
        raise RuntimeError(f"cloud LLM returned no candidates: {feedback}")

    candidate = candidates[0]
    if candidate.get("finishReason") == "MAX_TOKENS":
        raise RuntimeError(
            f"the answer hit NUM_PREDICT = {NUM_PREDICT} tokens and was cut off"
        )
    parts = candidate.get("content", {}).get("parts", [])
    text = "".join(
        p["text"] for p in parts if not p.get("thought") and "text" in p
    ).strip()
    if not text:
        raise RuntimeError("cloud LLM returned an empty answer")
    return text


def chat(system, user):
    """Send one request to the configured chat provider and return the answer text."""
    if CHAT_PROVIDER == "google":
        return _chat_google(system, user)
    if CHAT_PROVIDER == "ollama":
        return _chat_ollama(system, user)
    raise ValueError(f"Unsupported CHAT_PROVIDER: {CHAT_PROVIDER!r}")


def parse_json(text):
    """Cut the JSON object out of an answer such as ```json {...}```"""
    m = re.search(r"\{.*\}", text, re.S)
    if m is None:
        raise ValueError("the answer contains no JSON object")
    return json.loads(m.group(0))


def chat_json(system, user, schema, retries=1):
    """Ask for JSON, check it against `schema`, retry with the problems listed."""
    validator = Draft202012Validator(schema)
    base = (
        f"{user}\n\n"
        "The answer must be one JSON object that follows this JSON schema:\n"
        f"{json.dumps(schema)}"
    )
    prompt = base
    problems = []
    for _ in range(retries + 1):
        text = chat(system, prompt)
        try:
            obj = parse_json(text)
        except ValueError as e:
            problems = [str(e)]
        else:
            problems = [
                # this is a list comprehension
                f"{'/'.join(map(str, e.path)) or '(root)'}: {e.message}"
                for e in validator.iter_errors(obj)
            ]
            if not problems:
                return obj
        prompt = (
            f"{base}\n\n"
            f"Your previous answer was:\n{text}\n\n"
            "It has these problems:\n- "
            + "\n- ".join(problems)
            + "\nAnswer again with the corrected JSON object only."
        )
    raise ValueError(f"no valid answer after {retries + 1} attempts: {problems}")


def _embed_ollama(texts):
    """Turn each text into a vector of EMBED_DIM numbers with local Ollama."""
    if not texts:
        return numpy.empty((0, EMBED_DIM), dtype=numpy.float32)
    r = requests.post(
        f"{OLLAMA_URL}/api/embed",
        json={"model": EMBED_MODEL, "input": texts},
        timeout=600,
    )
    r.raise_for_status()
    vectors = numpy.array(r.json()["embeddings"], dtype=numpy.float32)
    if vectors.shape != (len(texts), EMBED_DIM):
        raise RuntimeError(
            f"expected {len(texts)} vectors of {EMBED_DIM} numbers, got shape {vectors.shape}"
        )
    return vectors


def _embed_google(texts):
    """Turn each text into a vector of EMBED_DIM numbers with Google AI Studio."""
    if not texts:
        return numpy.empty((0, EMBED_DIM), dtype=numpy.float32)

    all_vectors = []
    for i in range(0, len(texts), _GOOGLE_EMBED_BATCH_LIMIT):
        batch = texts[i : i + _GOOGLE_EMBED_BATCH_LIMIT]
        body = {
            "requests": [
                {
                    "model": f"models/{EMBED_MODEL}",
                    "content": {"parts": [{"text": t}]},
                    "outputDimensionality": EMBED_DIM,
                }
                for t in batch
            ]
        }
        reply = _post_google(
            f"/models/{EMBED_MODEL}:batchEmbedContents", body, timeout=120
        )
        all_vectors.extend(e["values"] for e in reply["embeddings"])

    vectors = numpy.array(all_vectors, dtype=numpy.float32)
    if vectors.shape != (len(texts), EMBED_DIM):
        raise RuntimeError(
            f"expected {len(texts)} vectors of {EMBED_DIM} numbers, got shape {vectors.shape}"
        )
    return vectors


def embed(texts):
    """Turn each text into a vector of EMBED_DIM numbers."""
    if EMBED_PROVIDER == "google":
        return _embed_google(texts)
    if EMBED_PROVIDER == "ollama":
        return _embed_ollama(texts)
    raise ValueError(f"Unsupported EMBED_PROVIDER: {EMBED_PROVIDER!r}")


def _check_ollama_models(required_models):
    """Raise RuntimeError if Ollama is not reachable or any required model is missing."""
    try:
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=10)
        r.raise_for_status()
    except requests.exceptions.RequestException:
        raise RuntimeError(
            f"Ollama is not reachable at {OLLAMA_URL}. Start it with `ollama serve`."
        ) from None
    installed = {m["name"] for m in r.json()["models"]}
    missing = [
        m
        for m in required_models
        if m not in installed and f"{m}:latest" not in installed
    ]
    if missing:
        raise RuntimeError(
            f"Missing Ollama models: {missing}. Run `ollama pull <model>` for each."
        )


def _check_google_models(required_models):
    """Raise RuntimeError if GEMINI_API_KEY is missing or Google AI Studio rejects it."""
    _require_google_key()
    for model in required_models:
        try:
            r = requests.get(
                f"{GEMINI_BASE_URL}/models/{model}",
                headers=_google_headers(),
                timeout=10,
            )
            r.raise_for_status()
        except requests.exceptions.RequestException:
            raise RuntimeError(
                f"Google AI Studio is not reachable or GEMINI_API_KEY is invalid for {model}."
            ) from None


def check_ollama():
    """Preflight check for configured chat & embed providers (name kept for callers and tests)."""
    valid = {"google", "ollama"}
    if CHAT_PROVIDER not in valid:
        raise ValueError(f"Unsupported CHAT_PROVIDER: {CHAT_PROVIDER!r}")
    if EMBED_PROVIDER not in valid:
        raise ValueError(f"Unsupported EMBED_PROVIDER: {EMBED_PROVIDER!r}")

    google_models = []
    ollama_models = []
    (google_models if CHAT_PROVIDER == "google" else ollama_models).append(CHAT_MODEL)
    (google_models if EMBED_PROVIDER == "google" else ollama_models).append(EMBED_MODEL)

    if google_models:
        _check_google_models(google_models)
    if ollama_models:
        _check_ollama_models(ollama_models)
