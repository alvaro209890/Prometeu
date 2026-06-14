"""
settings.py — Configuração central do backend DigitalMind.

Mantém caminhos, flags de RAG, identidade do usuário e opções da ferramenta web
em um único lugar. Variáveis sensíveis continuam no .env local.
"""

from pathlib import Path
import os

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
DATA_DIR = BASE_DIR / "data"
MEMORY_DIR = DATA_DIR / "memory"
PROFILE_DIR = DATA_DIR / "profile"
CHROMA_DIR = DATA_DIR / "chroma"

WHATSAPP_DATA_DIR = Path(
    os.getenv("WHATSAPP_DATA_DIR", str(PROJECT_DIR / "Dados_Whatts"))
).expanduser()

MY_NAME = os.getenv("MY_NAME", "Álvaro")
SENDER_ALIASES = [
    alias.strip()
    for alias in os.getenv("SENDER_ALIASES", f"{MY_NAME},Você").split(",")
    if alias.strip()
]

RAG_ENABLED = os.getenv("RAG_ENABLED", "true").lower() in {"1", "true", "yes", "on"}
RAG_TOP_K = int(os.getenv("RAG_TOP_K", "8"))
RAG_MIN_SCORE = float(os.getenv("RAG_MIN_SCORE", "0.0"))
INTIMATE_RETRIEVAL = os.getenv("INTIMATE_RETRIEVAL", "protected")

TRAINING_MODEL = os.getenv("TRAINING_MODEL", "deepseek-v4-pro")
# A API atual deste projeto aceita low/high/max. Usamos high como raciocínio
# intermediário forte para treinamento, sem chegar em max.
TRAINING_REASONING_REQUESTED = os.getenv("TRAINING_REASONING", "medio").lower()
TRAINING_REASONING = {
    "medio": "high",
    "médio": "high",
    "medium": "high",
}.get(TRAINING_REASONING_REQUESTED, TRAINING_REASONING_REQUESTED)

WEB_SEARCH_ENABLED = os.getenv("WEB_SEARCH_ENABLED", "true").lower() in {
    "1",
    "true",
    "yes",
    "on",
}
WEB_SEARCH_MAX_RESULTS = int(os.getenv("WEB_SEARCH_MAX_RESULTS", "5"))
WEB_SEARCH_TIMEOUT = float(os.getenv("WEB_SEARCH_TIMEOUT", "12"))

CHUNKS_PATH = MEMORY_DIR / "chunks.jsonl"
STATS_PATH = MEMORY_DIR / "stats.json"
PROFILE_PATH = PROFILE_DIR / "alvaro_profile.json"
