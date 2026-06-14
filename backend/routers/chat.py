"""
routers/chat.py — Endpoints de chat do DigitalMind.

Rotas:
  GET  /api/chat/health  — verifica chave e conexão com a API DeepSeek
  POST /api/chat         — envia mensagens e recebe resposta em streaming (SSE)

Formato do body em POST /api/chat:
  {
    "messages": [
      {"role": "user",      "content": "Olá!"},
      {"role": "assistant", "content": "Olá! Como posso ajudar?"},
      {"role": "user",      "content": "Me fale sobre você."}
    ],
    "model":         "deepseek-v4-flash" | "deepseek-v4-pro"   (opcional)
    "reasoning":     null | "low" | "medium" | "medio" | "high" | "max" (opcional)
    "system_prompt": "..."                                      (opcional)
  }

  model     → None usa o padrão do .env (DEEPSEEK_MODEL)
  reasoning → null/ausente desativa o thinking; valores ativam com o esforço dado

O endpoint retorna Server-Sent Events (SSE):
  data: <token>    — fragmento de texto da resposta
  data: [DONE]     — fim da geração
  event: error     — erro no servidor
"""

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Literal, Optional
import httpx

from llm import stream_chat, check_health, DEFAULT_SYSTEM_PROMPT, ChatMessage
from retrieval import build_augmented_prompt, retrieve_memory
from settings import RAG_ENABLED
from web_search import maybe_search_web

router = APIRouter(prefix="/api/chat", tags=["chat"])


# ─── Schemas ──────────────────────────────────────────────────────────────────

ReasoningLevel = Literal["low", "medium", "medio", "high", "max"]

class ChatRequest(BaseModel):
    messages: list[ChatMessage]
    model: Optional[str] = None
    reasoning: Optional[ReasoningLevel] = None  # None = thinking desativado
    system_prompt: Optional[str] = None
    use_web_search: Optional[bool] = None  # None = automático conforme a pergunta


# ─── Rotas ────────────────────────────────────────────────────────────────────

@router.get("/health")
async def health():
    """
    Verifica se a DEEPSEEK_API_KEY está configurada e se a API responde.
    Retorna {"ok": bool, "model": str, "error": str | null}.
    """
    return await check_health()


@router.post("")
async def chat(request: ChatRequest):
    """
    Envia o histórico de mensagens para o DeepSeek e retorna streaming SSE.

    - model e reasoning são opcionais: o frontend os envia conforme seleção do usuário.
    - Quando reasoning está ativo, temperature não é enviada (limitação da API).
    - O chain-of-thought (reasoning_content) é descartado; só o conteúdo final é streamado.
    """
    base_prompt = request.system_prompt or DEFAULT_SYSTEM_PROMPT
    last_user_message = next(
        (message.get("content", "") for message in reversed(request.messages) if message.get("role") == "user"),
        "",
    )

    memory_context = retrieve_memory(last_user_message) if RAG_ENABLED and last_user_message else {
        "profile": {},
        "chunks": [],
        "intent": "disabled",
        "allow_intimate": False,
        "allowed_categories": [],
        "backend": "disabled",
    }

    web_context = ""
    try:
        if request.use_web_search is True:
            from web_search import search_web, format_web_results

            web_context = format_web_results(await search_web(last_user_message))
        elif request.use_web_search is None:
            _, _, web_context = await maybe_search_web(last_user_message)
    except Exception as exc:
        web_context = f"A pesquisa web foi acionada, mas falhou: {exc}"

    system_prompt = build_augmented_prompt(
        base_prompt=base_prompt,
        query=last_user_message,
        memory=memory_context,
        web_context=web_context,
    )

    async def event_generator():
        try:
            async for token in stream_chat(
                request.messages,
                system_prompt,
                model=request.model,
                reasoning=request.reasoning,
            ):
                safe_token = token.replace("\n", "\\n")
                yield f"data: {safe_token}\n\n"
            yield "data: [DONE]\n\n"
        except httpx.ConnectError:
            yield "event: error\ndata: Sem conexão com api.deepseek.com\n\n"
        except httpx.HTTPStatusError as e:
            yield f"event: error\ndata: Erro DeepSeek HTTP {e.response.status_code}\n\n"
        except Exception as e:
            yield f"event: error\ndata: {str(e)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
