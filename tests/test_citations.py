from rag.citations import build_citations, confidence_for_corpus, format_extractive_answer


def test_confidence_for_corpus():
    assert confidence_for_corpus("declassified") == "高可信度"
    assert confidence_for_corpus("opinion") == "观点/流派"
    assert confidence_for_corpus(None) == "未验证"


def test_confidence_congress_medium():
    from rag.citations import confidence_for_hit

    assert (
        confidence_for_hit({"corpus": "declassified", "source": "congress_hearing.pdf"}).value
        == "中可信度"
    )


def test_build_citations():
    hits = [
        {
            "text": "Area 51 content",
            "source": "doc.pdf",
            "page": 12,
            "doc_id": "doc",
            "corpus": "declassified",
            "score": 0.9,
        }
    ]
    cites = build_citations(hits)
    assert cites[0]["index"] == 1
    assert cites[0]["confidence"] == "高可信度"
    assert cites[0]["badge"] == "🟢"
    assert cites[0]["locator"] == "p.12"


def test_extractive_answer_empty():
    answer = format_extractive_answer("test", [])
    assert "未在语料库中找到" in answer
