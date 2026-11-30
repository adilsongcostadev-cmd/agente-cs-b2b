"""Estado tipado compartilhado entre os nós do grafo LangGraph.

Separação clara entre:
- histórico de mensagens (messages), e
- dados operacionais da execução atual (empresa_id, assinatura_id, status, saldo etc.).
"""
from typing import Annotated, Literal, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

StatusExecucao = Literal[
    "EM_ANDAMENTO",
    "CONSULTA_REALIZADA",
    "CREDITOS_INCLUIDOS",
    "RECUSADO_REGRA_NEGOCIO",
    "RECUSADO_FORA_ESCOPO",
    "EMPRESA_NAO_ENCONTRADA",
    "EMPRESA_AMBIGUA",
    "ERRO_API",
    "ERRO_INTERPRETACAO",
    "LIMITE_ITERACOES",
]


class AgentState(TypedDict, total=False):
    # Histórico de mensagens (conversa)
    messages: Annotated[list[AnyMessage], add_messages]

    # Entrada e intenção interpretada
    instrucao: str
    acao: str
    nome_empresa: str | None
    creditos_solicitados: int | None
    motivo: str
    alerta_injecao: bool

    # Dados operacionais consultados na API SaaS
    empresa_id: int | None
    empresa_nome: str | None
    candidatos: list[dict]
    assinatura_id: int | None
    plano: str | None
    status_assinatura: str | None
    saldo_anterior: int | None
    saldo_atual: int | None

    # Controle de execução
    iteracoes: int
    tentativas_api: int
    erro_transitorio: bool
    validacao_aprovada: bool
    inclusao_realizada: bool
    status_execucao: StatusExecucao
    detalhe: str
    parecer: str
