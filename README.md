# DigitalMind — Gêmeo Digital de Consciência

Projeto para criar um assistente pessoal extremamente contextualizado para
Álvaro, usando exports do WhatsApp, memória local, perfil estruturado, DeepSeek
API e uma ferramenta de pesquisa web.

## Estrutura do repositório

```
Prometeu/
├── backend/          # Servidor FastAPI (Python) — porta 8000
├── frontend/         # Interface Next.js (TypeScript) — porta 3000
└── Dados_Whatts/     # Exportações .zip do WhatsApp (não comitar dados pessoais)
```

---

## Estado atual

**O que está implementado:**
- Backend FastAPI com endpoint de chat em streaming (SSE)
- Parser de exportações .txt do WhatsApp com limpeza de mídia/sistema
- Ingestão de zips do WhatsApp para memória local em `backend/data/`
- RAG local via BM25, sem rodar modelo de IA neste PC
- Perfil do Álvaro com enriquecimento opcional via DeepSeek API
- Uso de memória com classificação de intenção, reranking por evidência, recência, autoria e proteção de dados íntimos
- Ferramenta web automática para perguntas que exigem informação atual
- Frontend com interface de chat dark mode
- Integração com DeepSeek API para geração das respostas

---

## Como rodar

### Pré-requisitos

| Ferramenta | Versão mínima | Instalação |
|------------|--------------|------------|
| Python     | 3.12+        | python.org |
| Node.js    | 20+          | nodejs.org ou `nvm use 22` |
| Conta DeepSeek | API key | platform.deepseek.com |

### 1. Backend

```bash
cd backend

# Criar ambiente virtual (primeira vez)
python3 -m venv .venv
source .venv/bin/activate        # Linux/Mac
# ou: .venv\Scripts\activate     # Windows

# Instalar dependências
pip install -r requirements.txt

# Configurar variáveis de ambiente
cp .env.example .env
# Edite .env com DEEPSEEK_API_KEY e demais ajustes

# Gerar memória local dos exports WhatsApp
python ingest.py --dry-run
python ingest.py --enhance-profile

# Iniciar servidor
uvicorn main:app --reload --port 8000
```

### 2. DeepSeek

O chat usa DeepSeek API. Nenhum modelo de IA precisa rodar neste PC.

### 3. Frontend

```bash
cd frontend

# Instalar dependências (primeira vez)
npm install

# Iniciar servidor de desenvolvimento
npm run dev
```

Acesse: **http://localhost:3000**

---

## Ingestão de dados WhatsApp

Os arquivos `.zip` do WhatsApp ficam em `Dados_Whatts/` e são lidos
diretamente pelo CLI:

```bash
cd backend
.venv/bin/python ingest.py --dry-run
.venv/bin/python ingest.py --enhance-profile
```

`Dados_Whatts/`, `.env` e `backend/data/` são dados privados e ficam no
`.gitignore`.

---

## Memória, qualidade e segurança

Veja [docs/MEMORIA_E_QUALIDADE.md](docs/MEMORIA_E_QUALIDADE.md) para entender:

- como a memória é criada;
- como o chat decide quais memórias usar;
- como o contexto íntimo é protegido;
- como a pesquisa web é acionada;
- quais comandos validam o projeto.

---

## Documentação da API

Com o backend rodando, acesse:
- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc
