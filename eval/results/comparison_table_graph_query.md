# Intent `graph_query` 切片对比（E2, E3，n=25）

# P5 实验对比表

| 实验 | Citation Acc | Lexical F1 (zh GT) | Faithfulness | Answer Rel. | Ctx Precision | Ctx Recall | Latency ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E2（25） | 0.853 | 0.076 | 0.809 | 0.763 | 0.600 | 0.367 | 17404 |
| E3（25） | 0.900 | 0.103 | 0.987 | 0.912 | 0.920 | 0.815 | 11139 |

*生成自 eval/results/，共 2 个实验。*

## 实验配置

- **E2**：完整 Multi-Agent Pipeline
- **E3**：Pipeline 无图谱（graph_query→全库文本检索：官方+观点）