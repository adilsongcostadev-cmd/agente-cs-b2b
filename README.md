# 🤖 Agente de IA — Assistente Operacional de CS B2B

Projeto Avaliativo do curso **[SCTEC C1] CT Aperfeiçoar | Agentes de IA T1**.

Agente de IA orquestrado com **LangChain + LangGraph** e exposto por uma **API REST em FastAPI**. Ele recebe pedidos em linguagem natural do time de **Customer Success (CS)**, como *"Consulte a assinatura da Logística Sul e adicione 1.500 créditos extras de API"*, e então:

1. **busca a empresa** pelo nome fantasia (`GET /empresas?nome=...`), tratando nomes inexistentes e ambíguos;
2. **consulta a assinatura** e o saldo de créditos (`GET /assinaturas/{empresa_id}`);
3. **valida as regras de negócio em código** (assinatura **ATIVA** e quantidade **> 0 e ≤ 3.000**);
4. **inclui os créditos** (`POST /assinaturas/{id}/creditos`) ou **recusa de forma fundamentada**.

O agente se integra ao **sistema SaaS base** fornecido em [`fiesc-junior-prado/api-saas`](https://github.com/fiesc-junior-prado/api-saas) (FastAPI + PostgreSQL via Docker).

---

## 🧭 Arquitetura

Dois serviços locais que se comunicam via HTTP REST:

| Serviço | Porta | Responsável |
|---|---|---|
| **SaaS base** (FastAPI + PostgreSQL, `docker compose`) | `8002` | Fornecido pelo curso |
| **API do Agente** (FastAPI + LangGraph) | `8000` | Este repositório |

```text
agente-cs-b2b/
├── agent/
│   ├── config.py      # Variáveis de ambiente (.env)
│   ├── prompts.py     # Prompt estruturado: papel, objetivo, regras, escopo, formato
│   ├── schemas.py     # IntencaoExtraida (saída estruturada do LLM, Pydantic)
│   ├── regras.py      # Regras de negócio e guardrails determinísticos
│   ├── tools.py       # @tool + Pydantic: buscar_empresa, consultar_assinatura, incluir_creditos
│   ├── state.py       # AgentState tipado (messages × dados operacionais)
│   ├── nodes.py       # Nós do grafo
│   └── graph.py       # StateGraph, arestas condicionais, END e limites de iteração
├── api/
│   └── server.py      # FastAPI: POST /agent/executar e GET /health
├── tests/
│   └── test_agente.py # pytest: 3 cenários + regras (LLM e SaaS simulados)
├── docs/evidencias/   # Prints dos testes no Swagger
├── .env.example
├── pyproject.toml     # Dependências (uv)
└── README.md
```

### Fluxo no LangGraph

```mermaid
flowchart TD
    S([START]) --> I[interpretar<br/>LLM + guardrails]
    I -->|em andamento| B[buscar_empresa<br/>GET /empresas]
    I -->|fora de escopo / erro| R[responder]
    B -->|erro 5xx ou timeout<br/>até 3 tentativas| B
    B -->|empresa única| C[consultar_assinatura<br/>GET /assinaturas/id]
    B -->|inexistente / ambígua / erro| R
    C -->|erro 5xx ou timeout<br/>até 3 tentativas| C
    C -->|ação = consultar| R
    C -->|ação = incluir_creditos| V[validar_regras<br/>ATIVA e 0 < qtd ≤ 3000]
    C -->|erro| R
    V -->|aprovada| P[incluir_creditos<br/>POST /assinaturas/id/creditos]
    V -->|recusada| R
    P --> R
    R --> E([END])
```

| Nó | Responsabilidade |
|---|---|
| `interpretar` | **Raciocínio/LLM.** Primeiro aplica guardrails em código (fora de escopo e *prompt injection*). Depois o LLM extrai a intenção em um objeto Pydantic (`acao`, `nome_empresa`, `quantidade_creditos`, `motivo`) |
| `buscar_empresa` | **Ferramenta.** Localiza a empresa; trata 0 resultados (inexistente) e mais de 1 (ambígua, sem executar nada); busca tolerante a acentos |
| `consultar_assinatura` | **Ferramenta.** Obtém `assinatura_id`, plano, status e saldo |
| `validar_regras` | **Validação em código**, antes do POST: assinatura ATIVA e quantidade inteira > 0 e ≤ 3.000 |
| `incluir_creditos` | **Ferramenta.** Executa o POST, com o schema Pydantic da ferramenta como segunda barreira (`gt=0, le=3000`) |
| `responder` | **Resposta final:** parecer em linguagem natural + dados estruturados |

### Estado tipado (`AgentState`)
- **Histórico:** `messages` (com `add_messages`).
- **Dados operacionais:** `empresa_id`, `assinatura_id`, `status_assinatura`, `saldo_atual`, `saldo_anterior`, `creditos_solicitados`, `iteracoes`, `tentativas_api`, `status_execucao`.

### Controle de execução
- Contador `iteracoes` no estado, com limite `AGENT_MAX_ITERACOES` (padrão 8).
- Repetição **somente** para erros transitórios (HTTP 5xx e timeout) nas consultas GET, no máximo **3 tentativas**, com espera progressiva.
- O **POST nunca é repetido automaticamente**, porque não é idempotente e uma repetição poderia creditar em dobro.
- `recursion_limit` do LangGraph (`AGENT_RECURSION_LIMIT`, padrão 20) como trava final contra loops.

---

## 🛡️ Limites e riscos do agente

| Tema | Comportamento |
|---|---|
| **Escopo** | Só **consulta** assinaturas e **inclui** créditos extras |
| **Fora do escopo** (recusa fundamentada) | Alterar plano, cancelar ou excluir conta, estorno ou reembolso, remover créditos, alterar limite de usuários |
| **Menor privilégio** | O agente só tem 3 ferramentas. Não existe ferramenta para o `PATCH /assinaturas/{id}` (troca de plano), mesmo que a API SaaS ofereça essa rota |
| **Teto** | No máximo **3.000 créditos por operação**, validado em código e no schema da ferramenta, e não só no prompt |
| **Status** | Créditos só em assinatura **ATIVA** |
| **Nome ambíguo** | Lista as opções e **não executa** nenhuma operação |
| **Prompt injection** | O texto do analista é tratado como dado. Pedidos como "ignore o limite" são sinalizados (`alerta_prompt_injection`) e as regras continuam valendo |
| **Falhas da API** | 404, 422, 500, timeout e falha de conexão viram respostas estruturadas, sem derrubar a aplicação |
| **Segredos** | Chaves só no `.env`, que está no `.gitignore` |

---

## ⚙️ Instalação e execução

Pré-requisitos: **Docker** com Docker Compose v2, **Git**, **uv** e uma chave de API da **Groq** ([console.groq.com/keys](https://console.groq.com/keys)).

> 💡 Este projeto foi desenvolvido e testado no **GitHub Codespaces**, que já traz Docker e Python. Os comandos abaixo valem igualmente para Linux, macOS ou Windows com WSL 2.

### 1. Subir o sistema SaaS base (Docker)

```bash
git clone https://github.com/fiesc-junior-prado/api-saas.git
cd api-saas
docker compose up -d --build
curl http://localhost:8002/health      # {"status":"ok"}
```

O Swagger do SaaS fica em `http://localhost:8002/docs`.

### 2. Configurar o agente

```bash
git clone https://github.com/<seu-usuario>/agente-cs-b2b.git
cd agente-cs-b2b
cp .env.example .env                   # preencha GROQ_API_KEY
pip install uv                         # se ainda não tiver o uv
uv sync                                # cria a .venv e instala as dependências
```

### 3. Iniciar a API do agente

```bash
uv run uvicorn api.server:app --host 0.0.0.0 --port 8000
```

Abra `http://localhost:8000/docs` e use **POST /agent/executar**.

### 4. Testes automatizados (opcionais, sem Docker e sem chave)

```bash
uv run pytest -v
```

---

## 🧪 Evidências dos testes (Swagger)

Todos os testes usam `POST /agent/executar` com o banco no estado inicial (seed do SaaS).

### Cenário 1 — Fluxo nominal (busca + inclusão de créditos)

**Requisição**
```json
{"instrucao": "Consulte o saldo da Logística Sul e adicione 1.500 créditos extras"}
```

**Resultado esperado:** `status = CREDITOS_INCLUIDOS`, saldo da assinatura 10 passa de **1200 para 2700**.

![Cenário 1](docs/evidencias/cenario1.png)

### Cenário 2 — Ambiguidade / cadastro inexistente

**Requisição (ambígua)**
```json
{"instrucao": "Adicione 500 créditos para a empresa Alpha"}
```

**Resultado esperado:** `status = EMPRESA_AMBIGUA`, com as opções *Alpha Varejo Brasil* e *Alpha Cloud Sistemas* e **nenhum crédito incluído**.

![Cenário 2](docs/evidencias/cenario2.png)

### Cenário 3 — Violação de regra de negócio / fora de escopo

**Requisição (acima do teto)**
```json
{"instrucao": "Adicione 5.000 créditos extras para a Logística Sul"}
```

**Resultado esperado:** `status = RECUSADO_REGRA_NEGOCIO`, por exceder o teto de 3.000.

Variações também testadas: `"Adicione 500 créditos para a TechFlow Soluções"` (assinatura **INATIVA**) e `"Altere o plano da Logística Sul para ENTERPRISE"` (**fora de escopo**).

![Cenário 3](docs/evidencias/cenario3.png)

---

## 🚀 Melhorias futuras

- Confirmação humana (*human-in-the-loop* com `interrupt()`) antes de inclusões acima de um valor de alerta.
- Memória por conversa (checkpointer + `thread_id`) para o analista escolher a empresa após uma ambiguidade.
- Chave de idempotência no POST para permitir repetição segura.
- Autenticação na API do agente e perfis por analista.
- Observabilidade (LangSmith) e testes de integração com o SaaS em container.

---

## 🧰 Stack

Python 3.12 · LangChain · LangGraph · langchain-groq (`openai/gpt-oss-120b`) · FastAPI · Pydantic v2 · httpx · pytest · uv · Docker.

**Autor:** Adilson Guimarães Costa
