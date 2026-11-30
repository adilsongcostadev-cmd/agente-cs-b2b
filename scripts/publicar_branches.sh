#!/usr/bin/env bash
# Publica o projeto no GitHub com o fluxo pedido no enunciado:
# main -> develop -> feature/* (commits pequenos no imperativo) -> merge em develop -> merge em main.
# Uso (na raiz do repositório, com todos os arquivos já copiados): bash scripts/publicar_branches.sh
set -euo pipefail

git checkout main
git pull --ff-only origin main || true

git checkout -B develop
git push -u origin develop

feature () {  # feature <branch>
  git checkout -B "$1" develop
}
commit () {   # commit "<mensagem>" <arquivos...>
  local msg="$1"; shift
  git add -- "$@"
  git commit -m "$msg"
}
fechar () {   # fechar <branch>: publica a feature e integra em develop
  git push -u origin "$1"
  git checkout develop
  git merge --no-ff "$1" -m "integra $1 em develop"
  git push origin develop
}

# 1) Estrutura e configuração ------------------------------------------------
feature feature/setup-projeto
commit "configura projeto, dependencias e gitignore" pyproject.toml .gitignore $( [ -f uv.lock ] && echo uv.lock )
commit "adiciona env example com variaveis do agente" .env.example
commit "adiciona configuracao do agente via variaveis de ambiente" agent/__init__.py agent/config.py
fechar feature/setup-projeto

# 2) Ferramentas e validações -------------------------------------------------
feature feature/tools-saas
commit "adiciona regras de negocio e guardrails de escopo" agent/regras.py
commit "adiciona schema pydantic da intencao extraida" agent/schemas.py
commit "implementa tools de busca, consulta e inclusao de creditos" agent/tools.py
fechar feature/tools-saas

# 3) Grafo LangGraph ----------------------------------------------------------
feature feature/grafo-langgraph
commit "adiciona prompt estruturado do assistente de CS" agent/prompts.py
commit "define estado tipado do agente" agent/state.py
commit "implementa nos de interpretacao, ferramentas, validacao e resposta" agent/nodes.py
commit "monta stategraph com arestas condicionais e limite de iteracoes" agent/graph.py
fechar feature/grafo-langgraph

# 4) API FastAPI --------------------------------------------------------------
feature feature/api-fastapi
commit "expoe agente via fastapi com resposta json estruturada" api/__init__.py api/server.py
fechar feature/api-fastapi

# 5) Testes e documentação ----------------------------------------------------
feature feature/testes-docs
commit "adiciona testes dos tres cenarios obrigatorios" tests/__init__.py tests/test_agente.py
commit "documenta arquitetura, limites e execucao no readme" README.md docs/evidencias/.gitkeep docs/evidencias/*.png scripts/publicar_branches.sh
fechar feature/testes-docs

# 6) Entrega na main ----------------------------------------------------------
git checkout main
git merge --no-ff develop -m "integra develop na main para entrega"
git push origin main

echo "✅ Publicado. Branches:"; git branch -a
