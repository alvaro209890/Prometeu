# DigitalMind — Backend

Servidor FastAPI responsável pelo chat com DeepSeek, memória local dos exports
WhatsApp, perfil pessoal do Álvaro e ferramenta de pesquisa web.

## Estrutura de arquivos

```
backend/
├── main.py           # App FastAPI, CORS, registro de routers
├── llm.py            # Adaptador DeepSeek (streaming e completions)
├── parser.py         # Parser de exportações .txt do WhatsApp
├── ingest.py         # CLI de ingestão da memória local
├── ingestion.py      # Pipeline de chunks, perfil e treinamento via DeepSeek
├── retrieval.py      # Recuperação BM25 local, sem modelo rodando no PC
├── web_search.py     # Ferramenta de pesquisa web
├── routers/
│   └── chat.py       # Endpoints: GET /api/chat/health, POST /api/chat
├── .env.example      # Variáveis de ambiente (copiar para .env)
└── requirements.txt  # Dependências Python
```

## Endpoints

| Método | Rota               | Descrição                                    |
|--------|--------------------|----------------------------------------------|
| GET    | `/`                | Health-check básico                          |
| GET    | `/api/chat/health` | Verifica conexão com DeepSeek e modelo       |
| POST   | `/api/chat`        | Envia histórico, recebe resposta em SSE      |
| GET    | `/api/retrieval/test?q=...` | Diagnostica a memória recuperada |
| GET    | `/api/retrieval/profile` | Mostra o perfil local gerado |
| GET    | `/api/tools/web-search?q=...` | Executa pesquisa web |

## Variáveis de ambiente (`.env`)

| Variável         | Padrão                    | Descrição                          |
|------------------|---------------------------|------------------------------------|
| DEEPSEEK_API_KEY | (obrigatório)             | Chave da API DeepSeek              |
| DEEPSEEK_MODEL   | `deepseek-v4-pro`         | Modelo padrão do chat de alta qualidade |
| LLM_TEMPERATURE  | `0.35`                    | Temperatura (0=preciso, 1=criativo)|
| LLM_MAX_TOKENS   | `4096`                    | Máximo de tokens na resposta       |
| SYSTEM_PROMPT    | (assistente genérico)     | Personalidade base da IA           |
| MY_NAME          | `Álvaro`                  | Identidade principal nas conversas |
| SENDER_ALIASES   | `Álvaro,Você`             | Remetentes tratados como o usuário |
| RAG_ENABLED      | `true`                    | Ativa memória local no chat        |
| TRAINING_MODEL   | `deepseek-v4-pro`         | Modelo usado para enriquecer perfil |
| TRAINING_REASONING | `medio`                 | Convertido para nível aceito pela API |
| WEB_SEARCH_ENABLED | `true`                  | Ativa pesquisa web automática      |

## Ingestão e perfil

O projeto não roda modelos de IA neste PC para criar embeddings. A memória local
é indexada com BM25 lexical, reranking por evidência e o enriquecimento opcional
do perfil usa DeepSeek API.

```bash
cd backend

# Apenas estatísticas, sem gravar dados
.venv/bin/python ingest.py --dry-run

# Gera chunks e perfil determinístico em backend/data/
.venv/bin/python ingest.py

# Gera chunks e enriquece o perfil via DeepSeek v4 Pro
.venv/bin/python ingest.py --enhance-profile
```

`backend/data/` contém dados pessoais e não deve ser commitado.

## Uso de memória no chat

Antes de chamar DeepSeek, o backend:

- classifica a intenção da pergunta;
- libera apenas categorias compatíveis com essa intenção;
- bloqueia contexto íntimo em perguntas profissionais;
- expande a consulta com tópicos do perfil local;
- ranqueia chunks por BM25, tópicos, autoria, recência e diversidade;
- injeta perfil, memórias e política aplicada no system prompt.

## Como o streaming funciona

O endpoint `POST /api/chat` usa **Server-Sent Events (SSE)**. Antes de chamar
DeepSeek, o backend recupera memória local relevante e, quando a pergunta exige
informação atual/externa, aciona a ferramenta web.

```
POST /api/chat
Content-Type: application/json

{
  "messages": [
    {"role": "user", "content": "Olá!"}
  ]
}

--- Resposta (stream) ---
data: Olá

data: ! Como

data: posso ajudar

data: ?

data: [DONE]
```

O frontend lê cada evento `data:` e concatena os tokens na tela em tempo real.
