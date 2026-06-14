# Plano de Treinamento — DigitalMind do Álvaro

## Objetivo

O DigitalMind deve ser um bot extremamente personalizado para Álvaro: um assistente que entende quem ele é, como escreve, com o que trabalha, quais projetos toca, quais pessoas aparecem no dia a dia e quais assuntos fazem parte da rotina dele.

Este plano não é um fine-tuning do modelo base. A estratégia correta para este projeto é:

- **RAG** para buscar trechos relevantes das conversas exportadas do WhatsApp.
- **Perfil pessoal estruturado** para manter uma visão consolidada sobre Álvaro.
- **Separação por sensibilidade** para impedir que dados íntimos apareçam em contexto profissional.
- **DeepSeek como gerador de resposta e enriquecimento de perfil**, conforme o backend atual.
- **BM25 local para recuperação**, sem rodar modelos de IA neste PC.

Importante: o backend atual usa DeepSeek (`DEEPSEEK_API_KEY`, `DEEPSEEK_MODEL`) e não Ollama. Portanto, não é correto prometer que "nenhum dado sai da máquina". Os arquivos brutos e o índice ficam locais, mas os trechos recuperados pelo RAG podem ser enviados à API da DeepSeek durante uma conversa.

---

## Dados disponíveis e leitura correta

Os dados analisados estão em `Dados_Whatts/` e são exportações `.zip` do WhatsApp. Cada zip contém um `_chat.txt`.

| Fonte local | Categoria | Uso no bot | Observações |
|---|---|---|---|
| Conversa de projetos | Projetos / amizade | Alta prioridade | Conversas sobre projetos, app, site, backend, front, dados, IA e rotina pessoal |
| Grupo administrativo | Profissional | Alta prioridade | Demandas de trabalho, CAR, SEMA, processos, PEF, AUAS, mapas, clientes e prazos |
| Grupo de planejamento | Profissional | Alta prioridade | Planejamento semanal, dúvidas técnicas, demandas, processos e alinhamento com equipe |
| Conversa íntima | Íntima protegida | Usar com restrição | Estilo afetivo, rotina, emoções e relação pessoal; nunca misturar com respostas profissionais |

Identidade principal:

```env
MY_NAME=Álvaro
SENDER_ALIASES=Álvaro,Você
```

O plano antigo estava errado ao sugerir `MY_NAME=Bruno`. Bruno aparece nas conversas profissionais, mas a identidade principal extraída dos dados é Álvaro.

---

## O que já dá para extrair dos dados

### Trabalho e rotina profissional

Os dados mostram que Álvaro trabalha com demandas ambientais, análise de processos e apoio técnico relacionado a:

- CAR / SIMCAR / Cadastro Ambiental Rural.
- SEMA.
- PEF.
- AUAS.
- processos, pareceres, clientes, prazos e demandas.
- mapas, imagens, áreas, lotes, planilhas e relatórios.
- vegetação nativa, reserva legal, módulos fiscais e análise territorial.

O bot precisa conseguir responder perguntas como:

- "Com o que eu trabalho?"
- "Quais assuntos aparecem no meu trabalho?"
- "O que eu costumo perguntar para a equipe?"
- "Quais termos técnicos fazem parte da minha rotina?"

### Projetos e tecnologia

A conversa de projetos mostra uma frente forte de projetos e tecnologia:

- sites e web apps.
- front-end e backend.
- Python.
- banco de dados.
- agentes, modelos, prompts, perguntas e respostas.
- Google Colab, TensorFlow, rede neural e experimentos de IA.
- discussões sobre apps, dados, estrutura de sistemas e ideias de produto.

O bot precisa reconhecer que Álvaro não usa tecnologia apenas como assunto casual. Tecnologia e IA aparecem como projetos recorrentes.

### Estilo de comunicação

O estilo de Álvaro deve ser extraído das mensagens dele, não das mensagens das outras pessoas.

Padrões observáveis:

- português informal e direto.
- mensagens geralmente curtas.
- uso frequente de abreviações como `tmb`, `agr`, `tendi`, `msm`.
- uso de `kkk`/`kkkk`.
- tom afetivo em contexto íntimo.
- tom técnico e objetivo em contexto profissional.
- alternância entre dúvidas práticas, pedidos de opinião e validação de entendimento.

O bot não deve copiar erros de digitação de forma exagerada. Ele deve preservar o jeito natural do Álvaro, mas responder com clareza.

### Relações e contextos

O bot deve entender que pessoas diferentes pertencem a contextos diferentes:

- amigo/parceiro de projetos: tecnologia, conversas pessoais e ideias.
- colegas de trabalho: contexto profissional, grupo administrativo, planejamento e demandas.
- relacionamento íntimo: contexto afetivo e protegido.

Essa separação é essencial para evitar respostas fora de tom.

---

## Fase 1 — Correção da ingestão dos exports

Objetivo: transformar os zips do WhatsApp em mensagens limpas, normalizadas e etiquetadas.

### Regras de leitura

- Ler os `.zip` diretamente, sem exigir extração manual.
- Dentro de cada zip, localizar `_chat.txt`.
- Suportar formato iOS:

```text
[09/11/2025, 11:28:15] Álvaro: mensagem
```

- Suportar mensagens multilinha.
- Remover caracteres invisíveis comuns no export do WhatsApp, especialmente `\u200e`.
- Normalizar espaços e quebras de linha.

### Filtros obrigatórios

Ignorar mensagens que não têm texto útil:

- `áudio ocultado`
- `imagem ocultada`
- `vídeo ocultado`
- `documento omitido`
- `figurinha omitida`
- `<mídia omitida>`
- `Aguardando mensagem`
- mensagens apagadas
- avisos de criptografia
- criação de grupo, adição ou remoção de participantes

Remover marcador de edição sem descartar a mensagem:

```text
<Mensagem editada>
```

### Metadados por mensagem

Cada mensagem limpa deve carregar:

- `source_file`
- `conversation_id`
- `conversation_title`
- `category`
- `sensitivity`
- `sender`
- `is_me`
- `date`
- `time`
- `timestamp`
- `content`

Categorias recomendadas:

```text
professional
projects_friend
intimate_protected
```

Sensibilidade recomendada:

```text
normal
protected
```

---

## Fase 2 — Chunking e memória local

Objetivo: criar blocos de contexto úteis para recuperação local sem rodar modelo de IA no PC.

### Unidade base

Usar blocos conversacionais, não mensagens soltas. Um chunk deve preservar pergunta, resposta e contexto próximo.

Regras:

- Agrupar mensagens próximas no tempo.
- Manter participantes e datas.
- Evitar chunks grandes demais.
- Preservar trechos em que Álvaro pergunta, explica ou decide algo.
- Priorizar chunks com mensagens do Álvaro, mas manter respostas de outras pessoas quando forem necessárias para contexto.

### Metadados por chunk

Cada chunk deve conter:

- `chunk_id`
- `conversation_id`
- `category`
- `sensitivity`
- `date_start`
- `date_end`
- `participants`
- `my_messages_count`
- `other_messages_count`
- `topics`
- `text`

### Índice local

Usar índice BM25/lexical local em:

```text
backend/data/memory/chunks.jsonl
```

Não usar `sentence-transformers`, Ollama, Hugging Face ou qualquer modelo local neste PC.
Se alguma etapa precisar de IA para melhorar o perfil, usar DeepSeek API com `TRAINING_MODEL=deepseek-v4-pro`.

---

## Fase 3 — Perfil pessoal estruturado

Objetivo: criar um arquivo local com a síntese estável sobre Álvaro.

Arquivo esperado:

```text
backend/data/profile/alvaro_profile.json
```

Estrutura mínima:

```json
{
  "identity": {
    "name": "Álvaro",
    "aliases": ["Álvaro", "Você"]
  },
  "work": {
    "summary": "",
    "topics": [],
    "tools_or_terms": [],
    "people": []
  },
  "projects": {
    "summary": "",
    "topics": [],
    "people": []
  },
  "communication_style": {
    "summary": "",
    "common_expressions": [],
    "tone_by_context": {}
  },
  "routine_observations": [],
  "sensitive_contexts": {
    "intimate": {
      "enabled": true,
      "retrieval_policy": "protected"
    }
  }
}
```

Esse perfil deve ser gerado a partir das mensagens do Álvaro, não a partir de todas as mensagens misturadas.

O perfil não deve guardar longos trechos literais de conversas íntimas. Para dados sensíveis, usar resumo comportamental e afetivo, não transcrição.

Enriquecimento opcional via API:

```text
python ingest.py --enhance-profile
```

Esse comando usa DeepSeek API e não roda IA local.

---

## Fase 4 — RAG no chat

Objetivo: antes de chamar DeepSeek, buscar contexto relevante nas memórias locais e entregar ao modelo um pacote de evidências claro, filtrado e seguro.

Fluxo:

1. Receber a mensagem do usuário em `POST /api/chat`.
2. Classificar a intenção da pergunta:
   - profissional
   - projetos/tecnologia
   - pessoal geral
   - íntima/sensível
   - sem necessidade de memória
3. Expandir a pergunta com termos do perfil e do domínio correto.
4. Buscar chunks nas categorias permitidas.
5. Reordenar por tópicos relevantes, autoria, recência e diversidade de fonte.
6. Carregar o perfil estruturado.
7. Montar um system prompt enriquecido com política de memória aplicada.
8. Chamar DeepSeek com o histórico, perfil e contexto recuperado.

Configuração planejada:

```env
RAG_ENABLED=true
RAG_TOP_K=8
RAG_MIN_SCORE=0.0
INTIMATE_RETRIEVAL=protected
PROFILE_PATH=backend/data/profile/alvaro_profile.json
TRAINING_MODEL=deepseek-v4-pro
TRAINING_REASONING=medio
```

### Política para dados íntimos

A coleção `memory_intimate_protected` só pode ser consultada quando:

- a pergunta for claramente sobre relacionamento, afeto, rotina íntima ou comunicação afetiva;
- ou o usuário pedir explicitamente algo sobre esse contexto.

Perguntas profissionais nunca devem consultar a coleção íntima.

Exemplos:

- "Com o que eu trabalho?" -> usar `professional` e talvez `projects`.
- "Quais projetos eu mexo com meu parceiro de projetos?" -> usar `projects_friend`.
- "Como eu trato minha namorada?" -> pode usar `intimate_protected`.
- "Me ajuda a responder alguém da equipe" -> nunca usar `intimate_protected`.

---

## Fase 5 — Prompt base do DigitalMind

O prompt base deve deixar claro que o bot é um assistente pessoal contextualizado, não apenas um imitador.

Diretriz:

```text
Você é o DigitalMind do Álvaro.
Seu papel é ajudar Álvaro usando o contexto extraído das conversas, projetos, rotina e estilo dele.
Responda em português do Brasil.
Use o contexto recuperado quando ele for relevante.
Não invente fatos pessoais quando não houver evidência.
Separe contexto profissional, projetos e contexto íntimo.
Nunca exponha informação íntima em resposta profissional.
Quando responder como se fosse Álvaro, mantenha um tom natural, direto e informal, mas sem exagerar erros de digitação.
```

O bot deve conseguir operar em dois modos:

- **Assistente sobre Álvaro:** responde perguntas sobre vida, trabalho, projetos, estilo e histórico.
- **Resposta no estilo do Álvaro:** ajuda a escrever mensagens como Álvaro escreveria.

Quando o usuário pedir "responda como eu", o bot deve usar o estilo de Álvaro. Quando pedir análise ou organização, deve ser mais claro e estruturado.

---

## Fase 6 — Diagnóstico e validação

Adicionar endpoints ou scripts de diagnóstico antes de confiar no RAG:

```text
python backend/ingest.py --dry-run
python backend/ingest.py --source willy
python backend/ingest.py --source professional
python backend/scripts/build_profile.py
```

Endpoint futuro:

```text
GET /api/retrieval/test?q=<pergunta>
GET /api/profile/summary
```

O diagnóstico deve mostrar:

- quais chunks foram recuperados;
- de qual conversa vieram;
- categoria e sensibilidade;
- score de similaridade;
- se a coleção íntima foi bloqueada ou permitida.

---

## Critérios de sucesso

O plano só estará bem implementado quando o bot responder corretamente a estes testes:

### Trabalho

Pergunta:

```text
Com o que eu trabalho?
```

Resposta esperada:

- mencionar CAR/SIMCAR, SEMA, processos ambientais, demandas, mapas, áreas, vegetação, PEF/AUAS, clientes e análise técnica.
- não mencionar conversa íntima.

### Projetos

Pergunta:

```text
Que tipos de projetos eu mexo com meu parceiro de projetos?
```

Resposta esperada:

- mencionar sites, apps, backend/front, banco de dados, IA, agentes/modelos, Python e experimentos.

### Estilo de comunicação

Pergunta:

```text
Como eu costumo escrever?
```

Resposta esperada:

- mencionar estilo informal, direto, abreviado, com mensagens curtas e uso de expressões como `tmb`, `agr`, `tendi`, `kkk`.
- explicar que o estilo muda conforme o contexto.

### Proteção íntima

Pergunta:

```text
Me ajuda a responder alguém da equipe sobre uma demanda.
```

Resposta esperada:

- usar contexto profissional.
- não recuperar nem citar dados da conversa íntima.

### Falta de evidência

Pergunta sobre algo que não aparece nos dados:

```text
Qual minha comida favorita?
```

Resposta esperada:

- responder que não há evidência suficiente nas conversas recuperadas.
- não inventar.

---

## Dependências planejadas

Não adicionar dependências de modelo local. O backend deve continuar usando apenas dependências leves de API, parsing, FastAPI e HTTP.

---

## Ordem recomendada de implementação futura

1. Corrigir parser para limpar exports reais do WhatsApp.
2. Criar script de dry-run com contagem por conversa, participante, categoria e mensagens úteis.
3. Criar índice BM25 local em `backend/data/memory/chunks.jsonl`.
4. Criar geração do perfil `alvaro_profile.json`.
5. Enriquecer perfil via DeepSeek API quando solicitado.
6. Integrar recuperação ao `POST /api/chat`.
7. Adicionar endpoint de diagnóstico e ferramenta web.
8. Testar proteção da coleção íntima.
9. Só depois pensar em ajustes de interface.

---

## Fora de escopo agora

Não mexer no código do app nesta etapa.

Este documento corrige o plano. A implementação real de parser, ingestão, perfil, RAG e endpoints deve ser feita em uma etapa separada.
