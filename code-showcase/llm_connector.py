"""
EduAnalytics LLM Connector
===========================
Thin wrapper around the Ollama HTTP API.
Supports both streaming (token-by-token) and blocking modes.

Default model : llama3.2:3b  (runs on ~4 GB RAM)
Upgradeable to: llama3.1:8b, qwen2.5:14b via settings

Also provides GroqConnector and GeminiConnector for online fallback.
Both share the same chat_streaming() interface as LLMConnector.
API keys are read from environment variables:
  GROQ_API_KEY   — get free key at https://console.groq.com
  GEMINI_API_KEY — get free key at https://aistudio.google.com
"""
from __future__ import annotations

import json
import urllib.request
import urllib.error
from typing import Callable, Optional

DEFAULT_HOST  = "http://localhost:11434"
DEFAULT_MODEL = "llama3.2:3b"


class OllamaError(RuntimeError):
    pass


class LLMConnector:
    def __init__(self,
                 host:  str = DEFAULT_HOST,
                 model: str = DEFAULT_MODEL):
        self.host  = host.rstrip("/")
        self.model = model

    # ── Public ────────────────────────────────────────────────────────────

    def is_available(self) -> bool:
        """Return True if Ollama server is reachable."""
        try:
            urllib.request.urlopen(f"{self.host}/api/tags", timeout=3)
            return True
        except Exception:
            return False

    def list_models(self) -> list[str]:
        """Return list of locally available model names."""
        try:
            with urllib.request.urlopen(f"{self.host}/api/tags", timeout=5) as r:
                data = json.loads(r.read())
                return [m["name"] for m in data.get("models", [])]
        except Exception:
            return []

    def generate_streaming(self,
                           prompt: str,
                           on_token: Callable[[str], None],
                           on_done:  Callable[[str], None],
                           on_error: Callable[[str], None]) -> None:
        """
        Send prompt to Ollama and call on_token(token) for each streamed token.
        Calls on_done(full_text) when complete, on_error(msg) on failure.
        NOTE: runs synchronously — call from a QThread.
        """
        payload = json.dumps({
            "model":  self.model,
            "prompt": prompt,
            "stream": True,
        }).encode()

        req = urllib.request.Request(
            f"{self.host}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        full_text = []
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                for raw_line in resp:
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    token = chunk.get("response", "")
                    if token:
                        full_text.append(token)
                        on_token(token)
                    if chunk.get("done"):
                        break
            on_done("".join(full_text))
        except urllib.error.URLError as exc:
            on_error(
                f"Cannot reach Ollama at {self.host}.\n"
                f"Make sure Ollama is running: ollama serve\n\nDetail: {exc}"
            )
        except Exception as exc:
            on_error(f"Unexpected error: {exc}")

    def generate(self, prompt: str) -> str:
        """Blocking single-call variant. Returns full response text."""
        result: list[str] = []
        error:  list[str] = []
        self.generate_streaming(
            prompt,
            on_token=result.append,
            on_done=lambda _: None,
            on_error=error.append,
        )
        if error:
            raise OllamaError(error[0])
        return "".join(result)

    def chat_streaming(self,
                       messages: list[dict],
                       on_token: Callable[[str], None],
                       on_done:  Callable[[str], None],
                       on_error: Callable[[str], None]) -> None:
        """
        Multi-turn chat via /api/chat.
        messages: [{"role": "system"|"user"|"assistant", "content": "..."}]
        Calls on_token(tok) for each streamed chunk, on_done(full) when complete.
        NOTE: runs synchronously — call from a QThread.
        """
        payload = json.dumps({
            "model":    self.model,
            "messages": messages,
            "stream":   True,
            "options": {
                "temperature": 0.1,
                "num_predict": 600,
                "top_k": 10,
                "top_p": 0.5,
            },
        }).encode()

        req = urllib.request.Request(
            f"{self.host}/api/chat",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        full_text: list[str] = []
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                for raw_line in resp:
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    token = chunk.get("message", {}).get("content", "")
                    if token:
                        full_text.append(token)
                        on_token(token)
                    if chunk.get("done"):
                        break
            on_done("".join(full_text))
        except urllib.error.URLError as exc:
            on_error(
                f"Cannot reach Ollama at {self.host}.\n"
                f"Make sure Ollama is running:  ollama serve\n\nDetail: {exc}"
            )
        except Exception as exc:
            on_error(f"Unexpected error: {exc}")


# ── Groq online connector ───────────────────────────────────────────────────

class GroqConnector:
    """Calls the Groq Cloud API (free tier). Same interface as LLMConnector."""

    _GROQ_ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
    DEFAULT_MODEL  = "llama-3.3-70b-versatile"

    def __init__(self, api_key: str = "", model: str = ""):
        import os
        self.api_key = api_key or os.environ.get("GROQ_API_KEY", "")
        self.model   = model or self.DEFAULT_MODEL

    def is_available(self) -> bool:
        return bool(self.api_key)

    def list_models(self) -> list[str]:
        return [
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "gemma2-9b-it",
            "mixtral-8x7b-32768",
        ]

    def chat_streaming(self,
                       messages: list[dict],
                       on_token: Callable[[str], None],
                       on_done:  Callable[[str], None],
                       on_error: Callable[[str], None]) -> None:
        if not self.api_key:
            on_error(
                "No Groq API key configured.\n"
                "Add your key in Settings → API Keys.\n"
                "Get a free key at https://console.groq.com"
            )
            return

        payload = json.dumps({
            "model":    self.model,
            "messages": messages,
            "stream":   True,
            "temperature": 0.2,
            "max_tokens":  4096,
        }).encode()

        req = urllib.request.Request(
            self._GROQ_ENDPOINT,
            data=payload,
            headers={
                "Content-Type":  "application/json",
                "Authorization": f"Bearer {self.api_key}",
                "User-Agent":    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                 "AppleWebKit/537.36 (KHTML, like Gecko) "
                                 "Chrome/124.0.0.0 Safari/537.36",
                "Accept":        "application/json",
            },
            method="POST",
        )

        full_text: list[str] = []
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                for raw_line in resp:
                    line = raw_line.decode("utf-8").strip()
                    if not line or line == "data: [DONE]":
                        continue
                    if line.startswith("data: "):
                        line = line[6:]
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    delta = chunk.get("choices", [{}])[0].get("delta", {})
                    token = delta.get("content", "")
                    if token:
                        full_text.append(token)
                        on_token(token)
                    if chunk.get("choices", [{}])[0].get("finish_reason"):
                        break
            on_done("".join(full_text))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            on_error(f"Groq API error {exc.code}: {body[:200]}")
        except Exception as exc:
            on_error(f"Groq connector error: {exc}")


# ── Gemini online connector ─────────────────────────────────────────────────

class GeminiConnector:
    """Calls the Google Gemini API (free tier). Same interface as LLMConnector."""

    DEFAULT_MODEL = "gemini-2.0-flash"

    def __init__(self, api_key: str = "", model: str = ""):
        import os
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        self.model   = model or self.DEFAULT_MODEL

    def _endpoint(self) -> str:
        return (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:streamGenerateContent?alt=sse&key={self.api_key}"
        )

    def is_available(self) -> bool:
        return bool(self.api_key)

    def list_models(self) -> list[str]:
        return ["gemini-2.0-flash", "gemini-1.5-flash", "gemini-1.5-pro"]

    def chat_streaming(self,
                       messages: list[dict],
                       on_token: Callable[[str], None],
                       on_done:  Callable[[str], None],
                       on_error: Callable[[str], None]) -> None:
        if not self.api_key:
            on_error(
                "No Gemini API key configured.\n"
                "Add your key in Settings → API Keys.\n"
                "Get a free key at https://aistudio.google.com"
            )
            return

        contents: list[dict] = []
        system_txt = ""
        for msg in messages:
            if msg["role"] == "system":
                system_txt = msg["content"]
            elif msg["role"] == "user":
                contents.append({"role": "user",
                                  "parts": [{"text": msg["content"]}]})
            elif msg["role"] == "assistant":
                contents.append({"role": "model",
                                  "parts": [{"text": msg["content"]}]})

        body: dict = {"contents": contents}
        if system_txt:
            body["systemInstruction"] = {"parts": [{"text": system_txt}]}
        body["generationConfig"] = {"temperature": 0.1, "maxOutputTokens": 4096}

        payload = json.dumps(body).encode()
        req = urllib.request.Request(
            self._endpoint(),
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        full_text: list[str] = []
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                for raw_line in resp:
                    line = raw_line.decode("utf-8").strip()
                    if not line or line == "data: [DONE]":
                        continue
                    if line.startswith("data: "):
                        line = line[6:]
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    for cand in chunk.get("candidates", []):
                        for part in cand.get("content", {}).get("parts", []):
                            token = part.get("text", "")
                            if token:
                                full_text.append(token)
                                on_token(token)
            on_done("".join(full_text))
        except urllib.error.HTTPError as exc:
            body_txt = exc.read().decode("utf-8", errors="replace")
            on_error(f"Gemini API error {exc.code}: {body_txt[:200]}")
        except Exception as exc:
            on_error(f"Gemini connector error: {exc}")


# ── Vision connectors (image → text) ────────────────────────────────────────

class GeminiVisionConnector:
    """Sends an image + prompt to Gemini vision and returns the text response."""

    def __init__(self, api_key: str = "", model: str = "gemini-2.0-flash"):
        import os
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        self.model   = model or "gemini-2.0-flash"

    def is_available(self) -> bool:
        return bool(self.api_key)

    def extract_from_image(self, image_bytes: bytes, prompt: str,
                           mime_type: str = "image/png") -> str:
        """Blocking call: send image + prompt, return full response text."""
        import base64
        b64 = base64.b64encode(image_bytes).decode()
        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.api_key}"
        )
        body = {
            "contents": [{
                "role": "user",
                "parts": [
                    {"text": prompt},
                    {"inlineData": {"mimeType": mime_type, "data": b64}},
                ],
            }],
            "generationConfig": {"temperature": 0.1, "maxOutputTokens": 8192},
        }
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read())
            texts = []
            for cand in data.get("candidates", []):
                for part in cand.get("content", {}).get("parts", []):
                    texts.append(part.get("text", ""))
            return "".join(texts)
        except urllib.error.HTTPError as exc:
            raise RuntimeError(
                f"Gemini Vision API error {exc.code}: "
                f"{exc.read().decode('utf-8', errors='replace')[:300]}"
            )
        except Exception as exc:
            raise RuntimeError(f"Gemini Vision connector error: {exc}")


class GroqVisionConnector:
    """Sends an image + prompt to Groq's Llama-4 Scout vision model."""

    _ENDPOINT    = "https://api.groq.com/openai/v1/chat/completions"
    VISION_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"

    def __init__(self, api_key: str = ""):
        import os
        self.api_key = api_key or os.environ.get("GROQ_API_KEY", "")

    def is_available(self) -> bool:
        return bool(self.api_key)

    def extract_from_image(self, image_bytes: bytes, prompt: str,
                           mime_type: str = "image/png") -> str:
        """Blocking call: send image + prompt, return full response text."""
        import base64
        data_url = f"data:{mime_type};base64,{base64.b64encode(image_bytes).decode()}"
        payload = json.dumps({
            "model":       self.VISION_MODEL,
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "text",      "text":      prompt},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            }],
            "temperature": 0.1,
            "max_tokens":  8192,
        }).encode()
        req = urllib.request.Request(
            self._ENDPOINT,
            data=payload,
            headers={
                "Content-Type":  "application/json",
                "Authorization": f"Bearer {self.api_key}",
                "User-Agent":    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                 "AppleWebKit/537.36 (KHTML, like Gecko) "
                                 "Chrome/124.0.0.0 Safari/537.36",
                "Accept":        "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read())
            return data.get("choices", [{}])[0].get("message", {}).get("content", "")
        except urllib.error.HTTPError as exc:
            raise RuntimeError(
                f"Groq Vision API error {exc.code}: "
                f"{exc.read().decode('utf-8', errors='replace')[:300]}"
            )
        except Exception as exc:
            raise RuntimeError(f"Groq Vision connector error: {exc}")
