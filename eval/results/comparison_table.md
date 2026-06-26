# P5 实验对比表

| 实验 | Citation Acc | Lexical F1 (zh GT) | Faithfulness | Answer Rel. | Ctx Precision | Ctx Recall | Latency ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E0（20） | 0.850 | 0.107 | 0.934 | 0.662 | 0.700 | 0.633 | 3323 |
| E1（100） | 0.768 | 0.059 | 0.847 | 0.728 | 0.852 | 0.792 | 5070 |
| E2（20） | 0.900 | 0.088 | 0.931 | 0.706 | 0.800 | 0.733 | 9294 |
| E3（20） | 0.900 | 0.084 | 0.932 | 0.730 | 0.800 | 0.719 | 8701 |
| E4（100） | 0.738 | 0.049 | 0.851 | 0.737 | 0.707 | 0.616 | 8814 |

*生成自 eval/results/，共 5 个实验。*

## 实验配置

- **E0**：纯向量检索（无 Reranker / QR / Graph）
- **E1**：E0 + Qwen3-Reranker-8B (SiliconFlow)
- **E2**：E1 + Query Rewriting
- **E3**：E2 + GraphRAG
- **E4**：完整 Multi-Agent Pipeline