from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Qdrant — mode: local (no Docker) | server (docker compose)
    qdrant_mode: str = "local"
    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    qdrant_collection: str = "ufo_chunks"
    qdrant_local_path: Path = PROJECT_ROOT / "data" / "qdrant_storage"

    # Embedding
    embedding_model: str = "BAAI/bge-m3"
    embedding_device: str = "cpu"

    # Retrieval / Reranker (P1)
    # retrieval_top_k: ANN candidate pool fed to the reranker (higher = better Ctx Recall)
    # rerank_top_k: final chunks passed to LLM (higher = more context, more Ctx Recall)
    retrieval_top_k: int = 20
    rerank_top_k: int = 8
    # Hybrid: ANN@retrieval_top_k per corpus → mix → unified rerank → this many
    hybrid_final_k: int = 12
    hybrid_min_per_corpus: int = 4
    reranker_enabled: bool = True
    reranker_model: str = "Qwen/Qwen3-Reranker-8B"
    reranker_local_model: str = "BAAI/bge-reranker-v2-m3"
    reranker_backend: str = "siliconflow"  # siliconflow | local
    reranker_local_fallback: bool = True
    reranker_api_timeout_sec: float = 30.0
    reranker_instruction: str = (
        "Given a web search query, retrieve relevant passages that answer the query"
    )
    siliconflow_api_key: str = ""
    siliconflow_base_url: str = "https://api.siliconflow.com/v1"
    siliconflow_rerank_path: str = "/rerank"
    rerank_dynamic_enabled: bool = True
    rerank_skip_min_score: float = 0.85
    rerank_skip_max_spread: float = 0.05
    rerank_trigger_tight_spread: float = 0.05
    rerank_trigger_low_score: float = 0.75
    retrieval_parallel_workers: int = 4

    # LLM (P1) — OpenAI-compatible (OpenAI / DeepSeek / etc.)
    openai_api_key: str = ""
    deepseek_api_key: str = ""
    llm_base_url: str = ""
    llm_model: str = "gpt-4o-mini"

    @property
    def llm_api_key(self) -> str:
        return self.openai_api_key or self.deepseek_api_key

    # Chunking (NLP: token-based sentence boundaries)
    chunk_size: int = 512  # deprecated chars; use chunk_size_tokens
    chunk_overlap: int = 64
    chunk_size_tokens: int = 384
    chunk_overlap_tokens: int = 64
    chunk_min_tokens: int = 64

    # MinerU
    mineru_method: str = "txt"
    mineru_backend: str = "pipeline"
    mineru_output_dir: Path = PROJECT_ROOT / "data" / "mineru_output"

    # Paths
    data_raw_dir: Path = PROJECT_ROOT / "data" / "raw"
    data_processed_dir: Path = PROJECT_ROOT / "data" / "processed"
    assets_images_dir: Path = PROJECT_ROOT / "data" / "assets" / "images"
    project_root: Path = PROJECT_ROOT

    # P3 — GraphRAG (FalkorDB)
    graph_enabled: bool = True
    falkordb_host: str = "localhost"
    falkordb_port: int = 6379
    falkordb_password: str = ""
    falkordb_graph_name: str = "ufo_knowledge"
    graph_query_timeout_ms: int = 5000

    # P3 — Multimodal (CLIP)
    multimodal_enabled: bool = True
    qdrant_images_collection: str = "ufo_images"
    clip_model: str = "openai/clip-vit-base-patch32"
    clip_device: str = "cpu"
    multimodal_top_k: int = 3
    multimodal_min_score: float = 0.24

    # Router — hybrid: fast rules + LLM function calling + rules fallback
    router_llm_enabled: bool = True
    router_llm_timeout_sec: float = 10.0
    router_llm_temperature: float = 0.0

    @property
    def qdrant_url(self) -> str:
        return f"http://{self.qdrant_host}:{self.qdrant_port}"


settings = Settings()
