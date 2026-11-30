"""Ferramentas LangChain (@tool) com schemas Pydantic para a API SaaS.

Menor privilégio: o agente só tem acesso a estas três ferramentas (duas de consulta e uma
de inclusão de créditos). Não existem ferramentas para alterar plano, excluir conta ou estornar.

Todas as ferramentas devolvem um dicionário padronizado e NUNCA lançam exceção HTTP:
    {"ok": bool, "status_code": int | None, "dados": ..., "erro": str | None, "transitorio": bool}
"""
from typing import Any

import httpx
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from agent.config import HTTP_TIMEOUT, LIMITE_CREDITOS, SAAS_API_BASE_URL
from agent.regras import normalizar


# ---------------------------------------------------------------------------
# Utilitário HTTP com tratamento seguro de erros (404, 422, 500, timeout, conexão)
# ---------------------------------------------------------------------------
def _requisitar(metodo: str, rota: str, **kwargs: Any) -> dict:
    try:
        with httpx.Client(base_url=SAAS_API_BASE_URL, timeout=HTTP_TIMEOUT) as client:
            resposta = client.request(metodo, rota, **kwargs)
    except httpx.TimeoutException:
        return {"ok": False, "status_code": None, "dados": None, "transitorio": True,
                "erro": f"Timeout: a API SaaS não respondeu em {HTTP_TIMEOUT:.0f}s."}
    except httpx.RequestError as exc:
        return {"ok": False, "status_code": None, "dados": None, "transitorio": True,
                "erro": f"Falha de conexão com a API SaaS ({SAAS_API_BASE_URL}): {exc.__class__.__name__}."}

    if resposta.is_success:
        return {"ok": True, "status_code": resposta.status_code, "dados": resposta.json(),
                "erro": None, "transitorio": False}

    try:
        detalhe = resposta.json().get("detail", resposta.text)
    except ValueError:
        detalhe = resposta.text
    mensagens = {
        404: "Recurso não encontrado (404)",
        422: "Dados rejeitados pela API (422)",
    }
    rotulo = mensagens.get(resposta.status_code, f"Erro HTTP {resposta.status_code}")
    return {"ok": False, "status_code": resposta.status_code, "dados": None,
            "transitorio": resposta.status_code >= 500,
            "erro": f"{rotulo}: {detalhe}"}


# ---------------------------------------------------------------------------
# Schemas de entrada (validação dos parâmetros gerados pelo LLM)
# ---------------------------------------------------------------------------
class BuscarEmpresaInput(BaseModel):
    nome: str = Field(..., min_length=2, max_length=150,
                      description="Nome fantasia (ou parte dele) da empresa cliente.")


class ConsultarAssinaturaInput(BaseModel):
    empresa_id: int = Field(..., gt=0, description="ID numérico positivo da empresa (empresa_id).")


class IncluirCreditosInput(BaseModel):
    assinatura_id: int = Field(..., gt=0, description="ID numérico positivo da assinatura (assinatura_id).")
    quantidade: int = Field(..., gt=0, le=LIMITE_CREDITOS,
                            description=f"Créditos extras a incluir: inteiro > 0 e <= {LIMITE_CREDITOS}.")
    motivo: str = Field(..., min_length=3, max_length=300, description="Justificativa da bonificação.")


# ---------------------------------------------------------------------------
# Ferramentas
# ---------------------------------------------------------------------------
@tool(args_schema=BuscarEmpresaInput)
def buscar_empresa(nome: str) -> dict:
    """Busca empresas clientes pelo nome fantasia (GET /empresas?nome=...).

    Retorna a lista de empresas encontradas (id, nome_fantasia, cnpj, dominio_corporativo).
    Se a busca exata da API não encontrar nada (ex.: nome digitado sem acento), faz uma
    segunda tentativa listando as empresas e comparando os nomes sem acentos.
    """
    resultado = _requisitar("GET", "/empresas", params={"nome": nome.strip()})
    if not resultado["ok"] or resultado["dados"]:
        return resultado

    # Fallback tolerante a acentos e caixa (ex.: "logistica sul" -> "Logística Sul")
    todas = _requisitar("GET", "/empresas")
    if not todas["ok"]:
        return todas
    termo = normalizar(nome)
    todas["dados"] = [e for e in todas["dados"] if termo in normalizar(e["nome_fantasia"])]
    return todas


@tool(args_schema=ConsultarAssinaturaInput)
def consultar_assinatura(empresa_id: int) -> dict:
    """Consulta a(s) assinatura(s) de uma empresa (GET /assinaturas/{empresa_id}).

    Retorna assinatura_id (campo id), plano, status (ATIVA/INATIVA), saldo_creditos_api
    e limite_usuarios. Retorna erro 404 se a empresa não tiver assinatura.
    """
    return _requisitar("GET", f"/assinaturas/{empresa_id}")


@tool(args_schema=IncluirCreditosInput)
def incluir_creditos(assinatura_id: int, quantidade: int, motivo: str) -> dict:
    """Inclui créditos extras de API em uma assinatura ATIVA (POST /assinaturas/{id}/creditos).

    Limite: no máximo 3.000 créditos por operação. A API registra a operação na trilha
    de auditoria de CS. Use somente após validar status ATIVA e a quantidade.
    """
    return _requisitar("POST", f"/assinaturas/{assinatura_id}/creditos",
                       json={"quantidade": quantidade, "motivo": motivo.strip()})


FERRAMENTAS_DO_AGENTE = [buscar_empresa, consultar_assinatura, incluir_creditos]
