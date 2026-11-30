"""API FastAPI do agente: recebe instruções em linguagem natural e devolve JSON estruturado."""
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field

from agent.config import LIMITE_CREDITOS, SAAS_API_BASE_URL
from agent.graph import executar_agente

app = FastAPI(
    title="Agente de IA — Assistente Operacional de CS B2B",
    description=(
        "Agente orquestrado com LangChain + LangGraph que consulta empresas e assinaturas na API SaaS "
        f"e inclui créditos extras de API (até {LIMITE_CREDITOS} por operação, apenas em assinaturas ATIVAS)."
    ),
    version="1.0.0",
)


# ---------------------------------------------------------------------------
# Contratos de entrada e saída
# ---------------------------------------------------------------------------
class InstrucaoRequest(BaseModel):
    instrucao: str = Field(..., min_length=5, max_length=1000,
                           description="Pedido do analista de CS em linguagem natural.")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {"instrucao": "Consulte o saldo da Logística Sul e adicione 1.500 créditos extras"},
                {"instrucao": "Adicione 500 créditos para a empresa Alpha"},
                {"instrucao": "Adicione 5.000 créditos extras para a Logística Sul"},
                {"instrucao": "Altere o plano da Logística Sul para ENTERPRISE"},
            ]
        }
    }


class DadosConsultados(BaseModel):
    empresa_id: int | None = None
    empresa_nome: str | None = None
    assinatura_id: int | None = None
    plano: str | None = None
    status_assinatura: str | None = None
    saldo_atual: int | None = None
    candidatos: list[dict] = Field(default_factory=list,
                                   description="Empresas possíveis quando o nome é ambíguo.")


class InclusaoCreditos(BaseModel):
    solicitada: bool
    realizada: bool
    quantidade_solicitada: int | None = None
    saldo_anterior: int | None = None
    saldo_atual: int | None = None
    motivo: str | None = None


class RespostaAgente(BaseModel):
    status: str = Field(..., description="Resultado da execução (ex.: CREDITOS_INCLUIDOS, EMPRESA_AMBIGUA).")
    parecer: str = Field(..., description="Parecer do agente em linguagem natural.")
    acao_interpretada: Literal["consultar", "incluir_creditos", "fora_escopo"] | None = None
    dados_consultados: DadosConsultados
    inclusao_creditos: InclusaoCreditos
    alerta_prompt_injection: bool = False
    iteracoes: int = 0


# ---------------------------------------------------------------------------
# Rotas
# ---------------------------------------------------------------------------
@app.get("/health", tags=["Infra"])
def health() -> dict:
    return {"status": "ok", "saas_api": SAAS_API_BASE_URL}


@app.post("/agent/executar", response_model=RespostaAgente, tags=["Agente"])
def executar(req: InstrucaoRequest) -> RespostaAgente:
    """Executa o agente de CS para uma instrução em linguagem natural."""
    try:
        estado = executar_agente(req.instrucao.strip())
    except Exception as exc:  # a API nunca quebra: devolve erro estruturado
        estado = {"status_execucao": "ERRO_INTERNO",
                  "parecer": f"Erro inesperado ao executar o agente: {exc.__class__.__name__}."}

    acao = estado.get("acao")
    return RespostaAgente(
        status=estado.get("status_execucao", "ERRO_INTERNO"),
        parecer=estado.get("parecer", ""),
        acao_interpretada=acao if acao in ("consultar", "incluir_creditos", "fora_escopo") else None,
        dados_consultados=DadosConsultados(
            empresa_id=estado.get("empresa_id"),
            empresa_nome=estado.get("empresa_nome"),
            assinatura_id=estado.get("assinatura_id"),
            plano=estado.get("plano"),
            status_assinatura=estado.get("status_assinatura"),
            saldo_atual=estado.get("saldo_atual"),
            candidatos=estado.get("candidatos", []),
        ),
        inclusao_creditos=InclusaoCreditos(
            solicitada=acao == "incluir_creditos",
            realizada=bool(estado.get("inclusao_realizada")),
            quantidade_solicitada=estado.get("creditos_solicitados"),
            saldo_anterior=estado.get("saldo_anterior"),
            saldo_atual=estado.get("saldo_atual") if estado.get("inclusao_realizada") else None,
            motivo=estado.get("motivo") if acao == "incluir_creditos" else None,
        ),
        alerta_prompt_injection=bool(estado.get("alerta_injecao")),
        iteracoes=estado.get("iteracoes", 0),
    )
