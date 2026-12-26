"""Shared DeepSeek client. No API calls or secret lookups at import time."""
import json
from http.client import HTTPSConnection, HTTPException

import streamlit as st


class AIError(RuntimeError):
    """A message suitable for display without exposing keys or prompts."""


def _settings():
    try:
        config = st.secrets["deepseek"]
        key = config["api_key"]
        model = config.get("model", "deepseek-v4-flash")
    except (KeyError, FileNotFoundError, TypeError, AttributeError):
        raise AIError("Configure [deepseek] and api_key in Streamlit secrets.") from None
    if not isinstance(key, str) or not key.strip() or not key.strip().isascii() or not key.strip().isprintable():
        raise AIError("Check the DeepSeek API key in Streamlit secrets.")
    if not isinstance(model, str) or not model.strip():
        raise AIError("Check the DeepSeek model in Streamlit secrets.")
    return key.strip(), model.strip()


def call_ai(system_prompt: str, user_input: str, *, json_mode: bool = False,
            max_tokens: int = 4096, timeout: float = 60) -> str | dict:
    """Make one non-streaming request. JSON callers should specify their schema
    in system_prompt and validate the returned dictionary before using it.
    The timeout applies to individual network operations.
    """
    if not all(isinstance(x, str) and x.strip() for x in (system_prompt, user_input)):
        raise ValueError("Provide both instructions and input.")
    if type(max_tokens) is not int or max_tokens < 1 or timeout <= 0:
        raise ValueError("Token limit and timeout must be positive.")
    key, model = _settings()
    if json_mode:
        system_prompt += "\nReturn one valid JSON object only, without Markdown."
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_input},
        ],
        "thinking": {"type": "disabled"},
        "stream": False,
        "max_tokens": max_tokens,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    connection = HTTPSConnection("api.deepseek.com", timeout=timeout)
    try:
        connection.request("POST", "/chat/completions",
                           body=json.dumps(payload).encode("utf-8"),
                           headers={"Authorization": "Bearer " + key,
                                    "Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            messages = {
                401: "DeepSeek rejected the API key.",
                402: "The DeepSeek account has insufficient credit.",
                403: "DeepSeek denied access to this request.",
                429: "DeepSeek is rate limiting requests. Try again later.",
            }
            raise AIError(messages.get(response.status,
                                       f"DeepSeek request failed (HTTP {response.status})."))
        raw = response.read()
    except TimeoutError:
        raise AIError("DeepSeek timed out. Please try again.") from None
    except (OSError, HTTPException):
        raise AIError("Could not connect to DeepSeek. Please try again.") from None
    finally:
        connection.close()

    try:
        choice = json.loads(raw)["choices"][0]
        if choice["finish_reason"] == "length":
            raise AIError("DeepSeek output was cut short. Increase the token limit.")
        if choice["finish_reason"] != "stop":
            raise AIError("DeepSeek did not complete the response.")
        content = choice["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise AIError("DeepSeek returned an empty response.")
        if not json_mode:
            return content.strip()
        result = json.loads(content)
        if not isinstance(result, dict):
            raise AIError("DeepSeek did not return a JSON object.")
        return result
    except (ValueError, TypeError, KeyError, IndexError, RecursionError):
        raise AIError("DeepSeek returned an unreadable response.") from None