/**
 * page.tsx — Página principal do DigitalMind.
 *
 * Estrutura visual:
 *  ┌──────────────────────────────────────┐
 *  │  Header (logo + título)              │
 *  ├──────────────────────────────────────┤
 *  │  Status da IA (conectada / erro)     │
 *  ├──────────────────────────────────────┤
 *  │                                      │
 *  │  Lista de mensagens (scroll)         │
 *  │                                      │
 *  ├──────────────────────────────────────┤
 *  │  Input de texto + botão enviar       │
 *  └──────────────────────────────────────┘
 *
 * O componente ChatInterface gerencia todo o estado e lógica de chat.
 */

import { Brain } from "lucide-react";
import { ChatInterface } from "@/components/digitalmind/ChatInterface";

export default function ChatPage() {
  return (
    <div className="flex flex-col h-full bg-transparent">
      {/* ── Header ─────────────────────────────────────────────────────── */}
      <header className="shrink-0 glass border-b border-white/5 z-20 sticky top-0">
        <div className="mx-auto max-w-4xl px-4 py-4 flex items-center gap-4">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-violet-500 to-indigo-600 shadow-lg shadow-violet-900/40 animate-pulse-glow">
            <Brain className="h-6 w-6 text-white" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-transparent bg-clip-text bg-gradient-to-r from-zinc-100 to-zinc-400 font-heading tracking-tight leading-tight">DigitalMind</h1>
            <p className="text-xs font-medium text-zinc-400 mt-0.5 tracking-wide uppercase">Gêmeo Digital de Consciência</p>
          </div>
        </div>
      </header>

      {/* ── Chat (ocupa o restante da viewport) ────────────────────────── */}
      <div className="flex-1 overflow-hidden mx-auto w-full max-w-4xl flex flex-col relative z-10">
        <ChatInterface />
      </div>
    </div>
  );
}
