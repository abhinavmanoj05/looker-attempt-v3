"""
LLM Comprehension Layer for OSINT Analysis
==========================================
Primary:  Google Gemini (gemini-1.5-flash / gemini-2.0-flash)
Backdoor: OpenAI-compatible API (OpenAI, Together.ai, Groq, LM Studio, etc.)
          Ollama (local, zero-cost, offline capable)

Provider selection is controlled by the LLM_PROVIDER env variable.
API keys are loaded from environment / .env file.
"""

import json
import os
import re
import asyncio
from typing import Optional, Dict, Any, List
from dataclasses import dataclass

from backend.core.config import settings


# ---------------------------------------------------------------------------
# Prompt templates
# ---------------------------------------------------------------------------

ENTITY_EXTRACTION_PROMPT = """You are an OSINT analyst. Extract entities from the intelligence corpus below.
Return ONLY a valid JSON object. No markdown, no explanation, no text outside the JSON.

TARGET: {target_type} = "{target_value}"
INSTITUTION: {institution}
LOCATION: {location}

CORPUS:
{corpus}

Return this JSON structure (use empty lists [] for missing fields):
{{
  "name": [],
  "username": [],
  "aliases": [],
  "email": [],
  "phone_number": [],
  "upi_id": [],
  "bank_account_id": [],
  "crypto_wallet": [],
  "ip_address": [],
  "domain": [],
  "device_fingerprint": [],
  "modus_operandi": [],
  "active_hours": [],
  "preferred_platforms": [],
  "locations": [],
  "affiliations": [],
  "institutions": [],
  "roll_numbers": [],
  "flags": [],
  "threat_keywords": [],
  "summary": ""
}}
"""

PROFILE_COMPREHENSION_PROMPT = """You are a senior OSINT intelligence analyst.
Analyze this target profile and return a structured JSON behavioral assessment.
Return ONLY valid JSON. No markdown, no text outside the JSON.

TARGET: {target_type} = "{target_value}"
ENTITIES FOUND: {entities}
PLATFORMS SEEN: {platforms}
TOOL RESULTS: {tool_summary}

Return this JSON:
{{
  "behavioral_profile": {{
    "online_activity_level": "LOW or MEDIUM or HIGH or VERY_HIGH",
    "digital_footprint_breadth": "MINIMAL or MODERATE or EXTENSIVE or PERVASIVE",
    "preferred_platforms": [],
    "persona_consistency": "CONSISTENT or VARIED or FRAGMENTED",
    "anonymization_indicators": [],
    "active_time_patterns": ""
  }},
  "identity_confidence": {{
    "score": 0.0,
    "reasoning": ""
  }},
  "threat_indicators": [],
  "recommended_next_steps": [],
  "opsec_warnings": [],
  "intelligence_gaps": [],
  "narrative_summary": ""
}}
"""


# ---------------------------------------------------------------------------
# LLM Provider base class
# ---------------------------------------------------------------------------

class LLMProvider:
    """Abstract base for LLM providers."""

    async def complete(self, prompt: str, max_tokens: int = 4096) -> str:
        raise NotImplementedError

    async def extract_entities(
        self,
        corpus: str,
        target_type: str,
        target_value: str,
        institution: str = "",
        location: str = ""
    ) -> Dict[str, Any]:
        """Use LLM to intelligently extract entities from corpus text."""
        # Truncate corpus to avoid token limits
        truncated = corpus[:24000] if len(corpus) > 24000 else corpus
        prompt = ENTITY_EXTRACTION_PROMPT.format(
            target_type=target_type,
            target_value=target_value,
            institution=institution,
            location=location,
            corpus=truncated
        )
        raw = await self.complete(prompt, max_tokens=3000)
        return _parse_json_response(raw)

    async def comprehend_profile(
        self,
        target_type: str,
        target_value: str,
        entities: Dict,
        source_platforms: List[str],
        tool_summary: str
    ) -> Dict[str, Any]:
        """Generate behavioral profile and threat assessment via LLM."""
        prompt = PROFILE_COMPREHENSION_PROMPT.format(
            target_type=target_type,
            target_value=target_value,
            entities=json.dumps(entities, indent=2)[:3000],
            platforms=", ".join(source_platforms),
            tool_summary=tool_summary[:2000]
        )
        raw = await self.complete(prompt, max_tokens=2000)
        return _parse_json_response(raw)


# ---------------------------------------------------------------------------
# Provider 1: Google Gemini (PRIMARY)
# ---------------------------------------------------------------------------

class GeminiProvider(LLMProvider):
    """
    Google Gemini via google-generativeai SDK.
    Supports: gemini-1.5-flash, gemini-1.5-pro, gemini-2.0-flash-exp
    """

    def __init__(self, api_key: str = None, model: str = None):
        self.api_key = api_key or settings.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY", "")
        self.model_name = model or getattr(settings, "GEMINI_MODEL", "gemini-1.5-flash")
        self._initialized = False

    def _init(self):
        if not self._initialized:
            try:
                import google.generativeai as genai
                if not self.api_key:
                    raise ValueError("GEMINI_API_KEY is not set. Add it to your .env file.")
                genai.configure(api_key=self.api_key)
                self._genai = genai
                self._model = genai.GenerativeModel(self.model_name)
                self._initialized = True
            except ImportError:
                raise RuntimeError(
                    "google-generativeai package not installed. "
                    "Run: pip install google-generativeai"
                )

    async def complete(self, prompt: str, max_tokens: int = 4096) -> str:
        self._init()
        loop = asyncio.get_running_loop()
        try:
            response = await loop.run_in_executor(
                None,
                lambda: self._model.generate_content(
                    prompt,
                    generation_config=self._genai.types.GenerationConfig(
                        max_output_tokens=max_tokens,
                        temperature=0.1,
                    )
                )
            )
            return response.text
        except Exception as e:
            print(f"[Gemini] Error: {e}")
            raise


# ---------------------------------------------------------------------------
# Provider 2: OpenAI-compatible API (BACKDOOR A)
# ---------------------------------------------------------------------------
# Works with:
#   - OpenAI (OPENAI_API_KEY + OPENAI_BASE_URL=https://api.openai.com/v1)
#   - Groq  (OPENAI_API_KEY=<groq_key> + OPENAI_BASE_URL=https://api.groq.com/openai/v1)
#   - Together.ai (similar override)
#   - LM Studio (OPENAI_BASE_URL=http://localhost:1234/v1, no key needed)
#   - Any OpenAI-compatible local server

class OpenAICompatibleProvider(LLMProvider):
    """
    OpenAI-compatible provider. Set LLM_PROVIDER=openai in .env.
    Env vars: OPENAI_API_KEY, OPENAI_BASE_URL (optional), OPENAI_MODEL
    """

    def __init__(
        self,
        api_key: str = None,
        base_url: str = None,
        model: str = None
    ):
        self.api_key = api_key or getattr(settings, "OPENAI_API_KEY", "") or os.environ.get("OPENAI_API_KEY", "sk-dummy")
        self.base_url = base_url or getattr(settings, "OPENAI_BASE_URL", "https://api.openai.com/v1")
        self.model_name = model or getattr(settings, "OPENAI_MODEL", "gpt-4o-mini")

    async def complete(self, prompt: str, max_tokens: int = 4096) -> str:
        try:
            from openai import AsyncOpenAI
            client = AsyncOpenAI(api_key=self.api_key, base_url=self.base_url)
            resp = await client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an elite OSINT analyst for law enforcement. Return only valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                max_tokens=max_tokens,
                temperature=0.1,
                response_format={"type": "json_object"} if "gpt" in self.model_name else None
            )
            return resp.choices[0].message.content or ""
        except ImportError:
            raise RuntimeError(
                "openai package not installed. Run: pip install openai"
            )
        except Exception as e:
            print(f"[OpenAI-compat] Error: {e}")
            raise


# ---------------------------------------------------------------------------
# Provider 3: Ollama (BACKDOOR B — local, offline, zero-cost)
# ---------------------------------------------------------------------------
# Requires Ollama running locally: https://ollama.ai
# Model examples: llama3.1, mistral, mixtral, phi3, gemma2, qwen2
# Set LLM_PROVIDER=ollama and OLLAMA_MODEL=llama3.1 in .env

class OllamaProvider(LLMProvider):
    """
    Ollama local LLM provider. Zero-cost, fully offline capable.
    Install: https://ollama.ai
    Pull model: ollama pull qwen2.5
    Set LLM_PROVIDER=ollama, OLLAMA_HOST=http://localhost:11434, OLLAMA_MODEL=qwen2.5
    """

    def __init__(self, host: str = None, model: str = None):
        self.host = host or getattr(settings, "OLLAMA_HOST", "http://localhost:11434")
        self.model_name = model or getattr(settings, "OLLAMA_MODEL", "qwen2.5")

    async def health_check(self) -> bool:
        """Check if Ollama server is reachable and the model is available."""
        import aiohttp
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{self.host}/api/tags",
                    timeout=aiohttp.ClientTimeout(total=5)
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        models = [m.get("name", "").split(":")[0] for m in data.get("models", [])]
                        model_base = self.model_name.split(":")[0]
                        if model_base not in models:
                            print(
                                f"[Ollama] WARNING: Model '{self.model_name}' not found locally.\n"
                                f"  Available: {models}\n"
                                f"  Pull it with: ollama pull {self.model_name}"
                            )
                        else:
                            print(f"[Ollama] ✓ Model '{self.model_name}' ready.")
                        return True
            return False
        except Exception:
            return False

    async def complete(self, prompt: str, max_tokens: int = 4096) -> str:
        import aiohttp
        url = f"{self.host}/api/generate"
        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "stream": False,
            "options": {
                "num_predict": max_tokens,
                "temperature": 0.1
            }
        }
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    url, json=payload,
                    timeout=aiohttp.ClientTimeout(total=120)
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        return data.get("response", "")
                    else:
                        text = await resp.text()
                        raise RuntimeError(f"Ollama error {resp.status}: {text}")
        except Exception as e:
            print(f"[Ollama] Error: {e}")
            raise


# ---------------------------------------------------------------------------
# Provider Factory
# ---------------------------------------------------------------------------

def get_llm_provider() -> Optional[LLMProvider]:
    """
    Returns the configured LLM provider.
    Default: Ollama (local, no API key needed).

    LLM_PROVIDER values:
      ollama  — Local Ollama server (DEFAULT). Install: https://ollama.ai
                Pull model: ollama pull qwen2.5
      none    — Disable LLM, fall back to regex-only extraction
      gemini  — Google Gemini (needs GEMINI_API_KEY)
      openai  — OpenAI-compatible API (needs OPENAI_API_KEY or custom base URL)
    """
    provider_name = (
        getattr(settings, "LLM_PROVIDER", None)
        or os.environ.get("LLM_PROVIDER", "ollama")
    ).lower().strip()

    if provider_name in ("none", "disabled", "off"):
        print("[LLM] Disabled — using regex-only extraction.")
        return None

    if provider_name == "ollama":
        host = getattr(settings, "OLLAMA_HOST", "http://localhost:11434")
        model = getattr(settings, "OLLAMA_MODEL", "qwen2.5")
        print(f"[LLM] Using Ollama local model: {model} @ {host}")
        print(f"[LLM] (If not installed: https://ollama.ai | Pull: ollama pull {model})")
        return OllamaProvider(host=host, model=model)

    elif provider_name == "gemini":
        api_key = getattr(settings, "GEMINI_API_KEY", "") or os.environ.get("GEMINI_API_KEY", "")
        if not api_key:
            print("[LLM] WARNING: GEMINI_API_KEY not set. Falling back to Ollama.")
            return OllamaProvider()
        model = getattr(settings, "GEMINI_MODEL", "gemini-1.5-flash")
        print(f"[LLM] Using Google Gemini ({model})")
        return GeminiProvider()

    elif provider_name == "openai":
        api_key = getattr(settings, "OPENAI_API_KEY", "") or os.environ.get("OPENAI_API_KEY", "")
        base_url = getattr(settings, "OPENAI_BASE_URL", "https://api.openai.com/v1")
        model = getattr(settings, "OPENAI_MODEL", "gpt-4o-mini")
        print(f"[LLM] Using OpenAI-compatible API → {base_url} ({model})")
        return OpenAICompatibleProvider(api_key=api_key, base_url=base_url, model=model)

    else:
        print(f"[LLM] Unknown provider '{provider_name}'. Defaulting to Ollama (qwen2.5).")
        return OllamaProvider()


# ---------------------------------------------------------------------------
# JSON parsing helper
# ---------------------------------------------------------------------------

def _parse_json_response(raw: str) -> Dict[str, Any]:
    """Robustly parse JSON from LLM response (handles markdown code fences)."""
    if not raw:
        return {}
    # Strip markdown fences
    cleaned = re.sub(r"```(?:json)?\s*", "", raw).replace("```", "").strip()
    # Try direct parse
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Try finding first { ... } block
        match = re.search(r'\{.*\}', cleaned, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
    print(f"[LLM] Failed to parse JSON response. Raw snippet: {raw[:300]}")
    return {}


# ---------------------------------------------------------------------------
# Singleton instance cache
# ---------------------------------------------------------------------------

_provider_instance: Optional[LLMProvider] = None
_provider_initialized = False


def get_provider_singleton() -> Optional[LLMProvider]:
    """Return a cached provider instance (one-time initialization)."""
    global _provider_instance, _provider_initialized
    if not _provider_initialized:
        _provider_instance = get_llm_provider()
        _provider_initialized = True
    return _provider_instance
