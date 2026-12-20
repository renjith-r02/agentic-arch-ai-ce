"""LLM access. `StructuredLLM` is the seam used by the agent (and faked in tests)."""
from __future__ import annotations

import json
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from ..config import settings

T = TypeVar("T", bound=BaseModel)


class StructuredLLM(Protocol):
    model: str

    def generate(self, system: str, user: str, schema: type[T], tool_name: str, tool_description: str) -> T: ...


class AnthropicLLM:
    """Claude via the official SDK. Returns pydantic-validated output through a tool call.

    Claude Sonnet 5.5 rejects forced `tool_choice`, so we use `auto` and instruct the model to call
    the tool; a validation failure is fed back once for repair.
    """

    def __init__(self, model: str | None = None, client=None, effort: str | None = None,
                 max_tokens: int | None = None):
        import anthropic

        self.model = model or settings.llm_model
        self.client = client or anthropic.Anthropic()
        self.effort = effort or settings.llm_effort
        self.max_tokens = max_tokens or settings.llm_max_tokens
        self.usage = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0}

    def generate(self, system: str, user: str, schema: type[T], tool_name: str, tool_description: str) -> T:
        tool = {"name": tool_name, "description": tool_description,
                "input_schema": schema.model_json_schema()}
        messages: list[dict] = [{"role": "user", "content": user}]
        last_err = ""
        for attempt in range(2):
            resp = self.client.messages.create(
                model=self.model, max_tokens=self.max_tokens, tools=[tool], tool_choice={"type": "auto"},
                system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                output_config={"effort": self.effort}, messages=messages)
            u = resp.usage
            self.usage["input"] += u.input_tokens
            self.usage["output"] += u.output_tokens
            self.usage["cache_read"] += getattr(u, "cache_read_input_tokens", 0) or 0
            self.usage["cache_write"] += getattr(u, "cache_creation_input_tokens", 0) or 0
            if resp.stop_reason == "refusal":
                raise RuntimeError(f"model refused: {getattr(resp, 'stop_details', None)}")
            block = next((b for b in resp.content if b.type == "tool_use" and b.name == tool_name), None)
            if block is None:
                last_err = "You must call the tool with your result."
                messages += [{"role": "assistant", "content": resp.content},
                             {"role": "user", "content": last_err}]
                continue
            try:
                return schema.model_validate(block.input)
            except ValidationError as e:
                last_err = str(e)
                messages += [{"role": "assistant", "content": resp.content},
                             {"role": "user", "content": [{"type": "tool_result", "tool_use_id": block.id,
                                                           "is_error": True,
                                                           "content": f"Schema validation failed, call the tool again with a corrected result:\n{last_err[:1500]}"}]}]
        raise RuntimeError(f"LLM did not return a valid {tool_name}: {last_err[:500]}")


_NAMED_SCHEMAS = ("properties", "$defs")  # their keys are names chosen by us, not JSON-schema keywords


def gemini_schema(node: Any) -> Any:
    """A JSON schema Gemini can serve: array length limits become text in the description.

    Gemini compiles the schema into a constraint and refuses `maxItems` on nested arrays ("too many states for serving").
    The limit still holds: the answer is validated against the pydantic model.
    """
    if isinstance(node, list):
        return [gemini_schema(x) for x in node]
    if not isinstance(node, dict):
        return node
    out = {k: {name: gemini_schema(s) for name, s in v.items()} if k in _NAMED_SCHEMAS else gemini_schema(v)
           for k, v in node.items() if k != "maxItems"}
    if "maxItems" in node:
        out["description"] = f"{node.get('description', '')} (at most {node['maxItems']} items)".strip()
    return out


class GeminiLLM:
    """Google Gemini via google-genai, using JSON-schema constrained output validated with pydantic."""

    def __init__(self, model: str | None = None, client=None, max_tokens: int | None = None):
        from google import genai

        self.model = model or settings.gemini_model
        self.client = client or genai.Client()  # reads GEMINI_API_KEY / GOOGLE_API_KEY
        self.max_tokens = max_tokens or settings.llm_max_tokens
        self.usage = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0}

    def generate(self, system: str, user: str, schema: type[T], tool_name: str, tool_description: str) -> T:
        from google.genai import types

        cfg = types.GenerateContentConfig(
            system_instruction=system, max_output_tokens=self.max_tokens,
            response_mime_type="application/json", response_json_schema=gemini_schema(schema.model_json_schema()))
        prompt, last_err = user, ""
        for _ in range(2):
            resp = self.client.models.generate_content(model=self.model, contents=prompt, config=cfg)
            um = resp.usage_metadata
            if um:
                self.usage["input"] += um.prompt_token_count or 0
                self.usage["output"] += um.candidates_token_count or 0
            try:
                return schema.model_validate_json(resp.text or "")
            except (ValidationError, ValueError) as e:
                last_err = str(e)
                prompt = (f"{user}\n\nYour previous answer failed validation:\n{last_err[:1500]}\n"
                          "Return corrected JSON only.")
        raise RuntimeError(f"LLM did not return a valid {tool_name}: {last_err[:500]}")


class OpenAILLM:
    """OpenAI via the official SDK, using JSON-schema structured output validated with pydantic."""

    def __init__(self, model: str | None = None, client=None, max_tokens: int | None = None, api_key: str | None = None):
        import openai

        self.model = model or "gpt-5"
        self.client = client or openai.OpenAI(api_key=api_key)
        self.max_tokens = max_tokens or settings.llm_max_tokens
        self.usage = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0}

    def generate(self, system: str, user: str, schema: type[T], tool_name: str, tool_description: str) -> T:
        fmt = {"type": "json_schema", "json_schema": {"name": tool_name, "description": tool_description, "schema": schema.model_json_schema(), "strict": False}}
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        last_err = ""
        for _ in range(2):
            resp = self.client.chat.completions.create(model=self.model, messages=messages, response_format=fmt, max_completion_tokens=self.max_tokens)
            if resp.usage:
                self.usage["input"] += resp.usage.prompt_tokens or 0
                self.usage["output"] += resp.usage.completion_tokens or 0
            text = (resp.choices[0].message.content or "") if resp.choices else ""
            try:
                return schema.model_validate_json(text)
            except (ValidationError, ValueError) as e:
                last_err = str(e)
                messages += [{"role": "assistant", "content": text},
                             {"role": "user", "content": f"Your answer failed validation:\n{last_err[:1500]}\nReturn corrected JSON only."}]
        raise RuntimeError(f"LLM did not return a valid {tool_name}: {last_err[:500]}")


PROVIDER_ORDER = ("anthropic", "gemini", "openai")  # "auto" picks the first one that has a key
_ENV_KEYS = {"anthropic": ("ANTHROPIC_API_KEY",), "gemini": ("GEMINI_API_KEY", "GOOGLE_API_KEY"), "openai": ("OPENAI_API_KEY",)}


def env_key(provider: str) -> str | None:
    import os

    return next((os.environ[e] for e in _ENV_KEYS.get(provider, ()) if os.environ.get(e)), None)


def make_llm(provider: str | None = None, model: str | None = None, *, key_for=None, default: dict | None = None, model_for=None) -> StructuredLLM:
    """Pick a provider: explicit > the admin's default > RA_LLM_PROVIDER > whichever API key is present (Claude, Gemini, OpenAI).
    `key_for(provider)` / `model_for(provider)` let the admin settings supply keys and models (environment variables are the fallback)."""
    key_for = key_for or env_key
    default = default or {}
    provider = (provider or default.get("provider") or settings.llm_provider).lower()
    if provider == "auto":
        provider = next((p for p in PROVIDER_ORDER if key_for(p)), "")
        if not provider:
            raise RuntimeError("No API key found: set one in Settings (admin) or ANTHROPIC_API_KEY / GEMINI_API_KEY / OPENAI_API_KEY in .env")
    if provider not in PROVIDER_ORDER:
        raise ValueError(f"unknown provider {provider!r} (use anthropic | gemini | openai | auto)")
    key = key_for(provider)
    if not key:
        raise RuntimeError(f"No API key for {provider}: set it in Settings (admin) or in .env")
    if not model and (default.get("provider") or "").lower() == provider:
        model = default.get("model")
    model = model or (model_for(provider) if model_for else None)
    if provider == "gemini":
        from google import genai

        return GeminiLLM(model=model, client=genai.Client(api_key=key))
    if provider == "openai":
        return OpenAILLM(model=model, api_key=key)
    import anthropic

    return AnthropicLLM(model=model, client=anthropic.Anthropic(api_key=key))
