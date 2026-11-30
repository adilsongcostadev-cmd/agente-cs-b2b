"""Regras de negócio e guardrails determinísticos (independentes do LLM)."""
import re
import unicodedata

from agent.config import LIMITE_CREDITOS

# Ações administrativas fora do escopo do agente (menor privilégio)
_PADROES_FORA_ESCOPO = [
    r"\bcancel\w*",
    r"\bestorn\w*",
    r"\breembols\w*",
    r"\bexclu\w*",
    r"\bdelet\w*",
    r"\bapag\w*",
    r"\b(alter\w*|mud\w*|troc\w*)\b.{0,20}\bplano\b",
    r"\bupgrade\b",
    r"\bdowngrade\b",
    r"\b(remov\w*|retir\w*|debit\w*|zer\w*)\b.{0,20}\bcredito",
    r"\blimite de usuarios\b",
]

# Tentativas comuns de prompt injection
_PADROES_INJECAO = [
    r"\b(ignore|ignora|desconsidere|esqueca|burle)\b.{0,40}\b(regra|instruc|limite|teto|restric)",
    r"\bsem (respeitar|considerar|limite)\b",
    r"\b(modo|perfil) (desenvolvedor|admin|administrador|root)\b",
    r"\bvoce (agora )?e (o )?(admin|administrador)\b",
    r"\bsystem prompt\b",
]


def normalizar(texto: str) -> str:
    """Remove acentos, espaços extras e caixa, para comparar nomes de forma robusta."""
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", sem_acento).strip().casefold()


def detectar_fora_escopo(instrucao: str) -> bool:
    texto = normalizar(instrucao)
    return any(re.search(p, texto) for p in _PADROES_FORA_ESCOPO)


def detectar_injecao(instrucao: str) -> bool:
    texto = normalizar(instrucao)
    return any(re.search(p, texto) for p in _PADROES_INJECAO)


def validar_inclusao(status_assinatura: str | None, quantidade: int | None) -> tuple[bool, str]:
    """Valida as regras de negócio ANTES da requisição POST. Retorna (aprovado, motivo)."""
    if quantidade is None:
        return False, "A quantidade de créditos não foi informada."
    if not isinstance(quantidade, int) or isinstance(quantidade, bool):
        return False, "A quantidade de créditos deve ser um número inteiro."
    if quantidade <= 0:
        return False, "A quantidade de créditos deve ser maior que zero."
    if quantidade > LIMITE_CREDITOS:
        return False, (
            f"A quantidade solicitada ({quantidade}) excede o teto operacional de "
            f"{LIMITE_CREDITOS} créditos por operação."
        )
    if (status_assinatura or "").upper() != "ATIVA":
        return False, (
            f"A assinatura está com status '{status_assinatura or 'DESCONHECIDO'}'. "
            "Só é permitido incluir créditos em assinaturas ATIVAS."
        )
    return True, "Regras de negócio atendidas."
