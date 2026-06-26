from __future__ import annotations

from config.settings import settings


def check_qdrant() -> tuple[bool, str]:
    """Return (ok, detail). Works for local and server Qdrant modes."""
    try:
        from retrieval.vector_store import get_qdrant_client

        client = get_qdrant_client()
        client.get_collections()
        if client.collection_exists(settings.qdrant_collection):
            info = client.get_collection(settings.qdrant_collection)
            count = info.points_count or 0
            return True, f"collection={settings.qdrant_collection}, points={count}"
        return True, f"collection={settings.qdrant_collection} missing (needs ingest)"
    except Exception as exc:
        return False, str(exc)


def check_falkordb() -> tuple[bool, str]:
    if not settings.graph_enabled:
        return True, "graph disabled"
    try:
        from retrieval.graph_store import GraphStore

        store = GraphStore()
        if store.ping():
            return True, "connected"
        return False, "ping failed"
    except Exception as exc:
        return False, str(exc)


def format_dependency_error(*, qdrant_ok: bool = False, detail: str = "") -> str:
    lines = [
        "**Qdrant 未连接**，当前配置为 `QDRANT_MODE=server`，需要先启动 Docker 中的向量库。",
        "",
        "请在项目根目录执行：",
        "",
        "```bash",
        "docker compose up -d qdrant",
        "```",
        "",
        "启动后访问 [http://localhost:6333/dashboard](http://localhost:6333/dashboard) 确认服务正常。",
    ]
    if detail:
        lines.extend(["", f"错误详情：`{detail}`"])
    if not qdrant_ok:
        lines.extend(
            [
                "",
                "图谱查询（可选）还需 FalkorDB：`docker compose up -d falkordb`",
            ]
        )
    return "\n".join(lines)
