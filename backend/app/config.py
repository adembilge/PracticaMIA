from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    groq_api_key: str = ""
    ai_gateway_api_key: str = ""
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_anon_key: str = ""
    llm_model: str = "openai/gpt-oss-120b"
    llm_fallback_model: str = "openai/gpt-oss-20b"
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""
    user_daily_limit: int = 15
    global_daily_limit: int = 40


def get_settings() -> Settings:
    return Settings()
