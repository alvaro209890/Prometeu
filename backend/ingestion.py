"""
ingestion.py — Pipeline de ingestão das conversas WhatsApp.

Este módulo lê os zips em Dados_Whatts, limpa/parsa mensagens, cria chunks
conversacionais, gera perfil estruturado do Álvaro e grava memória local.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime
import asyncio
from pathlib import Path
import argparse
import json
import math
import re
import unicodedata
import zipfile

from parser import ConversationBlock, Message, parse_whatsapp_file
from settings import (
    CHUNKS_PATH,
    MY_NAME,
    PROFILE_PATH,
    SENDER_ALIASES,
    STATS_PATH,
    TRAINING_MODEL,
    TRAINING_REASONING,
    WHATSAPP_DATA_DIR,
)


DOMAIN_KEYWORDS = [
    "car",
    "simcar",
    "sema",
    "pef",
    "auas",
    "processo",
    "cliente",
    "demanda",
    "mapa",
    "planilha",
    "relatório",
    "relatorio",
    "prazo",
    "vegetação",
    "vegetacao",
    "reserva legal",
    "área",
    "area",
    "lote",
    "ambiental",
    "florestal",
    "site",
    "app",
    "web app",
    "backend",
    "front",
    "frontend",
    "python",
    "banco de dados",
    "dados",
    "agente",
    "modelo",
    "ia",
    "prompt",
    "google colab",
    "tensorflow",
    "rede neural",
]

STOPWORDS = {
    "a",
    "o",
    "os",
    "as",
    "um",
    "uma",
    "uns",
    "umas",
    "de",
    "do",
    "da",
    "dos",
    "das",
    "no",
    "na",
    "nos",
    "nas",
    "e",
    "ou",
    "que",
    "pra",
    "para",
    "por",
    "com",
    "sem",
    "em",
    "eu",
    "vc",
    "voce",
    "você",
    "tu",
    "ele",
    "ela",
    "eles",
    "elas",
    "meu",
    "minha",
    "meus",
    "minhas",
    "seu",
    "sua",
    "seus",
    "suas",
    "bom",
    "boa",
    "dia",
    "tarde",
    "noite",
    "sim",
    "nao",
    "não",
    "ta",
    "tá",
    "to",
    "tô",
    "ne",
    "né",
    "aqui",
    "ai",
    "aí",
    "ali",
    "isso",
    "esse",
    "essa",
    "esses",
    "essas",
    "aquele",
    "aquela",
    "pq",
    "porque",
    "quando",
    "como",
    "onde",
    "qual",
    "quais",
    "mais",
    "menos",
    "muito",
    "muita",
    "muitos",
    "muitas",
    "ja",
    "já",
    "so",
    "só",
}


@dataclass
class ConversationSpec:
    source_file: str
    conversation_id: str
    conversation_title: str
    category: str
    sensitivity: str
    priority: str


@dataclass
class MessageRecord:
    source_file: str
    conversation_id: str
    conversation_title: str
    category: str
    sensitivity: str
    sender: str
    is_me: bool
    date: str
    time: str
    timestamp: str | None
    content: str


@dataclass
class MemoryChunk:
    chunk_id: str
    conversation_id: str
    conversation_title: str
    source_file: str
    category: str
    sensitivity: str
    date_start: str
    date_end: str
    participants: list[str]
    my_messages_count: int
    other_messages_count: int
    topics: list[str]
    text: str


def slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", ascii_value).strip("_").lower()
    return slug or "conversation"


def conversation_spec(zip_path: Path) -> ConversationSpec:
    name = zip_path.name
    lower = name.lower()
    if "meu amor" in lower:
        return ConversationSpec(name, "meu_amor", "Meu Amor", "intimate_protected", "protected", "protected")
    if "willy" in lower:
        return ConversationSpec(name, "willy", "Willy", "projects_friend", "normal", "high")
    if "administrativo" in lower:
        return ConversationSpec(name, "administrativo_alvaro_bruno", "Administrativo Álvaro e Bruno", "professional", "normal", "high")
    if "coordena" in lower:
        return ConversationSpec(name, "coordenacao_demandas", "Coordenação de Demandas - Planejamento", "professional", "normal", "high")
    title = zip_path.stem.replace("WhatsApp Chat - ", "")
    return ConversationSpec(name, slugify(title), title, "personal", "normal", "medium")


def iter_zip_files(data_dir: Path = WHATSAPP_DATA_DIR, source: str | None = None) -> list[Path]:
    files = sorted(data_dir.glob("*.zip"))
    if source:
        source_lower = source.lower()
        files = [
            path
            for path in files
            if source_lower in path.name.lower()
            or source_lower in conversation_spec(path).conversation_id.lower()
            or source_lower in conversation_spec(path).category.lower()
        ]
    return files


def read_chat_from_zip(zip_path: Path) -> bytes:
    with zipfile.ZipFile(zip_path) as archive:
        txt_names = [name for name in archive.namelist() if name.endswith(".txt")]
        if not txt_names:
            raise FileNotFoundError(f"Nenhum .txt encontrado em {zip_path.name}")
        preferred = "_chat.txt" if "_chat.txt" in txt_names else txt_names[0]
        return archive.read(preferred)


def message_to_record(spec: ConversationSpec, message: Message) -> MessageRecord:
    timestamp = message.timestamp.isoformat() if message.timestamp else None
    sender = message.sender.strip()
    return MessageRecord(
        source_file=spec.source_file,
        conversation_id=spec.conversation_id,
        conversation_title=spec.conversation_title,
        category=spec.category,
        sensitivity=spec.sensitivity,
        sender=sender,
        is_me=sender in SENDER_ALIASES,
        date=message.date,
        time=message.time,
        timestamp=timestamp,
        content=message.content.strip(),
    )


def load_conversations(source: str | None = None) -> tuple[list[MessageRecord], dict[str, dict], list[tuple[ConversationSpec, list[ConversationBlock]]]]:
    records: list[MessageRecord] = []
    stats: dict[str, dict] = {}
    block_sets: list[tuple[ConversationSpec, list[ConversationBlock]]] = []

    for zip_path in iter_zip_files(source=source):
        spec = conversation_spec(zip_path)
        result = parse_whatsapp_file(read_chat_from_zip(zip_path))
        block_sets.append((spec, result.blocks))
        conversation_records = [message_to_record(spec, msg) for msg in result.messages]
        records.extend(conversation_records)

        sender_counts = Counter(record.sender for record in conversation_records)
        stats[spec.conversation_id] = {
            "source_file": spec.source_file,
            "conversation_title": spec.conversation_title,
            "category": spec.category,
            "sensitivity": spec.sensitivity,
            "messages": len(conversation_records),
            "my_messages": sum(1 for record in conversation_records if record.is_me),
            "participants": sorted(sender_counts),
            "sender_counts": dict(sender_counts.most_common()),
            "date_start": result.date_range.get("start", ""),
            "date_end": result.date_range.get("end", ""),
            "blocks": result.total_blocks,
        }

    return records, stats, block_sets


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ0-9_]{2,}", text.lower())
    return [word for word in words if word not in STOPWORDS and not word.isdigit()]


def detect_topics(text: str) -> list[str]:
    lower = text.lower()
    found = []
    for keyword in DOMAIN_KEYWORDS:
        if keyword in lower:
            found.append(keyword)
    return sorted(set(found))


def chunk_text(spec: ConversationSpec, messages: list[Message], block_id: int, part: int) -> MemoryChunk | None:
    lines = []
    participants = []
    my_count = 0

    for message in messages:
        sender = message.sender.strip()
        participants.append(sender)
        if sender in SENDER_ALIASES:
            my_count += 1
        lines.append(f"[{message.date} {message.time}] {sender}: {message.content.strip()}")

    text = "\n".join(line for line in lines if line.strip()).strip()
    if len(text) < 25:
        return None

    topics = detect_topics(text)
    return MemoryChunk(
        chunk_id=f"{spec.conversation_id}:{block_id}:{part}",
        conversation_id=spec.conversation_id,
        conversation_title=spec.conversation_title,
        source_file=spec.source_file,
        category=spec.category,
        sensitivity=spec.sensitivity,
        date_start=messages[0].date,
        date_end=messages[-1].date,
        participants=sorted(set(participants)),
        my_messages_count=my_count,
        other_messages_count=len(messages) - my_count,
        topics=topics,
        text=text,
    )


def build_chunks(block_sets: list[tuple[ConversationSpec, list[ConversationBlock]]], max_messages: int = 30, overlap: int = 2) -> list[MemoryChunk]:
    chunks: list[MemoryChunk] = []
    for spec, blocks in block_sets:
        for block in blocks:
            messages = block.messages
            if not messages:
                continue
            if len(messages) <= max_messages:
                chunk = chunk_text(spec, messages, block.block_id, 1)
                if chunk:
                    chunks.append(chunk)
                continue

            start = 0
            part = 1
            step = max(1, max_messages - overlap)
            while start < len(messages):
                selected = messages[start : start + max_messages]
                chunk = chunk_text(spec, selected, block.block_id, part)
                if chunk:
                    chunks.append(chunk)
                start += step
                part += 1
    return chunks


def top_terms(records: list[MessageRecord], limit: int = 30) -> list[str]:
    counter: Counter[str] = Counter()
    for record in records:
        counter.update(tokenize(record.content))
    return [term for term, _ in counter.most_common(limit)]


def top_phrases(records: list[MessageRecord], limit: int = 20) -> list[str]:
    counter: Counter[str] = Counter()
    for record in records:
        tokens = tokenize(record.content)
        for index in range(len(tokens) - 1):
            first, second = tokens[index], tokens[index + 1]
            if first == second:
                continue
            counter[f"{first} {second}"] += 1
    return [phrase for phrase, count in counter.most_common(limit) if count >= 3]


def percentile(values: list[int], p: float) -> float:
    if not values:
        return 0
    values = sorted(values)
    index = min(len(values) - 1, max(0, math.ceil((p / 100) * len(values)) - 1))
    return values[index]


def build_profile(records: list[MessageRecord], stats: dict[str, dict]) -> dict:
    my_records = [record for record in records if record.is_me]
    professional = [record for record in my_records if record.category == "professional"]
    projects = [record for record in my_records if record.category == "projects_friend"]
    intimate = [record for record in my_records if record.category == "intimate_protected"]

    lengths = [len(record.content) for record in my_records]
    hours = Counter(record.time[:2] for record in my_records if record.time)
    topics_by_category: dict[str, Counter[str]] = defaultdict(Counter)
    people_by_category: dict[str, Counter[str]] = defaultdict(Counter)

    for record in records:
        for topic in detect_topics(record.content):
            topics_by_category[record.category][topic] += 1
        if not record.is_me:
            people_by_category[record.category][record.sender] += 1

    return {
        "identity": {
            "name": MY_NAME,
            "aliases": SENDER_ALIASES,
        },
        "source_stats": stats,
        "work": {
            "summary": "Álvaro aparece nos dados trabalhando com demandas ambientais, CAR/SIMCAR, SEMA, processos, análise de áreas, mapas, clientes, prazos, PEF e AUAS.",
            "topics": [topic for topic, _ in topics_by_category["professional"].most_common(30)],
            "tools_or_terms": [
                "CAR",
                "SIMCAR",
                "SEMA",
                "PEF",
                "AUAS",
                "mapas",
                "planilhas",
                "relatórios",
                "vegetação nativa",
                "reserva legal",
            ],
            "people": [person for person, _ in people_by_category["professional"].most_common(20)],
        },
        "projects": {
            "summary": "Na conversa de projetos, os dados mostram conversas recorrentes sobre tecnologia, apps, sites, backend, frontend, Python, dados, agentes, modelos e IA.",
            "topics": [topic for topic, _ in topics_by_category["projects_friend"].most_common(30)],
            "people": [person for person, _ in people_by_category["projects_friend"].most_common(20)],
        },
        "communication_style": {
            "summary": "Álvaro escreve em português informal, direto e geralmente curto. O tom muda conforme o contexto: mais técnico no trabalho, mais livre com projetos e afetivo em contexto íntimo.",
            "message_count": len(my_records),
            "average_message_length": round(sum(lengths) / len(lengths), 1) if lengths else 0,
            "median_message_length": percentile(lengths, 50),
            "common_terms": top_terms(my_records, 40),
            "common_expressions": top_phrases(my_records, 25),
            "tone_by_context": {
                "professional": "objetivo, técnico, com pedidos de validação e dúvidas práticas",
                "projects_friend": "informal, exploratório, com foco em construir sistemas e ideias",
                "intimate_protected": "afetivo e pessoal; usar somente quando o assunto for claramente íntimo",
            },
        },
        "routine_observations": [
            f"Horários com mais mensagens do Álvaro: {', '.join(hour for hour, _ in hours.most_common(8))}.",
            f"Mensagens profissionais do Álvaro analisadas: {len(professional)}.",
            f"Mensagens de projetos analisadas: {len(projects)}.",
            f"Mensagens íntimas protegidas analisadas: {len(intimate)}.",
        ],
        "sensitive_contexts": {
            "intimate": {
                "enabled": True,
                "retrieval_policy": "protected",
                "rule": "Não consultar nem citar em respostas profissionais ou genéricas.",
            }
        },
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def select_training_samples(records: list[MessageRecord], per_category: int = 35) -> dict[str, list[str]]:
    grouped: dict[str, list[MessageRecord]] = defaultdict(list)
    for record in records:
        if record.is_me and record.content:
            grouped[record.category].append(record)

    samples: dict[str, list[str]] = {}
    for category, category_records in grouped.items():
        if len(category_records) <= per_category:
            selected = category_records
        else:
            step = max(1, len(category_records) // per_category)
            selected = category_records[::step][:per_category]
        samples[category] = [
            f"[{record.date} {record.time}] {record.content[:280]}"
            for record in selected
        ]
    return samples


def parse_json_from_model(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text, flags=re.IGNORECASE).strip()
        text = re.sub(r"```$", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                return {"raw_response": text}
    return {"raw_response": text}


async def enhance_profile_with_deepseek(profile: dict, records: list[MessageRecord]) -> dict:
    from llm import complete_chat

    samples = select_training_samples(records)
    compact_profile = {
        "identity": profile.get("identity", {}),
        "work": profile.get("work", {}),
        "projects": profile.get("projects", {}),
        "communication_style": profile.get("communication_style", {}),
        "routine_observations": profile.get("routine_observations", []),
        "sensitive_contexts": profile.get("sensitive_contexts", {}),
    }

    prompt = {
        "perfil_deterministico": compact_profile,
        "amostras_mensagens_alvaro": samples,
    }
    response = await complete_chat(
        messages=[
            {
                "role": "user",
                "content": (
                    "Analise este perfil e estas amostras de mensagens do Álvaro. "
                    "Retorne APENAS JSON válido, curto e em português, sem markdown. "
                    "Use exatamente as chaves: resumo, trabalho, projetos, estilo, regras_resposta, limites_sensiveis. "
                    "Cada valor deve ser string curta ou array curto. "
                    "Não invente fatos não sustentados pelas amostras. "
                    "Não transcreva conversas íntimas; resuma apenas padrões."
                    f"\n\n{json.dumps(prompt, ensure_ascii=False)}"
                ),
            }
        ],
        system_prompt=(
            "Você é um analista de memória pessoal. Seu trabalho é sintetizar "
            "dados exportados pelo próprio usuário para melhorar um assistente pessoal."
        ),
        model=TRAINING_MODEL,
        reasoning=TRAINING_REASONING,
    )
    profile["deepseek_enrichment"] = parse_json_from_model(response)
    profile["deepseek_enrichment"]["model"] = TRAINING_MODEL
    profile["deepseek_enrichment"]["reasoning"] = TRAINING_REASONING
    profile["deepseek_enrichment"]["generated_at"] = datetime.now().isoformat(timespec="seconds")
    return profile


def run_ingestion(source: str | None = None, dry_run: bool = False, enhance_profile: bool = False) -> dict:
    records, stats, block_sets = load_conversations(source=source)
    chunks = build_chunks(block_sets)
    profile = build_profile(records, stats)

    summary = {
        "messages": len(records),
        "my_messages": sum(1 for record in records if record.is_me),
        "chunks": len(chunks),
        "conversations": stats,
        "profile_path": str(PROFILE_PATH),
        "chunks_path": str(CHUNKS_PATH),
    }

    if dry_run:
        return summary

    if enhance_profile:
        profile = asyncio.run(enhance_profile_with_deepseek(profile, records))
        summary["deepseek_enrichment"] = {
            "enabled": True,
            "model": TRAINING_MODEL,
            "reasoning": TRAINING_REASONING,
        }
    else:
        summary["deepseek_enrichment"] = {"enabled": False}

    write_jsonl(CHUNKS_PATH, [asdict(chunk) for chunk in chunks])
    write_json(PROFILE_PATH, profile)
    write_json(STATS_PATH, summary)
    summary["index_backend"] = "bm25_local"
    write_json(STATS_PATH, summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingere exports do WhatsApp para a memória local do DigitalMind.")
    parser.add_argument("--source", help="Filtra por conversa/categoria, ex: willy, professional, meu_amor")
    parser.add_argument("--dry-run", action="store_true", help="Mostra estatísticas sem gravar memória")
    parser.add_argument(
        "--enhance-profile",
        action="store_true",
        help="Usa DeepSeek API para enriquecer o perfil gerado. Não roda modelo local.",
    )
    args = parser.parse_args()

    summary = run_ingestion(source=args.source, dry_run=args.dry_run, enhance_profile=args.enhance_profile)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
