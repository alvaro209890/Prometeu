/**
 * ChatInterface.tsx
 *
 * Componente principal do chat. Responsabilidades:
 *  - Estado de modelo (Flash/Pro) e raciocínio (off/low/medium/high/max)
 *  - Histórico de mensagens em memória
 *  - Envio via POST /api/chat com streaming SSE
 *  - Atualização token a token na UI durante geração
 *  - Auto-scroll para a mensagem mais recente
 *  - Status de conexão com a IA (GET /api/chat/health)
 *
 * Protocolo SSE do backend:
 *  data: <token>    → fragmento de texto a concatenar na bolha atual
 *  data: [DONE]     → fim da geração
 *  event: error     → mensagem de erro do servidor
 */

"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { Send, Wifi, WifiOff, Loader2 } from "lucide-react";
import { ChatMessage, type ChatMessageData, type MessageRole } from "./ChatMessage";
import { ModelControls, REASONING_LEVELS, type ModelId, type ReasoningLevel } from "./ModelControls";

const BACKEND_URL = "http://localhost:8000";

// ── Tipos ─────────────────────────────────────────────────────────────────────

interface HealthStatus {
  ok: boolean;
  model: string;
  error: string | null;
}

// ── Utilitários ───────────────────────────────────────────────────────────────

function useAutoScroll(dep: unknown) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    ref.current?.scrollIntoView({ behavior: "smooth" });
  }, [dep]);
  return ref;
}

function newId() {
  return Math.random().toString(36).slice(2);
}

// ── Componente ────────────────────────────────────────────────────────────────

export function ChatInterface() {
  // Configurações de IA
  const [model, setModel] = useState<ModelId>("deepseek-v4-pro");
  const [reasoning, setReasoning] = useState<ReasoningLevel>("medium");

  // Estado do chat
  const [messages, setMessages] = useState<ChatMessageData[]>([]);
  const [input, setInput]       = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [health, setHealth]     = useState<HealthStatus | null>(null);

  const bottomRef   = useAutoScroll(messages);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // ── Health check ao montar ────────────────────────────────────────────────
  useEffect(() => {
    async function checkHealth() {
      try {
        const res = await fetch(`${BACKEND_URL}/api/chat/health`);
        setHealth(await res.json());
      } catch {
        setHealth({ ok: false, model: "?", error: "Backend não responde em localhost:8000" });
      }
    }
    checkHealth();
  }, []);

  // ── Ajuste dinâmico da altura do textarea ─────────────────────────────────
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [input]);

  // ── Envio da mensagem e leitura do stream SSE ─────────────────────────────
  const sendMessage = useCallback(async () => {
    const text = input.trim();
    if (!text || isStreaming) return;

    const userMsg: ChatMessageData     = { id: newId(), role: "user", content: text };
    const assistantId                  = newId();
    const assistantMsg: ChatMessageData = { id: assistantId, role: "assistant", content: "", streaming: true };

    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    setInput("");
    setIsStreaming(true);

    // Converte o nível de raciocínio da UI para o valor da API (ou null se desativado)
    const reasoningApiValue = REASONING_LEVELS.find((r) => r.id === reasoning)?.apiValue ?? null;

    const body = {
      messages: [...messages, userMsg].map(({ role, content }) => ({ role, content })),
      model,
      reasoning: reasoningApiValue,
    };

    try {
      const res = await fetch(`${BACKEND_URL}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });

      if (!res.ok || !res.body) throw new Error(`Backend retornou ${res.status}`);

      const reader  = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer    = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";

        for (const line of lines) {
          if (line.startsWith("event: error")) continue;
          if (!line.startsWith("data: ")) continue;

          const data = line.slice(6);
          if (data === "[DONE]") break;

          // Backend escapa \n → restauramos aqui
          const token = data.replace(/\\n/g, "\n");

          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId ? { ...m, content: m.content + token } : m
            )
          );
        }
      }
    } catch (err) {
      const errorText = err instanceof Error ? err.message : "Erro desconhecido";
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId
            ? { ...m, role: "error" as MessageRole, content: errorText, streaming: false }
            : m
        )
      );
    } finally {
      setMessages((prev) =>
        prev.map((m) => (m.id === assistantId ? { ...m, streaming: false } : m))
      );
      setIsStreaming(false);
    }
  }, [input, isStreaming, messages, model, reasoning]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  // ── Renderização ──────────────────────────────────────────────────────────
  return (
    <div className="flex flex-col h-full relative">

      {/* ── Barra de controles: modelo + raciocínio ── */}
      <div className="absolute top-4 right-4 z-30">
        <ModelControls
          model={model}
          onModelChange={setModel}
          reasoning={reasoning}
          onReasoningChange={setReasoning}
          disabled={isStreaming}
        />
      </div>

      {/* ── Status da conexão com a IA ── */}
      {health && (
        <div
          className={`
            flex items-center gap-2 px-4 py-1.5 text-xs border-b
            ${health.ok
              ? "bg-emerald-950/40 border-emerald-800/40 text-emerald-400"
              : "bg-red-950/40 border-red-800/40 text-red-400"
            }
          `}
        >
          {health.ok ? <Wifi className="h-3 w-3" /> : <WifiOff className="h-3 w-3" />}
          {health.ok
            ? `API conectada · usando ${model}`
            : `API desconectada · ${health.error}`
          }
        </div>
      )}

      {/* ── Lista de mensagens ── */}
      <div className="flex-1 overflow-y-auto px-4 py-8 space-y-6 scroll-smooth pb-32">
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full gap-4 text-zinc-400 select-none animate-slide-up-fade">
            <div className="h-20 w-20 rounded-3xl glass flex items-center justify-center shadow-2xl mb-2">
              <span className="text-5xl animate-pulse-glow">🧠</span>
            </div>
            <h2 className="text-xl font-heading text-zinc-200">Olá, eu sou o seu Gêmeo Digital.</h2>
            <p className="text-sm max-w-sm text-center">Comece uma conversa ou faça uma pergunta para explorarmos suas memórias e conhecimentos.</p>
          </div>
        )}

        {messages.map((msg) => (
          <ChatMessage key={msg.id} message={msg} />
        ))}

        <div ref={bottomRef} />
      </div>

      {/* ── Input ── */}
      <div className="absolute bottom-6 left-0 right-0 px-4 pointer-events-none">
        <div className="mx-auto max-w-3xl glass rounded-2xl shadow-2xl p-2 pointer-events-auto transition-all focus-within:shadow-[0_8px_30px_rgb(0,0,0,0.4)] focus-within:border-violet-500/50">
          <div className="flex items-end gap-3 relative">
            <textarea
              ref={textareaRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Pergunte qualquer coisa ao seu gêmeo..."
              rows={1}
              disabled={isStreaming}
              className="
                flex-1 resize-none bg-transparent
                px-4 py-3 text-[15px] text-zinc-100 placeholder-zinc-400
                focus:outline-none max-h-40 min-h-[44px]
                disabled:opacity-50 disabled:cursor-not-allowed
              "
            />
            <button
              onClick={sendMessage}
              disabled={!input.trim() || isStreaming}
              aria-label="Enviar mensagem"
              className="
                flex h-11 w-11 shrink-0 items-center justify-center
                rounded-xl bg-violet-600 text-white mb-0.5
                hover:bg-violet-500 hover:shadow-lg hover:shadow-violet-600/25 
                active:scale-95 disabled:opacity-40 disabled:cursor-not-allowed
                transition-all duration-200 ease-out
              "
            >
              {isStreaming
                ? <Loader2 className="h-5 w-5 animate-spin" />
                : <Send className="h-5 w-5" />
              }
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
