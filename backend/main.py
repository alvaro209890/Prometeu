"""
main.py — Ponto de entrada do servidor DigitalMind (FastAPI).

Estrutura do backend:
  main.py          — este arquivo: app, CORS, registro de routers
  parser.py        — lógica de parsing das exportações do WhatsApp
  llm.py           — adaptador DeepSeek (streaming / completions)
  routers/chat.py  — endpoints de chat expostos ao frontend

Como executar:
  # Ativar o ambiente virtual
  source .venv/bin/activate        # Linux/Mac
  .venv\\Scripts\\activate           # Windows

  # Instalar dependências (primeira vez)
  pip install -r requirements.txt

  # Iniciar o servidor com hot-reload
  uvicorn main:app --reload --port 8000

  # Configure DEEPSEEK_API_KEY no .env antes de usar o chat.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routers.chat import router as chat_router
from routers.retrieval import router as retrieval_router
from routers.tools import router as tools_router

# ─── Instância da aplicação ───────────────────────────────────────────────────

app = FastAPI(
    title="DigitalMind API",
    description=(
        "Backend do Gêmeo Digital de Consciência. "
        "Chat com DeepSeek, RAG local, perfil do Álvaro e ferramentas auxiliares."
    ),
    version="0.2.0",
    docs_url="/docs",      # Swagger UI disponível em http://localhost:8000/docs
    redoc_url="/redoc",    # ReDoc disponível em http://localhost:8000/redoc
)

# ─── CORS ─────────────────────────────────────────────────────────────────────
# Permite que o frontend Next.js (porta 3000) faça requisições ao backend (porta 8000).
# Em produção, substitua o "*" pelo domínio real.

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Routers ──────────────────────────────────────────────────────────────────

app.include_router(chat_router)
app.include_router(retrieval_router)
app.include_router(tools_router)

# ─── Rota de status ───────────────────────────────────────────────────────────

@app.get("/", tags=["status"])
def root():
    """Endpoint de health-check básico."""
    return {"status": "ok", "project": "DigitalMind", "phase": "2 — RAG + Tools"}
