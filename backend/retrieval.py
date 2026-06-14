"""
retrieval.py — Recuperação de memória pessoal para o chat.

Usa BM25 local sobre chunks.jsonl. Nenhum modelo de IA roda neste PC durante a
recuperação; qualquer análise com IA deve passar pela API DeepSeek.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
import json
import math
import re
from typing import Any

from settings import (
    CHUNKS_PATH,
    INTIMATE_RETRIEVAL,
    PROFILE_PATH,
    RAG_MIN_SCORE,
    RAG_TOP_K,
)


PROFESSIONAL_TERMS = {
    "trabalho",
    "profissional",
    "demanda",
    "pamera",
    "cris",
    "ellen",
    "emanuelle",
    "bruno",
    "car",
    "simcar",
    "sema",
    "pef",
    "auas",
    "processo",
    "cliente",
    "mapa",
    "planilha",
    "relatorio",
    "relatório",
    "area",
    "área",
    "ambiental",
    "vegetacao",
    "vegetação",
}

PROJECT_TERMS = {
    "willy",
    "projeto",
    "projetos",
    "app",
    "site",
    "backend",
    "front",
    "frontend",
    "python",
    "dados",
    "ia",
    "agente",
    "modelo",
    "prompt",
    "banco",
    "sistema",
    "web",
}

INTIMATE_TERMS = {
    "amor",
    "namorada",
    "relacionamento",
    "beijo",
    "beijinhos",
    "afeto",
    "carinho",
    "meu amor",
    "vida",
    "princesa",
    "íntimo",
    "intimo",
}

STYLE_TERMS = {"escrevo", "escrever", "escrevendo", "estilo", "falo", "respondo", "mensagem", "tom", "jeito"}

STOPWORDS = {
    "a",
    "o",
    "os",
    "as",
    "de",
    "do",
    "da",
    "dos",
    "das",
    "e",
    "ou",
    "que",
    "pra",
    "para",
    "por",
    "com",
    "em",
    "eu",
    "me",
    "mim",
    "minha",
    "meu",
    "como",
    "qual",
    "quais",
    "sobre",
    "um",
    "uma",
    "no",
    "na",
    "nos",
    "nas",
}


@dataclass
class RetrievedChunk:
    chunk_id: str
    score: float
    source: str
    category: str
    sensitivity: str
    date_start: str
    date_end: str
    topics: list[str]
    text: str


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ0-9_]{2,}", text.lower())
    return [word for word in words if word not in STOPWORDS and not word.isdigit()]


def load_json(path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def load_chunks() -> list[dict[str, Any]]:
    if not CHUNKS_PATH.exists():
        return []
    chunks: list[dict[str, Any]] = []
    with CHUNKS_PATH.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                chunks.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return chunks


def classify_query(query: str) -> dict:
    lower = query.lower()
    tokens = set(tokenize(query))
    has_professional = bool(tokens & PROFESSIONAL_TERMS) or any(term in lower for term in PROFESSIONAL_TERMS if " " in term)
    has_project = bool(tokens & PROJECT_TERMS)
    has_intimate = bool(tokens & INTIMATE_TERMS) or any(term in lower for term in INTIMATE_TERMS if " " in term)
    asks_style = bool(tokens & STYLE_TERMS)

    if has_intimate and not has_professional:
        intent = "intimate"
        categories = {"intimate_protected"}
        allow_intimate = INTIMATE_RETRIEVAL == "protected"
    elif has_professional:
        intent = "professional"
        categories = {"professional"}
        allow_intimate = False
    elif has_project:
        intent = "projects"
        categories = {"projects_friend", "professional"}
        allow_intimate = False
    elif asks_style:
        intent = "style"
        categories = {"professional", "projects_friend", "personal"}
        allow_intimate = False
    else:
        intent = "general_personal"
        categories = {"professional", "projects_friend", "personal"}
        allow_intimate = False

    return {
        "intent": intent,
        "categories": categories,
        "allow_intimate": allow_intimate,
    }


def bm25_search(query: str, chunks: list[dict[str, Any]], allowed_categories: set[str], limit: int) -> list[RetrievedChunk]:
    filtered = [
        chunk
        for chunk in chunks
        if chunk.get("category") in allowed_categories
        and (chunk.get("sensitivity") != "protected" or "intimate_protected" in allowed_categories)
    ]
    if not filtered:
        return []

    query_terms = tokenize(query)
    if not query_terms:
        return []

    documents = [tokenize(chunk.get("text", "")) for chunk in filtered]
    doc_freq: Counter[str] = Counter()
    for terms in documents:
        doc_freq.update(set(terms))

    avg_len = sum(len(terms) for terms in documents) / max(1, len(documents))
    k1 = 1.5
    b = 0.75
    scores: list[tuple[float, dict[str, Any]]] = []

    for chunk, terms in zip(filtered, documents):
        term_counts = Counter(terms)
        doc_len = len(terms) or 1
        score = 0.0
        for term in query_terms:
            if term not in term_counts:
                continue
            idf = math.log(1 + (len(documents) - doc_freq[term] + 0.5) / (doc_freq[term] + 0.5))
            freq = term_counts[term]
            denom = freq + k1 * (1 - b + b * doc_len / avg_len)
            score += idf * ((freq * (k1 + 1)) / denom)

        for topic in chunk.get("topics", []):
            if topic.lower() in query.lower():
                score += 1.25

        if score > RAG_MIN_SCORE:
            scores.append((score, chunk))

    scores.sort(key=lambda item: item[0], reverse=True)
    if not scores:
        return []

    best = scores[0][0] or 1.0
    return [
        RetrievedChunk(
            chunk_id=chunk.get("chunk_id", ""),
            score=round(score / best, 4),
            source=chunk.get("conversation_title", chunk.get("source_file", "")),
            category=chunk.get("category", ""),
            sensitivity=chunk.get("sensitivity", ""),
            date_start=chunk.get("date_start", ""),
            date_end=chunk.get("date_end", ""),
            topics=chunk.get("topics", []),
            text=chunk.get("text", ""),
        )
        for score, chunk in scores[:limit]
    ]


def expand_query(query: str, intent: str) -> str:
    lower = query.lower()
    broad_work_questions = [
        "com o que eu trabalho",
        "o que eu faço",
        "minha profissão",
        "meu trabalho",
        "trabalho com",
    ]
    broad_project_questions = [
        "projetos",
        "mexo com willy",
        "faço com willy",
        "tecnologia",
    ]

    if intent == "professional" and any(term in lower for term in broad_work_questions):
        return (
            f"{query} CAR SIMCAR SEMA PEF AUAS processo ambiental cliente mapa "
            "planilha relatório área vegetação reserva legal demanda prazo"
        )
    if intent == "projects" and any(term in lower for term in broad_project_questions):
        return (
            f"{query} app site web backend front frontend Python banco de dados "
            "agente modelo IA prompt sistema Google Colab TensorFlow"
        )
    if intent == "style":
        return f"{query} tmb agr tendi msm kkk informal direto mensagem responder"
    return query


def retrieve_memory(query: str, limit: int = RAG_TOP_K) -> dict:
    classification = classify_query(query)
    allowed_categories = set(classification["categories"])
    if classification["allow_intimate"]:
        allowed_categories.add("intimate_protected")

    expanded_query = expand_query(query, classification["intent"])
    chunks = bm25_search(expanded_query, load_chunks(), allowed_categories, limit)

    return {
        "query": query,
        "expanded_query": expanded_query,
        "intent": classification["intent"],
        "allow_intimate": classification["allow_intimate"],
        "allowed_categories": sorted(allowed_categories),
        "backend": "bm25_local",
        "chunks": chunks,
        "profile": load_json(PROFILE_PATH),
    }


def compact_profile(profile: dict) -> str:
    if not profile:
        return "Perfil local ainda não foi gerado. Rode `python ingest.py` no backend."

    work = profile.get("work", {})
    projects = profile.get("projects", {})
    style = profile.get("communication_style", {})
    sensitive = profile.get("sensitive_contexts", {})

    return "\n".join(
        [
            f"Identidade: {profile.get('identity', {}).get('name', 'Álvaro')}",
            f"Trabalho: {work.get('summary', '')}",
            f"Tópicos profissionais: {', '.join(work.get('topics', [])[:18])}",
            f"Projetos: {projects.get('summary', '')}",
            f"Tópicos de projetos: {', '.join(projects.get('topics', [])[:18])}",
            f"Estilo: {style.get('summary', '')}",
            f"Expressões frequentes: {', '.join(style.get('common_expressions', [])[:12])}",
            f"Contextos sensíveis: {json.dumps(sensitive, ensure_ascii=False)}",
        ]
    )


def format_chunks(chunks: list[RetrievedChunk], max_chars: int = 900) -> str:
    if not chunks:
        return "Nenhum trecho relevante foi encontrado na memória local."

    parts = []
    for index, chunk in enumerate(chunks, start=1):
        text = chunk.text
        if len(text) > max_chars:
            text = text[: max_chars - 3].rstrip() + "..."
        topics = ", ".join(chunk.topics[:10]) if chunk.topics else "sem tópicos"
        parts.append(
            "\n".join(
                [
                    f"[Memória {index}] fonte={chunk.source}; categoria={chunk.category}; sensibilidade={chunk.sensitivity}; datas={chunk.date_start}-{chunk.date_end}; score={chunk.score}; tópicos={topics}",
                    text,
                ]
            )
        )
    return "\n\n".join(parts)


def build_augmented_prompt(base_prompt: str, query: str, memory: dict, web_context: str = "") -> str:
    profile_text = compact_profile(memory.get("profile", {}))
    chunks_text = format_chunks(memory.get("chunks", []))
    web_section = web_context.strip() or "Nenhuma pesquisa web foi usada nesta resposta."

    return f"""{base_prompt}

Você é o DigitalMind do Álvaro: um assistente pessoal extremamente contextualizado.
Use a memória local somente quando ela for relevante para a pergunta. Não invente fatos pessoais sem evidência.
Separe contexto profissional, projetos, estilo pessoal e dados íntimos. Nunca use dados íntimos em resposta profissional.
Quando o usuário pedir para responder como Álvaro, mantenha um tom natural, direto e informal, sem exagerar erros de digitação.
Quando a pergunta depender de informação atual ou externa, use o contexto de pesquisa web abaixo e cite links quando úteis.

<perfil_local>
{profile_text}
</perfil_local>

<memoria_recuperada pergunta="{query}">
{chunks_text}
</memoria_recuperada>

<pesquisa_web>
{web_section}
</pesquisa_web>
"""


def diagnostic(query: str) -> dict:
    memory = retrieve_memory(query)
    return {
        "query": query,
        "expanded_query": memory.get("expanded_query", query),
        "intent": memory["intent"],
        "allow_intimate": memory["allow_intimate"],
        "allowed_categories": memory["allowed_categories"],
        "backend": memory["backend"],
        "profile_loaded": bool(memory["profile"]),
        "chunks": [chunk.__dict__ for chunk in memory["chunks"]],
    }
