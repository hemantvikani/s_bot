from functools import lru_cache
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]
WORKSPACE_ROOT = ROOT_DIR.parent
ENV_PATH = WORKSPACE_ROOT / ".env"

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_PATH),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_model_roles(self) -> "Settings":
        if self.llm_model.strip().casefold() == self.embedding_model_name.strip().casefold():
            raise ValueError(
                "LLM_MODEL is configured as the embedding-only model "
                f"{self.embedding_model_name!r}. Set LLM_MODEL to a chat-capable "
                "model; keep the embedding model in EMBEDDING_MODEL_NAME."
            )
        return self

    # LLM
    llm_base_url: str = Field(
        default="http://127.0.0.1:5000/gateway/mlflow/v1",
        alias="LLM_BASE_URL",
    )
    llm_api_key: str = Field(default="1232", alias="LLM_API_KEY")
    llm_model: str = Field(
        default="ollama-deepseekr1-14b",
        alias="LLM_MODEL",
    )
    llm_temperature: float = Field(default=0.3, alias="LLM_TEMPERATURE")
    llm_timeout_seconds: float = Field(default=60.0, alias="LLM_TIMEOUT_SECONDS")
    llm_fallback_response: str = Field(
        default="To resolve the issue with retrieving the certificate for FD 012xxxxxxx: 1. **Run DAMZERO** on the FD number 0127xxxxxxx to reset any flags that may be preventing record retrieval. 2. After successfully running DAMZERO, proceed with either **HDRP** or **HDUDRP** to fetch the required records. This sequence should address the issue for DEAF FDRs (Dormant, Enclosed, or otherwise classified accounts). If problems persist, consider reaching out to support for further assistance.",
        alias="LLM_FALLBACK_RESPONSE",
    )

    # Embeddings
    embedding_model_name: str = Field(
        default="granite-embedding:278m",
        alias="EMBEDDING_MODEL_NAME",
    )
    ollama_base_url: str = Field(
        default="http://localhost:11434",
        alias="OLLAMA_BASE_URL",
    )
    embedding_timeout_seconds: float = Field(
        default=120.0,
        alias="EMBEDDING_TIMEOUT_SECONDS",
    )
    embedding_batch_size: int = Field(default=128, alias="EMBEDDING_BATCH_SIZE")

    # ChromaDB
    chroma_host: str = Field(default="localhost", alias="CHROMA_HOST")
    chroma_port: int = Field(default=8010, alias="CHROMA_PORT")
    chroma_collection: str = Field(
        default="query_solutions",
        alias="CHROMA_COLLECTION",
    )

    # RAG
    similarity_threshold: float = Field(default=0.75, alias="SIMILARITY_THRESHOLD")
    top_k_results: int = Field(default=3, alias="TOP_K_RESULTS")

    # Data
    csv_path: str = Field(
        default="./data/BMC_Last_4months_data_along_with_faq.csv",
        alias="CSV_PATH",
    )
    dashboard_data_path: str = Field(default="./data/SPSD_USER_DASHBOARD.xlsx", alias="DASHBOARD_DATA_PATH")

    # App
    backend_cors_origins: str = Field(
        default="http://localhost:5173,http://localhost:3000",
        alias="BACKEND_CORS_ORIGINS",
    )
    app_name: str = Field(default="SPSD Query Bot", alias="APP_NAME")
    agent_observability_enabled: bool = Field(
        default=False,
        alias="AGENT_OBSERVABILITY_ENABLED",
    )

    # Database
    database_url: str = Field(default="", alias="DATABASE_URL")
    db_host: str = Field(default="localhost", alias="DB_HOST")
    db_port: int = Field(default=5432, alias="DB_PORT")
    db_name: str = Field(default="spsd_bot", alias="DB_NAME")
    db_user: str = Field(default="postgres", alias="DB_USER")
    db_password: str = Field(default="postgres", alias="DB_PASSWORD")

    # Authentication
    jwt_secret_key: str = Field(default="supersecret", alias="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(default=60, alias="ACCESS_TOKEN_EXPIRE_MINUTES")
    session_inactive_timeout_minutes: int = Field(default=5, alias="SESSION_INACTIVE_TIMEOUT_MINUTES")

    # BMC incident integration
    bmc_host: str = Field(default="abc-dev-restapi.pnb.bank.in", alias="BMC_HOST")
    bmc_resolve_ip: str = Field(default="10.111.222.199", alias="BMC_RESOLVE_IP")
    bmc_login_path: str = Field(default="/api/jwt/login", alias="BMC_LOGIN_PATH")
    bmc_incident_path: str = Field(default="/api/arsys/v1/entry/HPD:IncidentInterface_Create?fields=values(Incident Number)", alias="BMC_INCIDENT_PATH")
    bmc_timeout_seconds: float = Field(default=30.0, alias="BMC_TIMEOUT_SECONDS")
    bmc_mock_mode: bool = Field(default=False, alias="BMC_MOCK_MODE")
    bmc_mock_username_1: str = Field(default="", alias="BMC_MOCK_USERNAME_1")
    bmc_mock_password_1: str = Field(default="", alias="BMC_MOCK_PASSWORD_1")
    bmc_mock_username_2: str = Field(default="", alias="BMC_MOCK_USERNAME_2")
    bmc_mock_password_2: str = Field(default="", alias="BMC_MOCK_PASSWORD_2")

    # Email (SMTP) for password reset
    smtp_host: str = Field(default="", alias="SMTP_HOST")
    smtp_port: int = Field(default=587, alias="SMTP_PORT")
    smtp_user: str = Field(default="", alias="SMTP_USER")
    smtp_password: str = Field(default="", alias="SMTP_PASSWORD")
    smtp_from: str = Field(default="no-reply@example.com", alias="SMTP_FROM")
    # Admin API key for protected admin actions (create users)
    admin_api_key: str = Field(default="", alias="ADMIN_API_KEY")

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.backend_cors_origins.split(",")
            if origin.strip()
        ]

    @property
    def resolved_csv_path(self) -> Path:
        path = Path(self.csv_path)
        if not path.is_absolute():
            backend_root = Path(__file__).resolve().parents[2]
            path = backend_root / path
        return path.resolve()

    @property
    def resolved_dashboard_data_path(self) -> Path:
        path = Path(self.dashboard_data_path)
        if not path.is_absolute():
            backend_root = Path(__file__).resolve().parents[2]
            path = backend_root / path
        return path.resolve()

    @property
    def chroma_url(self) -> str:
        return f"http://{self.chroma_host}:{self.chroma_port}"

    @property
    def resolved_database_url(self) -> str:
        if self.database_url:
            database_url = self.database_url
            if database_url.startswith("sqlite:///"):
                sqlite_path = Path(database_url[10:])
                if not sqlite_path.is_absolute():
                    backend_root = Path(__file__).resolve().parents[2]
                    sqlite_path = backend_root / sqlite_path
                return f"sqlite:///{sqlite_path.resolve()}"
            return database_url

        if self.db_host and self.db_name:
            return (
                f"postgresql://{self.db_user}:{self.db_password}"
                f"@{self.db_host}:{self.db_port}/{self.db_name}"
            )

        backend_root = Path(__file__).resolve().parents[2]
        sqlite_path = backend_root / "auth.db"
        return f"sqlite:///{sqlite_path.resolve()}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
