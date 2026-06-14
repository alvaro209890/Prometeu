"""
llm.py — Adaptador de LLM para o DigitalMind.

Provedor: DeepSeek API (https://api.deepseek.com)
Compatível com o formato OpenAI ChatCompletions.

Modelos suportados:
  deepseek-v4-pro    — modelo padrão para qualidade alta
  deepseek-v4-flash  — alternativa rápida/barata para testes

Modos de raciocínio (thinking):
  None   — thinking desativado; usa temperatura normal
  "low"  — thinking ativado, esforço baixo  (API mapeia para "high" internamente)
  "medium"/"medio" — alias interno para esforço intermediário suportado
  "high" — thinking ativado, esforço alto
  "max"  — thinking ativado, esforço máximo (recomendado para agentes complexos)

  ATENÇÃO: quando thinking está ativo a DeepSeek API REJEITA os parâmetros
  temperature, top_p, presence_penalty e frequency_penalty.

  Durante o streaming com thinking ativo, a API envia deltas de dois tipos:
    {"delta": {"reasoning_content": "..."}}  — cadeia de raciocínio (CoT), ignorada
    {"delta": {"content": "..."}}            — resposta final, repassada ao cliente

Configuração via .env (veja .env.example):
  DEEPSEEK_API_KEY, DEEPSEEK_MODEL, LLM_TEMPERATURE, LLM_MAX_TOKENS, SYSTEM_PROMPT
"""

import json
import os
from typing import AsyncGenerator, Optional

import httpx
from dotenv import load_dotenv

load_dotenv()

# ─── Configuração ─────────────────────────────────────────────────────────────

DEEPSEEK_API_KEY  = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_MODEL    = os.getenv("DEEPSEEK_MODEL", "deepseek-v4-pro")
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
LLM_TEMPERATURE   = float(os.getenv("LLM_TEMPERATURE", "0.35"))
LLM_MAX_TOKENS    = int(os.getenv("LLM_MAX_TOKENS", "4096"))
DEFAULT_SYSTEM_PROMPT = os.getenv(
    "SYSTEM_PROMPT",
    (
        "Você é o DigitalMind do Álvaro. Responda em português do Brasil com "
        "precisão, contexto pessoal real e clareza. Use evidências da memória "
        "quando existirem e diga quando não houver base suficiente."
    ),
)

# Valores de reasoning_effort aceitos pela API DeepSeek V4.
# "medium"/"medio" são aceitos pelo backend e mapeados para "high" porque o
# contrato atual do adaptador trabalha com low/high/max.
VALID_REASONING = {"low", "high", "max"}
REASONING_ALIASES = {"medium": "high", "medio": "high", "médio": "high"}

type ChatMessage = dict[str, str]


# ─── Cliente HTTP compartilhado ───────────────────────────────────────────────

_client: Optional[httpx.AsyncClient] = None


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            base_url=DEEPSEEK_BASE_URL,
            headers={
                "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
                "Content-Type": "application/json",
            },
            timeout=120.0,
        )
    return _client


# ─── Health check ─────────────────────────────────────────────────────────────

async def check_health() -> dict:
    """
    Verifica se a API key está configurada e se a API DeepSeek está acessível.
    Faz uma geração mínima (1 token) para confirmar que o modelo responde.
    """
    if not DEEPSEEK_API_KEY:
        return {"ok": False, "model": DEEPSEEK_MODEL, "error": "DEEPSEEK_API_KEY não configurada no .env"}

    try:
        resp = await _get_client().post(
            "/chat/completions",
            json={
                "model": DEEPSEEK_MODEL,
                "messages": [{"role": "user", "content": "ok"}],
                "max_tokens": 1,
                "stream": False,
            },
        )
        resp.raise_for_status()
        return {"ok": True, "model": DEEPSEEK_MODEL, "error": None}
    except httpx.HTTPStatusError as e:
        return {"ok": False, "model": DEEPSEEK_MODEL, "error": f"HTTP {e.response.status_code}: {e.response.text[:200]}"}
    except httpx.ConnectError:
        return {"ok": False, "model": DEEPSEEK_MODEL, "error": "Sem conexão com api.deepseek.com"}
    except Exception as e:
        return {"ok": False, "model": DEEPSEEK_MODEL, "error": str(e)}


# ─── Streaming ────────────────────────────────────────────────────────────────

async def stream_chat(
    messages: list[ChatMessage],
    system_prompt: str = DEFAULT_SYSTEM_PROMPT,
    model: Optional[str] = None,
    reasoning: Optional[str] = None,
) -> AsyncGenerator[str, None]:
    """
    Envia o histórico ao DeepSeek e produz tokens via generator assíncrono.

    Args:
        messages:      Histórico [{"role": "user"/"assistant", "content": "..."}]
        system_prompt: Instrução de sistema da IA.
        model:         Modelo a usar; None usa o padrão do .env.
        reasoning:     Nível de raciocínio — None (off), "low", "high", "max".

    Yields:
        Fragmentos de texto da resposta final (reasoning_content é descartado).
    """
    effective_model = model if model else DEEPSEEK_MODEL
    normalized_reasoning = REASONING_ALIASES.get(reasoning or "", reasoning)
    thinking_on = normalized_reasoning in VALID_REASONING

    payload: dict = {
        "model": effective_model,
        "messages": [{"role": "system", "content": system_prompt}] + messages,
        "stream": True,
        "max_tokens": LLM_MAX_TOKENS,
    }

    if thinking_on:
        # Quando thinking está ativo, temperature não pode ser enviada
        payload["thinking"] = {"type": "enabled"}
        payload["reasoning_effort"] = normalized_reasoning
    else:
        payload["temperature"] = LLM_TEMPERATURE

    client = _get_client()
    async with client.stream("POST", "/chat/completions", json=payload) as response:
        response.raise_for_status()
        async for line in response.aiter_lines():
            line = line.strip()
            if not line or not line.startswith("data: "):
                continue

            raw = line[6:]
            if raw == "[DONE]":
                break

            try:
                data = json.loads(raw)
                delta = data["choices"][0]["delta"]

                # Quando thinking está ativo, a API envia deltas de reasoning_content
                # antes dos deltas de content. Só repassamos o content final.
                content = delta.get("content") or ""
                if content:
                    yield content
            except (json.JSONDecodeError, KeyError, IndexError):
                continue


# ─── Completion (não-streaming) ───────────────────────────────────────────────

async def complete_chat(
    messages: list[ChatMessage],
    system_prompt: str = DEFAULT_SYSTEM_PROMPT,
    model: Optional[str] = None,
    reasoning: Optional[str] = None,
) -> str:
    """Acumula todos os tokens e retorna o texto completo. Uso em scripts."""
    parts: list[str] = []
    async for token in stream_chat(messages, system_prompt, model, reasoning):
        parts.append(token)
    return "".join(parts)
