from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql://postgres:postgres@db:5432/docengine"
    ollama_base_url: str = "http://ollama:11434"
    embedding_model: str = "nomic-embed-text"
    llm_model: str = "mistral"
    upload_dir: str = "uploads"
    max_upload_bytes: int = Field(default=52_428_800, ge=1_048_576, le=536_870_912)
    chunk_size: int = 500
    chunk_overlap: int = 50
    top_k_results: int = 5

    pdf_ocr_enabled: bool = Field(default=True)
    pdf_ocr_min_chars: int = Field(default=32, ge=0)
    pdf_ocr_dpi: int = Field(default=200, ge=72, le=400)
    pdf_ocr_lang: str = Field(default="eng", min_length=2, max_length=64)
    pdf_ocr_max_pages: int = Field(default=100, ge=1, le=500)

    antiword_bin: str = "antiword"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
