# UFO RAG — 多模态 GraphRAG 解密档案问答系统

Multi-Agent RAG 系统，用于 UFO / UAP 官方解密档案与观点语料的混合检索、事实核查与多轮对话。

## 功能概览

- **多源语料**：战争部 / FBI / NASA 等官方解密 PDF、巴夏讲座与外星文明观点条目、war.gov 官方 UAP 图片（CLIP 多模态）
- **Multi-Agent 流水线**：LangGraph `Router → Retrieval → FactChecker`，LLM 函数调用路由 + 规则回退
- **混合检索**：BGE-M3 向量 + Qwen3-Reranker-8B（SiliconFlow 托管，可回退本地 BGE-Reranker）
- **GraphRAG**：FalkorDB 语料种子图谱（文档—实体关联）
- **Chainlit UI**：流式回答、上标 hover 引用、Agent 轨迹（CoT）、图文卡片与 war.gov 来源链接
- **对话记忆**：SQLite 持久化 + sidebar 历史线程 + `@cl.on_chat_resume` 多轮追问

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

# 图片：manifest.json → CLIP 向量 → ufo_images（与文本完全独立，图片不需要重入库）
python scripts/ingest_images.py

# 罗斯威尔空军网页摘要（可选）
python scripts/fetch_roswell_report.py --ingest

# 图谱实体抽取（LLM 自动从已处理 chunks 提取实体 → FalkorDB，不需要重新解析 PDF）
python scripts/extract_graph_entities.py

# 或一键完成：文本入库 + 图谱抽取
python scripts/ingest.py --extract-graph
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
- 「有没有椭球形的官方 UAP 图片？」→ 多模态 
- 「哪些文件同时提到格鲁吉亚？」→ 图谱
- 「刚才那个链接是什么？」→ 多轮追问（需同一线程或 sidebar 恢复）



## 项目结构

```
├── agents/              # LangGraph、LLM Router、多模态约束
├── retrieval/           # Qdrant、FalkorDB、CLIP、并行检索、动态 Rerank
├── rag/                 # 生成、引用、交叉验证、query_rewrite
├── frontend/            # Chainlit app、会话记忆、SQLite 持久化
├── etl/                 # MinerU、分块、向量化、图片 manifest
├── eval/                # E1–E3 评测脚本与结果
├── data/
│   ├── raw/             # 原始 PDF / 图片（gitignore，需自备）
│   ├── assets/images/   # UI 装饰图（AI 生成，非检索语料）
│   ├── source_links.json
│   └── eval/eval_set.json
├── scripts/             # ingest、seed_graph、extract_graph_entities、generate_entity_eval 等 CLI
└── tests/               # 120+ 单测
```



## 运行测试

```bash
pytest tests/ -v
```



## 评测

**评测集**：100 条、6 类 intent（`fact_check 25 / opinion 20 / multimodal 10 / graph_query 25 / hybrid 15 / corpus_meta 5`），
全部配有**语料实证的完整长文本黄金答案**（golden answer）。其中 `fact_check / graph_query / hybrid / opinion`
由领域感知生成脚本 `scripts/generate_entity_eval.py` 产出并校验：

- **明星实体锚定**：先用 Cypher 从 FalkorDB 取连接度最高、跨文件提及最多的 Top-20 明星实体，
只在这些核心实体上出题，杜绝盲选冷门孤立实体的蠢问题。
- **跨语料有效性闸门 + 裁判校验**：`hybrid` 对照题必须锚定在官方与观点语料**都真实论述**的主题
（如罗斯威尔、外星种族）；裁判 Prompt 拦截「官方某事件 vs 观点无关说法」这类强行拼接的伪命题并重刷。
- **长文本黄金答案**：每题依据 chunk 原文生成完整段落，直接服务于消费 `ground_truth` 的
**Context Recall** 与 **Answer Correctness**（`Faithfulness`=Answer↔Context、`Answer Relevancy`=Answer↔Question 不读 GT）。

```bash
# ① 重生成校验后的四池（需 DEEPSEEK_API_KEY + FalkorDB 在线；产出 data/eval/generated_entity_questions.json）
python scripts/generate_entity_eval.py                 # 全部四池
python scripts/generate_entity_eval.py --pools opinion # 只刷某一池，其余保留
python scripts/generate_entity_eval.py --show-stars    # 仅打印 Top-20 明星实体

# ② 组装 100 条评测集（读取上面 JSON 的四池 + multimodal/corpus_meta 内联池，无需 API）
python eval/generate_eval_set.py

# 跑评测（检索 + Citation，无需 LLM）
python eval/run_eval.py --all --skip-llm

# 完整 pipeline + Ragas（E1 真 baseline vs E2 Multi-Agent）
python eval/run_eval.py --experiment E1,E2 --limit 100 --workers 4 --ragas

# E3 图谱消融：仅 25 道 graph_query（E2 有图谱 vs E3 纯文本检索）
python eval/run_eval.py --experiment E2,E3 --intent graph_query --workers 4 --ragas
```

> 若 `generated_entity_questions.json` 缺失，`generate_eval_set.py` 自动回退到 `eval/question_bank.py` 内联精选池，保证离线可运行。

最新对照表：[eval/results/comparison_table.md](eval/results/comparison_table.md)


| 实验  | 配置                                                            |
| --- | ------------------------------------------------------------- |
| E1  | **全局混合 Baseline**（无路由：文本 ANN@20 + 图片 CLIP@3 → 统一 Rerank@8）    |
| E2  | 完整 Multi-Agent Pipeline（Router + hybrid 混池 rerank + FactChecker） |
| E3  | E2 去图谱消融：`graph_query` 改为**全库**文本检索（官方 declassified + 观点 opinion，无 FalkorDB） |




## 技术栈

Python 3.12 · LangGraph · Chainlit · Qdrant · FalkorDB · BGE-M3 · CLIP · DeepSeek API · SiliconFlow Reranker

## 许可与数据

- 语料：战争部等官方解密材料版权归原发布方；本仓库仅包含处理脚本与少量 manifest / 链接配置，**不包含**完整 PDF 与图片二进制（见 `.gitignore`）



## 参考

- war.gov UAP 披露页：[https://www.war.gov/ufo/](https://www.war.gov/ufo/)

