# P5 实验对比表

| 实验 | Citation Acc | Lexical F1 (zh GT) | Faithfulness | Answer Rel. | Ctx Precision | Ctx Recall | Latency ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E1（100） | 0.695 | 0.085 | 0.913 | 0.744 | 0.81 | 0.528 | 8139.612700000001 |
| E2（100） | 0.757 | 0.078 | 0.933 | 0.882 | 0.84 | 0.55 | 8779.011700000001 |

*生成自 eval/results/，共 2 个实验。*

## 实验配置

- **E1**：全局混合检索 Baseline（无路由，文本@20+图片@3→Rerank@8）
- **E2**：完整 Multi-Agent Pipeline（Router + RRF hybrid + FactChecker）
