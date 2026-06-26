# UFO RAG — 多模态 GraphRAG 解密档案问答系统

Multi-Agent RAG 系统，用于 UFO / UAP 官方解密档案与观点语料的混合检索、事实核查与多轮对话。

## 功能概览

- **多源语料**：战争部 / FBI / NASA 等官方解密 PDF、巴夏讲座与 `aliens.md` 观点条目、war.gov 官方 UAP 图片（CLIP 多模态）
- **Multi-Agent 流水线**：LangGraph `Router → Retrieval → FactChecker`，LLM 函数调用路由 + 规则回退
- **混合检索**：BGE-M3 向量 + Qwen3-Reranker-8B（SiliconFlow 托管，可回退本地 BGE-Reranker）
- **GraphRAG**：FalkorDB 语料种子图谱（文档—实体关联）
- **Chainlit UI**：流式回答、上标 hover 引用、Agent 轨迹（CoT）、图文卡片与 war.gov 来源链接
- **对话记忆**：SQLite 持久化 + sidebar 历史线程 + `@cl.on_chat_resume` 多轮追问
- **多模态约束**：支持「不要阿波罗图片」「只要文字」等否定语义过滤

## 快速开始

### 1. 环境

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm   # 句切分（推荐）
pip install "mineru[core]"                 # PDF 解析（入库时需要）
cp .env.example .env                       # 填入 API Key，见下方
```



### 2. 向量库与图谱（Docker）

```bash
docker compose up -d qdrant    # 必需
docker compose up -d falkordb  # 图谱查询可选
python scripts/seed_graph.py
```

Qdrant 控制台：[http://localhost:6333/dashboard](http://localhost:6333/dashboard)

`.env` 中建议 `QDRANT_MODE=server`（连接 Docker Qdrant）。

### 3. 语料入库（首次）

```bash
# 文本：MinerU 输出 → 分块 → Qdrant
python scripts/ingest.py

# 图片：manifest.json → CLIP 向量 → ufo_images
python scripts/ingest_images.py

# 罗斯威尔空军网页摘要（可选）
python scripts/fetch_roswell_report.py --ingest
```

原始 PDF / 大体积数据默认不在 git 中（见 `.gitignore`），需自行放入 `data/raw/` 后执行入库脚本。

### 4. 启动 UI

```bash
chainlit run frontend/app.py
```

浏览器打开提示的本地地址（通常 `http://localhost:8000`）。

- **登录**：默认 `local` / `local`（`.env` 中 `CHAINLIT_AUTH_USER` / `CHAINLIT_AUTH_PASSWORD`）
- **JWT**：生产环境请设置 `CHAINLIT_AUTH_SECRET`（`chainlit create-secret` 生成）
- **LLM**：`.env` 配置 `DEEPSEEK_API_KEY`（或 `OPENAI_API_KEY`）；未配置时为 extractive 模式
- **Sidebar**：登录后左侧为历史对话；刷新页面可恢复线程



## 环境变量（要点）


| 变量                    | 说明                         |
| --------------------- | -------------------------- |
| `QDRANT_MODE`         | `local` 或 `server`         |
| `DEEPSEEK_API_KEY`    | 合成回答 + LLM Router          |
| `SILICONFLOW_API_KEY` | Qwen3-Reranker-8B 托管重排     |
| `RERANKER_BACKEND`    | `siliconflow`（推荐）或 `local` |
| `EMBEDDING_DEVICE`    | `cpu` / `mps` / `cuda`     |
| `CHAINLIT_AUTH_*`     | UI 登录与 sidebar 持久化         |


完整列表见 `[.env.example](.env.example)`。

## 示例问题

- 「你包含了哪些文档 / 外星文明？」→ 语料清单
- 「1947 年罗斯威尔，美国空军官方怎么说？」→ 官方解密
- 「巴夏关于 2026 的预言」→ 观点语料
- 「有没有椭球形的官方 UAP 图片？不要阿波罗的」→ 多模态 + 否定过滤
- 「哪些文件同时提到格鲁吉亚？」→ 图谱
- 「刚才那个链接是什么？」→ 多轮追问（需同一线程或 sidebar 恢复）



## 项目结构

```
├── agents/              # LangGraph、LLM Router、多模态约束
├── retrieval/           # Qdrant、FalkorDB、CLIP、并行检索、动态 Rerank
├── rag/                 # 生成、引用、交叉验证、query_rewrite
├── frontend/            # Chainlit app、会话记忆、SQLite 持久化
├── etl/                 # MinerU、分块、向量化、图片 manifest
├── eval/                # E0–E4 评测脚本与结果
├── data/
│   ├── raw/             # 原始 PDF / 图片（gitignore，需自备）
│   ├── source_links.json
│   └── eval/eval_set.json
├── scripts/             # ingest、search、seed_graph 等 CLI
└── tests/               # 120+ 单测
```



## 运行测试

```bash
pytest tests/ -v
```



## 评测（P5）

```bash
# 生成 / 更新 100 条评测集
python eval/generate_eval_set.py

# 检索 + Citation（无需 LLM）
python eval/run_eval.py --all --skip-llm

# 完整 pipeline（需 DEEPSEEK_API_KEY）
python eval/run_eval.py --experiment E1 --limit 100 --workers 4

# 合并分片 + 可选 Ragas
python eval/merge_eval.py
```

最新对照表：[eval/results/comparison_table.md](eval/results/comparison_table.md)


| 实验  | 配置                                |
| --- | --------------------------------- |
| E0  | 纯向量，无 Reranker                    |
| E1  | + Qwen3-Reranker-8B (SiliconFlow) |
| E2  | + Query Rewrite                   |
| E3  | + GraphRAG                        |
| E4  | 完整 Multi-Agent Pipeline           |




## 技术栈

Python 3.12 · LangGraph · Chainlit · Qdrant · FalkorDB · BGE-M3 · CLIP · DeepSeek API · SiliconFlow Reranker

## 许可与数据

- 语料：战争部等官方解密材料版权归原发布方；本仓库仅包含处理脚本与少量 manifest / 链接配置，**不包含**完整 PDF 与图片二进制（见 `.gitignore`）



## 参考

- war.gov UAP 披露页：[https://www.war.gov/ufo/](https://www.war.gov/ufo/)

