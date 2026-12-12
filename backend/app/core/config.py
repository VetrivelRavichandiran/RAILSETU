"""Application settings loaded from environment."""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # App
    APP_NAME: str = "RAILSETU"
    APP_ENV: str = "development"
    DEBUG: bool = True

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./railsetu.db"

    # JWT
    JWT_SECRET_KEY: str = "dev-secret-change-in-production-32chars!"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Provider
    RAILRADAR_API_KEY: str = ""
    RAILRADAR_BASE_URL: str = "https://api.railradar.in"

    # ---- AI providers (RAILSETU AI) ----
    # Primary: Google Gemini
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_BASE_URL: str = "https://generativelanguage.googleapis.com"

    # Secondary: Cloudflare Workers AI (OpenAI-compatible endpoint)
    CLOUDFLARE_API_TOKEN: str = ""
    CLOUDFLARE_ACCOUNT_ID: str = ""
    CLOUDFLARE_MODEL: str = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
    CLOUDFLARE_BASE_URL: str = "https://api.cloudflare.com/client/v4"

    # Third: OpenRouter (free-tier model by default)
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_MODEL: str = "nvidia/nemotron-3-ultra-550b-a55b:free"
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"

    # Routing order. A request may also name one provider for debugging.
    AI_PROVIDER_ORDER: str = "gemini,cloudflare,openrouter"
    # A shorter timeout keeps a slow provider from stalling the answer: the
    # next provider is tried instead. Retries are off by default because the
    # provider fallback already covers a transient failure.
    AI_REQUEST_TIMEOUT_SECONDS: float = 20.0
    AI_MAX_RETRIES: int = 0
    AI_MAX_TOOL_ROUNDS: int = 2
    # If the first provider has not sent a token after this many seconds, the
    # next provider starts in parallel and the first answer wins. Set 0 to
    # disable hedging and fall back one provider at a time.
    AI_HEDGE_DELAY_SECONDS: float = 4.0
    AI_CIRCUIT_BREAKER_THRESHOLD: int = 3
    AI_CIRCUIT_BREAKER_COOLDOWN_SECONDS: int = 60

    # Legacy provider (optional). Used only after the three providers above.
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"

    # Email delivery (SMTP). Used for account verification codes.
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""
    SMTP_FROM_NAME: str = "RAILSETU"
    SMTP_STARTTLS: bool = True
    SMTP_SSL: bool = False
    SMTP_TIMEOUT_SECONDS: int = 15

    # Email verification
    REQUIRE_EMAIL_VERIFICATION: bool = True
    # Show the 6 digit code on the page, next to the email that carries it.
    # This is a demo aid for the Rack It Up 2026 hackathon. It is ignored when
    # APP_ENV=production, so a live site never shows the code.
    SHOW_VERIFICATION_CODE: bool = True
    VERIFICATION_CODE_TTL_MINUTES: int = 10
    VERIFICATION_RESEND_SECONDS: int = 60
    VERIFICATION_MAX_ATTEMPTS: int = 5

    # Live train status cache. A cached answer is reused for this many seconds.
    # When the provider stalls, the last good answer is served for up to the
    # stale limit instead of making the user wait.
    TRACKING_CACHE_TTL_SECONDS: int = 45
    TRACKING_CACHE_STALE_SECONDS: int = 180

    # PNR provider (optional). The URL must contain a {pnr} placeholder.
    PNR_API_URL: str = ""
    PNR_API_KEY: str = ""

    # ---- Dataset knowledge layer ----
    # Reference records compiled from the uploaded dataset folder. The layer is
    # optional: if the folder is missing or a build fails, the assistant keeps
    # working with its existing railway data and tools.
    KNOWLEDGE_ENABLED: bool = True
    # Empty means <repo>/datasets and <backend>/data/knowledge.
    KNOWLEDGE_DATASET_DIR: str = ""
    KNOWLEDGE_CACHE_DIR: str = ""
    KNOWLEDGE_TOP_K: int = 3
    KNOWLEDGE_PROMPT_CHARS: int = 1800
    KNOWLEDGE_LOAD_TIMEOUT_SECONDS: float = 8.0

    # Web search (optional). Tavily answers with titles, URLs and page text.
    TAVILY_API_KEY: str = ""
    TAVILY_BASE_URL: str = "https://api.tavily.com"
    TAVILY_MAX_RESULTS: int = 5
    TAVILY_TIMEOUT_SECONDS: float = 20.0

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # CORS (comma-separated list of allowed origins)
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # API rate limit per client IP per minute
    RATE_LIMIT_PER_MINUTE: int = 120

    @property
    def is_sqlite(self) -> bool:
        return "sqlite" in self.DATABASE_URL

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

# The value shipped in the code and in env.example. It is safe only in development.
DEFAULT_JWT_SECRET = "dev-secret-change-in-production-32chars!"


def validate_production_settings() -> None:
    """Stop a production start that would weaken authentication."""
    if not settings.is_production:
        return
    if settings.JWT_SECRET_KEY == DEFAULT_JWT_SECRET or len(settings.JWT_SECRET_KEY) < 32:
        raise RuntimeError(
            "APP_ENV=production needs a strong JWT_SECRET_KEY. "
            "Generate one with: python -c \"import secrets; print(secrets.token_urlsafe(32))\""
        )
    if settings.DEBUG:
        raise RuntimeError(
            "APP_ENV=production must set DEBUG=false so SQL statements are not logged."
        )
    if settings.SHOW_VERIFICATION_CODE:
        raise RuntimeError(
            "APP_ENV=production must set SHOW_VERIFICATION_CODE=false so the "
            "verification code is never shown on the page."
        )
