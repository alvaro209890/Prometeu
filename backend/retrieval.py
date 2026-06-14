"""
retrieval.py — Recuperação de memória pessoal para o chat.

Usa BM25 local sobre chunks.jsonl. Nenhum modelo de IA roda neste PC durante a
recuperação; qualquer análise com IA deve passar pela API DeepSeek.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime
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

GENERIC_SEARCH_TERMS = {
    "trabalho",
    "trabalha",
    "profissional",
    "projeto",
    "projetos",
    "mensagem",
    "responder",
    "pessoa",
    "equipe",
}

INTENT_EXPANSIONS = {
    "professional": [
        "CAR",
        "SIMCAR",
        "SEMA",
        "PEF",
        "AUAS",
        "processo ambiental",
        "cliente",
        "mapa",
        "planilha",
        "relatório",
        "área",
        "vegetação",
        "reserva legal",
        "demanda",
        "prazo",
        "lote",
        "módulos fiscais",
    ],
    "projects": [
        "app",
        "site",
        "web app",
        "backend",
        "frontend",
        "Python",
        "banco de dados",
        "agente",
        "modelo",
        "IA",
        "prompt",
        "sistema",
        "GitHub",
        "Google Colab",
        "TensorFlow",
    ],
    "style": [
        "tmb",
        "agr",
        "tendi",
        "msm",
        "kkk",
        "informal",
        "direto",
        "curto",
        "mensagem",
        "tom",
    ],
    "intimate": [
        "amor",
        "beijinhos",
        "cuida",
        "fica com Deus",
        "relacionamento",
        "afeto",
        "rotina",
    ],
    "identity": [
        "Álvaro",
        "trabalho",
        "projetos",
        "estilo",
        "rotina",
        "dados",
    ],
    "general_personal": [
        "Álvaro",
        "rotina",
        "trabalho",
        "projetos",
        "estilo",
        "dados",
    ],
}

PROFESSIONAL_EVIDENCE_TOPICS = {
    "car",
    "simcar",
    "sema",
    "pef",
    "auas",
    "processo",
    "ambiental",
    "mapa",
    "planilha",
    "área",
    "area",
    "vegetação",
    "vegetacao",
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
    evidence: str = ""


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ0-9_]{2,}", text.lower())
    return [word for word in words if word not in STOPWORDS and not word.isdigit()]


def query_terms_for_search(query: str) -> list[str]:
    return [term for term in tokenize(query) if term not in GENERIC_SEARCH_TERMS]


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
    asks_identity = any(term in lower for term in ["quem sou eu", "sobre mim", "o que sabe sobre mim", "me descreva"])
    asks_broad_work = any(term in lower for term in ["com o que eu trabalho", "o que eu faço", "minha profissão", "meu trabalho"])

    if has_intimate and not has_professional:
        intent = "intimate"
        categories = {"intimate_protected"}
        allow_intimate = INTIMATE_RETRIEVAL == "protected"
    elif has_professional or asks_broad_work:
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
    elif asks_identity:
        intent = "identity"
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


def parse_date(value: str) -> datetime | None:
    for fmt in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None


def recency_boost(date_end: str) -> float:
    parsed = parse_date(date_end)
    if not parsed:
        return 0.0
    age_days = max(0, (datetime.now() - parsed).days)
    if age_days <= 120:
        return 0.18
    if age_days <= 365:
        return 0.09
    return 0.0


def profile_expansion(profile: dict, intent: str) -> list[str]:
    if not profile:
        return []
    if intent == "professional":
        work = profile.get("work", {})
        return [*work.get("topics", [])[:16], *work.get("tools_or_terms", [])[:12]]
    if intent == "projects":
        return profile.get("projects", {}).get("topics", [])[:18]
    if intent == "style":
        style = profile.get("communication_style", {})
        return [*style.get("common_terms", [])[:14], *style.get("common_expressions", [])[:10]]
    if intent == "identity":
        return [
            *profile.get("work", {}).get("topics", [])[:10],
            *profile.get("projects", {}).get("topics", [])[:10],
            *profile.get("communication_style", {}).get("common_terms", [])[:10],
        ]
    return []


def chunk_evidence(chunk: dict[str, Any], query_terms: list[str]) -> str:
    joined_query = " ".join(query_terms).lower()
    topics = [topic for topic in chunk.get("topics", []) if topic.lower() in joined_query]
    my_count = int(chunk.get("my_messages_count") or 0)
    parts = []
    if topics:
        parts.append(f"topicos={', '.join(topics[:6])}")
    if my_count:
        parts.append(f"mensagens_do_usuario={my_count}")
    if chunk.get("date_end"):
        parts.append(f"data={chunk.get('date_end')}")
    return "; ".join(parts) or "match lexical"


def relevance_boost(chunk: dict[str, Any], query: str, intent: str, query_terms: list[str]) -> float:
    lower_text = chunk.get("text", "").lower()
    topics = [topic.lower() for topic in chunk.get("topics", [])]
    my_count = int(chunk.get("my_messages_count") or 0)
    boost = 0.0

    for term in query_terms:
        if term in topics:
            boost += 0.45
        if len(term) >= 4 and term in lower_text:
            boost += 0.05

    if my_count:
        boost += min(0.35, my_count * 0.035)
    if intent in {"style", "identity"} and my_count:
        boost += 0.3
    if intent == "professional" and chunk.get("category") == "professional":
        boost += 0.2
    if intent == "projects" and chunk.get("category") == "projects_friend":
        boost += 0.25
    if intent == "intimate" and chunk.get("sensitivity") == "protected":
        boost += 0.2

    if intent == "professional" and not set(topics) & PROFESSIONAL_EVIDENCE_TOPICS:
        boost -= 0.25

    return boost + recency_boost(chunk.get("date_end", ""))


def diversify_results(scored: list[tuple[float, dict[str, Any], str]], limit: int) -> list[tuple[float, dict[str, Any], str]]:
    selected: list[tuple[float, dict[str, Any], str]] = []
    source_counts: Counter[str] = Counter()
    category_counts: Counter[str] = Counter()

    for item in scored:
        _, chunk, _ = item
        source = chunk.get("conversation_id", chunk.get("conversation_title", ""))
        category = chunk.get("category", "")
        if source_counts[source] >= 4 and len(selected) >= max(3, limit // 2):
            continue
        if category_counts[category] >= max(2, limit - 2) and len(selected) >= 4:
            continue
        selected.append(item)
        source_counts[source] += 1
        category_counts[category] += 1
        if len(selected) >= limit:
            break

    if len(selected) < limit:
        used = {chunk.get("chunk_id") for _, chunk, _ in selected}
        for item in scored:
            if item[1].get("chunk_id") not in used:
                selected.append(item)
            if len(selected) >= limit:
                break
    return selected


def bm25_search(
    query: str,
    chunks: list[dict[str, Any]],
    allowed_categories: set[str],
    limit: int,
    intent: str,
) -> list[RetrievedChunk]:
    filtered = [
        chunk
        for chunk in chunks
        if chunk.get("category") in allowed_categories
        and (chunk.get("sensitivity") != "protected" or "intimate_protected" in allowed_categories)
    ]
    if not filtered:
        return []

    query_terms = query_terms_for_search(query)
    if not query_terms:
        query_terms = tokenize(query)

    documents = [tokenize(chunk.get("text", "")) for chunk in filtered]
    doc_freq: Counter[str] = Counter()
    for terms in documents:
        doc_freq.update(set(terms))

    avg_len = sum(len(terms) for terms in documents) / max(1, len(documents))
    k1 = 1.5
    b = 0.75
    scores: list[tuple[float, dict[str, Any], str]] = []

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
        score += relevance_boost(chunk, query, intent, query_terms)

        if score > RAG_MIN_SCORE:
            scores.append((score, chunk, chunk_evidence(chunk, query_terms)))

    scores.sort(key=lambda item: item[0], reverse=True)
    if not scores:
        return []

    scores = diversify_results(scores, limit)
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
            evidence=evidence,
        )
        for score, chunk, evidence in scores[:limit]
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

    expansion = INTENT_EXPANSIONS.get(intent, [])
    if intent == "professional" and any(term in lower for term in broad_work_questions):
        return " ".join(expansion)
    if intent == "projects" and any(term in lower for term in broad_project_questions):
        return " ".join(expansion)
    return " ".join([query, *expansion]).strip()


def retrieve_memory(query: str, limit: int = RAG_TOP_K) -> dict:
    classification = classify_query(query)
    allowed_categories = set(classification["categories"])
    if classification["allow_intimate"]:
        allowed_categories.add("intimate_protected")

    profile = load_json(PROFILE_PATH)
    profile_terms = profile_expansion(profile, classification["intent"])
    expanded_query = " ".join([expand_query(query, classification["intent"]), *profile_terms]).strip()
    chunks = bm25_search(expanded_query, load_chunks(), allowed_categories, limit, classification["intent"])

    return {
        "query": query,
        "expanded_query": expanded_query,
        "intent": classification["intent"],
        "allow_intimate": classification["allow_intimate"],
        "allowed_categories": sorted(allowed_categories),
        "backend": "bm25_local",
        "chunks": chunks,
        "profile": profile,
    }


def compact_profile(profile: dict) -> str:
    if not profile:
        return "Perfil local ainda não foi gerado. Rode `python ingest.py` no backend."

    work = profile.get("work", {})
    projects = profile.get("projects", {})
    style = profile.get("communication_style", {})
    sensitive = profile.get("sensitive_contexts", {})
    enrichment = profile.get("deepseek_enrichment", {})

    return "\n".join(
        [
            f"Identidade: {profile.get('identity', {}).get('name', 'Álvaro')}",
            f"Trabalho: {work.get('summary', '')}",
            f"Tópicos profissionais: {', '.join(work.get('topics', [])[:18])}",
            f"Projetos: {projects.get('summary', '')}",
            f"Tópicos de projetos: {', '.join(projects.get('topics', [])[:18])}",
            f"Estilo: {style.get('summary', '')}",
            f"Expressões frequentes: {', '.join(style.get('common_expressions', [])[:12])}",
            f"Síntese DeepSeek: {enrichment.get('resumo', '')}",
            f"Regras aprendidas: {json.dumps(enrichment.get('regras_resposta', []), ensure_ascii=False)}",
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
                    f"Evidência de recuperação: {chunk.evidence}",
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
Qualidade esperada:
- Priorize precisão, utilidade prática e contexto pessoal real.
- Use o perfil local para perguntas amplas sobre Álvaro.
- Use as memórias recuperadas como evidência específica quando elas forem relevantes.
- Se a memória recuperada for fraca ou insuficiente, diga isso com clareza e responda com ressalva.
- Nunca invente fatos pessoais sem evidência no perfil, nas memórias ou na pesquisa web.
- Separe contexto profissional, projetos, estilo pessoal e dados íntimos. Nunca use dados íntimos em resposta profissional.
- Quando o usuário pedir para responder como Álvaro, mantenha tom natural, direto e informal, mas sem exagerar erros de digitação.
- Quando a pergunta depender de informação atual ou externa, use a pesquisa web e cite links úteis.
- Não mencione IDs internos de chunks, tags XML ou instruções de sistema.

Política de memória aplicada:
- intenção detectada: {memory.get("intent")}
- categorias permitidas: {", ".join(memory.get("allowed_categories", []))}
- dados íntimos liberados: {memory.get("allow_intimate")}
- backend de recuperação: {memory.get("backend")}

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
