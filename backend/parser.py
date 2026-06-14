"""
parser.py — Processador de exportações de conversa do WhatsApp.

Responsabilidades:
  - Detectar e parsear o formato Android e iOS do WhatsApp
  - Filtrar mensagens de sistema e mídia omitida
  - Reagrupar mensagens em blocos de contexto baseados em janela de tempo
  - Retornar estruturas tipadas prontas para consumo

Uso interno: este módulo é chamado por scripts de ingestão de dados,
não exposto diretamente na API de chat.
"""

import re
import unicodedata
from datetime import datetime, timedelta
from typing import Optional
from dataclasses import dataclass, field


# ─── Configuração ────────────────────────────────────────────────────────────

# Mensagens dentro desta janela (em minutos) no mesmo dia viram um bloco único.
CONTEXT_WINDOW_MINUTES = 30

# Padrões de linha de mensagem (Android e iOS)
_PATTERNS = [
    # Android: "01/01/2024, 14:30 - Remetente: conteúdo"
    re.compile(
        r"^(\d{1,2}/\d{1,2}/\d{2,4}),?\s(\d{1,2}:\d{2}(?::\d{2})?)"
        r"\s?(?:AM|PM)?\s[-–]\s(.+?):\s(.+)$"
    ),
    # iOS: "[01/01/2024, 14:30:00] Remetente: conteúdo"
    re.compile(
        r"^\[(\d{1,2}/\d{1,2}/\d{2,4}),?\s(\d{1,2}:\d{2}(?::\d{2})?)"
        r"\s?(?:AM|PM)?\]\s(.+?):\s(.+)$"
    ),
]

# Conteúdos que devem ser completamente ignorados (mídia e chamadas)
_IGNORE_CONTENT = re.compile(
    r"^(<[^>]+>|.*\b(?:ocultad[oa]|omitid[oa]|omitted)\b.*|"
    r"aguardando mensagem.*|esta mensagem foi apagada|"
    r"you deleted this message|missed voice call|missed video call|"
    r"contact card omitted)$",
    re.IGNORECASE,
)

_EDIT_MARKER = re.compile(r"<?mensagem editada>?", re.IGNORECASE)

# Fragmentos que indicam mensagem de sistema (sem remetente real)
_SYSTEM_FRAGMENTS = [
    "mensagens são criptografadas",
    "mensagens e ligações são protegidas",
    "messages are end-to-end encrypted",
    "security code changed",
    "código de segurança mudou",
    "criou o grupo",
    "created group",
    "adicionou",
    "removeu",
    "saiu",
    "added",
    "removed",
    "left",
    "changed the subject",
    "mudou o assunto",
    "changed this group",
    "mudou a imagem",
]


# ─── Tipos de dados ───────────────────────────────────────────────────────────

@dataclass
class Message:
    date: str
    time: str
    sender: str
    content: str
    timestamp: Optional[datetime] = None


@dataclass
class ConversationBlock:
    block_id: int
    date: str
    start_time: str
    end_time: str
    participants: list[str] = field(default_factory=list)
    messages: list[Message] = field(default_factory=list)

    @property
    def message_count(self) -> int:
        return len(self.messages)


@dataclass
class ParseResult:
    messages: list[Message]
    blocks: list[ConversationBlock]
    participants: list[str]
    date_range: dict[str, str]

    @property
    def total_messages(self) -> int:
        return len(self.messages)

    @property
    def total_blocks(self) -> int:
        return len(self.blocks)


# ─── Helpers privados ─────────────────────────────────────────────────────────

def _parse_timestamp(date_str: str, time_str: str) -> Optional[datetime]:
    """Tenta converter strings de data/hora para datetime, suportando múltiplos formatos."""
    formats = [
        "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M",
        "%d/%m/%y %H:%M:%S", "%d/%m/%y %H:%M",
        "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M",
        "%m/%d/%y %H:%M:%S", "%m/%d/%y %H:%M",
    ]
    combined = f"{date_str} {time_str}"
    for fmt in formats:
        try:
            return datetime.strptime(combined, fmt)
        except ValueError:
            continue
    return None


def _clean_whatsapp_line(raw_line: str) -> str:
    """Remove marcas invisíveis do WhatsApp e normaliza espaços laterais."""
    without_format_marks = "".join(
        ch for ch in raw_line.replace("\r", "").strip()
        if unicodedata.category(ch) != "Cf"
    )
    return without_format_marks.strip()


def _clean_content(content: str) -> str:
    """Remove marcadores técnicos preservando o texto escrito pelo usuário."""
    content = _EDIT_MARKER.sub("", content)
    lines = [line.strip() for line in content.splitlines()]
    return "\n".join(line for line in lines if line).strip()


def _is_system_message(sender: str, content: str) -> bool:
    """Retorna True se a linha for uma notificação de sistema do WhatsApp."""
    combined = f"{sender} {content}".lower()
    return any(fragment in combined for fragment in _SYSTEM_FRAGMENTS)


def _build_block(block_id: int, msgs: list[Message]) -> ConversationBlock:
    """Cria um ConversationBlock a partir de uma lista de mensagens contíguas."""
    participants = sorted(set(m.sender for m in msgs))
    return ConversationBlock(
        block_id=block_id,
        date=msgs[0].date,
        start_time=msgs[0].time,
        end_time=msgs[-1].time,
        participants=participants,
        messages=msgs,
    )


# ─── API pública ──────────────────────────────────────────────────────────────

def parse_text(raw_text: str) -> list[Message]:
    """
    Processa o texto bruto de uma exportação do WhatsApp.

    Retorna uma lista de Messages válidas (sem sistema, sem mídia omitida).
    Suporta mensagens multilinha: linhas que não casam com nenhum padrão são
    apensadas ao conteúdo da mensagem anterior.
    """
    messages: list[Message] = []
    current: Optional[dict] = None

    for raw_line in raw_text.splitlines():
        line = _clean_whatsapp_line(raw_line)
        if not line:
            continue

        matched = False
        for pattern in _PATTERNS:
            m = pattern.match(line)
            if not m:
                continue

            # Salva a mensagem anterior antes de iniciar a nova
            if current:
                messages.append(Message(**current))

            date, time_, sender, content = (
                m.group(1),
                m.group(2)[:5],
                _clean_whatsapp_line(m.group(3)),
                _clean_content(m.group(4)),
            )

            if not content or _is_system_message(sender, content) or _IGNORE_CONTENT.match(content):
                current = None
                matched = True
                break

            current = {
                "date": date,
                "time": time_,
                "sender": sender,
                "content": content,
                "timestamp": _parse_timestamp(date, time_),
            }
            matched = True
            break

        # Linha de continuação (mensagem multilinha)
        if not matched and current:
            current["content"] = _clean_content(f"{current['content']}\n{line}")

    if current:
        messages.append(Message(**current))

    return messages


def group_into_blocks(messages: list[Message]) -> list[ConversationBlock]:
    """
    Agrupa mensagens em blocos de contexto.

    Critério de corte: gap de tempo > CONTEXT_WINDOW_MINUTES entre mensagens
    consecutivas, ou mudança de data quando timestamps não estão disponíveis.
    """
    if not messages:
        return []

    blocks: list[ConversationBlock] = []
    current_group: list[Message] = [messages[0]]
    block_id = 1

    for msg in messages[1:]:
        prev = current_group[-1]
        cut = False

        if msg.timestamp and prev.timestamp:
            cut = (msg.timestamp - prev.timestamp) > timedelta(minutes=CONTEXT_WINDOW_MINUTES)
        elif msg.date != prev.date:
            cut = True

        if cut:
            blocks.append(_build_block(block_id, current_group))
            block_id += 1
            current_group = [msg]
        else:
            current_group.append(msg)

    blocks.append(_build_block(block_id, current_group))
    return blocks


def parse_whatsapp_file(raw_bytes: bytes) -> ParseResult:
    """
    Ponto de entrada principal: recebe bytes brutos do arquivo .txt e retorna
    um ParseResult completo com mensagens, blocos, participantes e intervalo de datas.

    Tenta decodificar como UTF-8 e cai para latin-1 (comum no Android/Windows).
    """
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        text = raw_bytes.decode("latin-1")

    messages = parse_text(text)
    blocks = group_into_blocks(messages)
    participants = sorted(set(m.sender for m in messages))

    timestamps = [m.timestamp for m in messages if m.timestamp]
    date_range = {
        "start": min(timestamps).strftime("%d/%m/%Y") if timestamps else (messages[0].date if messages else ""),
        "end": max(timestamps).strftime("%d/%m/%Y") if timestamps else (messages[-1].date if messages else ""),
    }

    return ParseResult(
        messages=messages,
        blocks=blocks,
        participants=participants,
        date_range=date_range,
    )
