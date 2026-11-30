"""Configurações do agente lidas de variáveis de ambiente (.env)."""
import os

from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
LLM_MODEL: str = os.getenv("LLM_MODEL", "openai/gpt-oss-120b")
SAAS_API_BASE_URL: str = os.getenv("SAAS_API_BASE_URL", "http://localhost:8002").rstrip("/")
HTTP_TIMEOUT: float = float(os.getenv("HTTP_TIMEOUT", "10"))
LIMITE_CREDITOS: int = int(os.getenv("LIMITE_CREDITOS_POR_OPERACAO", "3000"))
MAX_ITERACOES: int = int(os.getenv("AGENT_MAX_ITERACOES", "8"))
RECURSION_LIMIT: int = int(os.getenv("AGENT_RECURSION_LIMIT", "20"))
MOTIVO_PADRAO: str = "Bonificação concedida pelo time de CS via agente de IA"
