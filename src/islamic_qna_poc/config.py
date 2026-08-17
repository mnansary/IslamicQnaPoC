"""Project configuration and source registry."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str | None = None
    qdrant_collection: str = "qna_rag"

    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    embedding_device: str = "cpu"

    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    llm_provider: str = "openai"

    user_agent: str = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    request_delay_seconds: float = 3.0
    slow_mode_delay_seconds: float = 10.0
    shamela_delay_seconds: float = 2.0
    max_retries: int = 3
    playwright_headless: bool = True
    playwright_extra_wait_ms: int = 5000
    cookies_json_path: str | None = None
    persistent_context_dir: str | None = None
    slow_mode: bool = False
    shamela_book_ids: str = ""

    project_root: Path = Path(__file__).resolve().parents[2]
    raw_cache_dir: Path = Field(default=Path("data/raw"))
    parsed_dir: Path = Field(default=Path("data/parsed"))
    normalized_dir: Path = Field(default=Path("data/normalized"))
    generated_dir: Path = Field(default=Path("data/generated"))
    embeddings_dir: Path = Field(default=Path("data/embeddings"))

    log_level: str = "INFO"

    def model_post_init(self, __context: object) -> None:
        for attr in [
            "raw_cache_dir",
            "parsed_dir",
            "normalized_dir",
            "generated_dir",
            "embeddings_dir",
        ]:
            path = getattr(self, attr)
            if not path.is_absolute():
                setattr(self, attr, self.project_root / path)
            getattr(self, attr).mkdir(parents=True, exist_ok=True)


# Global settings instance. Tests may override.
settings = Settings()


class SourceConfig(BaseModel):  # type: ignore[misc]
    source_id: str
    source_type: str
    tier: str
    start_url: str
    language: str
    delay_seconds: float = 3.0
    slow_mode_delay_seconds: float = 10.0
    use_playwright: bool = False
    notes: str = ""

    @property
    def effective_delay_seconds(self) -> float:
        if settings.slow_mode:
            return self.slow_mode_delay_seconds
        return self.delay_seconds


SOURCE_REGISTRY: dict[str, SourceConfig] = {
    "almohaweron": SourceConfig(
        source_id="almohaweron",
        source_type="website_article",
        tier="B",
        start_url="https://almohaweron.co/criticism/",
        language="ar",
        delay_seconds=3.0,
        slow_mode_delay_seconds=6.0,
        notes="WordPress archive. Arabic articles.",
    ),
    "sapience": SourceConfig(
        source_id="sapience",
        source_type="website_article",
        tier="B",
        start_url="https://www.sapienceinstitute.org/essays-and-articles/",
        language="en",
        delay_seconds=8.0,
        slow_mode_delay_seconds=15.0,
        use_playwright=True,
        notes="WordPress + BeTheme; httpx blocked with 403.",
    ),
    "basaer": SourceConfig(
        source_id="basaer",
        source_type="website_qa",
        tier="A",
        start_url="https://basaer.shuounislamiya.org/index.html",
        language="ar",
        delay_seconds=2.0,
        slow_mode_delay_seconds=4.0,
        notes="Static HTML book, 3 parts, 122 Q&A pages.",
    ),
    "icraa": SourceConfig(
        source_id="icraa",
        source_type="website_qa",
        tier="A",
        start_url="https://icraa.org/our-articles/",
        language="en",
        delay_seconds=8.0,
        slow_mode_delay_seconds=15.0,
        use_playwright=True,
        notes="WordPress Astra + Elementor article index; httpx is 403.",
    ),
    "callingchristians": SourceConfig(
        source_id="callingchristians",
        source_type="website_qa",
        tier="B",
        start_url="https://callingchristians.com/faqs/",
        language="en",
        delay_seconds=3.0,
        slow_mode_delay_seconds=6.0,
        notes="WordPress FAQ archive; watch for image-only answers.",
    ),
    "calltomonotheism": SourceConfig(
        source_id="calltomonotheism",
        source_type="website_qa",
        tier="B",
        start_url="https://www.call-to-monotheism.com/refutations_",
        language="en",
        delay_seconds=3.0,
        slow_mode_delay_seconds=6.0,
        notes="Static HTML category index for refutations.",
    ),
    "shamela_146418": SourceConfig(
        source_id="shamela_146418",
        source_type="html_book",
        tier="A",
        start_url="https://shamela.ws/book/146418/1",
        language="ar",
        delay_seconds=2.0,
        slow_mode_delay_seconds=3.0,
        notes="Shamela online reader encyclopedia Q&A.",
    ),
    "shamela_21506": SourceConfig(
        source_id="shamela_21506",
        source_type="html_book",
        tier="B",
        start_url="https://shamela.ws/book/21506/1",
        language="ar",
        delay_seconds=2.0,
        slow_mode_delay_seconds=3.0,
        notes="Shamela argumentative book headings -> QA.",
    ),
    "shamela_170": SourceConfig(
        source_id="shamela_170",
        source_type="html_book",
        tier="B",
        start_url="https://shamela.ws/book/170/1",
        language="ar",
        delay_seconds=2.0,
        slow_mode_delay_seconds=3.0,
        notes="Shamela argumentative book headings -> QA.",
    ),
}


def _register_extra_shamela_books() -> None:
    """Register any additional Shamela book IDs from SHAMELA_BOOK_IDS env var."""
    if not settings.shamela_book_ids:
        return
    for book_id in settings.shamela_book_ids.split(","):
        book_id = book_id.strip()
        if not book_id or book_id in SOURCE_REGISTRY:
            continue
        source_id = f"shamela_{book_id}"
        SOURCE_REGISTRY[source_id] = SourceConfig(
            source_id=source_id,
            source_type="html_book",
            tier="B",
            start_url=f"https://shamela.ws/book/{book_id}/1",
            language="ar",
            delay_seconds=2.0,
            slow_mode_delay_seconds=3.0,
            notes="Additional Shamela book from SHAMELA_BOOK_IDS.",
        )


_register_extra_shamela_books()
