"""Montagem do StateGraph (LangGraph) com arestas condicionais, END e limite de iterações."""
from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, StateGraph

from agent import nodes
from agent.config import MAX_ITERACOES, RECURSION_LIMIT
from agent.state import AgentState

MAX_TENTATIVAS_API = 3


# ---------------------------------------------------------------------------
# Funções de roteamento (arestas condicionais)
# ---------------------------------------------------------------------------
def rota_apos_interpretar(state: AgentState) -> str:
    return "buscar_empresa" if state.get("status_execucao") == "EM_ANDAMENTO" else "responder"


def _deve_repetir(state: AgentState) -> bool:
    """Repete a consulta só em erro transitório (500/timeout), dentro dos limites."""
    return (
        bool(state.get("erro_transitorio"))
        and state.get("tentativas_api", 0) < MAX_TENTATIVAS_API
        and state.get("iteracoes", 0) < MAX_ITERACOES
    )


def rota_apos_buscar(state: AgentState) -> str:
    if _deve_repetir(state):
        return "buscar_empresa"
    return "consultar_assinatura" if state.get("status_execucao") == "EM_ANDAMENTO" else "responder"


def rota_apos_consultar(state: AgentState) -> str:
    if _deve_repetir(state):
        return "consultar_assinatura"
    if state.get("status_execucao") != "EM_ANDAMENTO":
        return "responder"  # inclui CONSULTA_REALIZADA
    return "validar_regras"


def rota_apos_validar(state: AgentState) -> str:
    return "incluir_creditos" if state.get("validacao_aprovada") else "responder"


# ---------------------------------------------------------------------------
# Grafo
# ---------------------------------------------------------------------------
def construir_grafo():
    grafo = StateGraph(AgentState)

    grafo.add_node("interpretar", nodes.interpretar)
    grafo.add_node("buscar_empresa", nodes.buscar_empresa)
    grafo.add_node("consultar_assinatura", nodes.consultar_assinatura)
    grafo.add_node("validar_regras", nodes.validar_regras)
    grafo.add_node("incluir_creditos", nodes.incluir_creditos)
    grafo.add_node("responder", nodes.responder)

    grafo.add_edge(START, "interpretar")
    grafo.add_conditional_edges("interpretar", rota_apos_interpretar,
                                ["buscar_empresa", "responder"])
    grafo.add_conditional_edges("buscar_empresa", rota_apos_buscar,
                                ["buscar_empresa", "consultar_assinatura", "responder"])
    grafo.add_conditional_edges("consultar_assinatura", rota_apos_consultar,
                                ["consultar_assinatura", "validar_regras", "responder"])
    grafo.add_conditional_edges("validar_regras", rota_apos_validar,
                                ["incluir_creditos", "responder"])
    grafo.add_edge("incluir_creditos", "responder")
    grafo.add_edge("responder", END)

    return grafo.compile()


GRAFO = construir_grafo()


def executar_agente(instrucao: str) -> dict:
    """Executa o grafo para uma instrução e devolve o estado final."""
    estado_inicial: AgentState = {
        "instrucao": instrucao,
        "iteracoes": 0,
        "tentativas_api": 0,
        "erro_transitorio": False,
        "validacao_aprovada": False,
        "inclusao_realizada": False,
        "alerta_injecao": False,
        "status_execucao": "EM_ANDAMENTO",
    }
    try:
        return GRAFO.invoke(estado_inicial, config={"recursion_limit": RECURSION_LIMIT})
    except GraphRecursionError:
        estado_inicial.update(
            status_execucao="LIMITE_ITERACOES",
            parecer=f"Execução interrompida: limite de {RECURSION_LIMIT} passos do grafo atingido.",
        )
        return estado_inicial


if __name__ == "__main__":
    # Gera o diagrama Mermaid do grafo (usado no README)
    print(GRAFO.get_graph().draw_mermaid())
