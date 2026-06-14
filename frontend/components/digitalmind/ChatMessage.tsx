/**
 * ChatMessage.tsx
 *
 * Renderiza uma bolha de mensagem individual no chat.
 * - role "user"      → alinhada à direita, fundo violeta
 * - role "assistant" → alinhada à esquerda, fundo zinc-800
 * - role "error"     → alinhada à esquerda, fundo vermelho (erros do backend)
 */

import { Brain, User } from "lucide-react";

export type MessageRole = "user" | "assistant" | "error";

export interface ChatMessageData {
  id: string;
  role: MessageRole;
  content: string;
  /** true enquanto a IA ainda está gerando a resposta (mostra cursor piscante) */
  streaming?: boolean;
}

interface Props {
  message: ChatMessageData;
}

export function ChatMessage({ message }: Props) {
  const isUser = message.role === "user";
  const isError = message.role === "error";

  return (
    <div className={`flex gap-4 w-full animate-slide-up-fade ${isUser ? "flex-row-reverse" : "flex-row"}`}>
      {/* Avatar */}
      <div
        className={`
          flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl shadow-lg mt-1 transition-transform hover:scale-105
          ${isUser ? "bg-gradient-to-br from-violet-500 to-indigo-600 shadow-violet-900/40" 
            : isError ? "bg-red-900/80 shadow-red-900/40" 
            : "glass shadow-black/20"}
        `}
      >
        {isUser
          ? <User className="h-5 w-5 text-white" />
          : <Brain className={`h-5 w-5 ${isError ? "text-red-200" : "text-zinc-200"}`} />
        }
      </div>

      {/* Bolha */}
      <div
        className={`
          max-w-[85%] sm:max-w-[75%] px-5 py-4 text-[15px] leading-relaxed whitespace-pre-wrap break-words transition-all duration-300
          ${isUser
            ? "user-bubble text-white rounded-2xl rounded-tr-sm"
            : isError
              ? "bg-red-950/50 border border-red-800/50 text-red-200 rounded-2xl rounded-tl-sm backdrop-blur-md shadow-lg"
              : "glass-bubble text-zinc-100 rounded-2xl rounded-tl-sm"
          }
        `}
      >
        {message.content}
        {/* Cursor piscante enquanto a IA escreve */}
        {message.streaming && (
          <span className="ml-1 inline-block h-4 w-1.5 bg-violet-400 animate-pulse rounded-full align-middle shadow-[0_0_8px_rgba(167,139,250,0.8)]" />
        )}
      </div>
    </div>
  );
}
