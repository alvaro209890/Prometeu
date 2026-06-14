/**
 * ModelControls.tsx
 *
 * Barra de controles do chat com dois seletores:
 *  1. Modelo — Flash (rápido/gratuito) ou Pro (mais poderoso)
 *  2. Raciocínio — Desativado | Mínimo | Médio | Alto | Máximo
 *
 * Quando raciocínio está ativo a API DeepSeek usa "thinking mode":
 * o modelo pensa internamente antes de responder (respostas mais lentas,
 * porém mais precisas em tarefas complexas).
 *
 * Props:
 *  model / onModelChange      — estado e setter do modelo selecionado
 *  reasoning / onReasoningChange — estado e setter do nível de raciocínio
 *  disabled                   — desativa os controles durante streaming
 */

"use client";

import { Zap, Sparkles, BrainCircuit } from "lucide-react";

// ── Tipos exportados para uso em ChatInterface ────────────────────────────────

export type ModelId = "deepseek-v4-flash" | "deepseek-v4-pro";
export type ReasoningLevel = "off" | "low" | "medium" | "high" | "max";

// ── Configurações estáticas dos seletores ─────────────────────────────────────

const MODELS: { id: ModelId; label: string; icon: React.ReactNode; hint: string }[] = [
  {
    id: "deepseek-v4-flash",
    label: "Flash",
    icon: <Zap className="h-3.5 w-3.5" />,
    hint: "284B params · rápido · gratuito",
  },
  {
    id: "deepseek-v4-pro",
    label: "Pro",
    icon: <Sparkles className="h-3.5 w-3.5" />,
    hint: "1.6T params · mais poderoso",
  },
];

const REASONING_LEVELS: { id: ReasoningLevel; label: string; apiValue: string | null }[] = [
  { id: "off",  label: "Desativado", apiValue: null    },
  { id: "low",  label: "Mínimo",     apiValue: "low"   },
  { id: "medium", label: "Médio",    apiValue: "medio" },
  { id: "high", label: "Alto",       apiValue: "high"  },
  { id: "max",  label: "Máximo",     apiValue: "max"   },
];

// ── Componente ────────────────────────────────────────────────────────────────

interface Props {
  model: ModelId;
  onModelChange: (m: ModelId) => void;
  reasoning: ReasoningLevel;
  onReasoningChange: (r: ReasoningLevel) => void;
  disabled?: boolean;
}

export function ModelControls({ model, onModelChange, reasoning, onReasoningChange, disabled }: Props) {
  return (
    <div className="flex flex-wrap items-center gap-3 px-4 py-2.5 rounded-2xl glass shadow-lg backdrop-blur-xl">

      {/* ── Seletor de modelo ──────────────────────────────────────────── */}
      <div className="flex items-center gap-1.5">
        <span className="text-xs text-zinc-500 mr-1">Modelo</span>
        <div className="flex rounded-lg border border-zinc-700 overflow-hidden">
          {MODELS.map((m) => (
            <button
              key={m.id}
              onClick={() => !disabled && onModelChange(m.id)}
              disabled={disabled}
              title={m.hint}
              className={`
                flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium transition-colors
                disabled:cursor-not-allowed
                ${model === m.id
                  ? "bg-violet-600 text-white"
                  : "bg-transparent text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800"
                }
              `}
            >
              {m.icon}
              {m.label}
            </button>
          ))}
        </div>
      </div>

      {/* ── Separador visual ───────────────────────────────────────────── */}
      <div className="h-4 w-px bg-zinc-700 hidden sm:block" />

      {/* ── Seletor de raciocínio ──────────────────────────────────────── */}
      <div className="flex items-center gap-1.5">
        <BrainCircuit className="h-3.5 w-3.5 text-zinc-500" />
        <span className="text-xs text-zinc-500 mr-1">Raciocínio</span>
        <div className="flex rounded-lg border border-zinc-700 overflow-hidden">
          {REASONING_LEVELS.map((r, idx) => {
            const isActive = reasoning === r.id;
            const isOff = r.id === "off";

            // Intensidade visual crescente para os níveis ativos
            const activeColor = isOff
              ? "bg-zinc-700 text-zinc-300"
              : idx === 1
                ? "bg-sky-700 text-sky-100"
                : idx === 2
                  ? "bg-violet-700 text-violet-100"
                  : idx === 3
                  ? "bg-violet-600 text-white"
                  : "bg-amber-500 text-zinc-900 font-semibold";

            return (
              <button
                key={r.id}
                onClick={() => !disabled && onReasoningChange(r.id)}
                disabled={disabled}
                title={r.apiValue ? `reasoning_effort: ${r.apiValue}` : "Thinking desativado"}
                className={`
                  px-3 py-1.5 text-xs font-medium transition-colors
                  disabled:cursor-not-allowed
                  ${isActive
                    ? activeColor
                    : "bg-transparent text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800"
                  }
                `}
              >
                {r.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* ── Badge informativo quando raciocínio está ativo ────────────── */}
      {reasoning !== "off" && (
        <span className="text-xs text-amber-400/80 hidden sm:inline">
          thinking ativo · respostas mais lentas
        </span>
      )}
    </div>
  );
}

// Exporta o mapeamento para uso no ChatInterface ao montar o body da requisição
export { REASONING_LEVELS };
