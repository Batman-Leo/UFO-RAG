# Bashar 观点语料（opinion corpus）

单文件：`bashar.md` — 所有巴夏相关内容写在一个文件里即可。

## 入库

```bash
cd "/Users/superzmh/Downloads/UFO Agent"
source .venv/bin/activate
python scripts/ingest_text.py data/raw/opinion/bashar.md --corpus opinion
```

或入库整个目录（会跳过本 README）：

```bash
python scripts/ingest_text.py data/raw/opinion --corpus opinion
```
