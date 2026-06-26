from rag.cross_validate import cross_validate, extract_claims


def _hit(corpus: str, text: str, **kwargs) -> dict:
    return {"corpus": corpus, "text": text, "source": kwargs.get("source", "test"), **kwargs}


class TestCrossValidate:
    def test_opinion_only_single_source(self):
        hits = [_hit("opinion", "巴夏描述了小灰人", source="bashar.md")]
        cv = cross_validate(hits, intent_type="opinion", query="小灰人")
        assert any("单方陈述" in n for n in cv.notes)
        assert cv.stats["观点/流派"] == 1

    def test_hybrid_epistemic_conflict(self):
        hits = [
            _hit("declassified", "Roswell army report 1947", source="roswell.pdf", page=1),
            _hit("opinion", "巴夏谈罗斯威尔与接触", source="bashar.md"),
        ]
        cv = cross_validate(
            hits,
            intent_type="hybrid",
            query="罗斯威尔官方记录和巴夏说法有何不同",
        )
        assert cv.has_conflict
        assert any("信源层级" in n for n in cv.notes)
        assert cv.stats["高可信度"] == 1
        assert cv.stats["观点/流派"] == 1

    def test_shared_entity_overlap(self):
        hits = [
            _hit("declassified", "US Navy TIC TAC encounter 2004", source="navy.pdf"),
            _hit("opinion", "巴夏提到 TIC TAC 与海军", source="bashar.md"),
        ]
        cv = cross_validate(hits, intent_type="hybrid", query="海军 TIC TAC")
        assert any("多源印证" in n or "多源检索" in n for n in cv.notes)

    def test_extract_claims_groups(self):
        hits = [
            _hit("declassified", "foo"),
            _hit("opinion", "bar"),
        ]
        claims = extract_claims(hits)
        corpora = {c.corpus for c in claims}
        assert corpora == {"declassified", "opinion"}

    def test_opinion_entity_not_in_declassified(self):
        hits = [
            _hit("declassified", "NASA Apollo mission transcript", source="nasa.pdf"),
            _hit("opinion", "小灰人是外星种族", source="aliens.md"),
        ]
        cv = cross_validate(hits, intent_type="hybrid", query="小灰人")
        assert cv.has_conflict
        assert any("来源冲突" in n for n in cv.notes)
