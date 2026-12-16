"""Central configuration. Values load from environment / .env file."""
from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Privacy Firewall for AI Pipelines"
    database_url: str = "sqlite:///./privacy_firewall.db"

    # spaCy model used by the NER layer.
    spacy_model: str = "en_core_web_sm"

    # Optional LLM layer. If no key is set, the LLM layer is skipped gracefully.
    llm_provider: str = "openai"          # "openai" | "gemini" | "none"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_base_url: str = "https://api.openai.com/v1"

    # NER entity types we treat as PII (spaCy labels -> our EntityType).
    ner_enabled_labels: list[str] = ["PERSON", "GPE", "LOC", "ORG", "DATE"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
