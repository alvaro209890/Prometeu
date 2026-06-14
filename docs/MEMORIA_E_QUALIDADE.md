# Memória e Qualidade da IA

Este projeto usa memória local e DeepSeek API. Nenhum modelo de IA roda neste PC.

## Como a memória funciona

1. `backend/ingest.py` lê os zips exportados do WhatsApp em `Dados_Whatts/`.
2. O parser remove mensagens de sistema, placeholders de mídia e caracteres invisíveis do WhatsApp.
3. As mensagens são agrupadas em chunks conversacionais com metadados:
   - conversa
   - categoria
   - sensibilidade
   - participantes
   - datas
   - contagem de mensagens do usuário
   - tópicos detectados
4. Os chunks são salvos em `backend/data/memory/chunks.jsonl`.
5. O perfil consolidado é salvo em `backend/data/profile/alvaro_profile.json`.

`backend/data/` é privado e fica fora do Git.

## Como o chat usa a memória

A cada pergunta, o backend:

1. Detecta a intenção:
   - profissional
   - projetos
   - estilo de comunicação
   - identidade/sobre mim
   - íntima
   - pessoal geral
2. Libera apenas as categorias permitidas para aquela intenção.
3. Expande a pergunta com termos do perfil e do domínio correto.
4. Busca chunks com BM25 local.
5. Reordena os resultados considerando:
   - tópicos relevantes
   - mensagens escritas pelo próprio usuário
   - categoria correta
   - recência
   - diversidade de fontes
6. Injeta no prompt:
   - perfil local
   - memórias recuperadas
   - política de privacidade aplicada
   - resultados de pesquisa web, quando usados

## Proteção de dados íntimos

A conversa íntima só é consultada quando a pergunta for claramente afetiva ou íntima. Perguntas profissionais nunca recebem chunks sensíveis.

Exemplos:

- `Me ajuda a responder alguém da equipe sobre uma demanda` usa apenas memória profissional.
- `Como eu trato meu amor?` pode usar memória íntima protegida.
- `Com o que eu trabalho?` usa memória profissional e perfil.

## Qualidade padrão

Para respostas mais precisas, o frontend inicia com:

- modelo: `deepseek-v4-pro`
- raciocínio: `Médio`

No backend, `.env.example` recomenda:

```env
DEEPSEEK_MODEL=deepseek-v4-pro
LLM_TEMPERATURE=0.35
LLM_MAX_TOKENS=4096
TRAINING_MODEL=deepseek-v4-pro
TRAINING_REASONING=medio
```

## Pesquisa web

A ferramenta web é acionada automaticamente quando a pergunta sugere informação atual ou externa, como:

- "pesquise..."
- "notícias atuais..."
- "preço..."
- "versão..."
- "lei atual..."

Também existe endpoint direto:

```text
GET /api/tools/web-search?q=<consulta>
```

## Comandos de validação

```bash
cd backend
.venv/bin/python ingest.py --dry-run
.venv/bin/python ingest.py --enhance-profile
.venv/bin/python -m py_compile *.py routers/*.py

cd ../frontend
npm run lint
npm run build
```
