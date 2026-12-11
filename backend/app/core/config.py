import os
from dotenv import load_dotenv

# Load .env file from backend directory
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))

class Settings:
    PROJECT_NAME: str = "Clinderma Support Chatbot API"
    VERSION: str = "2.0.0"
    API_PREFIX: str = "/api"
    CORS_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:8000,http://127.0.0.1:8000",
        ).split(",")
        if origin.strip()
    ]

    # ── Gemini Configuration ──
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")

    # ── Groq Configuration ──
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")

    # ── Pluggable Provider Toggles (Environment Controlled) ──
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "gemini")             # 'gemini', 'groq', 'local_grounded'
    VECTOR_STORE_PROVIDER: str = os.getenv("VECTOR_STORE_PROVIDER", "faiss")  # 'local_json', 'faiss', 'qdrant', 'pinecone'
    CRM_PROVIDER: str = os.getenv("CRM_PROVIDER", "local_db")       # 'local_db', 'kylas_api'
    ORDER_PROVIDER: str = os.getenv("ORDER_PROVIDER", "clinderma_db")  # 'mock_orders', 'clinderma_db'

    # ── Grounding & Guardrail Settings ──
    GROUNDING_THRESHOLD: float = float(os.getenv("GROUNDING_THRESHOLD", "0.60"))  # Cosine similarity threshold (0-1)
    STRICT_GROUNDING: bool = True
    DECISION_GUARDRAIL_ENABLED: bool = os.getenv("DECISION_GUARDRAIL_ENABLED", "true").lower() in ("1", "true", "yes", "on")
    DECISION_MODEL_PATH: str = os.getenv(
        "DECISION_MODEL_PATH",
        os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "models", "guardrail")),
    )

    # Warm the embedding/retrieval path once during startup to reduce first-chat latency.
    RAG_WARMUP_ENABLED: bool = os.getenv("RAG_WARMUP_ENABLED", "true").lower() in ("1", "true", "yes", "on")
    RAG_WARMUP_QUERY: str = os.getenv("RAG_WARMUP_QUERY", "Clinderma acne treatment")

    # ── Conversation Memory ──
    MAX_HISTORY_TURNS: int = 8  # Number of past messages to include in LLM context

    # ── Database & Paths ──
    DATA_DIR: str = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "data"))
    KB_INDEX_PATH: str = os.path.join(DATA_DIR, "kb_index.json")
    FAISS_INDEX_PATH: str = os.path.join(DATA_DIR, "kb_vectors.faiss")
    FAISS_META_PATH: str = os.path.join(DATA_DIR, "kb_meta.json")
    DB_PATH: str = os.path.join(DATA_DIR, "clinderma.db")

    # ── Admin Dashboard Security ──
    ADMIN_USERNAME: str = os.getenv("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "clinderma@admin2026")

    # ── Kylas CRM Configuration ──
    KYLAS_API_KEY: str = os.getenv("KYLAS_API_KEY", "")
    KYLAS_API_URL: str = os.getenv("KYLAS_API_URL", "https://api.kylas.io/v1/leads")

settings = Settings()
